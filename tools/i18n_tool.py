"""Narzędzie tłumaczeń SoM PDF.

    python tools/i18n_tool.py extract [--json PLIK]   lista komunikatów z kodu (tr/ntr/N_/Lazy)
    python tools/i18n_tool.py check [kod ...]         sprawdza katalogi (braki, nadmiar, pola {..}, formy mnogie)
    python tools/i18n_tool.py scan                    polskie literały w kodzie, które nie przechodzą przez tr()
    python tools/i18n_tool.py template KOD [--out P]  szkielet katalogu (istniejące tłumaczenia + braki)
    python tools/i18n_tool.py stats                   liczba komunikatów i stan katalogów

Kod wyjścia check/scan ≠ 0, gdy są błędy. Linia z komentarzem „# i18n: ignore” jest pomijana przez scan.
"""
from __future__ import annotations

import argparse
import ast
import importlib
import json
import os
import re
import string
import sys
from dataclasses import dataclass, field

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "spinacz")
sys.path.insert(0, ROOT)

from spinacz import i18n, languages  # noqa: E402

SKIP_FILES = {"i18n.py", "lucide_data.py"}
# pliki tylko dla deweloperów / testów – scan ich nie zgłasza
SCAN_SKIP = {"selftest.py", "automation.py", "languages.py"}          # languages.py: polskie nazwy języków
POLISH = re.compile(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
POLISH_ONLY = re.compile(r"[ąćęłńśźżĄĆĘŁŃŚŹŻ]")      # bez ó (hiszpański)
# języki, które same używają niektórych z tych liter
OWN_LETTERS = {"csb": "ąćęłńśźż", "szl": "ąćęłńśźż", "lt": "ąę", "mt": "ż", "hr": "ć", "bs": "ć", "sr_latn": "ć",
               "hsb": "ćłńśź", "dsb": "ćłńśź"}


def polish_letters(text: str, lang: str):
    """Litery, po których widać nieprzetłumaczony polski tekst (None = brak)."""
    own = OWN_LETTERS.get(lang, "")
    return next((m for m in POLISH_ONLY.finditer(text) if m.group().lower() not in own), None)


def forms_of_one_number(lang: str) -> set[int]:
    """Numery form mnogich używanych tylko dla jednej liczby (np. 1) – w nich {n} można pominąć."""
    count: dict[int, int] = {}
    for n in range(1000):
        i = i18n.plural_index(lang, n)
        count[i] = count.get(i, 0) + 1
    return {i for i, c in count.items() if c == 1}
POLISH_WORDS = re.compile(
    r"\b(strona|strony|stron|plik|pliki|plików|dodaj|zapisz|usuń|podziel|obróć|zaznacz|wybierz|nie|jest|są|"
    r"oraz|albo|lub|dokument|dokumentu|podgląd|wszystkie|anuluj|zamknij|otwórz|folder|nazwa|część|części|"
    r"cięcie|cięcia|błąd|uwaga|gotowe|zakres|kolejność|powiększ|pomniejsz|dopasuj|wczytywanie|zapisywanie|"
    r"strony|stronę|każda|każdy|pierwsza|ostatnia|tylko|już|jeszcze|nowy|nowa|nowe)\b", re.I)


@dataclass
class Msg:
    key: object                 # str albo (ctx, str)
    msgid: str
    ctx: "str | None"
    plural: "tuple[str, str, str] | None"
    refs: list = field(default_factory=list)     # [(plik, linia, fragment)]
    uses_kwargs: bool = False

    @property
    def kind(self) -> str:
        return "plural" if self.plural else "msg"


def _fields(s: str) -> set:
    out = set()
    try:
        for _lit, name, _spec, _conv in string.Formatter().parse(s):
            if name is not None:
                out.add(name)
    except ValueError:
        out.add("<błędne nawiasy>")
    return out


def _literal_braces(s: str) -> tuple:
    return (s.count("{"), s.count("}"))


def _call_name(node: ast.Call) -> str:
    f = node.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        if isinstance(f.value, ast.Name) and f.value.id == "Lazy" and f.attr == "n":
            return "Lazy.n"
        if isinstance(f.value, ast.Name) and f.value.id == "i18n":
            return f.attr
        return f.attr if f.attr in ("Lazy",) else ""
    return ""


def _str(node) -> "str | None":
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _kw(node: ast.Call, name: str):
    for k in node.keywords:
        if k.arg == name:
            return k.value
    return None


def source_files() -> list[str]:
    out = []
    for folder, dirs, names in os.walk(PKG):
        dirs[:] = sorted(d for d in dirs if d not in ("locales", "update", "__pycache__"))
        out += [os.path.join(folder, n) for n in sorted(names) if n.endswith(".py") and n not in SKIP_FILES]
    return out


def extract() -> tuple[dict, list]:
    """→ (komunikaty wg klucza, problemy)."""
    msgs: dict = {}
    problems: list = []
    for path in source_files():
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        lines = src.splitlines()
        tree = ast.parse(src, path)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = _call_name(node)
            if name not in ("tr", "ntr", "N_", "Lazy", "Lazy.n"):
                continue
            snippet = lines[node.lineno - 1].strip()[:160] if node.lineno - 1 < len(lines) else ""
            ref = (rel, node.lineno, snippet)
            has_kwargs = any(k.arg not in ("ctx",) for k in node.keywords)
            if name in ("tr", "N_", "Lazy"):
                if not node.args:
                    continue
                msgid = _str(node.args[0])
                if msgid is None:
                    if name == "N_":
                        problems.append(f"{rel}:{node.lineno}: N_() bez literału")
                    continue                       # tr(zmienna) – tekst oznaczony gdzie indziej
                ctx_node = _kw(node, "ctx") or (node.args[1] if len(node.args) > 1 else None)
                ctx = _str(ctx_node) if ctx_node is not None else None
                if ctx_node is not None and ctx is None:
                    problems.append(f"{rel}:{node.lineno}: ctx musi być literałem")
                key = (ctx, msgid) if ctx else msgid
                m = msgs.get(key)
                if m is None:
                    m = msgs[key] = Msg(key, msgid, ctx, None)
                elif m.plural:
                    problems.append(f"{rel}:{node.lineno}: „{msgid}” użyte i jako zwykły tekst, i jako forma mnoga")
                m.refs.append(ref)
                m.uses_kwargs = m.uses_kwargs or has_kwargs
                if has_kwargs is False and name == "tr" and _fields(msgid) - {"<błędne nawiasy>"} and \
                        "{{" not in msgid:
                    pass  # dosłowne klamry bez formatowania – dozwolone
            else:  # ntr / Lazy.n
                if len(node.args) < 4:
                    problems.append(f"{rel}:{node.lineno}: {name}() wymaga n i trzech form")
                    continue
                forms = tuple(_str(a) for a in node.args[1:4])
                if any(f is None for f in forms):
                    problems.append(f"{rel}:{node.lineno}: formy {name}() muszą być literałami")
                    continue
                ctx_node = _kw(node, "ctx") or (node.args[4] if len(node.args) > 4 else None)
                ctx = _str(ctx_node) if ctx_node is not None else None
                key = (ctx, forms[0]) if ctx else forms[0]
                m = msgs.get(key)
                if m is None:
                    m = msgs[key] = Msg(key, forms[0], ctx, forms)
                elif m.plural != forms:
                    problems.append(f"{rel}:{node.lineno}: forma „{forms[0]}” ma różne warianty mnogie "
                                    f"({m.plural} / {forms}) – użyj ctx")
                m.refs.append(ref)
                m.uses_kwargs = True
    return msgs, problems


def load_catalog(lang: str):
    if lang in languages.TRANSLITERATED:
        i18n._catalogs.pop(lang, None)
        return i18n._catalog(lang)
    mod = importlib.import_module(f"spinacz.locales.{lang}")
    importlib.reload(mod)
    return getattr(mod, "MESSAGES", {}), getattr(mod, "PLURALS", {})


def check(langs: list[str], verbose: bool = True) -> int:
    msgs, problems = extract()
    errors = list(problems)
    warnings: list = []
    for lang in langs:
        messages, plurals = load_catalog(lang)
        nforms = i18n.PLURAL_FORMS[lang]
        single = forms_of_one_number(lang)
        for key, m in msgs.items():
            where = f"[{lang}] {m.refs[0][0]}:{m.refs[0][1]}"
            if m.plural:
                tr = plurals.get(key)
                if tr is None:
                    errors.append(f"{where}: brak formy mnogiej dla „{m.msgid}”")
                    continue
                if not isinstance(tr, (tuple, list)) or len(tr) != nforms:
                    errors.append(f"{where}: „{m.msgid}” – oczekiwano {nforms} form, jest "
                                  f"{len(tr) if isinstance(tr, (tuple, list)) else type(tr).__name__}")
                    continue
                src_fields = set().union(*(_fields(f) for f in m.plural))
                for f in tr:
                    if not f or not f.strip():
                        errors.append(f"{where}: pusta forma dla „{m.msgid}”")
                    extra = _fields(f) - src_fields
                    if extra:
                        errors.append(f"{where}: „{f}” – nieznane pola {sorted(extra)}")
                # np. po ukraińsku pierwsza forma obejmuje też 21, 31, 101… – musi pokazywać liczbę
                if "n" in src_fields and all("n" in _fields(f) for f in m.plural):
                    for i, f in enumerate(tr):
                        if "n" not in _fields(f) and i not in single:
                            errors.append(f"{where}: „{f}” – forma {i + 1} obejmuje wiele liczb, musi zawierać {{n}}")
                tr_fields = set().union(*(_fields(f) for f in tr))
                missing = (src_fields - {"n"}) - tr_fields
                if missing:
                    errors.append(f"{where}: „{m.msgid}” – w tłumaczeniu brak pól {sorted(missing)}")
            else:
                tr = messages.get(key)
                if tr is None:
                    errors.append(f"{where}: brak tłumaczenia „{m.msgid[:70]}”")
                    continue
                if not isinstance(tr, str) or not tr.strip():
                    errors.append(f"{where}: puste tłumaczenie „{m.msgid[:70]}”")
                    continue
                if m.uses_kwargs:
                    if _fields(tr) != _fields(m.msgid):
                        errors.append(f"{where}: pola {sorted(_fields(m.msgid))} ≠ {sorted(_fields(tr))} "
                                      f"w „{tr[:70]}”")
                elif _literal_braces(tr) != _literal_braces(m.msgid) and _fields(m.msgid):
                    warnings.append(f"{where}: inne nawiasy klamrowe niż w źródle: „{tr[:70]}”")
                if (m.msgid[:1].isspace()) != (tr[:1].isspace()) or (m.msgid[-1:].isspace()) != (tr[-1:].isspace()):
                    warnings.append(f"{where}: inne spacje na brzegach: {m.msgid!r} → {tr!r}")
                if m.msgid.count("\n") != tr.count("\n"):
                    warnings.append(f"{where}: inna liczba nowych linii: {m.msgid[:40]!r} → {tr[:40]!r}")
                if m.msgid.endswith("…") != tr.endswith("…"):
                    warnings.append(f"{where}: wielokropek na końcu niezgodny: {m.msgid[:40]!r} → {tr[:40]!r}")
                # nazwy klawiszy bywają lokalne (Strg, Mayús, Maiusc, Entf…) – porównujemy tylko klawisz końcowy
                for sc in re.findall(r"\((?:Ctrl|Shift|Alt|F\d)[^)]*\)", m.msgid):
                    last = sc.strip("()").split("+")[-1].strip()
                    if re.fullmatch(r"[A-Z0-9]|F\d{1,2}", last) and not re.search(rf"\+\s*{last}\b|\b{last}\)", tr):
                        warnings.append(f"{where}: brak skrótu {sc} w „{tr[:60]}”")
                if polish_letters(tr, lang):
                    warnings.append(f"{where}: polskie znaki w tłumaczeniu: „{tr[:60]}”")
        known = set(msgs)
        for key in messages:
            if key not in known or (key in msgs and msgs[key].plural):
                warnings.append(f"[{lang}] nieużywany wpis MESSAGES: {key!r}"[:120])
        for key in plurals:
            if key not in known or not msgs[key].plural:
                warnings.append(f"[{lang}] nieużywany wpis PLURALS: {key!r}"[:120])
    if verbose:
        for w in warnings:
            print("UWAGA", w)
        for e in errors:
            print("BŁĄD ", e)
        print(f"\n{len(msgs)} komunikatów; języki: {', '.join(langs) or '-'}; błędy: {len(errors)}, "
              f"uwagi: {len(warnings)}")
    return 1 if errors else 0


def _is_docstring(parent, node) -> bool:
    return (isinstance(parent, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and parent.body and isinstance(parent.body[0], ast.Expr) and parent.body[0].value is node)


def scan(verbose: bool = True) -> int:
    hits = []
    for path in source_files():
        name = os.path.basename(path)
        if name in SCAN_SKIP:
            continue
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        lines = src.splitlines()
        tree = ast.parse(src, path)
        parents = {}
        for p in ast.walk(tree):
            for c in ast.iter_child_nodes(p):
                parents[c] = p
        covered = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and _call_name(node) in ("tr", "ntr", "N_", "Lazy", "Lazy.n"):
                for a in list(node.args) + [k.value for k in node.keywords]:
                    for sub in ast.walk(a):
                        covered.add(id(sub))
        for node in ast.walk(tree):
            s = _str(node)
            if s is None or id(node) in covered:
                continue
            par = parents.get(node)
            if isinstance(par, ast.Expr) and _is_docstring(parents.get(par), node):
                continue
            if isinstance(par, ast.JoinedStr):
                continue                     # część f-stringu – zgłaszamy cały f-string niżej
            line = lines[node.lineno - 1] if node.lineno - 1 < len(lines) else ""
            if "i18n: ignore" in line:
                continue
            if POLISH.search(s) or POLISH_WORDS.search(s):
                hits.append(f"{rel}:{node.lineno}: {s[:90]!r}")
        for node in ast.walk(tree):
            if isinstance(node, ast.JoinedStr) and id(node) not in covered:
                text = "".join(v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str))
                line = lines[node.lineno - 1] if node.lineno - 1 < len(lines) else ""
                if "i18n: ignore" in line:
                    continue
                if POLISH.search(text) or POLISH_WORDS.search(text):
                    hits.append(f"{rel}:{node.lineno}: f-string {text[:80]!r}")
    if verbose:
        for h in hits:
            print(h)
        print(f"\n{len(hits)} podejrzanych literałów")
    return 1 if hits else 0


def template(lang: str) -> str:
    msgs, _ = extract()
    messages, plurals = load_catalog(lang) if lang in i18n.LANGUAGES and lang != "pl" else ({}, {})
    nforms = i18n.PLURAL_FORMS.get(lang, 2)
    out = [f'"""{i18n.LANGUAGES.get(lang, lang)} – tłumaczenie interfejsu SoM PDF."""', "",
           "MESSAGES: dict = {"]
    for key, m in sorted(msgs.items(), key=lambda kv: (kv[1].refs[0][0], kv[1].refs[0][1])):
        if m.plural:
            continue
        refs = ", ".join(f"{r[0].split('/')[-1]}:{r[1]}" for r in m.refs[:4])
        out.append(f"    # {refs}  |  {m.refs[0][2][:110].replace(chr(10), ' ')}")
        out.append(f"    {key!r}: {messages.get(key)!r},")
    out += ["}", "", "PLURALS: dict = {"]
    for key, m in sorted(msgs.items(), key=lambda kv: (kv[1].refs[0][0], kv[1].refs[0][1])):
        if not m.plural:
            continue
        refs = ", ".join(f"{r[0].split('/')[-1]}:{r[1]}" for r in m.refs[:4])
        out.append(f"    # {refs}  |  pl: {' / '.join(f.encode('unicode_escape').decode('ascii') if chr(10) in f else f for f in m.plural)}  |  form: {nforms}")
        out.append(f"    {key!r}: {plurals.get(key)!r},")
    out += ["}", ""]
    mod = importlib.import_module(f"spinacz.locales.{lang}") if lang in i18n.LANGUAGES and lang != "pl" else None
    for name in ("KEYS", "QT"):
        if hasattr(mod, name):
            out += [f"{name}: dict = {{", *(f"    {k!r}: {v!r}," for k, v in getattr(mod, name).items()), "}", ""]
    return "\n".join(out)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--json")
    c = sub.add_parser("check")
    c.add_argument("langs", nargs="*")
    sub.add_parser("scan")
    t = sub.add_parser("template")
    t.add_argument("lang")
    t.add_argument("--out", help="zapisz do pliku (UTF-8) zamiast na ekran")
    sub.add_parser("stats")
    a = ap.parse_args()
    if a.cmd == "extract":
        msgs, problems = extract()
        data = [{"key": list(k) if isinstance(k, tuple) else k, "msgid": m.msgid, "ctx": m.ctx,
                 "plural": list(m.plural) if m.plural else None, "formatted": m.uses_kwargs,
                 "refs": [{"file": r[0], "line": r[1], "code": r[2]} for r in m.refs]} for k, m in msgs.items()]
        if a.json:
            with open(a.json, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=1)
        else:
            for d in data:
                print(f"{d['refs'][0]['file']}:{d['refs'][0]['line']}: {d['key']!r}")
        for p in problems:
            print("BŁĄD ", p)
        print(f"{len(data)} komunikatów")
        return 1 if problems else 0
    if a.cmd == "check":
        langs = a.langs or [k for k in i18n.LANGUAGES if k != "pl"]
        return check(langs)
    if a.cmd == "scan":
        return scan()
    if a.cmd == "template":
        text = template(a.lang)
        if a.out:
            with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        else:
            print(text)
        return 0
    if a.cmd == "stats":
        msgs, problems = extract()
        print(f"komunikaty: {len(msgs)} (mnogie: {sum(1 for m in msgs.values() if m.plural)})")
        for lang in i18n.LANGUAGES:
            if lang == "pl":
                continue
            messages, plurals = load_catalog(lang)
            done = sum(1 for k, m in msgs.items() if (plurals if m.plural else messages).get(k))
            print(f"  {lang}: {done}/{len(msgs)}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
