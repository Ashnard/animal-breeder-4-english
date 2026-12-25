"""Replace the game's tile-drawn Japanese UI labels with Spanish pixel text.

The labels are pre-rendered 8x8 2bpp tiles (and a few 8x16 OAM labels), not
streams handled by the dialogue engine.  We draw the Spanish labels with the
dialogue letters from font.py and patch the tile data and the animal-sheet
map/attribute tables that reference it.
"""
from font import COLUMNS
from species import NARROW

# Labels have less room than dialogue: slightly narrower capitals throughout,
# and tighter letters for the few that still would not fit their tiles.
LETTERS = {**COLUMNS, 'P': '3f090906', 'S': '22252519'}
TIGHT = {
    'Nombre': {**NARROW, 'N': '3f060c3f', 'm': COLUMNS['m'], 're': '3c04183428'},
    'Cariño': {**NARROW, 'C': '1e212121'},
    'Datos': {'D': NARROW['D'], 'a': NARROW['a']},
    'Belleza': NARROW, 'Rapidez': NARROW, 'Fuerza': NARROW, 'Ingenio': NARROW,
    'Talento': NARROW,
    # The outline leaves no row above the capitals, so the accent sits lower.
    'Carácter': {**NARROW, 'C': '1e212121', 'á': '18253d'},
    'Animales': NARROW,
    'SELECT: Info': {' ': '00'},
    'A: Más': {' ': '00'},
    'A: Datos': {' ': '00', 'D': NARROW['D'], 'a': NARROW['a']},
}


def letter_columns(s):
    """The columns of each letter, or of a joined pair such as "re"."""
    letters = {**LETTERS, **TIGHT.get(s, {})}
    out = []
    i = 0
    while i < len(s):
        n = 2 if s[i:i + 2] in letters and i + 2 <= len(s) else 1
        out.append(bytes.fromhex(letters[s[i:i + n]]))
        i += n
    return out


def text_bitmap(s):
    """Return (width, height, rows) where each row is a list of bool ink."""
    cols = []
    for letter in letter_columns(s):
        cols += [*letter, 0]
    cols.pop()
    rows = [[bool(v >> y & 1) for v in cols] for y in (7, *range(7))]
    while not any(rows[-1]):
        rows.pop()
    while not any(rows[0]):
        rows.pop(0)
    return len(cols), len(rows), rows


def accented(s):
    return any(v & 0x80 for letter in letter_columns(s) for v in letter)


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


def place_text(buf, s, x0, y0, ink):
    # y0 is the top of the capitals; accents go in the row above.
    draw_mask(buf, x0, y0 - accented(s), text_bitmap(s), ink)


def centered_text(buf, s, x0, width, ink, y=None):
    tw, th, _ = text_bitmap(s)
    x = x0 + (width - tw) // 2
    if y is None:
        y = 0 if th >= 8 else 1
    place_text(buf, s, x, y, ink)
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
    for tid, s in ((0x0f, 'M'), (0x10, 'S')):
        tw, th, _ = text_bitmap(s)
        buf = canvas(8, 8, 3)
        place_text(buf, s, (8 - tw) // 2, (8 - th) // 2, 0)
        put(main_ui_offset(tid), encode_tile(buf))

    # Bottom status labels.  These tiles sit in a white gap in the box border;
    # rewrite the whole small strip on white and draw the Spanish label.
    for tids, s in [
        ((0x11, 0x12, 0x13), 'Nombre'),
        ((0x14, 0x15, 0x20, 0x21), 'Etapa'),
        ((0x22, 0x23, 0x24, 0x25), 'Estado'),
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
    for base_off, s in ((0x0fc0e, 'Vigor'), (0x0fe0e, 'Cariño')):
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


def layout_map_addr(layout, row, col):
    if layout == 0:
        base = 0x5d8e1 + row * 20 if row <= 6 else 0x5da4b + (row - 7) * 20
    else:
        base = 0x5dcf5 + row * 20
    return base + col


def layout_attr_addr(layout, row, col):
    if layout == 0:
        base = 0x5d855 + row * 20 if row <= 6 else 0x5d96f + (row - 7) * 20
    else:
        base = 0x5db8d + row * 20
    return base + col


def patch_animal(put, src):
    edge = animal_border_tiles(src)      # pink background with white value box edge
    header_bg_tile = decode_tile(src[animal_tile_offset(0x7e):animal_tile_offset(0x7e) + 16])
    title_bg_tile = decode_tile(src[animal_tile_offset(0x3e):animal_tile_offset(0x3e) + 16])

    # Read the two animal screens from the original Japanese source:
    # layout 0 = status page, layout 1 = profile/second data page.
    l1 = []
    for r in range(18):
        base = 0x5d8e1 + r * 20 if r <= 6 else 0x5da4b + (r - 7) * 20
        l1.append(list(src[base:base + 20]))
    l2 = [list(src[0x5dcf5 + r * 20:0x5dcf5 + (r + 1) * 20]) for r in range(18)]
    original_maps = [l1, l2]

    # Blank cells/right caps are remapped to existing shared background tiles
    # so no other screen sees changed patterns.
    fixed = {
        # layout 0: header backgrounds around the smaller title
        (0, 7, 1): 0x01, (0, 7, 5): 0x01,
        (0, 8, 1): 0x7e, (0, 8, 5): 0x7e,
        # layout 0: right yellow strip caps where labels use only three cells
        (0, 9, 4): 0x63, (0, 10, 4): 0x63,
        (0, 12, 4): 0x57, (0, 14, 4): 0x57,
        # prompts: blank padding cells are plain pink background tile $01
        (0, 17, 6): 0x01, (0, 17, 7): 0x01, (0, 17, 12): 0x01, (0, 17, 13): 0x01,
        (1, 17, 6): 0x01, (1, 17, 7): 0x01, (1, 17, 12): 0x01, (1, 17, 13): 0x01,
        # layout 1: unused title cells show the normal top border tile
        (1, 12, 16): 0x3e, (1, 12, 17): 0x3e,
    }

    groups = []  # (list of (layout,row,col), list of 16-byte encoded tiles)

    def add_group(cells, tiles):
        assert len(cells) == len(tiles)
        groups.append((list(cells), list(tiles)))

    def write_strip(cells, buf, x0=0):
        add_group(cells, slice_tiles(buf, x0, len(cells)))

    # Top info-box labels. Pink background index 1, purple ink index 3.
    def top4(s):
        tw, th, _ = text_bitmap(s)
        buf = canvas(32, 8, 1)
        for yy in range(8):
            for x in range(24, 32):
                buf[yy][x] = edge[yy][x - 24]
        y_pos = 0 if th >= 7 else 1
        x_off = (30 - tw) // 2
        place_text(buf, s, x_off, y_pos, 3)
        return buf

    def top3(s):
        buf = canvas(24, 8, 1)
        centered_text(buf, s, 0, 24, 3)
        return buf

    for row, cells, buf in [
        (1, [(0, 1, c) for c in range(6, 10)], top4('Especie')),
        (2, [(0, 2, c) for c in range(6, 9)], top3('Nombre')),
        (3, [(0, 3, c) for c in range(6, 9)], top3('Edad')),
        (4, [(0, 4, c) for c in range(6, 10)], top4('Etapa')),
        (5, [(0, 5, c) for c in range(6, 9)], top3('Talla')),
        (6, [(0, 6, c) for c in range(6, 10)], top4('Estado')),
    ]:
        write_strip(cells, buf)

    # Age unit glyphs: 才 -> a, ヶ月 -> mes, 週 -> s (white bg 0, ink 3).
    # These four tile IDs are local to layout 0 and are rewritten in place.
    def unit_tile(tids, s, width, x=None, y=1):
        buf = canvas(width, 8, 0)
        tw, th, _ = text_bitmap(s)
        if x is None:
            x = (width - tw) // 2
        place_text(buf, s, x, y, 3)
        for tid, tile in zip(tids, slice_tiles(buf, 0, len(tids))):
            put(animal_tile_offset(tid), tile)
    unit_tile((0x28,), 'a', 8, y=2)
    unit_tile((0x29, 0x2a), 'mes', 16, x=0, y=2)
    unit_tile((0x2b,), 's', 8, y=2)

    # Header "Datos" spans two tile rows but fits inside columns 2..4.
    title_fill = text_bitmap('Datos')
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
    botbuf = [[comp[y + 8][x] for x in range(40)] for y in range(8)]
    write_strip([(0, 7, c) for c in range(2, 5)], comp, x0=8)
    write_strip([(0, 8, c) for c in range(2, 5)], botbuf, x0=8)

    # Stat labels. Four-cell rows use the full yellow strip with right border;
    # three-cell rows leave the original right-cap background tile in column 4.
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

    # (row, text, n_cells, box_x, box_w, y)
    for row, s, n, box_x, box_w, y in [
        (9, 'Vigor', 3, 10, 22, 1),
        (10, 'Cariño', 3, 10, 22, 1),
        (12, 'Belleza', 3, 8, 24, 1),
        (13, 'Rapidez', 4, 8, 31, 0),
        (14, 'Fuerza', 3, 8, 24, 1),
        (15, 'Ingenio', 4, 8, 31, 0),
    ]:
        full = stat_bg(row)
        buf = full if n == 4 else [r[:24] for r in full]
        tw, th, _ = text_bitmap(s)
        x = box_x + (box_w - tw) // 2 - 8
        place_text(buf, s, x, y, 3)
        write_strip([(0, row, c) for c in range(1, 1 + n)], buf)

    # Bottom prompt strips (pink background index 1, purple ink index 3).
    # The text is centered in the 8-cell strip; only the four cells it
    # actually touches are remapped.
    def prompt_buf(text):
        buf = canvas(32, 8, 1)
        tw, th, _ = text_bitmap(text)
        local_x = (64 - tw) // 2 - 16
        place_text(buf, text, local_x, 1, 3)
        return buf

    write_strip([(0, 17, c) for c in range(8, 12)], prompt_buf('A: Más'))
    write_strip([(1, 17, c) for c in range(8, 12)], prompt_buf('A: Datos'))

    # Layout 1 (profile page): Money label in white/red, titles in purple/white.
    buf = canvas(32, 8, 0)
    place_text(buf, 'Dinero', 0, 0, 2)
    write_strip([(1, 2, c) for c in range(8, 12)], buf)

    def title_strip(label, cells):
        n = len(cells)
        buf = canvas(n * 8, 8, 0)
        for y in range(8):
            for x in range(n * 8):
                buf[y][x] = title_bg_tile[y][x % 8]
        mask = text_bitmap(label)
        ow, oh, om = outline_mask(mask)
        assert ow <= n * 8 and oh <= 8, (label, ow, oh)
        for y in range(oh):
            for x in range(ow):
                if om[y][x]:
                    buf[y][x] = 3
        draw_mask(buf, 1, 1, mask, 0)
        return buf

    write_strip([(1, 4, c) for c in range(11, 15)], title_strip('Talento', range(4)))
    write_strip([(1, 7, c) for c in range(1, 5)], title_strip('Carácter', range(4)))
    write_strip([(1, 12, c) for c in range(11, 16)], title_strip('Encantos', range(5)))

    # Compute target cells and allocate tile IDs that are unused by every
    # non-target cell in both animal layouts.
    target_cells = set()
    for cells, _ in groups:
        for cell in cells:
            assert cell not in target_cells, cell
            target_cells.add(cell)
    assert not (target_cells & set(fixed)), target_cells & set(fixed)
    non_target_used = set()
    for li in range(2):
        for r in range(18):
            for c in range(20):
                cell = (li, r, c)
                if cell in target_cells:
                    continue
                non_target_used.add(fixed.get(cell, original_maps[li][r][c]))
    pool = [tid for tid in range(0x05, 0x80)
            if tid not in (0x30, 0x39, 0x63) and tid not in non_target_used
            # The animal shop loads this block too and draws its portrait
            # frame with $05-$09.
            and tid not in range(0x05, 0x0a)]
    need = len({tile for _, tiles in groups for tile in tiles})
    assert len(pool) >= need, (len(pool), need)
    it = iter(pool)
    map_updates = dict(fixed)
    tile_ids = {}
    for cells, tiles in groups:
        for cell, tile in zip(cells, tiles):
            if tile not in tile_ids:
                tile_ids[tile] = next(it)
                put(animal_tile_offset(tile_ids[tile]), tile)
            map_updates[cell] = tile_ids[tile]
    for (li, r, c), tid in map_updates.items():
        put(layout_map_addr(li, r, c), bytes([tid]))
    # Layout 0 originally used palette 4 for the long vowel blank in the
    # shared header; its title strip now uses the normal palette 6.
    put(layout_attr_addr(0, 7, 3), bytes([0x06]))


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
    mask = text_bitmap('Grabar')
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
    for tid, s in ((0x11, 'M'), (0x21, 'S')):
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
        (0, tuple(range(0x36, 0x40)), 'RANKING DE'),
        (1, tuple(range(0x46, 0x50)), 'CRIADORES'),
    ]:
        mask = text_bitmap(text)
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
        ((0x06, 0x07, 0x08), 'Nivel'),
        ((0x00, 0x01, 0x02, 0x03), 'Animales'),
        ((0x04, 0x05), ''),
    ]:
        w = len(tids) * 8
        buf = canvas(w, 8, 0)
        if text:  # nothing follows the count
            centered_text(buf, text, 0, w, 2)
        tiles = slice_tiles(buf, 0, len(tids))
        for tid, tile in zip(tids, tiles):
            put(rank_label_offset(tid), tile)


# ---------------------------------------------------------------------------
# Encyclopedia guide counter labels
# ---------------------------------------------------------------------------

def patch_guide(put, src):
    # BG tile block glyphs: $0b=あ, $0c=と, $0d=ひ, $0e=き.
    # White background index 0, purple ink index 2 (palette 2).
    # Each of the 12 habitat pages carries its own copy of the four glyphs.
    glyphs = src[0x3408b4:0x3408f4]
    copies = []
    at = src.find(glyphs)
    while at >= 0:
        copies.append(at)
        at = src.find(glyphs, at + 1)
    if len(copies) != 12:
        raise ValueError(f'expected 12 guide counter copies, found {len(copies)}')
    for tids, offsets, text in [
        ((0x0b, 0x0c), (0x3408b4, 0x3408c4), 'Aún'),
        ((0x0d, 0x0e), (0x3408d4, 0x3408e4), 'más'),
    ]:
        buf = canvas(16, 8, 0)
        mask = text_bitmap(text)
        tw, th, _ = mask
        draw_mask(buf, (16 - tw) // 2, 1 if th <= 7 else 0, mask, 2)
        tiles = slice_tiles(buf, 0, 2)
        for base in copies:
            for off, tile in zip(offsets, tiles):
                put(base + off - 0x3408b4, tile)


# ---------------------------------------------------------------------------
# Stat bars shown after training
# ---------------------------------------------------------------------------

def patch_training(put, src):
    # Text index 0 on an index 1 band; index 3 is the white panel. The Japanese
    # labels share tiles, so give each row its own, using the two unused solid
    # tiles $39/$3a. Belleza and Fuerza end in the same tile. ($2b-$32 look free too, but menu text overwrites them.)
    def offset(tid):
        return 0xe800 + (tid - 0x23) * 16 if tid <= 0x2a else 0xe8b0 + (tid - 0x33) * 16

    for tid in (0x39, 0x3a):
        assert src[offset(tid):offset(tid) + 16] == b'\xff' * 16
    end = decode_tile(src[offset(0x24):offset(0x24) + 16])
    done = {}
    for text, cells, old, tids in [
        ('Belleza', 0x5d30, '26 27 28 24', (0x26, 0x27, 0x28)),
        ('Rapidez', 0x5d58, '29 2a 33 34', (0x29, 0x2a, 0x33, 0x34)),
        ('Fuerza', 0x5d80, '35 36 37 24', (0x35, 0x36, 0x28)),
        ('Ingenio', 0x5da8, '36 28 38 34', (0x37, 0x38, 0x39, 0x3a)),
    ]:
        n = len(tids)
        buf = canvas(n * 8, 8, 3)
        for y in range(2, 7):
            buf[y] = [1] * (n * 8)
        if n == 4:
            for y in range(8):
                buf[y][24:] = end[y]
        tw, th, _ = text_bitmap(text)
        place_text(buf, text, max(0, (24 - tw) // 2), 1 if th < 8 else 0, 0)
        for tid, tile in zip(tids, slice_tiles(buf, 0, n)):
            if done.setdefault(tid, tile) is not tile:
                assert done[tid] == tile
            else:
                put(offset(tid), tile)
        put(cells, bytes(tids + (0x24,) * (4 - n)), bytes.fromhex(old))


# ---------------------------------------------------------------------------
# Shop item screen heading
# ---------------------------------------------------------------------------

def patch_shop(put, src):
    def offset(tid):
        return 0x339e5c + tid * 16

    # "¿Qué llevas?": white with a dark outline (0) on wood (2), two tile rows.
    # The first two pixel columns are the board's edge.
    rows = [range(0x45, 0x4d), range(0x55, 0x5d)]
    buf = canvas(64, 16)
    for r, tids in enumerate(rows):
        for c, tid in enumerate(tids):
            for y, line in enumerate(decode_tile(src[offset(tid):offset(tid) + 16])):
                buf[r * 8 + y][c * 8:c * 8 + 8] = line
    for y in range(10):
        buf[y][2:] = [2] * 62
    mask = text_bitmap('¿Qué llevas?')
    draw_mask(buf, 5, 0, outline_mask(mask), 0)
    draw_mask(buf, 6, 1, mask, 3)
    for r, tids in enumerate(rows):
        for tid, tile in zip(tids, slice_tiles(buf[r * 8:r * 8 + 8], 0, 8)):
            put(offset(tid), tile)

    # "Dinero": dark on the white counter plate.
    buf = canvas(32, 8, 3)
    place_text(buf, 'Dinero', 2, 0, 0)
    for tid, tile in zip(range(0x1a, 0x1e), slice_tiles(buf, 0, 4)):
        put(offset(tid), tile)


# ---------------------------------------------------------------------------
# Town-map place names (six 8x16 sprites each)
# ---------------------------------------------------------------------------

def patch_town(put, src):
    # Index 1 is the outline, 3 the lettering and 2 the splash behind it.
    for base, text in ((0x354c9, 'Castillo'), (0x35589, 'Tienda'),
                       (0x356c9, 'Afueras'), (0x35789, 'Rancho')):
        buf = canvas(48, 16)
        for k in range(12):
            px = decode_tile(src[base + k * 16:base + k * 16 + 16])
            for y in range(8):
                for x in range(8):
                    v, yy = px[y][x], (k % 2) * 8 + y
                    # Remove the kana, continuing the splash where it was hidden.
                    buf[yy][k // 2 * 8 + x] = 2 if v == 2 or (v and yy >= 9) else 0
        mask = text_bitmap(text)
        tw, th, _ = mask
        x, y = (48 - tw) // 2, 4
        draw_mask(buf, x - 1, y - 1, outline_mask(mask), 1)
        draw_mask(buf, x, y, mask, 3)
        for k in range(12):
            top = (k % 2) * 8
            put(base + k * 16, encode_tile(
                [row[k // 2 * 8:k // 2 * 8 + 8] for row in buf[top:top + 8]]))


def patch_level(put, src):
    # Market level box outside town: index 3 on 0, before the drawn number.
    buf = canvas(24, 8, 0)
    centered_text(buf, 'Nivel', 0, 24, 3)
    for k, tile in enumerate(slice_tiles(buf, 0, 3)):
        put(0x34dcc + k * 16, tile)


def install(put, src):
    patch_main(put, src)
    patch_animal(put, src)
    patch_save(put, src)
    patch_ranking(put, src)
    patch_guide(put, src)
    patch_training(put, src)
    patch_shop(put, src)
    patch_town(put, src)
    patch_level(put, src)
