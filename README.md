# Animal Breeder 4 · English beta

Unofficial English fan translation of *Animal Breeder 4* for Game Boy Color. This is **beta release v0.2-beta** for playtesting. No pre-patched ROM is included; the release archive contains only the BPS patch and this README.

## Release information

- Patch: `Animal_Breeder_4_EN_v0.2-beta.bps`
- Base ROM: `Animal Breeder 4 (Japan).gbc`
  - 4,194,304 bytes, CRC32 `83D838C3`, MD5 `22D11B8D9670FB9B4CA84368F0F50CEE`, SHA-1 `2f7854cfc227ecc395551ea4c0b62256f0757514`
- Patched ROM (this beta):
  - 4,194,304 bytes, CRC32 `1850F001`, MD5 `CEE37B303184CA93707A112540619A4C`, SHA-1 `8f18741ae430e903b9c9d910935a2988d85502a8`
- Tested with: SameBoy 1.0.3 and headless gbemu-cli cold-boot QA (CGB mode)
- Cold boot note: apply the BPS patch to the clean base dump with any BPS patcher (Flips, RomPatcher.js, etc.) or `python -X utf8 tools/bps.py apply "Animal Breeder 4 (Japan).gbc" "Animal_Breeder_4_EN_v0.2-beta.bps" "Animal Breeder 4 EN.gbc"`, then cold boot the patched ROM. Do not reuse a savestate from another build.

## Changes since v0.1-beta

- Checked the whole script against the Japanese and corrected mistranslations and tone.
- Translated text the first beta missed: habitat names, town help and exam questions.
- Redrew the town signs, shop heading, market level, training results and guide counters in English.
- Restored the game's ♡ and ☆ symbols.
- Fixed encyclopedia entries losing their last line, garbage around the animal-shop portrait, and mid-word wraps on the profile page.

## Translation status

| Area | Status | Notes |
|---|---|---|
| Story, dialogue and events | Translated (beta) | All 2,014 extracted text streams are linked into the build. The whole script has been checked once against the Japanese; an independent human review is still pending. |
| Menus, items, help and status text | Translated | Includes all 128 species names in both the naming and data-sheet fields. Status terms fit the four-tile field. |
| Tile-drawn UI graphics | Redrawn | Title-menu sign, HUD/bottom bar, animal status/profile labels, save and ranking labels, guide counter, training results, shop heading, market level and town-map signs use RetroSans pixel text. |
| Title logo | Kept Japanese | The original Japanese title logo is intentionally preserved. |
| Name entry layouts | Preserved | Latin layout opens by default; the original Hiragana and Katakana layouts remain selectable. |
| Habitat names, town help and exam questions | Translated | Habitat pages checked in the emulator; exam and most help pages not yet seen in-game. |
| Ending and credits | Pending review | Not yet independently verified in the beta. |

## Known issues in v0.2-beta

- Independent story/translation review and polish are not finished; wording may change in later releases.
- The auditions, contests, exams, illness events and endings have not been played through in English.
- Compatibility with original hardware/flashcarts and with saves from other builds was not separately tested. Save/reload passes in the cold-boot emulator route.

## Build from source

Japanese GBC release, SHA-1 `2f7854cfc227ecc395551ea4c0b62256f0757514`. Put the clean 4 MiB dump at `rom/Animal Breeder 4 (Japan).gbc`. No game ROM is tracked.

Use Python 3.11+ with Pillow installed (used by `tools/graphics_labels.py` for tile-label redraws).

```powershell
python -X utf8 tools/identity.py
python -X utf8 tools/build.py
```

The second command verifies the source, writes `build/Animal Breeder 4 EN.gbc`, fixes the global checksum and verifies the adjacent BPS by applying it to the original. Cold boot the GBC file. Choose New Game and a character. Type a name, press Start to highlight OK, then A. Select cycles Latin, hiragana and katakana. The six-character limit remains.

To check each commit, enable the hook with `git config core.hooksPath tools/hooks`. Keep ROMs, saves, emulator dumps and build output out of Git.

To package this release locally as a BPS patch plus README zip:

```powershell
python -X utf8 tools/release.py --version 0.2-beta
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

Inspect `work/player/sheet.png` and `work/animal/sheet.png`. The latter uses a diagnostic ROM that redirects the player scene to the animal handler. Never distribute `work/second.gbc`. Run `python tools/qa.py --cached` only to recheck existing captures. Check all 128 species labels in both fields with `python tools/species_qa.py --cached`; omit `--cached` to recapture them in the emulator. Check the extracted dialogue corpus round-trip with `python -X utf8 tools/text.py`. Validate translated batches with `python -X utf8 tools/batches.py check`; `translations.json` is what the build uses; run `tools/batches.py export` before editing `work/tl` so a later `merge` starts from current text. Check the general descriptor renderer, translated controls and marker build with `python -X utf8 tools/general_qa.py`. Run the cold-boot gameplay/menu/save QA with `python -X utf8 tools/gameplay_qa.py` (writes screenshots to `work/qa/screens/`). Tile-drawn UI labels are rendered at build time by `tools/graphics_labels.py` using `fonts/RetroSans.ttf`.

For a manual route use `python tools/boot.py base 540,start:60,a:60,a:120 original`. Each key is held for four frames followed by the indicated wait. Use `python tools/tiles.py work/original/3.vram` for the tiles, map and raw ROM matches.

## Credits

- Original game and assets are the property of their respective rights holders. This is an unofficial fan translation with no affiliation or endorsement; no pre-patched ROMs are distributed.
- Beta feedback and corrections are welcome.

## Font licenses

| Font | Used for | Author | License |
|---|---|---|---|
| Retro Sans (`fonts/RetroSans.ttf`) | Tile-drawn UI labels | SpicyGame Studios, [SG Font Collection](https://spicygame.itch.io/fonts) | [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/) (public domain) |
| Dialogue lettering (`tools/font.py`) | English text | Drawn for this project | Not a third-party font |
| Game's original font, including ♡ and ☆ | Name entry and symbols | The game's rights holders | Not covered by a font license; not distributed as a font file |

See [current scope](docs/status.md), [implementation notes](docs/re/graphics.md) and [project decisions](docs/decisions.md).

<sub>AI disclosure: the translation, graphics redraws, tools and testing were made with AI assistance.</sub>
