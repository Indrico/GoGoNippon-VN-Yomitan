# In-game furigana for Go! Go! Nippon! (2011)

This optional Windows mod uses the game's own BGI renderer to show kana above kanji in Japanese dialogue. You can start the game through Steam as usual. No browser, overlay, Yomitan, OCR, text hook or hotkey is required.

## Install

1. Close the game. Use the original 2011 Steam edition with BGI 1.528. The 2015 and 2016 editions are unsupported.
2. Install Python 3.10 or later (available as `python`) and Node.js with npm.
3. Copy this repository's `Furigana` directory into the game directory containing `BGI.exe` and `sysprg.arc`. The installer should be at `Furigana\Install.cmd`.
4. From that game directory, run `npm ci --prefix Furigana/tools --ignore-scripts` to install Kuromoji and its dependencies.
5. Run `Furigana\Install.cmd`. The installer checks the game version, builds readings locally, backs up the original archive, and replaces four system scripts inside `sysprg.arc`. Keep the folder and backup in place.

## Play

Start the 2011 edition through Steam with any older overlay closed. In **CONFIG → SYSTEM SETTING**, enable **DISPLAY JAPANESE TEXT** and **FURIGANA**. The furigana switch is in the upper left and defaults to ON. Advance a line or restart the game if the panel needs to refresh. The setting persists in `mode.bin`.

## Check or remove

- Run `Check.cmd` to check installed files and simulate the display and menu paths. These checks do not verify visual output.
- Close the game and run `Restore.cmd` to restore the original archive from `sysprg.original.bak`. The installer and local data remain available for reinstallation.
- After Steam restores the original archive, run `Install.cmd` again. The installer refuses to overwrite an unrecognized archive.

## Scope and limitations

Readings are generated offline with Kuromoji. Names and ambiguous readings can be incorrect. The renderer looks up the current Japanese dialogue by exact text. A line with no match remains unchanged. Player names and special formatting can affect matching. Backlog entries, choices and text in images are outside the intended coverage.

The mod leaves the executable, scenario archives and saves unchanged. Keep `readings.bin`, backups, game archives and diagnostic files private. They can contain copyrighted game content.

## Format references

- [EthornellTools](https://github.com/arcusmaximus/EthornellTools) for the BGI system program format.
- [GARbro's ArcBGI.cs](https://github.com/morkt/GARbro/blob/master/ArcFormats/Ethornell/ArcBGI.cs) for PackFile and DSC formats. Copyright (C) 2014–2015 by morkt, [MIT license](https://github.com/morkt/GARbro/blob/master/ArcFormats/Ethornell/ArcBGI.cs#L4-L24).
- [Kuromoji.js](https://github.com/takuyaa/kuromoji.js) 0.1.2 for Japanese tokenization and readings.
