# SoM PDF (Split or Merge PDF)

A Windows program for **merging and splitting PDF files** with page previews – free and open source.

*Polski opis: [README.pl.md](README.pl.md)*

![SoM PDF](docs/window-light.png)

## Features

- **Add files** – PDFs and pictures (JPG, PNG, TIFF, BMP, GIF), by button, `Ctrl+O` or drag and drop (files or a whole
  folder). Password-protected PDFs are supported: the program asks for the password.
- **Pick pages** – page thumbnails of every added file; select them with the mouse or type a range such as `1-3, 7`.
- **Arrange the new document** – drag pages, rotate, duplicate, delete, reverse, sort by file. Unlimited undo/redo.
- **Preview** with zoom up to 600 %.
- **Merge** – saves the arranged pages as one PDF. **Split** – by ranges, every N pages, into equal parts, page by page
  or at the cut marks you place.
- Light and dark theme, 7 languages: English, Polish, German, Spanish, Italian, Ukrainian, Russian.

Original files are never changed. Everything happens on your computer – no document ever leaves it.

## Download

[Releases](https://github.com/Kolachow/som-pdf/releases) – Windows 10/11, 64-bit:

| File | What it is |
|---|---|
| `SoMPDF-Setup-x.y.z.exe` | installer (starts in about half a second, Start menu, “Send to”, “Open with”) |
| `SoMPDF-Portable-x.y.z.exe` | one file, no installation (starts in about 3 seconds) |

## Running from source

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe run.py
.venv\Scripts\python.exe -m pytest -q tests
```

Python 3.12, Windows. Building both versions: `.venv\Scripts\python.exe build_exe.py` (the installer needs
[Inno Setup 6](https://jrsoftware.org/isinfo.php)). Source texts and code comments are in Polish; translations are in
`spinacz/locales` (`python tools/i18n_tool.py check`).

## Licence

SoM PDF is free software: © 2026 Mariusz Kolasiński (Kolachow), [GNU AGPL-3.0 or later](LICENSE).
It uses PyMuPDF (AGPL-3.0), Qt for Python (LGPL-3.0) and other components listed in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
