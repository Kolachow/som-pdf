# SoM PDF (Split or Merge PDF)

A Windows program for **merging and splitting PDF files** with page previews – free and open source.

*Polski opis: [README.pl.md](README.pl.md)*

![SoM PDF](docs/window-light.png)

## Features

- **Add files** – PDFs, pictures (JPG, PNG, TIFF, BMP, GIF, WebP, AVIF, PSD, PCX), SVG and EPS/PostScript drawings and PCL print
  files, by button, `Ctrl+O` or drag and drop (files or a whole folder). Drawings stay vector drawings with real text. Password-protected PDFs are supported: the program asks for the password.
- **Pick pages** – page thumbnails of every added file; select them with the mouse or type a range such as `1-3, 7`.
- **Arrange the new document** – drag pages, rotate, duplicate, delete, reverse, sort by file. Unlimited undo/redo.
- **Preview** with zoom up to 600 %.
- **PDF/A, PDF/X and digital signatures** – the file list shows what a file declares; a file saved whole and unchanged is
  copied byte for byte, and when a new file loses the conformance or the signature, the program says so (the visible mark
  of the former signature stays on the page).
- **Merge** – saves the arranged pages as one PDF. **Split** – by ranges, every N pages, into equal parts, page by page
  or at the cut marks you place.
- **Edit a page** (`Ctrl+E`) – add text, pictures (or a page of another file), lines, arrows, boxes, freehand drawing,
  a **watermark** on chosen pages and your **signature** (drawn, typed or from a picture). Everything you add can be
  moved, changed or removed later, also after saving.
- **Change what is already on the page** – the *Content* tool of the same window moves, resizes, turns, recolours and
  deletes original pictures, shapes and groups; pictures can be replaced and cropped, shapes have editable nodes, groups
  open with a double click, and a change can be repeated on every page with the same picture or group. A deleted object
  is removed from the file; covering something or cropping a picture only hides it.
- **Change the text of the page** – every line of text is an object, too: move it, turn it, change its size, colour or
  opacity, delete it, or double-click it and type. A colour chosen while typing is the colour of the selected words, or of
  what you type next. New words use the fonts of the page; characters those fonts do not have are written with a similar
  font of your computer, and the panel says which. With *Change the whole paragraph* the text wraps and flows on to the
  next lines of its paragraph (what is below the paragraph does not move). Hebrew and Arabic text, written from right to
  left, can be changed, too. This is not a certified redaction tool.
  ![The page editing window](docs/edit-window.png)
- **Links, comments and forms** – in the same window: links to a web address, e-mail or page, highlights, underlines,
  strikethroughs and notes with text, and filling in form fields (text, check boxes, lists). Existing links and comments
  can be changed and deleted, too. The program does not create new fields and never runs scripts in forms.
- **Digital signature** – the shield in the top bar (*Save and sign*): signs with a certificate from Windows – a smart
  card, your provider's program (such as SimplySign) or the system store – as PAdES (ETSI.CAdES.detached, SHA-256).
  Earlier signatures of a file saved unchanged stay valid. Optional: a visible mark on the page, an existing signature
  field, a reason, and a time stamp from a server whose address you enter. The PIN is asked for by Windows or the
  certificate provider, never by the program.
- **Print** (`Ctrl+P`) – the whole document, selected pages or page numbers; copies, two-sided, paper size, scale,
  grey, with a preview of the sheet and access to every option of the printer.
- **Share** – the Windows share sheet, a new e-mail message with the file attached, copy the file, open it in another
  program, or drag it straight from the button. Nothing is sent without a window in which you confirm it.
- Light and dark theme. The program and its installer speak **61 European languages** (see [Languages](#languages)).

Signatures you choose to keep are stored only on your computer, in `%LOCALAPPDATA%\SoMPDF\signatures` (they stay there
after the program is removed). A drawn signature is a picture – *Save and sign* makes one with a certificate.

Original files are never changed. Everything happens on your computer – no document leaves it unless you share it yourself. The only network
connections are the optional check for a new version (GitHub; version number and the update file) and – only when you turn
it on for a signature – the time stamp server you enter (it receives just the digest of the signature).

## Download

[Releases](https://github.com/Kolachow/som-pdf/releases) – Windows 10/11, 64-bit:

| File | What it is |
|---|---|
| `SoMPDF-Setup-x.y.z.exe` | installer (starts in about half a second, Start menu, “Send to”, “Open with”) |
| `SoMPDF-Portable-x.y.z.exe` | one file, no installation (starts in about 3 seconds) |

Both files are digitally signed (“Open Source Developer Mariusz Kolasiński”), and so is every library inside them – by
its author or, where the author does not sign it (PyMuPDF, Pillow, GhostPDL), by the publisher of SoM PDF.

## Languages

The first start uses the language of Windows; the language button in the header (a searchable list) changes it at any
time. The installer offers the language of Windows too.

- Official languages of European countries (36): Albanian, Belarusian, Bosnian, Bulgarian, Catalan, Croatian, Czech,
  Danish, Dutch, English, Estonian, Finnish, French, German, Greek, Hungarian, Icelandic, Irish, Italian, Latvian,
  Lithuanian, Luxembourgish, Macedonian, Maltese, Norwegian Bokmål, Polish, Portuguese, Romanian, Russian, Serbian
  (Cyrillic and Latin), Slovak, Slovenian, Spanish, Swedish, Turkish, Ukrainian.
- Regional and minority languages (25): Asturian, Bashkir, Basque, Breton, Chuvash, Cornish, Corsican, Faroese, Friulian,
  Galician, Kashubian, Low German, Lower Sorbian, Manx, Northern Sami, Norwegian Nynorsk, Occitan, Romansh, Sardinian,
  Scottish Gaelic, Silesian, Tatar, Upper Sorbian, Welsh, West Frisian.

Most translations were prepared with AI and have not been proofread by native speakers – especially the regional ones
may contain mistakes. Corrections are welcome: [open an issue](https://github.com/Kolachow/som-pdf/issues) or send a
pull request (`spinacz/locales/<code>.py`, `installer/languages/<code>.isl`).

## Updates

- The installed program checks for a new version right after it starts (or once a day / week / month – *Settings*, the
  gear icon; the check can be switched off). Without an internet connection it simply starts as usual.
- When there is a new version you decide: **install now** or **at the next start**. The portable version only notifies
  you and opens the download page.
- The installer checks for a newer version first. If there is one, it downloads and installs that; without internet it
  installs its own version.
- An update is accepted only when all of the following match: the ECDSA P-256 signature of the release (`.issig`, key
  built into the program), the Authenticode signature of the publisher with a time stamp, and the product name and
  version number in the file. A failed update restores the previous version. Copies built from source never connect
  to the network.

## Running from source

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe run.py
.venv\Scripts\python.exe -m pytest -q tests
```

EPS and PCL need `vendor\gpdldll64.dll`; [tools/ghostpdl/build.py](tools/ghostpdl/build.py) compiles it (Visual Studio
Build Tools). Without it the program works and simply does not open these two formats.

Python 3.12, Windows. Building both versions: `.venv\Scripts\python.exe build_exe.py` (the installer needs
[Inno Setup 6](https://jrsoftware.org/isinfo.php)). Releases are built with `--sign` and prepared by
`tools/release.py`. Source texts and code comments are in Polish; translations are in
`spinacz/locales` (`python tools/i18n_tool.py check`), the list of languages in `spinacz/languages.py`
(`python tools/gen_installer_langs.py` updates the installer's list).

## Licence

SoM PDF is free software: © 2026 Mariusz Kolasiński (Kolachow), [GNU AGPL-3.0 or later](LICENSE).
It uses PyMuPDF (AGPL-3.0), Qt for Python (LGPL-3.0) and other components listed in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
