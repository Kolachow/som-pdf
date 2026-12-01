# Third-party components

SoM PDF itself is licensed under the GNU Affero General Public License v3.0 or later (see [LICENSE](LICENSE)).
The Windows builds contain the components below, each under its own licence.

| Component | Licence | Source |
|---|---|---|
| PyMuPDF / MuPDF (PDF engine), © Artifex Software, Inc. | AGPL-3.0 | https://github.com/pymupdf/PyMuPDF, https://mupdf.com |
| Qt 6 and Qt for Python (PySide6, shiboken6), © The Qt Company Ltd. and other contributors | LGPL-3.0 ([LGPL-3.0](licenses/LGPL-3.0.txt), [GPL-3.0](licenses/GPL-3.0.txt)) | https://code.qt.io, https://pypi.org/project/PySide6-Essentials/ |
| Pillow (image import) and the libraries bundled with it: libjpeg-turbo, libtiff, OpenJPEG, Little CMS, libwebp, libavif, dav1d and others | MIT-CMU and others ([Pillow](licenses/Pillow.txt)) | https://github.com/python-pillow/Pillow |
| libaom (AV1 codec inside Pillow), © Alliance for Open Media | BSD-2-Clause and the [AOM Patent License 1.0](https://aomedia.org/license/patent-license/) ([AOM](licenses/AOM.txt)) | https://aomedia.googlesource.com/aom/ |
| GhostPDL 10.08.0 (EPS, PostScript and PCL import), © Artifex Software, Inc.; **modified**: only PostScript, PCL and PDF output, printer fonts replaced by URW Base 35 | AGPL-3.0; bundled libraries under their own licences ([GhostPDL](licenses/GhostPDL.txt)) | https://github.com/ArtifexSoftware/ghostpdl-downloads, build script: [tools/ghostpdl](tools/ghostpdl/build.py), the exact source: `ghostpdl-10.08.0-sompdf-source.tar.xz` in the [release](https://github.com/Kolachow/som-pdf/releases/tag/v1.5.0) |
| URW Base 35 fonts 20200910, © URW++ | AGPL-3.0 with the font embedding exception ([GhostPDL](licenses/GhostPDL.txt)) | https://github.com/ArtifexSoftware/urw-base35-fonts |
| Python, © Python Software Foundation | PSF-2.0 ([Python](licenses/Python.txt)) | https://www.python.org |
| Tcl/Tk (start-up picture of the portable version) | BSD-style (included in [Python](licenses/Python.txt)) | https://www.tcl-lang.org |
| PyInstaller boot loader | GPL-2.0 with the boot loader exception | https://github.com/pyinstaller/pyinstaller |
| Lucide icons | ISC ([Lucide](licenses/Lucide.txt)) | https://lucide.dev |
| Inno Setup (installer) | Inno Setup License | https://jrsoftware.org/isinfo.php |
| Microsoft Visual C++ runtime | Microsoft redistributable terms | https://visualstudio.microsoft.com |

Qt is linked dynamically; its libraries can be replaced in the installed program's `_internal\PySide6` folder.
The application icon and the illustration are original vector drawings based on concepts generated in Canva.

In the signed releases the PyMuPDF, Pillow and GhostPDL libraries carry the digital signature of the publisher of SoM PDF,
because their authors do not sign them. The signature confirms where the files come from, not their authorship; apart
from it the PyMuPDF and Pillow files are unchanged.

Exact versions are pinned in [requirements.txt](requirements.txt) and [requirements-dev.txt](requirements-dev.txt).
The complete source of every SoM PDF release is available at https://github.com/Kolachow/som-pdf.
