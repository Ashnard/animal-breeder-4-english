# Animal Breeder 4 · English translation

Unofficial English fan translation of *Animal Breeder 4* for Game Boy Color. The current version is **v1.0-rc1**, a release candidate.

## Screenshots

| | | |
|:---:|:---:|:---:|
| ![Ranch menu](docs/images/ranch.png) | ![Arlin's shop](docs/images/shop.png) | ![Town map](docs/images/town.png) |
| ![Animal Encyclopedia](docs/images/encyclopedia.png) | ![Animal data sheet](docs/images/data-sheet.png) | ![Meeting Mim at the castle](docs/images/castle.png) |

## How to patch

You need your own clean copy of the Japanese game. No ROM is included.

1. Download the zip from [Releases](https://github.com/Ashnard/animal-breeder-4-english/releases) and unzip it to get `Animal_Breeder_4_EN_v1.0-rc1.bps`.
2. Open [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) in your browser, or use [Flips](https://github.com/Alcaro/Flips) on your computer.
3. Choose your Japanese ROM as the original file and the `.bps` as the patch.
4. Apply the patch and save the new `.gbc` file.
5. Open the new file in a Game Boy Color emulator. Start it fresh; don't load a savestate from another version.

If the patcher reports a wrong checksum, your ROM isn't the clean Japanese version. Compare it with these values:

| | Japanese original | Patched v1.0-rc1 |
|---|---|---|
| Size | 4,194,304 bytes | 4,194,304 bytes |
| CRC32 | `83D838C3` | `1850F001` |
| MD5 | `22D11B8D9670FB9B4CA84368F0F50CEE` | `CEE37B303184CA93707A112540619A4C` |
| SHA-1 | `2f7854cfc227ecc395551ea4c0b62256f0757514` | `8f18741ae430e903b9c9d910935a2988d85502a8` |

When naming your character, press Start to jump to OK and Select to switch between Latin letters, hiragana and katakana.

## Known issues

- The title logo is still in Japanese on purpose.
- Auditions, contests, exams, illness events and the endings are translated but haven't been played through in English.
- Tested in the SameBoy emulator only, not on real hardware or flashcarts. Saves from other versions are untested.

## Credits

The original game belongs to its rights holders. This fan project is not affiliated with or endorsed by them. Corrections are welcome.

UI labels use Retro Sans from the [SG Font Collection](https://spicygame.itch.io/fonts) by SpicyGame, licensed [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The dialogue letters were drawn for this project. Name entry, ♡ and ☆ use the game's own font.

To build the patch yourself, see [development notes](docs/development.md).

<sub>AI disclosure: the translation, graphics redraws, tools and testing were made with AI assistance.</sub>
