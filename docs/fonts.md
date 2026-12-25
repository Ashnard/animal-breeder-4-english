# Fonts

`tools/font.py` contains the proportional letters used for all Spanish text, drawn for this project. Each hex pair is one column, with bit 0 as the top row. Capitals are six pixels tall and descenders reach the seventh row. Bit 7 is an extra row above the capitals, used only by accents and only in the first four columns. Each glyph advances by its ink width plus one pixel. Typed names and numbers inside sentences use the same letters at the same spacing. The naming screen and right-aligned number fields print one character per tile, so `tools/build.py` puts these letters, and the six-pixel `WIDE_DIGITS`, into the game's own font. Kana, ♡ and ☆ there are the originals.

Keep every glyph width as it is. The game saves a pet's default name as species tile numbers, and those depend on the widths, so changing one garbles names in existing saves. The same goes for the `NARROW` cuts in `tools/species.py`, used for names wider than 64 pixels.

`tools/graphics_labels.py` draws the tile-based labels with the same letters.
