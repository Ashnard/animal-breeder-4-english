# Fonts

`tools/font.py` contains the proportional letters used for all English text, drawn for this project. Each hex pair is one column, with bit 0 as the top row. Capitals are six pixels tall and descenders reach the seventh row. Each glyph advances by its ink width plus one pixel. The keyboard and typed names keep the game's native font.

Keep every glyph width as it is. The game saves a pet's default name as species tile numbers, and those depend on the widths, so changing one garbles names in existing saves. The same goes for the `NARROW` cuts in `tools/species.py`, used for names wider than 64 pixels.

`tools/graphics_labels.py` draws the tile-based labels with the same letters.
