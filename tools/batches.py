"""Check, wrap and merge the Spanish script.

Write lines of "id<TAB>text" in work/tl/bNNN.es.txt and run fit: it breaks the
words into lines, checks the box and stores the result in translations.json.
| forces a line break. {C} and {D} are the player's and the pet's names, {J} a
word the game fills in (a job, species or illness) and {N} a number. <o>, <el>
and so on change with the player; controls.json lists the pairs.
"""
from pathlib import Path
import collections, json, re, sys
from font import COLUMNS, width
from text import ROM, extract
from general import CONTROL_HIGH

_streams = None
_controls = None

def stream_map():
    global _streams
    if _streams is None:
        _streams = {f'{r["off"]:06x}': r for r in extract(ROM.read_bytes())}
    return _streams

def load_controls():
    return json.loads((ROOT / 'controls.json').read_text(encoding='utf8'))

def control_widths():
    """Every width in pixels a control can take, with its trailing column."""
    global _controls
    if _controls is None:
        controls = load_controls()
        widths = {}
        for hi, keys in {0x70: ('29c4', '29be'), 0x40: ('29be', '29c4'),
                         0x80: ('2a50', '2a54'), 0x90: ('2a9b', '2aab'),
                         0xB0: ('2b47', '2b4d')}.items():
            widths[hi] = {width(controls[k]) + 1 for k in keys}
        for n, pair in enumerate(controls['pairs']):
            widths[0xA000 + n] = {width(s) + 1 for s in pair}
        widths[0xC0] = widths[0xD0] = set(range(2, 41))  # six of all but the widest letters
        widths[0x50] = set(range(8, 66))  # a species name fills eight tiles
        widths[0x60] = set(range(4, 26))  # five digits
        _controls = widths
    return _controls


def line_tiles(s, runtime=None):
    """The most tiles a line can take; runtime replaces the width of {5000}.

    Every word and the text after it start in a tile of their own and are then
    shifted left, so each takes as many tiles as it would alone.
    """
    widths = control_widths()
    ends, most, pos = {0}, 0, 0
    for m in [*CONTROL.finditer(s), None]:
        part = s[pos:m.start() if m else len(s)]
        if part:
            w = width(part)
            most = max(most, *(-(-x // 8) - (-(w + bool(m)) // 8) for x in ends))
            ends = {x + w + 1 for x in ends}
        if m is None:
            return most
        word = int(m.group(1), 16)
        words = set(range(8, runtime + 1)) if runtime and word == 0x5000 else widths.get(word) or widths[word >> 8]
        most = max(most, *(-(-x // 8) - (-(w - 1) // 8) for x in ends for w in words))
        ends = {x + w for x in ends for w in words}
        pos = m.end()


ROOT = Path(__file__).resolve().parents[1]
TL = ROOT / 'work/tl'
TOKEN = re.compile(r'\{[0-9A-Fa-f]{4}\}|\[[0-9A-Fa-f]{4}\]')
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


def export():
    """Write the Japanese and the current translation of every batch."""
    TL.mkdir(parents=True, exist_ok=True)
    data = json.loads((ROOT / 'translations.json').read_text(encoding='utf8'))
    for name, items in batch_map().items():
        for suffix, get in (('jp.tsv', lambda key, rec: rec['text']),
                            ('current.tsv', lambda key, rec: data[key]['text'] if isinstance(data[key], dict) else data[key])):
            rows = [f"{rec['off']:06x}\t{get(f'{rec['off']:06x}', rec)}\n" for rec in items]
            (TL / f'{name}.{suffix}').write_text(''.join(rows), encoding='utf8', newline='\n')
        print(f'{name}: {len(items)} streams')


SHORT = {'{C}': '{C000}', '{D}': '{D000}', '{J}': '{5000}', '{N}': '{6000}', '|': '{E000}'}


def expand(text):
    """Turn the shorthand of the .es.txt files into control tokens."""
    for n, (_, masculine) in enumerate(load_controls()['pairs']):
        text = text.replace(f'<{masculine}>', f'{{A0{n:02X}}}')
    for short, token in SHORT.items():
        text = text.replace(short, token)
    if '<' in text or '>' in text:
        raise ValueError(f'unknown word pair in {text!r}')
    return text


def runtime_width(idhex):
    """{5000} holds a job or illness (up to 80 px) or a species (64 px)."""
    return 81 if idhex in LONG_WORDS else None


LONG_WORDS = {'3e0070', '3e01f0', '3e035f', '3e6134', '3e9e04', '3ea179', '3ea31f', '3ea407', '3ea4ca'}


def wrap(idhex, text):
    """Break a paragraph into the fewest lines, keeping forced breaks."""
    cols = box(idhex)[0]
    lines = []
    for part in text.split('{E000}'):
        line = ''
        for piece in re.split(r'(?<=[^ ]) (?=[^ ])', part):
            longer = f'{line} {piece}' if line else piece
            if line and line_tiles(longer, runtime_width(idhex)) > cols:
                lines.append(line)
                line = piece
            else:
                line = longer
        lines.append(line)
    return '{E000}'.join(lines)


def problems(idhex, jp, es):
    """Everything wrong with one translated stream."""
    if not es.strip():
        return ['empty']
    out = []
    pairs = len(load_controls()['pairs'])
    for m in CONTROL.finditer(es):
        w = int(m.group(1), 16)
        if w >> 8 not in CONTROL_HIGH or w >> 8 == 0xA0 and w & 255 >= pairs:
            out.append(f'bad control {m.group(0)}')
    bad = sorted({c for c in TOKEN.sub('', es) if c not in COLUMNS})
    if bad:
        out.append(f'unsupported characters {bad}')
        return out
    # Word order differs, and "I" ({A000} in Japanese) is written out.
    counts = [sorted(m.group(1).upper() for m in CONTROL.finditer(s) if m.group(1)[:2].upper() not in ('A0', 'E0', 'F0'))
              for s in (jp, es)]
    if counts[0] != counts[1]:
        out.append(f'controls differ: {counts[0]} {counts[1]}')
    cols, rows = box(idhex)
    lines = es.split('{E000}')
    rec = stream_map().get(idhex)
    event = rec and any(ref['kind'] in ('event03', 'event09') for ref in rec['refs'])
    if event and len(lines) > rows:
        out.append(f'{len(lines)} lines, box has {rows}')
    for line in lines:
        if (n := line_tiles(line, runtime_width(idhex))) > cols:
            out.append(f'{n} tiles of {cols}: {line}')
    return out


def fit(names):
    """Wrap work/tl/*.es.txt and store every line that passes the checks."""
    path = ROOT / 'translations.json'
    data = json.loads(path.read_text(encoding='utf8'))
    done = failed = 0
    for name in names or sorted(p.name.split('.')[0] for p in TL.glob('*.es.txt')):
        for line in (TL / f'{name}.es.txt').read_text(encoding='utf8').splitlines():
            if not line.strip() or line.startswith('#'):
                continue
            idhex, text = line.split('\t')
            try:
                es = wrap(idhex, expand(text))
                found = problems(idhex, stream_map()[idhex]['text'], es)
            except (KeyError, ValueError) as e:
                es, found = text, [repr(e)]
            if found:
                failed += 1
                print(name, idhex, '; '.join(found), '\n   ', es.replace('{E000}', ' | '))
                continue
            done += 1
            if isinstance(data.get(idhex), dict):
                data[idhex]['text'] = es
            else:
                data[idhex] = es
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf8', newline='\n')
    print(f'{done} lines stored, {failed} to fix')


def check():
    """Check every stored line."""
    data = json.loads((ROOT / 'translations.json').read_text(encoding='utf8'))
    failed = 0
    for idhex, rec in stream_map().items():
        value = data[idhex]
        found = problems(idhex, rec['text'], value['text'] if isinstance(value, dict) else value)
        failed += bool(found)
        if found:
            print(idhex, '; '.join(found))
    if failed:
        raise SystemExit(f'{failed} streams with problems')
    print(f'PASS: {len(data)} streams')


if __name__ == '__main__':
    cmd, *args = sys.argv[1:] or ['check']
    if cmd == 'export':
        export()
    elif cmd == 'fit':
        fit(args)
    elif cmd == 'check':
        check()
    else:
        raise SystemExit('usage: batches.py export | fit [bNNN ...] | check')
