"""Tworzy przykładowe pliki PDF do testów i zrzutów ekranu."""
import os
import sys
import pymupdf as fitz

OUT = os.path.join(os.path.dirname(__file__), "samples")
os.makedirs(OUT, exist_ok=True)

PALETTES = [((0.37, 0.52, 0.68), "Raport kwartalny"), ((0.50, 0.68, 0.59), "Umowa najmu"),
            ((0.85, 0.60, 0.42), "Faktura"), ((0.62, 0.52, 0.75), "Prezentacja")]


def make(name, title, color, n, landscape_every=0):
    d = fitz.open()
    for i in range(n):
        w, h = (842, 595) if landscape_every and (i + 1) % landscape_every == 0 else (595, 842)
        pg = d.new_page(width=w, height=h)
        pg.draw_rect(fitz.Rect(0, 0, w, 110), color=None, fill=color)
        pg.insert_text((48, 70), title, fontsize=30, color=(1, 1, 1), fontname="helv")
        pg.insert_text((48, 96), f"Strona {i + 1} z {n}", fontsize=13, color=(1, 1, 1), fontname="helv")
        y = 150
        for k in range(14):
            ww = (w - 96) * (0.55 + 0.4 * ((k * 37 + i * 13) % 10) / 10)
            pg.draw_rect(fitz.Rect(48, y, 48 + ww, y + 9), color=None, fill=(0.82, 0.83, 0.85))
            y += 26
            if y > h - 200:
                break
        # wykres
        bx = 48
        for k in range(6):
            bh = 30 + ((k * 29 + i * 17) % 90)
            pg.draw_rect(fitz.Rect(bx, h - 70 - bh, bx + 40, h - 70), color=None, fill=color)
            bx += 56
        pg.insert_text((w - 90, h - 30), f"{i + 1}", fontsize=14, color=(0.4, 0.4, 0.4), fontname="helv")
    p = os.path.join(OUT, name)
    d.save(p)
    d.close()
    return p


make("raport_kwartalny.pdf", "Raport kwartalny", PALETTES[0][0], 12, landscape_every=5)
make("umowa_najmu.pdf", "Umowa najmu", PALETTES[1][0], 5)
make("faktura_2026_10.pdf", "Faktura 10/2026", PALETTES[2][0], 2)
make("prezentacja.pdf", "Prezentacja", PALETTES[3][0], 8, landscape_every=1)
# zabezpieczony hasłem "test"
d = fitz.open(os.path.join(OUT, "umowa_najmu.pdf"))
d.save(os.path.join(OUT, "zabezpieczony.pdf"), encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="test", owner_pw="test")
d.close()
# duży plik
make("duzy_200_stron.pdf", "Duży dokument", (0.45, 0.55, 0.6), 200)
print("ok", os.listdir(OUT))
