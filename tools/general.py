"""General proportional text linker for banks addressed by descriptor IDs."""
from pathlib import Path
import re, struct
from font import COLUMNS, glyph, width
from vwf import glyph_table, word, program

CONTROL_HIGH = {0x40, 0x50, 0x60, 0x70, 0x80, 0x90, 0xA0, 0xB0, 0xC0, 0xD0, 0xE0, 0xF0}
GLYPH_ADDR = {c: 0x7C00 + 8 * i for i, c in enumerate(COLUMNS)}
GLYPH_BYTES = glyph_table()
RECORD_BYTES = 16
ENCYCLOPEDIA = (0x3EEDB3, 0x3F6BB0)
STREAM_START = 0x1000
STREAM_END = 0x3C00
GLYPH_OFFSET = 0x3C00  # CPU 7C00 inside a switchable bank


class Allocator:
    """Allocates descriptor records and relocated stream bytes in free banks.

    Each pool bank stores 256 descriptor records at CPU 4000..4FFF (file +0000)
    and a copy of the proportional glyph table at CPU 7C00 (file +3C00).
    Relocated streams use the unused CPU 5000..7BFF area (file +1000..3BFF).
    """

    def __init__(self, src, extra_files=None):
        self.src = src
        self.banks = []
        self.records = {}
        self.bank_data = {}
        self.next_index = 0
        self.same_used = {}
        self.src_runs = {}
        self.stats = {'banks': 0, 'records': 0, 'streams': 0, 'stream_bytes': 0}

    def _open_bank(self):
        while self.next_index < 256:
            b = self.next_index
            self.next_index += 1
            if b < 0x10 or b in CONTROL_HIGH:
                continue
            start = b * 0x4000
            if any(self.src[start:start + 0x4000]):
                continue
            # Glyph table must not collide with code we already installed in
            # an earlier build step (e.g. bank 7 species records).
            state = {'bank': b, 'slot': 0, 'stream_pos': STREAM_START,
                     'data': bytearray(0x4000)}
            state['data'][GLYPH_OFFSET:GLYPH_OFFSET + len(GLYPH_BYTES)] = GLYPH_BYTES
            self.banks.append(state)
            self.bank_data[b] = state['data']
            self.stats['banks'] += 1
            return state
        raise ValueError('No free ROM bank left for text pools')

    def _current_bank(self):
        if not self.banks:
            return self._open_bank()
        return self.banks[-1]

    def descriptor(self, record):
        record = bytes(record).ljust(RECORD_BYTES, b'\0')
        if len(record) != RECORD_BYTES:
            raise ValueError('descriptor record too long')
        if record in self.records:
            return self.records[record]
        st = self._current_bank()
        if st['slot'] >= 256:
            st = self._open_bank()
        slot = st['slot']
        st['slot'] += 1
        off = slot * RECORD_BYTES
        st['data'][off:off + RECORD_BYTES] = record
        wid = (st['bank'] << 8) | slot
        self.records[record] = wid
        self.stats['records'] += 1
        return wid

    def stream(self, words):
        raw = b''.join(word(w) for w in words)
        st = self._current_bank()
        if st['stream_pos'] + len(raw) > STREAM_END:
            st = self._open_bank()
        pos = (st['stream_pos'] + 1) & ~1
        st['stream_pos'] = pos + len(raw)
        st['data'][pos:pos + len(raw)] = raw
        self.stats['streams'] += 1
        self.stats['stream_bytes'] += len(raw)
        addr = 0x4000 + pos
        return addr, st['bank']

    def _bank_runs(self, bank):
        if bank not in self.src_runs:
            start = bank * 0x4000
            data = self.src[start:start + 0x4000]
            runs = []
            i = 0
            while i < len(data):
                if data[i] == 0:
                    j = i
                    while j < len(data) and data[j] == 0:
                        j += 1
                    if j - i >= 128:
                        runs.append((start + i, start + j))
                    i = j
                else:
                    i += 1
            self.src_runs[bank] = runs
        return self.src_runs[bank]

    def same_bank_stream(self, data, bank, words):
        raw = b''.join(word(w) for w in words)
        need = len(raw)
        used = self.same_used.setdefault(bank, [])
        for start, end in reversed(self._bank_runs(bank)):
            pos = end
            while pos - need >= start:
                pos = (pos - need) & ~1
                if pos - need < start:
                    break
                if any(not (pos + need <= a or pos >= z) for a, z in used):
                    pos -= 2
                    continue
                if any(data[pos:pos + need]):
                    pos -= 2
                    continue
                data[pos:pos + need] = raw
                used.append((pos, pos + need))
                self.stats['streams'] += 1
                self.stats['stream_bytes'] += need
                return 0x4000 + (pos - bank * 0x4000), bank
        raise ValueError(f'no same-bank space left in bank {bank:02x} for {need} bytes')

    def apply(self, data):
        for st in self.banks:
            b = st['bank']
            start = b * 0x4000
            if any(self.src[start:start + 0x4000]):
                raise ValueError(f'pool bank {b:02x} is not empty in source')
            data[start:start + 0x4000] = st['data']


def chunk_tiles(s):
    """Render a static segment to its ordered 16-byte 2bpp VRAM tiles."""
    from font import encode
    if not s:
        return b''
    bad = [c for c in s if c not in COLUMNS]
    if bad:
        raise ValueError(f'unsupported character(s) {bad!r} in {s!r}')
    starts = []
    x = 0
    for c in s:
        starts.append((x, c))
        x += glyph(c)[0]
    out = bytearray()
    for left in range(0, width(s), 8):
        rows = [[0] * 8 for _ in range(8)]
        for i, c in starts:
            if i < left + 8 and i + glyph(c)[0] > left:
                advance, *bits = glyph(c)
                for y, b in enumerate(bits):
                    for k in range(advance - 1):
                        px = i + k - left
                        if 0 <= px < 8 and b & (128 >> k):
                            rows[y][px] = 3
        out += encode([v for row in rows for v in row])
    return bytes(out)


def encode_segment(seg, alloc, max_width=None, joined=False):
    """Encode one line/segment with no control tokens into descriptor IDs.

    joined keeps the blank column after the last letter, for text that
    continues with an inserted word.
    """
    if not seg:
        return []
    bad = [c for c in seg if c not in COLUMNS]
    if bad:
        raise ValueError(f'unsupported character(s) {bad!r} in {seg!r}')
    w = width(seg)
    if max_width is not None and w > max_width:
        raise ValueError(f'{seg!r}: {w}px, limit {max_width}')
    starts = []
    x = 0
    for c in seg:
        starts.append((x, c))
        x += glyph(c)[0]
    out = []
    for left in range(0, w + joined, 8):
        parts = [(i, c) for i, c in starts
                 if i < left + 8 and i + glyph(c)[0] > left]
        rec = bytes([(parts[0][0] - left) & 255])
        rec += b''.join(word(GLYPH_ADDR[c]) for _, c in parts)
        if len(rec) > 14:
            raise ValueError(f'record overflow for {seg!r}: {len(rec)} bytes')
        out.append(alloc.descriptor(rec))
    return out


_TOKEN = re.compile(r'\{([0-9A-Fa-f]{4})\}|\[([0-9A-Fa-f]{4})\]')

def encode_stream(text, alloc, max_width=None, joined=False):
    """Encode decoded text with {XXXX} controls into a relocated stream."""
    words = []
    pos = 0
    seg = []

    def flush(joined=False):
        if seg:
            s = ''.join(seg)
            if max_width is not None:
                # Auto-wrap check is the caller's job for long paragraphs;
                # a caller-provided limit gates explicit lines.
                pass
            words.extend(encode_segment(s, alloc, max_width, joined))
            seg.clear()

    for m in _TOKEN.finditer(text):
        seg.extend(text[pos:m.start()])
        wid = int(m.group(1) or m.group(2), 16)
        flush(wid >> 8 not in (0xE0, 0xF0))
        words.append(wid)
        if wid == 0xF000:
            pos = m.end()
            break
        pos = m.end()
    seg.extend(text[pos:])
    flush(joined)
    if not words or words[-1] != 0xF000:
        words.append(0xF000)
    return words


def stream_ref_sites(rec):
    """Return patchable (pointer_offset, bank_offset_or_None) reference sites."""
    sites = set()
    for ref in rec['refs']:
        kind = ref['kind']
        at = ref['at']
        if kind in ('event03', 'event09'):
            sites.add((at + 1, at + 3))
        elif kind == 'call':
            sites.add((at - 5, at - 2))
        elif kind in ('ptr16', 'far16'):
            sites.add((at, None))
    return sorted(sites, key=lambda x: (x[0], -1 if x[1] is None else x[1]))


def layout_cells(text, control_cells=None, default_control_cells=2):
    """Return the per-line cell counts for decoded text with control tokens."""
    control_cells = control_cells or {}
    lines = []
    cur = 0
    pos = 0
    seg = []

    def flush():
        nonlocal cur
        if seg:
            cur += (width(''.join(seg)) + 7) // 8
            seg.clear()

    for m in _TOKEN.finditer(text):
        seg.extend(text[pos:m.start()])
        flush()
        wid = int(m.group(1) or m.group(2), 16)
        if wid == 0xF000:
            lines.append(cur)
            cur = 0
            pos = m.end()
            return lines
        if wid == 0xE000:
            lines.append(cur)
            cur = 0
        else:
            cur += control_cells.get(wid, default_control_cells)
        pos = m.end()
    seg.extend(text[pos:])
    flush()
    lines.append(cur)
    return lines


def install_translations(data, streams_by_off, translations, alloc, default_width=112):
    """Relocate and link translated streams, patching event and call references."""
    for key, val in translations.items():
        off = int(key, 16) if isinstance(key, str) else int(key)
        # The encyclopedia box is 16x2 tiles; the usual event box is 14x3.
        line_width = 128 if ENCYCLOPEDIA[0] <= off < ENCYCLOPEDIA[1] else default_width
        if off not in streams_by_off:
            raise ValueError(f'unknown stream {off:06x}')
        if isinstance(val, dict):
            text = val['text']
            max_width = val.get('max_width', line_width)
            max_cells = val.get('max_cells')
            control_cells = val.get('control_cells')
            tiles = val.get('tiles')
            control_cells = ({int(k, 16): v for k, v in control_cells.items()}
                             if control_cells else None)
        else:
            text = val
            max_width = line_width
            max_cells = None
            control_cells = None
            tiles = None
        if max_cells is not None:
            cells = layout_cells(text, control_cells)
            if max(cells, default=0) > max_cells:
                raise ValueError(f'{off:06x}: line cells {cells} exceed {max_cells}')
        words = encode_stream(text, alloc, max_width=max_width)
        if tiles:
            # A label the game draws from two streams: keep only these tiles.
            words = words[:-1][tiles[0]:tiles[1]] + [0xF000]
        rec = streams_by_off[off]
        sites = stream_ref_sites(rec)
        if not sites:
            raise ValueError(f'stream {off:06x} has no patchable reference')
        if any(ref['kind'] in ('ptr16', 'far16') for ref in rec['refs']):
            addr, bank = alloc.same_bank_stream(data, rec['bank'], words)
        else:
            addr, bank = alloc.stream(words)
        patch_stream(data, rec, addr, bank)


def patch_stream(data, rec, addr, bank, site_filter=None):
    for ptr_off, bank_off in stream_ref_sites(rec):
        if site_filter and not site_filter(rec, ptr_off, bank_off):
            continue
        data[ptr_off:ptr_off + 2] = word(addr)
        if bank_off is not None:
            data[bank_off] = bank

CONTROL_TABLE_ADDRS = (
    0x29BE, 0x29C4, 0x2A50, 0x2A54, 0x2A9B, 0x2AAB, 0x2B47, 0x2B4D,
)

def install_control_tables(put, alloc, src, mapping, base=0x3E00):
    """Relocate the engine's static control tables (70/80/90/B0) to bank 0.

    mapping maps the original ROM address to translated text (or decoded text with
    controls). Each table is encoded as a normal descriptor stream ending F000;
    the engine's LD HL,<old> references in bank 0 are redirected.
    """
    pos = base
    for old in CONTROL_TABLE_ADDRS:
        if old not in mapping:
            continue
        text = mapping[old]
        words = encode_stream(text, alloc, joined=True)
        raw = b''.join(word(w) for w in words)
        if pos + len(raw) > 0x4000:
            raise ValueError('control table area overflow')
        if any(src[pos:pos + len(raw)]):
            raise ValueError(f'bank 0 control area is not empty at {pos:04x}')
        put(pos, raw, bytes(len(raw)))
        pat = b'\x21' + old.to_bytes(2, 'little')
        hit = 0
        count = 0
        while True:
            hit = src.find(pat, hit, 0x4000)
            if hit < 0:
                break
            put(hit + 1, word(pos), word(old))
            count += 1
            hit += 1
        if not count:
            raise ValueError(f'control table {old:04x} has no bank-0 reference')
        pos = (pos + len(raw) + 1) & ~1
    return pos


def install_pairs(put, alloc, pairs, base):
    """Write the A0nn word pairs: (feminine, masculine) pointers, then streams."""
    raw = bytearray()
    pointers = bytearray()
    where = {}
    for text in (t for pair in pairs for t in pair):
        if text not in where:
            where[text] = base + 4 * len(pairs) + len(raw)
            raw += b''.join(word(w) for w in encode_stream(text, alloc, joined=True))
        pointers += word(where[text])
    put(base, bytes(pointers + raw), bytes(len(pointers) + len(raw)))
    return base + len(pointers) + len(raw)

