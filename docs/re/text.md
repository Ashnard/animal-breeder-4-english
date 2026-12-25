# Text encoding, streams and dialogue engine

All ROM offsets are hexadecimal file offsets unless banked. The routines below are in bank 0.

## Glyph table and encoding

Text is a stream of little-endian 16-bit words. Glyph words index the 2bpp 8×8 font table at `FF:4E4A` (file `3FCE4A`), 16 bytes per code. A glyph code is `00`–`130`; other high bytes are controls. Streams are not guaranteed to begin at an even file offset (the CPU fetches unaligned 16-bit words), so do not reject odd starts.

| Codes | Meaning |
|---|---|
| `00` | space |
| `01`–`27` | punctuation/symbols: `、。・…？!￣＿ー／～（ ）［］「」＋－＝＜＞￥＄％＃＆＊☆` (some codes unused) |
| `2A`–`33` | digits `0`–`9` |
| `34`–`4D` | Latin `A`–`Z` |
| `4E`–`67` | Latin `a`–`z` |
| `68`–`B7` | hiragana, same order as katakana shifted by `50` (e.g. `69`=あ, `72`=か, `96`=は, `B7`=ん) |
| `B8`–`107` | katakana (`B8`=ァ, `B9`=ア, `C2`=カ, `107`=ン); list in `tools/species.py` |
| `108`–`112` | special glyphs (unused in extracted streams) |
| `113`–`12B` | kanji: `113`=?, `114`=♡, `115`=王, `116`=何, `117`=科, `118`=sweat drop (💦, not `!`), `119`=型, `11A`=月, `11B`=国, `11C`=今, `11D`=才, `11E`=子, `11F`=週, `120`=女, `121`=小, `122`=上, `123`=人, `124`=太, `125`=体, `126`=大, `127`=男, `128`=中, `129`=日, `12A`=年, `12B`=力 |

`tools/text.py` holds the Unicode map and escapes unmapped glyphs as `[XXXX]` and controls as `{XXXX}`. Its `check` command round-trips every extracted stream through `decode_words`/`encode_text`.

## Stream controls

The interpreter at `2845` takes `A`=clear flag, `BC`=stream pointer, `D`=box configuration index, `E`=ROM bank. It reads words in a loop at `28c3`–`28ed`:

| High byte | Effect |
|---|---|
| `F0` | end of page; return from `2845` |
| `E0` | line break / advance text cursor to next row |
| `D0` | insert words from the runtime table at WRAM `D0BC`, indexed by `C1CE` until `F000` |
| `C0` | insert words from the runtime table at WRAM `D00E` |
| `70` | insert static `王女` (`29BE`) or `王子` (`29C4`), selected by `[D01C]` |
| `40` | same static pair as `70`, with the selection reversed |
| `80` | insert `女` (`2A50`) or `男` (`2A54`), selected by `[D01C]` |
| `90` | insert `おじょうちゃん` (`2A9B`) or `ぼうず` (`2AAB`) |
| `A0` | insert `わたし` (`2AF6`) or `ぼく` (`2AFE`); in the Spanish build, word pair `nn` of `{A0nn}` |
| `B0` | insert `女王` (`2B47`) or `国王` (`2B4D`) |
| `60` | format/insert a runtime numeric field (`C1D6`/`C1D7` → `C1D8`, routine `2D5A`) |
| `50` | insert runtime words from `C1E4`, indexed by `C1CE` |

The low byte of a control word is ignored by these branches except as a parameter where noted. `[D01C]` is a runtime flag (gender selection in the prologue) that chooses the alternate static strings.

## Box configurations

Box layouts are 4-byte records written by `2812` into `C17A + index*4` and read by `2825` into `C1CF`–`C1D2`: tile column, tile row, width in tiles, height in tiles. `2845` clears the box when `A` is nonzero and writes text tiles into VRAM bank 1 through `2C90`/`2C00`. Many call sites configure indices 4–8 directly (e.g. `31CA` sets `04`–`08` to `0B,10,03,01`, `0B,11,03,01`, `0E,10,02,01`, `0B,12,05,01`, `0B,13,03,01` before printing the five menu labels).

Most event boxes are 14×3 tiles. Encyclopedia entries (`3EEDB3`–`3F3598`, except `3F0000`–`3F046A`) print in a 16×2 box, and a third line is never shown.

## Stream references

`tools/text.py` extracts references from four sources:

1. **Event commands** (`opcode` `03` or `09`, ten-byte record with zero first parameter byte): `op`, pointer word, bank, then six parameter bytes. Gives 1,554 `03` and 330 `09` references.
2. **Direct calls to `2845`** with immediate `A/BC/DE` setup: 126 `CALL 2845` sites exist; 55 immediate register setups point at valid streams. Other handlers load the pointer/bank from inline three-byte data.
3. **Same-bank two-byte pointer tables** (item descriptions, status labels, job names, disease names, etc.). Hits are accepted only inside runs of three or more consecutive two-byte pointers; 87 `ptr16` references are used. Pointers are patched in place and their streams are relocated within the same bank.

The current corpus is 2,014 streams / 53,019 words across banks `01,0A,0C–0D,15,17,19,1B,F4–FD`, including the F9 prologue, FA/FB menus and shop text, FC encyclopedia entries, and the bank-0A/17/FD item/status/job tables. The 90th percentile line is 14 glyphs, matching the opening box; the longest pre-`E000` run is 43 glyphs (relies on the engine's auto-wrap, e.g. `3EE45D`). Text drawn as tiles rather than through `2845` (menus, status screens, title graphics) belongs in the graphics survey.

4. **Three-byte (pointer, bank) tables** listed in `FAR_TABLES` (`far16`, 31 references): exam questions `448C2` and answers `44989`, habitats `38501`, town help `282F9`, `2901F`, `29C6A`.

## General proportional renderer and linker

`♡` and `☆` in translated text are proportional copies of native glyphs `114` and `27`, with the same shapes (`tools/font.py`).

The old renderer at `3CD0` still serves native glyphs, bank-FF opening descriptors (`0200`–`031A`) and bank-7 species descriptors (`0400`–`06FA`). A stub at `2BDD` now intercepts glyph words whose high byte is at least `10` and routes them to a general renderer:

- General descriptor ID = `(bank << 8) | slot`, with `slot` 0–255. The high byte is the actual ROM bank, so it must avoid control high bytes.
- Each selected free bank holds 256 16-byte descriptor records at CPU `4000`–`4FFF` (file offset `+0000`), a copy of the glyph table at CPU `7C00` (file offset `+3C00`), and relocated stream bytes at CPU `5000`–`7BFF` (file offset `+1000`).
- The stub saves the full word, computes the VRAM destination via `2C90`, pushes the bank history via `2229`, and switches to the descriptor bank. Bank switching is reversed by the original `2C10` path.
- The record format is unchanged: signed 8px start offset followed by absolute glyph-record pointers (`7C00 + 8*index`), zero-terminated and padded to 16 bytes.

`tools/general.py` implements `Allocator` (free-bank pool discovery, descriptor interning, stream placement), `encode_stream` (splits at `{XXXX}` controls, encodes each static segment as 8px descriptor chunks, preserves `{E000}`/`{F000}` and other controls), `layout_cells` (per-line cell width with control placeholders), `patch_stream` (event and direct-call reference patching) and `install_translations` (build hook for `translations.json`, optional per-stream `max_width`, `max_cells` and `control_cells`). `tools/build.py` runs the linker when `translations.json` exists.

Static control tables (`70/40/80/90/B0`) are relocated by `install_control_tables` into bank-0 free space after the renderer, and the `LD HL,<old>` bank-0 references are patched. `controls.json` supplies their Spanish strings and the `pairs` for `A0`. The hook at `2AB7` reads the low byte of `{A0nn}` as an index into a table of (feminine, masculine) pointers in bank 0 and uses `C1CD` values from `10` up while it prints the word.

A glyph record is eight bytes. The low nibble of the first is the advance and the high nibble is the accent row, so accents stay within the first four columns. The other seven bytes are the rows below.

While it prints, the engine starts each inserted word, and the text after it, in a new tile. A line therefore needs the sum of the tiles each part would take alone, less the tiles saved by the shift described below; a 15th tile overwrites the next line. `{5000}` has room for ten tiles (jobs, illnesses, prizes) and nothing after them. Runtime tables (`50`/`C0`/`D0`) and numeric formatting (`60`) remain in WRAM and are preserved by the linker; native glyphs from those buffers continue through the old path.

## Names and numbers

The game stores names as native letter codes and prints one per tile. `tools/vwf.py` hooks controls `C0`, `D0`, `50` and `60` so `compose()` (bank FF, `6600`) turns the letters into renderer records in `C1D8`, with `C1CE` counting tiles instead of letters. Text containing kana stays native. The six calls that print a name straight from WRAM (`NAME_CALLS`) pass bank `FE`, which selects the same path.

After each tile the renderer stores in `C1FB` how many blank pixels follow the text. The next tile on the line moves left by that amount, so inserted words leave no gap. A stream that is followed by a control keeps the blank column after its last letter (`joined` in `tools/general.py`). Native tiles reset the value.

`python -X utf8 tools/names_qa.py` renders the whole script with several names and numbers in a diagnostic ROM and compares every pixel. It also reports lines that no longer fit.

## Marker and cold-boot checks

`tools/marker.py` builds `work/marker.gbc` by replacing all 1,896 event/call-referenced streams with unique two-character markers (same-bank `ptr16` and `far16` streams are skipped). Each marker is at most 16px wide (fits the narrowest 2-tile box) and is written through the general linker into 8 descriptor banks / 2,032 records; `work/marker_map.tsv` records the mapping.

`python -X utf8 tools/general_qa.py` cold-boots a diagnostic ROM that fills a descriptor bank and renders a two-bank stream with control `{8000}` (verifying the translated control table and bank switch), then cold-boots the marker ROM and checks the prologue page VRAM against the marker. `python -X utf8 tools/text.py` verifies the corpus decoder round-trip, and `--dump PATH` writes the decoded corpus as JSON.
