# Animal Breeder 4 · English prototype

Japanese GBC release, SHA-1 `2f7854cfc227ecc395551ea4c0b62256f0757514`. Put the clean 4 MiB dump at `rom/Animal Breeder 4 (Japan).gbc`. No game ROM is tracked.

Use Python 3.11+ from the project root. The build uses only the standard library.

```powershell
python -X utf8 tools/identity.py
python -X utf8 tools/build.py
```

The second command verifies the source, writes `build/Animal Breeder 4 EN.gbc`, fixes the global checksum and verifies the adjacent BPS by applying it to the original. Cold boot the GBC file. Choose New Game and a character. Type a name, press Start to highlight OK, then A. Select cycles Latin, hiragana and katakana. The six-character limit remains.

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

Inspect `work/player/sheet.png` and `work/animal/sheet.png`. The latter uses a diagnostic ROM that redirects the player scene to the animal handler. Never distribute `work/second.gbc`. Run `python tools/qa.py --cached` only to recheck existing captures. Check all 128 species labels in both fields with `python tools/species_qa.py --cached`; omit `--cached` to recapture them in the emulator. Check the extracted dialogue corpus round-trip with `python -X utf8 tools/text.py`. Validate translated batches with `python -X utf8 tools/batches.py check`; `translations.json` is merged into the build. Check the general descriptor renderer, translated controls and marker build with `python -X utf8 tools/general_qa.py`. Run the cold-boot gameplay/menu/save QA with `python -X utf8 tools/gameplay_qa.py` (writes screenshots to `work/qa/screens/`). Tile-drawn UI labels are rendered at build time by `tools/graphics_labels.py` using `fonts/RetroSans.ttf`.

For a manual route use `python tools/boot.py base 540,start:60,a:60,a:120 original`. Each key is held for four frames followed by the indicated wait. Use `python tools/tiles.py work/original/3.vram` for the tiles, map and raw ROM matches.

See [current scope](docs/status.md), [implementation notes](docs/re/graphics.md) and [project decisions](docs/decisions.md).
