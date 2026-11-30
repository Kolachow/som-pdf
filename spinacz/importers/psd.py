"""Photoshop (PSD i PSB) → obraz złożony ze wszystkich warstw, zapisany w pliku.

Własny odczyt, bo Pillow nie zna 16 bitów, a każdy dodatkowy kanał bierze za przezroczystość; MuPDF odwraca odcienie
szarości i nie zna Lab. Pojedynczych warstw nie czytamy.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

from . import ConvertError

BITMAP, GRAY, INDEXED, RGB, CMYK, MULTICHANNEL, DUOTONE, LAB = 0, 1, 2, 3, 4, 7, 8, 9
_CHANNELS = {BITMAP: 1, GRAY: 1, INDEXED: 1, RGB: 3, CMYK: 4, DUOTONE: 1, LAB: 3}


@dataclass
class Psd:
    image: object                          # PIL.Image: 1, L, P, RGB albo CMYK
    alpha: object = None                   # PIL.Image L albo None
    dpi: "float | None" = None
    icc: "bytes | None" = None
    notes: list[str] = field(default_factory=list)


class _Reader:
    def __init__(self, fh) -> None:
        self.fh = fh

    def read(self, n: int) -> bytes:
        b = self.fh.read(n)
        if len(b) != n:
            raise ConvertError("damaged", "koniec pliku")
        return b

    def get(self, code: str):
        v = struct.unpack(">" + code, self.read(struct.calcsize(">" + code)))
        return v[0] if len(v) == 1 else v

    def tell(self) -> int:
        return self.fh.tell()

    def seek(self, pos: int) -> None:
        self.fh.seek(pos)


def _resources(data: bytes) -> dict[int, bytes]:
    out, i = {}, 0
    while i + 12 <= len(data) and data[i:i + 4] in (b"8BIM", b"MeSa", b"8B64", b"AgHg", b"PHUT", b"DCSR"):
        rid = struct.unpack(">H", data[i + 4:i + 6])[0]
        name = 1 + data[i + 6]
        i += 6 + name + name % 2
        if i + 4 > len(data):
            break
        size = struct.unpack(">I", data[i:i + 4])[0]
        out.setdefault(rid, data[i + 4:i + 4 + size])
        i += 4 + size + size % 2
    return out


def read(path: str, check_size) -> Psd:
    """check_size(szerokość, wysokość, bajty) rzuca ConvertError, gdy obraz jest zbyt duży."""
    with open(path, "rb") as fh:
        return _read(_Reader(fh), check_size)


def _read(r: _Reader, check_size) -> Psd:
    from PIL import Image, ImageChops

    sig, version, channels, height, width, depth, mode = r.get("4sH6xHIIHH")
    if sig != b"8BPS" or version not in (1, 2) or not 1 <= channels <= 56 or not width or not height:
        raise ConvertError("damaged", "nagłówek")
    if mode not in _CHANNELS or depth not in (1, 8, 16) or (mode == BITMAP) != (depth == 1):
        raise ConvertError("unsupported", f"tryb {mode}, {depth} bitów")
    base = _CHANNELS[mode]
    if channels < base:
        raise ConvertError("damaged", "kanały")
    row = (width + 7) // 8 if depth == 1 else width * depth // 8
    check_size(width, height, row * height * min(channels, base + 1))
    palette = r.read(r.get("I"))
    res = _resources(r.read(r.get("I")))
    size = r.get("Q" if version == 2 else "I")
    start = r.tell()
    merged_alpha = False
    if size >= (12 if version == 2 else 8):
        info = r.get("Q" if version == 2 else "I")
        merged_alpha = info > 0 and r.get("h") < 0        # ujemna liczba warstw: pierwszy dodatkowy kanał = przezroczystość
    r.seek(start + size)
    compression = r.get("H")
    if compression not in (0, 1):
        raise ConvertError("unsupported", f"kompresja {compression}")
    lengths: list[int] = []
    if compression == 1:
        n = height * channels
        lengths = list(struct.unpack(f">{n}{'I' if version == 2 else 'H'}", r.read(n * (4 if version == 2 else 2))))

    def channel(k: int):
        """Kanał jako obraz L (8 bitów) albo 1."""
        if compression == 1:
            data = r.read(sum(lengths[k * height:(k + 1) * height]))
            try:
                im = Image.frombytes("L", (row, height), data, "packbits", "L")
            except (ValueError, OSError) as exc:
                raise ConvertError("damaged", repr(exc))
            raw = im.tobytes() if depth != 8 else b""
        else:
            raw = r.read(row * height)
            im = Image.frombytes("L", (row, height), raw) if depth == 8 else None
        if depth == 1:
            return Image.frombytes("1", (width, height), bytes(b ^ 0xFF for b in raw))       # 1 = czarny
        return Image.frombytes("L", (width, height), raw[::2]) if depth == 16 else im

    bands = [channel(k) for k in range(base)]
    alpha = channel(base) if merged_alpha and channels > base else None
    out = Psd(None, alpha, icc=res.get(1039) or None)
    if depth == 16:
        out.notes.append("16bit")
    if mode in (BITMAP, GRAY, DUOTONE):
        out.image = bands[0]
    elif mode == INDEXED:
        if len(palette) < 768:
            raise ConvertError("damaged", "paleta")
        im = bands[0].copy()
        im.putpalette(bytes(palette[i + 256 * c] for i in range(256) for c in range(3)))
        out.image = im
    elif mode == RGB:
        out.image = Image.merge("RGB", bands)
    elif mode == CMYK:
        out.image = Image.merge("CMYK", [ImageChops.invert(b) for b in bands])
    else:
        out.image, out.icc = _lab_to_rgb(bands), None
    if mode not in (RGB, CMYK, GRAY):
        out.icc = None
    if alpha is not None and _matted(out.image, alpha):
        out.alpha = None                                   # kolory już zmieszane z białym tłem (tak zapisuje Photoshop)
    if 1005 in res and len(res[1005]) >= 16:
        out.dpi = struct.unpack(">I", res[1005][:4])[0] / 65536
    if 1057 in res and len(res[1057]) >= 5 and not res[1057][4]:
        out.notes.append("no_composite")
    return out


def _lab_to_rgb(bands):
    from PIL import Image, ImageCms
    lab = Image.merge("LAB", bands)
    return ImageCms.profileToProfile(lab, ImageCms.createProfile("LAB"), ImageCms.createProfile("sRGB"),
                                     outputMode="RGB")


def _matted(image, alpha) -> bool:
    """Czy całkiem przezroczyste miejsca są białe."""
    clear = alpha.point([255] + [0] * 255)
    if clear.getbbox() is None:
        return True
    im = image.convert("RGB") if image.mode in ("1", "P", "L") else image
    white = 0 if im.mode == "CMYK" else 255
    for i, n in enumerate(im.histogram(clear)):
        if n and i % 256 != white:
            return False
    return True
