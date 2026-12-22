"""Batch split/check/merge helpers for the English translation corpus."""
from pathlib import Path
import collections, json, re, sys
from font import COLUMNS, width
from text import ROM, extract

_streams = None
_controls = None

def stream_map():
    global _streams
    if _streams is None:
        _streams = {f'{r["off"]:06x}': r for r in extract(ROM.read_bytes())}
    return _streams

def control_widths():
    global _controls
    if _controls is None:
        controls = json.loads((ROOT / 'controls.json').read_text(encoding='utf8'))
        widths = {}
        for hi, keys in {0x70: ('29c4', '29be'), 0x40: ('29be', '29c4'),
                         0x80: ('2a50', '2a54'), 0x90: ('2a9b', '2aab'),
                         0xA0: ('2af6', '2afe'), 0xB0: ('2b47', '2b4d')}.items():
            widths[hi] = max((width(controls[k]) + 7) // 8 for k in keys)
        for hi in (0x50, 0xC0, 0xD0):
            widths[hi] = 6
        widths[0x60] = 5  # number
        _controls = widths
    return _controls

def line_cells(s):
    widths = control_widths()
    total = 0
    pos = 0
    for m in CONTROL.finditer(s):
        seg = s[pos:m.start()]
        if seg:
            total += (width(seg) + 7) // 8
        w = int(m.group(1), 16)
        if w != 0xE000:
            total += widths.get(w >> 8, 2)
        pos = m.end()
    seg = s[pos:]
    if seg:
        total += (width(seg) + 7) // 8
    return total

def event_line_cells(en):
    return [line_cells(x) for x in en.split('{E000}')]

ROOT = Path(__file__).resolve().parents[1]
TL = ROOT / 'work/tl'
TOKEN = re.compile(r'\{[0-9A-Fa-f]{4}\}|\[[0-9A-Fa-f]{4\}\]')
CONTROL = re.compile(r'\{([0-9A-Fa-f]{4})\}')
# Encyclopedia entries use a 16x2-tile box; the event box is 14x3.
ENTRIES = range(0x3EEDB3, 0x3F3599)
HABITATS = range(0x3F0000, 0x3F046B)


def box(idhex):
    off = int(idhex, 16)
    return (16, 2) if off in ENTRIES and off not in HABITATS else (14, 3)


BATCHES = [
    ('b000', [0x01, 0x0A, 0x0C, 0x0D, 0x15, 0x17, 0x19, 0x1B, 0xFD]),
    ('b001', None), ('b002', None),  # bank FC halves
    ('b003', None), ('b004', None),  # F4
    ('b005', None), ('b006', None),  # F5
    ('b007', None), ('b008', None),  # F6
    ('b009', None), ('b010', None),  # F7
    ('b011', None), ('b012', None),  # F8
    ('b013', None), ('b014', None),  # F9
    ('b015', None), ('b016', None),  # FA
    ('b017', None), ('b018', None),  # FB
]
BANK_BATCHES = {0xFC: ('b001', 'b002'), 0xF4: ('b003', 'b004'),
                0xF5: ('b005', 'b006'), 0xF6: ('b007', 'b008'),
                0xF7: ('b009', 'b010'), 0xF8: ('b011', 'b012'),
                0xF9: ('b013', 'b014'), 0xFA: ('b015', 'b016'),
                0xFB: ('b017', 'b018')}


def batch_map():
    streams = extract(ROM.read_bytes())
    mapping = collections.defaultdict(list)
    small = set(BATCHES[0][1])
    for rec in sorted(streams, key=lambda r: r['off']):
        if rec['bank'] in small:
            mapping['b000'].append(rec)
        elif rec['bank'] in BANK_BATCHES:
            first, second = BANK_BATCHES[rec['bank']]
            group = [r for r in streams if r['bank'] == rec['bank']]
            second_half = {r['off'] for r in sorted(group, key=lambda r: r['off'])[len(group)//2:]}
            mapping[second if rec['off'] in second_half else first].append(rec)
    return mapping


def split():
    TL.mkdir(parents=True, exist_ok=True)
    mapping = batch_map()
    for name, items in mapping.items():
        lines = ['id\tjp']
        for rec in items:
            lines.append(f"{rec['off']:06x}\t{rec['text']}")
        (TL / f'{name}.tsv').write_text('\n'.join(lines) + '\n', encoding='utf8')
        print(f'{name}: {len(items)} streams, {sum(len(r["text"]) for r in items)} chars')


def export():
    """Rewrite the batch files from the corpus and translations.json."""
    split()
    data = json.loads((ROOT / 'translations.json').read_text(encoding='utf8'))
    for name, items in batch_map().items():
        lines = ['id\ten']
        for rec in items:
            val = data[f"{rec['off']:06x}"]
            lines.append(f"{rec['off']:06x}\t{val['text'] if isinstance(val, dict) else val}")
        (TL / f'{name}.en.tsv').write_text('\n'.join(lines) + '\n', encoding='utf8')


def load_tsv(path):
    rows = []
    lines = path.read_text(encoding='utf8').splitlines()
    if not lines or lines[0] != 'id\tjp' and lines[0] != 'id\ten':
        if lines and lines[0].split('\t') == ['id', 'jp']:
            pass
        elif lines and lines[0].split('\t') == ['id', 'en']:
            pass
        else:
            raise ValueError(f'{path}: bad header')
    for line in lines[1:]:
        if not line.strip():
            continue
        parts = line.split('\t')
        if len(parts) != 2:
            raise ValueError(f'{path}: expected 2 columns: {line!r}')
        rows.append((parts[0], parts[1]))
    return rows


def check_batch(name, quiet=False):
    src = TL / f'{name}.tsv'
    out = TL / f'{name}.en.tsv'
    if not out.exists():
        raise ValueError(f'{out} missing')
    inp = load_tsv(src)
    got = load_tsv(out)
    if [a for a, _ in inp] != [a for a, _ in got]:
        raise ValueError(f'{name}: id order/set mismatch')
    for (idhex, jp), (id2, en) in zip(inp, got):
        if id2 != idhex:
            raise ValueError(f'{name}: id mismatch {idhex} != {id2}')
        if not en.strip():
            raise ValueError(f'{name}: {idhex}: empty translation')
        for ch in en:
            if ch != '\t' and ch not in COLUMNS and ch not in '{}0123456789ABCDEFabcdef[]':
                raise ValueError(f'{name}: {idhex}: unsupported char {ch!r} in {en!r}')
        # Plain text must be directly encodable; tokens are validated separately.
        for m in TOKEN.finditer(en):
            tok = m.group(0)
            if tok.startswith('{'):
                w = int(tok[1:5], 16)
                if w not in (0xF000,) and not (w >> 8) in {0x40,0x50,0x60,0x70,0x80,0x90,0xA0,0xB0,0xC0,0xD0,0xE0}:
                    raise ValueError(f'{name}: {idhex}: bad control token {tok}')
            else:
                raise ValueError(f'{name}: {idhex}: brace token {tok} not allowed in translation')
        plain = TOKEN.sub('', en)
        bad = [c for c in plain if c not in COLUMNS]
        if bad:
            raise ValueError(f'{name}: {idhex}: unsupported characters {bad!r}')
        # Word order differs in English, and "I" ({A000}) is written out.
        jp_ctrl = sorted(m.group(1).upper() for m in CONTROL.finditer(jp)
                         if int(m.group(1), 16) not in (0xA000, 0xE000))
        en_ctrl = sorted(m.group(1).upper() for m in CONTROL.finditer(en)
                         if int(m.group(1), 16) not in (0xA000, 0xE000, 0xF000))
        if jp_ctrl != en_ctrl:
            raise ValueError(f'{name}: {idhex}: control tokens differ: {jp_ctrl} != {en_ctrl}')
        # Check every static segment between controls/line breaks.
        cols, rows = box(idhex)
        limit = cols * 8
        pos = 0
        for m in TOKEN.finditer(en):
            seg = en[pos:m.start()]
            if seg and width(seg) > limit:
                raise ValueError(f'{name}: {idhex}: line segment {seg!r} is {width(seg)}px > {limit}px')
            pos = m.end()
        seg = en[pos:]
        if seg and width(seg) > limit:
            raise ValueError(f'{name}: {idhex}: line segment {seg!r} is {width(seg)}px > {limit}px')
        rec = stream_map().get(idhex)
        if rec and any(ref['kind'] in ('event03', 'event09') for ref in rec['refs']):
            cells = event_line_cells(en)
            if len(cells) > rows or max(cells) > cols:
                raise ValueError(f'{name}: {idhex}: {cols}x{rows} box overflow: {cells} in {en!r}')
    if not quiet:
        print(f'PASS {name}: {len(got)} streams')


def check(names):
    for name in names:
        check_batch(name)


def merge(names):
    streams = {f'{r["off"]:06x}': r for r in extract(ROM.read_bytes())}
    path = ROOT / 'translations.json'
    data = json.loads(path.read_text(encoding='utf8'))
    for name in names:
        check_batch(name)
        for idhex, en in load_tsv(TL / f'{name}.en.tsv'):
            if idhex not in streams:
                raise ValueError(f'unknown stream id {idhex}')
            if isinstance(data.get(idhex), dict):
                data[idhex]['text'] = en  # keep the tile split
            else:
                data[idhex] = en
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf8', newline='\n')
    print(f'wrote {path}: {len(data)} / {len(streams)} streams')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'split'
    args = sys.argv[2:]
    if cmd == 'split':
        split()
    elif cmd == 'export':
        export()
    elif cmd == 'check':
        check(args or [n for n, _ in BATCHES])
    elif cmd == 'merge':
        merge(args or [n for n, _ in BATCHES])
    else:
        raise SystemExit('usage: batches.py split|export|check|merge [bNNN ...]')
