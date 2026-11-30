"""Języki interfejsu: nazwy, formy mnogie, odpowiedniki w Qt, Windows i Inno Setup (bez Qt).

Z tej samej tabeli korzystają program (i18n.py, qtlang.py), instalator (tools/gen_installer_langs.py) i narzędzia.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    code: str               # także /LANG= i [Languages] instalatora, klucz „language” w ustawieniach
    native: str             # nazwa w tym języku
    english: str
    polish: str
    plural: str             # nazwa reguły z PLURAL_RULES
    qt: str                 # QLocale (format liczb); dla języków, których Qt nie zna – najbliższy
    langid: int = 0         # identyfikator języka Windows; 0 = brak
    inno: str = ""          # plik tłumaczenia Inno Setup; pusty = własny w installer/languages


_ROWS = (
    # --- język źródłowy, zastępczy i pierwsze wydania
    ("pl", "Polski", "Polish", "polski", "pl", "pl_PL", 0x0415, "Polish"),
    ("en", "English", "English", "angielski", "one", "en_US", 0x0409, "Default"),
    ("de", "Deutsch", "German", "niemiecki", "one", "de_DE", 0x0407, "German"),
    ("es", "Español", "Spanish", "hiszpański", "one", "es_ES", 0x0C0A, "Spanish"),
    ("it", "Italiano", "Italian", "włoski", "one", "it_IT", 0x0410, "Italian"),
    ("uk", "Українська", "Ukrainian", "ukraiński", "east", "uk_UA", 0x0422, "Ukrainian"),
    ("ru", "Русский", "Russian", "rosyjski", "east", "ru_RU", 0x0419, "Russian"),
    # --- pozostałe języki państwowe Europy
    ("be", "Беларуская", "Belarusian", "białoruski", "east", "be_BY", 0x0423, ""),
    ("bg", "Български", "Bulgarian", "bułgarski", "one", "bg_BG", 0x0402, "Bulgarian"),
    ("bs", "Bosanski", "Bosnian", "bośniacki", "south", "bs_BA", 0x141A, ""),
    ("ca", "Català", "Catalan", "kataloński", "one", "ca_ES", 0x0403, "Catalan"),
    ("cs", "Čeština", "Czech", "czeski", "west", "cs_CZ", 0x0405, "Czech"),
    ("da", "Dansk", "Danish", "duński", "one", "da_DK", 0x0406, "Danish"),
    ("el", "Ελληνικά", "Greek", "grecki", "one", "el_GR", 0x0408, ""),
    ("et", "Eesti", "Estonian", "estoński", "one", "et_EE", 0x0425, ""),
    ("fi", "Suomi", "Finnish", "fiński", "one", "fi_FI", 0x040B, "Finnish"),
    ("fr", "Français", "French", "francuski", "zero_one", "fr_FR", 0x040C, "French"),
    ("ga", "Gaeilge", "Irish", "irlandzki", "ga", "ga_IE", 0x083C, ""),
    ("hr", "Hrvatski", "Croatian", "chorwacki", "south", "hr_HR", 0x041A, ""),
    ("hu", "Magyar", "Hungarian", "węgierski", "one", "hu_HU", 0x040E, "Hungarian"),
    ("is", "Íslenska", "Icelandic", "islandzki", "ends_one", "is_IS", 0x040F, ""),
    ("lb", "Lëtzebuergesch", "Luxembourgish", "luksemburski", "one", "lb_LU", 0x046E, ""),
    ("lt", "Lietuvių", "Lithuanian", "litewski", "lt", "lt_LT", 0x0427, ""),
    ("lv", "Latviešu", "Latvian", "łotewski", "lv", "lv_LV", 0x0426, ""),
    ("mk", "Македонски", "Macedonian", "macedoński", "ends_one", "mk_MK", 0x042F, ""),
    ("mt", "Malti", "Maltese", "maltański", "mt", "mt_MT", 0x043A, ""),
    ("nb", "Norsk bokmål", "Norwegian Bokmål", "norweski (bokmål)", "one", "nb_NO", 0x0414, "Norwegian"),
    ("nl", "Nederlands", "Dutch", "niderlandzki", "one", "nl_NL", 0x0413, "Dutch"),
    ("pt", "Português", "Portuguese", "portugalski", "one", "pt_PT", 0x0816, "Portuguese"),
    ("ro", "Română", "Romanian", "rumuński", "ro", "ro_RO", 0x0418, ""),
    ("sk", "Slovenčina", "Slovak", "słowacki", "west", "sk_SK", 0x041B, "Slovak"),
    ("sl", "Slovenščina", "Slovenian", "słoweński", "sl", "sl_SI", 0x0424, "Slovenian"),
    ("sq", "Shqip", "Albanian", "albański", "one", "sq_AL", 0x041C, ""),
    ("sr", "Српски", "Serbian (Cyrillic)", "serbski (cyrylica)", "south", "sr_Cyrl_RS", 0x281A, ""),
    ("sr_latn", "Srpski", "Serbian (Latin)", "serbski (łacinka)", "south", "sr_Latn_RS", 0x241A, ""),
    ("sv", "Svenska", "Swedish", "szwedzki", "one", "sv_SE", 0x041D, "Swedish"),
    ("tr", "Türkçe", "Turkish", "turecki", "one", "tr_TR", 0x041F, "Turkish"),
    # --- języki regionalne
    ("ast", "Asturianu", "Asturian", "asturyjski", "one", "ast_ES", 0, ""),
    ("ba", "Башҡортса", "Bashkir", "baszkirski", "none", "ba_RU", 0x046D, ""),
    ("br", "Brezhoneg", "Breton", "bretoński", "br", "br_FR", 0x047E, ""),
    ("co", "Corsu", "Corsican", "korsykański", "one", "co_FR", 0x0483, "Corsican"),
    ("csb", "Kaszëbsczi", "Kashubian", "kaszubski", "pl", "pl_PL", 0, ""),
    ("cv", "Чӑвашла", "Chuvash", "czuwaski", "none", "cv_RU", 0, ""),
    ("cy", "Cymraeg", "Welsh", "walijski", "cy", "cy_GB", 0x0452, ""),
    ("dsb", "Dolnoserbšćina", "Lower Sorbian", "dolnołużycki", "sl", "dsb_DE", 0x082E, ""),
    ("eu", "Euskara", "Basque", "baskijski", "one", "eu_ES", 0x042D, ""),
    ("fo", "Føroyskt", "Faroese", "farerski", "one", "fo_FO", 0x0438, ""),
    ("fur", "Furlan", "Friulian", "friulski", "one", "fur_IT", 0, ""),
    ("fy", "Frysk", "West Frisian", "zachodniofryzyjski", "one", "fy_NL", 0x0462, ""),
    ("gd", "Gàidhlig", "Scottish Gaelic", "szkocki gaelicki", "gd", "gd_GB", 0x0491, ""),
    ("gl", "Galego", "Galician", "galisyjski", "one", "gl_ES", 0x0456, ""),
    ("gv", "Gaelg", "Manx", "manx", "gv", "gv_IM", 0, ""),
    ("hsb", "Hornjoserbšćina", "Upper Sorbian", "górnołużycki", "sl", "hsb_DE", 0x042E, ""),
    ("kw", "Kernewek", "Cornish", "kornijski", "kw", "kw_GB", 0, ""),
    ("nds", "Plattdüütsch", "Low German", "dolnoniemiecki", "one", "nds_DE", 0, ""),
    ("nn", "Norsk nynorsk", "Norwegian Nynorsk", "norweski (nynorsk)", "one", "nn_NO", 0x0814, ""),
    ("oc", "Occitan", "Occitan", "oksytański", "zero_one", "oc_FR", 0x0482, ""),
    ("rm", "Rumantsch", "Romansh", "retoromański", "one", "rm_CH", 0x0417, ""),
    ("sc", "Sardu", "Sardinian", "sardyński", "one", "sc_IT", 0, ""),
    ("se", "Davvisámegiella", "Northern Sami", "północnolapoński", "dual", "se_NO", 0x043B, ""),
    ("szl", "Ślōnski", "Silesian", "śląski", "pl", "szl_PL", 0, ""),
    ("tt", "Татарча", "Tatar", "tatarski", "none", "tt_RU", 0x0444, ""),
)
TABLE: dict[str, Language] = {row[0]: Language(*row) for row in _ROWS}

# Alfabet łaciński powstaje z cyrylicy (odwzorowanie jednoznaczne), bez osobnego katalogu.
TRANSLITERATED = {"sr_latn": "sr"}

# Inne znaczniki języka, które może podać system → kod z tabeli (po podznaczniku języka, bez regionu).
ALIASES = {"no": "nb", "sh": "sr_latn", "mo": "ro", "gsw": "de", "hbs": "sr_latn"}


# --------------------------------------------------------------------------
# Formy mnogie – CLDR dla liczb całkowitych (tests/test_languages.py porównuje z ICU z Windows)
# --------------------------------------------------------------------------

def _one(n):
    return 0 if n == 1 else 1


def _zero_one(n):
    return 0 if n in (0, 1) else 1


def _ends_one(n):
    return 0 if n % 10 == 1 and n % 100 != 11 else 1


def _pl(n):
    if n == 1:
        return 0
    return 1 if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 2


def _slavic(n):
    if n % 10 == 1 and n % 100 != 11:
        return 0
    return 1 if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 2


def _west(n):
    return 0 if n == 1 else 1 if 2 <= n <= 4 else 2


def _sl(n):
    return {1: 0, 2: 1, 3: 2, 4: 2}.get(n % 100, 3)


def _lt(n):
    if 11 <= n % 100 <= 19 or n % 10 == 0:
        return 2
    return 0 if n % 10 == 1 else 1


def _lv(n):
    if n % 10 == 0 or 11 <= n % 100 <= 19:
        return 0
    return 1 if n % 10 == 1 else 2


def _ro(n):
    if n == 1:
        return 0
    return 1 if n == 0 or 1 <= n % 100 <= 19 else 2


def _mt(n):
    if n in (1, 2):
        return n - 1
    if n == 0 or 3 <= n % 100 <= 10:
        return 2
    return 3 if 11 <= n % 100 <= 19 else 4


def _ga(n):
    return n - 1 if n in (1, 2) else 2 if 3 <= n <= 6 else 3 if 7 <= n <= 10 else 4


def _gd(n):
    if n in (1, 11):
        return 0
    if n in (2, 12):
        return 1
    return 2 if 3 <= n <= 10 or 13 <= n <= 19 else 3


def _gv(n):
    if n % 10 in (1, 2):
        return n % 10 - 1
    return 2 if n % 20 == 0 else 3


def _cy(n):
    return {0: 0, 1: 1, 2: 2, 3: 3, 6: 4}.get(n, 5)


def _kw(n):
    if n in (0, 1):
        return n
    if (n % 100 in (2, 22, 42, 62, 82) or n % 1000 == 0 and (1000 <= n % 100000 <= 20000
            or n % 100000 in (40000, 60000, 80000)) or n % 1000000 == 100000):
        return 2
    if n % 100 in (3, 23, 43, 63, 83):
        return 3
    return 4 if n % 100 in (1, 21, 41, 61, 81) else 5


def _br(n):
    if n % 10 == 1 and n % 100 not in (11, 71, 91):
        return 0
    if n % 10 == 2 and n % 100 not in (12, 72, 92):
        return 1
    if n % 10 in (3, 4, 9) and not (10 <= n % 100 <= 19 or 70 <= n % 100 <= 79 or 90 <= n % 100 <= 99):
        return 2
    return 3


def _dual(n):
    return n - 1 if n in (1, 2) else 2


# nazwa reguły → (liczba form, numer formy dla n ≥ 0)
PLURAL_RULES = {
    "none": (1, lambda n: 0), "one": (2, _one), "zero_one": (2, _zero_one), "ends_one": (2, _ends_one),
    "pl": (3, _pl), "east": (3, _slavic), "south": (3, _slavic), "west": (3, _west), "lt": (3, _lt), "lv": (3, _lv),
    "ro": (3, _ro), "dual": (3, _dual), "sl": (4, _sl), "gd": (4, _gd), "gv": (4, _gv), "br": (4, _br),
    "mt": (5, _mt), "ga": (5, _ga), "cy": (6, _cy), "kw": (6, _kw),
}


# --------------------------------------------------------------------------
# Serbski łacinką
# --------------------------------------------------------------------------

_SR = dict(zip("абвгдђежзијклљмнњопрстћуфхцчџш",
               "a b v g d đ e ž z i j k l lj m n nj o p r s t ć u f h c č dž š".split()))


def serbian_latin(text: str) -> str:
    out = []
    for i, ch in enumerate(text):
        low = ch.lower()
        lat = _SR.get(low)
        if lat is None:
            out.append(ch)
        elif ch == low:
            out.append(lat)
        elif len(lat) == 2:
            # Љ/Њ/Џ w wyrazie pisanym wielkimi literami: LJ, w zwykłym: Lj
            neighbours = text[max(0, i - 1):i] + text[i + 1:i + 2]
            caps = any(c.isalpha() and c.isupper() for c in neighbours) and not any(
                c.isalpha() and c.islower() for c in text[i + 1:i + 2])
            out.append(lat.upper() if caps else lat.capitalize())
        else:
            out.append(lat.upper())
    return "".join(out)
