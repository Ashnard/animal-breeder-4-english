"""Decoder and reference extractor for the game's 16-bit text/event streams."""
from pathlib import Path
import collections, json, re, struct, sys

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / 'rom/Animal Breeder 4 (Japan).gbc'
CONTROL_HIGH = {0x40, 0x50, 0x60, 0x70, 0x80, 0x90, 0xA0, 0xB0, 0xC0, 0xD0, 0xE0}
PAGE_END = 0xF000
LINE_BREAK = 0xE000

# Two-byte pointer tables whose code loads a fixed text bank that differs from
# the table's own bank: (table file offset, entries, text bank, table user).
FAR_TABLES = (
    (0x448c2, 4, 0xF8, 'exam questions'),
    (0x44989, 4, 0xF8, 'exam answers'),
    (0x38501, 12, 0xFC, 'encyclopedia habitats'),
    (0x282f9, 4, 0xFC, "Arlin's shop help"),
    (0x2901f, 3, 0xFC, 'Animal Market help'),
    (0x29c6a, 4, 0xFC, 'castle help'),
)

# Glyph codes are tile indices into the font at FF:4E4A (file offset 3FCE4A).
# 0x00 space, 0x01-0x27 punctuation/symbols, 0x2A-0x33 digits, 0x34-0x4D A-Z,
# 0x4E-0x67 a-z, 0x68-0xB7 hiragana, 0xB8-0x107 katakana, 0x113-0x12B kanji.
KANA = (
    'ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂッツヅテデトド'
    'ナニヌネノハバパヒビピフブプヘベペホボポマミムメモャヤュユョヨラリルレロワヲン'
)
CHARS = {
    0x00: ' ', 0x01: '、', 0x02: '。', 0x03: '〃', 0x04: '・', 0x05: '…',
    0x06: '：', 0x07: '；', 0x08: '？', 0x09: '！', 0x0D: '￣', 0x0E: '＿',
    0x0F: 'ー', 0x10: '／', 0x11: '～', 0x12: '゛', 0x13: '゜',
    0x14: '（', 0x15: '）', 0x16: '［', 0x17: '］', 0x18: '｛', 0x19: '｝',
    0x1A: '「', 0x1B: '」', 0x1C: '＋', 0x1D: '－', 0x1E: '＝',
    0x1F: '＜', 0x20: '＞', 0x21: '￥', 0x22: '＄', 0x23: '％',
    0x24: '＃', 0x25: '＆', 0x26: '＊', 0x27: '☆',
    0x113: '❖', 0x114: '♡', 0x115: '王', 0x116: '何', 0x117: '科',
    0x118: '💦', 0x119: '型', 0x11A: '月', 0x11B: '国', 0x11C: '今',
    0x11D: '才', 0x11E: '子', 0x11F: '週', 0x120: '女', 0x121: '小',
    0x122: '上', 0x123: '人', 0x124: '太', 0x125: '体', 0x126: '大',
    0x127: '男', 0x128: '中', 0x129: '日', 0x12A: '年', 0x12B: '力',
}
for _i, _c in enumerate(KANA):
    _o = ord(_c)
    CHARS[0x68 + _i] = chr(_o - 0x60) if 0x30A1 <= _o <= 0x30F6 else _c
    CHARS[0xB8 + _i] = _c
for _d in range(10):
    CHARS[0x2A + _d] = chr(ord('0') + _d)
for _i in range(26):
    CHARS[0x34 + _i] = chr(ord('A') + _i)
    CHARS[0x4E + _i] = chr(ord('a') + _i)
REVERSE = {c: code for code, c in CHARS.items()}
assert len(REVERSE) == len(CHARS)


def valid_word(w):
    return 0 <= w <= 0x130 or (w >> 8) in CONTROL_HIGH or w == PAGE_END


def decode_words(words):
    out = []
    for w in words:
        if w == PAGE_END:
            break
        if w == LINE_BREAK:
            out.append('{E000}')
        elif (w >> 8) in CONTROL_HIGH:
            out.append(f'{{{w:04X}}}')
        elif w in CHARS:
            out.append(CHARS[w])
        else:
            out.append(f'[{w:04X}]')
    return ''.join(out)


_TOKEN = re.compile(r'\{([0-9A-Fa-f]{4})\}|\[([0-9A-Fa-f]{4})\]')
def encode_text(text):
    words = []
    pos = 0
    for m in _TOKEN.finditer(text):
        for c in text[pos:m.start()]:
            words.append(REVERSE[c])
        words.append(int(m.group(1) or m.group(2), 16))
        pos = m.end()
    for c in text[pos:]:
        words.append(REVERSE[c])
    return words


def read_text(rom, off, max_words=300):
    if off < 0 or off + 2 > len(rom):
        return None
    words = []
    for i in range(max_words):
        if off + 2 * i + 2 > len(rom):
            return None
        w = struct.unpack_from('<H', rom, off + 2 * i)[0]
        if w == PAGE_END:
            words.append(w)
            return words
        if not valid_word(w):
            return None
        words.append(w)
    return None


def nonblank(words):
    return sum(1 for w in words[:-1]
               if w != 0 and w not in (0x0D, 0x04)
               and ((w <= 0x130) and (w >> 8) not in CONTROL_HIGH))


def extract(rom):
    """Return every text stream referenced by event records, calls or data triples."""
    streams = collections.defaultdict(lambda: {'refs': []})

    def add(off, kind, loc, min_glyphs=2, **meta):
        words = read_text(rom, off)
        if not words or nonblank(words) < min_glyphs:
            return False
        rec = streams[off]
        rec['off'] = off
        rec['bank'] = off // 0x4000
        rec['addr'] = off if rec['bank'] == 0 else 0x4000 + off % 0x4000
        rec['words'] = words
        ref = {'kind': kind, 'at': loc}
        ref.update(meta)
        rec['refs'].append(ref)
        return True

    # Ten-byte event commands: opcode 03/09, pointer, bank, then six parameters.
    # Real commands always have a zero first parameter byte; requiring it
    # rejects accidental 03/09 opcodes inside compressed graphics/data.
    for i in range(len(rom) - 10):
        op = rom[i]
        if op not in (3, 9) or rom[i + 4] != 0:
            continue
        addr = rom[i + 1] | (rom[i + 2] << 8)
        bank = rom[i + 3]
        if bank == 0 or not (0x4000 <= addr <= 0x7FFF):
            continue
        off = bank * 0x4000 + (addr - 0x4000)
        add(off, f'event{op:02X}', i, params=rom[i + 4:i + 10].hex())

    # Direct calls to the text engine at 0x2845 with immediate register args.
    i = 0
    while True:
        i = rom.find(b'\xcd\x45\x28', i)
        if i < 0:
            break
        m = re.search(rb'\x3e(.)\x01(..)\x11(..)$', rom[i - 12:i], re.S)
        if m:
            ptr = int.from_bytes(m.group(2), 'little')
            bank = m.group(3)[0]
            box = m.group(3)[1]
            off = bank * 0x4000 + (ptr - 0x4000) if bank else ptr
            add(off, 'call', i, min_glyphs=1, box=box, clear=m.group(1)[0])
        i += 1

    for table, count, bank, _ in FAR_TABLES:
        for at in range(table, table + 2 * count, 2):
            ptr = rom[at] | (rom[at + 1] << 8)
            if not add(bank * 0x4000 + (ptr - 0x4000), 'far16', at):
                raise ValueError(f'far table entry {at:06x} is not text')

    # Same-bank two-byte pointer tables (item descriptions, status labels,
    # job names, etc.). Require a run of at least three pointer entries to
    # avoid accidental 16-bit values inside code or graphics.
    base_intervals = collections.defaultdict(list)
    for rec in list(streams.values()):
        base_intervals[rec['bank']].append((rec['off'], rec['off'] + 2 * len(rec['words'])))

    def in_stream(off):
        bank = off // 0x4000
        return any(a <= off < z for a, z in base_intervals.get(bank, ()))

    def valid_ptr(at):
        if at < 0 or at + 2 > len(rom):
            return None
        bank = at // 0x4000
        if bank == 0:
            return None
        ptr = rom[at] | (rom[at + 1] << 8)
        if not (0x4000 <= ptr <= 0x7FFF):
            return None
        off = bank * 0x4000 + (ptr - 0x4000)
        if 0x5C9D8 <= off < 0x5CF7A:  # species names handled by species.py
            return None
        if off in streams or in_stream(off):
            return None
        words = read_text(rom, off)
        if not words or nonblank(words) < 2 or len(words) > 120:
            return None
        if words[0] in (0, 0x0D):
            return None
        if off >= 2:
            prev = struct.unpack_from('<H', rom, off - 2)[0]
            if prev != PAGE_END and valid_word(prev):
                return None
        return off

    hits = {}
    for at in range(len(rom) - 2):
        off = valid_ptr(at)
        if off is not None:
            hits[at] = off
    seen = set()
    for at in sorted(hits):
        if at in seen:
            continue
        run = [at]
        p = at + 2
        while p in hits:
            run.append(p)
            p += 2
        seen.update(run)
        if len(run) < 3:
            continue
        for p in run:
            add(hits[p], 'ptr16', p)

    result = []
    for off in sorted(streams):
        rec = streams[off]
        rec['text'] = decode_words(rec['words'])
        result.append(rec)
    return result


def check(rom=None):
    rom = rom or ROM.read_bytes()
    streams = extract(rom)
    for rec in streams:
        assert rec['words'][-1] == PAGE_END
        assert all(valid_word(w) for w in rec['words']), (rec['off'], rec['words'])
        assert encode_text(rec['text']) + [PAGE_END] == rec['words'], (rec['off'], rec['text'])
    # Every font glyph code used by the corpus must have a stable token.
    for rec in streams:
        for w in rec['words'][:-1]:
            if w == LINE_BREAK or (w >> 8) in CONTROL_HIGH:
                assert f'{{{w:04X}}}' in rec['text'] or w == LINE_BREAK
    counts = collections.Counter()
    for rec in streams:
        for ref in rec['refs']:
            counts[ref['kind']] += 1
    print(f'{len(streams)} streams / {sum(len(r["words"]) for r in streams)} words / {dict(counts)}')
    return streams


if __name__ == '__main__':
    streams = check()
    if '--dump' in sys.argv:
        out = Path(sys.argv[sys.argv.index('--dump') + 1])
        out.write_text(json.dumps(streams, ensure_ascii=False, indent=1), encoding='utf8')
        print(out)
