"""Italiano – tłumaczenie interfejsu SoM PDF."""

MESSAGES: dict = {
    # app.py:42  |  QMessageBox.critical(None, tr("Błąd"),
    'Błąd': 'Errore',
    # app.py:43  |  tr("Wystąpił nieoczekiwany błąd:\n\n{error}\n\n"
    'Wystąpił nieoczekiwany błąd:\n\n{error}\n\nSzczegóły zapisano w pliku:\n{path}': 'Si è verificato un errore imprevisto:\n\n{error}\n\nI dettagli sono stati salvati nel file:\n{path}',
    # app.py:221, splash.py:224  |  screen.step(0.2, tr("Uruchamianie…"), cap=0.28)
    'Uruchamianie…': 'Avvio…',
    # app.py:237  |  screen.step(0.3, tr("Wczytywanie silnika PDF…"), cap=0.62)
    'Wczytywanie silnika PDF…': 'Caricamento del motore PDF…',
    # app.py:241  |  screen.step(0.66, tr("Przygotowywanie okna…"), cap=0.9)
    'Przygotowywanie okna…': 'Preparazione della finestra…',
    # app.py:250  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    'Otwieranie plików…': 'Apertura dei file…',
    # app.py:250, splash.py:248  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    ('ładowanie', 'Gotowe'): 'Pronto',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w prawo': 'rotazione a destra',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót o 180°': 'rotazione di 180°',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w lewo': 'rotazione a sinistra',
    # main_window.py:38  |  return ";;".join((tr("PDF i obrazy ({patterns})", patterns=OPEN_PATTERNS),
    'PDF i obrazy ({patterns})': 'PDF e immagini ({patterns})',
    # main_window.py:39  |  tr("Dokumenty PDF ({patterns})", patterns="*.pdf"),
    'Dokumenty PDF ({patterns})': 'Documenti PDF ({patterns})',
    # main_window.py:40  |  tr("Wszystkie pliki ({patterns})", patterns="*.*")))
    'Wszystkie pliki ({patterns})': 'Tutti i file ({patterns})',
    # main_window.py:195, splash.py:223  |  self._rt(lambda: t2.setText(tr("Łączenie i dzielenie plików PDF")))
    'Łączenie i dzielenie plików PDF': 'Unione e divisione di file PDF',
    # main_window.py:202, main_window.py:973, widgets.py:690, widgets.py:589  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki': 'Aggiungi file',
    # main_window.py:202  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki PDF lub obrazy (Ctrl+O)': 'Aggiungi file PDF o immagini (Ctrl+O)',
    # main_window.py:215  |  self.btn_help = self._tool("keyboard", N_("Skróty klawiszowe (F1)"))
    'Skróty klawiszowe (F1)': 'Scorciatoie da tastiera (F1)',
    # main_window.py:216  |  self.btn_panel = self._tool("panel-right", N_("Pokaż / ukryj podgląd"), checkable=True)
    'Pokaż / ukryj podgląd': 'Mostra / nascondi anteprima',
    # main_window.py:224, main_window.py:408, main_window.py:1550  |  self.btn_split = self._button(N_("Podziel…"), "scissors", kind="soft",
    'Podziel…': 'Dividi…',
    # main_window.py:225  |  tip=N_("Podziel na osobne pliki (Ctrl+Shift+S)"))
    'Podziel na osobne pliki (Ctrl+Shift+S)': 'Dividi in file separati (Ctrl+Maiusc+S)',
    # main_window.py:226  |  self.btn_save = self._button(N_("Zapisz PDF"), "file-down", kind="primary",
    'Zapisz PDF': 'Salva PDF',
    # main_window.py:227  |  tip=N_("Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)"))
    'Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)': 'Salva il nuovo documento come unico file PDF (Ctrl+S)',
    # main_window.py:295, main_window.py:1122, widgets.py:689  |  self._rt(lambda: title.setText(tr("Pliki")))
    'Pliki': 'File',
    # main_window.py:300  |  self.btn_add_small = self._tool("plus", N_("Dodaj pliki (Ctrl+O)"))
    'Dodaj pliki (Ctrl+O)': 'Aggiungi file (Ctrl+O)',
    # main_window.py:322  |  tr("Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.")))
    'Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.': 'Nessun file aggiunto.\nTrascinali nella finestra o fai clic su +.',
    # main_window.py:338  |  self._rt(lambda: lab.setText(tr("STRONY PLIKU")))
    'STRONY PLIKU': 'PAGINE DEL FILE',
    # main_window.py:357  |  self._rt(lambda: self.range_edit.setPlaceholderText(tr("Zaznacz strony, np. 1-3, 7")))
    'Zaznacz strony, np. 1-3, 7': 'Seleziona le pagine, es. 1-3, 7',
    # main_window.py:359  |  tr("Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu")))
    'Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu': 'Digita i numeri delle pagine da selezionare; Invio le aggiunge al documento',
    # main_window.py:371  |  tip=N_("Dodaj zaznaczone strony na koniec dokumentu (Enter)"))
    'Dodaj zaznaczone strony na koniec dokumentu (Enter)': 'Aggiungi le pagine selezionate alla fine del documento (Invio)',
    # main_window.py:374  |  self.btn_add_all = self._button(lambda: tr("Wszystkie", ctx="strony pliku"), "files",
    ('strony pliku', 'Wszystkie'): 'Tutte',
    # main_window.py:375  |  tip=N_("Dodaj wszystkie strony tego pliku"))
    'Dodaj wszystkie strony tego pliku': 'Aggiungi tutte le pagine di questo file',
    # main_window.py:389  |  self._rt(lambda: self.auto_add.setText(tr("Dodawaj od razu wszystkie strony")))
    'Dodawaj od razu wszystkie strony': 'Aggiungi subito tutte le pagine',
    # main_window.py:391  |  tr("Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\n"
    'Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\nWyłącz, jeśli chcesz wybierać pojedyncze strony.': "Quando aggiungi un file, tutte le sue pagine vanno subito alla fine del nuovo documento.\nDisattiva l'opzione se vuoi scegliere le singole pagine.",
    # main_window.py:402  |  self._rt(lambda: title.setText(tr("Nowy dokument")))
    'Nowy dokument': 'Nuovo documento',
    # main_window.py:407  |  tr("Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach",
    'Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach': 'Il documento contiene tagli – «{split}» → «{mode}» lo salva in più parti',
    # main_window.py:408, main_window.py:1550, split_dialog.py:144  |  split=tr("Podziel…"), mode=tr("W miejscach cięć"))))
    'W miejscach cięć': 'Nei punti di taglio',
    # main_window.py:421  |  self._rt(lambda: self.thumb_slider.setToolTip(tr("Rozmiar miniatur (Ctrl + kółko myszy)")))
    'Rozmiar miniatur (Ctrl + kółko myszy)': 'Dimensione delle miniature (Ctrl + rotellina del mouse)',
    # main_window.py:435  |  self.tb_rot_l = self._tool("rotate-ccw", N_("Obróć w lewo (Shift+R)"))
    'Obróć w lewo (Shift+R)': 'Ruota a sinistra (Maiusc+R)',
    # main_window.py:436  |  self.tb_rot_r = self._tool("rotate-cw", N_("Obróć w prawo (R)"))
    'Obróć w prawo (R)': 'Ruota a destra (R)',
    # main_window.py:437  |  self.tb_dup = self._tool("copy", N_("Duplikuj (Ctrl+D)"))
    'Duplikuj (Ctrl+D)': 'Duplica (Ctrl+D)',
    # main_window.py:438  |  self.tb_cut = self._tool("scissors", N_("Cięcie za stroną – miejsce podziału (K)"))
    'Cięcie za stroną – miejsce podziału (K)': 'Taglio dopo la pagina – punto di divisione (K)',
    # main_window.py:439  |  self.tb_reverse = self._tool("arrow-right-left", N_("Odwróć kolejność (zaznaczonych albo wszystkich)"))
    'Odwróć kolejność (zaznaczonych albo wszystkich)': 'Inverti ordine (pagine selezionate o tutte)',
    # main_window.py:440  |  self.tb_sort = self._tool("layers", N_("Uporządkuj według plików i numerów stron"))
    'Uporządkuj według plików i numerów stron': 'Ordina per file e numero di pagina',
    # main_window.py:441  |  self.tb_delete = self._tool("trash-2", N_("Usuń zaznaczone strony (Del)"))
    'Usuń zaznaczone strony (Del)': 'Elimina pagine selezionate (Canc)',
    # main_window.py:442  |  self.tb_clear = self._tool("eraser", N_("Wyczyść cały dokument"))
    'Wyczyść cały dokument': "Svuota l'intero documento",
    # main_window.py:475  |  tr("Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  "
    'Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  prawy przycisk – więcej opcji': "Trascina per cambiare l'ordine  ·  doppio clic – ingrandimento  ·  tasto destro – altre opzioni",
    # main_window.py:489, widgets.py:706  |  self._rt(lambda: title.setText(tr("Podgląd")))
    'Podgląd': 'Anteprima',
    # main_window.py:559  |  tip = tr("Język interfejsu")
    'Język interfejsu': "Lingua dell'interfaccia",
    # main_window.py:564  |  b.setAccessibleName(tr("Język interfejsu: {name}", name=i18n.LANGUAGES.get(lang, lang)))
    'Język interfejsu: {name}': "Lingua dell'interfaccia: {name}",
    # main_window.py:577  |  self.toast.show_message(self.theme, tr("Język zmienisz po zakończeniu bieżącej operacji."), "info")
    'Język zmienisz po zakończeniu bieżącej operacji.': "Potrai cambiare lingua al termine dell'operazione in corso.",
    # main_window.py:584  |  self.toast.show_message(self.theme, tr("Język: {name}", name=i18n.LANGUAGES.get(lang, lang)), "info")
    'Język: {name}': 'Lingua: {name}',
    # main_window.py:647, main_window.py:1710  |  self.a_open = self._action(N_("Dodaj pliki…"), self.open_files, QKeySequence.Open)
    'Dodaj pliki…': 'Aggiungi file…',
    # main_window.py:648  |  self.a_save = self._action(N_("Zapisz jako PDF…"), self.save_document, QKeySequence.Save)
    'Zapisz jako PDF…': 'Salva come PDF…',
    # main_window.py:649  |  self.a_split = self._action(N_("Podziel na pliki…"), self.split_document, "Ctrl+Shift+S")
    'Podziel na pliki…': 'Dividi in file…',
    # main_window.py:650, widgets.py:727, widgets.py:732  |  self.a_help = self._action(N_("Skróty klawiszowe"), self.show_shortcuts, "F1")
    'Skróty klawiszowe': 'Scorciatoie da tastiera',
    # main_window.py:653, main_window.py:664, main_window.py:1728, main_window.py:1709  |  self.a_select_all = self._action(N_("Zaznacz wszystkie"), self.select_all_comp, QKeySequence.SelectAll,
    'Zaznacz wszystkie': 'Seleziona tutte',
    # main_window.py:655, main_window.py:1707  |  self.a_delete = self._action(N_("Usuń"), self.delete_selected, [QKeySequence.Delete, "Backspace"], g, wc)
    'Usuń': 'Elimina',
    # main_window.py:656, main_window.py:1697  |  self.a_rot_r = self._action(N_("Obróć w prawo"), lambda: self.rotate_selected(90), "R", g, wc)
    'Obróć w prawo': 'Ruota a destra',
    # main_window.py:657, main_window.py:1698  |  self.a_rot_l = self._action(N_("Obróć w lewo"), lambda: self.rotate_selected(-90), "Shift+R", g, wc)
    'Obróć w lewo': 'Ruota a sinistra',
    # main_window.py:658, main_window.py:1699  |  self.a_dup = self._action(N_("Duplikuj"), self.duplicate_selected, "Ctrl+D", g, wc)
    'Duplikuj': 'Duplica',
    # main_window.py:659, main_window.py:1472, main_window.py:1700  |  self.a_cut = self._action(N_("Cięcie za stroną"), self.toggle_cut, "K", g, wc)
    'Cięcie za stroną': 'Taglio dopo la pagina',
    # main_window.py:660  |  self.a_left = self._action(N_("Przesuń w lewo"), lambda: self.move_selected(-1), "Ctrl+Left", g, wc)
    'Przesuń w lewo': 'Sposta a sinistra',
    # main_window.py:661  |  self.a_right = self._action(N_("Przesuń w prawo"), lambda: self.move_selected(1), "Ctrl+Right", g, wc)
    'Przesuń w prawo': 'Sposta a destra',
    # main_window.py:662, main_window.py:1702  |  self.a_home = self._action(N_("Przenieś na początek"), lambda: self.move_selected_to(0), "Ctrl+Home", g, wc)
    'Przenieś na początek': "Sposta all'inizio",
    # main_window.py:663, main_window.py:1703  |  self.a_end = self._action(N_("Przenieś na koniec"), lambda: self.move_selected_to(None), "Ctrl+End", g, wc)
    'Przenieś na koniec': 'Sposta alla fine',
    # main_window.py:666, widgets.py:388  |  self.a_remove_file = self._action(N_("Usuń plik z listy"), self._remove_current_file, QKeySequence.Delete,
    'Usuń plik z listy': "Rimuovi file dall'elenco",
    # main_window.py:704, main_window.py:1435  |  self.a_undo = self.ws.undo.createUndoAction(self, tr("Cofnij"))
    'Cofnij': 'Annulla',
    # main_window.py:706  |  self.a_redo = self.ws.undo.createRedoAction(self, tr("Ponów"))
    'Ponów': 'Ripeti',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    'Cofnij: {action} (Ctrl+Z)': 'Annulla: {action} (Ctrl+Z)',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    'Cofnij (Ctrl+Z)': 'Annulla (Ctrl+Z)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów: {action} (Ctrl+Y)': 'Ripeti: {action} (Ctrl+Y)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów (Ctrl+Y)': 'Ripeti (Ctrl+Y)',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw jasny': 'Attiva il tema chiaro',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw ciemny': 'Attiva il tema scuro',
    # main_window.py:845  |  self.toast.show_message(self.theme, tr("Za mało miejsca na panel podglądu – użyj dużego "
    'Za mało miejsca na panel podglądu – użyj dużego podglądu (Spacja).': "Non c'è abbastanza posto per il pannello di anteprima – usa l'anteprima grande (Spazio).",
    # main_window.py:919  |  box.setText(tr("Nowy dokument nie został zapisany."))
    'Nowy dokument nie został zapisany.': 'Il nuovo documento non è stato salvato.',
    # main_window.py:920  |  box.setInformativeText(tr("Czy zapisać go przed zamknięciem programu?"))
    'Czy zapisać go przed zamknięciem programu?': 'Vuoi salvarlo prima di chiudere il programma?',
    # main_window.py:921  |  save = box.addButton(tr("Zapisz…"), QMessageBox.AcceptRole)
    'Zapisz…': 'Salva…',
    # main_window.py:922  |  discard = box.addButton(tr("Zamknij bez zapisu"), QMessageBox.DestructiveRole)
    'Zamknij bez zapisu': 'Chiudi senza salvare',
    # main_window.py:923, main_window.py:1871, split_dialog.py:205, widgets.py:220  |  box.addButton(tr("Anuluj"), QMessageBox.RejectRole)
    'Anuluj': 'Annulla',
    # main_window.py:981  |  msg = tr("Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:", name=name)
    'Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:': 'La password di «{name}» non è corretta. Riprova.\n\nPassword:',
    # main_window.py:983  |  msg = tr("Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:", name=name)
    'Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:': 'Il file «{name}» è protetto da password.\n\nPassword:',
    # main_window.py:985  |  text, ok = QInputDialog.getText(self, tr("Plik zabezpieczony"), msg, QLineEdit.Password)
    'Plik zabezpieczony': 'File protetto',
    # main_window.py:1008  |  self.toast.show_message(self.theme, tr("W podanym folderze nie ma plików PDF ani zdjęć."), "info")
    'W podanym folderze nie ma plików PDF ani zdjęć.': 'La cartella indicata non contiene file PDF né immagini.',
    # main_window.py:1015  |  errors: list[str] = [tr("Folder „{folder}” nie zawiera plików PDF ani zdjęć.", folder=d)
    'Folder „{folder}” nie zawiera plików PDF ani zdjęć.': 'La cartella «{folder}» non contiene file PDF né immagini.',
    # main_window.py:1029, main_window.py:1039  |  self.overlay.start(tr("Wczytywanie plików…"), "", cancellable=False)
    'Wczytywanie plików…': 'Caricamento dei file…',
    # main_window.py:1035  |  detail = tr("{i} z {n}: {name}", i=i + 1, n=len(paths), name=os.path.basename(path))
    '{i} z {n}: {name}': '{i} di {n}: {name}',
    # main_window.py:1067  |  errors.append(tr("„{name}”: {error}", name=os.path.basename(path), error=exc))
    '„{name}”: {error}': '«{name}»: {error}',
    # main_window.py:1099  |  label = Lazy.n(n, "Dodaj {n} plik", "Dodaj {n} pliki", "Dodaj {n} plików") if n else Lazy("Dodaj strony")
    'Dodaj strony': 'Aggiungi pagine',
    # main_window.py:1109  |  QMessageBox.warning(self, APP_NAME, tr("Nie wszystkie pliki udało się dodać:\n\n{errors}",
    'Nie wszystkie pliki udało się dodać:\n\n{errors}': 'Non è stato possibile aggiungere tutti i file:\n\n{errors}',
    # main_window.py:1128  |  self.toast.show_message(self.theme, tr("Ten plik jest już na liście."), "info")
    'Ten plik jest już na liście.': "Questo file è già nell'elenco.",
    # main_window.py:1130  |  self.toast.show_message(self.theme, tr("Pominięto plik zabezpieczony hasłem."), "info")
    'Pominięto plik zabezpieczony hasłem.': 'Il file protetto da password è stato ignorato.',
    # main_window.py:1167  |  raise PdfError(tr("Nie udało się przetworzyć obrazu „{name}”.", name=name))
    'Nie udało się przetworzyć „{name}”.': 'Impossibile elaborare «{name}».',
    # main_window.py:1169, pdfcore.py:296  |  raise PdfError(tr("Nie udało się otworzyć obrazu „{name}” – plik jest uszkodzony "
    'Nie udało się otworzyć „{name}” – plik jest uszkodzony lub ma nieobsługiwany format.': 'Impossibile aprire «{name}» – il file è danneggiato o ha un formato non supportato.',
    # main_window.py:1224  |  self.src_hint.setText(tr("Tu pojawią się strony wybranego pliku.") if n == 0
    'Tu pojawią się strony wybranego pliku.': 'Qui compariranno le pagine del file selezionato.',
    # main_window.py:1225  |  else tr("Wybierz plik z listy, aby zobaczyć jego strony."))
    'Wybierz plik z listy, aby zobaczyć jego strony.': "Scegli un file dall'elenco per vederne le pagine.",
    # main_window.py:1232, main_window.py:592  |  src.name = tr("{name} (poprzednia wersja)", name=src.name)
    '{name} (poprzednia wersja)': '{name} (versione precedente)',
    # main_window.py:1290  |  self.ws.apply(Lazy("Usuń plik {name}", name=src.name), items=items, order=order)
    'Usuń plik {name}': 'Rimuovi file {name}',
    # main_window.py:1296  |  msg = tr("Usunięto „{name}”", name=src.name)
    'Usunięto „{name}”': '«{name}» rimosso',
    # main_window.py:1306  |  self.ws.apply(Lazy("Dodaj strony z {name}", name=src.name), items=list(self.ws.items) + pages, select=[])
    'Dodaj strony z {name}': 'Aggiungi pagine da {name}',
    # main_window.py:1330  |  short, tiny = tr("Dodaj ({n})", n=n), str(n)
    'Dodaj ({n})': 'Aggiungi ({n})',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    'Dodaj zaznaczone': 'Aggiungi selezionate',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    ('przycisk', 'Dodaj'): 'Aggiungi',
    # main_window.py:1455  |  self.ws.apply(Lazy("Obróć strony"), items=pdfcore.rotate_items(self.ws.items, uids, delta), select=uids)
    'Obróć strony': 'Ruota pagine',
    # main_window.py:1462  |  self.ws.apply(Lazy("Duplikuj strony"), items=items, select=copies)
    'Duplikuj strony': 'Duplica pagine',
    # main_window.py:1470  |  self.toast.show_message(self.theme, tr("Za ostatnią stroną nie trzeba wstawiać cięcia."), "info")
    'Za ostatnią stroną nie trzeba wstawiać cięcia.': "Non serve inserire un taglio dopo l'ultima pagina.",
    # main_window.py:1475  |  self.ws.apply(Lazy("Usuń cięcia"), items=pdfcore.clear_cuts(self.ws.items))
    'Usuń cięcia': 'Rimuovi tagli',
    # main_window.py:1481  |  self.ws.apply(Lazy("Przesuń strony"), items=pdfcore.step_items(self.ws.items, uids, delta), select=uids)
    'Przesuń strony': 'Sposta pagine',
    # main_window.py:1488  |  self.ws.apply(Lazy("Przenieś strony"), items=pdfcore.move_items(self.ws.items, uids, t), select=uids)
    'Przenieś strony': 'Sposta pagine',
    # main_window.py:1493  |  self.ws.apply(Lazy("Zmień kolejność"), items=pdfcore.move_items(self.ws.items, uids, index), select=uids)
    'Zmień kolejność': 'Cambia ordine',
    # main_window.py:1500  |  self.ws.apply(Lazy("Odwróć kolejność zaznaczonych"), items=pdfcore.reverse_items(self.ws.items, uids),
    'Odwróć kolejność zaznaczonych': 'Inverti ordine delle selezionate',
    # main_window.py:1503  |  self.ws.apply(Lazy("Odwróć kolejność"), items=pdfcore.reverse_items(self.ws.items))
    'Odwróć kolejność': 'Inverti ordine',
    # main_window.py:1508  |  self.ws.apply(Lazy("Uporządkuj według plików"), items=pdfcore.sort_by_source(self.ws.items, self.ws.order))
    'Uporządkuj według plików': 'Ordina per file',
    # main_window.py:1514  |  self.ws.apply(Lazy("Wyczyść dokument"), items=[], select=[])
    'Wyczyść dokument': 'Svuota documento',
    # main_window.py:1515  |  self._undo_toast(tr("Usunięto wszystkie strony ({n})", n=n))
    'Usunięto wszystkie strony ({n})': 'Eliminate tutte le pagine ({n})',
    # main_window.py:1612  |  detail = tr("{name}, s. {page}", name=src.name, page=it.page + 1)
    '{name}, s. {page}': '{name}, pag. {page}',
    # main_window.py:1621, main_window.py:1615  |  label = tr("Strona {n} z {count}", n=row + 1, count=src.page_count)
    'Strona {n} z {count}': 'Pagina {n} di {count}',
    # main_window.py:1705  |  add(tr("Zapisz zaznaczone jako PDF…"), self.save_selected, "file-down")
    'Zapisz zaznaczone jako PDF…': 'Salva pagine selezionate come PDF…',
    # main_window.py:1713  |  add(tr("Usuń wszystkie cięcia"), self.clear_cuts, "eraser")
    'Usuń wszystkie cięcia': 'Rimuovi tutti i tagli',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu ({n})': 'Aggiungi al documento ({n})',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu': 'Aggiungi al documento',
    # main_window.py:1725, main_window.py:1694  |  self._menu_add(m, tr("Duży podgląd"), lambda: self._open_large_preview("src", row), "eye", "Space",
    'Duży podgląd': 'Anteprima grande',
    # main_window.py:1729, main_window.py:1742, widgets.py:588  |  self._menu_add(m, tr("Dodaj wszystkie strony"), lambda: self.add_all_pages(self.src_model.sid), "files")
    'Dodaj wszystkie strony': 'Aggiungi tutte le pagine',
    # main_window.py:1743  |  self._menu_add(m, tr("Podziel ten plik…"), lambda: self.split_document(source=sid), "scissors")
    'Podziel ten plik…': 'Dividi questo file…',
    # main_window.py:1745, main_window.py:1816  |  self._menu_add(m, tr("Pokaż w folderze"), lambda: self._reveal(src.path), reveal_icon)
    'Pokaż w folderze': 'Mostra nella cartella',
    # main_window.py:1747  |  self._menu_add(m, tr("Usuń z listy"), lambda: self.remove_source(sid), "x", "Delete")
    'Usuń z listy': "Rimuovi dall'elenco",
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    '{stem}_nowy.pdf': '{stem}_nuovo.pdf',
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    'dokument.pdf': 'documento.pdf',
    # main_window.py:1759  |  return tr("połączony.pdf")
    'połączony.pdf': 'unito.pdf',
    # main_window.py:1765  |  QMessageBox.warning(self, APP_NAME, tr("Plik „{name}” jest bardzo duży i pozostaje otwarty jako "
    'Plik „{name}” jest bardzo duży i pozostaje otwarty jako źródło – nie można go nadpisać. Wybierz inną nazwę.': 'Il file «{name}» è molto grande e resta aperto come file di origine – non può essere sovrascritto. Scegli un altro nome.',
    # main_window.py:1788  |  self.toast.show_message(self.theme, tr("Dokument jest pusty – najpierw dodaj strony."), "warn")
    'Dokument jest pusty – najpierw dodaj strony.': 'Il documento è vuoto – aggiungi prima delle pagine.',
    # main_window.py:1791  |  path, _ = QFileDialog.getSaveFileName(self, tr("Zapisz jako PDF"),
    'Zapisz jako PDF': 'Salva come PDF',
    # main_window.py:1793  |  tr("Dokument PDF ({patterns})", patterns="*.pdf"))
    'Dokument PDF ({patterns})': 'Documento PDF ({patterns})',
    # main_window.py:1818  |  self._set_status(lambda: tr("Zapisano: {path}", path=path))
    'Zapisano: {path}': 'Salvato: {path}',
    # main_window.py:1822  |  self._run_job(tr("Zapisywanie dokumentu…"), job, done)
    'Zapisywanie dokumentu…': 'Salvataggio del documento…',
    # main_window.py:1834  |  self.toast.show_message(self.theme, tr("Najpierw dodaj plik PDF do podzielenia."), "warn")
    'Najpierw dodaj plik PDF do podzielenia.': 'Aggiungi prima un file PDF da dividere.',
    # main_window.py:1870  |  yes = box.addButton(tr("Zastąp"), QMessageBox.AcceptRole)
    'Zastąp': 'Sostituisci',
    # main_window.py:1888  |  self.toast.show_message(self.theme, msg, "ok", tr("Otwórz folder"), lambda: self._open_folder(plan.folder),
    'Otwórz folder': 'Apri cartella',
    # main_window.py:1893  |  self._run_job(tr("Dzielenie na pliki…"), job, done)
    'Dzielenie na pliki…': 'Divisione in file…',
    # main_window.py:1914  |  self.toast.show_message(self.theme, tr("Anulowano."), "info")
    'Anulowano.': 'Operazione annullata.',
    # main_window.py:1932  |  bridge.failed.emit(tr("Nieoczekiwany błąd: {error}", error=exc))
    'Nieoczekiwany błąd: {error}': 'Errore imprevisto: {error}',
    # main_window.py:1939  |  self.overlay.set_detail(Lazy("Przerywanie…"))
    'Przerywanie…': 'Interruzione…',
    # models.py:188  |  parts = [tr("Strona {n} · {file}, s. {page}", n=index.row() + 1, file=name, page=it.page + 1)]
    'Strona {n} · {file}, s. {page}': 'Pagina {n} · {file}, pag. {page}',
    # models.py:192  |  parts.append(tr("cięcie za stroną"))
    'cięcie za stroną': 'taglio dopo la pagina',
    # models.py:195, models.py:255, models.py:252  |  return tr("Strona {n}", n=index.row() + 1)
    'Strona {n}': 'Pagina {n}',
    # models.py:248  |  head = tr("Strona {n} · jest już w nowym dokumencie", n=p + 1)
    'Strona {n} · jest już w nowym dokumencie': 'Pagina {n} · già nel nuovo documento',
    # models.py:250  |  head = tr("Strona {n} · w nowym dokumencie {count}×", n=p + 1, count=n)
    'Strona {n} · w nowym dokumencie {count}×': 'Pagina {n} · nel nuovo documento {count}×',
    # models.py:253  |  return "\n".join((head, tr("Przeciągnij do dokumentu albo naciśnij Enter")))
    'Przeciągnij do dokumentu albo naciśnij Enter': 'Trascina nel documento o premi Invio',
    # pdfcore.py:260  |  raise PdfError(tr("„{path}” jest folderem.", path=path))
    '„{path}” jest folderem.': '«{path}» è una cartella.',
    # pdfcore.py:262  |  raise PdfError(tr("Nie znaleziono pliku „{path}”.", path=path))
    'Nie znaleziono pliku „{path}”.': 'File «{path}» non trovato.',
    # pdfcore.py:264  |  raise PdfError(tr("„{name}” nie jest plikiem PDF ani obrazem.", name=name))
    '„{name}” nie jest plikiem PDF ani obrazem.': "«{name}» non è un file PDF né un'immagine.",
    # pdfcore.py:271  |  raise PdfError(tr("Plik „{name}” jest pusty (0 B).", name=name))
    'Plik „{name}” jest pusty (0 B).': 'Il file «{name}» è vuoto (0 B).',
    # pdfcore.py:291  |  raise PdfError(tr("Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?",
    'Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?': 'Impossibile accedere al file «{name}». Forse è aperto in un altro programma?',
    # pdfcore.py:298  |  raise PdfError(tr("Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.",
    'Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.': 'Impossibile aprire «{name}»: il file è danneggiato o non è un PDF.',
    # pdfcore.py:309  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.': "«{name}» ha l'estensione .pdf, ma è un'immagine danneggiata.",
    # pdfcore.py:312  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.': "«{name}» ha l'estensione .pdf, ma non è un documento PDF.",
    # pdfcore.py:321  |  raise PasswordCancelled(tr("Pominięto zabezpieczony plik „{name}”.", name=name))
    'Pominięto zabezpieczony plik „{name}”.': 'Il file protetto «{name}» è stato ignorato.',
    # pdfcore.py:330  |  raise PdfError(tr("Plik „{name}” nie zawiera żadnych stron.", name=name))
    'Plik „{name}” nie zawiera żadnych stron.': 'Il file «{name}» non contiene pagine.',
    # pdfcore.py:516  |  raise RangeError(tr("Zakres „{part}” wykracza poza strony 1–{n}.", part=part.strip(), n=n))
    'Zakres „{part}” wykracza poza strony 1–{n}.': "L'intervallo «{part}» va oltre le pagine 1–{n}.",
    # pdfcore.py:522  |  raise RangeError(tr("Strona {page} nie istnieje (dostępne 1–{n}).", page=v, n=n))
    'Strona {page} nie istnieje (dostępne 1–{n}).': 'La pagina {page} non esiste (disponibili 1–{n}).',
    # pdfcore.py:524  |  raise RangeError(tr("Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-", part=part.strip()[:30]))
    'Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-': 'Non riesco a interpretare «{part}». Esempio: 1-3, 5, 8-',
    # pdfcore.py:541  |  raise RangeError(tr("Wpisz zakresy stron, np. 1-3, 4-6, 7-"))
    'Wpisz zakresy stron, np. 1-3, 4-6, 7-': 'Digita gli intervalli di pagine, ad es. 1-3, 4-6, 7-',
    # pdfcore.py:615  |  return name or tr("dokument", ctx="domyślna nazwa pliku")
    ('domyślna nazwa pliku', 'dokument'): 'documento',
    # pdfcore.py:652  |  raise RangeError(tr("Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} "
    'Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} i {to_field}.': 'Il modello del nome può contenere solo i campi {name_field}, {nr_field}, {from_field} e {to_field}.',
    # pdfcore.py:662  |  raise RangeError(tr("Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól "
    'Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól ({name_field}, {nr_field}, {from_field}, {to_field}).': 'Modello del nome non valido – controlla le parentesi {braces} e i nomi dei campi ({name_field}, {nr_field}, {from_field}, {to_field}).',
    # pdfcore.py:903  |  raise PdfError(tr("Brakuje pliku źródłowego dla części stron."))
    'Brakuje pliku źródłowego dla części stron.': 'Manca il file di origine per alcune pagine.',
    # pdfcore.py:921  |  raise PdfError(tr("Nie udało się skopiować stron z „{name}”.", name=src.name))
    'Nie udało się skopiować stron z „{name}”.': 'Impossibile copiare le pagine da «{name}».',
    # pdfcore.py:973  |  return None if os.path.isabs(folder) else tr("Podaj pełną ścieżkę folderu.")
    'Podaj pełną ścieżkę folderu.': 'Specifica il percorso completo della cartella.',
    # pdfcore.py:979, pdfcore.py:991  |  return tr("Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.", folder=folder)
    'Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.': "Non hai i permessi di scrittura nella cartella «{folder}». Scegli un'altra cartella.",
    # pdfcore.py:981  |  return tr("Nie można użyć folderu „{folder}”.", folder=folder)
    'Nie można użyć folderu „{folder}”.': 'Impossibile usare la cartella «{folder}».',
    # pdfcore.py:993  |  raise PdfError(tr("Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.",
    'Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.': 'Impossibile usare la cartella «{folder}» – controlla che il percorso sia corretto.',
    # pdfcore.py:1005  |  raise PdfError(tr("Nie można zapisać „{name}” – plik jest otwarty w innym programie "
    'Nie można zapisać „{name}” – plik jest otwarty w innym programie albo brak uprawnień do folderu.': 'Impossibile salvare «{name}» – il file è aperto in un altro programma o mancano i permessi per la cartella.',
    # pdfcore.py:1009  |  raise PdfError(tr("Nie można zapisać „{name}”: {reason}.", name=base, reason=exc.strerror or exc))
    'Nie można zapisać „{name}”: {reason}.': 'Impossibile salvare «{name}»: {reason}.',
    # pdfcore.py:1013  |  raise PdfError(tr("Brak uprawnień do zapisu w folderze „{folder}”.", folder=folder))
    'Brak uprawnień do zapisu w folderze „{folder}”.': 'Non hai i permessi di scrittura nella cartella «{folder}».',
    # pdfcore.py:1016  |  raise PdfError(tr("Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.",
    'Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.': 'Salvataggio di «{name}» non riuscito. Controlla che ci sia spazio libero sul disco.',
    # pdfcore.py:1030  |  raise PdfError(tr("Dokument nie ma żadnych stron."))
    'Dokument nie ma żadnych stron.': 'Il documento non contiene pagine.',
    # pdfcore.py:1087  |  return tr("{size} B", ctx="rozmiar pliku", size=int(v))
    ('rozmiar pliku', '{size} B'): '{size} B',
    # pdfcore.py:1090  |  return tr("{size} KB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} KB'): '{size} KB',
    # pdfcore.py:1093  |  return tr("{size} MB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} MB'): '{size} MB',
    # pdfcore.py:1094  |  return tr("{size} GB", ctx="rozmiar pliku", size=_decimal(v / 1024))
    ('rozmiar pliku', '{size} GB'): '{size} GB',
    # preview.py:111  |  self._rt(lambda: self.fail_text.setText(tr("Nie udało się wyświetlić tej strony")))
    'Nie udało się wyświetlić tej strony': 'Impossibile visualizzare questa pagina',
    # preview.py:446  |  tr("Brak strony do podglądu.") if large else
    'Brak strony do podglądu.': 'Nessuna pagina da visualizzare.',
    # preview.py:447  |  tr("Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.")))
    'Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.': "Fai clic su una pagina per vederla qui.\nFai doppio clic o premi Spazio per aprire l'anteprima grande.",
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona (←)': 'Pagina precedente (←)',
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona': 'Pagina precedente',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona (→)': 'Pagina successiva (→)',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona': 'Pagina successiva',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz (−)': 'Riduci (−)',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz': 'Riduci',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ (+)': 'Ingrandisci (+)',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ': 'Ingrandisci',
    # preview.py:478  |  self._rt(lambda: self.btn_zoom.setToolTip(tr("Wybierz powiększenie")))
    'Wybierz powiększenie': 'Scegli il livello di zoom',
    # preview.py:482  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości (W)': 'Adatta alla larghezza (W)',
    # preview.py:482, preview.py:493  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości': 'Adatta alla larghezza',
    # preview.py:484  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    'Cała strona (0)': 'Pagina intera (0)',
    # preview.py:484, preview.py:496  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    ('zoom', 'Cała strona'): 'Pagina intera',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Duży podgląd (Spacja)': 'Anteprima grande (Spazio)',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Zamknij (Esc)': 'Chiudi (Esc)',
    # preview.py:628  |  self._rt(lambda: self.setWindowTitle(tr("Podgląd strony")))
    'Podgląd strony': 'Anteprima pagina',
    # split_dialog.py:50  |  self.setWindowTitle(tr("Podziel na pliki"))
    'Podziel na pliki': 'Dividi in file',
    # split_dialog.py:58  |  title = QLabel(tr("Podziel na osobne pliki PDF"))
    'Podziel na osobne pliki PDF': 'Dividi in file PDF separati',
    # split_dialog.py:62  |  sub = QLabel(tr("Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian."))
    'Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian.': 'Scegli quali pagine dividere e come. I file originali non verranno modificati.',
    # split_dialog.py:78  |  grid.addWidget(QLabel(tr("Strony z:")), row, 0)
    'Strony z:': 'Pagine da:',
    # split_dialog.py:95  |  grid.addWidget(self._section(tr("SPOSÓB PODZIAŁU", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'SPOSÓB PODZIAŁU'): 'MODALITÀ DI DIVISIONE',
    # split_dialog.py:123  |  self.ranges.setPlaceholderText(tr("np. 1-3, 4-10, 11-"))
    'np. 1-3, 4-10, 11-': 'es. 1-3, 4-10, 11-',
    # split_dialog.py:125  |  add("ranges", tr("Według zakresów"), self.ranges,
    'Według zakresów': 'Per intervalli',
    # split_dialog.py:126  |  tr("Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca."))
    'Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca.': 'La virgola separa i file, «+» unisce più intervalli in un unico file (es.\xa01-2+5), «7-» significa dalla pagina 7 alla fine.',
    # split_dialog.py:132  |  add("every", tr("Co ile stron"), self._left(self.every, "every"))
    'Co ile stron': 'Ogni N pagine',
    # split_dialog.py:138  |  add("equal", tr("Na równe części"), self._left(self.parts, "equal"))
    'Na równe części': 'In parti uguali',
    # split_dialog.py:140  |  add("each", tr("Każda strona osobno"), None)
    'Każda strona osobno': 'Una pagina per file',
    # split_dialog.py:148  |  add("selected", tr("Zaznaczone strony"), self.sel_label)
    'Zaznaczone strony': 'Pagine selezionate',
    # split_dialog.py:150  |  grid.addWidget(self._section(tr("ZAPIS", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'ZAPIS'): 'SALVATAGGIO',
    # split_dialog.py:153  |  grid.addWidget(QLabel(tr("Folder:")), row, 0)
    'Folder:': 'Cartella:',
    # split_dialog.py:158  |  self.browse = QPushButton(tr("Wybierz…"))
    'Wybierz…': 'Sfoglia…',
    # split_dialog.py:164  |  grid.addWidget(QLabel(tr("Nazwy plików:")), row, 0)
    'Nazwy plików:': 'Nomi dei file:',
    # split_dialog.py:174  |  ph = QLabel(tr("{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona",
    ('pola wzorca', '{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona'): '{name} – nome del file, {nr} – numero della parte, {from} / {to} – prima e ultima pagina',
    # split_dialog.py:194  |  lay.addWidget(self._section(tr("WYNIK", ctx="nagłówek sekcji")))
    ('nagłówek sekcji', 'WYNIK'): 'RISULTATO',
    # split_dialog.py:208  |  self.ok = QPushButton(tr("Podziel"))
    'Podziel': 'Dividi',
    # split_dialog.py:272  |  d = QFileDialog.getExistingDirectory(self, tr("Wybierz folder na pliki"),
    'Wybierz folder na pliki': 'Scegli la cartella di destinazione',
    # split_dialog.py:309, split_dialog.py:311  |  return tr("dokument", ctx="nazwa pliku")
    ('nazwa pliku', 'dokument'): 'documento',
    # split_dialog.py:319  |  self.cuts_label.setText(tr("dostępne dla nowego dokumentu"))
    'dostępne dla nowego dokumentu': 'disponibile solo per il nuovo documento',
    # split_dialog.py:321  |  self.cuts_label.setText(tr("{cuts} → {files}", ctx="cięcia → pliki",
    ('cięcia → pliki', '{cuts} → {files}'): '{cuts} → {files}',
    # split_dialog.py:325  |  self.cuts_label.setText(tr("brak cięć – zaznacz stronę w dokumencie i naciśnij K"))
    'brak cięć – zaznacz stronę w dokumencie i naciśnij K': 'nessun taglio – seleziona una pagina nel documento e premi\xa0K',
    # split_dialog.py:330  |  else tr("brak zaznaczonych stron"))
    'brak zaznaczonych stron': 'nessuna pagina selezionata',
    # split_dialog.py:361  |  raise RangeError(tr("Brak stron do podziału."))
    'Brak stron do podziału.': 'Nessuna pagina da dividere.',
    # split_dialog.py:379  |  raise RangeError(tr("Nie zaznaczono stron."))
    'Nie zaznaczono stron.': 'Nessuna pagina selezionata.',
    # split_dialog.py:388  |  self.result.setText(_span(t.muted, tr("Wpisz zakresy stron, np. 1-3, 4-6, 7- "
    'Wpisz zakresy stron, np. 1-3, 4-6, 7- albo wybierz inny sposób podziału.': "Digita gli intervalli di pagine (es. 1-3, 4-6, 7-) oppure scegli un'altra modalità di divisione.",
    # split_dialog.py:406  |  self.result.setText(_span(t.danger, tr("Wybierz folder, w którym zapisać pliki.")))
    'Wybierz folder, w którym zapisać pliki.': 'Scegli la cartella in cui salvare i file.',
    # split_dialog.py:410  |  self.result.setText(_span(t.danger, tr("Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.")))
    'Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.': 'Specifica il percorso completo della cartella, ad es. C:\\Users\\…\\Documenti.',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strona {pages}': 'pagina {pages}',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strony {pages}': 'pagine {pages}',
    # widgets.py:280  |  self.title.setText(tr("Proszę czekać…") if self._title_src is None else str(self._title_src))
    'Proszę czekać…': 'Attendere…',
    # widgets.py:387  |  self._rt(lambda: self.btn_add.setToolTip(tr("Dodaj wszystkie strony do dokumentu")))
    'Dodaj wszystkie strony do dokumentu': 'Aggiungi tutte le pagine al documento',
    # widgets.py:416  |  self.pill.setToolTip(tr("Stron tego pliku w nowym dokumencie: {n}", n=self.used))
    'Stron tego pliku w nowym dokumencie: {n}': 'Pagine di questo file nel nuovo documento: {n}',
    # widgets.py:524  |  TITLE_NO_FILES = N_("Ułóż swój nowy dokument")
    'Ułóż swój nowy dokument': 'Componi il tuo nuovo documento',
    # widgets.py:525  |  TITLE_HAS_FILES = N_("Dokument jest pusty")
    'Dokument jest pusty': 'Il documento è vuoto',
    # widgets.py:526  |  TEXT_NO_FILES = N_("Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, "
    'Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, usuwać, łączyć w jeden plik i dzielić na części.': 'Trascina qui file PDF o immagini. Potrai poi riordinare, ruotare ed eliminare le pagine, unirle in un unico file e dividerle in parti.',
    # widgets.py:528  |  TEXT_HAS_FILES = N_("Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie "
    'Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie strony wybranego pliku.': 'Seleziona le pagine nel pannello «File» e trascinale qui, oppure aggiungi subito tutte le pagine del file selezionato.',
    # widgets.py:691  |  (("Ctrl+S",), N_("Zapisz nowy dokument jako PDF")),
    'Zapisz nowy dokument jako PDF': 'Salva nuovo documento in PDF',
    # widgets.py:692  |  (("Ctrl+Shift+S",), N_("Podziel na osobne pliki")),
    'Podziel na osobne pliki': 'Dividi in file separati',
    # widgets.py:693  |  (("Ctrl+Z", "Ctrl+Y"), N_("Cofnij / ponów")),
    'Cofnij / ponów': 'Annulla / ripeti',
    # widgets.py:694  |  (("F1",), N_("Ta lista skrótów")),
    'Ta lista skrótów': 'Questo elenco di scorciatoie',
    # widgets.py:696  |  ("pages", N_("Strony"), [
    'Strony': 'Pagine',
    # widgets.py:698  |  (("Del",), N_("Usuń zaznaczone strony")),
    'Usuń zaznaczone strony': 'Elimina pagine selezionate',
    # widgets.py:699  |  (("R", "Shift+R"), N_("Obróć w prawo / w lewo")),
    'Obróć w prawo / w lewo': 'Ruota a destra / a sinistra',
    # widgets.py:700  |  (("Ctrl+D",), N_("Duplikuj zaznaczone")),
    'Duplikuj zaznaczone': 'Duplica le selezionate',
    # widgets.py:701  |  (("Ctrl+←", "Ctrl+→"), N_("Przesuń zaznaczone o jedno miejsce")),
    'Przesuń zaznaczone o jedno miejsce': 'Sposta le selezionate di una posizione',
    # widgets.py:702  |  (("Ctrl+Home", "Ctrl+End"), N_("Przenieś zaznaczone na początek / koniec")),
    'Przenieś zaznaczone na początek / koniec': "Sposta le selezionate all'inizio / alla fine",
    # widgets.py:703  |  (("K",), N_("Wstaw lub usuń cięcie za stroną")),
    'Wstaw lub usuń cięcie za stroną': 'Inserisci o rimuovi il taglio dopo la pagina',
    # widgets.py:704  |  (("Enter",), N_("Dodaj strony zaznaczone w panelu „Pliki”")),
    'Dodaj strony zaznaczone w panelu „Pliki”': 'Aggiungi le pagine selezionate nel pannello «File»',
    # widgets.py:707  |  ((N_("Spacja"),), N_("Duży podgląd strony (także dwuklik)")),
    'Duży podgląd strony (także dwuklik)': 'Anteprima grande della pagina (anche doppio clic)',
    # widgets.py:708  |  (("←", "→"), N_("Poprzednia / następna strona (duży podgląd)")),
    'Poprzednia / następna strona (duży podgląd)': 'Pagina precedente / successiva (anteprima\xa0grande)',
    # widgets.py:709  |  (("+", "−"), N_("Powiększ / pomniejsz (duży podgląd)")),
    'Powiększ / pomniejsz (duży podgląd)': 'Ingrandisci / riduci (anteprima\xa0grande)',
    # widgets.py:710  |  (("0", "W"), N_("Cała strona / dopasuj do szerokości (duży podgląd)")),
    'Cała strona / dopasuj do szerokości (duży podgląd)': 'Pagina intera / adatta alla larghezza (anteprima\xa0grande)',
    # widgets.py:711  |  (("Esc",), N_("Zamknij duży podgląd")),
    'Zamknij duży podgląd': 'Chiudi anteprima grande',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Ctrl + kółko myszy': 'Ctrl + rotellina del mouse',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Powiększenie podglądu albo rozmiar miniatur': "Zoom dell'anteprima o dimensione delle miniature",
    # widgets.py:782  |  ok = QPushButton(tr("Zamknij"))
    'Zamknij': 'Chiudi',
    # aktualizacje
    "Ustawienia": "Impostazioni",
    "Aktualizację zainstalujesz po zakończeniu bieżącej operacji.": "Potrai installare l’aggiornamento al termine dell’operazione in corso.",
    "Nowa wersja {version}": "Nuova versione {version}",
    "Pobieranie wersji {version}": "Download della versione {version}",
    "Sprawdzanie pobranego pliku…": "Verifica del file scaricato…",
    "Wersja {version} jest gotowa do instalacji": "La versione {version} è pronta per l’installazione",
    "Wersja {version} zainstaluje się przy następnym uruchomieniu": "La versione {version} verrà installata al prossimo avvio",
    "Nie udało się pobrać aktualizacji": "Impossibile scaricare l’aggiornamento",
    "Pobrany plik jest nieprawidłowy – został usunięty": "Il file scaricato non è valido: è stato eliminato",
    "Nie udało się zapisać aktualizacji na dysku": "Impossibile salvare l’aggiornamento sul disco",
    "Uruchamianie instalatora…": "Avvio del programma di installazione…",
    "Instalacja nie została rozpoczęta": "L’installazione non è stata avviata",
    "Zamknij pozostałe okna SoM PDF i spróbuj ponownie": "Chiudi le altre finestre di SoM PDF e riprova",
    "{done} z {total} MB": "{done} di {total} MB",
    "Przy każdym uruchomieniu": "A ogni avvio",
    "Raz dziennie": "Una volta al giorno",
    "Raz w tygodniu": "Una volta alla settimana",
    "Raz w miesiącu": "Una volta al mese",
    "Zainstaluj teraz": "Installa ora",
    "Przy następnym uruchomieniu": "Al prossimo avvio",
    "Pobierz": "Scarica",
    "Spróbuj ponownie": "Riprova",
    "Co nowego": "Novità",
    "Sprawdzaj automatycznie, czy jest nowa wersja": "Cerca automaticamente le nuove versioni",
    "Jak często:": "Frequenza:",
    "Sprawdź teraz": "Controlla ora",
    "Program łączy się z GitHub tylko po numer wersji i plik aktualizacji. Twoje pliki i dane nie są wysyłane.": "Il programma si collega a GitHub solo per il numero di versione e il file di aggiornamento. I tuoi file e dati non vengono inviati.",
    "Wersja przenośna tylko powiadamia o nowej wersji – pobierzesz ją ze strony programu.": "La versione portatile avvisa soltanto di una nuova versione: si scarica dalla pagina del programma.",
    "Wolne oprogramowanie na licencji {name}": "Software libero con licenza {name}",
    "Sprawdzanie…": "Controllo in corso…",
    "Masz najnowszą wersję": "Hai la versione più recente",
    "Brak połączenia z Internetem": "Nessuna connessione a Internet",
    "Nie udało się sprawdzić – spróbuj później": "Controllo non riuscito: riprova più tardi",
    "Aktualizacje działają w podpisanej wersji programu": "Gli aggiornamenti funzionano nella versione firmata del programma",
    "Aktualizacje": "Aggiornamenti",
    "O programie": "Informazioni sul programma",
    "Kod źródłowy": "Codice sorgente",
    "Licencje składników": "Licenze dei componenti",
    "Kontakt": "Contatto",
    "Ostatnie sprawdzenie: {when}": "Ultimo controllo: {when}",
    "Zaktualizowano do wersji {version}": "Aggiornato alla versione {version}",
    "Nie udało się zainstalować aktualizacji": "Impossibile installare l’aggiornamento",
    'Szukaj języka…': 'Cerca lingua…',
    'Proponowane': 'Suggerite',
    'Wszystkie języki': 'Tutte le lingue',
    'Nie ma takiego języka.': 'Lingua non disponibile.',
    'Uwagi do plików pokażą się po wskazaniu pliku na liście.': "Le note sui file vengono mostrate passando il puntatore su un file dell'elenco.",
    'Zapisany plik nie deklaruje już zgodności z {formats}.': 'Il file salvato non dichiara più la conformità a {formats}.',
    '„{name}”: ta odmiana formatu nie jest obsługiwana.': '«{name}»: questa variante del formato non è supportata.',
    '„{name}”: plik jest zbyt duży, żeby zamienić go na PDF.': '«{name}»: il file è troppo grande per essere convertito in PDF.',
    '„{name}”: zamiana na PDF trwała zbyt długo i została przerwana.': '«{name}»: la conversione in PDF è durata troppo a lungo ed è stata interrotta.',
    'Obraz 16-bitowy zapisano z 8 bitami na kolor.': "L'immagine a 16 bit è stata salvata con 8 bit per colore.",
    'Dodano tylko pierwszą klatkę animacji.': "È stato aggiunto solo il primo fotogramma dell'animazione.",
    'Obraz HDR – kolory mogą wyglądać inaczej.': 'Immagine HDR – i colori possono apparire diversi.',
    'Pominięto elementy wczytywane z innych plików.': 'Gli elementi caricati da altri file sono stati ignorati.',
    'Pominięto część efektów, których program nie obsługuje.': 'Alcuni effetti non supportati dal programma sono stati ignorati.',
    'Część czcionek zastąpiono podobnymi.': 'Alcuni caratteri sono stati sostituiti con altri simili.',
    'Plik zapisano bez podglądu złożonych warstw – strona może być pusta.': "Il file è stato salvato senza l'anteprima dei livelli uniti – la pagina può essere vuota.",
    'Plik deklaruje zgodność z {formats}.': 'Il file dichiara la conformità a {formats}.',
    'Plik zawiera podpis cyfrowy.': 'Il file contiene una firma digitale.',
    # main_window.py
    'Drukuj (Ctrl+P)': 'Stampa (Ctrl+P)',
    'Udostępnij – kliknij albo przeciągnij, aby upuścić plik w innym programie': 'Condividi – fai clic o trascina per rilasciare il file in un altro programma',
    'Drukuj…': 'Stampa…',
    'Drukuj ten plik…': 'Stampa questo file…',
    'Drukuj zaznaczone…': 'Stampa pagine selezionate…',
    # outputs.py
    'Zapisz wydruk jako': 'Salva stampa con nome',
    'Drukowanie…': 'Stampa in corso…',
    'Kopiuj plik': 'Copia file',
    'Otwórz w innym programie…': 'Apri in un altro programma…',
    'Przygotowywanie pliku…': 'Preparazione del file…',
    'Program pocztowy nie przyjął załącznika. Plik jest w schowku – wklej go (Ctrl+V) do wiadomości.': 'Il programma di posta non ha accettato l’allegato. Il file è negli appunti – incollalo (Ctrl+V) nel messaggio.',
    'Właściciel pliku „{name}” nie pozwala go drukować. Aby wydrukować, podaj hasło właściciela.\n\nHasło:': 'Il proprietario del file «{name}» non consente di stamparlo. Per stampare, inserisci la password del proprietario.\n\nPassword:',
    'Udostępnij w Windows…': 'Condividi in Windows…',
    'Wyślij e-mailem…': 'Invia tramite e-mail…',
    'Plik jest w schowku – wklej go (Ctrl+V) w wiadomości lub folderze.': 'Il file è negli appunti – incollalo (Ctrl+V) in un messaggio o in una cartella.',
    'Otwieranie wiadomości w programie „{name}”…': 'Apertura di un messaggio nel programma «{name}»…',
    'To nie jest hasło właściciela pliku „{name}”.\n\nHasło:': 'Questa non è la password del proprietario del file «{name}».\n\nPassword:',
    'Drukowanie zablokowane': 'Stampa bloccata',
    'Wyślij e-mailem ({name})…': 'Invia tramite e-mail ({name})…',
    'Nie udało się otworzyć listy programów.': 'Impossibile aprire l’elenco dei programmi.',
    'Nie udało się otworzyć okna udostępniania.': 'Impossibile aprire la finestra di condivisione.',
    # print_dialog.py
    'Drukuj': 'Stampa',
    'Szukanie drukarek…': 'Ricerca delle stampanti…',
    'Drukarka:': 'Stampante:',
    'Inne opcje drukarki…': 'Altre opzioni della stampante…',
    'Układaj kompletami': 'Fascicola',
    'Kopie:': 'Copie:',
    'Papier:': 'Carta:',
    'Orientacja:': 'Orientamento:',
    'Rozmiar:': 'Dimensioni:',
    'Strony kartki:': 'Facciate:',
    'Kolor:': 'Colore:',
    'Jakość:': 'Qualità:',
    'Odczytywanie ustawień drukarki…': 'Lettura delle impostazioni della stampante…',
    'Ta drukarka tworzy plik z obrazami stron. Aby zachować tekst, użyj „{button}”.': 'Questa stampante crea un file con le immagini delle pagine. Per mantenere il testo, usa «{button}».',
    'Drukarka „{name}” zgłosiła błąd w trakcie drukowania.': 'La stampante «{name}» ha segnalato un errore durante la stampa.',
    'Wszystkie ({n})': 'Tutte ({n})',
    'Zaznaczone ({n})': 'Selezionate ({n})',
    'Bieżąca (nr {n})': 'Corrente (n. {n})',
    'Numery:': 'Numeri:',
    'Układ': 'Layout',
    'Brak drukarek. Dodaj drukarkę w ustawieniach Windows.': 'Nessuna stampante. Aggiungi una stampante nelle impostazioni di Windows.',
    'Własny ({w} × {h} mm)': 'Personalizzato ({w} × {h} mm)',
    'Nie udało się odczytać listy drukarek.': 'Impossibile leggere l’elenco delle stampanti.',
    'Automatycznie': 'Automatico',
    'Pionowo': 'Verticale',
    'Poziomo': 'Orizzontale',
    'Zmniejsz zbyt duże strony': 'Riduci le pagine troppo grandi',
    'Dopasuj do papieru': 'Adatta alla carta',
    'Rozmiar rzeczywisty (100%)': 'Dimensioni effettive (100%)',
    'Jednostronnie': 'Solo fronte',
    'Dwustronnie, dłuższa krawędź': 'Fronte/retro, lato lungo',
    'Dwustronnie, krótsza krawędź': 'Fronte/retro, lato corto',
    'Kolorowo': 'A colori',
    'Odcienie szarości': 'Scala di grigi',
    'Wysoka (600 dpi)': 'Alta (600 dpi)',
    'Standardowa (300 dpi)': 'Standard (300 dpi)',
    '{name} (domyślna)': '{name} (predefinita)',
    'Drukarka „{name}” jest niedostępna.': 'La stampante «{name}» non è disponibile.',
    'Drukarka „{name}” nie przyjęła wydruku.': 'La stampante «{name}» non ha accettato la stampa.',
    'Nie udało się przygotować stron do druku.': 'Impossibile preparare le pagine per la stampa.',
    'Drukowanie zakończyło się nieoczekiwanie. Sprawdź drukarkę i spróbuj ponownie.': 'La stampa è terminata in modo imprevisto. Controlla la stampante e riprova.',
    # widgets.py
    'Drukuj nowy dokument': 'Stampa il nuovo documento',
    # main_window.py
    'Edytuj stronę (Ctrl+E)': 'Modifica pagina (Ctrl+E)',
    'Edytuj stronę': 'Modifica pagina',
    'Edytuj stronę…': 'Modifica pagina…',
    # models.py
    'zmieniona': 'modificata',
    # props.py
    'Tekst': 'Testo',
    'Obraz': 'Immagine',
    'Prostokąt': 'Rettangolo',
    'Elipsa': 'Ellisse',
    'Linia': 'Linea',
    'Strzałka': 'Freccia',
    'Rysunek odręczny': 'Disegno a mano libera',
    'Znak wodny': 'Filigrana',
    'Podpis': 'Firma',
    'Ciągła': 'Continua',
    'Kreskowana': 'Tratteggiata',
    'Kropkowana': 'Punteggiata',
    'Kolor': 'Colore',
    'Podaj hasło właściciela…': 'Inserisci la password del proprietario…',
    'Pogrubienie': 'Grassetto',
    'Kursywa': 'Corsivo',
    'Podkreślenie': 'Sottolineato',
    'Wypełnienie': 'Riempimento',
    'Obrót (°)': 'Rotazione (°)',
    ('kolor', 'Brak'): 'Nessuno',
    'Czcionka': 'Carattere',
    'Rozmiar (pt)': 'Dimensione (pt)',
    'Odstęp wierszy': 'Interlinea',
    'Kolor linii': 'Colore linea',
    'Grubość (pt)': 'Spessore (pt)',
    'Rodzaj linii': 'Stile linea',
    'Krycie': 'Opacità',
    'Przenieś na wierzch': 'Porta in primo piano',
    'Przenieś na spód': 'Porta in secondo piano',
    'Usuń (Del)': 'Elimina (Canc)',
    'Do lewej': 'Allinea a sinistra',
    'Do środka': 'Centra',
    'Do prawej': 'Allinea a destra',
    'Wyjustuj': 'Giustifica',
    'Właściwości': 'Proprietà',
    'Wybierz narzędzie na górze albo kliknij obiekt dopisany do strony.\n\nDwuklik na tekście – zmiana wpisu.': 'Scegli uno strumento in alto o fai clic su un oggetto aggiunto alla pagina.\n\nFai doppio clic su un testo per modificarlo.',
    'Inny kolor…': 'Altro colore…',
    'Zaznaczone obiekty: {n}': 'Oggetti selezionati: {n}',
    'Narysuj kształt na stronie (Shift – równe boki albo kąty co 15°).': 'Disegna la forma sulla pagina (Maiusc – lati uguali o angoli a passi di 15°).',
    'Kliknij na stronie, gdzie ma być tekst, albo narysuj pole o stałej szerokości.': 'Fai clic sulla pagina nel punto in cui vuoi il testo oppure disegna un riquadro di larghezza fissa.',
    'Rysuj po stronie z wciśniętym przyciskiem myszy.': 'Disegna sulla pagina tenendo premuto il pulsante del mouse.',
    # signature.py
    'Nowy podpis': 'Nuova firma',
    'Zapamiętaj ten podpis na tym komputerze': 'Memorizza questa firma su questo computer',
    'To obraz podpisu, a nie podpis elektroniczny z certyfikatem.': "Questa è l'immagine di una firma, non una firma elettronica con certificato.",
    'Wstaw': 'Inserisci',
    'Grubość kreski': 'Spessore del tratto',
    'Cofnij kreskę': 'Annulla tratto',
    'Wyczyść': 'Cancella',
    'Imię i nazwisko': 'Nome e cognome',
    'Wybierz obraz…': 'Scegli immagine…',
    'Usuń jasne tło': 'Rimuovi lo sfondo chiaro',
    'Ile tła usunąć': 'Quanto sfondo rimuovere',
    'Wstaw podpis': 'Inserisci firma',
    'Usuń zapamiętany podpis': 'Elimina la firma memorizzata',
    'Narysuj': 'Disegna',
    'Wpisz': 'Digita',
    'Z obrazka': 'Da immagine',
    # watermark.py
    'KOPIA': 'COPIA',
    'WZÓR': 'FAC-SIMILE',
    'POUFNE': 'RISERVATO',
    'PROJEKT': 'BOZZA',
    'DO AKCEPTACJI': 'DA APPROVARE',
    'Wielkość': 'Dimensione',
    'Nad treścią': 'Sopra il contenuto',
    'Pod treścią': 'Sotto il contenuto',
    'Tylko ta strona': 'Solo questa pagina',
    'np. 1-3, 7': 'es. 1-3, 7',
    'Usuń znak wodny': 'Rimuovi filigrana',
    'Może to być plik graficzny albo pierwsza strona pliku PDF.': 'Può essere un file immagine o la prima pagina di un file PDF.',
    'Kąt (°)': 'Angolo (°)',
    'Położenie': 'Posizione',
    'Twórca czcionki „{name}” nie pozwala dołączać jej do plików PDF. Wybierz inną.': "L'autore del carattere «{name}» non consente di incorporarlo nei file PDF. Scegline un altro.",
    'Pominięte strony, których nie można zmieniać: {pages}': 'Pagine ignorate perché non modificabili: {pages}',
    # window.py
    'Właściciel pliku „{name}” nie pozwala go zmieniać. Aby zmieniać strony, podaj hasło właściciela.\n\nHasło:': 'Il proprietario del file «{name}» non consente di modificarlo. Per modificare le pagine, inserisci la password del proprietario.\n\nPassword:',
    'Edycja strony': 'Modifica della pagina',
    'Figura': 'Forma',
    'Prostokąt, elipsa, linia, strzałka, rysunek odręczny': 'Rettangolo, ellisse, linea, freccia, disegno a mano libera',
    'Gotowe': 'Fine',
    'Wstaw obraz': 'Inserisci immagine',
    'Wytnij': 'Taglia',
    'Kopiuj': 'Copia',
    'Wklej': 'Incolla',
    'Zmiany zablokowane': 'Modifiche bloccate',
    'Zmień znak wodny…': 'Modifica filigrana…',
    'Nie udało się zmienić strony {n}.\n\n{error}': 'Impossibile modificare la pagina {n}.\n\n{error}',
    'Odrzucić zmiany wprowadzone w tym oknie?': 'Vuoi ignorare le modifiche apportate in questa finestra?',
    'Odrzuć': 'Ignora modifiche',
    'Wróć do edycji': 'Torna alla modifica',
    'Tej strony nie da się zmieniać.': 'Questa pagina non può essere modificata.',
    'Właściciel pliku „{name}” nie pozwala go zmieniać.': 'Il proprietario del file «{name}» non consente di modificarlo.',
    'Nie udało się wstawić pliku „{name}”.': 'Impossibile inserire il file «{name}».',
    'Zmień tekst': 'Modifica testo',
    'Wprowadzanie zmian…': 'Applicazione delle modifiche…',
    'Zaznacz': 'Seleziona',
    'Zaznaczanie i przesuwanie (Esc)': 'Seleziona e sposta (Esc)',
    'Dopisz tekst': 'Aggiungi testo',
    'Wstaw obraz albo stronę innego pliku': "Inserisci un'immagine o una pagina di un altro file",
    'Znak wodny na wybranych stronach': 'Filigrana sulle pagine scelte',
    'Nowy podpis…': 'Nuova firma…',
    # props.py
    'Kształt': 'Forma',
    'Gradient': 'Sfumatura',
    'Grupa': 'Gruppo',
    'Zamień obraz…': 'Sostituisci immagine…',
    'Przytnij': 'Ritaglia',
    'Edytuj węzły': 'Modifica punti',
    'Otwórz grupę': 'Apri gruppo',
    'Przywróć oryginał': 'Ripristina originale',
    'Przesuwaj węzły. Dwuklik na linii dodaje węzeł, Del usuwa zaznaczony, Esc kończy.': 'Sposta i punti. Un doppio clic sulla linea aggiunge un punto, Canc elimina quello selezionato, Esc termina.',
    'Przesuń krawędzie ramki. Esc kończy. Odcięta część zostaje w pliku.': 'Sposta i bordi della cornice. Esc termina. La parte ritagliata rimane nel file.',
    # window.py
    'Zmienione strony: {n}': 'Pagine modificate: {n}',
    'Treści tej strony nie da się zmieniać.': 'Il contenuto di questa pagina non può essere modificato.',
    'Tego obiektu nie da się tak zmienić.': 'Questo oggetto non può essere modificato in questo modo.',
    'Odczytywanie strony…': 'Lettura della pagina…',
    'Usuń ze wszystkich stron': 'Elimina da tutte le pagine',
    'Treść': 'Contenuto',
    'Zmień tak samo na wszystkich stronach': 'Modifica allo stesso modo in tutte le pagine',
    # props.py
    'Znaki, których nie ma w czcionkach tej strony: {chars}. Zapisuje je czcionka {font}.': 'Caratteri non presenti nei tipi di carattere di questa pagina: {chars}. Vengono scritti con il tipo di carattere {font}.',
    'Znaki, których nie da się zapisać: {chars}': 'Caratteri che non è possibile scrivere: {chars}',
    'Kliknij tekst, obraz, kształt albo grupę na stronie – można je przesuwać, zmieniać i usuwać.\n\nDwuklik – zmiana wpisu, węzły kształtu, przycinanie obrazu, wnętrze grupy.': "Fai clic su un testo, un'immagine, una forma o un gruppo nella pagina – puoi spostarli, modificarli ed eliminarli.\n\nDoppio clic – modifica del testo, punti della forma, ritaglio dell'immagine, interno del gruppo.",
    # window.py
    'W tym wierszu nie da się zmienić wpisu. Można go przesunąć, usunąć albo zmienić jego wygląd.': "Le parole di questa riga non possono essere modificate. Puoi spostare la riga, eliminarla o modificarne l'aspetto.",
    'Zmieniaj tekst, obrazy i rysunki, które są już na stronie': 'Modifica il testo, le immagini e i disegni già presenti nella pagina',
    # main_window.py
    'Zapisz i podpisz cyfrowo': 'Salva e firma digitalmente',
    '{stem}_podpisany.pdf': '{stem}_firmato.pdf',
    'Wcześniejszy podpis cyfrowy nie przeszedł do zapisanego pliku.': 'La firma digitale precedente non è stata trasferita nel file salvato.',
    'Zapisz i podpisz': 'Salva e firma',
    'Zapisano i podpisano „{name}”': 'Salvato e firmato: «{name}»',
    'Zapisywanie i podpisywanie…': 'Salvataggio e firma…',
    # note_props.py
    'Zakreślenie': 'Evidenziazione',
    'Przekreślenie': 'Barrato',
    'Notatka': 'Nota',
    'Pole tekstowe': 'Campo di testo',
    'Pole wyboru': 'Casella di controllo',
    'Lista': 'Elenco',
    'Przycisk': 'Pulsante',
    'Pole podpisu cyfrowego': 'Campo firma digitale',
    'Zakreśl': 'Evidenzia',
    'Podkreśl': 'Sottolinea',
    'Przekreśl': 'Barra',
    'Strona': 'Pagina',
    'może być pusty': 'può essere vuoto',
    'Autor': 'Autore',
    'Wyczyść pole': 'Cancella campo',
    'Ten odnośnik wykonuje inną czynność (np. otwiera plik). Można go usunąć albo zmienić jego cel.': "Questo collegamento esegue un'altra azione (ad es. apre un file). Puoi eliminarlo o modificarne la destinazione.",
    'Podpis cyfrowy wstawia „Zapisz i podpisz…” w oknie programu.': 'La firma digitale si inserisce con «Salva e firma…» nella finestra del programma.',
    'Prowadzi do': 'Porta a',
    'adres@przyklad.pl': 'nome@esempio.it',
    'Adres WWW': 'Indirizzo web',
    'E-mail': 'E-mail',
    'Strony, do której prowadzi ten odnośnik, nie ma w nowym dokumencie – nie zostanie zapisany.': 'La pagina a cui porta questo collegamento non è nel nuovo documento – il collegamento non verrà salvato.',
    'Przycisków formularza program nie uruchamia.': 'Il programma non esegue i pulsanti dei moduli.',
    'To nie jest poprawny adres.': 'Questo indirizzo non è valido.',
    'To pole jest tylko do odczytu.': 'Questo campo è di sola lettura.',
    'Tego pola nie da się tu wypełnić.': 'Questo campo non può essere compilato qui.',
    'Najwięcej znaków: {n}': 'Numero massimo di caratteri: {n}',
    'Ten komentarz jest zablokowany przed zmianami.': 'Questo commento è bloccato e non può essere modificato.',
    'Ten komentarz można tylko usunąć.': 'Questo commento può solo essere eliminato.',
    # window.py
    'Odnośnik': 'Collegamento',
    'Odnośniki na stronie': 'Collegamenti nella pagina',
    'Komentarz': 'Commento',
    'Zakreślenia i notatki': 'Evidenziazioni e note',
    'Formularz': 'Modulo',
    'Wypełnij pola formularza': 'Compila i campi del modulo',
    'Narysuj ramkę w miejscu, które ma prowadzić do strony WWW, adresu e-mail albo innej strony.\n\nRamki pokazują odnośniki, które już tu są.': "Disegna una cornice nel punto che deve portare a una pagina web, a un indirizzo e-mail o a un'altra pagina.\n\nLe cornici mostrano i collegamenti già presenti.",
    'Podaj, dokąd prowadzi odnośnik – bez tego ramka zniknie.': 'Indica dove porta il collegamento – altrimenti la cornice scomparirà.',
    'Na tej stronie nie ma pól do wypełnienia.': 'In questa pagina non ci sono campi da compilare.',
    'Kliknij miejsce na stronie.': 'Fai clic in un punto della pagina.',
    'Przeciągnij po tekście strony albo kliknij dwukrotnie słowo.': 'Trascina sul testo della pagina o fai doppio clic su una parola.',
    'Kliknij pole i wpisz tekst albo wybierz. Tab – następne pole, spacja – zaznacz.': 'Fai clic su un campo e digita il testo o scegli. Tab – campo successivo, Spazio – seleziona.',
    'Ten formularz wylicza część pól skryptem. Program skryptów nie uruchamia – sprawdź te pola.': 'Questo modulo calcola alcuni campi con uno script. Il programma non esegue gli script – controlla quei campi.',
    # dialog.py
    'Nie ma dostępu do klucza prywatnego tego certyfikatu. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i spróbuj ponownie.': 'Impossibile accedere alla chiave privata di questo certificato. Inserisci la carta o accedi al programma del fornitore del certificato e riprova.',
    'Kod PIN jest błędny albo karta jest zablokowana.': 'Il PIN è errato o la carta è bloccata.',
    'Tego certyfikatu nie ma już w Windows. Odśwież listę i wybierz go ponownie.': "Questo certificato non è più presente in Windows. Aggiorna l'elenco e sceglilo di nuovo.",
    'Kontrola gotowego podpisu nie powiodła się – plik nie został zapisany.': 'La verifica della firma creata non è riuscita – il file non è stato salvato.',
    'Nie udało się pobrać znacznika czasu – plik nie został zapisany. Sprawdź adres serwera i połączenie z internetem albo podpisz bez znacznika czasu.': "Impossibile ottenere la marca temporale – il file non è stato salvato. Controlla l'indirizzo del server e la connessione a Internet oppure firma senza marca temporale.",
    'Tego pliku PDF nie da się podpisać.': 'Questo file PDF non può essere firmato.',
    'Autor zamknął ten plik podpisem, który nie pozwala dodać tu kolejnego.': "L'autore ha chiuso questo file con una firma che non consente di aggiungerne un'altra qui.",
    'W zapisanym pliku nie ma wybranego pola podpisu.': 'Il file salvato non contiene il campo firma scelto.',
    'Windows nie złożył podpisu (kod {code}).': 'Windows non ha creato la firma (codice {code}).',
    '{issuer} · ważny do {date}': '{issuer} · valido fino al {date}',
    'Podpis pokazuje, kto podpisał plik i czy ktoś go potem zmienił.': 'La firma mostra chi ha firmato il file e se qualcuno lo ha modificato in seguito.',
    'Certyfikat': 'Certificato',
    'Odśwież': 'Aggiorna',
    'Nie ma tu żadnego certyfikatu z kluczem prywatnym. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i kliknij „{button}”.': "Qui non c'è nessun certificato con chiave privata. Inserisci la carta o accedi al programma del fornitore del certificato e fai clic su «{button}».",
    'np. Zatwierdzam treść': 'es. Approvo il contenuto',
    'Dodaj znacznik czasu z serwera': 'Aggiungi marca temporale da un server',
    'Adres serwera': 'Indirizzo del server',
    'Adres serwera podaje dostawca certyfikatu. Wychodzi do niego tylko skrót podpisu, bez dokumentu.': "L'indirizzo del server è indicato dal fornitore del certificato. Gli viene inviata solo l'impronta della firma, senza il documento.",
    'Zapisz i podpisz…': 'Salva e firma…',
    'Stracił ważność {date} · {issuer}': 'Scaduto il {date} · {issuer}',
    'Ważny dopiero od {date} · {issuer}': 'Valido solo dal {date} · {issuer}',
    'Nie służy do podpisywania dokumentów · {issuer}': 'Non adatto alla firma di documenti · {issuer}',
    'Podpisano cyfrowo': 'Firmato digitalmente',
    'W polu „{name}” na stronie {page}': 'Nel campo «{name}» a pagina {page}',
    'Prawy dolny róg': 'Angolo in basso a destra',
    'Lewy dolny róg': 'Angolo in basso a sinistra',
    'Prawy górny róg': 'Angolo in alto a destra',
    'Lewy górny róg': 'Angolo in alto a sinistra',
    'Widoczny znak': 'Contrassegno visibile',
    'Powód (opcjonalnie)': 'Motivo (facoltativo)',
    'Bez znaku': 'Senza contrassegno',
    'Na pierwszej stronie': 'Sulla prima pagina',
    'Na ostatniej stronie': "Sull'ultima pagina",
    # update_ui.py
    'Adres skopiowany': 'Indirizzo copiato',
    'Nie udało się otworzyć programu „{name}”.': 'Impossibile aprire il programma «{name}».',
    'Nie znaleziono programu pocztowego': 'Nessun programma di posta trovato',
    'Kopiuj adres e-mail': 'Copia indirizzo e-mail',
    # props.py
    'Zmieniaj cały akapit': 'Modifica tutto il paragrafo',
    'Tekst zawija się i przechodzi do następnych wierszy akapitu': 'Il testo va a capo e prosegue nelle righe successive del paragrafo',
}

PLURALS: dict = {
    # main_window.py:1099  |  pl: Dodaj {n} plik / Dodaj {n} pliki / Dodaj {n} plików  |  form: 2
    'Dodaj {n} plik': ('Aggiungi {n} file', 'Aggiungi {n} file'),
    # main_window.py:1114, main_window.py:1539, widgets.py:412  |  pl: {n} strona / {n} strony / {n} stron  |  form: 2
    '{n} strona': ('{n} pagina', '{n} pagine'),
    # main_window.py:1116  |  pl: Dodano {n} plik ({pages}) / Dodano {n} pliki ({pages}) / Dodano {n} plików ({pages})  |  form: 2
    'Dodano {n} plik ({pages})': ('Aggiunto {n} file ({pages})', 'Aggiunti {n} file ({pages})'),
    # main_window.py:1119  |  pl: Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} pliki ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} plików ({pages}) – wybierz strony w panelu „{panel}”  |  form: 2
    'Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}”': ('Aggiunto {n} file ({pages}) – scegli le pagine nel pannello «{panel}»', 'Aggiunti {n} file ({pages}) – scegli le pagine nel pannello «{panel}»'),
    # main_window.py:1126  |  pl: Dodano {n} stronę / Dodano {n} strony / Dodano {n} stron  |  form: 2
    'Dodano {n} stronę': ('Aggiunta {n} pagina', 'Aggiunte {n} pagine'),
    # main_window.py:1292  |  pl: Usunięto „{name}” i {n} stronę z dokumentu / Usunięto „{name}” i {n} strony z dokumentu / Usunięto „{name}” i {n} stron z dokumentu  |  form: 2
    'Usunięto „{name}” i {n} stronę z dokumentu': ('«{name}» rimosso e {n} pagina eliminata dal documento', '«{name}» rimosso e {n} pagine eliminate dal documento'),
    # main_window.py:1309  |  pl: Dodano {n} stronę z „{name}” / Dodano {n} strony z „{name}” / Dodano {n} stron z „{name}”  |  form: 2
    'Dodano {n} stronę z „{name}”': ('Aggiunta {n} pagina da «{name}»', 'Aggiunte {n} pagine da «{name}»'),
    # main_window.py:1329, main_window.py:1401  |  pl: Dodaj {n} stronę / Dodaj {n} strony / Dodaj {n} stron  |  form: 2
    'Dodaj {n} stronę': ('Aggiungi {n} pagina', 'Aggiungi {n} pagine'),
    # main_window.py: nazwa kroku w historii cofania („Cofnij: …”)
    ('krok cofania', 'Dodaj {n} stronę'): ('Aggiungi {n} pagina', 'Aggiungi {n} pagine'),
    # main_window.py:1403  |  pl: Dodano {n} stronę do dokumentu / Dodano {n} strony do dokumentu / Dodano {n} stron do dokumentu  |  form: 2
    'Dodano {n} stronę do dokumentu': ('Aggiunta {n} pagina al documento', 'Aggiunte {n} pagine al documento'),
    # main_window.py:1447  |  pl: Usuń {n} stronę / Usuń {n} strony / Usuń {n} stron  |  form: 2
    'Usuń {n} stronę': ('Elimina {n} pagina', 'Elimina {n} pagine'),
    # main_window.py:1449  |  pl: Usunięto {n} stronę / Usunięto {n} strony / Usunięto {n} stron  |  form: 2
    'Usunięto {n} stronę': ('Eliminata {n} pagina', 'Eliminate {n} pagine'),
    # main_window.py:1542  |  pl: ✂ {n} część / ✂ {n} części / ✂ {n} części  |  form: 2
    '✂ {n} część': ('✂ {n} parte', '✂ {n} parti'),
    # main_window.py:1545  |  pl: Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”)  |  form: 2
    'Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”)': ('Tagli: {cuts} – puoi salvare il documento in {n} parte ({split} → «{mode}»)', 'Tagli: {cuts} – puoi salvare il documento in {n} parti ({split} → «{mode}»)'),
    # main_window.py:1587, main_window.py:1599  |  pl: zaznaczono {n} / zaznaczono {n} / zaznaczono {n}  |  form: 2
    'zaznaczono {n}': ('{n} selezionata', '{n} selezionate'),
    # main_window.py:1596, split_dialog.py:323  |  pl: {n} plik / {n} pliki / {n} plików  |  form: 2
    '{n} plik': ('{n} file', '{n} file'),
    # main_window.py:1597  |  pl: {n} strona w dokumencie / {n} strony w dokumencie / {n} stron w dokumencie  |  form: 2
    '{n} strona w dokumencie': ('{n} pagina nel documento', '{n} pagine nel documento'),
    # main_window.py:1814  |  pl: Zapisano „{name}” · {n} strona / Zapisano „{name}” · {n} strony / Zapisano „{name}” · {n} stron  |  form: 2
    'Zapisano „{name}” · {n} strona': ('Salvato «{name}» · {n} pagina', 'Salvato «{name}» · {n} pagine'),
    # main_window.py:1864  |  pl: … i {n} inny / … i {n} inne / … i {n} innych  |  form: 2
    '… i {n} inny': ('… e {n} altro', '… e altri {n}'),
    # main_window.py:1865  |  pl: W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go? / W folderze istnieją już {n} pliki o tych nazwach:\n\n{names}\n\nZastąpić je? / W folderze istnieje już {n} plików o tych nazwach:\n\n{names}\n\nZastąpić je?  |  form: 2
    'W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go?': ('Nella cartella esiste già {n} file con questo nome:\n\n{names}\n\nVuoi sostituirlo?', 'Nella cartella esistono già {n} file con questi nomi:\n\n{names}\n\nVuoi sostituirli?'),
    # main_window.py:1886  |  pl: Zapisano {n} plik w „{folder}” / Zapisano {n} pliki w „{folder}” / Zapisano {n} plików w „{folder}”  |  form: 2
    'Zapisano {n} plik w „{folder}”': ('Salvato {n} file in «{folder}»', 'Salvati {n} file in «{folder}»'),
    # main_window.py:1890  |  pl: Podzielono na {n} plik: {folder} / Podzielono na {n} pliki: {folder} / Podzielono na {n} plików: {folder}  |  form: 2
    'Podzielono na {n} plik: {folder}': ('Diviso in {n} file: {folder}', 'Diviso in {n} file: {folder}'),
    # split_dialog.py:85  |  pl: Nowy dokument  ({n} strona) / Nowy dokument  ({n} strony) / Nowy dokument  ({n} stron)  |  form: 2
    'Nowy dokument  ({n} strona)': ('Nuovo documento  ({n} pagina)', 'Nuovo documento  ({n} pagine)'),
    # split_dialog.py:88  |  pl: {name}  ({n} strona) / {name}  ({n} strony) / {name}  ({n} stron)  |  form: 2
    '{name}  ({n} strona)': ('{name}  ({n} pagina)', '{name}  ({n} pagine)'),
    # split_dialog.py:268  |  pl:  str. /  str. /  str.  |  form: 2
    ('przyrostek liczby', ' str.'): (' pag.', ' pag.'),
    # split_dialog.py:269  |  pl:  część /  części /  części  |  form: 2
    ('przyrostek liczby', ' część'): (' parte', ' parti'),
    # split_dialog.py:322  |  pl: {n} cięcie / {n} cięcia / {n} cięć  |  form: 2
    '{n} cięcie': ('{n} taglio', '{n} tagli'),
    # split_dialog.py:328  |  pl: {n} strona → jeden plik / {n} strony → jeden plik / {n} stron → jeden plik  |  form: 2
    '{n} strona → jeden plik': ('{n} pagina → un solo file', '{n} pagine → un solo file'),
    # split_dialog.py:368  |  pl: Nie da się podzielić {n} strony na {parts} części. / Nie da się podzielić {n} stron na {parts} części. / Nie da się podzielić {n} stron na {parts} części.  |  form: 2
    'Nie da się podzielić {n} strony na {parts} części.': ('Impossibile dividere {n} pagina in {parts} parti.', 'Impossibile dividere {n} pagine in {parts} parti.'),
    # split_dialog.py:420  |  pl: … i {n} więcej / … i {n} więcej / … i {n} więcej  |  form: 2
    ('lista plików', '… i {n} więcej'): ('… e {n} altro', '… e altri {n}'),
    # split_dialog.py:423  |  pl: Powstanie {n} plik w folderze {folder} / Powstaną {n} pliki w folderze {folder} / Powstanie {n} plików w folderze {folder}  |  form: 2
    'Powstanie {n} plik w folderze {folder}': ('Verrà creato {n} file nella cartella {folder}', 'Verranno creati {n} file nella cartella {folder}'),
    # widgets.py:288  |  pl: {done} z {n} strony / {done} z {n} stron / {done} z {n} stron  |  form: 2
    '{done} z {n} strony': ('{done} di {n} pagina', '{done} di {n} pagine'),
    # outputs.py
    'Wysłano do drukarki „{name}” · {n} strona': ('Inviato alla stampante «{name}» · {n} pagina', 'Inviato alla stampante «{name}» · {n} pagine'),
    # print_dialog.py
    '{n} kartka': ('{n} foglio', '{n} fogli'),
    # main_window.py
    'Zmień {n} stronę': ('Modifica {n} pagina', 'Modifica {n} pagine'),


}
