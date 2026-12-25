"""Spanish versions of whole pictures: title logo, credits, letter, signs...

These screens are one tile sheet plus one or more maps. repaint() draws a
screen into a pixel buffer, lets a function change it, and stores the cells that
changed, reusing the tiles that only the Japanese text needed.
"""
from math import cos, radians, sin
from font import COLUMNS
from graphics_labels import (canvas, decode_tile, draw_mask, encode_tile,
                             place_text, slice_tiles, text_bitmap)
from lettering import fill_specks, outlined, paint, place, relief


def at(bank, address):
    return bank * 0x4000 + address - 0x4000


def vram(tile):
    """Background tile number to its position in VRAM ($8800 addressing)."""
    return tile if tile >= 0x80 else tile + 0x100


def flip(px, attr):
    if attr & 0x20:
        px = [row[::-1] for row in px]
    return px[::-1] if attr & 0x40 else px


def sheet_offsets(src, sheets):
    """Map (VRAM bank, tile position) to the ROM offset of its pixels."""
    out = {}
    for offset, bank in sheets:
        x, y, w, h = src[offset:offset + 4]
        for k in range(w * h):
            out[bank, (y + k // w) * 16 + x + k % w] = offset + 4 + k * 16
    return out


def repaint(put, src, sheets, painters, others=(), spare=(), attrs=True):
    """painters: {map offset: function(buf)}; others: more maps using the sheet;
    spare: (VRAM bank, tile number) pairs known to be unused."""
    tiles = sheet_offsets(src, sheets)

    def cells(offset):
        w, h = src[offset:offset + 2]
        n = w * h
        for k in range(n):
            attr = src[offset + 2 + k] if attrs else 0
            yield k, k % w * 8, k // w * 8, src[offset + 2 + (n if attrs else 0) + k], attr

    changed, kept = [], set()
    for offset, painter in painters.items():
        w, h = src[offset:offset + 2]
        buf = canvas(w * 8, h * 8)
        for k, x, y, tile, attr in cells(offset):
            where = tiles.get((attr >> 3 & 1, vram(tile)))
            if where is None:
                continue        # shared window or font tiles: not ours
            for yy, row in enumerate(flip(decode_tile(src[where:where + 16]), attr)):
                buf[y + yy][x:x + 8] = row
        before = [row[:] for row in buf]
        painter(buf)
        for k, x, y, tile, attr in cells(offset):
            new = [row[x:x + 8] for row in buf[y:y + 8]]
            key = attr >> 3 & 1, vram(tile)
            if new != [row[x:x + 8] for row in before[y:y + 8]]:
                changed.append((offset, w * h, k, new, attr, key))
            else:
                kept.add(key)
    for offset in others:
        kept |= {(attr >> 3 & 1, vram(tile)) for _, _, _, tile, attr in cells(offset)}

    pool = {c[5] for c in changed} | {(b, vram(t)) for b, t in spare}
    pool = sorted(pool - kept, key=lambda key: (key[0], key[1]))
    have = {}
    for key in sorted(kept & set(tiles)):
        px = decode_tile(src[tiles[key]:tiles[key] + 16])
        for bits in (0x60, 0x40, 0x20, 0) if attrs else (0,):
            have[encode_tile(flip(px, bits))] = key, bits
    for offset, n, k, new, attr, _ in changed:
        data = encode_tile(new)
        if data not in have:
            if not pool:
                raise ValueError(f'{offset:#x}: out of tiles')
            key = pool.pop(0)
            put(tiles[key], data)
            for bits in (0x60, 0x40, 0x20, 0) if attrs else (0,):
                have.setdefault(encode_tile(flip(new, bits)), (key, bits))
            have[data] = key, 0
        (bank, position), bits = have[data]
        put(offset + 2 + (n if attrs else 0) + k, bytes([position & 0xff]))
        if attrs and (value := attr & 0x87 | bank << 3 | bits) != attr:
            put(offset + 2 + k, bytes([value]))
    return len(pool)


def erase(buf, x0, y0, x1, y1, value):
    for y in range(y0, y1):
        buf[y][x0:x1] = [value] * (x1 - x0)


# ---------------------------------------------------------------------------
# Title logo, in colour and for the "Game Boy Color only" screen
# ---------------------------------------------------------------------------

LOGO_TOP = [('A', 9, 8, 14, 21, -4), ('N', 33, 7, 12.5, 21, 3), ('I', 55.5, 8, .1, 21, 0),
            ('M', 66, 7, 16, 21, -2), ('A', 92, 8, 14, 21, 4), ('L', 116, 7, 9, 21, -3)]
LOGO_BOTTOM = [('B', 12.5, 42.6, 9, 18.4, -2), ('R', 29.2, 43.4, 9, 18.4, 2), ('E', 45.9, 42.6, 7.5, 18.4, -2),
               ('E', 61.1, 43.4, 7.5, 18.4, 2), ('D', 76.3, 42.6, 9.5, 18.4, -2), ('E', 93.5, 43.4, 7.5, 18.4, 2),
               ('R', 108.7, 42.6, 9, 18.4, -2)]
FOUR_AT = 125, 23       # screen position of the 32x48 sprite once it lands


def fade(a, b, high=2, low=1):
    """Dither from high to low between rows a and b."""
    def shade(x, y):
        middle = (a + b) / 2
        if y < a or y >= b:
            return high if y < a else low
        if middle - 1 <= y < middle + 1:
            return high if x + y & 1 else low
        sparse = x & 1 and (y & 1) ^ (x >> 1 & 1)
        return (low if sparse else high) if y < middle else (high if sparse else low)
    return shade


def logo():
    buf = [[None] * 160 for _ in range(72)]
    relief(buf, LOGO_TOP, 3.2, fade(16, 23), shine=0)
    relief(buf, LOGO_BOTTOM, 2.5, lambda x, y: 2 if y < 52 else 1 if y > 53 else 1 + (x + y & 1), shine=0)
    fill_specks(buf, 16, 3)
    return buf


def four():
    """The resting 4; the sprite palette has orange at 1 and yellow at 2."""
    buf = [[None] * 32 for _ in range(48)]
    relief(buf, [('4', 5.7, 5.5, 20.3, 35, 0)], 3.3, fade(24, 34.6))
    return buf


def spinning_four(angle, left, top):
    """The 4 in flight, 40x48, turned by angle; the fade turns with it."""
    buf = [[None] * 40 for _ in range(48)]
    a = radians(angle)

    def shade(x, y):
        along = (y - top - 13.5) * cos(a) - (x - left - 8.5) * sin(a)
        return 2 if along < 2 else 1 if along >= 7 else 1 + (x + y & 1)
    relief(buf, [('4', left, top, 17, 27, angle)], 2.8, shade, drop=0)
    return buf


def overlay(buf, art, dx, dy):
    for y, row in enumerate(art):
        for x, v in enumerate(row):
            if v is not None:
                buf[y + dy][x + dx] = v


def patch_title(put, src):
    def painter(buf):
        # The castle roofs and the copyright line begin in the logo's last row.
        roofs = [(x, y) for y in range(180, 184) for x in range(16, 42) if buf[y][x] == 1]
        for y in range(14 * 8, 182):
            erase(buf, 16, y, 128 if y < 176 else 120, y + 1, 0)
        for x, y in roofs:
            buf[y][x] = 1
        art = logo()
        for row in art[64:]:
            row[:8] = [None] * 8        # the tree's cell has another palette
        overlay(buf, art, 0, 14 * 8)

    # The second sheet gains two rows of tiles that the screen never loaded.
    old, new = at(0xfe, 0x52e1), at(0xfe, 0x77a0)
    x, y, w, h = src[old:old + 4]
    tiles, tail = src[old + 4:old + 4 + w * h * 16], src[old + 4 + w * h * 16:at(0xfe, 0x58f8)]
    put(at(0xfe, 0x405d), b'\x01\xa0\x77', b'\x01\xe1\x52')
    grown = bytearray(src)
    grown[new:new + 4 + w * (h + 2) * 16 + len(tail)] = bytes([x, y, w, h + 2]) + tiles + bytes(w * 32) + tail

    # Never shown by the title, checked by watching every map it uses.
    spare = [(0, t) for t in (0xed, 0xfd, 0x0f, 0x10, 0x11, 0x1d, 0x1e, 0x1f, 0x66,
                              0x6b, 0x6c, 0x6d, 0x76, 0x7a, 0x7b, 0x7c, 0x7d)]
    spare += [(1, t) for t in range(0x60, 0x80)]
    size = 4 + w * (h + 2) * 16 + len(tail)

    def put_grown(offset, data):
        if new <= offset < new + size:
            grown[offset:offset + len(data)] = data
        else:
            put(offset, data)
    repaint(put_grown, bytes(grown), [(at(0xfe, 0x4294), 0), (new, 1)],
            {at(0xfe, 0x58f8): painter}, spare=spare)
    put(new, bytes(grown[new:new + size]), bytes(size))


# The whale throws the 4 up: four turning frames, then the resting one. A frame
# is a count, then tile, attributes, x and y of each 8x16 sprite. Every frame
# appears at several heights, always listing its tiles in the same order.
FOUR_TILES = 0x3faef0 - 0x80 * 16
BLANK_TILE = 0x98
SMALL_TILES = 0x3fa8f0 - 0x20 * 16
FOUR_FRAMES = (
    # first tile, number of sprites, first sprite's offset, angle, corner of the 4, tiles
    (0x80, 11, 0, 60, (11, 4), '80 82 84 86 88 a0 a2 a4 a6 a8 20 22'),
    (0x8a, 12, 0, 150, (11, 6), '8a 8c 8e 90 92 aa ac ae b0 b2 24 26'),
    (0xe0, 12, 16, 240, (11, 6), 'e0 e2 e4 e6 e8 c0 c2 c4 c6 c8 94 96'),
    (0xca, 12, 0, 330, (10, 6), 'ca cc ce ea ec ee f0 f2 b4 b6 d4 d6'),
    (0x9a, 11, 0, None, None, '9a 9c 9e ba bc be da dc de b8 d8'),
)


def patch_four(put, src):
    bank = src[at(0xfd, 0x4000):at(0xfd, 0x4000) + 0x4000]
    for first, count, lead, angle, corner, tiles in FOUR_FRAMES:
        art = four() if angle is None else spinning_four(angle, *corner)
        cells = []
        for y in range(0, 48, 16):
            for x in range(0, len(art[0]), 8):
                cell = [[v or 0 for v in row[x:x + 8]] for row in art[y:y + 16]]
                if any(map(any, cell)):
                    cells.append((x, y, encode_tile(cell[:8]) + encode_tile(cell[8:])))
        tiles = bytes.fromhex(tiles)
        if len(cells) > min(count, len(tiles)):
            raise ValueError(f'the 4 at {angle}: {len(cells)} sprites')
        for tile, (_, _, data) in zip(tiles, cells):
            put(FOUR_TILES + tile * 16 if tile >= 0x80 else SMALL_TILES + tile * 16, data)
        found = 0
        for o in range(len(bank) - 1 - count * 4):
            old = bank[o + 1:o + 1 + count * 4]
            if bank[o] != count or old[0] != first or set(old[1::4]) != {0x0a}:
                continue
            x0, y0 = (56, old[3] - lead) if angle is not None else (FOUR_AT[0] - 56, old[3] + FOUR_AT[1] - 28)
            record = b''.join(bytes([t, 0x0a, x0 + x, y0 + y & 0xff]) for t, (x, y, _) in zip(tiles, cells))
            # The game finds a frame by walking the ones before it: keep the count.
            record += bytes([BLANK_TILE, 0x0a, x0, y0 & 0xff]) * (count - len(cells))
            put(at(0xfd, 0x4001) + o, record)
            found += 1
        if not found:
            raise ValueError(f'no frames for tile {first:#x}')


def patch_gbc_only(put, src):
    # Shown on an original Game Boy: one sheet, a map without attributes.
    sheet, table = at(0xcf, 0x410e), at(0xcf, 0x4d25)
    old = canvas(160, 144)
    for k, tile in enumerate(src[table + 2:table + 362]):
        o = sheet + 4 + (tile - 0x80 & 0xff) * 16
        for y, row in enumerate(decode_tile(src[o:o + 16])):
            old[k // 20 * 8 + y][k % 20 * 8:k % 20 * 8 + 8] = row

    buf = canvas(160, 144)
    # The greys run the other way on the second line.
    greys = {None: None, 0: 0, 1: 2, 2: 1, 3: 3}
    art = logo()
    overlay(buf, art[:40], 0, 2)
    overlay(buf, [[greys[v] for v in row] for row in art[40:]], 0, 42)
    overlay(buf, [[greys[v] for v in row] for row in four()], FOUR_AT[0], FOUR_AT[1] + 2)
    for y in range(76, 84):
        for x, v in enumerate(old[y][:118]):
            if v:
                buf[y][x] = v
    # "Game Boy Color" starts at the same offset in a tile both times, to share.
    place_text(buf, 'Este cartucho es solo', 34, 97, 3)
    for lead, y in (('para ', 113), ('Usa una ', 129)):
        place_text(buf, lead + 'Game Boy Color.', 60 - text_bitmap(lead)[0] - 1, y, 3)

    data, ids = [bytes(16)], []
    for r in range(18):
        for tile in slice_tiles(buf[r * 8:r * 8 + 8], 0, 20):
            if tile not in data:
                data.append(tile)
            ids.append(data.index(tile) + 0x80 & 0xff)
    if len(data) > 224:
        raise ValueError(f'Game Boy Color only screen: {len(data)} tiles')
    # The game loads 12 rows of 16 tiles; a moved copy of the sheet has 14.
    put(at(0xcf, 0x401f), b'\x90\x4e', b'\x0e\x41')
    moved = src[sheet:sheet + 3] + bytes([14]) + b''.join(data).ljust(224 * 16, b'\0')
    put(at(0xcf, 0x4e90), moved, bytes(len(moved)))
    put(table + 2, bytes(ids))


# ---------------------------------------------------------------------------
# Staff credits
# ---------------------------------------------------------------------------

# The credits' own capitals, by tile; L and the punctuation did not exist.
CREDIT_FONT = {c: 5 + k for k, c in enumerate('ABCDEFGHIJ')}
CREDIT_FONT.update(K=0x0f, M=0x10, N=0x11, O=0x12, R=0x13, S=0x14, T=0x15, U=0x16, W=0x17, Y=0x18, Z=0x19)
CREDIT_DRAWN = {'L': [(1, y) for y in range(1, 8)] + [(x, 7) for x in range(1, 7)],
                '-': [(x, 4) for x in range(1, 6)],
                '.': [(1, 6), (1, 7), (2, 6), (2, 7)],
                ',': [(1, 6), (2, 6), (2, 7), (1, 8)], ' ': []}
CREDIT_WIDTH = {'.': 4, ',': 4, ' ': 5, 'I': 8, '-': 7}


# Pixels off centre: words that line up with each other share tiles, and
# there are only just enough.
CREDIT_SHIFT = {'Producción ejecutiva': -4, 'Programación': -3, 'Dirección de arte': 1, 'Diseño CG': -4,
                'Arte original': 1, 'Apoyo de desarrollo': -3, 'Producción': -1}


def patch_credits(put, src):
    sheets = [(at(0x13, 0x416d), 0), (at(0x13, 0x51ba), 1)]

    def capitals(buf, text, centre, y):
        x = centre - sum(CREDIT_WIDTH.get(c, 8) for c in text) // 2
        for c in text:
            if c in CREDIT_DRAWN:
                dots = CREDIT_DRAWN[c]
            else:
                o = sheets[0][0] + 4 + (CREDIT_FONT[c] + 0x80) * 16
                dots = [(xx, yy) for yy, row in enumerate(decode_tile(src[o:o + 16]))
                        for xx, v in enumerate(row) if v == 3]
            for xx, yy in dots:
                buf[y + yy][x + xx] = 3
            x += CREDIT_WIDTH.get(c, 8)

    def clean(buf, row):
        """Remove a line of text, restoring the shape it was written over."""
        y0 = row * 8
        lines = [[v if v != 3 else None for v in line] for line in buf[y0:y0 + 8]]
        for x in range(160):
            for y in range(8):
                if lines[y][x] is None:
                    near = [(abs(k - y), line[x]) for k, line in enumerate(lines) if line[x] is not None]
                    near += [(y + 1, buf[y0 - 1][x]), (8 - y, buf[y0 + 8][x])]
                    buf[y0 + y][x] = min(near)[1]

    def page(titles, companies=()):
        def painter(buf):
            for row, text in titles:
                ink = [x for x in range(160) if any(buf[row * 8 + y][x] == 3 for y in range(8))]
                centre = (ink[0] + ink[-1] + 1) // 2
                clean(buf, row)
                width = text_bitmap(text)[0]
                place_text(buf, text, max(2, min(158 - width, centre - width // 2 + CREDIT_SHIFT.get(text, 0))), row * 8 + 1, 3)
            for row, text, centre in companies:
                ink = [x for x in range(160) if any(buf[row * 8 + y][x] == 3 for y in range(8))]
                clean(buf, row)
                capitals(buf, text, centre or (ink[0] + ink[-1] + 1) // 2, row * 8)
        return painter

    def staff(buf):
        clean(buf, 8)
        clean(buf, 9)
        x = 46
        for letter in 'CRÉDITOS':
            w = 0 if letter == 'I' else 5.5
            paint(buf, place(letter, x, 65.5, w, 9.5), lambda d, *_: 3 if d <= 1.1 else None)
            x += w + 4

    # Letters and leftovers that no page of the credits shows.
    spare = [(0, t) for t in (0x0a, 0x0b, 0x0d, 0x17, 0x1a, 0x1d, 0x20, 0x22, 0x23, 0x24, 0x25, 0x26,
                              0x34, 0x37, 0x39, 0x3b, 0x41, 0x43, 0x46)]
    spare += [(1, t) for t in (*range(0xa0, 0xa4), *range(0xa6, 0xb0), 0xbe, 0xbf, 0xcf, 0xdf,
                               *range(0xe0, 0xe4), *range(0xe6, 0xea), 0xef, 0xff)]
    repaint(put, src, sheets, {
        at(0x13, 0x59fe): staff,
        at(0x13, 0x5cd0): page([(7, 'Producción ejecutiva')]),
        at(0x13, 0x5fa2): page([(3, 'Programación'), (11, 'Dirección de arte')]),
        at(0x13, 0x6274): page([(2, 'Diseño CG')]),
        at(0x13, 0x6546): page([(2, 'Arte original'), (8, 'Sonido'), (14, 'Driver de sonido')], [(10, 'CUBE CO.,LTD.', 67)]),
        at(0x13, 0x6818): page([(5, 'Agradecimientos')]),
        at(0x13, 0x6aea): page([(4, 'Planificación y coordinación'), (10, 'Apoyo de desarrollo')],
                               [(12, 'WIZARD CO.,LTD.', None)]),
        at(0x13, 0x6dbc): page([(6, 'Producción')], [(8, 'J-WING CO.,LTD.', None)]),
    }, spare=spare)


# ---------------------------------------------------------------------------
# Auditions: schedule, invitation letter and hall
# ---------------------------------------------------------------------------

def patch_schedule(put, src):
    # Index 1 is the red outline. White and pink differ per palette: the left
    # part has white on the upper two rows and pink below, the right part both.
    def painter(buf):
        buf[3][24:30] = [3] * 6
        for y in range(4, 24):
            buf[y][16:144] = buf[y % 4][16:144]
        erase(buf, 144, 8, 152, 24, 0)

        def fill(x, y):
            if x >= 104:
                return 2 if y < 16 else 3
            return 0
        x = 31
        for c in 'AUDICIONES':
            w = {'I': 0}.get(c, 6.5)
            paint(buf, place(c, x, 7, w, 11), outlined(1.05, 1.5, fill, 1))
            x += w + 5

    repaint(put, src, [(at(0x19, 0x43ff), 0)], {at(0x19, 0x4a43): painter})
    # Put the number of weeks before its label, "2 wk.", instead of inside it.
    for code in (0x416d, 0x41d4, 0x423b):
        put(at(0x19, code), b'\x03', b'\x05')


def patch_letter(put, src):
    def painter(buf):
        def copy(x0, y0, x1, y1):
            return [row[x0:x1] for row in buf[y0:y1]]

        paw = copy(136, 88, 144, 96)
        for row in paw:
            row[:] = [3 if v == 0 else v for v in row]
        line = copy(16, 16, 64, 24)
        for y in [*range(8, 40), *range(48, 64), *range(72, 80), *range(88, 96)]:
            for x in range(13, 152):
                if buf[y][x] == 0:
                    buf[y][x] = 3
        erase(buf, 56, 88, 64, 96, 3)
        erase(buf, 136, 88, 144, 96, 3)
        # The signature line starts after "Para"; the name moves with it.
        erase(buf, 16, 16, 40, 24, 3)
        for y, row in enumerate(line):
            buf[16 + y][40:88] = row
        place_text(buf, 'Para', 18, 9, 0)
        place_text(buf, 'Rol:', 28, 25, 0)
        place_text(buf, '¡Se acerca la audición!', 28, 33, 0)
        place_text(buf, 'Fecha: en 3 semanas, 10:00 AM', 19, 48, 0)
        place_text(buf, 'Lugar: Domo Animania', 19, 57, 0)
        place_text(buf, '¡Te esperamos!', 19, 73, 0)
        place_text(buf, 'Academia Animania', 56, 89, 0)
        for x in (46, 134):
            for y, row in enumerate(paw):
                buf[88 + y][x:x + 8] = row

    repaint(put, src, [(at(0x19, 0x4e32), 0)], {at(0x19, 0x5b6d): painter},
            others=[at(0x19, 0x5d77)])
    put(at(0x19, 0x4d86), b'\x01\x05', b'\x01\x02')


def patch_hall(put, src):
    sheet = at(0xfd, 0x592f)

    def painter(buf):
        erase(buf, 48, 24, 128, 32, 0)
        place_text(buf, 'Audición', 126 - text_bitmap('Audición')[0], 25, 3)

    repaint(put, src, [(sheet, 0)], {at(0xfd, 0x64ca): painter})
    # A framed hint in the same sheet, in three rows of eight tiles.
    rows = [sheet + 4 + t * 16 for t in (0x60, 0x70, 0x68)]
    buf = canvas(64, 24)
    for r, base in enumerate(rows):
        for k in range(8):
            for y, row in enumerate(decode_tile(src[base + k * 16:base + k * 16 + 16])):
                buf[r * 8 + y][k * 8:k * 8 + 8] = row
    erase(buf, 4, 4, 60, 20, 3)
    place_text(buf, '¡Pulsa A y', 8, 4, 0)
    place_text(buf, 'aplaude!', 21, 13, 0)
    for r, base in enumerate(rows):
        put(base, b''.join(slice_tiles(buf[r * 8:r * 8 + 8], 0, 8)))


# ---------------------------------------------------------------------------
# Exam board: "1. Matemáticas" instead of vertical kana at the right edge
# ---------------------------------------------------------------------------

def patch_exam(put, src):
    sheet = at(0x11, 0x6837)
    # Tiles only the old cards use, plus the sheet's identical filler tiles.
    filler = [*range(0x0a, 0x10), 0x4f, 0x5e, 0x5f, 0x6e, 0x6f]
    assert len({src[sheet + 4 + t * 16:sheet + 20 + t * 16] for t in filler}) == 1
    pool = [*range(0x1b, 0x2d), *filler]
    known = {src[sheet + 4 + 0x14 * 16:sheet + 20 + 0x14 * 16]: 0x14}
    assert encode_tile(canvas(8, 8, 3)) in known
    for card, text in zip((0x6f7b, 0x6f91, 0x6fa7, 0x6fbd),
                          ('Matemáticas', 'Lengua', 'Sociales', 'Ciencias')):
        number = (card - 0x6f7b) // 22 + 1
        buf = canvas(80, 8, 3)
        place_text(buf, f'{number}.', 1, 1, 0)
        place_text(buf, text, 10, 1, 0)
        ids = []
        for data in slice_tiles(buf, 0, 10):
            if data not in known:
                known[data] = pool.pop(0)
                put(sheet + 4 + known[data] * 16, data)
            ids.append(known[data])
        put(at(0x11, card), bytes([10, 1, *[3] * 10, *ids]))
    # Both places that draw a card: from (13, 2) to (2, 5), under the question.
    for code in (0x4750, 0x49e2):
        put(at(0x11, code), b'\x05\x02', b'\x02\x0d')


# ---------------------------------------------------------------------------
# Link play
# ---------------------------------------------------------------------------

def patch_link(put, src):
    def button(text, width, gap, shades):
        """The 40x16 face of a button; shades are the ink and its soft edges."""
        face = canvas(40, 16, 3)
        widths = [{'I': 0, 'M': width + 1}.get(c, width) for c in text]
        x = (40 - sum(widths) - gap * (len(text) - 1)) / 2

        def ink(d, px, py):
            for limit, v in zip((.7, 1, 1.4), shades):
                if d <= limit:
                    return min(v, face[py][px])
        for c, w in zip(text, widths):
            paint(face, place(c, x, 4, w, 8.5), ink)
            x += w + gap
        return face

    def painter(buf):
        erase(buf, 48, 8, 120, 16, 3)
        place_text(buf, '¡Elige uno!', 64, 9, 0)
        overlay(buf, button('CAMBIO', 4, 2.7, (0, 1, 2)), 24, 32)
        overlay(buf, button('FUSIÓN', 4, 2.9, (0, 1, 2)), 96, 64)

    repaint(put, src, [(at(0x0f, 0x4000), 0)], {at(0x0f, 0x52a4): painter})
    # The selected button is drawn with 8x16 sprites in the same place: the
    # lettering is in the lower tile of one row and the upper tile of the next.
    for face, upper, lower in ((button('CAMBIO', 4, 2.7, (1, 2, 2)), 0x03, 0x22),
                               (button('FUSIÓN', 4, 2.9, (1, 2, 2)), 0x0f, 0x2e)):
        for y, first in ((0, upper), (8, lower)):
            for k, tile in enumerate(slice_tiles(face[y:y + 8], 0, 5)):
                put(at(0x0f, 0x4c7f) + 4 + (first + k * 2) * 16, tile)
    # Message kept in the waiting screen's sheet, in two rows of eight tiles.
    for tile, text in ((0x18, 'Prueba otro'), (0x28, 'comando.')):
        buf = canvas(64, 8, 3)
        place_text(buf, text, 0, 1, 0)
        put(at(0x0f, 0x453b) + 4 + tile * 16, b''.join(slice_tiles(buf, 0, 8)))


def patch_select(put, src):
    # Fourth copy of the SELECT prompt: a paw print, then seven tiles.
    base = at(0x9a, 0x677d) + 4
    buf = canvas(56, 8, 3)
    place_text(buf, 'SELECT: Info', (56 - text_bitmap('SELECT: Info')[0]) // 2, 1, 2)
    put(base + 16, b''.join(slice_tiles(buf, 0, 7)))


def install(put, src):
    patch_title(put, src)
    patch_four(put, src)
    patch_gbc_only(put, src)
    patch_credits(put, src)
    patch_schedule(put, src)
    patch_letter(put, src)
    patch_hall(put, src)
    patch_exam(put, src)
    patch_link(put, src)
    patch_select(put, src)
