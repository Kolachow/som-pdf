"""English – tłumaczenie interfejsu SoM PDF.

US spelling, sentence-style capitalization, “…” quotes, typographic apostrophes (’).
"""

MESSAGES: dict = {
    # app.py:42  |  QMessageBox.critical(None, tr("Błąd"),
    'Błąd': 'Error',
    # app.py:43  |  tr("Wystąpił nieoczekiwany błąd:\n\n{error}\n\n"
    'Wystąpił nieoczekiwany błąd:\n\n{error}\n\nSzczegóły zapisano w pliku:\n{path}': 'An unexpected error occurred:\n\n{error}\n\nDetails were saved to:\n{path}',
    # app.py:221, splash.py:224  |  screen.step(0.2, tr("Uruchamianie…"), cap=0.28)
    'Uruchamianie…': 'Starting…',
    # app.py:237  |  screen.step(0.3, tr("Wczytywanie silnika PDF…"), cap=0.62)
    'Wczytywanie silnika PDF…': 'Loading PDF engine…',
    # app.py:241  |  screen.step(0.66, tr("Przygotowywanie okna…"), cap=0.9)
    'Przygotowywanie okna…': 'Preparing window…',
    # app.py:250  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    'Otwieranie plików…': 'Opening files…',
    # app.py:250, splash.py:248  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    ('ładowanie', 'Gotowe'): 'Ready',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w prawo': 'rotated right',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót o 180°': 'rotated 180°',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w lewo': 'rotated left',
    # main_window.py:38  |  return ";;".join((tr("PDF i obrazy ({patterns})", patterns=OPEN_PATTERNS),
    'PDF i obrazy ({patterns})': 'PDF files and images ({patterns})',
    # main_window.py:39  |  tr("Dokumenty PDF ({patterns})", patterns="*.pdf"),
    'Dokumenty PDF ({patterns})': 'PDF documents ({patterns})',
    # main_window.py:40  |  tr("Wszystkie pliki ({patterns})", patterns="*.*")))
    'Wszystkie pliki ({patterns})': 'All files ({patterns})',
    # main_window.py:195, splash.py:223  |  self._rt(lambda: t2.setText(tr("Łączenie i dzielenie plików PDF")))
    'Łączenie i dzielenie plików PDF': 'Split or merge PDF files',
    # main_window.py:202, main_window.py:973, widgets.py:690, widgets.py:589  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki': 'Add files',
    # main_window.py:202  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki PDF lub obrazy (Ctrl+O)': 'Add PDF files or images (Ctrl+O)',
    # main_window.py:215  |  self.btn_help = self._tool("keyboard", N_("Skróty klawiszowe (F1)"))
    'Skróty klawiszowe (F1)': 'Keyboard shortcuts (F1)',
    # main_window.py:216  |  self.btn_panel = self._tool("panel-right", N_("Pokaż / ukryj podgląd"), checkable=True)
    'Pokaż / ukryj podgląd': 'Show / hide preview',
    # main_window.py:224, main_window.py:408, main_window.py:1550  |  self.btn_split = self._button(N_("Podziel…"), "scissors", kind="soft",
    'Podziel…': 'Split…',
    # main_window.py:225  |  tip=N_("Podziel na osobne pliki (Ctrl+Shift+S)"))
    'Podziel na osobne pliki (Ctrl+Shift+S)': 'Split into separate files (Ctrl+Shift+S)',
    # main_window.py:226  |  self.btn_save = self._button(N_("Zapisz PDF"), "file-down", kind="primary",
    'Zapisz PDF': 'Save PDF',
    # main_window.py:227  |  tip=N_("Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)"))
    'Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)': 'Save the new document as a single PDF file (Ctrl+S)',
    # main_window.py:295, main_window.py:1122, widgets.py:689  |  self._rt(lambda: title.setText(tr("Pliki")))
    'Pliki': 'Files',
    # main_window.py:300  |  self.btn_add_small = self._tool("plus", N_("Dodaj pliki (Ctrl+O)"))
    'Dodaj pliki (Ctrl+O)': 'Add files (Ctrl+O)',
    # main_window.py:322  |  tr("Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.")))
    'Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.': 'No files added yet.\nDrag them onto the window or click +.',
    # main_window.py:338  |  self._rt(lambda: lab.setText(tr("STRONY PLIKU")))
    'STRONY PLIKU': 'FILE PAGES',
    # main_window.py:357  |  self._rt(lambda: self.range_edit.setPlaceholderText(tr("Zaznacz strony, np. 1-3, 7")))
    'Zaznacz strony, np. 1-3, 7': 'Select pages, e.g. 1-3, 7',
    # main_window.py:359  |  tr("Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu")))
    'Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu': 'Type the page numbers to select; press Enter to add them to the document',
    # main_window.py:371  |  tip=N_("Dodaj zaznaczone strony na koniec dokumentu (Enter)"))
    'Dodaj zaznaczone strony na koniec dokumentu (Enter)': 'Add the selected pages to the end of the document (Enter)',
    # main_window.py:374  |  self.btn_add_all = self._button(lambda: tr("Wszystkie", ctx="strony pliku"), "files",
    ('strony pliku', 'Wszystkie'): 'Add all',
    # main_window.py:375  |  tip=N_("Dodaj wszystkie strony tego pliku"))
    'Dodaj wszystkie strony tego pliku': 'Add all pages of this file',
    # main_window.py:389  |  self._rt(lambda: self.auto_add.setText(tr("Dodawaj od razu wszystkie strony")))
    'Dodawaj od razu wszystkie strony': 'Add all pages automatically',
    # main_window.py:391  |  tr("Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\n"
    'Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\nWyłącz, jeśli chcesz wybierać pojedyncze strony.': 'When you add a file, all its pages go straight to the end of the new document.\nTurn this off if you want to pick individual pages.',
    # main_window.py:402  |  self._rt(lambda: title.setText(tr("Nowy dokument")))
    'Nowy dokument': 'New document',
    # main_window.py:407  |  tr("Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach",
    'Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach': 'The document has cuts – use “{split}” → “{mode}” to save it in parts',
    # main_window.py:408, main_window.py:1550, split_dialog.py:144  |  split=tr("Podziel…"), mode=tr("W miejscach cięć"))))
    'W miejscach cięć': 'At cuts',
    # main_window.py:421  |  self._rt(lambda: self.thumb_slider.setToolTip(tr("Rozmiar miniatur (Ctrl + kółko myszy)")))
    'Rozmiar miniatur (Ctrl + kółko myszy)': 'Thumbnail size (Ctrl + mouse wheel)',
    # main_window.py:435  |  self.tb_rot_l = self._tool("rotate-ccw", N_("Obróć w lewo (Shift+R)"))
    'Obróć w lewo (Shift+R)': 'Rotate left (Shift+R)',
    # main_window.py:436  |  self.tb_rot_r = self._tool("rotate-cw", N_("Obróć w prawo (R)"))
    'Obróć w prawo (R)': 'Rotate right (R)',
    # main_window.py:437  |  self.tb_dup = self._tool("copy", N_("Duplikuj (Ctrl+D)"))
    'Duplikuj (Ctrl+D)': 'Duplicate (Ctrl+D)',
    # main_window.py:438  |  self.tb_cut = self._tool("scissors", N_("Cięcie za stroną – miejsce podziału (K)"))
    'Cięcie za stroną – miejsce podziału (K)': 'Cut after page – split point (K)',
    # main_window.py:439  |  self.tb_reverse = self._tool("arrow-right-left", N_("Odwróć kolejność (zaznaczonych albo wszystkich)"))
    'Odwróć kolejność (zaznaczonych albo wszystkich)': 'Reverse order (selected or all pages)',
    # main_window.py:440  |  self.tb_sort = self._tool("layers", N_("Uporządkuj według plików i numerów stron"))
    'Uporządkuj według plików i numerów stron': 'Sort by file and page number',
    # main_window.py:441  |  self.tb_delete = self._tool("trash-2", N_("Usuń zaznaczone strony (Del)"))
    'Usuń zaznaczone strony (Del)': 'Delete selected pages (Del)',
    # main_window.py:442  |  self.tb_clear = self._tool("eraser", N_("Wyczyść cały dokument"))
    'Wyczyść cały dokument': 'Clear the whole document',
    # main_window.py:475  |  tr("Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  "
    'Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  prawy przycisk – więcej opcji': 'Drag to reorder  ·  double-click to enlarge  ·  right-click for more options',
    # main_window.py:489, widgets.py:706  |  self._rt(lambda: title.setText(tr("Podgląd")))
    'Podgląd': 'Preview',
    # main_window.py:559  |  tip = tr("Język interfejsu")
    'Język interfejsu': 'Interface language',
    # main_window.py:564  |  b.setAccessibleName(tr("Język interfejsu: {name}", name=i18n.LANGUAGES.get(lang, lang)))
    'Język interfejsu: {name}': 'Interface language: {name}',
    # main_window.py:577  |  self.toast.show_message(self.theme, tr("Język zmienisz po zakończeniu bieżącej operacji."), "info")
    'Język zmienisz po zakończeniu bieżącej operacji.': 'You can change the language once the current operation is finished.',
    # main_window.py:584  |  self.toast.show_message(self.theme, tr("Język: {name}", name=i18n.LANGUAGES.get(lang, lang)), "info")
    'Język: {name}': 'Language: {name}',
    # main_window.py:647, main_window.py:1710  |  self.a_open = self._action(N_("Dodaj pliki…"), self.open_files, QKeySequence.Open)
    'Dodaj pliki…': 'Add files…',
    # main_window.py:648  |  self.a_save = self._action(N_("Zapisz jako PDF…"), self.save_document, QKeySequence.Save)
    'Zapisz jako PDF…': 'Save as PDF…',
    # main_window.py:649  |  self.a_split = self._action(N_("Podziel na pliki…"), self.split_document, "Ctrl+Shift+S")
    'Podziel na pliki…': 'Split into files…',
    # main_window.py:650, widgets.py:727, widgets.py:732  |  self.a_help = self._action(N_("Skróty klawiszowe"), self.show_shortcuts, "F1")
    'Skróty klawiszowe': 'Keyboard shortcuts',
    # main_window.py:653, main_window.py:664, main_window.py:1728, main_window.py:1709  |  self.a_select_all = self._action(N_("Zaznacz wszystkie"), self.select_all_comp, QKeySequence.SelectAll,
    'Zaznacz wszystkie': 'Select all',
    # main_window.py:655, main_window.py:1707  |  self.a_delete = self._action(N_("Usuń"), self.delete_selected, [QKeySequence.Delete, "Backspace"], g, wc)
    'Usuń': 'Delete',
    # main_window.py:656, main_window.py:1697  |  self.a_rot_r = self._action(N_("Obróć w prawo"), lambda: self.rotate_selected(90), "R", g, wc)
    'Obróć w prawo': 'Rotate right',
    # main_window.py:657, main_window.py:1698  |  self.a_rot_l = self._action(N_("Obróć w lewo"), lambda: self.rotate_selected(-90), "Shift+R", g, wc)
    'Obróć w lewo': 'Rotate left',
    # main_window.py:658, main_window.py:1699  |  self.a_dup = self._action(N_("Duplikuj"), self.duplicate_selected, "Ctrl+D", g, wc)
    'Duplikuj': 'Duplicate',
    # main_window.py:659, main_window.py:1472, main_window.py:1700  |  self.a_cut = self._action(N_("Cięcie za stroną"), self.toggle_cut, "K", g, wc)
    # en: glossary – cięcie = “cut” (split mark after a page); Podziel = “Split”; część = “part”
    'Cięcie za stroną': 'Cut after page',
    # main_window.py:660  |  self.a_left = self._action(N_("Przesuń w lewo"), lambda: self.move_selected(-1), "Ctrl+Left", g, wc)
    'Przesuń w lewo': 'Move left',
    # main_window.py:661  |  self.a_right = self._action(N_("Przesuń w prawo"), lambda: self.move_selected(1), "Ctrl+Right", g, wc)
    'Przesuń w prawo': 'Move right',
    # main_window.py:662, main_window.py:1702  |  self.a_home = self._action(N_("Przenieś na początek"), lambda: self.move_selected_to(0), "Ctrl+Home", g, wc)
    'Przenieś na początek': 'Move to start',
    # main_window.py:663, main_window.py:1703  |  self.a_end = self._action(N_("Przenieś na koniec"), lambda: self.move_selected_to(None), "Ctrl+End", g, wc)
    'Przenieś na koniec': 'Move to end',
    # main_window.py:666, widgets.py:388  |  self.a_remove_file = self._action(N_("Usuń plik z listy"), self._remove_current_file, QKeySequence.Delete,
    'Usuń plik z listy': 'Remove file from list',
    # main_window.py:704, main_window.py:1435  |  self.a_undo = self.ws.undo.createUndoAction(self, tr("Cofnij"))
    'Cofnij': 'Undo',
    # main_window.py:706  |  self.a_redo = self.ws.undo.createRedoAction(self, tr("Ponów"))
    'Ponów': 'Redo',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    # en: {action} = undo-step name, first letter lower-cased by the code → “Undo rotate pages (Ctrl+Z)”
    'Cofnij: {action} (Ctrl+Z)': 'Undo {action} (Ctrl+Z)',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    'Cofnij (Ctrl+Z)': 'Undo (Ctrl+Z)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów: {action} (Ctrl+Y)': 'Redo {action} (Ctrl+Y)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów (Ctrl+Y)': 'Redo (Ctrl+Y)',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw jasny': 'Switch to light theme',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw ciemny': 'Switch to dark theme',
    # main_window.py:845  |  self.toast.show_message(self.theme, tr("Za mało miejsca na panel podglądu – użyj dużego "
    'Za mało miejsca na panel podglądu – użyj dużego podglądu (Spacja).': 'Not enough room for the preview panel – use the large preview (Space).',
    # main_window.py:919  |  box.setText(tr("Nowy dokument nie został zapisany."))
    'Nowy dokument nie został zapisany.': 'The new document hasn’t been saved.',
    # main_window.py:920  |  box.setInformativeText(tr("Czy zapisać go przed zamknięciem programu?"))
    'Czy zapisać go przed zamknięciem programu?': 'Save it before closing?',
    # main_window.py:921  |  save = box.addButton(tr("Zapisz…"), QMessageBox.AcceptRole)
    'Zapisz…': 'Save…',
    # main_window.py:922  |  discard = box.addButton(tr("Zamknij bez zapisu"), QMessageBox.DestructiveRole)
    'Zamknij bez zapisu': 'Don’t save',
    # main_window.py:923, main_window.py:1871, split_dialog.py:205, widgets.py:220  |  box.addButton(tr("Anuluj"), QMessageBox.RejectRole)
    'Anuluj': 'Cancel',
    # main_window.py:981  |  msg = tr("Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:", name=name)
    'Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:': 'The password for “{name}” is incorrect. Please try again.\n\nPassword:',
    # main_window.py:983  |  msg = tr("Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:", name=name)
    'Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:': 'The file “{name}” is password-protected.\n\nPassword:',
    # main_window.py:985  |  text, ok = QInputDialog.getText(self, tr("Plik zabezpieczony"), msg, QLineEdit.Password)
    'Plik zabezpieczony': 'Password-protected file',
    # main_window.py:1008  |  self.toast.show_message(self.theme, tr("W podanym folderze nie ma plików PDF ani zdjęć."), "info")
    'W podanym folderze nie ma plików PDF ani zdjęć.': 'This folder contains no PDF files or images.',
    # main_window.py:1015  |  errors: list[str] = [tr("Folder „{folder}” nie zawiera plików PDF ani zdjęć.", folder=d)
    'Folder „{folder}” nie zawiera plików PDF ani zdjęć.': 'The folder “{folder}” contains no PDF files or images.',
    # main_window.py:1029, main_window.py:1039  |  self.overlay.start(tr("Wczytywanie plików…"), "", cancellable=False)
    'Wczytywanie plików…': 'Loading files…',
    # main_window.py:1035  |  detail = tr("{i} z {n}: {name}", i=i + 1, n=len(paths), name=os.path.basename(path))
    '{i} z {n}: {name}': '{i} of {n}: {name}',
    # main_window.py:1067  |  errors.append(tr("„{name}”: {error}", name=os.path.basename(path), error=exc))
    '„{name}”: {error}': '“{name}”: {error}',
    # main_window.py:1099  |  label = Lazy.n(n, "Dodaj {n} plik", "Dodaj {n} pliki", "Dodaj {n} plików") if n else Lazy("Dodaj strony")
    'Dodaj strony': 'Add pages',
    # main_window.py:1109  |  QMessageBox.warning(self, APP_NAME, tr("Nie wszystkie pliki udało się dodać:\n\n{errors}",
    'Nie wszystkie pliki udało się dodać:\n\n{errors}': 'Some files couldn’t be added:\n\n{errors}',
    # main_window.py:1128  |  self.toast.show_message(self.theme, tr("Ten plik jest już na liście."), "info")
    'Ten plik jest już na liście.': 'This file is already in the list.',
    # main_window.py:1130  |  self.toast.show_message(self.theme, tr("Pominięto plik zabezpieczony hasłem."), "info")
    'Pominięto plik zabezpieczony hasłem.': 'Skipped a password-protected file.',
    # main_window.py:1167  |  raise PdfError(tr("Nie udało się przetworzyć obrazu „{name}”.", name=name))
    'Nie udało się przetworzyć „{name}”.': 'Couldn’t process “{name}”.',
    # main_window.py:1169, pdfcore.py:296  |  raise PdfError(tr("Nie udało się otworzyć obrazu „{name}” – plik jest uszkodzony "
    'Nie udało się otworzyć „{name}” – plik jest uszkodzony lub ma nieobsługiwany format.': 'Couldn’t open “{name}” – the file is corrupted or in an unsupported format.',
    # main_window.py:1224  |  self.src_hint.setText(tr("Tu pojawią się strony wybranego pliku.") if n == 0
    'Tu pojawią się strony wybranego pliku.': 'Pages of the selected file appear here.',
    # main_window.py:1225  |  else tr("Wybierz plik z listy, aby zobaczyć jego strony."))
    'Wybierz plik z listy, aby zobaczyć jego strony.': 'Select a file in the list to see its pages.',
    # main_window.py:1232, main_window.py:592  |  src.name = tr("{name} (poprzednia wersja)", name=src.name)
    '{name} (poprzednia wersja)': '{name} (previous version)',
    # main_window.py:1290  |  self.ws.apply(Lazy("Usuń plik {name}", name=src.name), items=items, order=order)
    'Usuń plik {name}': 'Remove file {name}',
    # main_window.py:1296  |  msg = tr("Usunięto „{name}”", name=src.name)
    'Usunięto „{name}”': 'Removed “{name}”',
    # main_window.py:1306  |  self.ws.apply(Lazy("Dodaj strony z {name}", name=src.name), items=list(self.ws.items) + pages, select=[])
    'Dodaj strony z {name}': 'Add pages from {name}',
    # main_window.py:1330  |  short, tiny = tr("Dodaj ({n})", n=n), str(n)
    'Dodaj ({n})': 'Add ({n})',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    'Dodaj zaznaczone': 'Add selected',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    ('przycisk', 'Dodaj'): 'Add',
    # main_window.py:1455  |  self.ws.apply(Lazy("Obróć strony"), items=pdfcore.rotate_items(self.ws.items, uids, delta), select=uids)
    'Obróć strony': 'Rotate pages',
    # main_window.py:1462  |  self.ws.apply(Lazy("Duplikuj strony"), items=items, select=copies)
    'Duplikuj strony': 'Duplicate pages',
    # main_window.py:1470  |  self.toast.show_message(self.theme, tr("Za ostatnią stroną nie trzeba wstawiać cięcia."), "info")
    'Za ostatnią stroną nie trzeba wstawiać cięcia.': 'No cut is needed after the last page.',
    # main_window.py:1475  |  self.ws.apply(Lazy("Usuń cięcia"), items=pdfcore.clear_cuts(self.ws.items))
    'Usuń cięcia': 'Remove cuts',
    # main_window.py:1481  |  self.ws.apply(Lazy("Przesuń strony"), items=pdfcore.step_items(self.ws.items, uids, delta), select=uids)
    'Przesuń strony': 'Move pages',
    # main_window.py:1488  |  self.ws.apply(Lazy("Przenieś strony"), items=pdfcore.move_items(self.ws.items, uids, t), select=uids)
    'Przenieś strony': 'Move pages',
    # main_window.py:1493  |  self.ws.apply(Lazy("Zmień kolejność"), items=pdfcore.move_items(self.ws.items, uids, index), select=uids)
    'Zmień kolejność': 'Reorder pages',
    # main_window.py:1500  |  self.ws.apply(Lazy("Odwróć kolejność zaznaczonych"), items=pdfcore.reverse_items(self.ws.items, uids),
    'Odwróć kolejność zaznaczonych': 'Reverse order of selected pages',
    # main_window.py:1503  |  self.ws.apply(Lazy("Odwróć kolejność"), items=pdfcore.reverse_items(self.ws.items))
    'Odwróć kolejność': 'Reverse order',
    # main_window.py:1508  |  self.ws.apply(Lazy("Uporządkuj według plików"), items=pdfcore.sort_by_source(self.ws.items, self.ws.order))
    'Uporządkuj według plików': 'Sort by file',
    # main_window.py:1514  |  self.ws.apply(Lazy("Wyczyść dokument"), items=[], select=[])
    'Wyczyść dokument': 'Clear document',
    # main_window.py:1515  |  self._undo_toast(tr("Usunięto wszystkie strony ({n})", n=n))
    'Usunięto wszystkie strony ({n})': 'Deleted all pages ({n})',
    # main_window.py:1612  |  detail = tr("{name}, s. {page}", name=src.name, page=it.page + 1)
    '{name}, s. {page}': '{name}, p. {page}',
    # main_window.py:1621, main_window.py:1615  |  label = tr("Strona {n} z {count}", n=row + 1, count=src.page_count)
    'Strona {n} z {count}': 'Page {n} of {count}',
    # main_window.py:1705  |  add(tr("Zapisz zaznaczone jako PDF…"), self.save_selected, "file-down")
    'Zapisz zaznaczone jako PDF…': 'Save selected as PDF…',
    # main_window.py:1713  |  add(tr("Usuń wszystkie cięcia"), self.clear_cuts, "eraser")
    'Usuń wszystkie cięcia': 'Remove all cuts',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu ({n})': 'Add to document ({n})',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu': 'Add to document',
    # main_window.py:1725, main_window.py:1694  |  self._menu_add(m, tr("Duży podgląd"), lambda: self._open_large_preview("src", row), "eye", "Space",
    'Duży podgląd': 'Large preview',
    # main_window.py:1729, main_window.py:1742, widgets.py:588  |  self._menu_add(m, tr("Dodaj wszystkie strony"), lambda: self.add_all_pages(self.src_model.sid), "files")
    'Dodaj wszystkie strony': 'Add all pages',
    # main_window.py:1743  |  self._menu_add(m, tr("Podziel ten plik…"), lambda: self.split_document(source=sid), "scissors")
    'Podziel ten plik…': 'Split this file…',
    # main_window.py:1745, main_window.py:1816  |  self._menu_add(m, tr("Pokaż w folderze"), lambda: self._reveal(src.path), reveal_icon)
    'Pokaż w folderze': 'Show in folder',
    # main_window.py:1747  |  self._menu_add(m, tr("Usuń z listy"), lambda: self.remove_source(sid), "x", "Delete")
    'Usuń z listy': 'Remove from list',
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    '{stem}_nowy.pdf': '{stem}_new.pdf',
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    'dokument.pdf': 'document.pdf',
    # main_window.py:1759  |  return tr("połączony.pdf")
    'połączony.pdf': 'merged.pdf',
    # main_window.py:1765  |  QMessageBox.warning(self, APP_NAME, tr("Plik „{name}” jest bardzo duży i pozostaje otwarty jako "
    'Plik „{name}” jest bardzo duży i pozostaje otwarty jako źródło – nie można go nadpisać. Wybierz inną nazwę.': 'The file “{name}” is very large and stays open as a source – it can’t be overwritten. Choose a different name.',
    # main_window.py:1788  |  self.toast.show_message(self.theme, tr("Dokument jest pusty – najpierw dodaj strony."), "warn")
    'Dokument jest pusty – najpierw dodaj strony.': 'The document is empty – add some pages first.',
    # main_window.py:1791  |  path, _ = QFileDialog.getSaveFileName(self, tr("Zapisz jako PDF"),
    'Zapisz jako PDF': 'Save as PDF',
    # main_window.py:1793  |  tr("Dokument PDF ({patterns})", patterns="*.pdf"))
    'Dokument PDF ({patterns})': 'PDF document ({patterns})',
    # main_window.py:1818  |  self._set_status(lambda: tr("Zapisano: {path}", path=path))
    'Zapisano: {path}': 'Saved: {path}',
    # main_window.py:1822  |  self._run_job(tr("Zapisywanie dokumentu…"), job, done)
    'Zapisywanie dokumentu…': 'Saving document…',
    # main_window.py:1834  |  self.toast.show_message(self.theme, tr("Najpierw dodaj plik PDF do podzielenia."), "warn")
    'Najpierw dodaj plik PDF do podzielenia.': 'Add a PDF file to split first.',
    # main_window.py:1870  |  yes = box.addButton(tr("Zastąp"), QMessageBox.AcceptRole)
    'Zastąp': 'Replace',
    # main_window.py:1888  |  self.toast.show_message(self.theme, msg, "ok", tr("Otwórz folder"), lambda: self._open_folder(plan.folder),
    'Otwórz folder': 'Open folder',
    # main_window.py:1893  |  self._run_job(tr("Dzielenie na pliki…"), job, done)
    'Dzielenie na pliki…': 'Splitting into files…',
    # main_window.py:1914  |  self.toast.show_message(self.theme, tr("Anulowano."), "info")
    'Anulowano.': 'Canceled.',
    # main_window.py:1932  |  bridge.failed.emit(tr("Nieoczekiwany błąd: {error}", error=exc))
    'Nieoczekiwany błąd: {error}': 'Unexpected error: {error}',
    # main_window.py:1939  |  self.overlay.set_detail(Lazy("Przerywanie…"))
    'Przerywanie…': 'Canceling…',
    # models.py:188  |  parts = [tr("Strona {n} · {file}, s. {page}", n=index.row() + 1, file=name, page=it.page + 1)]
    'Strona {n} · {file}, s. {page}': 'Page {n} · {file}, p. {page}',
    # models.py:192  |  parts.append(tr("cięcie za stroną"))
    'cięcie za stroną': 'cut after this page',
    # models.py:195, models.py:255, models.py:252  |  return tr("Strona {n}", n=index.row() + 1)
    'Strona {n}': 'Page {n}',
    # models.py:248  |  head = tr("Strona {n} · jest już w nowym dokumencie", n=p + 1)
    'Strona {n} · jest już w nowym dokumencie': 'Page {n} · already in the new document',
    # models.py:250  |  head = tr("Strona {n} · w nowym dokumencie {count}×", n=p + 1, count=n)
    'Strona {n} · w nowym dokumencie {count}×': 'Page {n} · {count}× in the new document',
    # models.py:253  |  return "\n".join((head, tr("Przeciągnij do dokumentu albo naciśnij Enter")))
    'Przeciągnij do dokumentu albo naciśnij Enter': 'Drag to the document or press Enter',
    # pdfcore.py:260  |  raise PdfError(tr("„{path}” jest folderem.", path=path))
    '„{path}” jest folderem.': '“{path}” is a folder.',
    # pdfcore.py:262  |  raise PdfError(tr("Nie znaleziono pliku „{path}”.", path=path))
    'Nie znaleziono pliku „{path}”.': 'Couldn’t find the file “{path}”.',
    # pdfcore.py:264  |  raise PdfError(tr("„{name}” nie jest plikiem PDF ani obrazem.", name=name))
    '„{name}” nie jest plikiem PDF ani obrazem.': '“{name}” isn’t a PDF file or an image.',
    # pdfcore.py:271  |  raise PdfError(tr("Plik „{name}” jest pusty (0 B).", name=name))
    'Plik „{name}” jest pusty (0 B).': 'The file “{name}” is empty (0 B).',
    # pdfcore.py:291  |  raise PdfError(tr("Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?",
    'Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?': 'Can’t access the file “{name}”. Is it open in another program?',
    # pdfcore.py:298  |  raise PdfError(tr("Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.",
    'Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.': 'Couldn’t open “{name}”: the file is corrupted or not a PDF.',
    # pdfcore.py:309  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.': '“{name}” has a .pdf extension but is a corrupted image.',
    # pdfcore.py:312  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.': '“{name}” has a .pdf extension but isn’t a PDF document.',
    # pdfcore.py:321  |  raise PasswordCancelled(tr("Pominięto zabezpieczony plik „{name}”.", name=name))
    'Pominięto zabezpieczony plik „{name}”.': 'Skipped the password-protected file “{name}”.',
    # pdfcore.py:330  |  raise PdfError(tr("Plik „{name}” nie zawiera żadnych stron.", name=name))
    'Plik „{name}” nie zawiera żadnych stron.': 'The file “{name}” has no pages.',
    # pdfcore.py:516  |  raise RangeError(tr("Zakres „{part}” wykracza poza strony 1–{n}.", part=part.strip(), n=n))
    'Zakres „{part}” wykracza poza strony 1–{n}.': 'The range “{part}” goes beyond pages 1–{n}.',
    # pdfcore.py:522  |  raise RangeError(tr("Strona {page} nie istnieje (dostępne 1–{n}).", page=v, n=n))
    'Strona {page} nie istnieje (dostępne 1–{n}).': 'Page {page} doesn’t exist (available: 1–{n}).',
    # pdfcore.py:524  |  raise RangeError(tr("Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-", part=part.strip()[:30]))
    'Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-': 'Invalid range “{part}”. Example: 1-3, 5, 8-',
    # pdfcore.py:541  |  raise RangeError(tr("Wpisz zakresy stron, np. 1-3, 4-6, 7-"))
    'Wpisz zakresy stron, np. 1-3, 4-6, 7-': 'Enter page ranges, e.g. 1-3, 4-6, 7-',
    # pdfcore.py:615  |  return name or tr("dokument", ctx="domyślna nazwa pliku")
    ('domyślna nazwa pliku', 'dokument'): 'document',
    # pdfcore.py:652  |  raise RangeError(tr("Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} "
    'Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} i {to_field}.': 'The name pattern can only contain the fields {name_field}, {nr_field}, {from_field}, and {to_field}.',
    # pdfcore.py:662  |  raise RangeError(tr("Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól "
    'Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól ({name_field}, {nr_field}, {from_field}, {to_field}).': 'Invalid name pattern – check the {braces} braces and the field names ({name_field}, {nr_field}, {from_field}, {to_field}).',
    # pdfcore.py:903  |  raise PdfError(tr("Brakuje pliku źródłowego dla części stron."))
    'Brakuje pliku źródłowego dla części stron.': 'The source file for some of the pages is missing.',
    # pdfcore.py:921  |  raise PdfError(tr("Nie udało się skopiować stron z „{name}”.", name=src.name))
    'Nie udało się skopiować stron z „{name}”.': 'Couldn’t copy pages from “{name}”.',
    # pdfcore.py:973  |  return None if os.path.isabs(folder) else tr("Podaj pełną ścieżkę folderu.")
    'Podaj pełną ścieżkę folderu.': 'Enter the full folder path.',
    # pdfcore.py:979, pdfcore.py:991  |  return tr("Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.", folder=folder)
    'Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.': 'You don’t have permission to save to the folder “{folder}”. Choose a different folder.',
    # pdfcore.py:981  |  return tr("Nie można użyć folderu „{folder}”.", folder=folder)
    'Nie można użyć folderu „{folder}”.': 'Can’t use the folder “{folder}”.',
    # pdfcore.py:993  |  raise PdfError(tr("Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.",
    'Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.': 'Can’t use the folder “{folder}” – check that the path is correct.',
    # pdfcore.py:1005  |  raise PdfError(tr("Nie można zapisać „{name}” – plik jest otwarty w innym programie "
    'Nie można zapisać „{name}” – plik jest otwarty w innym programie albo brak uprawnień do folderu.': 'Can’t save “{name}” – the file is open in another program or you don’t have permission to save to the folder.',
    # pdfcore.py:1009  |  raise PdfError(tr("Nie można zapisać „{name}”: {reason}.", name=base, reason=exc.strerror or exc))
    'Nie można zapisać „{name}”: {reason}.': 'Can’t save “{name}”: {reason}.',
    # pdfcore.py:1013  |  raise PdfError(tr("Brak uprawnień do zapisu w folderze „{folder}”.", folder=folder))
    'Brak uprawnień do zapisu w folderze „{folder}”.': 'You don’t have permission to save to the folder “{folder}”.',
    # pdfcore.py:1016  |  raise PdfError(tr("Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.",
    'Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.': 'Couldn’t save “{name}”. Check that there’s enough free space on the disk.',
    # pdfcore.py:1030  |  raise PdfError(tr("Dokument nie ma żadnych stron."))
    'Dokument nie ma żadnych stron.': 'The document has no pages.',
    # pdfcore.py:1087  |  return tr("{size} B", ctx="rozmiar pliku", size=int(v))
    ('rozmiar pliku', '{size} B'): '{size} B',
    # pdfcore.py:1090  |  return tr("{size} KB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} KB'): '{size} KB',
    # pdfcore.py:1093  |  return tr("{size} MB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} MB'): '{size} MB',
    # pdfcore.py:1094  |  return tr("{size} GB", ctx="rozmiar pliku", size=_decimal(v / 1024))
    ('rozmiar pliku', '{size} GB'): '{size} GB',
    # preview.py:111  |  self._rt(lambda: self.fail_text.setText(tr("Nie udało się wyświetlić tej strony")))
    'Nie udało się wyświetlić tej strony': 'Couldn’t display this page',
    # preview.py:446  |  tr("Brak strony do podglądu.") if large else
    'Brak strony do podglądu.': 'No page to preview.',
    # preview.py:447  |  tr("Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.")))
    'Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.': 'Click a page to see it here.\nDouble-click or press Space for a large preview.',
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona (←)': 'Previous page (←)',
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona': 'Previous page',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona (→)': 'Next page (→)',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona': 'Next page',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz (−)': 'Zoom out (−)',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz': 'Zoom out',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ (+)': 'Zoom in (+)',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ': 'Zoom in',
    # preview.py:478  |  self._rt(lambda: self.btn_zoom.setToolTip(tr("Wybierz powiększenie")))
    'Wybierz powiększenie': 'Choose zoom level',
    # preview.py:482  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości (W)': 'Fit width (W)',
    # preview.py:482, preview.py:493  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości': 'Fit width',
    # preview.py:484  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    'Cała strona (0)': 'Fit page (0)',
    # preview.py:484, preview.py:496  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    ('zoom', 'Cała strona'): 'Fit page',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Duży podgląd (Spacja)': 'Large preview (Space)',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Zamknij (Esc)': 'Close (Esc)',
    # preview.py:628  |  self._rt(lambda: self.setWindowTitle(tr("Podgląd strony")))
    'Podgląd strony': 'Page preview',
    # split_dialog.py:50  |  self.setWindowTitle(tr("Podziel na pliki"))
    'Podziel na pliki': 'Split into files',
    # split_dialog.py:58  |  title = QLabel(tr("Podziel na osobne pliki PDF"))
    'Podziel na osobne pliki PDF': 'Split into separate PDF files',
    # split_dialog.py:62  |  sub = QLabel(tr("Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian."))
    'Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian.': 'Choose which pages to split and how. The original files stay unchanged.',
    # split_dialog.py:78  |  grid.addWidget(QLabel(tr("Strony z:")), row, 0)
    'Strony z:': 'Pages from:',
    # split_dialog.py:95  |  grid.addWidget(self._section(tr("SPOSÓB PODZIAŁU", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'SPOSÓB PODZIAŁU'): 'SPLIT METHOD',
    # split_dialog.py:123  |  self.ranges.setPlaceholderText(tr("np. 1-3, 4-10, 11-"))
    'np. 1-3, 4-10, 11-': 'e.g. 1-3, 4-10, 11-',
    # split_dialog.py:125  |  add("ranges", tr("Według zakresów"), self.ranges,
    'Według zakresów': 'By page ranges',
    # split_dialog.py:126  |  tr("Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca."))
    'Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca.': 'A comma separates files, “+” joins pieces into one file (e.g. 1-2+5), and “7-” means from page 7 to the end.',
    # split_dialog.py:132  |  add("every", tr("Co ile stron"), self._left(self.every, "every"))
    'Co ile stron': 'Every N pages',
    # split_dialog.py:138  |  add("equal", tr("Na równe części"), self._left(self.parts, "equal"))
    'Na równe części': 'Equal parts',
    # split_dialog.py:140  |  add("each", tr("Każda strona osobno"), None)
    'Każda strona osobno': 'Each page separately',
    # split_dialog.py:148  |  add("selected", tr("Zaznaczone strony"), self.sel_label)
    'Zaznaczone strony': 'Selected pages',
    # split_dialog.py:150  |  grid.addWidget(self._section(tr("ZAPIS", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'ZAPIS'): 'OUTPUT',
    # split_dialog.py:153  |  grid.addWidget(QLabel(tr("Folder:")), row, 0)
    'Folder:': 'Folder:',
    # split_dialog.py:158  |  self.browse = QPushButton(tr("Wybierz…"))
    'Wybierz…': 'Browse…',
    # split_dialog.py:164  |  grid.addWidget(QLabel(tr("Nazwy plików:")), row, 0)
    'Nazwy plików:': 'File names:',
    # split_dialog.py:174  |  ph = QLabel(tr("{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona",
    ('pola wzorca', '{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona'): '{name} – file name, {nr} – part number, {from} / {to} – first and last page',
    # split_dialog.py:194  |  lay.addWidget(self._section(tr("WYNIK", ctx="nagłówek sekcji")))
    ('nagłówek sekcji', 'WYNIK'): 'RESULT',
    # split_dialog.py:208  |  self.ok = QPushButton(tr("Podziel"))
    'Podziel': 'Split',
    # split_dialog.py:272  |  d = QFileDialog.getExistingDirectory(self, tr("Wybierz folder na pliki"),
    'Wybierz folder na pliki': 'Choose a folder for the files',
    # split_dialog.py:309, split_dialog.py:311  |  return tr("dokument", ctx="nazwa pliku")
    ('nazwa pliku', 'dokument'): 'document',
    # split_dialog.py:319  |  self.cuts_label.setText(tr("dostępne dla nowego dokumentu"))
    'dostępne dla nowego dokumentu': 'only available for the new document',
    # split_dialog.py:321  |  self.cuts_label.setText(tr("{cuts} → {files}", ctx="cięcia → pliki",
    ('cięcia → pliki', '{cuts} → {files}'): '{cuts} → {files}',
    # split_dialog.py:325  |  self.cuts_label.setText(tr("brak cięć – zaznacz stronę w dokumencie i naciśnij K"))
    'brak cięć – zaznacz stronę w dokumencie i naciśnij K': 'no cuts – select a page in the document and press K',
    # split_dialog.py:330  |  else tr("brak zaznaczonych stron"))
    'brak zaznaczonych stron': 'no pages selected',
    # split_dialog.py:361  |  raise RangeError(tr("Brak stron do podziału."))
    'Brak stron do podziału.': 'No pages to split.',
    # split_dialog.py:379  |  raise RangeError(tr("Nie zaznaczono stron."))
    'Nie zaznaczono stron.': 'No pages selected.',
    # split_dialog.py:388  |  self.result.setText(_span(t.muted, tr("Wpisz zakresy stron, np. 1-3, 4-6, 7- "
    'Wpisz zakresy stron, np. 1-3, 4-6, 7- albo wybierz inny sposób podziału.': 'Enter page ranges (e.g. 1-3, 4-6, 7-) or choose another split method.',
    # split_dialog.py:406  |  self.result.setText(_span(t.danger, tr("Wybierz folder, w którym zapisać pliki.")))
    'Wybierz folder, w którym zapisać pliki.': 'Choose a folder to save the files to.',
    # split_dialog.py:410  |  self.result.setText(_span(t.danger, tr("Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.")))
    'Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.': 'Enter the full folder path, e.g. C:\\Users\\…\\Documents.',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strona {pages}': 'page {pages}',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strony {pages}': 'pages {pages}',
    # widgets.py:280  |  self.title.setText(tr("Proszę czekać…") if self._title_src is None else str(self._title_src))
    'Proszę czekać…': 'Please wait…',
    # widgets.py:387  |  self._rt(lambda: self.btn_add.setToolTip(tr("Dodaj wszystkie strony do dokumentu")))
    'Dodaj wszystkie strony do dokumentu': 'Add all pages to the document',
    # widgets.py:416  |  self.pill.setToolTip(tr("Stron tego pliku w nowym dokumencie: {n}", n=self.used))
    'Stron tego pliku w nowym dokumencie: {n}': 'Pages from this file in the new document: {n}',
    # widgets.py:524  |  TITLE_NO_FILES = N_("Ułóż swój nowy dokument")
    'Ułóż swój nowy dokument': 'Build your new document',
    # widgets.py:525  |  TITLE_HAS_FILES = N_("Dokument jest pusty")
    'Dokument jest pusty': 'The document is empty',
    # widgets.py:526  |  TEXT_NO_FILES = N_("Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, "
    'Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, usuwać, łączyć w jeden plik i dzielić na części.': 'Drag PDF files or images here. You can then reorder, rotate, and delete pages, merge them into one file, or split them into parts.',
    # widgets.py:528  |  TEXT_HAS_FILES = N_("Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie "
    'Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie strony wybranego pliku.': 'Select pages in the “Files” panel and drag them here, or add all pages of the selected file at once.',
    # widgets.py:691  |  (("Ctrl+S",), N_("Zapisz nowy dokument jako PDF")),
    'Zapisz nowy dokument jako PDF': 'Save the new document as PDF',
    # widgets.py:692  |  (("Ctrl+Shift+S",), N_("Podziel na osobne pliki")),
    'Podziel na osobne pliki': 'Split into separate files',
    # widgets.py:693  |  (("Ctrl+Z", "Ctrl+Y"), N_("Cofnij / ponów")),
    'Cofnij / ponów': 'Undo / redo',
    # widgets.py:694  |  (("F1",), N_("Ta lista skrótów")),
    'Ta lista skrótów': 'This list of shortcuts',
    # widgets.py:696  |  ("pages", N_("Strony"), [
    'Strony': 'Pages',
    # widgets.py:698  |  (("Del",), N_("Usuń zaznaczone strony")),
    'Usuń zaznaczone strony': 'Delete selected pages',
    # widgets.py:699  |  (("R", "Shift+R"), N_("Obróć w prawo / w lewo")),
    'Obróć w prawo / w lewo': 'Rotate right / left',
    # widgets.py:700  |  (("Ctrl+D",), N_("Duplikuj zaznaczone")),
    'Duplikuj zaznaczone': 'Duplicate selected',
    # widgets.py:701  |  (("Ctrl+←", "Ctrl+→"), N_("Przesuń zaznaczone o jedno miejsce")),
    'Przesuń zaznaczone o jedno miejsce': 'Move selected left / right',
    # widgets.py:702  |  (("Ctrl+Home", "Ctrl+End"), N_("Przenieś zaznaczone na początek / koniec")),
    'Przenieś zaznaczone na początek / koniec': 'Move selected to start / end',
    # widgets.py:703  |  (("K",), N_("Wstaw lub usuń cięcie za stroną")),
    'Wstaw lub usuń cięcie za stroną': 'Insert or remove cut after page',
    # widgets.py:704  |  (("Enter",), N_("Dodaj strony zaznaczone w panelu „Pliki”")),
    'Dodaj strony zaznaczone w panelu „Pliki”': 'Add selected pages from “Files”',
    # widgets.py:707  |  ((N_("Spacja"),), N_("Duży podgląd strony (także dwuklik)")),
    'Duży podgląd strony (także dwuklik)': 'Large preview (also double-click)',
    # widgets.py:708  |  (("←", "→"), N_("Poprzednia / następna strona (duży podgląd)")),
    'Poprzednia / następna strona (duży podgląd)': 'Previous / next page (large preview)',
    # widgets.py:709  |  (("+", "−"), N_("Powiększ / pomniejsz (duży podgląd)")),
    'Powiększ / pomniejsz (duży podgląd)': 'Zoom in / out (large preview)',
    # widgets.py:710  |  (("0", "W"), N_("Cała strona / dopasuj do szerokości (duży podgląd)")),
    'Cała strona / dopasuj do szerokości (duży podgląd)': 'Fit page / fit width (large preview)',
    # widgets.py:711  |  (("Esc",), N_("Zamknij duży podgląd")),
    'Zamknij duży podgląd': 'Close large preview',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Ctrl + kółko myszy': 'Ctrl + mouse wheel',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Powiększenie podglądu albo rozmiar miniatur': 'Preview zoom or thumbnail size',
    # widgets.py:782  |  ok = QPushButton(tr("Zamknij"))
    'Zamknij': 'Close',
    # aktualizacje
    "Ustawienia": "Settings",
    "Aktualizację zainstalujesz po zakończeniu bieżącej operacji.": "You can install the update when the current operation is finished.",
    "Nowa wersja {version}": "New version {version}",
    "Pobieranie wersji {version}": "Downloading version {version}",
    "Sprawdzanie pobranego pliku…": "Verifying the downloaded file…",
    "Wersja {version} jest gotowa do instalacji": "Version {version} is ready to install",
    "Wersja {version} zainstaluje się przy następnym uruchomieniu": "Version {version} will be installed at the next start",
    "Nie udało się pobrać aktualizacji": "The update could not be downloaded",
    "Pobrany plik jest nieprawidłowy – został usunięty": "The downloaded file is not valid – it has been deleted",
    "Nie udało się zapisać aktualizacji na dysku": "The update could not be saved to disk",
    "Uruchamianie instalatora…": "Starting the installer…",
    "Instalacja nie została rozpoczęta": "The installation was not started",
    "Zamknij pozostałe okna SoM PDF i spróbuj ponownie": "Close the other SoM PDF windows and try again",
    "{done} z {total} MB": "{done} of {total} MB",
    "Przy każdym uruchomieniu": "At every start",
    "Raz dziennie": "Once a day",
    "Raz w tygodniu": "Once a week",
    "Raz w miesiącu": "Once a month",
    "Zainstaluj teraz": "Install now",
    "Przy następnym uruchomieniu": "At the next start",
    "Pobierz": "Download",
    "Spróbuj ponownie": "Try again",
    "Co nowego": "What’s new",
    "Sprawdzaj automatycznie, czy jest nowa wersja": "Check for new versions automatically",
    "Jak często:": "How often:",
    "Sprawdź teraz": "Check now",
    "Program łączy się z GitHub tylko po numer wersji i plik aktualizacji. Twoje pliki i dane nie są wysyłane.": "The program contacts GitHub only for the version number and the update file. Your files and data are not sent anywhere.",
    "Wersja przenośna tylko powiadamia o nowej wersji – pobierzesz ją ze strony programu.": "The portable version only notifies you about a new version – you download it from the program’s page.",
    "Wolne oprogramowanie na licencji {name}": "Free software under the {name} licence",
    "Sprawdzanie…": "Checking…",
    "Masz najnowszą wersję": "You have the latest version",
    "Brak połączenia z Internetem": "No internet connection",
    "Nie udało się sprawdzić – spróbuj później": "The check failed – try again later",
    "Aktualizacje działają w podpisanej wersji programu": "Updates work in the signed version of the program",
    "Aktualizacje": "Updates",
    "O programie": "About",
    "Kod źródłowy": "Source code",
    "Licencje składników": "Component licences",
    "Kontakt": "Contact",
    "Ostatnie sprawdzenie: {when}": "Last check: {when}",
    "Zaktualizowano do wersji {version}": "Updated to version {version}",
    "Nie udało się zainstalować aktualizacji": "The update could not be installed",
    'Szukaj języka…': 'Search for a language…',
    'Proponowane': 'Suggested',
    'Wszystkie języki': 'All languages',
    'Nie ma takiego języka.': 'There is no such language.',
    'Uwagi do plików pokażą się po wskazaniu pliku na liście.': 'Notes about files appear when you point to a file in the list.',
    'Zapisany plik nie deklaruje już zgodności z {formats}.': 'The saved file no longer claims conformance with {formats}.',
    '„{name}”: ta odmiana formatu nie jest obsługiwana.': '“{name}”: this variant of the format isn’t supported.',
    '„{name}”: plik jest zbyt duży, żeby zamienić go na PDF.': '“{name}”: the file is too large to convert to PDF.',
    '„{name}”: zamiana na PDF trwała zbyt długo i została przerwana.': '“{name}”: converting to PDF took too long and was stopped.',
    'Obraz 16-bitowy zapisano z 8 bitami na kolor.': 'The 16-bit image was saved with 8 bits per color.',
    'Dodano tylko pierwszą klatkę animacji.': 'Only the first frame of the animation was added.',
    'Obraz HDR – kolory mogą wyglądać inaczej.': 'HDR image – colors may look different.',
    'Pominięto elementy wczytywane z innych plików.': 'Elements loaded from other files were skipped.',
    'Pominięto część efektów, których program nie obsługuje.': 'Some effects the program doesn’t support were skipped.',
    'Część czcionek zastąpiono podobnymi.': 'Some fonts were replaced with similar ones.',
    'Plik zapisano bez podglądu złożonych warstw – strona może być pusta.': 'The file was saved without a preview of the merged layers – the page may be blank.',
    'Plik deklaruje zgodność z {formats}.': 'The file claims conformance with {formats}.',
    'Plik zawiera podpis cyfrowy.': 'The file contains a digital signature.',
    # main_window.py
    'Drukuj (Ctrl+P)': 'Print (Ctrl+P)',
    'Udostępnij – kliknij albo przeciągnij, aby upuścić plik w innym programie': 'Share – click, or drag to drop the file into another program',
    'Drukuj…': 'Print…',
    'Drukuj ten plik…': 'Print this file…',
    'Drukuj zaznaczone…': 'Print selected…',
    # outputs.py
    'Zapisz wydruk jako': 'Save print output as',
    'Drukowanie…': 'Printing…',
    'Kopiuj plik': 'Copy file',
    'Otwórz w innym programie…': 'Open in another program…',
    'Przygotowywanie pliku…': 'Preparing file…',
    'Program pocztowy nie przyjął załącznika. Plik jest w schowku – wklej go (Ctrl+V) do wiadomości.': 'The mail program didn’t accept the attachment. The file is on the clipboard – paste it (Ctrl+V) into your message.',
    'Właściciel pliku „{name}” nie pozwala go drukować. Aby wydrukować, podaj hasło właściciela.\n\nHasło:': 'The owner of the file “{name}” doesn’t allow printing it. To print, enter the owner password.\n\nPassword:',
    'Udostępnij w Windows…': 'Share in Windows…',
    'Wyślij e-mailem…': 'Send by email…',
    'Plik jest w schowku – wklej go (Ctrl+V) w wiadomości lub folderze.': 'The file is on the clipboard – paste it (Ctrl+V) into a message or folder.',
    'Otwieranie wiadomości w programie „{name}”…': 'Opening a message in “{name}”…',
    'To nie jest hasło właściciela pliku „{name}”.\n\nHasło:': 'This is not the owner password for the file “{name}”.\n\nPassword:',
    'Drukowanie zablokowane': 'Printing not allowed',
    'Wyślij e-mailem ({name})…': 'Send by email ({name})…',
    'Nie udało się otworzyć listy programów.': 'Couldn’t open the list of programs.',
    'Nie udało się otworzyć okna udostępniania.': 'Couldn’t open the sharing window.',
    # print_dialog.py
    'Drukuj': 'Print',
    'Szukanie drukarek…': 'Searching for printers…',
    'Drukarka:': 'Printer:',
    'Inne opcje drukarki…': 'More printer options…',
    'Układaj kompletami': 'Collate',
    'Kopie:': 'Copies:',
    'Papier:': 'Paper:',
    'Orientacja:': 'Orientation:',
    'Rozmiar:': 'Size:',
    'Strony kartki:': 'Sides:',
    'Kolor:': 'Color:',
    'Jakość:': 'Quality:',
    'Odczytywanie ustawień drukarki…': 'Reading printer settings…',
    'Ta drukarka tworzy plik z obrazami stron. Aby zachować tekst, użyj „{button}”.': 'This printer creates a file with page images. To keep the text, use “{button}”.',
    'Drukarka „{name}” zgłosiła błąd w trakcie drukowania.': 'Printer “{name}” reported an error while printing.',
    'Wszystkie ({n})': 'All ({n})',
    'Zaznaczone ({n})': 'Selected ({n})',
    'Bieżąca (nr {n})': 'Current (no. {n})',
    'Numery:': 'Pages:',
    'Układ': 'Layout',
    'Brak drukarek. Dodaj drukarkę w ustawieniach Windows.': 'No printers. Add a printer in Windows settings.',
    'Własny ({w} × {h} mm)': 'Custom ({w} × {h} mm)',
    'Nie udało się odczytać listy drukarek.': 'Couldn’t read the list of printers.',
    'Automatycznie': 'Automatic',
    'Pionowo': 'Portrait',
    'Poziomo': 'Landscape',
    'Zmniejsz zbyt duże strony': 'Shrink oversized pages',
    'Dopasuj do papieru': 'Fit to paper',
    'Rozmiar rzeczywisty (100%)': 'Actual size (100%)',
    'Jednostronnie': 'One-sided',
    'Dwustronnie, dłuższa krawędź': 'Two-sided, long edge',
    'Dwustronnie, krótsza krawędź': 'Two-sided, short edge',
    'Kolorowo': 'Color',
    'Odcienie szarości': 'Grayscale',
    'Wysoka (600 dpi)': 'High (600 dpi)',
    'Standardowa (300 dpi)': 'Standard (300 dpi)',
    '{name} (domyślna)': '{name} (default)',
    'Drukarka „{name}” jest niedostępna.': 'Printer “{name}” is unavailable.',
    'Drukarka „{name}” nie przyjęła wydruku.': 'Printer “{name}” didn’t accept the print job.',
    'Nie udało się przygotować stron do druku.': 'Couldn’t prepare the pages for printing.',
    'Drukowanie zakończyło się nieoczekiwanie. Sprawdź drukarkę i spróbuj ponownie.': 'Printing ended unexpectedly. Check the printer and try again.',
    # widgets.py
    'Drukuj nowy dokument': 'Print the new document',
    # main_window.py
    'Edytuj stronę (Ctrl+E)': 'Edit page (Ctrl+E)',
    'Edytuj stronę': 'Edit page',
    'Edytuj stronę…': 'Edit page…',
    # models.py
    'zmieniona': 'modified',
    # props.py
    'Tekst': 'Text',
    'Obraz': 'Image',
    'Prostokąt': 'Rectangle',
    'Elipsa': 'Ellipse',
    'Linia': 'Line',
    'Strzałka': 'Arrow',
    'Rysunek odręczny': 'Freehand drawing',
    'Znak wodny': 'Watermark',
    'Podpis': 'Signature',
    'Ciągła': 'Solid',
    'Kreskowana': 'Dashed',
    'Kropkowana': 'Dotted',
    'Kolor': 'Color',
    'Podaj hasło właściciela…': 'Enter owner password…',
    'Pogrubienie': 'Bold',
    'Kursywa': 'Italic',
    'Podkreślenie': 'Underline',
    'Wypełnienie': 'Fill',
    'Obrót (°)': 'Rotation (°)',
    ('kolor', 'Brak'): 'None',
    'Czcionka': 'Font',
    'Rozmiar (pt)': 'Size (pt)',
    'Odstęp wierszy': 'Line spacing',
    'Kolor linii': 'Line color',
    'Grubość (pt)': 'Thickness (pt)',
    'Rodzaj linii': 'Line style',
    'Krycie': 'Opacity',
    'Przenieś na wierzch': 'Bring to front',
    'Przenieś na spód': 'Send to back',
    'Usuń (Del)': 'Delete (Del)',
    'Do lewej': 'Align left',
    'Do środka': 'Center',
    'Do prawej': 'Align right',
    'Wyjustuj': 'Justify',
    'Właściwości': 'Properties',
    'Wybierz narzędzie na górze albo kliknij obiekt dopisany do strony.\n\nDwuklik na tekście – zmiana wpisu.': 'Choose a tool at the top or click an object added to the page.\n\nDouble-click a text to change it.',
    'Inny kolor…': 'More colors…',
    'Zaznaczone obiekty: {n}': 'Selected objects: {n}',
    'Narysuj kształt na stronie (Shift – równe boki albo kąty co 15°).': 'Draw the shape on the page (Shift – equal sides or angles in 15° steps).',
    'Kliknij na stronie, gdzie ma być tekst, albo narysuj pole o stałej szerokości.': 'Click on the page where you want the text, or drag to draw a box of fixed width.',
    'Rysuj po stronie z wciśniętym przyciskiem myszy.': 'Draw on the page while holding down the mouse button.',
    # signature.py
    'Nowy podpis': 'New signature',
    'Zapamiętaj ten podpis na tym komputerze': 'Remember this signature on this computer',
    'To obraz podpisu, a nie podpis elektroniczny z certyfikatem.': 'This is a picture of a signature, not a certificate-based electronic signature.',
    'Wstaw': 'Insert',
    'Grubość kreski': 'Pen thickness',
    'Cofnij kreskę': 'Undo stroke',
    'Wyczyść': 'Clear',
    'Imię i nazwisko': 'First and last name',
    'Wybierz obraz…': 'Choose image…',
    'Usuń jasne tło': 'Remove light background',
    'Ile tła usunąć': 'How much background to remove',
    'Wstaw podpis': 'Insert signature',
    'Usuń zapamiętany podpis': 'Delete remembered signature',
    'Narysuj': 'Draw',
    'Wpisz': 'Type',
    'Z obrazka': 'From image',
    # watermark.py
    'KOPIA': 'COPY',
    'WZÓR': 'SAMPLE',
    'POUFNE': 'CONFIDENTIAL',
    'PROJEKT': 'DRAFT',
    'DO AKCEPTACJI': 'FOR APPROVAL',
    'Wielkość': 'Size',
    'Nad treścią': 'Above content',
    'Pod treścią': 'Behind content',
    'Tylko ta strona': 'This page only',
    'np. 1-3, 7': 'e.g. 1-3, 7',
    'Usuń znak wodny': 'Remove watermark',
    'Może to być plik graficzny albo pierwsza strona pliku PDF.': 'It can be an image file or the first page of a PDF file.',
    'Kąt (°)': 'Angle (°)',
    'Położenie': 'Position',
    'Twórca czcionki „{name}” nie pozwala dołączać jej do plików PDF. Wybierz inną.': 'The maker of the font “{name}” doesn’t allow embedding it in PDF files. Choose another one.',
    'Pominięte strony, których nie można zmieniać: {pages}': 'Skipped pages that can’t be changed: {pages}',
    # window.py
    'Właściciel pliku „{name}” nie pozwala go zmieniać. Aby zmieniać strony, podaj hasło właściciela.\n\nHasło:': 'The owner of the file “{name}” doesn’t allow changing it. To change its pages, enter the owner password.\n\nPassword:',
    'Edycja strony': 'Page editing',
    'Figura': 'Shape',
    'Prostokąt, elipsa, linia, strzałka, rysunek odręczny': 'Rectangle, ellipse, line, arrow, freehand drawing',
    'Gotowe': 'Done',
    'Wstaw obraz': 'Insert image',
    'Wytnij': 'Cut',
    'Kopiuj': 'Copy',
    'Wklej': 'Paste',
    'Zmiany zablokowane': 'Changes not allowed',
    'Zmień znak wodny…': 'Change watermark…',
    'Nie udało się zmienić strony {n}.\n\n{error}': 'Couldn’t change page {n}.\n\n{error}',
    'Odrzucić zmiany wprowadzone w tym oknie?': 'Discard the changes made in this window?',
    'Odrzuć': 'Discard',
    'Wróć do edycji': 'Back to editing',
    'Tej strony nie da się zmieniać.': 'This page can’t be changed.',
    'Właściciel pliku „{name}” nie pozwala go zmieniać.': 'The owner of the file “{name}” doesn’t allow changing it.',
    'Nie udało się wstawić pliku „{name}”.': 'Couldn’t insert the file “{name}”.',
    'Zmień tekst': 'Change text',
    'Wprowadzanie zmian…': 'Applying changes…',
    'Zaznacz': 'Select',
    'Zaznaczanie i przesuwanie (Esc)': 'Select and move (Esc)',
    'Dopisz tekst': 'Add text',
    'Wstaw obraz albo stronę innego pliku': 'Insert an image or a page of another file',
    'Znak wodny na wybranych stronach': 'Watermark on chosen pages',
    'Nowy podpis…': 'New signature…',
    # props.py
    'Kształt': 'Shape',
    'Gradient': 'Gradient',
    'Grupa': 'Group',
    'Zamień obraz…': 'Replace image…',
    'Przytnij': 'Crop',
    'Edytuj węzły': 'Edit points',
    'Otwórz grupę': 'Open group',
    'Przywróć oryginał': 'Restore original',
    'Przesuwaj węzły. Dwuklik na linii dodaje węzeł, Del usuwa zaznaczony, Esc kończy.': 'Move the points. Double-click the line to add a point, press Del to delete the selected one, Esc to finish.',
    'Przesuń krawędzie ramki. Esc kończy. Odcięta część zostaje w pliku.': 'Move the edges of the frame. Press Esc to finish. The cropped part stays in the file.',
    # window.py
    'Zmienione strony: {n}': 'Changed pages: {n}',
    'Treści tej strony nie da się zmieniać.': 'The content of this page can’t be changed.',
    'Tego obiektu nie da się tak zmienić.': 'This object can’t be changed in this way.',
    'Odczytywanie strony…': 'Reading page…',
    'Usuń ze wszystkich stron': 'Delete from all pages',
    'Treść': 'Content',
    'Zmień tak samo na wszystkich stronach': 'Make the same change on all pages',
    # props.py
    'Znaki, których nie ma w czcionkach tej strony: {chars}. Zapisuje je czcionka {font}.': 'Characters not found in the fonts of this page: {chars}. They are written in the font {font}.',
    'Znaki, których nie da się zapisać: {chars}': 'Characters that can’t be written: {chars}',
    'Kliknij tekst, obraz, kształt albo grupę na stronie – można je przesuwać, zmieniać i usuwać.\n\nDwuklik – zmiana wpisu, węzły kształtu, przycinanie obrazu, wnętrze grupy.': 'Click text, an image, shape or group on the page to move, change or delete it.\n\nDouble-click to change the words, edit the points of a shape, crop an image or open a group.',
    # window.py
    'W tym wierszu nie da się zmienić wpisu. Można go przesunąć, usunąć albo zmienić jego wygląd.': 'The words in this line can’t be changed. You can move the line, delete it or change its appearance.',
    'Zmieniaj tekst, obrazy i rysunki, które są już na stronie': 'Change the text, images and drawings already on the page',
    # main_window.py
    'Zapisz i podpisz cyfrowo': 'Save and sign digitally',
    '{stem}_podpisany.pdf': '{stem}_signed.pdf',
    'Wcześniejszy podpis cyfrowy nie przeszedł do zapisanego pliku.': 'The earlier digital signature wasn’t carried over to the saved file.',
    'Zapisz i podpisz': 'Save and sign',
    'Zapisano i podpisano „{name}”': 'Saved and signed “{name}”',
    'Zapisywanie i podpisywanie…': 'Saving and signing…',
    # note_props.py
    'Zakreślenie': 'Highlight',
    'Przekreślenie': 'Strikethrough',
    'Notatka': 'Note',
    'Pole tekstowe': 'Text field',
    'Pole wyboru': 'Check box',
    'Lista': 'List',
    'Przycisk': 'Button',
    'Pole podpisu cyfrowego': 'Digital signature field',
    'Zakreśl': 'Highlight',
    'Podkreśl': 'Underline',
    'Przekreśl': 'Strike through',
    'Strona': 'Page',
    'może być pusty': 'may be empty',
    'Autor': 'Author',
    'Wyczyść pole': 'Clear field',
    'Ten odnośnik wykonuje inną czynność (np. otwiera plik). Można go usunąć albo zmienić jego cel.': 'This link performs another action (e.g. opens a file). You can delete it or change its target.',
    'Podpis cyfrowy wstawia „Zapisz i podpisz…” w oknie programu.': 'To insert a digital signature, use “Save and sign…” in the program window.',
    'Prowadzi do': 'Leads to',
    'adres@przyklad.pl': 'address@example.com',
    'Adres WWW': 'Web address',
    'E-mail': 'Email',
    'Strony, do której prowadzi ten odnośnik, nie ma w nowym dokumencie – nie zostanie zapisany.': 'The page this link leads to isn’t in the new document – the link won’t be saved.',
    'Przycisków formularza program nie uruchamia.': 'The program doesn’t run form buttons.',
    'To nie jest poprawny adres.': 'This isn’t a valid address.',
    'To pole jest tylko do odczytu.': 'This field is read-only.',
    'Tego pola nie da się tu wypełnić.': 'This field can’t be filled in here.',
    'Najwięcej znaków: {n}': 'Maximum characters: {n}',
    'Ten komentarz jest zablokowany przed zmianami.': 'This comment is locked against changes.',
    'Ten komentarz można tylko usunąć.': 'This comment can only be deleted.',
    # window.py
    'Odnośnik': 'Link',
    'Odnośniki na stronie': 'Links on the page',
    'Komentarz': 'Comment',
    'Zakreślenia i notatki': 'Highlights and notes',
    'Formularz': 'Form',
    'Wypełnij pola formularza': 'Fill in the form fields',
    'Narysuj ramkę w miejscu, które ma prowadzić do strony WWW, adresu e-mail albo innej strony.\n\nRamki pokazują odnośniki, które już tu są.': 'Draw a frame on the place that should lead to a web page, an email address or another page.\n\nThe frames show the links that are already here.',
    'Podaj, dokąd prowadzi odnośnik – bez tego ramka zniknie.': 'Enter where the link leads – otherwise the frame will disappear.',
    'Na tej stronie nie ma pól do wypełnienia.': 'There are no fields to fill in on this page.',
    'Kliknij miejsce na stronie.': 'Click a place on the page.',
    'Przeciągnij po tekście strony albo kliknij dwukrotnie słowo.': 'Drag over the text of the page or double-click a word.',
    'Kliknij pole i wpisz tekst albo wybierz. Tab – następne pole, spacja – zaznacz.': 'Click a field and type text or choose an option. Tab – next field, Space – check.',
    'Ten formularz wylicza część pól skryptem. Program skryptów nie uruchamia – sprawdź te pola.': 'This form calculates some of its fields with a script. The program doesn’t run scripts – check those fields.',
    # dialog.py
    'Nie ma dostępu do klucza prywatnego tego certyfikatu. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i spróbuj ponownie.': 'No access to the private key of this certificate. Insert the card or sign in to the certificate provider’s program and try again.',
    'Kod PIN jest błędny albo karta jest zablokowana.': 'The PIN is wrong or the card is blocked.',
    'Tego certyfikatu nie ma już w Windows. Odśwież listę i wybierz go ponownie.': 'This certificate is no longer in Windows. Refresh the list and select it again.',
    'Kontrola gotowego podpisu nie powiodła się – plik nie został zapisany.': 'The check of the finished signature failed – the file wasn’t saved.',
    'Nie udało się pobrać znacznika czasu – plik nie został zapisany. Sprawdź adres serwera i połączenie z internetem albo podpisz bez znacznika czasu.': 'Couldn’t get the time stamp – the file wasn’t saved. Check the server address and the internet connection, or sign without a time stamp.',
    'Tego pliku PDF nie da się podpisać.': 'This PDF file can’t be signed.',
    'Autor zamknął ten plik podpisem, który nie pozwala dodać tu kolejnego.': 'The author locked this file with a signature that doesn’t allow another one to be added here.',
    'W zapisanym pliku nie ma wybranego pola podpisu.': 'The saved file doesn’t contain the selected signature field.',
    'Windows nie złożył podpisu (kod {code}).': 'Windows didn’t create the signature (code {code}).',
    '{issuer} · ważny do {date}': '{issuer} · valid until {date}',
    'Podpis pokazuje, kto podpisał plik i czy ktoś go potem zmienił.': 'The signature shows who signed the file and whether anyone changed it afterwards.',
    'Certyfikat': 'Certificate',
    'Odśwież': 'Refresh',
    'Nie ma tu żadnego certyfikatu z kluczem prywatnym. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i kliknij „{button}”.': 'There is no certificate with a private key here. Insert the card or sign in to the certificate provider’s program and click “{button}”.',
    'np. Zatwierdzam treść': 'e.g. I approve the content',
    'Dodaj znacznik czasu z serwera': 'Add a time stamp from a server',
    'Adres serwera': 'Server address',
    'Adres serwera podaje dostawca certyfikatu. Wychodzi do niego tylko skrót podpisu, bez dokumentu.': 'The certificate provider gives you the server address. Only the digest of the signature is sent to it, without the document.',
    'Zapisz i podpisz…': 'Save and sign…',
    'Stracił ważność {date} · {issuer}': 'Expired on {date} · {issuer}',
    'Ważny dopiero od {date} · {issuer}': 'Valid only from {date} · {issuer}',
    'Nie służy do podpisywania dokumentów · {issuer}': 'Not meant for signing documents · {issuer}',
    'Podpisano cyfrowo': 'Digitally signed',
    'W polu „{name}” na stronie {page}': 'In the field “{name}” on page {page}',
    'Prawy dolny róg': 'Bottom right corner',
    'Lewy dolny róg': 'Bottom left corner',
    'Prawy górny róg': 'Top right corner',
    'Lewy górny róg': 'Top left corner',
    'Widoczny znak': 'Visible mark',
    'Powód (opcjonalnie)': 'Reason (optional)',
    'Bez znaku': 'No mark',
    'Na pierwszej stronie': 'On the first page',
    'Na ostatniej stronie': 'On the last page',
    # update_ui.py
    'Adres skopiowany': 'Address copied',
    'Nie udało się otworzyć programu „{name}”.': 'Couldn’t open the program “{name}”.',
    'Nie znaleziono programu pocztowego': 'No mail program found',
    'Kopiuj adres e-mail': 'Copy email address',
    # props.py
    'Zmieniaj cały akapit': 'Change the whole paragraph',
    'Tekst zawija się i przechodzi do następnych wierszy akapitu': 'The text wraps and continues on the next lines of the paragraph',
}

PLURALS: dict = {
    # main_window.py:1099  |  pl: Dodaj {n} plik / Dodaj {n} pliki / Dodaj {n} plików  |  form: 2
    'Dodaj {n} plik': ('Add {n} file', 'Add {n} files'),
    # main_window.py:1114, main_window.py:1539, widgets.py:412  |  pl: {n} strona / {n} strony / {n} stron  |  form: 2
    '{n} strona': ('{n} page', '{n} pages'),
    # main_window.py:1116  |  pl: Dodano {n} plik ({pages}) / Dodano {n} pliki ({pages}) / Dodano {n} plików ({pages})  |  form: 2
    'Dodano {n} plik ({pages})': ('Added {n} file ({pages})', 'Added {n} files ({pages})'),
    # main_window.py:1119  |  pl: Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} pliki ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} plików ({pages}) – wybierz strony w panelu „{panel}”  |  form: 2
    'Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}”': ('Added {n} file ({pages}) – select pages in the “{panel}” panel', 'Added {n} files ({pages}) – select pages in the “{panel}” panel'),
    # main_window.py:1126  |  pl: Dodano {n} stronę / Dodano {n} strony / Dodano {n} stron  |  form: 2
    'Dodano {n} stronę': ('Added {n} page', 'Added {n} pages'),
    # main_window.py:1292  |  pl: Usunięto „{name}” i {n} stronę z dokumentu / Usunięto „{name}” i {n} strony z dokumentu / Usunięto „{name}” i {n} stron z dokumentu  |  form: 2
    'Usunięto „{name}” i {n} stronę z dokumentu': ('Removed “{name}” and {n} page from the document', 'Removed “{name}” and {n} pages from the document'),
    # main_window.py:1309  |  pl: Dodano {n} stronę z „{name}” / Dodano {n} strony z „{name}” / Dodano {n} stron z „{name}”  |  form: 2
    'Dodano {n} stronę z „{name}”': ('Added {n} page from “{name}”', 'Added {n} pages from “{name}”'),
    # main_window.py:1329, main_window.py:1401  |  pl: Dodaj {n} stronę / Dodaj {n} strony / Dodaj {n} stron  |  form: 2
    'Dodaj {n} stronę': ('Add {n} page', 'Add {n} pages'),
    # main_window.py: nazwa kroku w historii cofania („Cofnij: …”)
    ('krok cofania', 'Dodaj {n} stronę'): ('Add {n} page', 'Add {n} pages'),
    # main_window.py:1403  |  pl: Dodano {n} stronę do dokumentu / Dodano {n} strony do dokumentu / Dodano {n} stron do dokumentu  |  form: 2
    'Dodano {n} stronę do dokumentu': ('Added {n} page to the document', 'Added {n} pages to the document'),
    # main_window.py:1447  |  pl: Usuń {n} stronę / Usuń {n} strony / Usuń {n} stron  |  form: 2
    'Usuń {n} stronę': ('Delete {n} page', 'Delete {n} pages'),
    # main_window.py:1449  |  pl: Usunięto {n} stronę / Usunięto {n} strony / Usunięto {n} stron  |  form: 2
    'Usunięto {n} stronę': ('Deleted {n} page', 'Deleted {n} pages'),
    # main_window.py:1542  |  pl: ✂ {n} część / ✂ {n} części / ✂ {n} części  |  form: 2
    '✂ {n} część': ('✂ {n} part', '✂ {n} parts'),
    # main_window.py:1545  |  pl: Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”)  |  form: 2
    'Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”)': ('Cuts: {cuts} – the document can be saved in {n} part ({split} → “{mode}”)', 'Cuts: {cuts} – the document can be saved in {n} parts ({split} → “{mode}”)'),
    # main_window.py:1587, main_window.py:1599  |  pl: zaznaczono {n} / zaznaczono {n} / zaznaczono {n}  |  form: 2
    'zaznaczono {n}': ('{n} selected', '{n} selected'),
    # main_window.py:1596, split_dialog.py:323  |  pl: {n} plik / {n} pliki / {n} plików  |  form: 2
    '{n} plik': ('{n} file', '{n} files'),
    # main_window.py:1597  |  pl: {n} strona w dokumencie / {n} strony w dokumencie / {n} stron w dokumencie  |  form: 2
    '{n} strona w dokumencie': ('{n} page in document', '{n} pages in document'),
    # main_window.py:1814  |  pl: Zapisano „{name}” · {n} strona / Zapisano „{name}” · {n} strony / Zapisano „{name}” · {n} stron  |  form: 2
    'Zapisano „{name}” · {n} strona': ('Saved “{name}” · {n} page', 'Saved “{name}” · {n} pages'),
    # main_window.py:1864  |  pl: … i {n} inny / … i {n} inne / … i {n} innych  |  form: 2
    '… i {n} inny': ('… and {n} more', '… and {n} more'),
    # main_window.py:1865  |  pl: W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go? / W folderze istnieją już {n} pliki o tych nazwach:\n\n{names}\n\nZastąpić je? / W folderze istnieje już {n} plików o tych nazwach:\n\n{names}\n\nZastąpić je?  |  form: 2
    # en: singular form intentionally without {n} (“A file with this name…”)
    'W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go?': ('A file with this name already exists in the folder:\n\n{names}\n\nReplace it?', '{n} files with these names already exist in the folder:\n\n{names}\n\nReplace them?'),
    # main_window.py:1886  |  pl: Zapisano {n} plik w „{folder}” / Zapisano {n} pliki w „{folder}” / Zapisano {n} plików w „{folder}”  |  form: 2
    'Zapisano {n} plik w „{folder}”': ('Saved {n} file to “{folder}”', 'Saved {n} files to “{folder}”'),
    # main_window.py:1890  |  pl: Podzielono na {n} plik: {folder} / Podzielono na {n} pliki: {folder} / Podzielono na {n} plików: {folder}  |  form: 2
    'Podzielono na {n} plik: {folder}': ('Split into {n} file: {folder}', 'Split into {n} files: {folder}'),
    # split_dialog.py:85  |  pl: Nowy dokument  ({n} strona) / Nowy dokument  ({n} strony) / Nowy dokument  ({n} stron)  |  form: 2
    'Nowy dokument  ({n} strona)': ('New document  ({n} page)', 'New document  ({n} pages)'),
    # split_dialog.py:88  |  pl: {name}  ({n} strona) / {name}  ({n} strony) / {name}  ({n} stron)  |  form: 2
    '{name}  ({n} strona)': ('{name}  ({n} page)', '{name}  ({n} pages)'),
    # split_dialog.py:268  |  pl:  str. /  str. /  str.  |  form: 2
    ('przyrostek liczby', ' str.'): (' page', ' pages'),
    # split_dialog.py:269  |  pl:  część /  części /  części  |  form: 2
    ('przyrostek liczby', ' część'): (' part', ' parts'),
    # split_dialog.py:322  |  pl: {n} cięcie / {n} cięcia / {n} cięć  |  form: 2
    '{n} cięcie': ('{n} cut', '{n} cuts'),
    # split_dialog.py:328  |  pl: {n} strona → jeden plik / {n} strony → jeden plik / {n} stron → jeden plik  |  form: 2
    '{n} strona → jeden plik': ('{n} page → one file', '{n} pages → one file'),
    # split_dialog.py:368  |  pl: Nie da się podzielić {n} strony na {parts} części. / Nie da się podzielić {n} stron na {parts} części. / Nie da się podzielić {n} stron na {parts} części.  |  form: 2
    # en: {parts} is always ≥ 2 (equal-parts spinbox starts at 2), so “parts” is always plural
    'Nie da się podzielić {n} strony na {parts} części.': ('Can’t split {n} page into {parts} parts.', 'Can’t split {n} pages into {parts} parts.'),
    # split_dialog.py:420  |  pl: … i {n} więcej / … i {n} więcej / … i {n} więcej  |  form: 2
    ('lista plików', '… i {n} więcej'): ('… and {n} more', '… and {n} more'),
    # split_dialog.py:423  |  pl: Powstanie {n} plik w folderze {folder} / Powstaną {n} pliki w folderze {folder} / Powstanie {n} plików w folderze {folder}  |  form: 2
    'Powstanie {n} plik w folderze {folder}': ('{n} file will be created in {folder}', '{n} files will be created in {folder}'),
    # widgets.py:288  |  pl: {done} z {n} strony / {done} z {n} stron / {done} z {n} stron  |  form: 2
    '{done} z {n} strony': ('{done} of {n} page', '{done} of {n} pages'),
    # outputs.py
    'Wysłano do drukarki „{name}” · {n} strona': ('Sent to printer “{name}” · {n} page', 'Sent to printer “{name}” · {n} pages'),
    # print_dialog.py
    '{n} kartka': ('{n} sheet', '{n} sheets'),
    # main_window.py
    'Zmień {n} stronę': ('Change {n} page', 'Change {n} pages'),


}
