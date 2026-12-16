# Fonts

tools/font.py contains the proportional dialogue glyphs used by the English text renderer. Columns are encoded top bit first in the sense that bit 0 is the top row. Each glyph advances by its ink width plus one pixel. The keyboard and typed names retain the game's native font.

`fonts/RetroSans.ttf` is the selected pixel font for tile-drawn UI labels; `tools/graphics_labels.py` renders it at size 12 with a 96/255 coverage threshold during the build. The other files in `fonts/` are candidate typefaces supplied for evaluation and are not used by the build.
