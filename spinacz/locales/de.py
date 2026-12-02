"""Deutsch – tłumaczenie interfejsu SoM PDF."""

# Terminologie (einheitlich verwenden): plik = Datei, Pliki (Bereich) = Dateien, strona = Seite,
# Nowy dokument = Neues Dokument, podgląd = Vorschau, duży podgląd = große Vorschau,
# cięcie = Trennstelle, Podziel = Teilen, część = Teil, zakres = Bereich, wzorzec nazwy = Namensmuster,
# zaznacz/zaznaczone = auswählen/ausgewählt (Auswahl), Cofnij/Ponów = Rückgängig/Wiederholen,
# hasło = Kennwort, panel = Bereich, motyw = Design. Tasten wie Qt sie anzeigt: Strg, Umschalt, Entf,
# Leertaste, Enter, Esc, Pos1, Ende.

MESSAGES: dict = {
    # app.py:42  |  QMessageBox.critical(None, tr("Błąd"),
    'Błąd': 'Fehler',
    # app.py:43  |  tr("Wystąpił nieoczekiwany błąd:\n\n{error}\n\n"
    'Wystąpił nieoczekiwany błąd:\n\n{error}\n\nSzczegóły zapisano w pliku:\n{path}': 'Ein unerwarteter Fehler ist aufgetreten:\n\n{error}\n\nDetails wurden in dieser Datei gespeichert:\n{path}',
    # app.py:221, splash.py:224  |  screen.step(0.2, tr("Uruchamianie…"), cap=0.28)
    'Uruchamianie…': 'Wird gestartet…',
    # app.py:237  |  screen.step(0.3, tr("Wczytywanie silnika PDF…"), cap=0.62)
    'Wczytywanie silnika PDF…': 'PDF-Engine wird geladen…',
    # app.py:241  |  screen.step(0.66, tr("Przygotowywanie okna…"), cap=0.9)
    'Przygotowywanie okna…': 'Fenster wird vorbereitet…',
    # app.py:250  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    'Otwieranie plików…': 'Dateien werden geöffnet…',
    # app.py:250, splash.py:248  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    ('ładowanie', 'Gotowe'): 'Fertig',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w prawo': 'rechts gedreht',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót o 180°': 'um 180° gedreht',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w lewo': 'links gedreht',
    # main_window.py:38  |  return ";;".join((tr("PDF i obrazy ({patterns})", patterns=OPEN_PATTERNS),
    'PDF i obrazy ({patterns})': 'PDF und Bilder ({patterns})',
    # main_window.py:39  |  tr("Dokumenty PDF ({patterns})", patterns="*.pdf"),
    'Dokumenty PDF ({patterns})': 'PDF-Dokumente ({patterns})',
    # main_window.py:40  |  tr("Wszystkie pliki ({patterns})", patterns="*.*")))
    'Wszystkie pliki ({patterns})': 'Alle Dateien ({patterns})',
    # main_window.py:195, splash.py:223  |  self._rt(lambda: t2.setText(tr("Łączenie i dzielenie plików PDF")))
    'Łączenie i dzielenie plików PDF': 'PDFs zusammenführen und teilen',
    # main_window.py:202, main_window.py:973, widgets.py:690, widgets.py:589  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki': 'Dateien hinzufügen',
    # main_window.py:202  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki PDF lub obrazy (Ctrl+O)': 'PDF-Dateien oder Bilder hinzufügen (Strg+O)',
    # main_window.py:215  |  self.btn_help = self._tool("keyboard", N_("Skróty klawiszowe (F1)"))
    'Skróty klawiszowe (F1)': 'Tastenkombinationen (F1)',
    # main_window.py:216  |  self.btn_panel = self._tool("panel-right", N_("Pokaż / ukryj podgląd"), checkable=True)
    'Pokaż / ukryj podgląd': 'Vorschau ein-/ausblenden',
    # main_window.py:224, main_window.py:408, main_window.py:1550  |  self.btn_split = self._button(N_("Podziel…"), "scissors", kind="soft",
    'Podziel…': 'Aufteilen…',  # samo „Teilen” w Windows/Office znaczy „Udostępnij”
    # main_window.py:225  |  tip=N_("Podziel na osobne pliki (Ctrl+Shift+S)"))
    'Podziel na osobne pliki (Ctrl+Shift+S)': 'In einzelne Dateien teilen (Strg+Umschalt+S)',
    # main_window.py:226  |  self.btn_save = self._button(N_("Zapisz PDF"), "file-down", kind="primary",
    'Zapisz PDF': 'PDF speichern',
    # main_window.py:227  |  tip=N_("Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)"))
    'Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)': 'Neues Dokument als eine PDF-Datei speichern (Strg+S)',
    # main_window.py:295, main_window.py:1122, widgets.py:689  |  self._rt(lambda: title.setText(tr("Pliki")))
    'Pliki': 'Dateien',
    # main_window.py:300  |  self.btn_add_small = self._tool("plus", N_("Dodaj pliki (Ctrl+O)"))
    'Dodaj pliki (Ctrl+O)': 'Dateien hinzufügen (Strg+O)',
    # main_window.py:322  |  tr("Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.")))
    'Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.': 'Noch keine Dateien hinzugefügt.\nIns Fenster ziehen oder auf + klicken.',
    # main_window.py:338  |  self._rt(lambda: lab.setText(tr("STRONY PLIKU")))
    'STRONY PLIKU': 'SEITEN DER DATEI',
    # main_window.py:357  |  self._rt(lambda: self.range_edit.setPlaceholderText(tr("Zaznacz strony, np. 1-3, 7")))
    'Zaznacz strony, np. 1-3, 7': 'Seiten auswählen, z. B. 1-3, 7',
    # main_window.py:359  |  tr("Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu")))
    'Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu': 'Seitenzahlen zum Auswählen eingeben; Enter fügt sie dem Dokument hinzu',
    # main_window.py:371  |  tip=N_("Dodaj zaznaczone strony na koniec dokumentu (Enter)"))
    'Dodaj zaznaczone strony na koniec dokumentu (Enter)': 'Ausgewählte Seiten am Ende des Dokuments hinzufügen (Enter)',
    # main_window.py:374  |  self.btn_add_all = self._button(lambda: tr("Wszystkie", ctx="strony pliku"), "files",
    ('strony pliku', 'Wszystkie'): 'Alle',
    # main_window.py:375  |  tip=N_("Dodaj wszystkie strony tego pliku"))
    'Dodaj wszystkie strony tego pliku': 'Alle Seiten dieser Datei hinzufügen',
    # main_window.py:389  |  self._rt(lambda: self.auto_add.setText(tr("Dodawaj od razu wszystkie strony")))
    'Dodawaj od razu wszystkie strony': 'Alle Seiten automatisch hinzufügen',
    # main_window.py:391  |  tr("Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\n"
    'Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\nWyłącz, jeśli chcesz wybierać pojedyncze strony.': 'Nach dem Hinzufügen einer Datei werden alle ihre Seiten sofort am Ende des neuen Dokuments eingefügt.\nDeaktivieren Sie die Option, wenn Sie einzelne Seiten auswählen möchten.',
    # main_window.py:402  |  self._rt(lambda: title.setText(tr("Nowy dokument")))
    'Nowy dokument': 'Neues Dokument',
    # main_window.py:407  |  tr("Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach",
    'Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach': 'Das Dokument enthält Trennstellen – mit „{split}“ → „{mode}“ wird es in Teilen gespeichert',
    # main_window.py:408, main_window.py:1550, split_dialog.py:144  |  split=tr("Podziel…"), mode=tr("W miejscach cięć"))))
    'W miejscach cięć': 'An Trennstellen',
    # main_window.py:421  |  self._rt(lambda: self.thumb_slider.setToolTip(tr("Rozmiar miniatur (Ctrl + kółko myszy)")))
    'Rozmiar miniatur (Ctrl + kółko myszy)': 'Miniaturgröße (Strg + Mausrad)',
    # main_window.py:435  |  self.tb_rot_l = self._tool("rotate-ccw", N_("Obróć w lewo (Shift+R)"))
    'Obróć w lewo (Shift+R)': 'Nach links drehen (Umschalt+R)',
    # main_window.py:436  |  self.tb_rot_r = self._tool("rotate-cw", N_("Obróć w prawo (R)"))
    'Obróć w prawo (R)': 'Nach rechts drehen (R)',
    # main_window.py:437  |  self.tb_dup = self._tool("copy", N_("Duplikuj (Ctrl+D)"))
    'Duplikuj (Ctrl+D)': 'Duplizieren (Strg+D)',
    # main_window.py:438  |  self.tb_cut = self._tool("scissors", N_("Cięcie za stroną – miejsce podziału (K)"))
    'Cięcie za stroną – miejsce podziału (K)': 'Trennstelle nach der Seite – dort wird das Dokument geteilt (K)',
    # main_window.py:439  |  self.tb_reverse = self._tool("arrow-right-left", N_("Odwróć kolejność (zaznaczonych albo wszystkich)"))
    'Odwróć kolejność (zaznaczonych albo wszystkich)': 'Reihenfolge umkehren (ausgewählte oder alle Seiten)',
    # main_window.py:440  |  self.tb_sort = self._tool("layers", N_("Uporządkuj według plików i numerów stron"))
    'Uporządkuj według plików i numerów stron': 'Nach Dateien und Seitenzahlen sortieren',
    # main_window.py:441  |  self.tb_delete = self._tool("trash-2", N_("Usuń zaznaczone strony (Del)"))
    'Usuń zaznaczone strony (Del)': 'Ausgewählte Seiten löschen (Entf)',
    # main_window.py:442  |  self.tb_clear = self._tool("eraser", N_("Wyczyść cały dokument"))
    'Wyczyść cały dokument': 'Gesamtes Dokument leeren',
    # main_window.py:475  |  tr("Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  "
    'Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  prawy przycisk – więcej opcji': 'Zum Umsortieren ziehen  ·  Doppelklick – große Vorschau  ·  Rechtsklick – weitere Optionen',
    # main_window.py:489, widgets.py:706  |  self._rt(lambda: title.setText(tr("Podgląd")))
    'Podgląd': 'Vorschau',
    # main_window.py:559  |  tip = tr("Język interfejsu")
    'Język interfejsu': 'Sprache der Oberfläche',
    # main_window.py:564  |  b.setAccessibleName(tr("Język interfejsu: {name}", name=i18n.LANGUAGES.get(lang, lang)))
    'Język interfejsu: {name}': 'Sprache der Oberfläche: {name}',
    # main_window.py:577  |  self.toast.show_message(self.theme, tr("Język zmienisz po zakończeniu bieżącej operacji."), "info")
    'Język zmienisz po zakończeniu bieżącej operacji.': 'Die Sprache kann nach Abschluss des aktuellen Vorgangs geändert werden.',
    # main_window.py:584  |  self.toast.show_message(self.theme, tr("Język: {name}", name=i18n.LANGUAGES.get(lang, lang)), "info")
    'Język: {name}': 'Sprache: {name}',
    # main_window.py:647, main_window.py:1710  |  self.a_open = self._action(N_("Dodaj pliki…"), self.open_files, QKeySequence.Open)
    'Dodaj pliki…': 'Dateien hinzufügen…',
    # main_window.py:648  |  self.a_save = self._action(N_("Zapisz jako PDF…"), self.save_document, QKeySequence.Save)
    'Zapisz jako PDF…': 'Als PDF speichern…',
    # main_window.py:649  |  self.a_split = self._action(N_("Podziel na pliki…"), self.split_document, "Ctrl+Shift+S")
    'Podziel na pliki…': 'In Dateien teilen…',
    # main_window.py:650, widgets.py:727, widgets.py:732  |  self.a_help = self._action(N_("Skróty klawiszowe"), self.show_shortcuts, "F1")
    'Skróty klawiszowe': 'Tastenkombinationen',
    # main_window.py:653, main_window.py:664, main_window.py:1728, main_window.py:1709  |  self.a_select_all = self._action(N_("Zaznacz wszystkie"), self.select_all_comp, QKeySequence.SelectAll,
    'Zaznacz wszystkie': 'Alle auswählen',
    # main_window.py:655, main_window.py:1707  |  self.a_delete = self._action(N_("Usuń"), self.delete_selected, [QKeySequence.Delete, "Backspace"], g, wc)
    'Usuń': 'Löschen',
    # main_window.py:656, main_window.py:1697  |  self.a_rot_r = self._action(N_("Obróć w prawo"), lambda: self.rotate_selected(90), "R", g, wc)
    'Obróć w prawo': 'Nach rechts drehen',
    # main_window.py:657, main_window.py:1698  |  self.a_rot_l = self._action(N_("Obróć w lewo"), lambda: self.rotate_selected(-90), "Shift+R", g, wc)
    'Obróć w lewo': 'Nach links drehen',
    # main_window.py:658, main_window.py:1699  |  self.a_dup = self._action(N_("Duplikuj"), self.duplicate_selected, "Ctrl+D", g, wc)
    'Duplikuj': 'Duplizieren',
    # main_window.py:659, main_window.py:1472, main_window.py:1700  |  self.a_cut = self._action(N_("Cięcie za stroną"), self.toggle_cut, "K", g, wc)
    'Cięcie za stroną': 'Trennstelle nach der Seite',
    # main_window.py:660  |  self.a_left = self._action(N_("Przesuń w lewo"), lambda: self.move_selected(-1), "Ctrl+Left", g, wc)
    'Przesuń w lewo': 'Nach links verschieben',
    # main_window.py:661  |  self.a_right = self._action(N_("Przesuń w prawo"), lambda: self.move_selected(1), "Ctrl+Right", g, wc)
    'Przesuń w prawo': 'Nach rechts verschieben',
    # main_window.py:662, main_window.py:1702  |  self.a_home = self._action(N_("Przenieś na początek"), lambda: self.move_selected_to(0), "Ctrl+Home", g, wc)
    'Przenieś na początek': 'An den Anfang verschieben',
    # main_window.py:663, main_window.py:1703  |  self.a_end = self._action(N_("Przenieś na koniec"), lambda: self.move_selected_to(None), "Ctrl+End", g, wc)
    'Przenieś na koniec': 'Ans Ende verschieben',
    # main_window.py:666, widgets.py:388  |  self.a_remove_file = self._action(N_("Usuń plik z listy"), self._remove_current_file, QKeySequence.Delete,
    'Usuń plik z listy': 'Datei aus der Liste entfernen',
    # main_window.py:704, main_window.py:1435  |  self.a_undo = self.ws.undo.createUndoAction(self, tr("Cofnij"))
    'Cofnij': 'Rückgängig',
    # main_window.py:706  |  self.a_redo = self.ws.undo.createRedoAction(self, tr("Ponów"))
    'Ponów': 'Wiederholen',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    'Cofnij: {action} (Ctrl+Z)': 'Rückgängig: {action} (Strg+Z)',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    'Cofnij (Ctrl+Z)': 'Rückgängig (Strg+Z)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów: {action} (Ctrl+Y)': 'Wiederholen: {action} (Strg+Y)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów (Ctrl+Y)': 'Wiederholen (Strg+Y)',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw jasny': 'Helles Design aktivieren',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw ciemny': 'Dunkles Design aktivieren',
    # main_window.py:845  |  self.toast.show_message(self.theme, tr("Za mało miejsca na panel podglądu – użyj dużego "
    'Za mało miejsca na panel podglądu – użyj dużego podglądu (Spacja).': 'Zu wenig Platz für die Vorschau – verwenden Sie die große Vorschau (Leertaste).',
    # main_window.py:919  |  box.setText(tr("Nowy dokument nie został zapisany."))
    'Nowy dokument nie został zapisany.': 'Das neue Dokument wurde nicht gespeichert.',
    # main_window.py:920  |  box.setInformativeText(tr("Czy zapisać go przed zamknięciem programu?"))
    'Czy zapisać go przed zamknięciem programu?': 'Möchten Sie es vor dem Beenden speichern?',
    # main_window.py:921  |  save = box.addButton(tr("Zapisz…"), QMessageBox.AcceptRole)
    'Zapisz…': 'Speichern…',
    # main_window.py:922  |  discard = box.addButton(tr("Zamknij bez zapisu"), QMessageBox.DestructiveRole)
    'Zamknij bez zapisu': 'Nicht speichern',
    # main_window.py:923, main_window.py:1871, split_dialog.py:205, widgets.py:220  |  box.addButton(tr("Anuluj"), QMessageBox.RejectRole)
    'Anuluj': 'Abbrechen',
    # main_window.py:981  |  msg = tr("Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:", name=name)
    'Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:': 'Das Kennwort für „{name}“ ist falsch. Versuchen Sie es erneut.\n\nKennwort:',
    # main_window.py:983  |  msg = tr("Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:", name=name)
    'Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:': 'Die Datei „{name}“ ist kennwortgeschützt.\n\nKennwort:',
    # main_window.py:985  |  text, ok = QInputDialog.getText(self, tr("Plik zabezpieczony"), msg, QLineEdit.Password)
    'Plik zabezpieczony': 'Geschützte Datei',
    # main_window.py:1008  |  self.toast.show_message(self.theme, tr("W podanym folderze nie ma plików PDF ani zdjęć."), "info")
    'W podanym folderze nie ma plików PDF ani zdjęć.': 'Im angegebenen Ordner befinden sich keine PDF-Dateien oder Bilder.',
    # main_window.py:1015  |  errors: list[str] = [tr("Folder „{folder}” nie zawiera plików PDF ani zdjęć.", folder=d)
    'Folder „{folder}” nie zawiera plików PDF ani zdjęć.': 'Der Ordner „{folder}“ enthält keine PDF-Dateien oder Bilder.',
    # main_window.py:1029, main_window.py:1039  |  self.overlay.start(tr("Wczytywanie plików…"), "", cancellable=False)
    'Wczytywanie plików…': 'Dateien werden geladen…',
    # main_window.py:1035  |  detail = tr("{i} z {n}: {name}", i=i + 1, n=len(paths), name=os.path.basename(path))
    '{i} z {n}: {name}': '{i} von {n}: {name}',
    # main_window.py:1067  |  errors.append(tr("„{name}”: {error}", name=os.path.basename(path), error=exc))
    '„{name}”: {error}': '„{name}“: {error}',
    # main_window.py:1099  |  label = Lazy.n(n, "Dodaj {n} plik", "Dodaj {n} pliki", "Dodaj {n} plików") if n else Lazy("Dodaj strony")
    'Dodaj strony': 'Seiten hinzufügen',
    # main_window.py:1109  |  QMessageBox.warning(self, APP_NAME, tr("Nie wszystkie pliki udało się dodać:\n\n{errors}",
    'Nie wszystkie pliki udało się dodać:\n\n{errors}': 'Nicht alle Dateien konnten hinzugefügt werden:\n\n{errors}',
    # main_window.py:1128  |  self.toast.show_message(self.theme, tr("Ten plik jest już na liście."), "info")
    'Ten plik jest już na liście.': 'Diese Datei ist bereits in der Liste.',
    # main_window.py:1130  |  self.toast.show_message(self.theme, tr("Pominięto plik zabezpieczony hasłem."), "info")
    'Pominięto plik zabezpieczony hasłem.': 'Kennwortgeschützte Datei wurde übersprungen.',
    # main_window.py:1167  |  raise PdfError(tr("Nie udało się przetworzyć obrazu „{name}”.", name=name))
    'Nie udało się przetworzyć „{name}”.': '„{name}“ konnte nicht verarbeitet werden.',
    # main_window.py:1169, pdfcore.py:296  |  raise PdfError(tr("Nie udało się otworzyć obrazu „{name}” – plik jest uszkodzony "
    'Nie udało się otworzyć „{name}” – plik jest uszkodzony lub ma nieobsługiwany format.': '„{name}“ konnte nicht geöffnet werden – die Datei ist beschädigt oder hat ein nicht unterstütztes Format.',
    # main_window.py:1224  |  self.src_hint.setText(tr("Tu pojawią się strony wybranego pliku.") if n == 0
    'Tu pojawią się strony wybranego pliku.': 'Hier erscheinen die Seiten der ausgewählten Datei.',
    # main_window.py:1225  |  else tr("Wybierz plik z listy, aby zobaczyć jego strony."))
    'Wybierz plik z listy, aby zobaczyć jego strony.': 'Wählen Sie eine Datei aus der Liste, um ihre Seiten anzuzeigen.',
    # main_window.py:1232, main_window.py:592  |  src.name = tr("{name} (poprzednia wersja)", name=src.name)
    '{name} (poprzednia wersja)': '{name} (vorherige Version)',
    # main_window.py:1290  |  self.ws.apply(Lazy("Usuń plik {name}", name=src.name), items=items, order=order)
    'Usuń plik {name}': 'Datei {name} entfernen',
    # main_window.py:1296  |  msg = tr("Usunięto „{name}”", name=src.name)
    'Usunięto „{name}”': '„{name}“ entfernt',
    # main_window.py:1306  |  self.ws.apply(Lazy("Dodaj strony z {name}", name=src.name), items=list(self.ws.items) + pages, select=[])
    'Dodaj strony z {name}': 'Seiten aus {name} hinzufügen',
    # main_window.py:1330  |  short, tiny = tr("Dodaj ({n})", n=n), str(n)
    'Dodaj ({n})': 'Hinzufügen ({n})',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    'Dodaj zaznaczone': 'Auswahl hinzufügen',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    ('przycisk', 'Dodaj'): 'Hinzufügen',
    # main_window.py:1455  |  self.ws.apply(Lazy("Obróć strony"), items=pdfcore.rotate_items(self.ws.items, uids, delta), select=uids)
    'Obróć strony': 'Seiten drehen',
    # main_window.py:1462  |  self.ws.apply(Lazy("Duplikuj strony"), items=items, select=copies)
    'Duplikuj strony': 'Seiten duplizieren',
    # main_window.py:1470  |  self.toast.show_message(self.theme, tr("Za ostatnią stroną nie trzeba wstawiać cięcia."), "info")
    'Za ostatnią stroną nie trzeba wstawiać cięcia.': 'Nach der letzten Seite ist keine Trennstelle nötig.',
    # main_window.py:1475  |  self.ws.apply(Lazy("Usuń cięcia"), items=pdfcore.clear_cuts(self.ws.items))
    'Usuń cięcia': 'Trennstellen entfernen',
    # main_window.py:1481  |  self.ws.apply(Lazy("Przesuń strony"), items=pdfcore.step_items(self.ws.items, uids, delta), select=uids)
    'Przesuń strony': 'Seiten verschieben',
    # main_window.py:1488  |  self.ws.apply(Lazy("Przenieś strony"), items=pdfcore.move_items(self.ws.items, uids, t), select=uids)
    'Przenieś strony': 'Seiten verschieben',
    # main_window.py:1493  |  self.ws.apply(Lazy("Zmień kolejność"), items=pdfcore.move_items(self.ws.items, uids, index), select=uids)
    'Zmień kolejność': 'Reihenfolge ändern',
    # main_window.py:1500  |  self.ws.apply(Lazy("Odwróć kolejność zaznaczonych"), items=pdfcore.reverse_items(self.ws.items, uids),
    'Odwróć kolejność zaznaczonych': 'Reihenfolge der Auswahl umkehren',
    # main_window.py:1503  |  self.ws.apply(Lazy("Odwróć kolejność"), items=pdfcore.reverse_items(self.ws.items))
    'Odwróć kolejność': 'Reihenfolge umkehren',
    # main_window.py:1508  |  self.ws.apply(Lazy("Uporządkuj według plików"), items=pdfcore.sort_by_source(self.ws.items, self.ws.order))
    'Uporządkuj według plików': 'Nach Dateien sortieren',
    # main_window.py:1514  |  self.ws.apply(Lazy("Wyczyść dokument"), items=[], select=[])
    'Wyczyść dokument': 'Dokument leeren',
    # main_window.py:1515  |  self._undo_toast(tr("Usunięto wszystkie strony ({n})", n=n))
    'Usunięto wszystkie strony ({n})': 'Alle Seiten gelöscht ({n})',
    # main_window.py:1612  |  detail = tr("{name}, s. {page}", name=src.name, page=it.page + 1)
    '{name}, s. {page}': '{name}, S. {page}',
    # main_window.py:1621, main_window.py:1615  |  label = tr("Strona {n} z {count}", n=row + 1, count=src.page_count)
    'Strona {n} z {count}': 'Seite {n} von {count}',
    # main_window.py:1705  |  add(tr("Zapisz zaznaczone jako PDF…"), self.save_selected, "file-down")
    'Zapisz zaznaczone jako PDF…': 'Auswahl als PDF speichern…',
    # main_window.py:1713  |  add(tr("Usuń wszystkie cięcia"), self.clear_cuts, "eraser")
    'Usuń wszystkie cięcia': 'Alle Trennstellen entfernen',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu ({n})': 'Zum Dokument hinzufügen ({n})',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu': 'Zum Dokument hinzufügen',
    # main_window.py:1725, main_window.py:1694  |  self._menu_add(m, tr("Duży podgląd"), lambda: self._open_large_preview("src", row), "eye", "Space",
    'Duży podgląd': 'Große Vorschau',
    # main_window.py:1729, main_window.py:1742, widgets.py:588  |  self._menu_add(m, tr("Dodaj wszystkie strony"), lambda: self.add_all_pages(self.src_model.sid), "files")
    'Dodaj wszystkie strony': 'Alle Seiten hinzufügen',
    # main_window.py:1743  |  self._menu_add(m, tr("Podziel ten plik…"), lambda: self.split_document(source=sid), "scissors")
    'Podziel ten plik…': 'Diese Datei aufteilen…',  # nicht „teilen“: im Kontextmenü wie Windows-„Teilen“ (Share)
    # main_window.py:1745, main_window.py:1816  |  self._menu_add(m, tr("Pokaż w folderze"), lambda: self._reveal(src.path), reveal_icon)
    'Pokaż w folderze': 'Im Ordner anzeigen',
    # main_window.py:1747  |  self._menu_add(m, tr("Usuń z listy"), lambda: self.remove_source(sid), "x", "Delete")
    'Usuń z listy': 'Aus der Liste entfernen',
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    '{stem}_nowy.pdf': '{stem}_neu.pdf',
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    'dokument.pdf': 'Dokument.pdf',
    # main_window.py:1759  |  return tr("połączony.pdf")
    'połączony.pdf': 'Zusammengeführt.pdf',
    # main_window.py:1765  |  QMessageBox.warning(self, APP_NAME, tr("Plik „{name}” jest bardzo duży i pozostaje otwarty jako "
    'Plik „{name}” jest bardzo duży i pozostaje otwarty jako źródło – nie można go nadpisać. Wybierz inną nazwę.': 'Die Datei „{name}“ ist sehr groß und bleibt als Quelle geöffnet – sie kann nicht überschrieben werden. Wählen Sie einen anderen Namen.',
    # main_window.py:1788  |  self.toast.show_message(self.theme, tr("Dokument jest pusty – najpierw dodaj strony."), "warn")
    'Dokument jest pusty – najpierw dodaj strony.': 'Das Dokument ist leer – fügen Sie zuerst Seiten hinzu.',
    # main_window.py:1791  |  path, _ = QFileDialog.getSaveFileName(self, tr("Zapisz jako PDF"),
    'Zapisz jako PDF': 'Als PDF speichern',
    # main_window.py:1793  |  tr("Dokument PDF ({patterns})", patterns="*.pdf"))
    'Dokument PDF ({patterns})': 'PDF-Dokument ({patterns})',
    # main_window.py:1818  |  self._set_status(lambda: tr("Zapisano: {path}", path=path))
    'Zapisano: {path}': 'Gespeichert: {path}',
    # main_window.py:1822  |  self._run_job(tr("Zapisywanie dokumentu…"), job, done)
    'Zapisywanie dokumentu…': 'Dokument wird gespeichert…',
    # main_window.py:1834  |  self.toast.show_message(self.theme, tr("Najpierw dodaj plik PDF do podzielenia."), "warn")
    'Najpierw dodaj plik PDF do podzielenia.': 'Fügen Sie zuerst eine PDF-Datei zum Teilen hinzu.',
    # main_window.py:1870  |  yes = box.addButton(tr("Zastąp"), QMessageBox.AcceptRole)
    'Zastąp': 'Ersetzen',
    # main_window.py:1888  |  self.toast.show_message(self.theme, msg, "ok", tr("Otwórz folder"), lambda: self._open_folder(plan.folder),
    'Otwórz folder': 'Ordner öffnen',
    # main_window.py:1893  |  self._run_job(tr("Dzielenie na pliki…"), job, done)
    'Dzielenie na pliki…': 'Wird in Dateien geteilt…',
    # main_window.py:1914  |  self.toast.show_message(self.theme, tr("Anulowano."), "info")
    'Anulowano.': 'Abgebrochen.',
    # main_window.py:1932  |  bridge.failed.emit(tr("Nieoczekiwany błąd: {error}", error=exc))
    'Nieoczekiwany błąd: {error}': 'Unerwarteter Fehler: {error}',
    # main_window.py:1939  |  self.overlay.set_detail(Lazy("Przerywanie…"))
    'Przerywanie…': 'Wird abgebrochen…',
    # models.py:188  |  parts = [tr("Strona {n} · {file}, s. {page}", n=index.row() + 1, file=name, page=it.page + 1)]
    'Strona {n} · {file}, s. {page}': 'Seite {n} · {file}, S. {page}',
    # models.py:192  |  parts.append(tr("cięcie za stroną"))
    'cięcie za stroną': 'Trennstelle nach dieser Seite',
    # models.py:195, models.py:255, models.py:252  |  return tr("Strona {n}", n=index.row() + 1)
    'Strona {n}': 'Seite {n}',
    # models.py:248  |  head = tr("Strona {n} · jest już w nowym dokumencie", n=p + 1)
    'Strona {n} · jest już w nowym dokumencie': 'Seite {n} · bereits im neuen Dokument',
    # models.py:250  |  head = tr("Strona {n} · w nowym dokumencie {count}×", n=p + 1, count=n)
    'Strona {n} · w nowym dokumencie {count}×': 'Seite {n} · {count}× im neuen Dokument',
    # models.py:253  |  return "\n".join((head, tr("Przeciągnij do dokumentu albo naciśnij Enter")))
    'Przeciągnij do dokumentu albo naciśnij Enter': 'Ins Dokument ziehen oder Enter drücken',
    # pdfcore.py:260  |  raise PdfError(tr("„{path}” jest folderem.", path=path))
    '„{path}” jest folderem.': '„{path}“ ist ein Ordner.',
    # pdfcore.py:262  |  raise PdfError(tr("Nie znaleziono pliku „{path}”.", path=path))
    'Nie znaleziono pliku „{path}”.': 'Die Datei „{path}“ wurde nicht gefunden.',
    # pdfcore.py:264  |  raise PdfError(tr("„{name}” nie jest plikiem PDF ani obrazem.", name=name))
    '„{name}” nie jest plikiem PDF ani obrazem.': '„{name}“ ist weder eine PDF-Datei noch ein Bild.',
    # pdfcore.py:271  |  raise PdfError(tr("Plik „{name}” jest pusty (0 B).", name=name))
    'Plik „{name}” jest pusty (0 B).': 'Die Datei „{name}“ ist leer (0 B).',
    # pdfcore.py:291  |  raise PdfError(tr("Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?",
    'Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?': 'Kein Zugriff auf die Datei „{name}“. Ist sie vielleicht in einem anderen Programm geöffnet?',
    # pdfcore.py:298  |  raise PdfError(tr("Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.",
    'Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.': '„{name}“ konnte nicht geöffnet werden: Die Datei ist beschädigt oder keine PDF-Datei.',
    # pdfcore.py:309  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.': '„{name}“ hat die Endung .pdf, ist aber ein beschädigtes Bild.',
    # pdfcore.py:312  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.': '„{name}“ hat die Endung .pdf, ist aber kein PDF-Dokument.',
    # pdfcore.py:321  |  raise PasswordCancelled(tr("Pominięto zabezpieczony plik „{name}”.", name=name))
    'Pominięto zabezpieczony plik „{name}”.': 'Die geschützte Datei „{name}“ wurde übersprungen.',
    # pdfcore.py:330  |  raise PdfError(tr("Plik „{name}” nie zawiera żadnych stron.", name=name))
    'Plik „{name}” nie zawiera żadnych stron.': 'Die Datei „{name}“ enthält keine Seiten.',
    # pdfcore.py:516  |  raise RangeError(tr("Zakres „{part}” wykracza poza strony 1–{n}.", part=part.strip(), n=n))
    'Zakres „{part}” wykracza poza strony 1–{n}.': 'Der Bereich „{part}“ liegt außerhalb der Seiten 1–{n}.',
    # pdfcore.py:522  |  raise RangeError(tr("Strona {page} nie istnieje (dostępne 1–{n}).", page=v, n=n))
    'Strona {page} nie istnieje (dostępne 1–{n}).': 'Seite {page} existiert nicht (verfügbar: 1–{n}).',
    # pdfcore.py:524  |  raise RangeError(tr("Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-", part=part.strip()[:30]))
    'Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-': 'Ungültige Angabe „{part}“. Beispiel: 1-3, 5, 8-',
    # pdfcore.py:541  |  raise RangeError(tr("Wpisz zakresy stron, np. 1-3, 4-6, 7-"))
    'Wpisz zakresy stron, np. 1-3, 4-6, 7-': 'Geben Sie Seitenbereiche ein, z. B. 1-3, 4-6, 7-',
    # pdfcore.py:615  |  return name or tr("dokument", ctx="domyślna nazwa pliku")
    ('domyślna nazwa pliku', 'dokument'): 'Dokument',
    # pdfcore.py:652  |  raise RangeError(tr("Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} "
    'Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} i {to_field}.': 'Das Namensmuster darf nur die Felder {name_field}, {nr_field}, {from_field} und {to_field} enthalten.',
    # pdfcore.py:662  |  raise RangeError(tr("Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól "
    'Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól ({name_field}, {nr_field}, {from_field}, {to_field}).': 'Ungültiges Namensmuster – prüfen Sie die Klammern {braces} und die Feldnamen ({name_field}, {nr_field}, {from_field}, {to_field}).',
    # pdfcore.py:903  |  raise PdfError(tr("Brakuje pliku źródłowego dla części stron."))
    'Brakuje pliku źródłowego dla części stron.': 'Für einige Seiten fehlt die Quelldatei.',
    # pdfcore.py:921  |  raise PdfError(tr("Nie udało się skopiować stron z „{name}”.", name=src.name))
    'Nie udało się skopiować stron z „{name}”.': 'Die Seiten aus „{name}“ konnten nicht kopiert werden.',
    # pdfcore.py:973  |  return None if os.path.isabs(folder) else tr("Podaj pełną ścieżkę folderu.")
    'Podaj pełną ścieżkę folderu.': 'Geben Sie den vollständigen Ordnerpfad an.',
    # pdfcore.py:979, pdfcore.py:991  |  return tr("Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.", folder=folder)
    'Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.': 'Keine Schreibberechtigung für den Ordner „{folder}“. Wählen Sie einen anderen Ordner.',
    # pdfcore.py:981  |  return tr("Nie można użyć folderu „{folder}”.", folder=folder)
    'Nie można użyć folderu „{folder}”.': 'Der Ordner „{folder}“ kann nicht verwendet werden.',
    # pdfcore.py:993  |  raise PdfError(tr("Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.",
    'Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.': 'Der Ordner „{folder}“ kann nicht verwendet werden – prüfen Sie, ob der Pfad korrekt ist.',
    # pdfcore.py:1005  |  raise PdfError(tr("Nie można zapisać „{name}” – plik jest otwarty w innym programie "
    'Nie można zapisać „{name}” – plik jest otwarty w innym programie albo brak uprawnień do folderu.': '„{name}“ kann nicht gespeichert werden – die Datei ist in einem anderen Programm geöffnet, oder es fehlt die Schreibberechtigung für den Ordner.',
    # pdfcore.py:1009  |  raise PdfError(tr("Nie można zapisać „{name}”: {reason}.", name=base, reason=exc.strerror or exc))
    'Nie można zapisać „{name}”: {reason}.': '„{name}“ kann nicht gespeichert werden: {reason}.',
    # pdfcore.py:1013  |  raise PdfError(tr("Brak uprawnień do zapisu w folderze „{folder}”.", folder=folder))
    'Brak uprawnień do zapisu w folderze „{folder}”.': 'Keine Schreibberechtigung für den Ordner „{folder}“.',
    # pdfcore.py:1016  |  raise PdfError(tr("Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.",
    'Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.': 'Das Speichern von „{name}“ ist fehlgeschlagen. Prüfen Sie, ob auf dem Laufwerk genug Speicherplatz frei ist.',
    # pdfcore.py:1030  |  raise PdfError(tr("Dokument nie ma żadnych stron."))
    'Dokument nie ma żadnych stron.': 'Das Dokument enthält keine Seiten.',
    # pdfcore.py:1087  |  return tr("{size} B", ctx="rozmiar pliku", size=int(v))
    ('rozmiar pliku', '{size} B'): '{size} B',
    # pdfcore.py:1090  |  return tr("{size} KB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} KB'): '{size} KB',
    # pdfcore.py:1093  |  return tr("{size} MB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} MB'): '{size} MB',
    # pdfcore.py:1094  |  return tr("{size} GB", ctx="rozmiar pliku", size=_decimal(v / 1024))
    ('rozmiar pliku', '{size} GB'): '{size} GB',
    # preview.py:111  |  self._rt(lambda: self.fail_text.setText(tr("Nie udało się wyświetlić tej strony")))
    'Nie udało się wyświetlić tej strony': 'Diese Seite kann nicht angezeigt werden',
    # preview.py:446  |  tr("Brak strony do podglądu.") if large else
    'Brak strony do podglądu.': 'Keine Seite für die Vorschau.',
    # preview.py:447  |  tr("Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.")))
    'Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.': 'Klicken Sie auf eine Seite, um sie hier anzuzeigen.\nDoppelklick oder Leertaste öffnet die große Vorschau.',
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona (←)': 'Vorherige Seite (←)',
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona': 'Vorherige Seite',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona (→)': 'Nächste Seite (→)',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona': 'Nächste Seite',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz (−)': 'Verkleinern (−)',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz': 'Verkleinern',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ (+)': 'Vergrößern (+)',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ': 'Vergrößern',
    # preview.py:478  |  self._rt(lambda: self.btn_zoom.setToolTip(tr("Wybierz powiększenie")))
    'Wybierz powiększenie': 'Zoomstufe wählen',
    # preview.py:482  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości (W)': 'An Breite anpassen (W)',
    # preview.py:482, preview.py:493  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości': 'An Breite anpassen',
    # preview.py:484  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    'Cała strona (0)': 'Ganze Seite (0)',
    # preview.py:484, preview.py:496  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    ('zoom', 'Cała strona'): 'Ganze Seite',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Duży podgląd (Spacja)': 'Große Vorschau (Leertaste)',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Zamknij (Esc)': 'Schließen (Esc)',
    # preview.py:628  |  self._rt(lambda: self.setWindowTitle(tr("Podgląd strony")))
    'Podgląd strony': 'Seitenvorschau',
    # split_dialog.py:50  |  self.setWindowTitle(tr("Podziel na pliki"))
    'Podziel na pliki': 'In Dateien teilen',
    # split_dialog.py:58  |  title = QLabel(tr("Podziel na osobne pliki PDF"))
    'Podziel na osobne pliki PDF': 'In einzelne PDF-Dateien teilen',
    # split_dialog.py:62  |  sub = QLabel(tr("Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian."))
    'Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian.': 'Wählen Sie, welche Seiten wie geteilt werden sollen. Die Originaldateien bleiben unverändert.',
    # split_dialog.py:78  |  grid.addWidget(QLabel(tr("Strony z:")), row, 0)
    'Strony z:': 'Seiten aus:',
    # split_dialog.py:95  |  grid.addWidget(self._section(tr("SPOSÓB PODZIAŁU", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'SPOSÓB PODZIAŁU'): 'AUFTEILUNG',
    # split_dialog.py:123  |  self.ranges.setPlaceholderText(tr("np. 1-3, 4-10, 11-"))
    'np. 1-3, 4-10, 11-': 'z. B. 1-3, 4-10, 11-',
    # split_dialog.py:125  |  add("ranges", tr("Według zakresów"), self.ranges,
    'Według zakresów': 'Nach Bereichen',
    # split_dialog.py:126  |  tr("Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca."))
    'Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca.': 'Ein Komma trennt Dateien, „+“ fasst Bereiche zu einer Datei zusammen (z.\xa0B.\xa01-2+5), „7-“ bedeutet von 7 bis zum Ende.',
    # split_dialog.py:132  |  add("every", tr("Co ile stron"), self._left(self.every, "every"))
    'Co ile stron': 'Nach Seitenanzahl',
    # split_dialog.py:138  |  add("equal", tr("Na równe części"), self._left(self.parts, "equal"))
    'Na równe części': 'In gleiche Teile',
    # split_dialog.py:140  |  add("each", tr("Każda strona osobno"), None)
    'Każda strona osobno': 'Jede Seite einzeln',
    # split_dialog.py:148  |  add("selected", tr("Zaznaczone strony"), self.sel_label)
    'Zaznaczone strony': 'Ausgewählte Seiten',
    # split_dialog.py:150  |  grid.addWidget(self._section(tr("ZAPIS", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'ZAPIS'): 'SPEICHERN',
    # split_dialog.py:153  |  grid.addWidget(QLabel(tr("Folder:")), row, 0)
    'Folder:': 'Ordner:',
    # split_dialog.py:158  |  self.browse = QPushButton(tr("Wybierz…"))
    'Wybierz…': 'Durchsuchen…',
    # split_dialog.py:164  |  grid.addWidget(QLabel(tr("Nazwy plików:")), row, 0)
    'Nazwy plików:': 'Dateinamen:',
    # split_dialog.py:174  |  ph = QLabel(tr("{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona",
    ('pola wzorca', '{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona'): '{name} – Dateiname, {nr} – Teilnummer, {from} / {to} – erste und letzte Seite',
    # split_dialog.py:194  |  lay.addWidget(self._section(tr("WYNIK", ctx="nagłówek sekcji")))
    ('nagłówek sekcji', 'WYNIK'): 'ERGEBNIS',
    # split_dialog.py:208  |  self.ok = QPushButton(tr("Podziel"))
    'Podziel': 'Aufteilen',
    # split_dialog.py:272  |  d = QFileDialog.getExistingDirectory(self, tr("Wybierz folder na pliki"),
    'Wybierz folder na pliki': 'Ordner für die Dateien auswählen',
    # split_dialog.py:309, split_dialog.py:311  |  return tr("dokument", ctx="nazwa pliku")
    ('nazwa pliku', 'dokument'): 'Dokument',
    # split_dialog.py:319  |  self.cuts_label.setText(tr("dostępne dla nowego dokumentu"))
    'dostępne dla nowego dokumentu': 'nur für das neue Dokument verfügbar',
    # split_dialog.py:321  |  self.cuts_label.setText(tr("{cuts} → {files}", ctx="cięcia → pliki",
    ('cięcia → pliki', '{cuts} → {files}'): '{cuts} → {files}',
    # split_dialog.py:325  |  self.cuts_label.setText(tr("brak cięć – zaznacz stronę w dokumencie i naciśnij K"))
    'brak cięć – zaznacz stronę w dokumencie i naciśnij K': 'keine Trennstellen – Seite im Dokument auswählen und K\xa0drücken',
    # split_dialog.py:330  |  else tr("brak zaznaczonych stron"))
    'brak zaznaczonych stron': 'keine Seiten ausgewählt',
    # split_dialog.py:361  |  raise RangeError(tr("Brak stron do podziału."))
    'Brak stron do podziału.': 'Keine Seiten zum Teilen vorhanden.',
    # split_dialog.py:379  |  raise RangeError(tr("Nie zaznaczono stron."))
    'Nie zaznaczono stron.': 'Keine Seiten ausgewählt.',
    # split_dialog.py:388  |  self.result.setText(_span(t.muted, tr("Wpisz zakresy stron, np. 1-3, 4-6, 7- "
    'Wpisz zakresy stron, np. 1-3, 4-6, 7- albo wybierz inny sposób podziału.': 'Geben Sie Seitenbereiche ein (z. B. 1-3, 4-6, 7-) oder wählen Sie eine andere Aufteilung.',
    # split_dialog.py:406  |  self.result.setText(_span(t.danger, tr("Wybierz folder, w którym zapisać pliki.")))
    'Wybierz folder, w którym zapisać pliki.': 'Wählen Sie den Ordner, in dem die Dateien gespeichert werden sollen.',
    # split_dialog.py:410  |  self.result.setText(_span(t.danger, tr("Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.")))
    'Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.': 'Geben Sie den vollständigen Ordnerpfad an, z. B. C:\\Users\\…\\Dokumente.',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strona {pages}': 'Seite {pages}',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strony {pages}': 'Seiten {pages}',
    # widgets.py:280  |  self.title.setText(tr("Proszę czekać…") if self._title_src is None else str(self._title_src))
    'Proszę czekać…': 'Bitte warten…',
    # widgets.py:387  |  self._rt(lambda: self.btn_add.setToolTip(tr("Dodaj wszystkie strony do dokumentu")))
    'Dodaj wszystkie strony do dokumentu': 'Alle Seiten zum Dokument hinzufügen',
    # widgets.py:416  |  self.pill.setToolTip(tr("Stron tego pliku w nowym dokumencie: {n}", n=self.used))
    'Stron tego pliku w nowym dokumencie: {n}': 'Seiten dieser Datei im neuen Dokument: {n}',
    # widgets.py:524  |  TITLE_NO_FILES = N_("Ułóż swój nowy dokument")
    'Ułóż swój nowy dokument': 'Stellen Sie Ihr neues Dokument zusammen',
    # widgets.py:525  |  TITLE_HAS_FILES = N_("Dokument jest pusty")
    'Dokument jest pusty': 'Das Dokument ist leer',
    # widgets.py:526  |  TEXT_NO_FILES = N_("Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, "
    'Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, usuwać, łączyć w jeden plik i dzielić na części.': 'Ziehen Sie PDF-Dateien oder Bilder hierher. Danach können Sie die Seiten umsortieren, drehen, löschen, zu einer Datei zusammenführen und aufteilen.',
    # widgets.py:528  |  TEXT_HAS_FILES = N_("Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie "
    'Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie strony wybranego pliku.': 'Wählen Sie im Bereich „Dateien“ Seiten aus und ziehen Sie sie hierher – oder fügen Sie gleich alle Seiten der ausgewählten Datei hinzu.',
    # widgets.py:691  |  (("Ctrl+S",), N_("Zapisz nowy dokument jako PDF")),
    'Zapisz nowy dokument jako PDF': 'Neues Dokument als PDF speichern',
    # widgets.py:692  |  (("Ctrl+Shift+S",), N_("Podziel na osobne pliki")),
    'Podziel na osobne pliki': 'In einzelne Dateien teilen',
    # widgets.py:693  |  (("Ctrl+Z", "Ctrl+Y"), N_("Cofnij / ponów")),
    'Cofnij / ponów': 'Rückgängig / Wiederholen',
    # widgets.py:694  |  (("F1",), N_("Ta lista skrótów")),
    'Ta lista skrótów': 'Diese Übersicht',
    # widgets.py:696  |  ("pages", N_("Strony"), [
    'Strony': 'Seiten',
    # widgets.py:698  |  (("Del",), N_("Usuń zaznaczone strony")),
    'Usuń zaznaczone strony': 'Ausgewählte Seiten löschen',
    # widgets.py:699  |  (("R", "Shift+R"), N_("Obróć w prawo / w lewo")),
    'Obróć w prawo / w lewo': 'Nach rechts / links drehen',
    # widgets.py:700  |  (("Ctrl+D",), N_("Duplikuj zaznaczone")),
    'Duplikuj zaznaczone': 'Auswahl duplizieren',
    # widgets.py:701  |  (("Ctrl+←", "Ctrl+→"), N_("Przesuń zaznaczone o jedno miejsce")),
    'Przesuń zaznaczone o jedno miejsce': 'Auswahl um eine Position verschieben',
    # widgets.py:702  |  (("Ctrl+Home", "Ctrl+End"), N_("Przenieś zaznaczone na początek / koniec")),
    'Przenieś zaznaczone na początek / koniec': 'Auswahl an den Anfang / ans Ende verschieben',
    # widgets.py:703  |  (("K",), N_("Wstaw lub usuń cięcie za stroną")),
    'Wstaw lub usuń cięcie za stroną': 'Trennstelle nach der Seite setzen oder entfernen',
    # widgets.py:704  |  (("Enter",), N_("Dodaj strony zaznaczone w panelu „Pliki”")),
    'Dodaj strony zaznaczone w panelu „Pliki”': 'Im Bereich „Dateien“ ausgewählte Seiten hinzufügen',
    # widgets.py:707  |  ((N_("Spacja"),), N_("Duży podgląd strony (także dwuklik)")),
    'Duży podgląd strony (także dwuklik)': 'Große Seitenvorschau (auch Doppelklick)',
    # widgets.py:708  |  (("←", "→"), N_("Poprzednia / następna strona (duży podgląd)")),
    'Poprzednia / następna strona (duży podgląd)': 'Vorherige / nächste Seite (große Vorschau)',
    # widgets.py:709  |  (("+", "−"), N_("Powiększ / pomniejsz (duży podgląd)")),
    'Powiększ / pomniejsz (duży podgląd)': 'Vergrößern / verkleinern (große Vorschau)',
    # widgets.py:710  |  (("0", "W"), N_("Cała strona / dopasuj do szerokości (duży podgląd)")),
    'Cała strona / dopasuj do szerokości (duży podgląd)': 'Ganze Seite / an Breite anpassen (große Vorschau)',
    # widgets.py:711  |  (("Esc",), N_("Zamknij duży podgląd")),
    'Zamknij duży podgląd': 'Große Vorschau schließen',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Ctrl + kółko myszy': 'Strg + Mausrad',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Powiększenie podglądu albo rozmiar miniatur': 'Vorschau zoomen oder Miniaturgröße ändern',
    # widgets.py:782  |  ok = QPushButton(tr("Zamknij"))
    'Zamknij': 'Schließen',
    # aktualizacje
    "Ustawienia": "Einstellungen",
    "Aktualizację zainstalujesz po zakończeniu bieżącej operacji.": "Sie können das Update nach Abschluss des aktuellen Vorgangs installieren.",
    "Nowa wersja {version}": "Neue Version {version}",
    "Pobieranie wersji {version}": "Version {version} wird heruntergeladen",
    "Sprawdzanie pobranego pliku…": "Heruntergeladene Datei wird geprüft…",
    "Wersja {version} jest gotowa do instalacji": "Version {version} ist bereit zur Installation",
    "Wersja {version} zainstaluje się przy następnym uruchomieniu": "Version {version} wird beim nächsten Start installiert",
    "Nie udało się pobrać aktualizacji": "Das Update konnte nicht heruntergeladen werden",
    "Pobrany plik jest nieprawidłowy – został usunięty": "Die heruntergeladene Datei ist ungültig – sie wurde gelöscht",
    "Nie udało się zapisać aktualizacji na dysku": "Das Update konnte nicht auf dem Datenträger gespeichert werden",
    "Uruchamianie instalatora…": "Installationsprogramm wird gestartet…",
    "Instalacja nie została rozpoczęta": "Die Installation wurde nicht gestartet",
    "Zamknij pozostałe okna SoM PDF i spróbuj ponownie": "Schließen Sie die anderen SoM PDF-Fenster und versuchen Sie es erneut",
    "{done} z {total} MB": "{done} von {total} MB",
    "Przy każdym uruchomieniu": "Bei jedem Start",
    "Raz dziennie": "Einmal täglich",
    "Raz w tygodniu": "Einmal pro Woche",
    "Raz w miesiącu": "Einmal im Monat",
    "Zainstaluj teraz": "Jetzt installieren",
    "Przy następnym uruchomieniu": "Beim nächsten Start",
    "Pobierz": "Herunterladen",
    "Spróbuj ponownie": "Erneut versuchen",
    "Co nowego": "Neuigkeiten",
    "Sprawdzaj automatycznie, czy jest nowa wersja": "Automatisch nach neuen Versionen suchen",
    "Jak często:": "Wie oft:",
    "Sprawdź teraz": "Jetzt prüfen",
    "Program łączy się z GitHub tylko po numer wersji i plik aktualizacji. Twoje pliki i dane nie są wysyłane.": "Das Programm verbindet sich mit GitHub nur für die Versionsnummer und die Updatedatei. Ihre Dateien und Daten werden nicht übertragen.",
    "Wersja przenośna tylko powiadamia o nowej wersji – pobierzesz ją ze strony programu.": "Die portable Version weist nur auf eine neue Version hin – Sie laden sie von der Programmseite herunter.",
    "Wolne oprogramowanie na licencji {name}": "Freie Software unter der Lizenz {name}",
    "Sprawdzanie…": "Wird geprüft…",
    "Masz najnowszą wersję": "Sie haben die neueste Version",
    "Brak połączenia z Internetem": "Keine Internetverbindung",
    "Nie udało się sprawdzić – spróbuj później": "Prüfung fehlgeschlagen – versuchen Sie es später erneut",
    "Aktualizacje działają w podpisanej wersji programu": "Updates funktionieren in der signierten Programmversion",
    "Aktualizacje": "Updates",
    "O programie": "Über das Programm",
    "Kod źródłowy": "Quellcode",
    "Licencje składników": "Lizenzen der Komponenten",
    "Kontakt": "Kontakt",
    "Ostatnie sprawdzenie: {when}": "Letzte Prüfung: {when}",
    "Zaktualizowano do wersji {version}": "Auf Version {version} aktualisiert",
    "Nie udało się zainstalować aktualizacji": "Das Update konnte nicht installiert werden",
    'Szukaj języka…': 'Sprache suchen…',
    'Proponowane': 'Vorgeschlagen',
    'Wszystkie języki': 'Alle Sprachen',
    'Nie ma takiego języka.': 'Diese Sprache gibt es nicht.',
    'Uwagi do plików pokażą się po wskazaniu pliku na liście.': 'Hinweise zu den Dateien erscheinen, wenn Sie auf eine Datei in der Liste zeigen.',
    'Zapisany plik nie deklaruje już zgodności z {formats}.': 'Die gespeicherte Datei deklariert keine Konformität mit {formats} mehr.',
    '„{name}”: ta odmiana formatu nie jest obsługiwana.': '„{name}“: Diese Variante des Formats wird nicht unterstützt.',
    '„{name}”: plik jest zbyt duży, żeby zamienić go na PDF.': '„{name}“: Die Datei ist zu groß, um sie in PDF umzuwandeln.',
    '„{name}”: zamiana na PDF trwała zbyt długo i została przerwana.': '„{name}“: Die Umwandlung in PDF dauerte zu lange und wurde abgebrochen.',
    'Obraz 16-bitowy zapisano z 8 bitami na kolor.': 'Das 16-Bit-Bild wurde mit 8 Bit pro Farbe gespeichert.',
    'Dodano tylko pierwszą klatkę animacji.': 'Nur das erste Einzelbild der Animation wurde hinzugefügt.',
    'Obraz HDR – kolory mogą wyglądać inaczej.': 'HDR-Bild – die Farben können anders aussehen.',
    'Pominięto elementy wczytywane z innych plików.': 'Aus anderen Dateien geladene Elemente wurden übersprungen.',
    'Pominięto część efektów, których program nie obsługuje.': 'Einige Effekte, die das Programm nicht unterstützt, wurden übersprungen.',
    'Część czcionek zastąpiono podobnymi.': 'Einige Schriftarten wurden durch ähnliche ersetzt.',
    'Plik zapisano bez podglądu złożonych warstw – strona może być pusta.': 'Die Datei wurde ohne Vorschau der zusammengefügten Ebenen gespeichert – die Seite kann leer sein.',
    'Plik deklaruje zgodność z {formats}.': 'Die Datei deklariert Konformität mit {formats}.',
    'Plik zawiera podpis cyfrowy.': 'Die Datei enthält eine digitale Signatur.',
    # main_window.py
    'Drukuj (Ctrl+P)': 'Drucken (Strg+P)',
    'Udostępnij – kliknij albo przeciągnij, aby upuścić plik w innym programie': 'Teilen – klicken oder ziehen, um die Datei in einem anderen Programm abzulegen',
    'Drukuj…': 'Drucken…',
    'Drukuj ten plik…': 'Diese Datei drucken…',
    'Drukuj zaznaczone…': 'Auswahl drucken…',
    # outputs.py
    'Zapisz wydruk jako': 'Druckausgabe speichern unter',
    'Drukowanie…': 'Wird gedruckt…',
    'Kopiuj plik': 'Datei kopieren',
    'Otwórz w innym programie…': 'In anderem Programm öffnen…',
    'Przygotowywanie pliku…': 'Datei wird vorbereitet…',
    'Program pocztowy nie przyjął załącznika. Plik jest w schowku – wklej go (Ctrl+V) do wiadomości.': 'Das E-Mail-Programm hat den Anhang nicht angenommen. Die Datei ist in der Zwischenablage – fügen Sie sie (Strg+V) in die Nachricht ein.',
    'Właściciel pliku „{name}” nie pozwala go drukować. Aby wydrukować, podaj hasło właściciela.\n\nHasło:': 'Der Besitzer der Datei „{name}“ erlaubt das Drucken nicht. Geben Sie zum Drucken das Besitzerkennwort ein.\n\nKennwort:',
    'Udostępnij w Windows…': 'In Windows teilen…',
    'Wyślij e-mailem…': 'Per E-Mail senden…',
    'Plik jest w schowku – wklej go (Ctrl+V) w wiadomości lub folderze.': 'Die Datei ist in der Zwischenablage – fügen Sie sie (Strg+V) in eine Nachricht oder einen Ordner ein.',
    'Otwieranie wiadomości w programie „{name}”…': 'Nachricht wird in „{name}“ geöffnet…',
    'To nie jest hasło właściciela pliku „{name}”.\n\nHasło:': 'Das ist nicht das Besitzerkennwort der Datei „{name}“.\n\nKennwort:',
    'Drukowanie zablokowane': 'Drucken nicht erlaubt',
    'Wyślij e-mailem ({name})…': 'Per E-Mail senden ({name})…',
    'Nie udało się otworzyć listy programów.': 'Die Programmliste konnte nicht geöffnet werden.',
    'Nie udało się otworzyć okna udostępniania.': 'Das Fenster zum Teilen konnte nicht geöffnet werden.',
    # print_dialog.py
    'Drukuj': 'Drucken',
    'Szukanie drukarek…': 'Drucker werden gesucht…',
    'Drukarka:': 'Drucker:',
    'Inne opcje drukarki…': 'Weitere Druckeroptionen…',
    'Układaj kompletami': 'Sortieren',
    'Kopie:': 'Exemplare:',
    'Papier:': 'Papier:',
    'Orientacja:': 'Ausrichtung:',
    'Rozmiar:': 'Größe:',
    'Strony kartki:': 'Blattseiten:',
    'Kolor:': 'Farbe:',
    'Jakość:': 'Qualität:',
    'Odczytywanie ustawień drukarki…': 'Druckereinstellungen werden gelesen…',
    'Ta drukarka tworzy plik z obrazami stron. Aby zachować tekst, użyj „{button}”.': 'Dieser Drucker erstellt eine Datei mit Seitenbildern. Um den Text zu erhalten, verwenden Sie „{button}“.',
    'Drukarka „{name}” zgłosiła błąd w trakcie drukowania.': 'Der Drucker „{name}“ hat während des Druckens einen Fehler gemeldet.',
    'Wszystkie ({n})': 'Alle ({n})',
    'Zaznaczone ({n})': 'Ausgewählte ({n})',
    'Bieżąca (nr {n})': 'Aktuelle (Nr. {n})',
    'Numery:': 'Nummern:',
    'Układ': 'Layout',
    'Brak drukarek. Dodaj drukarkę w ustawieniach Windows.': 'Keine Drucker vorhanden. Fügen Sie in den Windows-Einstellungen einen Drucker hinzu.',
    'Własny ({w} × {h} mm)': 'Benutzerdefiniert ({w} × {h} mm)',
    'Nie udało się odczytać listy drukarek.': 'Die Druckerliste konnte nicht gelesen werden.',
    'Automatycznie': 'Automatisch',
    'Pionowo': 'Hochformat',
    'Poziomo': 'Querformat',
    'Zmniejsz zbyt duże strony': 'Übergroße Seiten verkleinern',
    'Dopasuj do papieru': 'An Papier anpassen',
    'Rozmiar rzeczywisty (100%)': 'Tatsächliche Größe (100 %)',
    'Jednostronnie': 'Einseitig',
    'Dwustronnie, dłuższa krawędź': 'Beidseitig, lange Kante',
    'Dwustronnie, krótsza krawędź': 'Beidseitig, kurze Kante',
    'Kolorowo': 'Farbe',
    'Odcienie szarości': 'Graustufen',
    'Wysoka (600 dpi)': 'Hoch (600 dpi)',
    'Standardowa (300 dpi)': 'Standard (300 dpi)',
    '{name} (domyślna)': '{name} (Standard)',
    'Drukarka „{name}” jest niedostępna.': 'Der Drucker „{name}“ ist nicht verfügbar.',
    'Drukarka „{name}” nie przyjęła wydruku.': 'Der Drucker „{name}“ hat den Druckauftrag nicht angenommen.',
    'Nie udało się przygotować stron do druku.': 'Die Seiten konnten nicht für den Druck vorbereitet werden.',
    'Drukowanie zakończyło się nieoczekiwanie. Sprawdź drukarkę i spróbuj ponownie.': 'Der Druck wurde unerwartet beendet. Überprüfen Sie den Drucker und versuchen Sie es erneut.',
    # widgets.py
    'Drukuj nowy dokument': 'Neues Dokument drucken',
    # main_window.py
    'Edytuj stronę (Ctrl+E)': 'Seite bearbeiten (Strg+E)',
    'Edytuj stronę': 'Seite bearbeiten',
    'Edytuj stronę…': 'Seite bearbeiten…',
    # models.py
    'zmieniona': 'geändert',
    # props.py
    'Tekst': 'Text',
    'Obraz': 'Bild',
    'Prostokąt': 'Rechteck',
    'Elipsa': 'Ellipse',
    'Linia': 'Linie',
    'Strzałka': 'Pfeil',
    'Rysunek odręczny': 'Freihandzeichnung',
    'Znak wodny': 'Wasserzeichen',
    'Podpis': 'Unterschrift',
    'Ciągła': 'Durchgezogen',
    'Kreskowana': 'Gestrichelt',
    'Kropkowana': 'Gepunktet',
    'Kolor': 'Farbe',
    'Podaj hasło właściciela…': 'Besitzerkennwort eingeben…',
    'Pogrubienie': 'Fett',
    'Kursywa': 'Kursiv',
    'Podkreślenie': 'Unterstrichen',
    'Wypełnienie': 'Füllung',
    'Obrót (°)': 'Drehung (°)',
    ('kolor', 'Brak'): 'Keine',
    'Czcionka': 'Schriftart',
    'Rozmiar (pt)': 'Größe (pt)',
    'Odstęp wierszy': 'Zeilenabstand',
    'Kolor linii': 'Linienfarbe',
    'Grubość (pt)': 'Stärke (pt)',
    'Rodzaj linii': 'Linienart',
    'Krycie': 'Deckkraft',
    'Przenieś na wierzch': 'In den Vordergrund',
    'Przenieś na spód': 'In den Hintergrund',
    'Usuń (Del)': 'Löschen (Entf)',
    'Do lewej': 'Linksbündig',
    'Do środka': 'Zentriert',
    'Do prawej': 'Rechtsbündig',
    'Wyjustuj': 'Blocksatz',
    'Właściwości': 'Eigenschaften',
    'Wybierz narzędzie na górze albo kliknij obiekt dopisany do strony.\n\nDwuklik na tekście – zmiana wpisu.': 'Wählen Sie oben ein Werkzeug aus oder klicken Sie auf ein Objekt, das der Seite hinzugefügt wurde.\n\nDoppelklick auf einen Text – Text ändern.',
    'Inny kolor…': 'Weitere Farben…',
    'Zaznaczone obiekty: {n}': 'Ausgewählte Objekte: {n}',
    'Narysuj kształt na stronie (Shift – równe boki albo kąty co 15°).': 'Zeichnen Sie die Form auf der Seite (Umschalt – gleiche Seiten oder Winkel in 15°-Schritten).',
    'Kliknij na stronie, gdzie ma być tekst, albo narysuj pole o stałej szerokości.': 'Klicken Sie auf die Stelle der Seite, an der der Text stehen soll, oder ziehen Sie ein Feld mit fester Breite auf.',
    'Rysuj po stronie z wciśniętym przyciskiem myszy.': 'Zeichnen Sie mit gedrückter Maustaste auf der Seite.',
    # signature.py
    'Nowy podpis': 'Neue Unterschrift',
    'Zapamiętaj ten podpis na tym komputerze': 'Diese Unterschrift auf diesem Computer speichern',
    'To obraz podpisu, a nie podpis elektroniczny z certyfikatem.': 'Dies ist das Bild einer Unterschrift, keine elektronische Signatur mit Zertifikat.',
    'Wstaw': 'Einfügen',
    'Grubość kreski': 'Strichstärke',
    'Cofnij kreskę': 'Strich zurücknehmen',
    'Wyczyść': 'Leeren',
    'Imię i nazwisko': 'Vor- und Nachname',
    'Wybierz obraz…': 'Bild auswählen…',
    'Usuń jasne tło': 'Hellen Hintergrund entfernen',
    'Ile tła usunąć': 'Wie viel Hintergrund entfernt wird',
    'Wstaw podpis': 'Unterschrift einfügen',
    'Usuń zapamiętany podpis': 'Gespeicherte Unterschrift löschen',
    'Narysuj': 'Zeichnen',
    'Wpisz': 'Eingeben',
    'Z obrazka': 'Aus Bild',
    # watermark.py
    'KOPIA': 'KOPIE',
    'WZÓR': 'MUSTER',
    'POUFNE': 'VERTRAULICH',
    'PROJEKT': 'ENTWURF',
    'DO AKCEPTACJI': 'ZUR FREIGABE',
    'Wielkość': 'Größe',
    'Nad treścią': 'Über dem Inhalt',
    'Pod treścią': 'Hinter dem Inhalt',
    'Tylko ta strona': 'Nur diese Seite',
    'np. 1-3, 7': 'z. B. 1-3, 7',
    'Usuń znak wodny': 'Wasserzeichen entfernen',
    'Może to być plik graficzny albo pierwsza strona pliku PDF.': 'Dies kann eine Bilddatei oder die erste Seite einer PDF-Datei sein.',
    'Kąt (°)': 'Winkel (°)',
    'Położenie': 'Position',
    'Twórca czcionki „{name}” nie pozwala dołączać jej do plików PDF. Wybierz inną.': 'Der Hersteller der Schriftart „{name}“ erlaubt das Einbetten in PDF-Dateien nicht. Wählen Sie eine andere.',
    'Pominięte strony, których nie można zmieniać: {pages}': 'Übersprungene Seiten, die nicht geändert werden können: {pages}',
    # window.py
    'Właściciel pliku „{name}” nie pozwala go zmieniać. Aby zmieniać strony, podaj hasło właściciela.\n\nHasło:': 'Der Besitzer der Datei „{name}“ erlaubt keine Änderungen. Geben Sie zum Ändern der Seiten das Besitzerkennwort ein.\n\nKennwort:',
    'Edycja strony': 'Seite bearbeiten',
    'Figura': 'Form',
    'Prostokąt, elipsa, linia, strzałka, rysunek odręczny': 'Rechteck, Ellipse, Linie, Pfeil, Freihandzeichnung',
    'Gotowe': 'Fertig',
    'Wstaw obraz': 'Bild einfügen',
    'Wytnij': 'Ausschneiden',
    'Kopiuj': 'Kopieren',
    'Wklej': 'Einfügen',
    'Zmiany zablokowane': 'Änderungen nicht erlaubt',
    'Zmień znak wodny…': 'Wasserzeichen ändern…',
    'Nie udało się zmienić strony {n}.\n\n{error}': 'Seite {n} konnte nicht geändert werden.\n\n{error}',
    'Odrzucić zmiany wprowadzone w tym oknie?': 'Möchten Sie die in diesem Fenster vorgenommenen Änderungen verwerfen?',
    'Odrzuć': 'Verwerfen',
    'Wróć do edycji': 'Weiter bearbeiten',
    'Tej strony nie da się zmieniać.': 'Diese Seite kann nicht geändert werden.',
    'Właściciel pliku „{name}” nie pozwala go zmieniać.': 'Der Besitzer der Datei „{name}“ erlaubt keine Änderungen.',
    'Nie udało się wstawić pliku „{name}”.': 'Die Datei „{name}“ konnte nicht eingefügt werden.',
    'Zmień tekst': 'Text ändern',
    'Wprowadzanie zmian…': 'Änderungen werden übernommen…',
    'Zaznacz': 'Auswählen',
    'Zaznaczanie i przesuwanie (Esc)': 'Auswählen und verschieben (Esc)',
    'Dopisz tekst': 'Text hinzufügen',
    'Wstaw obraz albo stronę innego pliku': 'Bild oder Seite einer anderen Datei einfügen',
    'Znak wodny na wybranych stronach': 'Wasserzeichen auf ausgewählten Seiten',
    'Nowy podpis…': 'Neue Unterschrift…',
    # props.py
    'Kształt': 'Form',
    'Gradient': 'Farbverlauf',
    'Grupa': 'Gruppe',
    'Zamień obraz…': 'Bild ersetzen…',
    'Przytnij': 'Zuschneiden',
    'Edytuj węzły': 'Punkte bearbeiten',
    'Otwórz grupę': 'Gruppe öffnen',
    'Przywróć oryginał': 'Original wiederherstellen',
    'Przesuwaj węzły. Dwuklik na linii dodaje węzeł, Del usuwa zaznaczony, Esc kończy.': 'Verschieben Sie die Punkte. Doppelklick auf die Linie fügt einen Punkt hinzu, Entf löscht den ausgewählten, Esc beendet.',
    'Przesuń krawędzie ramki. Esc kończy. Odcięta część zostaje w pliku.': 'Verschieben Sie die Kanten des Rahmens. Esc beendet. Der abgeschnittene Teil bleibt in der Datei.',
    # window.py
    'Zmienione strony: {n}': 'Geänderte Seiten: {n}',
    'Treści tej strony nie da się zmieniać.': 'Der Inhalt dieser Seite kann nicht geändert werden.',
    'Tego obiektu nie da się tak zmienić.': 'Dieses Objekt kann so nicht geändert werden.',
    'Odczytywanie strony…': 'Seite wird gelesen…',
    'Usuń ze wszystkich stron': 'Von allen Seiten löschen',
    'Treść': 'Inhalt',
    'Zmień tak samo na wszystkich stronach': 'Auf allen Seiten genauso ändern',
    # props.py
    'Znaki, których nie ma w czcionkach tej strony: {chars}. Zapisuje je czcionka {font}.': 'Zeichen, die in den Schriftarten dieser Seite fehlen: {chars}. Sie werden mit der Schriftart {font} geschrieben.',
    'Znaki, których nie da się zapisać: {chars}': 'Zeichen, die nicht geschrieben werden können: {chars}',
    'Kliknij tekst, obraz, kształt albo grupę na stronie – można je przesuwać, zmieniać i usuwać.\n\nDwuklik – zmiana wpisu, węzły kształtu, przycinanie obrazu, wnętrze grupy.': 'Klicken Sie auf einen Text, ein Bild, eine Form oder eine Gruppe auf der Seite, um das Objekt zu verschieben, zu ändern oder zu löschen.\n\nDoppelklick – Ändern des Textes, Punkte der Form, Zuschneiden des Bildes, Inhalt der Gruppe.',
    # window.py
    'W tym wierszu nie da się zmienić wpisu. Można go przesunąć, usunąć albo zmienić jego wygląd.': 'Der Wortlaut dieser Zeile kann nicht geändert werden. Sie können die Zeile verschieben, löschen oder ihr Aussehen ändern.',
    'Zmieniaj tekst, obrazy i rysunki, które są już na stronie': 'Text, Bilder und Zeichnungen ändern, die bereits auf der Seite sind',
    # main_window.py
    'Zapisz i podpisz cyfrowo': 'Speichern und digital signieren',
    '{stem}_podpisany.pdf': '{stem}_signiert.pdf',
    'Wcześniejszy podpis cyfrowy nie przeszedł do zapisanego pliku.': 'Die frühere digitale Signatur wurde nicht in die gespeicherte Datei übernommen.',
    'Zapisz i podpisz': 'Speichern und signieren',
    'Zapisano i podpisano „{name}”': 'Gespeichert und signiert: „{name}“',
    'Zapisywanie i podpisywanie…': 'Wird gespeichert und signiert…',
    # note_props.py
    'Zakreślenie': 'Hervorhebung',
    'Przekreślenie': 'Durchstreichung',
    'Notatka': 'Notiz',
    'Pole tekstowe': 'Textfeld',
    'Pole wyboru': 'Kontrollkästchen',
    'Lista': 'Liste',
    'Przycisk': 'Schaltfläche',
    'Pole podpisu cyfrowego': 'Feld für digitale Signatur',
    'Zakreśl': 'Hervorheben',
    'Podkreśl': 'Unterstreichen',
    'Przekreśl': 'Durchstreichen',
    'Strona': 'Seite',
    'może być pusty': 'kann leer bleiben',
    'Autor': 'Autor',
    'Wyczyść pole': 'Feld leeren',
    'Ten odnośnik wykonuje inną czynność (np. otwiera plik). Można go usunąć albo zmienić jego cel.': 'Dieser Link führt eine andere Aktion aus (z. B. Öffnen einer Datei). Sie können ihn löschen oder sein Ziel ändern.',
    'Podpis cyfrowy wstawia „Zapisz i podpisz…” w oknie programu.': 'Eine digitale Signatur fügen Sie mit „Speichern und signieren…“ im Programmfenster ein.',
    'Prowadzi do': 'Führt zu',
    'adres@przyklad.pl': 'adresse@beispiel.de',
    'Adres WWW': 'Webadresse',
    'E-mail': 'E-Mail',
    'Strony, do której prowadzi ten odnośnik, nie ma w nowym dokumencie – nie zostanie zapisany.': 'Die Seite, zu der dieser Link führt, ist nicht im neuen Dokument enthalten – der Link wird nicht gespeichert.',
    'Przycisków formularza program nie uruchamia.': 'Das Programm führt Formularschaltflächen nicht aus.',
    'To nie jest poprawny adres.': 'Dies ist keine gültige Adresse.',
    'To pole jest tylko do odczytu.': 'Dieses Feld ist schreibgeschützt.',
    'Tego pola nie da się tu wypełnić.': 'Dieses Feld kann hier nicht ausgefüllt werden.',
    'Najwięcej znaków: {n}': 'Maximale Zeichenanzahl: {n}',
    'Ten komentarz jest zablokowany przed zmianami.': 'Dieser Kommentar ist gegen Änderungen gesperrt.',
    'Ten komentarz można tylko usunąć.': 'Dieser Kommentar kann nur gelöscht werden.',
    # window.py
    'Odnośnik': 'Link',
    'Odnośniki na stronie': 'Links auf der Seite',
    'Komentarz': 'Kommentar',
    'Zakreślenia i notatki': 'Hervorhebungen und Notizen',
    'Formularz': 'Formular',
    'Wypełnij pola formularza': 'Formularfelder ausfüllen',
    'Narysuj ramkę w miejscu, które ma prowadzić do strony WWW, adresu e-mail albo innej strony.\n\nRamki pokazują odnośniki, które już tu są.': 'Ziehen Sie einen Rahmen um die Stelle auf, die zu einer Webseite, einer E-Mail-Adresse oder einer anderen Seite führen soll.\n\nDie Rahmen zeigen die bereits vorhandenen Links.',
    'Podaj, dokąd prowadzi odnośnik – bez tego ramka zniknie.': 'Geben Sie an, wohin der Link führt – sonst verschwindet der Rahmen.',
    'Na tej stronie nie ma pól do wypełnienia.': 'Auf dieser Seite gibt es keine auszufüllenden Felder.',
    'Kliknij miejsce na stronie.': 'Klicken Sie auf eine Stelle der Seite.',
    'Przeciągnij po tekście strony albo kliknij dwukrotnie słowo.': 'Ziehen Sie über den Text der Seite oder doppelklicken Sie auf ein Wort.',
    'Kliknij pole i wpisz tekst albo wybierz. Tab – następne pole, spacja – zaznacz.': 'Klicken Sie auf ein Feld und geben Sie Text ein oder wählen Sie aus. Tab – nächstes Feld, Leertaste – ankreuzen.',
    'Ten formularz wylicza część pól skryptem. Program skryptów nie uruchamia – sprawdź te pola.': 'Dieses Formular berechnet einen Teil der Felder mit einem Skript. Das Programm führt keine Skripts aus – prüfen Sie diese Felder.',
    # dialog.py
    'Nie ma dostępu do klucza prywatnego tego certyfikatu. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i spróbuj ponownie.': 'Kein Zugriff auf den privaten Schlüssel dieses Zertifikats. Stecken Sie die Karte ein oder melden Sie sich im Programm des Zertifikatanbieters an und versuchen Sie es erneut.',
    'Kod PIN jest błędny albo karta jest zablokowana.': 'Die PIN ist falsch oder die Karte ist gesperrt.',
    'Tego certyfikatu nie ma już w Windows. Odśwież listę i wybierz go ponownie.': 'Dieses Zertifikat ist in Windows nicht mehr vorhanden. Aktualisieren Sie die Liste und wählen Sie es erneut aus.',
    'Kontrola gotowego podpisu nie powiodła się – plik nie został zapisany.': 'Die Prüfung der fertigen Signatur ist fehlgeschlagen – die Datei wurde nicht gespeichert.',
    'Nie udało się pobrać znacznika czasu – plik nie został zapisany. Sprawdź adres serwera i połączenie z internetem albo podpisz bez znacznika czasu.': 'Der Zeitstempel konnte nicht abgerufen werden – die Datei wurde nicht gespeichert. Prüfen Sie die Serveradresse und die Internetverbindung oder signieren Sie ohne Zeitstempel.',
    'Tego pliku PDF nie da się podpisać.': 'Diese PDF-Datei kann nicht signiert werden.',
    'Autor zamknął ten plik podpisem, który nie pozwala dodać tu kolejnego.': 'Der Autor hat diese Datei mit einer Signatur abgeschlossen, die hier keine weitere zulässt.',
    'W zapisanym pliku nie ma wybranego pola podpisu.': 'Die gespeicherte Datei enthält das ausgewählte Signaturfeld nicht.',
    'Windows nie złożył podpisu (kod {code}).': 'Windows hat die Signatur nicht erstellt (Code {code}).',
    '{issuer} · ważny do {date}': '{issuer} · gültig bis {date}',
    'Podpis pokazuje, kto podpisał plik i czy ktoś go potem zmienił.': 'Die Signatur zeigt, wer die Datei signiert hat und ob sie danach geändert wurde.',
    'Certyfikat': 'Zertifikat',
    'Odśwież': 'Aktualisieren',
    'Nie ma tu żadnego certyfikatu z kluczem prywatnym. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i kliknij „{button}”.': 'Hier ist kein Zertifikat mit privatem Schlüssel vorhanden. Stecken Sie die Karte ein oder melden Sie sich im Programm des Zertifikatanbieters an und klicken Sie auf „{button}“.',
    'np. Zatwierdzam treść': 'z. B. Ich genehmige den Inhalt',
    'Dodaj znacznik czasu z serwera': 'Zeitstempel von einem Server hinzufügen',
    'Adres serwera': 'Serveradresse',
    'Adres serwera podaje dostawca certyfikatu. Wychodzi do niego tylko skrót podpisu, bez dokumentu.': 'Die Serveradresse erhalten Sie vom Zertifikatanbieter. An den Server wird nur der Hashwert der Signatur gesendet, nicht das Dokument.',
    'Zapisz i podpisz…': 'Speichern und signieren…',
    'Stracił ważność {date} · {issuer}': 'Abgelaufen am {date} · {issuer}',
    'Ważny dopiero od {date} · {issuer}': 'Erst gültig ab {date} · {issuer}',
    'Nie służy do podpisywania dokumentów · {issuer}': 'Nicht zum Signieren von Dokumenten bestimmt · {issuer}',
    'Podpisano cyfrowo': 'Digital signiert',
    'W polu „{name}” na stronie {page}': 'Im Feld „{name}“ auf Seite {page}',
    'Prawy dolny róg': 'Ecke unten rechts',
    'Lewy dolny róg': 'Ecke unten links',
    'Prawy górny róg': 'Ecke oben rechts',
    'Lewy górny róg': 'Ecke oben links',
    'Widoczny znak': 'Sichtbares Zeichen',
    'Powód (opcjonalnie)': 'Grund (optional)',
    'Bez znaku': 'Ohne Zeichen',
    'Na pierwszej stronie': 'Auf der ersten Seite',
    'Na ostatniej stronie': 'Auf der letzten Seite',
    # update_ui.py
    'Adres skopiowany': 'Adresse kopiert',
    'Nie udało się otworzyć programu „{name}”.': 'Das Programm „{name}“ konnte nicht geöffnet werden.',
    'Nie znaleziono programu pocztowego': 'Kein E-Mail-Programm gefunden',
    'Kopiuj adres e-mail': 'E-Mail-Adresse kopieren',
    # props.py
    'Zmieniaj cały akapit': 'Ganzen Absatz ändern',
    'Tekst zawija się i przechodzi do następnych wierszy akapitu': 'Der Text wird umbrochen und in den nächsten Zeilen des Absatzes fortgesetzt',
}

PLURALS: dict = {
    # main_window.py:1099  |  pl: Dodaj {n} plik / Dodaj {n} pliki / Dodaj {n} plików  |  form: 2
    'Dodaj {n} plik': ('{n} Datei hinzufügen', '{n} Dateien hinzufügen'),
    # main_window.py:1114, main_window.py:1539, widgets.py:412  |  pl: {n} strona / {n} strony / {n} stron  |  form: 2
    '{n} strona': ('{n} Seite', '{n} Seiten'),
    # main_window.py:1116  |  pl: Dodano {n} plik ({pages}) / Dodano {n} pliki ({pages}) / Dodano {n} plików ({pages})  |  form: 2
    'Dodano {n} plik ({pages})': ('{n} Datei hinzugefügt ({pages})', '{n} Dateien hinzugefügt ({pages})'),
    # main_window.py:1119  |  pl: Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} pliki ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} plików ({pages}) – wybierz strony w panelu „{panel}”  |  form: 2
    'Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}”': ('{n} Datei hinzugefügt ({pages}) – wählen Sie Seiten im Bereich „{panel}“ aus', '{n} Dateien hinzugefügt ({pages}) – wählen Sie Seiten im Bereich „{panel}“ aus'),
    # main_window.py:1126  |  pl: Dodano {n} stronę / Dodano {n} strony / Dodano {n} stron  |  form: 2
    'Dodano {n} stronę': ('{n} Seite hinzugefügt', '{n} Seiten hinzugefügt'),
    # main_window.py:1292  |  pl: Usunięto „{name}” i {n} stronę z dokumentu / Usunięto „{name}” i {n} strony z dokumentu / Usunięto „{name}” i {n} stron z dokumentu  |  form: 2
    'Usunięto „{name}” i {n} stronę z dokumentu': ('„{name}“ und {n} Seite aus dem Dokument entfernt', '„{name}“ und {n} Seiten aus dem Dokument entfernt'),
    # main_window.py:1309  |  pl: Dodano {n} stronę z „{name}” / Dodano {n} strony z „{name}” / Dodano {n} stron z „{name}”  |  form: 2
    'Dodano {n} stronę z „{name}”': ('{n} Seite aus „{name}“ hinzugefügt', '{n} Seiten aus „{name}“ hinzugefügt'),
    # main_window.py:1329, main_window.py:1401  |  pl: Dodaj {n} stronę / Dodaj {n} strony / Dodaj {n} stron  |  form: 2
    'Dodaj {n} stronę': ('{n} Seite hinzufügen', '{n} Seiten hinzufügen'),
    # main_window.py: nazwa kroku w historii cofania („Cofnij: …”)
    ('krok cofania', 'Dodaj {n} stronę'): ('{n} Seite hinzufügen', '{n} Seiten hinzufügen'),
    # main_window.py:1403  |  pl: Dodano {n} stronę do dokumentu / Dodano {n} strony do dokumentu / Dodano {n} stron do dokumentu  |  form: 2
    'Dodano {n} stronę do dokumentu': ('{n} Seite zum Dokument hinzugefügt', '{n} Seiten zum Dokument hinzugefügt'),
    # main_window.py:1447  |  pl: Usuń {n} stronę / Usuń {n} strony / Usuń {n} stron  |  form: 2
    'Usuń {n} stronę': ('{n} Seite löschen', '{n} Seiten löschen'),
    # main_window.py:1449  |  pl: Usunięto {n} stronę / Usunięto {n} strony / Usunięto {n} stron  |  form: 2
    'Usunięto {n} stronę': ('{n} Seite gelöscht', '{n} Seiten gelöscht'),
    # main_window.py:1542  |  pl: ✂ {n} część / ✂ {n} części / ✂ {n} części  |  form: 2
    '✂ {n} część': ('✂ {n} Teil', '✂ {n} Teile'),
    # main_window.py:1545  |  pl: Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”)  |  form: 2
    'Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”)': ('Trennstellen: {cuts} – das Dokument kann in {n} Teil gespeichert werden ({split} → „{mode}“)', 'Trennstellen: {cuts} – das Dokument kann in {n} Teilen gespeichert werden ({split} → „{mode}“)'),
    # main_window.py:1587, main_window.py:1599  |  pl: zaznaczono {n} / zaznaczono {n} / zaznaczono {n}  |  form: 2
    'zaznaczono {n}': ('{n} ausgewählt', '{n} ausgewählt'),
    # main_window.py:1596, split_dialog.py:323  |  pl: {n} plik / {n} pliki / {n} plików  |  form: 2
    '{n} plik': ('{n} Datei', '{n} Dateien'),
    # main_window.py:1597  |  pl: {n} strona w dokumencie / {n} strony w dokumencie / {n} stron w dokumencie  |  form: 2
    '{n} strona w dokumencie': ('{n} Seite im Dokument', '{n} Seiten im Dokument'),
    # main_window.py:1814  |  pl: Zapisano „{name}” · {n} strona / Zapisano „{name}” · {n} strony / Zapisano „{name}” · {n} stron  |  form: 2
    'Zapisano „{name}” · {n} strona': ('„{name}“ gespeichert · {n} Seite', '„{name}“ gespeichert · {n} Seiten'),
    # main_window.py:1864  |  pl: … i {n} inny / … i {n} inne / … i {n} innych  |  form: 2
    '… i {n} inny': ('… und {n} weitere', '… und {n} weitere'),
    # main_window.py:1865  |  pl: W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go? / W folderze istnieją już {n} pliki o tych nazwach:\n\n{names}\n\nZastąpić je? / W folderze istnieje już {n} plików o tych nazwach:\n\n{names}\n\nZastąpić je?  |  form: 2
    'W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go?': ('Im Ordner ist bereits {n} Datei mit diesem Namen vorhanden:\n\n{names}\n\nMöchten Sie sie ersetzen?', 'Im Ordner sind bereits {n} Dateien mit diesen Namen vorhanden:\n\n{names}\n\nMöchten Sie sie ersetzen?'),
    # main_window.py:1886  |  pl: Zapisano {n} plik w „{folder}” / Zapisano {n} pliki w „{folder}” / Zapisano {n} plików w „{folder}”  |  form: 2
    'Zapisano {n} plik w „{folder}”': ('{n} Datei in „{folder}“ gespeichert', '{n} Dateien in „{folder}“ gespeichert'),
    # main_window.py:1890  |  pl: Podzielono na {n} plik: {folder} / Podzielono na {n} pliki: {folder} / Podzielono na {n} plików: {folder}  |  form: 2
    'Podzielono na {n} plik: {folder}': ('In {n} Datei geteilt: {folder}', 'In {n} Dateien geteilt: {folder}'),
    # split_dialog.py:85  |  pl: Nowy dokument  ({n} strona) / Nowy dokument  ({n} strony) / Nowy dokument  ({n} stron)  |  form: 2
    'Nowy dokument  ({n} strona)': ('Neues Dokument  ({n} Seite)', 'Neues Dokument  ({n} Seiten)'),
    # split_dialog.py:88  |  pl: {name}  ({n} strona) / {name}  ({n} strony) / {name}  ({n} stron)  |  form: 2
    '{name}  ({n} strona)': ('{name}  ({n} Seite)', '{name}  ({n} Seiten)'),
    # split_dialog.py:268  |  pl:  str. /  str. /  str.  |  form: 2
    ('przyrostek liczby', ' str.'): (' Seite', ' Seiten'),
    # split_dialog.py:269  |  pl:  część /  części /  części  |  form: 2
    ('przyrostek liczby', ' część'): (' Teil', ' Teile'),
    # split_dialog.py:322  |  pl: {n} cięcie / {n} cięcia / {n} cięć  |  form: 2
    '{n} cięcie': ('{n} Trennstelle', '{n} Trennstellen'),
    # split_dialog.py:328  |  pl: {n} strona → jeden plik / {n} strony → jeden plik / {n} stron → jeden plik  |  form: 2
    '{n} strona → jeden plik': ('{n} Seite → eine Datei', '{n} Seiten → eine Datei'),
    # split_dialog.py:368  |  pl: Nie da się podzielić {n} strony na {parts} części. / Nie da się podzielić {n} stron na {parts} części. / Nie da się podzielić {n} stron na {parts} części.  |  form: 2
    'Nie da się podzielić {n} strony na {parts} części.': ('{n} Seite kann nicht in {parts} Teile aufgeteilt werden.', '{n} Seiten können nicht in {parts} Teile aufgeteilt werden.'),
    # split_dialog.py:420  |  pl: … i {n} więcej / … i {n} więcej / … i {n} więcej  |  form: 2
    ('lista plików', '… i {n} więcej'): ('… und {n} weitere', '… und {n} weitere'),
    # split_dialog.py:423  |  pl: Powstanie {n} plik w folderze {folder} / Powstaną {n} pliki w folderze {folder} / Powstanie {n} plików w folderze {folder}  |  form: 2
    'Powstanie {n} plik w folderze {folder}': ('{n} Datei wird im Ordner {folder} erstellt', '{n} Dateien werden im Ordner {folder} erstellt'),
    # widgets.py:288  |  pl: {done} z {n} strony / {done} z {n} stron / {done} z {n} stron  |  form: 2
    '{done} z {n} strony': ('{done} von {n} Seite', '{done} von {n} Seiten'),
    # outputs.py
    'Wysłano do drukarki „{name}” · {n} strona': ('An den Drucker „{name}“ gesendet · {n} Seite', 'An den Drucker „{name}“ gesendet · {n} Seiten'),
    # print_dialog.py
    '{n} kartka': ('{n} Blatt', '{n} Blatt'),
    # main_window.py
    'Zmień {n} stronę': ('{n} Seite ändern', '{n} Seiten ändern'),


}
