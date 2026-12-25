"""Render every translated stream with live names and compare the exact pixels.

A diagnostic ROM replaces the naming screen with a loop that prints whatever
stream the test asks for. The script is split between a few emulators.
"""
import json, re, sys
from concurrent.futures import ThreadPoolExecutor
from build import build, OUT, ROOT, SOURCE
from gameplay_qa import emu
from general import chunk_tiles, stream_ref_sites, ENCYCLOPEDIA
from vwf import NAME_CODES, word
import text

CODES = {c: i for i, c in NAME_CODES.items()}
BOX = 0x3400  # VRAM dump offset of the text box
PAIRS = [('Willie', 'Max'), ('Al', 'iiiiii'), ('WWWWWW', 'Mm-ñ♡☆'), ('A', 'j'), ('R2 D2', 'Fluffy')]
NUMBERS = (2500, 0, 60000, 17, 111)


def words(name):
    return b''.join(word(CODES[c]) for c in name) + word(0xF000)


def make():
    data = bytearray(OUT.read_bytes())
    code = bytes.fromhex("""
        f3 af e0 40
        3e 01 01 14 00 11 03 0e cd 12 28
        3e 02 01 14 00 11 03 10 cd 12 28
        fa 00 d9 b7 28 fa
        fa 01 d9 4f fa 02 d9 47 fa 03 d9 5f fa 04 d9 57 3e 01 cd 45 28
        af ea 00 d9 18 e2
    """)
    assert not any(data[0x2e940:0x2e940 + len(code)])
    data[0x2e940:0x2e940 + len(code)] = code
    data[0x2c000:0x2c003] = bytes.fromhex('c3 40 69')
    data[0x14e:0x150] = bytes(2)
    data[0x14e:0x150] = (sum(data) & 65535).to_bytes(2, 'big')
    path = ROOT / 'work/names.gbc'
    path.write_bytes(data)
    return path.relative_to(ROOT)


def load_cases():
    rom, src = OUT.read_bytes(), SOURCE.read_bytes()
    streams = {r['off']: r for r in text.extract(src)}
    script = json.loads((ROOT / 'translations.json').read_text(encoding='utf8'))
    controls = json.loads((ROOT / 'controls.json').read_text(encoding='utf8'))
    first = {0x70: ('29c4', '29be'), 0x40: ('29be', '29c4'), 0x80: ('2a50', '2a54'),
             0x90: ('2a9b', '2aab'), 0xB0: ('2b47', '2b4d')}
    cases = []
    for key, value in script.items():
        if isinstance(value, dict) and value.get('tiles'):
            continue
        body = value['text'] if isinstance(value, dict) else value
        rec = streams[int(key, 16)]
        if re.search(r'\[[0-9A-F]{4}\]', body):
            continue
        ptr, bank = stream_ref_sites(rec)[0]
        bank = rec['bank'] if bank is None else rom[bank]
        named = bool(re.search(r'\{(C0|D0|50|60)..\}', body))
        cases.append((key, body, rom[ptr:ptr + 2] + bytes([bank]), named))
    return cases, controls, first


def render(path, cases, controls, first):
    done = 0
    problems = []
    with emu(path) as call:
        for route in ((None, 540), ('start', 60), ('a', 60), ('a', 120)):
            if route[0]:
                call('input.press', keys=route[0], frames=4)
            call('run.frames', n=route[1])
        for n, (player, pet) in enumerate(PAIRS):
            sex = n & 1
            call('mem.write', addr=0xD01C, data=f'{sex:02x}')
            call('mem.write', addr=0xC1D6, data=NUMBERS[n].to_bytes(2, 'little').hex())
            for addr, name in ((0xD00E, player), (0xD0BC, pet), (0xC1E4, pet)):
                call('mem.write', addr=addr, data=words(name).hex())
            # Direct prints of WRAM names (bank FE), then the script.
            todo = [('direct', '{C000}', word(0xD00E) + b'\xfe', True),
                    ('direct', '{D000}', word(0xD0BC) + b'\xfe', True)]
            for key, body, where, named in todo + cases:
                if n and not named and not re.search(r'\{[4789AB]0..\}', body):
                    continue  # static text needs one pass only
                def fill(m):
                    hi = int(m.group(1)[:2], 16)
                    if hi == 0xA0:
                        return controls['pairs'][int(m.group(1)[2:], 16)][sex]
                    return {0xC0: player, 0xD0: pet, 0x50: pet, 0x60: str(NUMBERS[n])}.get(hi) or (
                        m.group(0) if hi >= 0xE0 else controls[first[hi][sex]])
                lines = re.sub(r'\{(\w{4})\}', fill, body).split('{F000}')[0].split('{E000}')
                wide = key != 'direct' and ENCYCLOPEDIA[0] <= int(key, 16) < ENCYCLOPEDIA[1]
                cells = 16 if wide else 14
                call('mem.write', addr=0xD901, data=(where + bytes([2 if wide else 1])).hex())
                call('mem.write', addr=0xD900, data='01')
                for _ in range(40):
                    call('run.frames', n=1)
                    if call('mem.read', addr=0xD900, len=1)['data'] == '00':
                        break
                else:
                    raise AssertionError(f'{key} never finished')
                vram = bytes.fromhex(call('mem.read', region='vram', offset=BOX, len=0x300)['data'])
                for row, line in enumerate(lines[:3]):
                    want = chunk_tiles(line)
                    got = vram[row * 256:row * 256 + cells * 16]
                    if len(want) > cells * 16:
                        problems.append((key, 'too wide', len(want) // 16, line))
                    elif got != want.ljust(cells * 16, b'\0'):
                        problems.append((key, 'pixels', row, line))
                done += 1
    return done, problems


def check(jobs=6):
    cases, controls, first = load_cases()
    path = make()
    with ThreadPoolExecutor(jobs) as pool:
        parts = list(pool.map(lambda i: render(path, cases[i::jobs], controls, first), range(jobs)))
    done = sum(n for n, _ in parts)
    problems = [p for _, part in parts for p in part]
    for p in problems[:40]:
        print(*p)
    if problems:
        raise SystemExit(f'FAIL: {len(problems)} lines of {done} renders')
    print(f'PASS: {done} renders match proportional text exactly')


if __name__ == '__main__':
    if '--cached' not in sys.argv:
        build()
    check()
