"""Komu ufa mechanizm aktualizacji. Nic z tego nie da się zmienić ustawieniem, zmienną środowiskową ani parametrem.

Aktualizacje działają tylko, gdy (wszystkie warunki naraz):
  * są tu klucze i reguła wydawcy,
  * program działa z pliku .exe podpisanego zgodnie z regułą wydawcy.
Kopie zbudowane samodzielnie ze źródeł (niepodpisane) niczego nie sprawdzają i nie pobierają.
"""
from __future__ import annotations

from dataclasses import dataclass

REPO_URL = "https://github.com/Kolachow/som-pdf"
USER_AGENT = "SoMPDF-Update"
PRODUCT_NAME = "SoM PDF"

# Pobieranie tylko z tych serwerów (także po przekierowaniu)
ALLOWED_HOSTS = ("github.com",)
ALLOWED_SUFFIXES = (".githubusercontent.com",)


@dataclass(frozen=True)
class Key:
    """Klucz publiczny ECDSA P-256 (nazwy jak w pliku .ispublickey z ISSigTool)."""
    key_id: str
    x: str
    y: str


@dataclass(frozen=True)
class Publisher:
    """Wydawca podpisu: porównywane są pola certyfikatu, a nie odcisk – certyfikat jest co roku odnawiany."""
    common_name: str
    organization: str
    country: str
    issuer_organization: str


# Bieżący i zapasowy klucz podpisu wydań. Klucze prywatne nigdy nie leżą w repozytorium.
KEYS: "tuple[Key, ...]" = (
    Key(key_id="c01c073b8749c521906dd6aee610b040d957f66015a2c95ab4b7d195f9fd5f91",      # bieżący
        x="2978ae217c8ccaaad6ba018bdf5b8db8777f446ed1c32bd6c374f17ac0d51c07",
        y="424a359f1fad588aab2e8841deaf41d2af0b446a3f70ca84b6c120974cb59192"),
    Key(key_id="169dc47bf30d7b82fac5b4d52df25a5fa23ec38f6f60572d11b28aff4684f189",      # zapasowy
        x="9e9f9a5ae7904d4639af66ec0f73ebc4fa6c8810f10e036d138611c9bf85042a",
        y="fc6015ede1b37c1a893dfe3bede03a410417ffb187628539144b79b1af73d9fd"),
)

PUBLISHERS: "tuple[Publisher, ...]" = (
    Publisher(common_name="Open Source Developer Mariusz Kolasiński", organization="Open Source Developer",
              country="PL", issuer_organization="Asseco Data Systems S.A."),
)
