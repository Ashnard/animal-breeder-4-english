"""Build a diagnostic ROM with every referenced text stream replaced by a short marker."""
from pathlib import Path
import sys
from font import width
from build import build, OUT, SOURCE, ROOT
from text import extract
from general import Allocator, encode_stream, patch_stream, stream_ref_sites

ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
MARKER_WIDTH = 16  # two proportional marker characters fit the narrowest 2-tile boxes


def marker_code(index):
    if index >= len(ALPHABET) * len(ALPHABET):
        raise ValueError('too many streams for two-character markers')
    return ALPHABET[index // len(ALPHABET)] + ALPHABET[index % len(ALPHABET)]


def make_marker(rebuild=True):
    if rebuild:
        build()
    src = SOURCE.read_bytes()
    data = bytearray(OUT.read_bytes())
    streams = extract(src)
    alloc = Allocator(bytes(data))
    rows = []
    for idx, rec in enumerate(streams):
        if not stream_ref_sites(rec) or any(ref['kind'] in ('ptr16', 'far16') for ref in rec['refs']):
            continue
        code = marker_code(idx)
        if width(code) > MARKER_WIDTH:
            raise ValueError(f'marker {code} is {width(code)}px')
        words = encode_stream(code, alloc, max_width=MARKER_WIDTH)
        if words[-1] != 0xF000:
            raise AssertionError('marker stream missing terminator')
        addr, bank = alloc.stream(words)
        patch_stream(data, rec, addr, bank)
        rows.append((rec['off'], rec['bank'], rec['addr'], code))
    alloc.apply(data)
    data[0x14e:0x150] = bytes(2)
    data[0x14e:0x150] = (sum(data) & 65535).to_bytes(2, 'big')
    out = ROOT / 'work/marker.gbc'
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(data)
    table = ROOT / 'work/marker_map.tsv'
    table.write_text('offset\tbank\taddr\tmarker\n' + '\n'.join(
        f'{o:06x}\t{b:02x}\t{a:04x}\t{c}' for o, b, a, c in rows) + '\n', encoding='utf8')
    print(f'{len(rows)} marker streams / {alloc.stats}')
    return out


if __name__ == '__main__':
    print(make_marker('--no-build' not in sys.argv))
