"""Języki instalatora: installer/languages.iss (spis języków i rozpoznawanie języka Windows) z spinacz/languages.py.

    python tools/gen_installer_langs.py            – zapisuje installer/languages.iss
    python tools/gen_installer_langs.py --check    – tylko sprawdza, czy plik jest aktualny

Teksty (installer/languages/<kod>.isl) są pisane ręcznie: nazwa i identyfikator języka, komunikaty kreatora (dla
języków bez pliku w Inno Setup) i teksty własne instalatora. Serbski łacinką powstaje tu z cyrylicy.
"""
from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from spinacz import i18n, languages  # noqa: E402

FOLDER = os.path.join(ROOT, "installer", "languages")
TARGET = os.path.join(ROOT, "installer", "languages.iss")
# kreator i LanguageOfWindows() biorą pierwszy język o tym samym identyfikatorze podstawowym, gdy żaden nie pasuje
# dokładnie (np. niemiecki z Austrii) – w tych grupach kolejność ma znaczenie
FIRST = ("en", "sr", "sr_latn", "hr", "bs", "nb", "nn", "hsb", "dsb")


def order() -> list[str]:
    return [*FIRST, *(code for code in i18n.LANGUAGES if code not in FIRST)]


def messages_file(code: str) -> str:
    lang = languages.TABLE[code]
    base = "compiler:Default.isl" if lang.inno in ("", "Default") else rf"compiler:Languages\{lang.inno}.isl"
    return rf"{base},languages\{code}.isl"


def script() -> str:
    out = ["; Tworzy tools/gen_installer_langs.py z spinacz/languages.py – nie zmieniać ręcznie.", "",
           "; pierwszy = domyślny, gdy języka systemu nie ma na liście (jak w programie: angielski)", "[Languages]"]
    out += [f'Name: "{code}"; MessagesFile: "{messages_file(code)}"' for code in order()]
    out += ["", "[Code]",
            "{ Język kreatora dla języka interfejsu Windows – tak samo dobiera go Inno Setup (uilanguage): najpierw ten",
            "  sam identyfikator, potem pierwszy z tym samym językiem podstawowym, na końcu angielski. }",
            "function LanguageOfWindows(const LangID: Integer): String;", "begin", "  Result := '';", "  case LangID of"]
    known = [code for code in order() if languages.TABLE[code].langid]
    out += [f"    ${languages.TABLE[code].langid:04X}: Result := '{code}';" for code in known]
    out += ["  end;", "  if Result = '' then", "    case LangID and $3FF of"]
    seen: set[int] = set()
    for code in known:
        primary = languages.TABLE[code].langid & 0x3FF
        if primary not in seen:
            seen.add(primary)
            out.append(f"      ${primary:02X}: Result := '{code}';")
    out += ["    else", "      Result := 'en';", "    end;", "end;", ""]
    return "\n".join(out)


def language_of_windows(langid: int) -> str:
    """Odpowiednik funkcji z instalatora (dla testów)."""
    known = [code for code in order() if languages.TABLE[code].langid]
    for match in (lambda x: x == langid, lambda x: x & 0x3FF == langid & 0x3FF):
        for code in known:
            if match(languages.TABLE[code].langid):
                return code
    return "en"


def read(path: str) -> str:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return fh.read().replace("\r\n", "\n")


def write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write(text)


def transliterated() -> dict[str, str]:
    """Pliki powstające z innych: serbski łacinką."""
    out = {}
    for code, source in languages.TRANSLITERATED.items():
        lang = languages.TABLE[code]
        _, _, text = read(os.path.join(FOLDER, source + ".isl")).partition("\n")
        text = languages.serbian_latin(text)
        text = re.sub(r"(?m)^LanguageName=.*$", f"LanguageName={lang.native}", text)
        text = re.sub(r"(?m)^LanguageID=.*$", f"LanguageID=${lang.langid:04X}", text)
        out[code] = f"; {lang.native} – SoM PDF; tworzy tools/gen_installer_langs.py z {source}.isl\n{text}"
    return out


def outputs() -> dict[str, str]:
    return {TARGET: script(), **{os.path.join(FOLDER, c + ".isl"): t for c, t in transliterated().items()}}


def main() -> int:
    stale = []
    for path, text in outputs().items():
        if not os.path.isfile(path) or read(path) != text:
            stale.append(os.path.relpath(path, ROOT))
            if "--check" not in sys.argv:
                write(path, text)
    print("\n".join(stale) or "aktualne")
    return 1 if stale and "--check" in sys.argv else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
