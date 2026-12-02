"""Español – tłumaczenie interfejsu SoM PDF."""

MESSAGES: dict = {
    # app.py:42  |  QMessageBox.critical(None, tr("Błąd"),
    'Błąd': 'Error',
    # app.py:43  |  tr("Wystąpił nieoczekiwany błąd:\n\n{error}\n\n"
    'Wystąpił nieoczekiwany błąd:\n\n{error}\n\nSzczegóły zapisano w pliku:\n{path}': 'Se ha producido un error inesperado:\n\n{error}\n\nLos detalles se han guardado en el archivo:\n{path}',
    # app.py:221, splash.py:224  |  screen.step(0.2, tr("Uruchamianie…"), cap=0.28)
    'Uruchamianie…': 'Iniciando…',
    # app.py:237  |  screen.step(0.3, tr("Wczytywanie silnika PDF…"), cap=0.62)
    'Wczytywanie silnika PDF…': 'Cargando el motor PDF…',
    # app.py:241  |  screen.step(0.66, tr("Przygotowywanie okna…"), cap=0.9)
    'Przygotowywanie okna…': 'Preparando la ventana…',
    # app.py:250  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    'Otwieranie plików…': 'Abriendo archivos…',
    # app.py:250, splash.py:248  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    ('ładowanie', 'Gotowe'): 'Listo',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w prawo': 'giro a la derecha',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót o 180°': 'giro de 180°',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w lewo': 'giro a la izquierda',
    # main_window.py:38  |  return ";;".join((tr("PDF i obrazy ({patterns})", patterns=OPEN_PATTERNS),
    'PDF i obrazy ({patterns})': 'PDF e imágenes ({patterns})',
    # main_window.py:39  |  tr("Dokumenty PDF ({patterns})", patterns="*.pdf"),
    'Dokumenty PDF ({patterns})': 'Documentos PDF ({patterns})',
    # main_window.py:40  |  tr("Wszystkie pliki ({patterns})", patterns="*.*")))
    'Wszystkie pliki ({patterns})': 'Todos los archivos ({patterns})',
    # main_window.py:195, splash.py:223  |  self._rt(lambda: t2.setText(tr("Łączenie i dzielenie plików PDF")))
    'Łączenie i dzielenie plików PDF': 'Combinar y dividir archivos PDF',
    # main_window.py:202, main_window.py:973, widgets.py:690, widgets.py:589  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki': 'Añadir archivos',
    # main_window.py:202  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki PDF lub obrazy (Ctrl+O)': 'Añadir archivos PDF o imágenes (Ctrl+O)',
    # main_window.py:215  |  self.btn_help = self._tool("keyboard", N_("Skróty klawiszowe (F1)"))
    'Skróty klawiszowe (F1)': 'Atajos de teclado (F1)',
    # main_window.py:216  |  self.btn_panel = self._tool("panel-right", N_("Pokaż / ukryj podgląd"), checkable=True)
    'Pokaż / ukryj podgląd': 'Mostrar / ocultar vista previa',
    # main_window.py:224, main_window.py:408, main_window.py:1550  |  self.btn_split = self._button(N_("Podziel…"), "scissors", kind="soft",
    'Podziel…': 'Dividir…',
    # main_window.py:225  |  tip=N_("Podziel na osobne pliki (Ctrl+Shift+S)"))
    'Podziel na osobne pliki (Ctrl+Shift+S)': 'Dividir en archivos independientes (Ctrl+Mayús+S)',
    # main_window.py:226  |  self.btn_save = self._button(N_("Zapisz PDF"), "file-down", kind="primary",
    'Zapisz PDF': 'Guardar PDF',
    # main_window.py:227  |  tip=N_("Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)"))
    'Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)': 'Guardar el nuevo documento como un solo archivo PDF (Ctrl+S)',
    # main_window.py:295, main_window.py:1122, widgets.py:689  |  self._rt(lambda: title.setText(tr("Pliki")))
    'Pliki': 'Archivos',
    # main_window.py:300  |  self.btn_add_small = self._tool("plus", N_("Dodaj pliki (Ctrl+O)"))
    'Dodaj pliki (Ctrl+O)': 'Añadir archivos (Ctrl+O)',
    # main_window.py:322  |  tr("Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.")))
    'Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.': 'Aún no has añadido archivos.\nArrástralos a la ventana o haz clic en +.',
    # main_window.py:338  |  self._rt(lambda: lab.setText(tr("STRONY PLIKU")))
    'STRONY PLIKU': 'PÁGINAS DEL ARCHIVO',
    # main_window.py:357  |  self._rt(lambda: self.range_edit.setPlaceholderText(tr("Zaznacz strony, np. 1-3, 7")))
    'Zaznacz strony, np. 1-3, 7': 'Seleccionar páginas, p. ej. 1-3, 7',
    # main_window.py:359  |  tr("Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu")))
    'Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu': 'Escribe los números de las páginas que quieres seleccionar; Intro las añade al documento',
    # main_window.py:371  |  tip=N_("Dodaj zaznaczone strony na koniec dokumentu (Enter)"))
    'Dodaj zaznaczone strony na koniec dokumentu (Enter)': 'Añadir las páginas seleccionadas al final del documento (Intro)',
    # main_window.py:374  |  self.btn_add_all = self._button(lambda: tr("Wszystkie", ctx="strony pliku"), "files",
    ('strony pliku', 'Wszystkie'): 'Todas',
    # main_window.py:375  |  tip=N_("Dodaj wszystkie strony tego pliku"))
    'Dodaj wszystkie strony tego pliku': 'Añadir todas las páginas de este archivo',
    # main_window.py:389  |  self._rt(lambda: self.auto_add.setText(tr("Dodawaj od razu wszystkie strony")))
    'Dodawaj od razu wszystkie strony': 'Añadir todas las páginas automáticamente',
    # main_window.py:391  |  tr("Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\n"
    'Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\nWyłącz, jeśli chcesz wybierać pojedyncze strony.': 'Al añadir un archivo, todas sus páginas se colocan directamente al final del nuevo documento.\nDesactívalo si quieres elegir páginas sueltas.',
    # main_window.py:402  |  self._rt(lambda: title.setText(tr("Nowy dokument")))
    'Nowy dokument': 'Nuevo documento',
    # main_window.py:407  |  tr("Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach",
    'Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach': 'El documento tiene cortes – «{split}» → «{mode}» lo guardará en partes',
    # main_window.py:408, main_window.py:1550, split_dialog.py:144  |  split=tr("Podziel…"), mode=tr("W miejscach cięć"))))
    'W miejscach cięć': 'En los cortes',
    # main_window.py:421  |  self._rt(lambda: self.thumb_slider.setToolTip(tr("Rozmiar miniatur (Ctrl + kółko myszy)")))
    'Rozmiar miniatur (Ctrl + kółko myszy)': 'Tamaño de las miniaturas (Ctrl + rueda del ratón)',
    # main_window.py:435  |  self.tb_rot_l = self._tool("rotate-ccw", N_("Obróć w lewo (Shift+R)"))
    'Obróć w lewo (Shift+R)': 'Girar a la izquierda (Mayús+R)',
    # main_window.py:436  |  self.tb_rot_r = self._tool("rotate-cw", N_("Obróć w prawo (R)"))
    'Obróć w prawo (R)': 'Girar a la derecha (R)',
    # main_window.py:437  |  self.tb_dup = self._tool("copy", N_("Duplikuj (Ctrl+D)"))
    'Duplikuj (Ctrl+D)': 'Duplicar (Ctrl+D)',
    # main_window.py:438  |  self.tb_cut = self._tool("scissors", N_("Cięcie za stroną – miejsce podziału (K)"))
    'Cięcie za stroną – miejsce podziału (K)': 'Corte tras la página – punto de división (K)',
    # main_window.py:439  |  self.tb_reverse = self._tool("arrow-right-left", N_("Odwróć kolejność (zaznaczonych albo wszystkich)"))
    'Odwróć kolejność (zaznaczonych albo wszystkich)': 'Invertir el orden (de las seleccionadas o de todas)',
    # main_window.py:440  |  self.tb_sort = self._tool("layers", N_("Uporządkuj według plików i numerów stron"))
    'Uporządkuj według plików i numerów stron': 'Ordenar por archivos y números de página',
    # main_window.py:441  |  self.tb_delete = self._tool("trash-2", N_("Usuń zaznaczone strony (Del)"))
    'Usuń zaznaczone strony (Del)': 'Eliminar las páginas seleccionadas (Supr)',
    # main_window.py:442  |  self.tb_clear = self._tool("eraser", N_("Wyczyść cały dokument"))
    'Wyczyść cały dokument': 'Vaciar todo el documento',
    # main_window.py:475  |  tr("Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  "
    'Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  prawy przycisk – więcej opcji': 'Arrastra para cambiar el orden  ·  doble clic – vista ampliada  ·  botón derecho – más opciones',
    # main_window.py:489, widgets.py:706  |  self._rt(lambda: title.setText(tr("Podgląd")))
    'Podgląd': 'Vista previa',
    # main_window.py:559  |  tip = tr("Język interfejsu")
    'Język interfejsu': 'Idioma de la interfaz',
    # main_window.py:564  |  b.setAccessibleName(tr("Język interfejsu: {name}", name=i18n.LANGUAGES.get(lang, lang)))
    'Język interfejsu: {name}': 'Idioma de la interfaz: {name}',
    # main_window.py:577  |  self.toast.show_message(self.theme, tr("Język zmienisz po zakończeniu bieżącej operacji."), "info")
    'Język zmienisz po zakończeniu bieżącej operacji.': 'Podrás cambiar el idioma cuando termine la operación en curso.',
    # main_window.py:584  |  self.toast.show_message(self.theme, tr("Język: {name}", name=i18n.LANGUAGES.get(lang, lang)), "info")
    'Język: {name}': 'Idioma: {name}',
    # main_window.py:647, main_window.py:1710  |  self.a_open = self._action(N_("Dodaj pliki…"), self.open_files, QKeySequence.Open)
    'Dodaj pliki…': 'Añadir archivos…',
    # main_window.py:648  |  self.a_save = self._action(N_("Zapisz jako PDF…"), self.save_document, QKeySequence.Save)
    'Zapisz jako PDF…': 'Guardar como PDF…',
    # main_window.py:649  |  self.a_split = self._action(N_("Podziel na pliki…"), self.split_document, "Ctrl+Shift+S")
    'Podziel na pliki…': 'Dividir en archivos…',
    # main_window.py:650, widgets.py:727, widgets.py:732  |  self.a_help = self._action(N_("Skróty klawiszowe"), self.show_shortcuts, "F1")
    'Skróty klawiszowe': 'Atajos de teclado',
    # main_window.py:653, main_window.py:664, main_window.py:1728, main_window.py:1709  |  self.a_select_all = self._action(N_("Zaznacz wszystkie"), self.select_all_comp, QKeySequence.SelectAll,
    'Zaznacz wszystkie': 'Seleccionar todo',
    # main_window.py:655, main_window.py:1707  |  self.a_delete = self._action(N_("Usuń"), self.delete_selected, [QKeySequence.Delete, "Backspace"], g, wc)
    'Usuń': 'Eliminar',
    # main_window.py:656, main_window.py:1697  |  self.a_rot_r = self._action(N_("Obróć w prawo"), lambda: self.rotate_selected(90), "R", g, wc)
    'Obróć w prawo': 'Girar a la derecha',
    # main_window.py:657, main_window.py:1698  |  self.a_rot_l = self._action(N_("Obróć w lewo"), lambda: self.rotate_selected(-90), "Shift+R", g, wc)
    'Obróć w lewo': 'Girar a la izquierda',
    # main_window.py:658, main_window.py:1699  |  self.a_dup = self._action(N_("Duplikuj"), self.duplicate_selected, "Ctrl+D", g, wc)
    'Duplikuj': 'Duplicar',
    # main_window.py:659, main_window.py:1472, main_window.py:1700  |  self.a_cut = self._action(N_("Cięcie za stroną"), self.toggle_cut, "K", g, wc)
    'Cięcie za stroną': 'Corte tras la página',
    # main_window.py:660  |  self.a_left = self._action(N_("Przesuń w lewo"), lambda: self.move_selected(-1), "Ctrl+Left", g, wc)
    'Przesuń w lewo': 'Mover a la izquierda',
    # main_window.py:661  |  self.a_right = self._action(N_("Przesuń w prawo"), lambda: self.move_selected(1), "Ctrl+Right", g, wc)
    'Przesuń w prawo': 'Mover a la derecha',
    # main_window.py:662, main_window.py:1702  |  self.a_home = self._action(N_("Przenieś na początek"), lambda: self.move_selected_to(0), "Ctrl+Home", g, wc)
    'Przenieś na początek': 'Mover al principio',
    # main_window.py:663, main_window.py:1703  |  self.a_end = self._action(N_("Przenieś na koniec"), lambda: self.move_selected_to(None), "Ctrl+End", g, wc)
    'Przenieś na koniec': 'Mover al final',
    # main_window.py:666, widgets.py:388  |  self.a_remove_file = self._action(N_("Usuń plik z listy"), self._remove_current_file, QKeySequence.Delete,
    'Usuń plik z listy': 'Quitar el archivo de la lista',
    # main_window.py:704, main_window.py:1435  |  self.a_undo = self.ws.undo.createUndoAction(self, tr("Cofnij"))
    'Cofnij': 'Deshacer',
    # main_window.py:706  |  self.a_redo = self.ws.undo.createRedoAction(self, tr("Ponów"))
    'Ponów': 'Rehacer',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    'Cofnij: {action} (Ctrl+Z)': 'Deshacer: {action} (Ctrl+Z)',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    'Cofnij (Ctrl+Z)': 'Deshacer (Ctrl+Z)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów: {action} (Ctrl+Y)': 'Rehacer: {action} (Ctrl+Y)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów (Ctrl+Y)': 'Rehacer (Ctrl+Y)',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw jasny': 'Activar el tema claro',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw ciemny': 'Activar el tema oscuro',
    # main_window.py:845  |  self.toast.show_message(self.theme, tr("Za mało miejsca na panel podglądu – użyj dużego "
    'Za mało miejsca na panel podglądu – użyj dużego podglądu (Spacja).': 'No hay espacio suficiente para el panel de vista previa – usa la vista ampliada (Espacio).',
    # main_window.py:919  |  box.setText(tr("Nowy dokument nie został zapisany."))
    'Nowy dokument nie został zapisany.': 'El nuevo documento no se ha guardado.',
    # main_window.py:920  |  box.setInformativeText(tr("Czy zapisać go przed zamknięciem programu?"))
    'Czy zapisać go przed zamknięciem programu?': '¿Quieres guardarlo antes de cerrar el programa?',
    # main_window.py:921  |  save = box.addButton(tr("Zapisz…"), QMessageBox.AcceptRole)
    'Zapisz…': 'Guardar…',
    # main_window.py:922  |  discard = box.addButton(tr("Zamknij bez zapisu"), QMessageBox.DestructiveRole)
    'Zamknij bez zapisu': 'Cerrar sin guardar',
    # main_window.py:923, main_window.py:1871, split_dialog.py:205, widgets.py:220  |  box.addButton(tr("Anuluj"), QMessageBox.RejectRole)
    'Anuluj': 'Cancelar',
    # main_window.py:981  |  msg = tr("Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:", name=name)
    'Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:': 'La contraseña de «{name}» no es correcta. Inténtalo de nuevo.\n\nContraseña:',
    # main_window.py:983  |  msg = tr("Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:", name=name)
    'Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:': 'El archivo «{name}» está protegido con contraseña.\n\nContraseña:',
    # main_window.py:985  |  text, ok = QInputDialog.getText(self, tr("Plik zabezpieczony"), msg, QLineEdit.Password)
    'Plik zabezpieczony': 'Archivo protegido',
    # main_window.py:1008  |  self.toast.show_message(self.theme, tr("W podanym folderze nie ma plików PDF ani zdjęć."), "info")
    'W podanym folderze nie ma plików PDF ani zdjęć.': 'La carpeta indicada no contiene archivos PDF ni imágenes.',
    # main_window.py:1015  |  errors: list[str] = [tr("Folder „{folder}” nie zawiera plików PDF ani zdjęć.", folder=d)
    'Folder „{folder}” nie zawiera plików PDF ani zdjęć.': 'La carpeta «{folder}» no contiene archivos PDF ni imágenes.',
    # main_window.py:1029, main_window.py:1039  |  self.overlay.start(tr("Wczytywanie plików…"), "", cancellable=False)
    'Wczytywanie plików…': 'Cargando archivos…',
    # main_window.py:1035  |  detail = tr("{i} z {n}: {name}", i=i + 1, n=len(paths), name=os.path.basename(path))
    '{i} z {n}: {name}': '{i} de {n}: {name}',
    # main_window.py:1067  |  errors.append(tr("„{name}”: {error}", name=os.path.basename(path), error=exc))
    '„{name}”: {error}': '«{name}»: {error}',
    # main_window.py:1099  |  label = Lazy.n(n, "Dodaj {n} plik", "Dodaj {n} pliki", "Dodaj {n} plików") if n else Lazy("Dodaj strony")
    'Dodaj strony': 'Añadir páginas',
    # main_window.py:1109  |  QMessageBox.warning(self, APP_NAME, tr("Nie wszystkie pliki udało się dodać:\n\n{errors}",
    'Nie wszystkie pliki udało się dodać:\n\n{errors}': 'No se han podido añadir todos los archivos:\n\n{errors}',
    # main_window.py:1128  |  self.toast.show_message(self.theme, tr("Ten plik jest już na liście."), "info")
    'Ten plik jest już na liście.': 'Este archivo ya está en la lista.',
    # main_window.py:1130  |  self.toast.show_message(self.theme, tr("Pominięto plik zabezpieczony hasłem."), "info")
    'Pominięto plik zabezpieczony hasłem.': 'Se ha omitido un archivo protegido con contraseña.',
    # main_window.py:1167  |  raise PdfError(tr("Nie udało się przetworzyć obrazu „{name}”.", name=name))
    'Nie udało się przetworzyć „{name}”.': 'No se ha podido procesar «{name}».',
    # main_window.py:1169, pdfcore.py:296  |  raise PdfError(tr("Nie udało się otworzyć obrazu „{name}” – plik jest uszkodzony "
    'Nie udało się otworzyć „{name}” – plik jest uszkodzony lub ma nieobsługiwany format.': 'No se ha podido abrir «{name}» – el archivo está dañado o tiene un formato no compatible.',
    # main_window.py:1224  |  self.src_hint.setText(tr("Tu pojawią się strony wybranego pliku.") if n == 0
    'Tu pojawią się strony wybranego pliku.': 'Aquí aparecerán las páginas del archivo seleccionado.',
    # main_window.py:1225  |  else tr("Wybierz plik z listy, aby zobaczyć jego strony."))
    'Wybierz plik z listy, aby zobaczyć jego strony.': 'Selecciona un archivo de la lista para ver sus páginas.',
    # main_window.py:1232, main_window.py:592  |  src.name = tr("{name} (poprzednia wersja)", name=src.name)
    '{name} (poprzednia wersja)': '{name} (versión anterior)',
    # main_window.py:1290  |  self.ws.apply(Lazy("Usuń plik {name}", name=src.name), items=items, order=order)
    'Usuń plik {name}': 'Quitar archivo {name}',
    # main_window.py:1296  |  msg = tr("Usunięto „{name}”", name=src.name)
    'Usunięto „{name}”': 'Se ha quitado «{name}»',
    # main_window.py:1306  |  self.ws.apply(Lazy("Dodaj strony z {name}", name=src.name), items=list(self.ws.items) + pages, select=[])
    'Dodaj strony z {name}': 'Añadir páginas de {name}',
    # main_window.py:1330  |  short, tiny = tr("Dodaj ({n})", n=n), str(n)
    'Dodaj ({n})': 'Añadir ({n})',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    'Dodaj zaznaczone': 'Añadir selección',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    ('przycisk', 'Dodaj'): 'Añadir',
    # main_window.py:1455  |  self.ws.apply(Lazy("Obróć strony"), items=pdfcore.rotate_items(self.ws.items, uids, delta), select=uids)
    'Obróć strony': 'Girar páginas',
    # main_window.py:1462  |  self.ws.apply(Lazy("Duplikuj strony"), items=items, select=copies)
    'Duplikuj strony': 'Duplicar páginas',
    # main_window.py:1470  |  self.toast.show_message(self.theme, tr("Za ostatnią stroną nie trzeba wstawiać cięcia."), "info")
    'Za ostatnią stroną nie trzeba wstawiać cięcia.': 'No hace falta insertar un corte tras la última página.',
    # main_window.py:1475  |  self.ws.apply(Lazy("Usuń cięcia"), items=pdfcore.clear_cuts(self.ws.items))
    'Usuń cięcia': 'Quitar cortes',
    # main_window.py:1481  |  self.ws.apply(Lazy("Przesuń strony"), items=pdfcore.step_items(self.ws.items, uids, delta), select=uids)
    'Przesuń strony': 'Desplazar páginas',
    # main_window.py:1488  |  self.ws.apply(Lazy("Przenieś strony"), items=pdfcore.move_items(self.ws.items, uids, t), select=uids)
    'Przenieś strony': 'Mover páginas',
    # main_window.py:1493  |  self.ws.apply(Lazy("Zmień kolejność"), items=pdfcore.move_items(self.ws.items, uids, index), select=uids)
    'Zmień kolejność': 'Cambiar el orden',
    # main_window.py:1500  |  self.ws.apply(Lazy("Odwróć kolejność zaznaczonych"), items=pdfcore.reverse_items(self.ws.items, uids),
    'Odwróć kolejność zaznaczonych': 'Invertir el orden de la selección',
    # main_window.py:1503  |  self.ws.apply(Lazy("Odwróć kolejność"), items=pdfcore.reverse_items(self.ws.items))
    'Odwróć kolejność': 'Invertir el orden',
    # main_window.py:1508  |  self.ws.apply(Lazy("Uporządkuj według plików"), items=pdfcore.sort_by_source(self.ws.items, self.ws.order))
    'Uporządkuj według plików': 'Ordenar por archivos',
    # main_window.py:1514  |  self.ws.apply(Lazy("Wyczyść dokument"), items=[], select=[])
    'Wyczyść dokument': 'Vaciar el documento',
    # main_window.py:1515  |  self._undo_toast(tr("Usunięto wszystkie strony ({n})", n=n))
    'Usunięto wszystkie strony ({n})': 'Se han eliminado todas las páginas ({n})',
    # main_window.py:1612  |  detail = tr("{name}, s. {page}", name=src.name, page=it.page + 1)
    '{name}, s. {page}': '{name}, pág. {page}',
    # main_window.py:1621, main_window.py:1615  |  label = tr("Strona {n} z {count}", n=row + 1, count=src.page_count)
    'Strona {n} z {count}': 'Página {n} de {count}',
    # main_window.py:1705  |  add(tr("Zapisz zaznaczone jako PDF…"), self.save_selected, "file-down")
    'Zapisz zaznaczone jako PDF…': 'Guardar selección como PDF…',
    # main_window.py:1713  |  add(tr("Usuń wszystkie cięcia"), self.clear_cuts, "eraser")
    'Usuń wszystkie cięcia': 'Quitar todos los cortes',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu ({n})': 'Añadir al documento ({n})',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu': 'Añadir al documento',
    # main_window.py:1725, main_window.py:1694  |  self._menu_add(m, tr("Duży podgląd"), lambda: self._open_large_preview("src", row), "eye", "Space",
    'Duży podgląd': 'Vista ampliada',
    # main_window.py:1729, main_window.py:1742, widgets.py:588  |  self._menu_add(m, tr("Dodaj wszystkie strony"), lambda: self.add_all_pages(self.src_model.sid), "files")
    'Dodaj wszystkie strony': 'Añadir todas las páginas',
    # main_window.py:1743  |  self._menu_add(m, tr("Podziel ten plik…"), lambda: self.split_document(source=sid), "scissors")
    'Podziel ten plik…': 'Dividir este archivo…',
    # main_window.py:1745, main_window.py:1816  |  self._menu_add(m, tr("Pokaż w folderze"), lambda: self._reveal(src.path), reveal_icon)
    'Pokaż w folderze': 'Mostrar en la carpeta',
    # main_window.py:1747  |  self._menu_add(m, tr("Usuń z listy"), lambda: self.remove_source(sid), "x", "Delete")
    'Usuń z listy': 'Quitar de la lista',
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    '{stem}_nowy.pdf': '{stem}_nuevo.pdf',
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    'dokument.pdf': 'documento.pdf',
    # main_window.py:1759  |  return tr("połączony.pdf")
    'połączony.pdf': 'combinado.pdf',
    # main_window.py:1765  |  QMessageBox.warning(self, APP_NAME, tr("Plik „{name}” jest bardzo duży i pozostaje otwarty jako "
    'Plik „{name}” jest bardzo duży i pozostaje otwarty jako źródło – nie można go nadpisać. Wybierz inną nazwę.': 'El archivo «{name}» es muy grande y sigue abierto como origen – no se puede sobrescribir. Elige otro nombre.',
    # main_window.py:1788  |  self.toast.show_message(self.theme, tr("Dokument jest pusty – najpierw dodaj strony."), "warn")
    'Dokument jest pusty – najpierw dodaj strony.': 'El documento está vacío – primero añade páginas.',
    # main_window.py:1791  |  path, _ = QFileDialog.getSaveFileName(self, tr("Zapisz jako PDF"),
    'Zapisz jako PDF': 'Guardar como PDF',
    # main_window.py:1793  |  tr("Dokument PDF ({patterns})", patterns="*.pdf"))
    'Dokument PDF ({patterns})': 'Documento PDF ({patterns})',
    # main_window.py:1818  |  self._set_status(lambda: tr("Zapisano: {path}", path=path))
    'Zapisano: {path}': 'Guardado: {path}',
    # main_window.py:1822  |  self._run_job(tr("Zapisywanie dokumentu…"), job, done)
    'Zapisywanie dokumentu…': 'Guardando el documento…',
    # main_window.py:1834  |  self.toast.show_message(self.theme, tr("Najpierw dodaj plik PDF do podzielenia."), "warn")
    'Najpierw dodaj plik PDF do podzielenia.': 'Primero añade un archivo PDF para dividirlo.',
    # main_window.py:1870  |  yes = box.addButton(tr("Zastąp"), QMessageBox.AcceptRole)
    'Zastąp': 'Reemplazar',
    # main_window.py:1888  |  self.toast.show_message(self.theme, msg, "ok", tr("Otwórz folder"), lambda: self._open_folder(plan.folder),
    'Otwórz folder': 'Abrir carpeta',
    # main_window.py:1893  |  self._run_job(tr("Dzielenie na pliki…"), job, done)
    'Dzielenie na pliki…': 'Dividiendo en archivos…',
    # main_window.py:1914  |  self.toast.show_message(self.theme, tr("Anulowano."), "info")
    'Anulowano.': 'Operación cancelada.',
    # main_window.py:1932  |  bridge.failed.emit(tr("Nieoczekiwany błąd: {error}", error=exc))
    'Nieoczekiwany błąd: {error}': 'Error inesperado: {error}',
    # main_window.py:1939  |  self.overlay.set_detail(Lazy("Przerywanie…"))
    'Przerywanie…': 'Cancelando…',
    # models.py:188  |  parts = [tr("Strona {n} · {file}, s. {page}", n=index.row() + 1, file=name, page=it.page + 1)]
    'Strona {n} · {file}, s. {page}': 'Página {n} · {file}, pág. {page}',
    # models.py:192  |  parts.append(tr("cięcie za stroną"))
    'cięcie za stroną': 'corte tras la página',
    # models.py:195, models.py:255, models.py:252  |  return tr("Strona {n}", n=index.row() + 1)
    'Strona {n}': 'Página {n}',
    # models.py:248  |  head = tr("Strona {n} · jest już w nowym dokumencie", n=p + 1)
    'Strona {n} · jest już w nowym dokumencie': 'Página {n} · ya está en el nuevo documento',
    # models.py:250  |  head = tr("Strona {n} · w nowym dokumencie {count}×", n=p + 1, count=n)
    'Strona {n} · w nowym dokumencie {count}×': 'Página {n} · {count}× en el nuevo documento',
    # models.py:253  |  return "\n".join((head, tr("Przeciągnij do dokumentu albo naciśnij Enter")))
    'Przeciągnij do dokumentu albo naciśnij Enter': 'Arrástrala al documento o pulsa Intro',
    # pdfcore.py:260  |  raise PdfError(tr("„{path}” jest folderem.", path=path))
    '„{path}” jest folderem.': '«{path}» es una carpeta.',
    # pdfcore.py:262  |  raise PdfError(tr("Nie znaleziono pliku „{path}”.", path=path))
    'Nie znaleziono pliku „{path}”.': 'No se encuentra el archivo «{path}».',
    # pdfcore.py:264  |  raise PdfError(tr("„{name}” nie jest plikiem PDF ani obrazem.", name=name))
    '„{name}” nie jest plikiem PDF ani obrazem.': '«{name}» no es un archivo PDF ni una imagen.',
    # pdfcore.py:271  |  raise PdfError(tr("Plik „{name}” jest pusty (0 B).", name=name))
    'Plik „{name}” jest pusty (0 B).': 'El archivo «{name}» está vacío (0 B).',
    # pdfcore.py:291  |  raise PdfError(tr("Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?",
    'Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?': 'No se puede acceder al archivo «{name}». Puede que esté abierto en otro programa.',
    # pdfcore.py:298  |  raise PdfError(tr("Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.",
    'Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.': 'No se ha podido abrir «{name}»: el archivo está dañado o no es un PDF.',
    # pdfcore.py:309  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.': '«{name}» tiene la extensión .pdf, pero es una imagen dañada.',
    # pdfcore.py:312  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.': '«{name}» tiene la extensión .pdf, pero no es un documento PDF.',
    # pdfcore.py:321  |  raise PasswordCancelled(tr("Pominięto zabezpieczony plik „{name}”.", name=name))
    'Pominięto zabezpieczony plik „{name}”.': 'Se ha omitido el archivo protegido «{name}».',
    # pdfcore.py:330  |  raise PdfError(tr("Plik „{name}” nie zawiera żadnych stron.", name=name))
    'Plik „{name}” nie zawiera żadnych stron.': 'El archivo «{name}» no contiene ninguna página.',
    # pdfcore.py:516  |  raise RangeError(tr("Zakres „{part}” wykracza poza strony 1–{n}.", part=part.strip(), n=n))
    'Zakres „{part}” wykracza poza strony 1–{n}.': 'El intervalo «{part}» excede las páginas disponibles (1–{n}).',
    # pdfcore.py:522  |  raise RangeError(tr("Strona {page} nie istnieje (dostępne 1–{n}).", page=v, n=n))
    'Strona {page} nie istnieje (dostępne 1–{n}).': 'La página {page} no existe (disponibles: 1–{n}).',
    # pdfcore.py:524  |  raise RangeError(tr("Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-", part=part.strip()[:30]))
    'Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-': 'No se reconoce el fragmento «{part}». Ejemplo: 1-3, 5, 8-',
    # pdfcore.py:541  |  raise RangeError(tr("Wpisz zakresy stron, np. 1-3, 4-6, 7-"))
    'Wpisz zakresy stron, np. 1-3, 4-6, 7-': 'Escribe intervalos de páginas, p. ej. 1-3, 4-6, 7-',
    # pdfcore.py:615  |  return name or tr("dokument", ctx="domyślna nazwa pliku")
    ('domyślna nazwa pliku', 'dokument'): 'documento',
    # pdfcore.py:652  |  raise RangeError(tr("Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} "
    'Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} i {to_field}.': 'El patrón de nombre solo puede contener los campos {name_field}, {nr_field}, {from_field} y {to_field}.',
    # pdfcore.py:662  |  raise RangeError(tr("Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól "
    'Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól ({name_field}, {nr_field}, {from_field}, {to_field}).': 'Patrón de nombre no válido – revisa las llaves {braces} y los nombres de los campos ({name_field}, {nr_field}, {from_field}, {to_field}).',
    # pdfcore.py:903  |  raise PdfError(tr("Brakuje pliku źródłowego dla części stron."))
    'Brakuje pliku źródłowego dla części stron.': 'Falta el archivo de origen de algunas páginas.',
    # pdfcore.py:921  |  raise PdfError(tr("Nie udało się skopiować stron z „{name}”.", name=src.name))
    'Nie udało się skopiować stron z „{name}”.': 'No se han podido copiar las páginas de «{name}».',
    # pdfcore.py:973  |  return None if os.path.isabs(folder) else tr("Podaj pełną ścieżkę folderu.")
    'Podaj pełną ścieżkę folderu.': 'Escribe la ruta completa de la carpeta.',
    # pdfcore.py:979, pdfcore.py:991  |  return tr("Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.", folder=folder)
    'Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.': 'No tienes permiso para guardar en la carpeta «{folder}». Elige otra carpeta.',
    # pdfcore.py:981  |  return tr("Nie można użyć folderu „{folder}”.", folder=folder)
    'Nie można użyć folderu „{folder}”.': 'No se puede usar la carpeta «{folder}».',
    # pdfcore.py:993  |  raise PdfError(tr("Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.",
    'Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.': 'No se puede usar la carpeta «{folder}» – comprueba que la ruta sea correcta.',
    # pdfcore.py:1005  |  raise PdfError(tr("Nie można zapisać „{name}” – plik jest otwarty w innym programie "
    'Nie można zapisać „{name}” – plik jest otwarty w innym programie albo brak uprawnień do folderu.': 'No se puede guardar «{name}» – el archivo está abierto en otro programa o no tienes permiso para guardar en la carpeta.',
    # pdfcore.py:1009  |  raise PdfError(tr("Nie można zapisać „{name}”: {reason}.", name=base, reason=exc.strerror or exc))
    'Nie można zapisać „{name}”: {reason}.': 'No se puede guardar «{name}»: {reason}.',
    # pdfcore.py:1013  |  raise PdfError(tr("Brak uprawnień do zapisu w folderze „{folder}”.", folder=folder))
    'Brak uprawnień do zapisu w folderze „{folder}”.': 'No tienes permiso para guardar en la carpeta «{folder}».',
    # pdfcore.py:1016  |  raise PdfError(tr("Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.",
    'Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.': 'No se ha podido guardar «{name}». Comprueba que haya espacio libre en el disco.',
    # pdfcore.py:1030  |  raise PdfError(tr("Dokument nie ma żadnych stron."))
    'Dokument nie ma żadnych stron.': 'El documento no tiene ninguna página.',
    # pdfcore.py:1087  |  return tr("{size} B", ctx="rozmiar pliku", size=int(v))
    ('rozmiar pliku', '{size} B'): '{size} B',
    # pdfcore.py:1090  |  return tr("{size} KB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} KB'): '{size} KB',
    # pdfcore.py:1093  |  return tr("{size} MB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} MB'): '{size} MB',
    # pdfcore.py:1094  |  return tr("{size} GB", ctx="rozmiar pliku", size=_decimal(v / 1024))
    ('rozmiar pliku', '{size} GB'): '{size} GB',
    # preview.py:111  |  self._rt(lambda: self.fail_text.setText(tr("Nie udało się wyświetlić tej strony")))
    'Nie udało się wyświetlić tej strony': 'No se ha podido mostrar esta página',
    # preview.py:446  |  tr("Brak strony do podglądu.") if large else
    'Brak strony do podglądu.': 'No hay ninguna página que mostrar.',
    # preview.py:447  |  tr("Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.")))
    'Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.': 'Haz clic en una página para verla aquí.\nHaz doble clic o pulsa Espacio para abrir la vista ampliada.',
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona (←)': 'Página anterior (←)',
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona': 'Página anterior',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona (→)': 'Página siguiente (→)',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona': 'Página siguiente',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz (−)': 'Reducir (−)',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz': 'Reducir',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ (+)': 'Ampliar (+)',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ': 'Ampliar',
    # preview.py:478  |  self._rt(lambda: self.btn_zoom.setToolTip(tr("Wybierz powiększenie")))
    'Wybierz powiększenie': 'Elegir el nivel de zoom',
    # preview.py:482  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości (W)': 'Ajustar al ancho (W)',
    # preview.py:482, preview.py:493  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości': 'Ajustar al ancho',
    # preview.py:484  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    'Cała strona (0)': 'Página completa (0)',
    # preview.py:484, preview.py:496  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    ('zoom', 'Cała strona'): 'Página completa',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Duży podgląd (Spacja)': 'Vista ampliada (Espacio)',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Zamknij (Esc)': 'Cerrar (Esc)',
    # preview.py:628  |  self._rt(lambda: self.setWindowTitle(tr("Podgląd strony")))
    'Podgląd strony': 'Vista previa de la página',
    # split_dialog.py:50  |  self.setWindowTitle(tr("Podziel na pliki"))
    'Podziel na pliki': 'Dividir en archivos',
    # split_dialog.py:58  |  title = QLabel(tr("Podziel na osobne pliki PDF"))
    'Podziel na osobne pliki PDF': 'Dividir en archivos PDF independientes',
    # split_dialog.py:62  |  sub = QLabel(tr("Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian."))
    'Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian.': 'Elige qué páginas dividir y cómo. Los archivos originales no se modificarán.',
    # split_dialog.py:78  |  grid.addWidget(QLabel(tr("Strony z:")), row, 0)
    'Strony z:': 'Páginas de:',
    # split_dialog.py:95  |  grid.addWidget(self._section(tr("SPOSÓB PODZIAŁU", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'SPOSÓB PODZIAŁU'): 'MODO DE DIVISIÓN',
    # split_dialog.py:123  |  self.ranges.setPlaceholderText(tr("np. 1-3, 4-10, 11-"))
    'np. 1-3, 4-10, 11-': 'p. ej. 1-3, 4-10, 11-',
    # split_dialog.py:125  |  add("ranges", tr("Według zakresów"), self.ranges,
    'Według zakresów': 'Por intervalos',
    # split_dialog.py:126  |  tr("Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca."))
    'Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca.': 'La coma separa archivos, «+» une fragmentos en un archivo (p.\xa0ej.\xa01-2+5) y «7-» significa desde la 7 hasta el final.',
    # split_dialog.py:132  |  add("every", tr("Co ile stron"), self._left(self.every, "every"))
    'Co ile stron': 'Páginas por archivo',
    # split_dialog.py:138  |  add("equal", tr("Na równe części"), self._left(self.parts, "equal"))
    'Na równe części': 'En partes iguales',
    # split_dialog.py:140  |  add("each", tr("Każda strona osobno"), None)
    'Każda strona osobno': 'Cada página por separado',
    # split_dialog.py:148  |  add("selected", tr("Zaznaczone strony"), self.sel_label)
    'Zaznaczone strony': 'Páginas seleccionadas',
    # split_dialog.py:150  |  grid.addWidget(self._section(tr("ZAPIS", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'ZAPIS'): 'GUARDADO',
    # split_dialog.py:153  |  grid.addWidget(QLabel(tr("Folder:")), row, 0)
    'Folder:': 'Carpeta:',
    # split_dialog.py:158  |  self.browse = QPushButton(tr("Wybierz…"))
    'Wybierz…': 'Examinar…',
    # split_dialog.py:164  |  grid.addWidget(QLabel(tr("Nazwy plików:")), row, 0)
    'Nazwy plików:': 'Nombres de archivo:',
    # split_dialog.py:174  |  ph = QLabel(tr("{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona",
    ('pola wzorca', '{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona'): '{name} – nombre del archivo, {nr} – número de parte, {from} / {to} – primera y última página',
    # split_dialog.py:194  |  lay.addWidget(self._section(tr("WYNIK", ctx="nagłówek sekcji")))
    ('nagłówek sekcji', 'WYNIK'): 'RESULTADO',
    # split_dialog.py:208  |  self.ok = QPushButton(tr("Podziel"))
    'Podziel': 'Dividir',
    # split_dialog.py:272  |  d = QFileDialog.getExistingDirectory(self, tr("Wybierz folder na pliki"),
    'Wybierz folder na pliki': 'Elegir carpeta para los archivos',
    # split_dialog.py:309, split_dialog.py:311  |  return tr("dokument", ctx="nazwa pliku")
    ('nazwa pliku', 'dokument'): 'documento',
    # split_dialog.py:319  |  self.cuts_label.setText(tr("dostępne dla nowego dokumentu"))
    'dostępne dla nowego dokumentu': 'solo disponible para el nuevo documento',
    # split_dialog.py:321  |  self.cuts_label.setText(tr("{cuts} → {files}", ctx="cięcia → pliki",
    ('cięcia → pliki', '{cuts} → {files}'): '{cuts} → {files}',
    # split_dialog.py:325  |  self.cuts_label.setText(tr("brak cięć – zaznacz stronę w dokumencie i naciśnij K"))
    'brak cięć – zaznacz stronę w dokumencie i naciśnij K': 'sin cortes – pulsa K en una página del documento',
    # split_dialog.py:330  |  else tr("brak zaznaczonych stron"))
    'brak zaznaczonych stron': 'no hay páginas seleccionadas',
    # split_dialog.py:361  |  raise RangeError(tr("Brak stron do podziału."))
    'Brak stron do podziału.': 'No hay páginas que dividir.',
    # split_dialog.py:379  |  raise RangeError(tr("Nie zaznaczono stron."))
    'Nie zaznaczono stron.': 'No hay páginas seleccionadas.',
    # split_dialog.py:388  |  self.result.setText(_span(t.muted, tr("Wpisz zakresy stron, np. 1-3, 4-6, 7- "
    'Wpisz zakresy stron, np. 1-3, 4-6, 7- albo wybierz inny sposób podziału.': 'Escribe intervalos de páginas (p. ej. 1-3, 4-6, 7-) o elige otro modo de división.',
    # split_dialog.py:406  |  self.result.setText(_span(t.danger, tr("Wybierz folder, w którym zapisać pliki.")))
    'Wybierz folder, w którym zapisać pliki.': 'Elige la carpeta donde guardar los archivos.',
    # split_dialog.py:410  |  self.result.setText(_span(t.danger, tr("Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.")))
    'Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.': 'Escribe la ruta completa de la carpeta, p. ej. C:\\Users\\…\\Documents.',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strona {pages}': 'página {pages}',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strony {pages}': 'páginas {pages}',
    # widgets.py:280  |  self.title.setText(tr("Proszę czekać…") if self._title_src is None else str(self._title_src))
    'Proszę czekać…': 'Espera un momento…',
    # widgets.py:387  |  self._rt(lambda: self.btn_add.setToolTip(tr("Dodaj wszystkie strony do dokumentu")))
    'Dodaj wszystkie strony do dokumentu': 'Añadir todas las páginas al documento',
    # widgets.py:416  |  self.pill.setToolTip(tr("Stron tego pliku w nowym dokumencie: {n}", n=self.used))
    'Stron tego pliku w nowym dokumencie: {n}': 'Páginas de este archivo en el nuevo documento: {n}',
    # widgets.py:524  |  TITLE_NO_FILES = N_("Ułóż swój nowy dokument")
    'Ułóż swój nowy dokument': 'Crea tu nuevo documento',
    # widgets.py:525  |  TITLE_HAS_FILES = N_("Dokument jest pusty")
    'Dokument jest pusty': 'El documento está vacío',
    # widgets.py:526  |  TEXT_NO_FILES = N_("Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, "
    'Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, usuwać, łączyć w jeden plik i dzielić na części.': 'Arrastra aquí archivos PDF o imágenes. Después podrás reordenar, girar y eliminar páginas, combinarlas en un solo archivo y dividirlas en partes.',
    # widgets.py:528  |  TEXT_HAS_FILES = N_("Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie "
    'Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie strony wybranego pliku.': 'Selecciona páginas en el panel «Archivos» y arrástralas aquí, o añade de una vez todas las páginas del archivo seleccionado.',
    # widgets.py:691  |  (("Ctrl+S",), N_("Zapisz nowy dokument jako PDF")),
    'Zapisz nowy dokument jako PDF': 'Guardar el nuevo documento como PDF',
    # widgets.py:692  |  (("Ctrl+Shift+S",), N_("Podziel na osobne pliki")),
    'Podziel na osobne pliki': 'Dividir en archivos independientes',
    # widgets.py:693  |  (("Ctrl+Z", "Ctrl+Y"), N_("Cofnij / ponów")),
    'Cofnij / ponów': 'Deshacer / rehacer',
    # widgets.py:694  |  (("F1",), N_("Ta lista skrótów")),
    'Ta lista skrótów': 'Esta lista de atajos',
    # widgets.py:696  |  ("pages", N_("Strony"), [
    'Strony': 'Páginas',
    # widgets.py:698  |  (("Del",), N_("Usuń zaznaczone strony")),
    'Usuń zaznaczone strony': 'Eliminar las páginas seleccionadas',
    # widgets.py:699  |  (("R", "Shift+R"), N_("Obróć w prawo / w lewo")),
    'Obróć w prawo / w lewo': 'Girar a la derecha / izquierda',
    # widgets.py:700  |  (("Ctrl+D",), N_("Duplikuj zaznaczone")),
    'Duplikuj zaznaczone': 'Duplicar la selección',
    # widgets.py:701  |  (("Ctrl+←", "Ctrl+→"), N_("Przesuń zaznaczone o jedno miejsce")),
    'Przesuń zaznaczone o jedno miejsce': 'Mover la selección una posición',
    # widgets.py:702  |  (("Ctrl+Home", "Ctrl+End"), N_("Przenieś zaznaczone na początek / koniec")),
    'Przenieś zaznaczone na początek / koniec': 'Mover la selección al principio\xa0/\xa0final',
    # widgets.py:703  |  (("K",), N_("Wstaw lub usuń cięcie za stroną")),
    'Wstaw lub usuń cięcie za stroną': 'Insertar o quitar un corte tras\xa0la\xa0página',
    # widgets.py:704  |  (("Enter",), N_("Dodaj strony zaznaczone w panelu „Pliki”")),
    'Dodaj strony zaznaczone w panelu „Pliki”': 'Añadir las páginas seleccionadas en el panel «Archivos»',
    # widgets.py:707  |  ((N_("Spacja"),), N_("Duży podgląd strony (także dwuklik)")),
    'Duży podgląd strony (także dwuklik)': 'Vista ampliada de la página (también doble clic)',
    # widgets.py:708  |  (("←", "→"), N_("Poprzednia / następna strona (duży podgląd)")),
    'Poprzednia / następna strona (duży podgląd)': 'Página anterior / siguiente (vista\xa0ampliada)',
    # widgets.py:709  |  (("+", "−"), N_("Powiększ / pomniejsz (duży podgląd)")),
    'Powiększ / pomniejsz (duży podgląd)': 'Ampliar / reducir (vista\xa0ampliada)',
    # widgets.py:710  |  (("0", "W"), N_("Cała strona / dopasuj do szerokości (duży podgląd)")),
    'Cała strona / dopasuj do szerokości (duży podgląd)': 'Página completa / ajustar al ancho (vista\xa0ampliada)',
    # widgets.py:711  |  (("Esc",), N_("Zamknij duży podgląd")),
    'Zamknij duży podgląd': 'Cerrar la vista ampliada',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Ctrl + kółko myszy': 'Ctrl + rueda del ratón',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Powiększenie podglądu albo rozmiar miniatur': 'Zoom de la vista previa o tamaño de las miniaturas',
    # widgets.py:782  |  ok = QPushButton(tr("Zamknij"))
    'Zamknij': 'Cerrar',
    # aktualizacje
    "Ustawienia": "Configuración",
    "Aktualizację zainstalujesz po zakończeniu bieżącej operacji.": "Podrá instalar la actualización cuando termine la operación actual.",
    "Nowa wersja {version}": "Nueva versión {version}",
    "Pobieranie wersji {version}": "Descargando la versión {version}",
    "Sprawdzanie pobranego pliku…": "Comprobando el archivo descargado…",
    "Wersja {version} jest gotowa do instalacji": "La versión {version} está lista para instalarse",
    "Wersja {version} zainstaluje się przy następnym uruchomieniu": "La versión {version} se instalará en el próximo inicio",
    "Nie udało się pobrać aktualizacji": "No se pudo descargar la actualización",
    "Pobrany plik jest nieprawidłowy – został usunięty": "El archivo descargado no es válido: se ha eliminado",
    "Nie udało się zapisać aktualizacji na dysku": "No se pudo guardar la actualización en el disco",
    "Uruchamianie instalatora…": "Iniciando el instalador…",
    "Instalacja nie została rozpoczęta": "La instalación no se ha iniciado",
    "Zamknij pozostałe okna SoM PDF i spróbuj ponownie": "Cierre las demás ventanas de SoM PDF e inténtelo de nuevo",
    "{done} z {total} MB": "{done} de {total} MB",
    "Przy każdym uruchomieniu": "En cada inicio",
    "Raz dziennie": "Una vez al día",
    "Raz w tygodniu": "Una vez por semana",
    "Raz w miesiącu": "Una vez al mes",
    "Zainstaluj teraz": "Instalar ahora",
    "Przy następnym uruchomieniu": "En el próximo inicio",
    "Pobierz": "Descargar",
    "Spróbuj ponownie": "Reintentar",
    "Co nowego": "Novedades",
    "Sprawdzaj automatycznie, czy jest nowa wersja": "Buscar nuevas versiones automáticamente",
    "Jak często:": "Frecuencia:",
    "Sprawdź teraz": "Comprobar ahora",
    "Program łączy się z GitHub tylko po numer wersji i plik aktualizacji. Twoje pliki i dane nie są wysyłane.": "El programa se conecta a GitHub solo para obtener el número de versión y el archivo de actualización. Sus archivos y datos no se envían.",
    "Wersja przenośna tylko powiadamia o nowej wersji – pobierzesz ją ze strony programu.": "La versión portátil solo avisa de una nueva versión; se descarga desde la página del programa.",
    "Wolne oprogramowanie na licencji {name}": "Software libre con licencia {name}",
    "Sprawdzanie…": "Comprobando…",
    "Masz najnowszą wersję": "Tiene la versión más reciente",
    "Brak połączenia z Internetem": "Sin conexión a Internet",
    "Nie udało się sprawdzić – spróbuj później": "No se pudo comprobar: inténtelo más tarde",
    "Aktualizacje działają w podpisanej wersji programu": "Las actualizaciones funcionan en la versión firmada del programa",
    "Aktualizacje": "Actualizaciones",
    "O programie": "Acerca del programa",
    "Kod źródłowy": "Código fuente",
    "Licencje składników": "Licencias de los componentes",
    "Kontakt": "Contacto",
    "Ostatnie sprawdzenie: {when}": "Última comprobación: {when}",
    "Zaktualizowano do wersji {version}": "Actualizado a la versión {version}",
    "Nie udało się zainstalować aktualizacji": "No se pudo instalar la actualización",
    'Szukaj języka…': 'Buscar idioma…',
    'Proponowane': 'Sugeridos',
    'Wszystkie języki': 'Todos los idiomas',
    'Nie ma takiego języka.': 'No existe ese idioma.',
    'Uwagi do plików pokażą się po wskazaniu pliku na liście.': 'Las notas sobre los archivos se muestran al pasar el puntero sobre un archivo de la lista.',
    'Zapisany plik nie deklaruje już zgodności z {formats}.': 'El archivo guardado ya no declara conformidad con {formats}.',
    '„{name}”: ta odmiana formatu nie jest obsługiwana.': '«{name}»: esta variante del formato no es compatible.',
    '„{name}”: plik jest zbyt duży, żeby zamienić go na PDF.': '«{name}»: el archivo es demasiado grande para convertirlo a PDF.',
    '„{name}”: zamiana na PDF trwała zbyt długo i została przerwana.': '«{name}»: la conversión a PDF ha tardado demasiado y se ha interrumpido.',
    'Obraz 16-bitowy zapisano z 8 bitami na kolor.': 'La imagen de 16 bits se ha guardado con 8 bits por color.',
    'Dodano tylko pierwszą klatkę animacji.': 'Solo se ha añadido el primer fotograma de la animación.',
    'Obraz HDR – kolory mogą wyglądać inaczej.': 'Imagen HDR – los colores pueden verse diferentes.',
    'Pominięto elementy wczytywane z innych plików.': 'Se han omitido los elementos cargados desde otros archivos.',
    'Pominięto część efektów, których program nie obsługuje.': 'Se han omitido algunos efectos no compatibles con el programa.',
    'Część czcionek zastąpiono podobnymi.': 'Algunas fuentes se han sustituido por otras similares.',
    'Plik zapisano bez podglądu złożonych warstw – strona może być pusta.': 'El archivo se guardó sin la vista previa de las capas combinadas – la página puede estar vacía.',
    'Plik deklaruje zgodność z {formats}.': 'El archivo declara conformidad con {formats}.',
    'Plik zawiera podpis cyfrowy.': 'El archivo contiene una firma digital.',
    # main_window.py
    'Drukuj (Ctrl+P)': 'Imprimir (Ctrl+P)',
    'Udostępnij – kliknij albo przeciągnij, aby upuścić plik w innym programie': 'Compartir: haz clic o arrastra para soltar el archivo en otro programa',
    'Drukuj…': 'Imprimir…',
    'Drukuj ten plik…': 'Imprimir este archivo…',
    'Drukuj zaznaczone…': 'Imprimir selección…',
    # outputs.py
    'Zapisz wydruk jako': 'Guardar impresión como',
    'Drukowanie…': 'Imprimiendo…',
    'Kopiuj plik': 'Copiar archivo',
    'Otwórz w innym programie…': 'Abrir en otro programa…',
    'Przygotowywanie pliku…': 'Preparando el archivo…',
    'Program pocztowy nie przyjął załącznika. Plik jest w schowku – wklej go (Ctrl+V) do wiadomości.': 'El programa de correo no ha aceptado el archivo adjunto. El archivo está en el portapapeles: pégalo (Ctrl+V) en el mensaje.',
    'Właściciel pliku „{name}” nie pozwala go drukować. Aby wydrukować, podaj hasło właściciela.\n\nHasło:': 'El propietario del archivo «{name}» no permite imprimirlo. Para imprimir, introduce la contraseña del propietario.\n\nContraseña:',
    'Udostępnij w Windows…': 'Compartir en Windows…',
    'Wyślij e-mailem…': 'Enviar por correo electrónico…',
    'Plik jest w schowku – wklej go (Ctrl+V) w wiadomości lub folderze.': 'El archivo está en el portapapeles: pégalo (Ctrl+V) en un mensaje o una carpeta.',
    'Otwieranie wiadomości w programie „{name}”…': 'Abriendo un mensaje en el programa «{name}»…',
    'To nie jest hasło właściciela pliku „{name}”.\n\nHasło:': 'Esta no es la contraseña del propietario del archivo «{name}».\n\nContraseña:',
    'Drukowanie zablokowane': 'Impresión bloqueada',
    'Wyślij e-mailem ({name})…': 'Enviar por correo electrónico ({name})…',
    'Nie udało się otworzyć listy programów.': 'No se ha podido abrir la lista de programas.',
    'Nie udało się otworzyć okna udostępniania.': 'No se ha podido abrir la ventana para compartir.',
    # print_dialog.py
    'Drukuj': 'Imprimir',
    'Szukanie drukarek…': 'Buscando impresoras…',
    'Drukarka:': 'Impresora:',
    'Inne opcje drukarki…': 'Otras opciones de la impresora…',
    'Układaj kompletami': 'Intercalar',
    'Kopie:': 'Copias:',
    'Papier:': 'Papel:',
    'Orientacja:': 'Orientación:',
    'Rozmiar:': 'Tamaño:',
    'Strony kartki:': 'Caras:',
    'Kolor:': 'Color:',
    'Jakość:': 'Calidad:',
    'Odczytywanie ustawień drukarki…': 'Leyendo la configuración de la impresora…',
    'Ta drukarka tworzy plik z obrazami stron. Aby zachować tekst, użyj „{button}”.': 'Esta impresora crea un archivo con imágenes de las páginas. Para conservar el texto, usa «{button}».',
    'Drukarka „{name}” zgłosiła błąd w trakcie drukowania.': 'La impresora «{name}» ha notificado un error durante la impresión.',
    'Wszystkie ({n})': 'Todas ({n})',
    'Zaznaczone ({n})': 'Seleccionadas ({n})',
    'Bieżąca (nr {n})': 'Actual (n.º {n})',
    'Numery:': 'Números:',
    'Układ': 'Diseño',
    'Brak drukarek. Dodaj drukarkę w ustawieniach Windows.': 'No hay impresoras. Añade una impresora en la configuración de Windows.',
    'Własny ({w} × {h} mm)': 'Personalizado ({w} × {h} mm)',
    'Nie udało się odczytać listy drukarek.': 'No se ha podido leer la lista de impresoras.',
    'Automatycznie': 'Automática',
    'Pionowo': 'Vertical',
    'Poziomo': 'Horizontal',
    'Zmniejsz zbyt duże strony': 'Reducir las páginas demasiado grandes',
    'Dopasuj do papieru': 'Ajustar al papel',
    'Rozmiar rzeczywisty (100%)': 'Tamaño real (100%)',
    'Jednostronnie': 'A una cara',
    'Dwustronnie, dłuższa krawędź': 'A doble cara, borde largo',
    'Dwustronnie, krótsza krawędź': 'A doble cara, borde corto',
    'Kolorowo': 'En color',
    'Odcienie szarości': 'Escala de grises',
    'Wysoka (600 dpi)': 'Alta (600 dpi)',
    'Standardowa (300 dpi)': 'Estándar (300 dpi)',
    '{name} (domyślna)': '{name} (predeterminada)',
    'Drukarka „{name}” jest niedostępna.': 'La impresora «{name}» no está disponible.',
    'Drukarka „{name}” nie przyjęła wydruku.': 'La impresora «{name}» no ha aceptado el trabajo de impresión.',
    'Nie udało się przygotować stron do druku.': 'No se han podido preparar las páginas para imprimir.',
    'Drukowanie zakończyło się nieoczekiwanie. Sprawdź drukarkę i spróbuj ponownie.': 'La impresión ha terminado de forma inesperada. Comprueba la impresora e inténtalo de nuevo.',
    # widgets.py
    'Drukuj nowy dokument': 'Imprimir el nuevo documento',
    # main_window.py
    'Edytuj stronę (Ctrl+E)': 'Editar página (Ctrl+E)',
    'Edytuj stronę': 'Editar página',
    'Edytuj stronę…': 'Editar página…',
    # models.py
    'zmieniona': 'modificada',
    # props.py
    'Tekst': 'Texto',
    'Obraz': 'Imagen',
    'Prostokąt': 'Rectángulo',
    'Elipsa': 'Elipse',
    'Linia': 'Línea',
    'Strzałka': 'Flecha',
    'Rysunek odręczny': 'Dibujo a mano alzada',
    'Znak wodny': 'Marca de agua',
    'Podpis': 'Firma',
    'Ciągła': 'Continua',
    'Kreskowana': 'Discontinua',
    'Kropkowana': 'De puntos',
    'Kolor': 'Color',
    'Podaj hasło właściciela…': 'Introducir la contraseña del propietario…',
    'Pogrubienie': 'Negrita',
    'Kursywa': 'Cursiva',
    'Podkreślenie': 'Subrayado',
    'Wypełnienie': 'Relleno',
    'Obrót (°)': 'Giro (°)',
    ('kolor', 'Brak'): 'Ninguno',
    'Czcionka': 'Fuente',
    'Rozmiar (pt)': 'Tamaño (pt)',
    'Odstęp wierszy': 'Interlineado',
    'Kolor linii': 'Color de línea',
    'Grubość (pt)': 'Grosor (pt)',
    'Rodzaj linii': 'Tipo de línea',
    'Krycie': 'Opacidad',
    'Przenieś na wierzch': 'Traer al frente',
    'Przenieś na spód': 'Enviar al fondo',
    'Usuń (Del)': 'Eliminar (Supr)',
    'Do lewej': 'Alinear a la izquierda',
    'Do środka': 'Centrar',
    'Do prawej': 'Alinear a la derecha',
    'Wyjustuj': 'Justificar',
    'Właściwości': 'Propiedades',
    'Wybierz narzędzie na górze albo kliknij obiekt dopisany do strony.\n\nDwuklik na tekście – zmiana wpisu.': 'Elige una herramienta en la parte superior o haz clic en un objeto añadido a la página.\n\nDoble clic en un texto – cambiar su contenido.',
    'Inny kolor…': 'Más colores…',
    'Zaznaczone obiekty: {n}': 'Objetos seleccionados: {n}',
    'Narysuj kształt na stronie (Shift – równe boki albo kąty co 15°).': 'Dibuja la forma en la página (Mayús – lados iguales o ángulos de 15° en 15°).',
    'Kliknij na stronie, gdzie ma być tekst, albo narysuj pole o stałej szerokości.': 'Haz clic en la página donde quieras el texto o dibuja un cuadro de ancho fijo.',
    'Rysuj po stronie z wciśniętym przyciskiem myszy.': 'Dibuja en la página manteniendo pulsado el botón del ratón.',
    # signature.py
    'Nowy podpis': 'Nueva firma',
    'Zapamiętaj ten podpis na tym komputerze': 'Recordar esta firma en este equipo',
    'To obraz podpisu, a nie podpis elektroniczny z certyfikatem.': 'Es una imagen de la firma, no una firma electrónica con certificado.',
    'Wstaw': 'Insertar',
    'Grubość kreski': 'Grosor del trazo',
    'Cofnij kreskę': 'Deshacer trazo',
    'Wyczyść': 'Borrar',
    'Imię i nazwisko': 'Nombre y apellidos',
    'Wybierz obraz…': 'Elegir imagen…',
    'Usuń jasne tło': 'Quitar el fondo claro',
    'Ile tła usunąć': 'Cuánto fondo quitar',
    'Wstaw podpis': 'Insertar la firma',
    'Usuń zapamiętany podpis': 'Eliminar la firma guardada',
    'Narysuj': 'Dibujar',
    'Wpisz': 'Escribir',
    'Z obrazka': 'Desde imagen',
    # watermark.py
    'KOPIA': 'COPIA',
    'WZÓR': 'MUESTRA',
    'POUFNE': 'CONFIDENCIAL',
    'PROJEKT': 'BORRADOR',
    'DO AKCEPTACJI': 'PARA APROBACIÓN',
    'Wielkość': 'Tamaño',
    'Nad treścią': 'Sobre el contenido',
    'Pod treścią': 'Tras el contenido',
    'Tylko ta strona': 'Solo esta página',
    'np. 1-3, 7': 'p. ej. 1-3, 7',
    'Usuń znak wodny': 'Quitar la marca de agua',
    'Może to być plik graficzny albo pierwsza strona pliku PDF.': 'Puede ser un archivo de imagen o la primera página de un archivo PDF.',
    'Kąt (°)': 'Ángulo (°)',
    'Położenie': 'Posición',
    'Twórca czcionki „{name}” nie pozwala dołączać jej do plików PDF. Wybierz inną.': 'El creador de la fuente «{name}» no permite incrustarla en archivos PDF. Elige otra.',
    'Pominięte strony, których nie można zmieniać: {pages}': 'Páginas omitidas porque no se pueden modificar: {pages}',
    # window.py
    'Właściciel pliku „{name}” nie pozwala go zmieniać. Aby zmieniać strony, podaj hasło właściciela.\n\nHasło:': 'El propietario del archivo «{name}» no permite modificarlo. Para modificar sus páginas, introduce la contraseña del propietario.\n\nContraseña:',
    'Edycja strony': 'Edición de la página',
    'Figura': 'Forma',
    'Prostokąt, elipsa, linia, strzałka, rysunek odręczny': 'Rectángulo, elipse, línea, flecha, dibujo a mano alzada',
    'Gotowe': 'Listo',
    'Wstaw obraz': 'Insertar imagen',
    'Wytnij': 'Cortar',
    'Kopiuj': 'Copiar',
    'Wklej': 'Pegar',
    'Zmiany zablokowane': 'Cambios bloqueados',
    'Zmień znak wodny…': 'Cambiar la marca de agua…',
    'Nie udało się zmienić strony {n}.\n\n{error}': 'No se ha podido modificar la página {n}.\n\n{error}',
    'Odrzucić zmiany wprowadzone w tym oknie?': '¿Descartar los cambios hechos en esta ventana?',
    'Odrzuć': 'Descartar',
    'Wróć do edycji': 'Volver a la edición',
    'Tej strony nie da się zmieniać.': 'Esta página no se puede modificar.',
    'Właściciel pliku „{name}” nie pozwala go zmieniać.': 'El propietario del archivo «{name}» no permite modificarlo.',
    'Nie udało się wstawić pliku „{name}”.': 'No se ha podido insertar el archivo «{name}».',
    'Zmień tekst': 'Cambiar el texto',
    'Wprowadzanie zmian…': 'Aplicando los cambios…',
    'Zaznacz': 'Seleccionar',
    'Zaznaczanie i przesuwanie (Esc)': 'Seleccionar y mover (Esc)',
    'Dopisz tekst': 'Añadir texto',
    'Wstaw obraz albo stronę innego pliku': 'Insertar una imagen o una página de otro archivo',
    'Znak wodny na wybranych stronach': 'Marca de agua en las páginas elegidas',
    'Nowy podpis…': 'Nueva firma…',
    # props.py
    'Kształt': 'Forma',
    'Gradient': 'Degradado',
    'Grupa': 'Grupo',
    'Zamień obraz…': 'Reemplazar imagen…',
    'Przytnij': 'Recortar',
    'Edytuj węzły': 'Editar puntos',
    'Otwórz grupę': 'Abrir grupo',
    'Przywróć oryginał': 'Restaurar el original',
    'Przesuwaj węzły. Dwuklik na linii dodaje węzeł, Del usuwa zaznaczony, Esc kończy.': 'Mueve los puntos. Doble clic en la línea añade un punto, Supr elimina el seleccionado, Esc termina.',
    'Przesuń krawędzie ramki. Esc kończy. Odcięta część zostaje w pliku.': 'Mueve los bordes del marco. Esc termina. La parte recortada se queda en el archivo.',
    # window.py
    'Zmienione strony: {n}': 'Páginas modificadas: {n}',
    'Treści tej strony nie da się zmieniać.': 'El contenido de esta página no se puede modificar.',
    'Tego obiektu nie da się tak zmienić.': 'Este objeto no se puede modificar de esta forma.',
    'Odczytywanie strony…': 'Leyendo la página…',
    'Usuń ze wszystkich stron': 'Eliminar de todas las páginas',
    'Treść': 'Contenido',
    'Zmień tak samo na wszystkich stronach': 'Aplicar el mismo cambio en todas las páginas',
    # props.py
    'Znaki, których nie ma w czcionkach tej strony: {chars}. Zapisuje je czcionka {font}.': 'Caracteres que no están en las fuentes de esta página: {chars}. Se escriben con la fuente {font}.',
    'Znaki, których nie da się zapisać: {chars}': 'Caracteres que no se pueden escribir: {chars}',
    'Kliknij tekst, obraz, kształt albo grupę na stronie – można je przesuwać, zmieniać i usuwać.\n\nDwuklik – zmiana wpisu, węzły kształtu, przycinanie obrazu, wnętrze grupy.': 'Haz clic en un texto, una imagen, una forma o un grupo de la página – puedes moverlos, modificarlos y eliminarlos.\n\nDoble clic – cambio del texto, puntos de la forma, recorte de la imagen, interior del grupo.',
    # window.py
    'W tym wierszu nie da się zmienić wpisu. Można go przesunąć, usunąć albo zmienić jego wygląd.': 'Las palabras de esta línea no se pueden modificar. Puedes mover la línea, eliminarla o cambiar su aspecto.',
    'Zmieniaj tekst, obrazy i rysunki, które są już na stronie': 'Modificar el texto, las imágenes y los dibujos que ya están en la página',
    # main_window.py
    'Zapisz i podpisz cyfrowo': 'Guardar y firmar digitalmente',
    '{stem}_podpisany.pdf': '{stem}_firmado.pdf',
    'Wcześniejszy podpis cyfrowy nie przeszedł do zapisanego pliku.': 'La firma digital anterior no se ha conservado en el archivo guardado.',
    'Zapisz i podpisz': 'Guardar y firmar',
    'Zapisano i podpisano „{name}”': 'Guardado y firmado: «{name}»',
    'Zapisywanie i podpisywanie…': 'Guardando y firmando…',
    # note_props.py
    'Zakreślenie': 'Resaltado',
    'Przekreślenie': 'Tachado',
    'Notatka': 'Nota',
    'Pole tekstowe': 'Campo de texto',
    'Pole wyboru': 'Casilla de verificación',
    'Lista': 'Lista',
    'Przycisk': 'Botón',
    'Pole podpisu cyfrowego': 'Campo de firma digital',
    'Zakreśl': 'Resaltar',
    'Podkreśl': 'Subrayar',
    'Przekreśl': 'Tachar',
    'Strona': 'Página',
    'może być pusty': 'puede quedar vacío',
    'Autor': 'Autor',
    'Wyczyść pole': 'Borrar el campo',
    'Ten odnośnik wykonuje inną czynność (np. otwiera plik). Można go usunąć albo zmienić jego cel.': 'Este enlace realiza otra acción (p. ej., abre un archivo). Puedes eliminarlo o cambiar su destino.',
    'Podpis cyfrowy wstawia „Zapisz i podpisz…” w oknie programu.': 'La firma digital se inserta con «Guardar y firmar…» en la ventana del programa.',
    'Prowadzi do': 'Lleva a',
    'adres@przyklad.pl': 'nombre@ejemplo.es',
    'Adres WWW': 'Dirección web',
    'E-mail': 'Correo',
    'Strony, do której prowadzi ten odnośnik, nie ma w nowym dokumencie – nie zostanie zapisany.': 'La página a la que lleva este enlace no está en el nuevo documento – el enlace no se guardará.',
    'Przycisków formularza program nie uruchamia.': 'El programa no ejecuta los botones de formulario.',
    'To nie jest poprawny adres.': 'Esta dirección no es válida.',
    'To pole jest tylko do odczytu.': 'Este campo es de solo lectura.',
    'Tego pola nie da się tu wypełnić.': 'Este campo no se puede rellenar aquí.',
    'Najwięcej znaków: {n}': 'Máximo de caracteres: {n}',
    'Ten komentarz jest zablokowany przed zmianami.': 'Este comentario está bloqueado contra cambios.',
    'Ten komentarz można tylko usunąć.': 'Este comentario solo se puede eliminar.',
    # window.py
    'Odnośnik': 'Enlace',
    'Odnośniki na stronie': 'Enlaces de la página',
    'Komentarz': 'Comentario',
    'Zakreślenia i notatki': 'Resaltados y notas',
    'Formularz': 'Formulario',
    'Wypełnij pola formularza': 'Rellenar los campos del formulario',
    'Narysuj ramkę w miejscu, które ma prowadzić do strony WWW, adresu e-mail albo innej strony.\n\nRamki pokazują odnośniki, które już tu są.': 'Dibuja un marco en el lugar que debe llevar a una página web, a una dirección de correo o a otra página.\n\nLos marcos muestran los enlaces que ya hay aquí.',
    'Podaj, dokąd prowadzi odnośnik – bez tego ramka zniknie.': 'Indica adónde lleva el enlace – si no, el marco desaparecerá.',
    'Na tej stronie nie ma pól do wypełnienia.': 'En esta página no hay campos para rellenar.',
    'Kliknij miejsce na stronie.': 'Haz clic en un lugar de la página.',
    'Przeciągnij po tekście strony albo kliknij dwukrotnie słowo.': 'Arrastra sobre el texto de la página o haz doble clic en una palabra.',
    'Kliknij pole i wpisz tekst albo wybierz. Tab – następne pole, spacja – zaznacz.': 'Haz clic en un campo y escribe el texto o elige. Tab – campo siguiente, Espacio – marcar.',
    'Ten formularz wylicza część pól skryptem. Program skryptów nie uruchamia – sprawdź te pola.': 'Este formulario calcula algunos campos con un script. El programa no ejecuta scripts – comprueba esos campos.',
    # dialog.py
    'Nie ma dostępu do klucza prywatnego tego certyfikatu. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i spróbuj ponownie.': 'No se puede acceder a la clave privada de este certificado. Inserta la tarjeta o inicia sesión en el programa del proveedor del certificado e inténtalo de nuevo.',
    'Kod PIN jest błędny albo karta jest zablokowana.': 'El PIN es incorrecto o la tarjeta está bloqueada.',
    'Tego certyfikatu nie ma już w Windows. Odśwież listę i wybierz go ponownie.': 'Este certificado ya no está en Windows. Actualiza la lista y vuelve a elegirlo.',
    'Kontrola gotowego podpisu nie powiodła się – plik nie został zapisany.': 'La comprobación de la firma creada ha fallado – el archivo no se ha guardado.',
    'Nie udało się pobrać znacznika czasu – plik nie został zapisany. Sprawdź adres serwera i połączenie z internetem albo podpisz bez znacznika czasu.': 'No se ha podido obtener el sello de tiempo – el archivo no se ha guardado. Comprueba la dirección del servidor y la conexión a Internet o firma sin sello de tiempo.',
    'Tego pliku PDF nie da się podpisać.': 'Este archivo PDF no se puede firmar.',
    'Autor zamknął ten plik podpisem, który nie pozwala dodać tu kolejnego.': 'El autor cerró este archivo con una firma que no permite añadir otra aquí.',
    'W zapisanym pliku nie ma wybranego pola podpisu.': 'El archivo guardado no contiene el campo de firma elegido.',
    'Windows nie złożył podpisu (kod {code}).': 'Windows no ha creado la firma (código {code}).',
    '{issuer} · ważny do {date}': '{issuer} · válido hasta el {date}',
    'Podpis pokazuje, kto podpisał plik i czy ktoś go potem zmienił.': 'La firma muestra quién ha firmado el archivo y si alguien lo ha modificado después.',
    'Certyfikat': 'Certificado',
    'Odśwież': 'Actualizar',
    'Nie ma tu żadnego certyfikatu z kluczem prywatnym. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i kliknij „{button}”.': 'Aquí no hay ningún certificado con clave privada. Inserta la tarjeta o inicia sesión en el programa del proveedor del certificado y haz clic en «{button}».',
    'np. Zatwierdzam treść': 'p. ej. Apruebo el contenido',
    'Dodaj znacznik czasu z serwera': 'Añadir sello de tiempo de un servidor',
    'Adres serwera': 'Dirección del servidor',
    'Adres serwera podaje dostawca certyfikatu. Wychodzi do niego tylko skrót podpisu, bez dokumentu.': 'La dirección del servidor la facilita el proveedor del certificado. Solo se le envía el resumen de la firma, sin el documento.',
    'Zapisz i podpisz…': 'Guardar y firmar…',
    'Stracił ważność {date} · {issuer}': 'Caducó el {date} · {issuer}',
    'Ważny dopiero od {date} · {issuer}': 'Válido solo a partir del {date} · {issuer}',
    'Nie służy do podpisywania dokumentów · {issuer}': 'No sirve para firmar documentos · {issuer}',
    'Podpisano cyfrowo': 'Firmado digitalmente',
    'W polu „{name}” na stronie {page}': 'En el campo «{name}» de la página {page}',
    'Prawy dolny róg': 'Esquina inferior derecha',
    'Lewy dolny róg': 'Esquina inferior izquierda',
    'Prawy górny róg': 'Esquina superior derecha',
    'Lewy górny róg': 'Esquina superior izquierda',
    'Widoczny znak': 'Marca visible',
    'Powód (opcjonalnie)': 'Motivo (opcional)',
    'Bez znaku': 'Sin marca',
    'Na pierwszej stronie': 'En la primera página',
    'Na ostatniej stronie': 'En la última página',
    # update_ui.py
    'Adres skopiowany': 'Dirección copiada',
    'Nie udało się otworzyć programu „{name}”.': 'No se ha podido abrir el programa «{name}».',
    'Nie znaleziono programu pocztowego': 'No se ha encontrado ningún programa de correo',
    'Kopiuj adres e-mail': 'Copiar dirección de correo',
    # props.py
    'Zmieniaj cały akapit': 'Cambiar todo el párrafo',
    'Tekst zawija się i przechodzi do następnych wierszy akapitu': 'El texto se ajusta y continúa en las líneas siguientes del párrafo',
}

PLURALS: dict = {
    # main_window.py:1099  |  pl: Dodaj {n} plik / Dodaj {n} pliki / Dodaj {n} plików  |  form: 2
    'Dodaj {n} plik': ('Añadir {n} archivo', 'Añadir {n} archivos'),
    # main_window.py:1114, main_window.py:1539, widgets.py:412  |  pl: {n} strona / {n} strony / {n} stron  |  form: 2
    '{n} strona': ('{n} página', '{n} páginas'),
    # main_window.py:1116  |  pl: Dodano {n} plik ({pages}) / Dodano {n} pliki ({pages}) / Dodano {n} plików ({pages})  |  form: 2
    'Dodano {n} plik ({pages})': ('Se ha añadido {n} archivo ({pages})', 'Se han añadido {n} archivos ({pages})'),
    # main_window.py:1119  |  pl: Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} pliki ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} plików ({pages}) – wybierz strony w panelu „{panel}”  |  form: 2
    'Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}”': ('Se ha añadido {n} archivo ({pages}) – elige las páginas en el panel «{panel}»', 'Se han añadido {n} archivos ({pages}) – elige las páginas en el panel «{panel}»'),
    # main_window.py:1126  |  pl: Dodano {n} stronę / Dodano {n} strony / Dodano {n} stron  |  form: 2
    'Dodano {n} stronę': ('Se ha añadido {n} página', 'Se han añadido {n} páginas'),
    # main_window.py:1292  |  pl: Usunięto „{name}” i {n} stronę z dokumentu / Usunięto „{name}” i {n} strony z dokumentu / Usunięto „{name}” i {n} stron z dokumentu  |  form: 2
    'Usunięto „{name}” i {n} stronę z dokumentu': ('Se ha quitado «{name}» junto con {n} página del documento', 'Se ha quitado «{name}» junto con {n} páginas del documento'),
    # main_window.py:1309  |  pl: Dodano {n} stronę z „{name}” / Dodano {n} strony z „{name}” / Dodano {n} stron z „{name}”  |  form: 2
    'Dodano {n} stronę z „{name}”': ('Se ha añadido {n} página de «{name}»', 'Se han añadido {n} páginas de «{name}»'),
    # main_window.py:1329, main_window.py:1401  |  pl: Dodaj {n} stronę / Dodaj {n} strony / Dodaj {n} stron  |  form: 2
    'Dodaj {n} stronę': ('Añadir {n} página', 'Añadir {n} páginas'),
    # main_window.py: nazwa kroku w historii cofania („Cofnij: …”)
    ('krok cofania', 'Dodaj {n} stronę'): ('Añadir {n} página', 'Añadir {n} páginas'),
    # main_window.py:1403  |  pl: Dodano {n} stronę do dokumentu / Dodano {n} strony do dokumentu / Dodano {n} stron do dokumentu  |  form: 2
    'Dodano {n} stronę do dokumentu': ('Se ha añadido {n} página al documento', 'Se han añadido {n} páginas al documento'),
    # main_window.py:1447  |  pl: Usuń {n} stronę / Usuń {n} strony / Usuń {n} stron  |  form: 2
    'Usuń {n} stronę': ('Eliminar {n} página', 'Eliminar {n} páginas'),
    # main_window.py:1449  |  pl: Usunięto {n} stronę / Usunięto {n} strony / Usunięto {n} stron  |  form: 2
    'Usunięto {n} stronę': ('Se ha eliminado {n} página', 'Se han eliminado {n} páginas'),
    # main_window.py:1542  |  pl: ✂ {n} część / ✂ {n} części / ✂ {n} części  |  form: 2
    '✂ {n} część': ('✂ {n} parte', '✂ {n} partes'),
    # main_window.py:1545  |  pl: Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”)  |  form: 2
    'Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”)': ('Cortes: {cuts} – puedes guardar el documento en {n} parte ({split} → «{mode}»)', 'Cortes: {cuts} – puedes guardar el documento en {n} partes ({split} → «{mode}»)'),
    # main_window.py:1587, main_window.py:1599  |  pl: zaznaczono {n} / zaznaczono {n} / zaznaczono {n}  |  form: 2
    'zaznaczono {n}': ('{n} seleccionada', '{n} seleccionadas'),
    # main_window.py:1596, split_dialog.py:323  |  pl: {n} plik / {n} pliki / {n} plików  |  form: 2
    '{n} plik': ('{n} archivo', '{n} archivos'),
    # main_window.py:1597  |  pl: {n} strona w dokumencie / {n} strony w dokumencie / {n} stron w dokumencie  |  form: 2
    '{n} strona w dokumencie': ('{n} página en el documento', '{n} páginas en el documento'),
    # main_window.py:1814  |  pl: Zapisano „{name}” · {n} strona / Zapisano „{name}” · {n} strony / Zapisano „{name}” · {n} stron  |  form: 2
    'Zapisano „{name}” · {n} strona': ('Se ha guardado «{name}» · {n} página', 'Se ha guardado «{name}» · {n} páginas'),
    # main_window.py:1864  |  pl: … i {n} inny / … i {n} inne / … i {n} innych  |  form: 2
    '… i {n} inny': ('… y {n} más', '… y {n} más'),
    # main_window.py:1865  |  pl: W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go? / W folderze istnieją już {n} pliki o tych nazwach:\n\n{names}\n\nZastąpić je? / W folderze istnieje już {n} plików o tych nazwach:\n\n{names}\n\nZastąpić je?  |  form: 2
    'W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go?': ('Ya existe {n} archivo con este nombre en la carpeta:\n\n{names}\n\n¿Quieres reemplazarlo?', 'Ya existen {n} archivos con estos nombres en la carpeta:\n\n{names}\n\n¿Quieres reemplazarlos?'),
    # main_window.py:1886  |  pl: Zapisano {n} plik w „{folder}” / Zapisano {n} pliki w „{folder}” / Zapisano {n} plików w „{folder}”  |  form: 2
    'Zapisano {n} plik w „{folder}”': ('Se ha guardado {n} archivo en «{folder}»', 'Se han guardado {n} archivos en «{folder}»'),
    # main_window.py:1890  |  pl: Podzielono na {n} plik: {folder} / Podzielono na {n} pliki: {folder} / Podzielono na {n} plików: {folder}  |  form: 2
    'Podzielono na {n} plik: {folder}': ('Se ha dividido en {n} archivo: {folder}', 'Se ha dividido en {n} archivos: {folder}'),
    # split_dialog.py:85  |  pl: Nowy dokument  ({n} strona) / Nowy dokument  ({n} strony) / Nowy dokument  ({n} stron)  |  form: 2
    'Nowy dokument  ({n} strona)': ('Nuevo documento  ({n} página)', 'Nuevo documento  ({n} páginas)'),
    # split_dialog.py:88  |  pl: {name}  ({n} strona) / {name}  ({n} strony) / {name}  ({n} stron)  |  form: 2
    '{name}  ({n} strona)': ('{name}  ({n} página)', '{name}  ({n} páginas)'),
    # split_dialog.py:268  |  pl:  str. /  str. /  str.  |  form: 2
    ('przyrostek liczby', ' str.'): (' pág.', ' págs.'),
    # split_dialog.py:269  |  pl:  część /  części /  części  |  form: 2
    ('przyrostek liczby', ' część'): (' parte', ' partes'),
    # split_dialog.py:322  |  pl: {n} cięcie / {n} cięcia / {n} cięć  |  form: 2
    '{n} cięcie': ('{n} corte', '{n} cortes'),
    # split_dialog.py:328  |  pl: {n} strona → jeden plik / {n} strony → jeden plik / {n} stron → jeden plik  |  form: 2
    '{n} strona → jeden plik': ('{n} página → un archivo', '{n} páginas → un archivo'),
    # split_dialog.py:368  |  pl: Nie da się podzielić {n} strony na {parts} części. / Nie da się podzielić {n} stron na {parts} części. / Nie da się podzielić {n} stron na {parts} części.  |  form: 2
    'Nie da się podzielić {n} strony na {parts} części.': ('No se puede dividir {n} página en {parts} partes.', 'No se pueden dividir {n} páginas en {parts} partes.'),
    # split_dialog.py:420  |  pl: … i {n} więcej / … i {n} więcej / … i {n} więcej  |  form: 2
    ('lista plików', '… i {n} więcej'): ('… y {n} más', '… y {n} más'),
    # split_dialog.py:423  |  pl: Powstanie {n} plik w folderze {folder} / Powstaną {n} pliki w folderze {folder} / Powstanie {n} plików w folderze {folder}  |  form: 2
    'Powstanie {n} plik w folderze {folder}': ('Se creará {n} archivo en la carpeta {folder}', 'Se crearán {n} archivos en la carpeta {folder}'),
    # widgets.py:288  |  pl: {done} z {n} strony / {done} z {n} stron / {done} z {n} stron  |  form: 2
    '{done} z {n} strony': ('{done} de {n} página', '{done} de {n} páginas'),
    # outputs.py
    'Wysłano do drukarki „{name}” · {n} strona': ('Enviado a la impresora «{name}» · {n} página', 'Enviado a la impresora «{name}» · {n} páginas'),
    # print_dialog.py
    '{n} kartka': ('{n} hoja', '{n} hojas'),
    # main_window.py
    'Zmień {n} stronę': ('Modificar {n} página', 'Modificar {n} páginas'),


}
