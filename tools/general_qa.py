"""Cold-boot checks for general descriptor banks, controls and marker output."""
from pathlib import Path
import struct, sys
from font import width, glyph, encode, COLUMNS
from build import build, OUT, SOURCE, ROOT
from boot import session
from qa import PLAYER, expected
from general import Allocator, encode_stream
from marker import make_marker
from text import extract

ROUTE = ','.join(PLAYER.split(',')[:14])  # stop on the first prologue page


def chunk_tiles(s):
    if not s:
        return b''
    if any(c not in COLUMNS for c in s):
        raise ValueError(s)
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
                for y, b in enumerate(bits, 1):
                    for k in range(advance - 1):
                        px = i + k - left
                        if 0 <= px < 8 and b & (128 >> k):
                            rows[y][px] = 3
        out += encode([v for row in rows for v in row])
    return bytes(out)


def make_general_test():
    data = bytearray(OUT.read_bytes())
    alloc = Allocator(bytes(data))
    # Leave one record slot free in the first pool bank so the text's first
    # chunk uses that bank and its remaining records spill into a second bank.
    for i in range(255):
        alloc.descriptor(struct.pack('<H', i + 1) + bytes([0x80]) * 13)
    text = 'Second {8000} bank.'
    words = encode_stream(text, alloc, max_width=112)
    from general import CONTROL_HIGH
    banks = sorted({w >> 8 for w in words if w < 0xF000 and (w >> 8) not in CONTROL_HIGH})
    if len(banks) < 2:
        raise AssertionError(f'expected two descriptor banks, got {banks}')
    addr, bank = alloc.stream(words)
    alloc.apply(data)
    data[0x3e4010:0x3e4012] = struct.pack('<H', addr)
    data[0x3e4012] = bank
    data[0x14e:0x150] = bytes(2)
    data[0x14e:0x150] = (sum(data) & 65535).to_bytes(2, 'big')
    path = ROOT / 'work/general.gbc'
    path.write_bytes(data)
    return path, banks


def run_rom(path):
    rel = Path(path).resolve().relative_to(Path.cwd().resolve())
    with session(rel) as call:
        for step in ROUTE.split(','):
            key, _, frames = step.rpartition(':')
            if key:
                call('input.press', keys=key, frames=4)
            call('run.frames', n=int(frames))
        vram = bytes.fromhex(call('mem.read', region='vram', offset=0, len=16384)['data'])
        wram = bytes.fromhex(call('mem.read', region='wram', offset=0, len=32768)['data'])
    return vram, wram


def check():
    build()
    path, banks = make_general_test()
    vram, wram = run_rom(path)
    d01c = wram[0x101c]
    phrase = 'girl' if d01c == 0 else 'boy'
    want = chunk_tiles('Second ') + chunk_tiles(phrase) + chunk_tiles(' bank.')
    want = want.ljust(224, b'\0')
    got = vram[0x3400:0x3400 + 224]
    if got != want:
        raise AssertionError(('general multi-bank/control page mismatch', [hex(b) for b in banks], phrase))
    print(f'PASS: general renderer across banks {[hex(b) for b in banks]} with control 8000 -> {phrase!r}')

    marker = make_marker(False)
    vram, wram = run_rom(marker)
    rows = {}
    for line in (ROOT / 'work/marker_map.tsv').read_text(encoding='utf8').splitlines()[1:]:
        off, bank, addr, code = line.split('\t')
        rows[int(off, 16)] = code
    want = expected(rows[0x3e4366])
    got = vram[0x3400:0x3400 + len(want)]
    if got != want:
        raise AssertionError(('marker page mismatch', rows[0x3e4366]))
    print(f'PASS: marker build page 1 renders {rows[0x3e4366]!r}')


if __name__ == '__main__':
    check()
