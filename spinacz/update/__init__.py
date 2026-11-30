"""Aktualizacje programu. Moduły (poza controller.py) nie używają Qt i są wczytywane dopiero w tle, po pokazaniu okna.

    trust.py         komu ufamy: repozytorium, klucze, wydawca podpisu
    release.py       numery wersji i opis wydania (latest.txt)
    issig.py         podpisy .issig (ECDSA P-256, format Inno Setup)
    authenticode.py  podpis cyfrowy pliku .exe (Windows)
    winapi.py        pliki, zasoby wersji, procesy, stan sieci
    winhttp.py       pobieranie przez WinHTTP (bez OpenSSL; ustawienia pośrednika systemu)
    engine.py        sprawdzenie, pobranie, weryfikacja i uruchomienie instalatora
    pending.py       aktualizacja zaplanowana na następne uruchomienie
    controller.py    stan dla interfejsu (Qt)
"""
