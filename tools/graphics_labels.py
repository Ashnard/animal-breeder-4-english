"""Replace the game's tile-drawn Japanese UI labels with English pixel text.

The labels are pre-rendered 8x8 2bpp tiles (and a few 8x16 OAM labels), not
streams handled by the dialogue engine.  We draw the English labels with
RetroSans.ttf from the bundled fonts directory and patch the tile data and
the animal-sheet map/attribute tables that reference it.
"""
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / 'fonts' / 'RetroSans.ttf'
FONT_SIZE = 12
THRESHOLD = 96


@lru_cache(maxsize=None)
def text_bitmap(s, size=FONT_SIZE, threshold=THRESHOLD):
    """Return (width, height, rows) where each row is a list of bool ink."""
    f = ImageFont.truetype(str(FONT), size)
    im = Image.new('L', (512, 48), 255)
    d = ImageDraw.Draw(im)
    d.text((0, 0), s, font=f, fill=0)
    px = im.load()
    xs = [x for y in range(48) for x in range(512) if px[x, y] < threshold]
    ys = [y for y in range(48) for x in range(512) if px[x, y] < threshold]
    if not xs:
        raise ValueError(f'no pixels for {s!r}')
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    rows = [[px[x, y] < threshold for x in range(x0, x1 + 1)] for y in range(y0, y1 + 1)]
    return x1 - x0 + 1, y1 - y0 + 1, rows


def compact_bitmap(s, max_w):
    """Return a text bitmap, dropping empty inter-letter columns if too wide."""
    w, h, rows = text_bitmap(s)
    if w <= max_w:
        return w, h, rows
    blanks = [x for x in range(1, w - 1)
              if not any(rows[y][x] for y in range(h))]
    need = w - max_w
    if len(blanks) < need:
        raise ValueError(f'{s!r} cannot fit {max_w}px without scaling')
    drop = set(blanks[-need:])
    keep = [x for x in range(w) if x not in drop]
    return len(keep), h, [[rows[y][x] for x in keep] for y in range(h)]


def decode_tile(data):
    if len(data) != 16:
        raise ValueError('not a tile')
    px = [[0] * 8 for _ in range(8)]
    for y in range(8):
        a, b = data[2 * y], data[2 * y + 1]
        for x in range(8):
            px[y][x] = ((a >> (7 - x)) & 1) + 2 * ((b >> (7 - x)) & 1)
    return px


def encode_tile(px):
    out = bytearray()
    for y in range(8):
        a = b = 0
        for x in range(8):
            v = px[y][x]
            a |= (v & 1) << (7 - x)
            b |= ((v >> 1) & 1) << (7 - x)
        out += bytes((a, b))
    return bytes(out)


def canvas(w, h, fill=0):
    return [[fill] * w for _ in range(h)]


def draw_mask(buf, x, y, mask, ink):
    w, h, rows = mask
    for yy in range(h):
        for xx in range(w):
            if rows[yy][xx]:
                buf[y + yy][x + xx] = ink


def outline_mask(mask):
    """Return a (w+2, h+2) bool mask covering the glyph and its 1px border."""
    w, h, rows = mask
    out = [[False] * (w + 2) for _ in range(h + 2)]
    for y in range(h + 2):
        for x in range(w + 2):
            hit = False
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y - 1 - dy, x - 1 - dx
                    if 0 <= yy < h and 0 <= xx < w and rows[yy][xx]:
                        hit = True
            out[y][x] = hit
    return w + 2, h + 2, out


def slice_tiles(buf, x0, tile_count):
    """Encode an 8-tile-row-high image at x0 into tile_count 16-byte tiles."""
    out = []
    for k in range(tile_count):
        px = [[buf[y][x0 + k * 8 + x] for x in range(8)] for y in range(8)]
        out.append(encode_tile(px))
    return out


def place_text(buf, s, x0, y0, ink, size=FONT_SIZE):
    draw_mask(buf, x0, y0, text_bitmap(s, size), ink)


def centered_text(buf, s, x0, width, ink, y=None, size=FONT_SIZE):
    tw, th, _ = text_bitmap(s, size)
    x = x0 + (width - tw) // 2
    if y is None:
        y = 0 if th >= 8 else 1
    place_text(buf, s, x, y, ink, size)
    return x, y, tw, th


# ---------------------------------------------------------------------------
# Original ROM tile source helpers
# ---------------------------------------------------------------------------

def main_ui_offset(tid):
    # Bank 3 UI tile block loaded at VRAM slots $102-$12f (tile IDs $02-$2f).
    assert 0x02 <= tid <= 0x2f, hex(tid)
    return 0x0e379 + (tid - 0x02) * 16


def animal_tile_offset(tid):
    if 0x05 <= tid <= 0x2f:
        return 0x5cfce + (tid - 0x05) * 16
    if 0x31 <= tid <= 0x38:
        return 0x5d28e + (tid - 0x31) * 16
    if 0x3a <= tid <= 0x62:
        return 0x5d31e + (tid - 0x3a) * 16
    if 0x64 <= tid <= 0x7f:
        return 0x5d5be + (tid - 0x64) * 16
    raise ValueError(hex(tid))


def save_tile_offset(tid):
    assert 0x0a <= tid <= 0x3f, hex(tid)
    return 0x587ea + (tid - 0x0a) * 16


def animal_tile_addr(row, col):
    if row <= 6:
        return 0x5d8e1 + row * 20 + col
    return 0x5da4b + (row - 7) * 20 + col


def animal_attr_addr(row, col):
    if row <= 6:
        return 0x5d855 + row * 20 + col
    return 0x5d96f + (row - 7) * 20 + col


# ---------------------------------------------------------------------------
# Main ranch UI
# ---------------------------------------------------------------------------

def patch_main(put, src):
    # Calendar month/week glyphs (white background index 3, black ink index 0).
    for tid, s in ((0x0f, 'M'), (0x10, 'W')):
        tw, th, _ = text_bitmap(s)
        buf = canvas(8, 8, 3)
        place_text(buf, s, (8 - tw) // 2, (8 - th) // 2, 0)
        put(main_ui_offset(tid), encode_tile(buf))

    # Bottom status labels.  These tiles sit in a white gap in the box border;
    # rewrite the whole small strip on white and draw the English label.
    for tids, s in [
        ((0x11, 0x12, 0x13), 'Name'),
        ((0x14, 0x15, 0x20, 0x21), 'Growth'),
        ((0x22, 0x23, 0x24, 0x25), 'Status'),
    ]:
        w = len(tids) * 8
        buf = canvas(w, 8, 3)
        centered_text(buf, s, 0, w, 2, y=1)
        tiles = slice_tiles(buf, 0, len(tids))
        for tid, tile in zip(tids, tiles):
            put(main_ui_offset(tid), tile)

    # SELECT help strip (bank 1 tile IDs $14-$1a).  The same glyph strip is
    # duplicated in three ROM tile blocks.
    w = 7 * 8
    buf = canvas(w, 8, 3)
    centered_text(buf, 'SELECT: Info', 0, w, 2, y=1)
    tiles = slice_tiles(buf, 0, 7)
    for k, tile in enumerate(tiles):
        tid = 0x14 + k
        # Locate every copy by the original tile bytes to avoid assumptions
        # about block alignment.
        old = src[main_help_offset(k):main_help_offset(k) + 16]
        positions = []
        start = 0
        while True:
            pos = src.find(old, start)
            if pos < 0:
                break
            positions.append(pos)
            start = pos + 1
        assert len(positions) == 3, (hex(tid), positions)
        for pos in positions:
            put(pos, tile)

    # HUD OAM labels (8x16 sprites, three sprites wide).  White fill index 1,
    # dark outline index 3, pink shadow pill index 2 (OBJ palette 7).
    for base_off, s in ((0x0fc0e, 'Stam.'), (0x0fe0e, 'Heart')):
        buf = canvas(24, 16, 0)
        for y, (xa, xb) in {4: (2, 21), 5: (1, 22), 6: (1, 22),
                            7: (1, 22), 8: (1, 22), 9: (1, 22),
                            10: (2, 21)}.items():
            for x in range(xa, xb + 1):
                buf[y][x] = 2
        mask = text_bitmap(s)
        tw, th, _ = mask
        x_fill = (24 - tw) // 2
        y_fill = 1
        ow, oh, om = outline_mask(mask)
        draw_mask(buf, x_fill - 1, y_fill - 1, (ow, oh, om), 3)
        draw_mask(buf, x_fill, y_fill, mask, 1)
        # Encode into six 8x8 tiles: left top/bottom, middle top/bottom,
        # right top/bottom.
        tiles = []
        for col in range(3):
            for half in range(2):
                px = [[buf[half * 8 + y][col * 8 + x] for x in range(8)]
                      for y in range(8)]
                tiles.append(encode_tile(px))
        for k, tile in enumerate(tiles):
            put(base_off + k * 16, tile)


def main_help_offset(k):
    # Original bank-3 copy of help tile $14+k.
    return 0x0e760 + k * 16


# ---------------------------------------------------------------------------
# Animal data sheet
# ---------------------------------------------------------------------------

def animal_border_tiles(src):
    return decode_tile(src[animal_tile_offset(0x38):animal_tile_offset(0x38) + 16])


def patch_animal(put, src):
    edge = animal_border_tiles(src)      # pink background with white value box edge
    header_bg_tile = decode_tile(src[animal_tile_offset(0x7e):animal_tile_offset(0x7e) + 16])

    # Map cells that need a new tile ID.
    new_id = iter(list(range(0x72, 0x79)) +
                  [0x65, 0x66, 0x67, 0x68, 0x6b, 0x6d, 0x6e, 0x6f,
                   0x48, 0x49, 0x4a, 0x4b, 0x4d, 0x05, 0x06, 0x07, 0x08] +
                  [0x09, 0x0e, 0x0f])

    def write_strip(buf, tids, x0=0):
        tiles = slice_tiles(buf, x0, len(tids))
        for tid, tile in zip(tids, tiles):
            put(animal_tile_offset(tid), tile)

    # Top info-box labels.  Pink background index 1, purple ink index 3.
    # 4-cell rows keep the shared white value-box edge in column 9.
    def top4(s, x_off=None, y_pos=None):
        tw, th, _ = text_bitmap(s)
        buf = canvas(32, 8, 1)
        for yy in range(8):
            for x in range(24, 32):
                buf[yy][x] = edge[yy][x - 24]
        if y_pos is None:
            y_pos = 0 if th >= 7 else 1
        if x_off is None:
            x_off = (30 - tw) // 2
        place_text(buf, s, x_off, y_pos, 3)
        return buf

    def top3(s):
        buf = canvas(24, 8, 1)
        centered_text(buf, s, 0, 24, 3)
        return buf

    # Row 1: Species needs the fourth cell, so remap col 9 to a fresh tile.
    buf = top4('Species')
    write_strip(buf, (0x21, 0x22, 0x23, 0x70))
    put(animal_tile_addr(1, 9), bytes([0x70]))

    # Rows 2..6.  Row 3 originally uses tile $30, which is loaded from a
    # separate shared block, so remap that label to dedicated tile slots.
    for row, tids, s, kind in [
        (2, (0x34, 0x35, 0x31), 'Name', 3),
        (3, None, 'Age', 3),
        (4, (0x0a, 0x0b, 0x0c, 0x0d), 'Growth', 4),
        (5, (0x37, 0x32, 0x33), 'Size', 3),
        (6, (0x24, 0x25, 0x26, 0x27), 'Status', 4),
    ]:
        if row == 3:
            tids = tuple(next(new_id) for _ in range(3))
            for c, tid in enumerate(tids):
                put(animal_tile_addr(row, 6 + c), bytes([tid]))
        if kind == 4:
            buf = top4(s)
        else:
            buf = top3(s)
        write_strip(buf, tids)

    # Age unit glyphs: 才 -> yr, ヶ月 -> mo, 週 -> w (white bg 0, ink 3).
    def unit_tile(tids, s, width, x=None, y=1):
        buf = canvas(width, 8, 0)
        tw, th, _ = text_bitmap(s)
        if x is None:
            x = (width - tw) // 2
        place_text(buf, s, x, y, 3)
        write_strip(buf, tids)
    unit_tile((0x28,), 'yr', 8, x=0, y=1)
    unit_tile((0x29, 0x2a), 'mo', 16, y=2)
    unit_tile((0x2b,), 'w', 8, y=2)

    # Header "Stats" spanning two tile rows (pink above, green border below).
    title_fill = text_bitmap('Stats', 16)
    ow, oh, om = outline_mask(title_fill)
    comp = canvas(40, 16, 1)
    for y in range(8):
        for x in range(40):
            comp[8 + y][x] = header_bg_tile[y][x % 8]
    tx = (40 - ow) // 2
    ty = 4
    for y in range(oh):
        for x in range(ow):
            if om[y][x]:
                comp[ty + y][tx + x] = 3
    draw_mask(comp, tx + 1, ty + 1, title_fill, 0)
    # Row 7 cells 1..5 and row 8 cells 1..5.  Cells 1 and 5 originally
    # shared tile $69/$79; give cell 5 its own slots because the title
    # crosses both cells.
    top_tiles = slice_tiles(comp, 0, 5)
    bot_tiles = slice_tiles([[comp[y + 8][x] for x in range(40)] for y in range(8)], 0, 5)
    put(animal_tile_offset(0x69), top_tiles[0])
    put(animal_tile_offset(0x6a), top_tiles[1])
    put(animal_tile_offset(0x71), top_tiles[2])  # was shared blank tile $01
    put(animal_tile_offset(0x6c), top_tiles[3])
    put(animal_tile_offset(0x3a), top_tiles[4])  # was same tile ID as col 1
    put(animal_tile_offset(0x79), bot_tiles[0])
    put(animal_tile_offset(0x7a), bot_tiles[1])
    put(animal_tile_offset(0x7b), bot_tiles[2])
    put(animal_tile_offset(0x7c), bot_tiles[3])
    put(animal_tile_offset(0x3b), bot_tiles[4])
    put(animal_tile_addr(7, 3), bytes([0x71]))
    put(animal_attr_addr(7, 3), bytes([0x06]))
    put(animal_tile_addr(7, 5), bytes([0x3a]))
    put(animal_tile_addr(8, 5), bytes([0x3b]))

    # Stat labels in the yellow strips.  Build the clean strip background,
    # then draw each label into a dedicated 4-tile row.
    def stat_bg(row):
        buf = canvas(32, 8, 0)
        if row in (9, 10):
            for y in range(8):
                for x in range(32):
                    sx = x + 8
                    if y == 2 and 11 <= sx <= 38:
                        buf[y][x] = 1
                    elif 3 <= y <= 5 and 10 <= sx <= 38:
                        buf[y][x] = 1
                    elif y == 6 and 11 <= sx <= 39:
                        buf[y][x] = 1
                    if 2 <= y <= 5 and sx == 39:
                        buf[y][x] = 3
        else:
            for y in range(8):
                for x in range(32):
                    sx = x + 8
                    if 2 <= y <= 5 and 8 <= sx <= 38:
                        buf[y][x] = 1
                    elif y == 6 and 8 <= sx <= 39:
                        buf[y][x] = 1
                    if 2 <= y <= 5 and sx == 39:
                        buf[y][x] = 3
        return buf

    stat_rows = [
        (9, 'Stamina', 10, 29),
        (10, 'Heart', 10, 29),
        (12, 'Looks', 8, 31),
        (13, 'Speed', 8, 31),
        (14, 'Power', 8, 31),
        (15, 'Smarts', 8, 31),
    ]
    for row, s, box_x, box_w in stat_rows:
        tids = [next(new_id) for _ in range(4)]
        buf = stat_bg(row)
        tw, th, _ = text_bitmap(s)
        x = box_x + (box_w - tw) // 2 - 8
        y = 0 if th >= 8 else 1
        place_text(buf, s, x, y, 3)
        for c, tid in enumerate(tids):
            put(animal_tile_addr(row, 1 + c), bytes([tid]))
            px = [[buf[yy][c * 8 + xx] for xx in range(8)] for yy in range(8)]
            put(animal_tile_offset(tid), encode_tile(px))

    # Bottom prompt strip: pink background index 1, ink index 3.
    buf = canvas(64, 8, 1)
    centered_text(buf, 'A: Trait', 0, 64, 3, y=1)
    write_strip(buf, tuple(range(0x40, 0x48)))


# ---------------------------------------------------------------------------
# Save screen
# ---------------------------------------------------------------------------

def patch_save(put, src):
    # Clean decorative background for the title strip: alternating background
    # tile pairs from the same screen block.
    bg_top = [decode_tile(src[save_tile_offset(t):save_tile_offset(t) + 16])
              for t in (0x0a, 0x0b, 0x0a, 0x0b)]
    bg_bot = [decode_tile(src[save_tile_offset(t):save_tile_offset(t) + 16])
              for t in (0x1a, 0x1b, 0x1a, 0x1b)]
    comp = canvas(32, 16, 0)
    for row, tiles in ((0, bg_top), (8, bg_bot)):
        for c, tile in enumerate(tiles):
            for y in range(8):
                for x in range(8):
                    comp[row + y][c * 8 + x] = tile[y][x]
    mask = text_bitmap('Save', 16)
    tw, th, _ = mask
    ow, oh, om = outline_mask(mask)
    tx = (32 - ow) // 2
    ty = 1
    # Outline palette changes between rows: teal index 1 above, purple index 0
    # below, mirroring the original two-row palette swap.
    for y in range(oh):
        for x in range(ow):
            if om[y][x]:
                comp[ty + y][tx + x] = 1 if (ty + y) < 8 else 0
    draw_mask(comp, tx + 1, ty + 1, mask, 3)
    for c, tid in enumerate((0x0c, 0x0d, 0x0e, 0x0f)):
        px = [[comp[y][c * 8 + x] for x in range(8)] for y in range(8)]
        put(save_tile_offset(tid), encode_tile(px))
    for c, tid in enumerate((0x1c, 0x1d, 0x1e, 0x1f)):
        px = [[comp[8 + y][c * 8 + x] for x in range(8)] for y in range(8)]
        put(save_tile_offset(tid), encode_tile(px))

    # Slot month/week labels (white background index 3, teal ink index 1).
    for tid, s in ((0x11, 'M'), (0x21, 'W')):
        tw, th, _ = text_bitmap(s)
        buf = canvas(8, 8, 3)
        place_text(buf, s, (8 - tw) // 2, (8 - th) // 2, 1)
        put(save_tile_offset(tid), encode_tile(buf))


# ---------------------------------------------------------------------------
# Ranking screen
# ---------------------------------------------------------------------------

def rank_tile_offset(tid):
    # Bank 0 ranking tile block, tile IDs $02-$7f at 0x546e4.
    assert 0x02 <= tid <= 0x7f, hex(tid)
    return 0x546e4 + (tid - 0x02) * 16


def rank_label_offset(tid):
    # Bank 1 static label glyph tiles $00-$08 at 0x54f08.
    assert 0x00 <= tid <= 0x08, hex(tid)
    return 0x54f08 + tid * 16


def rank_attr_addr(row, col):
    return 0x54fa4 + row * 20 + col


def patch_ranking(put, src):
    # Big two-line title: Japanese 8x16 glyph strip (row 0 tiles $36-$3f and
    # row 1 tiles $46-$4f) above the existing small English subtitle.
    for row, tids, text in [
        (0, tuple(range(0x36, 0x40)), 'BREEDER'),
        (1, tuple(range(0x46, 0x50)), 'RANKING'),
    ]:
        mask = text_bitmap(text, 15)
        ow, oh, om = outline_mask(mask)
        buf = canvas(80, 8, 0)
        tx = (80 - ow) // 2
        ty = 0
        for y in range(oh):
            for x in range(ow):
                if om[y][x]:
                    buf[ty + y][tx + x] = 3
        draw_mask(buf, tx + 1, ty + 1, mask, 1)
        tiles = slice_tiles(buf, 0, 10)
        for tid, tile in zip(tids, tiles):
            put(rank_tile_offset(tid), tile)
        # Row 0 uses blue fill (palette 3 index 1), row 1 orange fill
        # (palette 6 index 1); both with a dark outline.
        attr_val = 0x03 if row == 0 else 0x06
        for col in range(5, 15):
            put(rank_attr_addr(row, col), bytes([attr_val]))

    # Entry labels drawn from bank 1 glyph tiles: レベル, アニマル, ひき.
    # White background index 0, dark purple ink index 2 (palette 7).
    for tids, text in [
        ((0x06, 0x07, 0x08), 'Level'),
        ((0x00, 0x01, 0x02, 0x03), 'Animals'),
        ((0x04, 0x05), 'Pets'),
    ]:
        w = len(tids) * 8
        buf = canvas(w, 8, 0)
        mask = compact_bitmap(text, w - 2) if text == 'Pets' else text_bitmap(text)
        tw, th, _ = mask
        x = (w - tw) // 2
        y = 1 if th <= 7 else 0
        draw_mask(buf, x, y, mask, 2)
        tiles = slice_tiles(buf, 0, len(tids))
        for tid, tile in zip(tids, tiles):
            put(rank_label_offset(tid), tile)


# ---------------------------------------------------------------------------
# Encyclopedia guide counter labels
# ---------------------------------------------------------------------------

def patch_guide(put, src):
    # BG tile block glyphs: $0b=あ, $0c=と, $0d=ひ, $0e=き.
    # White background index 0, purple ink index 2 (palette 2).
    for tids, offsets, text in [
        ((0x0b, 0x0c), (0x3408b4, 0x3408c4), 'Left'),
        ((0x0d, 0x0e), (0x3408d4, 0x3408e4), 'Pets'),
    ]:
        buf = canvas(16, 8, 0)
        mask = compact_bitmap(text, 14) if text == 'Pets' else text_bitmap(text)
        tw, th, _ = mask
        draw_mask(buf, (16 - tw) // 2, 1 if th <= 7 else 0, mask, 2)
        tiles = slice_tiles(buf, 0, 2)
        for off, tile in zip(offsets, tiles):
            put(off, tile)


def install(put, src):
    patch_main(put, src)
    patch_animal(put, src)
    patch_save(put, src)
    patch_ranking(put, src)
    patch_guide(put, src)
