# Opening graphics and text

All ROM offsets are hexadecimal file offsets unless banked. The game is CGB-only with MBC5, battery-backed RAM, 256 ROM banks and 32 KiB save RAM.

| Screen | Source | Treatment |
|---|---|---|
| Title | 3F8C98, six rows of six 2bpp tiles with 100 hex byte stride | Replace sign text only. Preserve title logo and surrounding scenery. |
| Player setup | Bank 0B, maps 2DEF5 and 2DDDB, 20×7 attributes followed by tile IDs | English prompt and choice tiles in VBK 1 slots 40–6F. |
| Animal naming | Map 2E00F | Type and Name labels. Species name uses the translated table (see below). |
| Naming highlights | 2DBBF and 2DC7F, Hira/Kana at 2D9BF and 2DA3F | 8×16 OBJ pairs. Boy shares the first and last two columns with Girl. |
| Story | F9:4010 and following three pointers at ten-byte intervals | Four proportional pages, then original renderer. |

## Species names

The 128 species names use little-endian pointers at file offset 5C858 (17:4858). Their 16-bit kana strings occupy 17:49D8–4F7A and end with F000. tools/species.py records them in species.tsv and moves the English strings, tile records and glyphs to bank 17 at 5E100, 404A and 7000. The renderer hook treats IDs from 0400 as species descriptors, switches the active font bank to 7 and draws each eight-pixel chunk. Names wider than 64 pixels use three-column cuts from the NARROW table; all 128 labels fit one eight-tile field.

## Tile-drawn gameplay UI (remaining Japanese)

These labels are drawn as pre-rendered tiles/maps rather than through the `2845` text engine, so `tools/text.py` and `translations.json` do not touch them. VRAM tile patterns match raw ROM in bank 66 (around 19A800) and bank FE (around 3F9C56).

| Screen | Still-Japanese elements |
|---|---|
| Gameplay HUD | `体力` (Stamina), `ハート` (Heart), calendar `月`/`週` |
| Animal status sheet | `しゅぞく`, `なまえ`, `ねんれい`, `せいちょう`, `おおきさ`, `じょうたい`, `ステータス`, `体力`, `ハート`, `ようし`, `すばやさ`, `ちから`, `かしこさ`, `Aボタンでとくせい` |
| Bottom bar | `なまえ`, `せいちょう`, `じょうたい`, `SELECTでヘルプ` |
| Save screen | `セーブ`, save-slot `月`/`週` labels |
| Town map | `ぼくじょう` (Ranch) and other map sign labels |

These are the next graphics-text pass; the associated text streams and values (species, animal name, growth/condition, stats, menu labels) are already English.

## Keyboard

The initializers at 0B:4000 and 0B:4090 call 0B:6570 while the LCD is off. It loads a 16×3 tile sheet at 0B:6600 via 25D8, sets C232 to 2, calls 47EB to redraw the grid and mode buttons and tail-calls the displaced 1EC4. Both subsequent zero stores are disabled. Handler 4847 indexes the table at 4871. Layout 2 points to 4987, with 17 two-byte cells per row. C220 holds the six-character buffer. Latin A and B are 0034 and 0035. Keep VBK 1 tiles 70–7E clear for live text.

## Proportional dialogue

The opening event stream uses little-endian address plus bank and a fourth parameter. Text is little-endian words, E000 breaks a line and F000 ends the page. Automatic wrap occurs at 14 cells. The 14×3 window uses bank 1 tiles 40–4D, 50–5D and 60–6D. Each line has 112 pixels.

Edit intro.json, one array per page. tools/vwf.py allocates translated pages at F9:7940 and emits tile IDs from 0200. The game multiplies each ID by 16 and adds 4E4A in bank FF. The hook at 00:2BFD jumps to 00:3CD0 after the bank switch. Ordinary glyphs resume at 2C00. Higher addresses select descriptors at FF:6E4A containing a signed starting x and pointers to 8-byte width/bitmap records at FF:6200. The builder calculates line breaks and fragment membership. The CPU shifts and combines glyph rows using their advances on an eight-byte stack buffer and writes both bitplanes through the original LCD wait routine. No persistent WRAM allocation.

The descriptor pool holds 283 unique fragments. Four pages use 82. The current linker expects the first four consecutive opening commands. Extend the bank allocator and parse events before expanding the script. Variable substitution, live names, other box sizes and the rest of the game's graphics still need separate coverage.
