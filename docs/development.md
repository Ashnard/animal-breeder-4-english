# Development

See also [current scope](status.md), [project decisions](decisions.md), [text engine](re/text.md) and [graphics](re/graphics.md).

## Translation status

| Area | Status | Notes |
|---|---|---|
| Story, dialogue and events | Translated | All 2,014 extracted text streams are linked into the build. The whole script has been checked once against the Japanese; a review by a native speaker is still pending. |
| Menus, items, help and status text | Translated | Includes all 128 species names in both the naming and data-sheet fields. Status terms fit the four-tile field. |
| Tile-drawn UI graphics | Redrawn | Title-menu sign, HUD/bottom bar, animal status/profile labels, save and ranking labels, guide counter, training results, shop heading, market level and town-map signs use the dialogue letters. |
| Title logo | Redrawn | "ANIMAL BREEDER 4" in rounded letters with the original's colours, a glint and a drop shadow, in colour and on the "Game Boy Color only" screen. The spinning 4 is redrawn too. |
| Pictures with lettering | Redrawn | Audition schedule, letter and hall, exam board, link menu and credits; see [graphics](re/graphics.md). |
| Name entry layouts | Preserved | Latin layout opens by default; the original Hiragana and Katakana layouts remain selectable. |
| Habitat names, town help and exam questions | Translated | Habitat pages checked in the emulator; exam and most help pages not yet seen in-game. |
| Ending and credits | Partly reviewed | The credits are translated and checked by jumping to the scene. The ending has not been reached by playing. |

## Build from source

Japanese GBC release, SHA-1 `2f7854cfc227ecc395551ea4c0b62256f0757514`. Put the clean 4 MiB dump at `rom/Animal Breeder 4 (Japan).gbc`. No game ROM is tracked.

Use Python 3.11+ with Pillow installed.

```powershell
python -X utf8 tools/identity.py
python -X utf8 tools/build.py
```

The second command verifies the source, writes `build/Animal Breeder 4 ES.gbc`, fixes the global checksum and verifies the adjacent BPS by applying it to the original. Cold boot the GBC file. Choose New Game and a character. Type a name, press Start to highlight OK, then A. Select cycles Latin, hiragana and katakana. The six-character limit remains.

To check each commit, enable the hook with `git config core.hooksPath tools/hooks`. Keep ROMs, saves, emulator dumps and build output out of Git.

To package this release locally as a BPS patch plus README zip:

```powershell
python -X utf8 tools/release.py --version 1.0-rc1
```

## Testing

QA uses Pillow and Docker Desktop with Linux containers. The supplied gbemu-cli is a separate checkout. For a fresh checkout only, prepare it with these commands.

```powershell
git clone https://github.com/gopherbone/gbemu-cli.git
git -C gbemu-cli checkout 715f250
git -C gbemu-cli apply ../tools/gbemu-linux.patch
```

Then build SameBoy and run the two cold boots.

```powershell
docker run --rm --network none -v "${PWD}/gbemu-cli:/src" -w /src gcc:14-bookworm make -sj6
python -X utf8 tools/qa.py
```

Inspect `work/player/sheet.png` and `work/animal/sheet.png`. The latter uses a diagnostic ROM that redirects the player scene to the animal handler. Never distribute `work/second.gbc`. Run `python tools/qa.py --cached` only to recheck existing captures. Check all 128 species labels in both fields with `python tools/species_qa.py --cached`; omit `--cached` to recapture them in the emulator. Check the extracted dialogue corpus round-trip with `python -X utf8 tools/text.py`. Validate translated batches with `python -X utf8 tools/batches.py check`; `translations.json` is what the build uses. To change text in bulk, run `tools/batches.py export`, write lines of `id<TAB>text` in `work/tl/bNNN.es.txt` and run `tools/batches.py fit`, which breaks the lines, checks them and stores them; its docstring explains the shorthand. Check the general descriptor renderer, translated controls and marker build with `python -X utf8 tools/general_qa.py`. Run the cold-boot gameplay/menu/save QA with `python -X utf8 tools/gameplay_qa.py` (writes screenshots to `work/qa/screens/`). Tile-drawn UI labels are rendered at build time by `tools/graphics_labels.py` using the letters in `tools/font.py`.

For a manual route use `python tools/boot.py base 540,start:60,a:60,a:120 original`. Each key is held for four frames followed by the indicated wait. Use `python tools/tiles.py work/original/3.vram` for the tiles, map and raw ROM matches.
