# SoM PDF (Split or Merge PDF)

*English description: [README.md](README.md)*

![SoM PDF](docs/okno.png)

Program dla Windows do **łączenia i dzielenia plików PDF** z podglądem stron (dawniej „Spinacz PDF”).
Program i instalator w **61 językach Europy**: 36 państwowych i 25 regionalnych (pełna lista w [README.md](README.md#languages);
serbski cyrylicą i łacinką). Język zmienia przycisk w nagłówku – lista z polem szukania.

## Co potrafi

- **Dodawanie plików** – PDF, obrazy (JPG, PNG, TIFF, BMP, GIF, WebP, AVIF, PSD, PCX), rysunki SVG i EPS/PostScript oraz pliki wydruku PCL: przycisk *Dodaj pliki*,
  `Ctrl+O` albo przeciągnięcie plików (lub całego folderu) na okno. Rysunki pozostają wektorowe, a napisy – tekstem. Pliki zabezpieczone hasłem – program zapyta o hasło.
- **Wybór stron z plików** – lewy panel pokazuje strony zaznaczonego pliku. Zaznacz je myszą (Ctrl/Shift, ramka)
  albo wpisz zakres, np. `1-3, 7`, i naciśnij Enter. Zielony znaczek ✓ oznacza strony, które już są w dokumencie.
- **Układanie nowego dokumentu** – przeciąganie stron (również między panelami), obrót (`R` / `Shift+R`),
  duplikowanie (`Ctrl+D`), usuwanie (`Delete`), przesuwanie (`Ctrl+←/→`, `Ctrl+Home/End`), odwracanie kolejności,
  porządkowanie według plików. Wszystko można cofnąć (`Ctrl+Z`) i ponowić (`Ctrl+Y`).
- **Podgląd z powiększeniem** – panel *Podgląd* po prawej; dwuklik albo spacja otwiera duży podgląd.
  `Ctrl + kółko` – powiększenie, przyciski: dopasuj do szerokości / cała strona, 10–600%.
- **PDF/A, PDF/X i podpisy cyfrowe** – lista plików pokazuje, jaką zgodność deklaruje plik. Plik zapisany w całości i bez
  zmian jest kopiowany co do bajtu; gdy nowy plik traci zgodność albo podpis, program o tym informuje (widoczny znak
  dawnego podpisu zostaje na stronie).
- **Łączenie** – *Zapisz PDF* (`Ctrl+S`) zapisuje ułożone strony jako jeden plik.
- **Dzielenie** – *Podziel…* (`Ctrl+Shift+S`): według zakresów (`1-3, 4-6, 7-`, `+` łączy fragmenty),
  co N stron, na równe części, każda strona osobno, w miejscach cięć (`K` wstawia cięcie za stroną) albo
  tylko zaznaczone strony. Nazwy plików według wzorca `{nazwa}_{nr}` (także `{od}`, `{do}`).
- **Edycja strony** – *Edytuj stronę* (`Ctrl+E`, ołówek nad nowym dokumentem): tekst, obraz albo strona innego pliku, linie,
  strzałki, ramki, rysowanie ręczne, **znak wodny** na wybranych stronach i **podpis** (narysowany, wpisany albo z obrazka).
  Wszystko, co dopiszesz, można później przesunąć, zmienić i usunąć – także po zapisaniu pliku.
- **Zmiana treści strony** – narzędzie *Treść* w tym samym oknie: przesuwanie, zmiana wielkości, obrót, kolor i usuwanie
  oryginalnych obrazów, kształtów i grup; zamiana i przycinanie obrazów, węzły kształtów, wnętrze grup (dwuklik), ta sama
  zmiana na wszystkich stronach z tym samym obrazem lub grupą. Usunięty obiekt znika z pliku; zakrycie czegoś albo
  przycięcie obrazu tylko go ukrywa.
- **Zmiana tekstu strony** – obiektem jest też każdy wiersz tekstu: można go przesunąć, obrócić, zmienić mu rozmiar, kolor
  i krycie, usunąć albo po dwukliku poprawić wpis. Kolor wybrany w trakcie pisania dostają zaznaczone słowa albo to, co
  napiszesz dalej. Nowe litery piszą czcionki strony; znaki, których w nich nie ma, pisze podobna czcionka z tego
  komputera, a panel mówi która. Z „Zmieniaj cały akapit” tekst zawija się i przechodzi do następnych wierszy akapitu (to,
  co jest pod akapitem, się nie przesuwa). Można zmieniać także tekst hebrajski i arabski, pisany od prawej do lewej. To nie
  jest certyfikowane zaczernianie danych.
  ![Okno edycji strony](docs/okno-edycji.png)
- **Odnośniki, komentarze i formularze** – w tym samym oknie: odnośniki do adresu WWW, e-mail albo strony, zakreślenia,
  podkreślenia, przekreślenia i notatki z treścią oraz wypełnianie pól formularza (tekst, pola wyboru, listy). Istniejące
  odnośniki i komentarze też można zmienić i usunąć. Nowych pól program nie tworzy, a skryptów w formularzach nie uruchamia.
- **Podpis cyfrowy** – tarcza w pasku górnym (*Zapisz i podpisz*): podpis certyfikatem z Windows – z karty, programu
  dostawcy (np. SimplySign) albo magazynu systemu – w postaci PAdES (ETSI.CAdES.detached, SHA-256). Wcześniejsze podpisy
  pliku zapisanego bez zmian zostają ważne. Do wyboru: widoczny znak na stronie, istniejące pole podpisu, powód i znacznik
  czasu z serwera, którego adres wpiszesz. O kod PIN pyta Windows albo dostawca certyfikatu, nigdy program.
- **Drukowanie** – drukarka w pasku górnym albo `Ctrl+P`: cały dokument, zaznaczone strony albo numery; kopie, druk
  dwustronny, papier, rozmiar, odcienie szarości, podgląd kartki i wszystkie opcje drukarki.
- **Udostępnianie** – arkusz *Udostępnij* Windows, nowa wiadomość e-mail z załącznikiem, kopiowanie pliku, otwarcie
  w innym programie albo przeciągnięcie pliku prosto z przycisku. Nic nie zostaje wysłane bez okna, w którym to
  potwierdzasz.
- Motyw jasny i ciemny, skróty klawiszowe pod `F1`.

Zapamiętane podpisy są tylko na Twoim komputerze, w `%LOCALAPPDATA%\SoMPDF\signatures` (zostają po usunięciu programu).
Podpis narysowany jest obrazem – podpis z certyfikatem składa *Zapisz i podpisz*.

Oryginalne pliki nigdy nie są zmieniane (chyba że świadomie zapiszesz wynik pod tą samą nazwą). Wszystko dzieje się na
Twoim komputerze – program łączy się z Internetem tylko po numer wersji i plik aktualizacji (GitHub; można to wyłączyć)
oraz – gdy sam to zaznaczysz przy podpisie – po znacznik czasu (wychodzi tylko skrót podpisu).

## Aktualizacje

- Program zainstalowany sprawdza zaraz po uruchomieniu, czy jest nowa wersja (albo raz dziennie / w tygodniu / w miesiącu
  – *Ustawienia*, koło zębate; sprawdzanie można wyłączyć). Bez Internetu po prostu się uruchamia.
- Po wykryciu nowej wersji wybierasz: **Zainstaluj teraz** albo **Przy następnym uruchomieniu**. Wersja przenośna tylko
  powiadamia i otwiera stronę pobierania.
- Instalator najpierw sprawdza, czy jest nowsza wersja – jeśli tak, pobiera ją i instaluje; bez Internetu instaluje
  wersję, którą ma w sobie. Starsza wersja nie zastąpi nowszej bez pytania.
- Aktualizacja jest przyjmowana tylko wtedy, gdy zgadza się wszystko naraz: podpis wydania ECDSA P-256 (`.issig`, klucz
  publiczny w `spinacz/update/trust.py`), podpis cyfrowy wydawcy ze znacznikiem czasu oraz nazwa programu i numer wersji
  w pliku. Plik jest od sprawdzenia do uruchomienia trzymany tak, że nie można go podmienić.
- Nieudana aktualizacja przywraca poprzednią wersję. Kopie zbudowane ze źródeł (niepodpisane) niczego nie sprawdzają.

## Uruchamianie ze źródeł

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe run.py
```

## Dwie wersje: instalacyjna i przenośna

| | `SoMPDF-Setup.exe` – instalator | `SoMPDF.exe` – wersja przenośna |
|---|---|---|
| Uruchamianie | ok. 0,5–0,6 s do okna programu | ok. 3 s (za każdym razem rozpakowuje się do `%LOCALAPPDATA%\SoMPDF\runtime`) |
| Instalacja | tak – domyślnie tylko dla bieżącego użytkownika, bez uprawnień administratora (`%LOCALAPPDATA%\Programs\SoM PDF`); można wybrać instalację dla wszystkich | nie – jeden plik, np. na pendrive |
| Dodatki | skrót w menu Start, opcjonalnie: skrót na pulpicie, „Wyślij do” (kilka plików naraz), „Otwórz za pomocą” dla PDF i obrazów; deinstalator w Ustawieniach Windows | – |

Obie wersje mają te same funkcje i wspólne ustawienia. Kolejne wersje programu wydawane są zawsze w obu postaciach.
Instalator nowej wersji aktualizuje poprzednią (zamyka uruchomiony program, usuwa stare biblioteki).

**Język instalatora i programu.** Na początku instalator zawsze pokazuje okno wyboru języka (wszystkie języki programu).
Zaproponowany jest język poprzedniej instalacji, a przy pierwszej – język Windows (nieobsługiwany → angielski).
- Pierwsza instalacja: wybrany język staje się językiem programu.
- Aktualizacja: wybranie **innego** języka niż zaproponowany zmienia język programu; zatwierdzenie zaproponowanego
  zostawia język ustawiony w programie przełącznikiem.
- Instalacja dla wszystkich użytkowników zapisuje dodatkowo język domyślny w `HKLM\Software\SoM\SoMPDF`
  (dla kont, które nie wybrały języka; usuwany przy deinstalacji). Świadomie zmieniony język trafia do ustawień
  osoby, która uruchomiła instalator – także wtedy, gdy UAC zatwierdził administrator z innego konta (nie dotyczy
  „Uruchom jako administrator”: wtedy do ustawień konta administratora). Gdy zasady firmowe blokują narzędzia
  rejestru (`reg.exe`), instalator pokazuje wskazówkę, żeby zmienić język przełącznikiem w programie.
- `SoMPDF-Setup.exe /LANG=it` pomija okno wyboru (instalacja z wiersza poleceń).

Wersja instalowana startuje szybciej, bo program leży w folderze (nic nie trzeba rozpakowywać), a ekran ładowania
pokazuje się tylko przy wyjątkowo wolnym starcie (np. pierwszym po włączeniu komputera). Silnik PDF (PyMuPDF) jest
wczytywany w tle dopiero po pokazaniu okna. Pomiar: `python tools/startup_timing.py ŚCIEŻKA\SoMPDF.exe --runs 5`.

## Budowanie

```bash
.venv\Scripts\python.exe build_exe.py
```

`--sign` podpisuje program, wersję przenośną, deinstalator i instalator (signtool z Windows SDK; certyfikat wybierany po
nazwie wydawcy z `spinacz/update/trust.py`), a także kopie bibliotek, których autorzy nie podpisują (PyMuPDF, Pillow –
`SIGN_PACKAGES`, GhostPDL – `SIGN_FILES`); pozostałe mają podpisy autorów, a nieznana niepodpisana biblioteka zatrzymuje budowanie. Pliki wydania (nazwy z numerem wersji, podpisy `.issig`, `latest.txt`)
przygotowuje `python tools/release.py` – klucz prywatny wskazuje zmienna `ISSIGTOOL_KEY_FILE` i nigdy nie leży
w repozytorium. Kontrola aktualizacji w zbudowanym programie: `SoMPDF.exe --selftest-update`.

EPS i PCL obsługuje GhostPDL – jedna biblioteka `vendor\gpdldll64.dll` (poza repozytorium), którą kompiluje
`tools/ghostpdl/build.py` ze źródeł 10.08.0 (archiwum sprawdzane sumą SHA-256; zmiany opisane w tym skrypcie: tylko
PostScript i PCL, czcionki URW zamiast czcionek na licencji AFPL; Visual Studio Build Tools). Wydanie przyjmuje tylko plik o sumie zapisanej w `build_exe.py`, a jego źródła
(`--source`) są dołączone do wydania na GitHubie. Bez tego pliku program działa, tylko nie otwiera EPS i PCL.

Powstają w katalogu projektu: `SoMPDF.exe` (przenośna, ok. 64 MB) i `SoMPDF-Setup.exe` (instalator, ok. 48 MB;
po instalacji ok. 133 MB). Instalator buduje Inno Setup 6 (`ISCC.exe` – szukany w PATH, zmiennej `ISCC`,
`D:\PROGRAMY\Inno Setup 6` i typowych folderach) ze skryptu `installer\SoMPDF.iss`; bez niego powstaje tylko
wersja przenośna (`--no-installer` – świadomie). `--installer-only` przebudowuje sam instalator z gotowego
`dist\SoMPDF` (po zmianach tylko w `installer\SoMPDF.iss`; sprawdza, że wersja w exe zgadza się z `__version__`).
Wersja programu: `spinacz/__init__.py` (`__version__`).
Szybki test silnika: `SoMPDF.exe --selftest` (wynik w `%TEMP%\spinacz_selftest.txt`); przejście kreatora instalacji
ze zrzutami – na kopii testowej, która nie dotyka zainstalowanego programu ani jego ustawień (inny identyfikator,
nazwa „SoM PDF TEST”, język w kluczu `SoMPDF-Test`, bez „Otwórz za pomocą”):

```bash
.venv\Scripts\python.exe build_exe.py --test-installer
.venv\Scripts\python.exe tools/installer_check.py dist\SoMPDF-Setup-TEST.exe ZRZUTY FOLDER_TESTOWY --lang "" --choose Italiano
```

Kopia testowa sprawdza to, co zapisuje **instalator**. Zainstalowanego programu „SoM PDF TEST” nie należy
uruchamiać – to ten sam `SoMPDF.exe`, który czyta i zapisuje zwykłe ustawienia programu; język wybrany w kreatorze
sprawdza się w rejestrze: `reg query HKCU\Software\SoM\SoMPDF-Test /v language`. Stan przed i po teście:
`powershell -File tools\install_state.ps1 > przed.txt` (skróty z sumami kontrolnymi, przypięcia, klucze).
`--test-installer /DTestOriginalUser` – kopia, która także „tylko dla mnie” zapisuje język tak jak instalacja dla
wszystkich (jako użytkownik, który uruchomił instalator); dodatkowo `/DRegExe={sys}\brak.exe` – komunikat o nieudanym
zapisie. W Git Bash z `MSYS_NO_PATHCONV=1`, inaczej `/D…` zamienia się w ścieżkę. Deinstalacja kopii:
`unins000.exe /VERYSILENT` w jej folderze, potem usunąć `HKCU\Software\SoM\SoMPDF-Test`.

Program można też uruchomić z plikami lub folderami jako argumentami (np. przeciągając je na ikonę `SoMPDF.exe`).

## Jak to działa

- `spinacz/pdfcore.py` – silnik PDF bez Qt: otwieranie (PDF, obrazy, pliki chronione hasłem), składanie nowego dokumentu
  (wspólne czcionki i obrazy nie są kopiowane wielokrotnie, linki i zakładki są przeliczane na nowe numery stron),
  zapis atomowy, plany podziału i nazwy plików.
- `spinacz/importers/` – rozpoznawanie i zamiana innych formatów na strony PDF, zawsze w osobnym procesie: obrazy
  (`raster.py`), SVG (`svg.py`), EPS/PostScript i PCL (`ghost.py`, GhostPDL w trybie SAFER, biblioteka ładowana tylko
  w procesie pomocniczym po sprawdzeniu sumy kontrolnej).
- `spinacz/edit/` – `overlay.py`: obiekty dopisane do strony jako nowa wersja strony (osobne, oznaczone fragmenty; strumienie
  oryginału zostają co do bajtu); zmiana samej treści: spis obiektów strony (`interp.py`, `dom.py`), najmniejsze zmiany bajtów
  (`patch.py`, `delta.py`), kolory w przestrzeni pliku (`colors.py`), osobny obraz wybranych obiektów (`isolate.py`),
  wiersze tekstu i nowy wpis (`textline.py`, czcionki: `fonts.py`).
- `spinacz/editor/` – okno *Edytuj stronę*: obiekty (`objects.py`), skład tekstu i osadzanie potrzebnych znaków czcionek
  (`typeset.py`), wspólne kształty ekranu i pliku (`draw.py`), płótno (`canvas.py`), oryginalna treść strony (`content.py`,
  węzły: `nodes.py`, czcionki zastępcze: `fallback.py`), odnośniki, komentarze i pola (`notes.py`, `notes_view.py`; zmiany
  w pliku: `spinacz/edit/annots.py`), cofanie (`session.py`), znak wodny, podpis.
- `spinacz/forms.py` – przenoszenie pól formularzy do nowego dokumentu: wszystkie pola raz, bez treści innych stron.
- `spinacz/links.py` – przenoszenie odnośników: miejsce, wygląd i adres bez zmian, cele przeliczone na strony nowego dokumentu.
- `spinacz/esign/` – podpis cyfrowy przez CryptoAPI Windows: certyfikaty i CMS (`cms.py`), dopisanie podpisu do pliku
  (`pdf.py`), znak (`mark.py`), okno (`dialog.py`). Magazyn certyfikatów jest tylko czytany.
- `spinacz/printing/` – drukowanie w osobnym procesie: strony rysuje MuPDF, pasami obrazu przekazuje je drukarce GDI
  (`gdi.py`), więc sterownik drukarki nie działa w oknie programu; okno *Drukuj*: `spinacz/print_dialog.py`.
- `spinacz/sharing/` – arkusz *Udostępnij* Windows (`winshare.py`), poczta przez Simple MAPI w osobnym procesie (`mail.py`),
  folder plików `%LOCALAPPDATA%\SoMPDF\share` czyszczony po dobie; druk i udostępnianie łączy z oknem `spinacz/outputs.py`.
- `spinacz/renderproc.py` + `spinacz/render.py` – miniatury i podglądy renderuje osobny proces, więc nawet ciężkie strony
  nie blokują okna; kolejka najpierw obsługuje strony widoczne na ekranie.
- `spinacz/preview.py` – podgląd z powiększeniem do 600%: cała strona w umiarkowanej rozdzielczości plus ostry wycinek
  widocznego fragmentu.
- Ustawienia: rejestr `HKCU\Software\SoM\SoMPDF` (przy pierwszym starcie kopiowane z dawnego `Spinacz\SpinaczPDF`);
  dziennik błędów: `%LOCALAPPDATA%\SoMPDF\bledy.log`.
- `spinacz/update/` – aktualizacje bez Qt i bez OpenSSL: opis wydania (`release.py`), podpisy (`issig.py` przez CNG,
  `authenticode.py` przez WinVerifyTrust), pobieranie (`winhttp.py`), całość (`engine.py`), stan dla okna
  (`controller.py`); okno ustawień i pasek: `spinacz/update_ui.py`.
- `spinacz/i18n.py`, `spinacz/locales/` – tłumaczenia (teksty źródłowe po polsku); `tools/i18n_tool.py check` sprawdza katalogi.

## Testy

```bash
.venv\Scripts\python.exe -m pytest -q tests
```

## Licencja

SoM PDF to wolne oprogramowanie: © 2026 Mariusz Kolasiński (Kolachow), [GNU AGPL-3.0 lub nowsza](LICENSE).
Program korzysta z PyMuPDF (AGPL-3.0), Qt for Python (LGPL-3.0) i innych składników wymienionych
w [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
