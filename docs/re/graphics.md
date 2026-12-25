# Opening graphics and text

All ROM offsets are hexadecimal file offsets unless banked. The game is CGB-only with MBC5, battery-backed RAM, 256 ROM banks and 32 KiB save RAM.

| Screen | Source | Treatment |
|---|---|---|
| Title | 3F8C98, six rows of six 2bpp tiles with 100 hex byte stride | Sign text. The logo is covered under [Whole pictures](#whole-pictures). |
| Player setup | Bank 0B, maps 2DEF5 and 2DDDB, 20×7 attributes followed by tile IDs | Spanish prompt and choice tiles in VBK 1 slots 40–6F. |
| Animal naming | Map 2E00F | Tipo and Nombre labels. Species name uses the translated table (see below). |
| Naming highlights | 2DBBF and 2DC7F, Hira/Kana at 2D9BF and 2DA3F | 8×16 OBJ pairs. Niño shares the first and last two columns with Niña. |
| Story | F9:4010 and following three pointers at ten-byte intervals | Four proportional pages, then original renderer. |

## Species names

The 128 species names use little-endian pointers at file offset 5C858 (17:4858). Their 16-bit kana strings occupy 17:49D8–4F7A and end with F000. tools/species.py records them in species.tsv and moves the Spanish strings, tile records and glyphs to bank 17 at 5E100, 404A and 7000. The renderer hook treats IDs from 0400 as species descriptors, switches the active font bank to 7 and draws each eight-pixel chunk. Names wider than 64 pixels use three-column cuts from the NARROW table; all 128 labels fit one eight-tile field.

## Tile-drawn gameplay UI

These labels are pre-rendered 2bpp tiles/maps rather than streams handled by the `2845` text engine, so `tools/text.py` and `translations.json` do not touch them. `tools/graphics_labels.py` redraws them during the build with the dialogue letters from `tools/font.py`. The `TIGHT` table narrows letters in labels that would not fit their tiles, and joins the "re" of Nombre.

| Screen | Replaced elements | ROM tile/layout patched |
|---|---|---|
| Gameplay HUD | `Vigor` (体力), `Cariño` (ハート), calendar `M`/`S` (月/週) | Bank 3 UI block `E379` (tile `$0F`/`$10`) and bank 1 OAM sprites at `FC0E`/`FE0E` |
| Bottom bar | `Nombre`, `Etapa`, `Estado` (なまえ/せいちょう/じょうたい) | Bank 3 UI block `E379` (`$11-$15`, `$20-$25`) |
| SELECT prompt | `SELECT: Info` (SELECTでヘルプ) | Bank 1 strip `$14-$1A`, all three ROM copies (`E760`, `36A2F`, `3C0A4`/`3C1D4`) |
| Animal status sheet (page 1) | `Especie`, `Nombre`, `Edad`, `Etapa`, `Talla`, `Estado`, `a`/`mes`/`s`, `Datos`, `Vigor`, `Cariño`, `Belleza`, `Rapidez`, `Fuerza`, `Ingenio`, `A: Más` | Bank 17 tile block `5CFCE`/`5D28E`/`5D31E`/`5D5BE`; status map/attr `5D8E1`/`5D855`/`5D96F`/`5DA4B` |
| Animal profile sheet (page 2, A button) | `Dinero`, `Talento`, `Carácter`, `Encantos`, `A: Datos` | Bank 17 map/attr `5DCF5`/`5DB8D`; labels share the same tile block as page 1 |
| Save screen | `Grabar`, slot `M`/`S` (月/週) | Bank 16 block `587EA` (title `$0C-$0F`, `$1C-$1F`; slots `$11`, `$21`); clean background reuses alternating tiles `$0A/$0B` and `$1A/$1B` |
| Ranking screen | two-line `RANKING DE`/`CRIADORES` title, `Nivel`, `Animales` (nothing follows the count) | Bank 15 block `546E4` title `$36-$3F`/`$46-$4F`; attr map `54FA4`; bank 1 label tiles `54F08` |
| Guide counter | `Aún ... más` (あと … ひき) | All 12 copies of the glyph tiles at `3408B4-$3408E4`; the dynamic count tiles are untouched |
| Training results | `Belleza`, `Rapidez`, `Fuerza`, `Ingenio` | Bank 3 tiles `E830`–`E920`, map rows at `5D30`, `5D58`, `5D80`, `5DA8`. Belleza and Fuerza end in the same tile; `$2B-$32` look free but menu text overwrites them |
| Shop item screen | `¿Qué llevas?`, `Dinero` | Tile block `339E5C`: `$45-$4C`/`$55-$5C` and `$1A-$1D` |
| Market level | `Nivel` (レベル) | `34DCC`, three tiles |
| Town signs | `Castillo`, `Tienda`, `Afueras`, `Rancho` | 48×16 px sprites at `354C9`, `35589`, `356C9`, `35789` |

The frame/background art around each label is preserved; shared strip tiles are either rewritten in place or remapped to slots free across both animal data pages (the two pages share bank 17 tile data, so new IDs are allocated only after accounting for both tilemaps). Dynamic value strings are drawn into VRAM bank 1 using a 16-tile-wide sheet grid; overflowing a field wraps to the next grid row and can share tile slots with another field. The status field is four tiles wide, so its terms must stay within 32 px (`Animado`, `Sano`, `Cansado`, `Agotado`, `Enfermo`) or they wrap into the tile slot used by the growth value. The animal shop loads the same bank 17 block and draws its portrait frame with `$05-$09`, so those tiles must keep the original art.

## Menu word boxes

Menu words are drawn in a sheet five tiles wide and copied to the menu from there. Each word has a box, written by code as y, x, `11`, height, width. `tools/build.py` widens the boxes for Verdura, Entrenar, Descanso and the build and size on both data sheets, and moves Pez, Carne, Ítems and the second half of Grabar to make room. The food sheet has no space for "Pescado".

## Whole pictures

`tools/graphics_scenes.py` redraws lettering that is part of a larger picture. Sheets are `x y w h`, `w*h` tiles, then palettes; maps are `w h`, attributes, then tile numbers. `repaint` renders a map, changes it, and stores the changed cells in tiles that only the Japanese lettering used. The build stops if a screen runs out of tiles. `tools/lettering.py` draws the brush letters.

| Screen | Sheet and map | Notes |
|---|---|---|
| Title logo | FE:4294, FE:58F8 rows 14–22 | The second tile sheet FE:52E1 moves to FE:77A0 with two more rows, for 32 bank 1 tiles the screen never used. Castle roofs and the copyright line begin in the logo's last row. |
| Title 4 | sprites at FD:52F8–5597 (turning), FD:55F8 and FD:566E (resting); tiles in 3FAEF0 and 3FA8F0 | Four turning frames of 11–12 8x16 sprites at four heights, then the resting one. The game walks the records, so counts must not change; spare sprites use blank tile 98. |
| Game Boy Color only | CF:410E, CF:4D25 (no attributes) | Shown on an original Game Boy. The sheet moves to CF:4E90 and grows from 192 to 224 tiles. |
| Credits | 13:416D and 13:51BA, maps 13:59FE–6DBC | Names were already in capitals. The pool is only just large enough: `CREDIT_SHIFT` moves titles a few pixels so that words share tiles. |
| Audition schedule | 19:43FF, 19:4A43 | The week number moves from column 5 to 3 (19:416D, 41D4, 423B). |
| Audition letter | 19:4E32, 19:5B6D | The player's name moves from column 2 to 5 (19:4D86). |
| Audition hall | FD:592F, FD:64CA | The job name above the line is text. |
| Exam board | 11:6837, cards 11:6F7B–6FBD | Cards are now 10×1 at (2, 5) instead of 2×5 at (13, 2) (11:4750, 49E2). |
| Link menu | 0F:4000, 0F:52A4; selected buttons are sprites at 0F:4C7F | |
| Unreferenced | 0F:453B, FD:592F, 9A:677D | Leftover messages, translated in place. No map was found that shows them. |

To view one of these, write its scene number to C642 from the ranch: 21 hall, 24 exam, 25 schedule, 26 letter, 28 credits, 1A link. The schedule and letter then halt the emulator, on the Japanese ROM too, because the audition data they expect is missing.

## Keyboard

The initializers at 0B:4000 and 0B:4090 call 0B:6570 while the LCD is off. It loads a 16×3 tile sheet at 0B:6600 via 25D8, sets C232 to 2, calls 47EB to redraw the grid and mode buttons and tail-calls the displaced 1EC4. Both subsequent zero stores are disabled. Handler 4847 indexes the table at 4871. Layout 2 points to 4987, with 17 two-byte cells per row. C220 holds the six-character buffer. Latin A and B are 0034 and 0035. Keep VBK 1 tiles 70–7E clear for live text. The Latin keyboard has its own letter tiles at 2D2DF, alternating between the two halves of the sheet. An empty field offers a default name: ニマ (Nima) or アル (Al), from the pointers at 2C679.

## Proportional dialogue

The opening event stream uses little-endian address plus bank and a fourth parameter. Text is little-endian words, E000 breaks a line and F000 ends the page. Automatic wrap occurs at 14 cells. The 14×3 window uses bank 1 tiles 40–4D, 50–5D and 60–6D. Each line has 112 pixels.

Edit intro.json, one array per page. tools/vwf.py allocates translated pages at F9:7940 and emits tile IDs from 0200. The game multiplies each ID by 16 and adds 4E4A in bank FF. The hook at 00:2BFD jumps to 00:3CD0 after the bank switch. Ordinary glyphs resume at 2C00. Higher addresses select descriptors at FF:6E4A containing a signed starting x and pointers to 8-byte width/bitmap records at FF:6200. The builder calculates line breaks and fragment membership. The CPU shifts and combines glyph rows using their advances on an eight-byte stack buffer and writes both bitplanes through the original LCD wait routine. No persistent WRAM allocation.

The descriptor pool holds 283 unique fragments. Four pages use 82. The current linker expects the first four consecutive opening commands. Extend the bank allocator and parse events before expanding the script. Variable substitution, live names, other box sizes and the rest of the game's graphics still need separate coverage.
