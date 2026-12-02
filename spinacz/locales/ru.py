"""Русский – tłumaczenie interfejsu SoM PDF."""

MESSAGES: dict = {
    # app.py:42  |  QMessageBox.critical(None, tr("Błąd"),
    'Błąd': 'Ошибка',
    # app.py:43  |  tr("Wystąpił nieoczekiwany błąd:\n\n{error}\n\n"
    'Wystąpił nieoczekiwany błąd:\n\n{error}\n\nSzczegóły zapisano w pliku:\n{path}': 'Произошла непредвиденная ошибка:\n\n{error}\n\nПодробности сохранены в файле:\n{path}',
    # app.py:221, splash.py:224  |  screen.step(0.2, tr("Uruchamianie…"), cap=0.28)
    'Uruchamianie…': 'Запуск…',
    # app.py:237  |  screen.step(0.3, tr("Wczytywanie silnika PDF…"), cap=0.62)
    'Wczytywanie silnika PDF…': 'Загрузка модуля PDF…',
    # app.py:241  |  screen.step(0.66, tr("Przygotowywanie okna…"), cap=0.9)
    'Przygotowywanie okna…': 'Подготовка окна…',
    # app.py:250  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    'Otwieranie plików…': 'Открытие файлов…',
    # app.py:250, splash.py:248  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    ('ładowanie', 'Gotowe'): 'Готово',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w prawo': 'поворот вправо',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót o 180°': 'поворот на 180°',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w lewo': 'поворот влево',
    # main_window.py:38  |  return ";;".join((tr("PDF i obrazy ({patterns})", patterns=OPEN_PATTERNS),
    'PDF i obrazy ({patterns})': 'PDF и изображения ({patterns})',
    # main_window.py:39  |  tr("Dokumenty PDF ({patterns})", patterns="*.pdf"),
    'Dokumenty PDF ({patterns})': 'Документы PDF ({patterns})',
    # main_window.py:40  |  tr("Wszystkie pliki ({patterns})", patterns="*.*")))
    'Wszystkie pliki ({patterns})': 'Все файлы ({patterns})',
    # main_window.py:195, splash.py:223  |  self._rt(lambda: t2.setText(tr("Łączenie i dzielenie plików PDF")))
    'Łączenie i dzielenie plików PDF': 'Объединение и разделение PDF',
    # main_window.py:202, main_window.py:973, widgets.py:690, widgets.py:589  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki': 'Добавить файлы',
    # main_window.py:202  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki PDF lub obrazy (Ctrl+O)': 'Добавить PDF-файлы или изображения (Ctrl+O)',
    # main_window.py:215  |  self.btn_help = self._tool("keyboard", N_("Skróty klawiszowe (F1)"))
    'Skróty klawiszowe (F1)': 'Сочетания клавиш (F1)',
    # main_window.py:216  |  self.btn_panel = self._tool("panel-right", N_("Pokaż / ukryj podgląd"), checkable=True)
    'Pokaż / ukryj podgląd': 'Показать / скрыть панель просмотра',
    # main_window.py:224, main_window.py:408, main_window.py:1550  |  self.btn_split = self._button(N_("Podziel…"), "scissors", kind="soft",
    'Podziel…': 'Разделить…',
    # main_window.py:225  |  tip=N_("Podziel na osobne pliki (Ctrl+Shift+S)"))
    'Podziel na osobne pliki (Ctrl+Shift+S)': 'Разделить на отдельные файлы (Ctrl+Shift+S)',
    # main_window.py:226  |  self.btn_save = self._button(N_("Zapisz PDF"), "file-down", kind="primary",
    'Zapisz PDF': 'Сохранить PDF',
    # main_window.py:227  |  tip=N_("Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)"))
    'Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)': 'Сохранить новый документ как один PDF-файл (Ctrl+S)',
    # main_window.py:295, main_window.py:1122, widgets.py:689  |  self._rt(lambda: title.setText(tr("Pliki")))
    'Pliki': 'Файлы',
    # main_window.py:300  |  self.btn_add_small = self._tool("plus", N_("Dodaj pliki (Ctrl+O)"))
    'Dodaj pliki (Ctrl+O)': 'Добавить файлы (Ctrl+O)',
    # main_window.py:322  |  tr("Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.")))
    'Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.': 'Файлы еще не добавлены.\nПеретащите их в окно или щелкните +.',
    # main_window.py:338  |  self._rt(lambda: lab.setText(tr("STRONY PLIKU")))
    'STRONY PLIKU': 'СТРАНИЦЫ ФАЙЛА',
    # main_window.py:357  |  self._rt(lambda: self.range_edit.setPlaceholderText(tr("Zaznacz strony, np. 1-3, 7")))
    'Zaznacz strony, np. 1-3, 7': 'Выделить страницы, напр. 1-3, 7',
    # main_window.py:359  |  tr("Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu")))
    'Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu': 'Введите номера страниц для выделения; Enter добавляет их в документ',
    # main_window.py:371  |  tip=N_("Dodaj zaznaczone strony na koniec dokumentu (Enter)"))
    'Dodaj zaznaczone strony na koniec dokumentu (Enter)': 'Добавить выделенные страницы в конец документа (Enter)',
    # main_window.py:374  |  self.btn_add_all = self._button(lambda: tr("Wszystkie", ctx="strony pliku"), "files",
    ('strony pliku', 'Wszystkie'): 'Все',
    # main_window.py:375  |  tip=N_("Dodaj wszystkie strony tego pliku"))
    'Dodaj wszystkie strony tego pliku': 'Добавить все страницы этого файла',
    # main_window.py:389  |  self._rt(lambda: self.auto_add.setText(tr("Dodawaj od razu wszystkie strony")))
    'Dodawaj od razu wszystkie strony': 'Сразу добавлять все страницы',
    # main_window.py:391  |  tr("Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\n"
    'Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\nWyłącz, jeśli chcesz wybierać pojedyncze strony.': 'После добавления файла все его страницы сразу попадут в конец нового документа.\nОтключите, если хотите выбирать отдельные страницы.',
    # main_window.py:402  |  self._rt(lambda: title.setText(tr("Nowy dokument")))
    'Nowy dokument': 'Новый документ',
    # main_window.py:407  |  tr("Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach",
    'Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach': 'В документе есть разрезы – «{split}» → «{mode}» сохранит его частями',
    # main_window.py:408, main_window.py:1550, split_dialog.py:144  |  split=tr("Podziel…"), mode=tr("W miejscach cięć"))))
    'W miejscach cięć': 'По разрезам',
    # main_window.py:421  |  self._rt(lambda: self.thumb_slider.setToolTip(tr("Rozmiar miniatur (Ctrl + kółko myszy)")))
    'Rozmiar miniatur (Ctrl + kółko myszy)': 'Размер миниатюр (Ctrl + колесо мыши)',
    # main_window.py:435  |  self.tb_rot_l = self._tool("rotate-ccw", N_("Obróć w lewo (Shift+R)"))
    'Obróć w lewo (Shift+R)': 'Повернуть влево (Shift+R)',
    # main_window.py:436  |  self.tb_rot_r = self._tool("rotate-cw", N_("Obróć w prawo (R)"))
    'Obróć w prawo (R)': 'Повернуть вправо (R)',
    # main_window.py:437  |  self.tb_dup = self._tool("copy", N_("Duplikuj (Ctrl+D)"))
    'Duplikuj (Ctrl+D)': 'Дублировать (Ctrl+D)',
    # main_window.py:438  |  self.tb_cut = self._tool("scissors", N_("Cięcie za stroną – miejsce podziału (K)"))
    'Cięcie za stroną – miejsce podziału (K)': 'Разрез после страницы – место разделения (K)',
    # main_window.py:439  |  self.tb_reverse = self._tool("arrow-right-left", N_("Odwróć kolejność (zaznaczonych albo wszystkich)"))
    'Odwróć kolejność (zaznaczonych albo wszystkich)': 'Расположить в обратном порядке (выделенные или все)',
    # main_window.py:440  |  self.tb_sort = self._tool("layers", N_("Uporządkuj według plików i numerów stron"))
    'Uporządkuj według plików i numerów stron': 'Сортировать по файлам и номерам страниц',
    # main_window.py:441  |  self.tb_delete = self._tool("trash-2", N_("Usuń zaznaczone strony (Del)"))
    'Usuń zaznaczone strony (Del)': 'Удалить выделенные страницы (Del)',
    # main_window.py:442  |  self.tb_clear = self._tool("eraser", N_("Wyczyść cały dokument"))
    'Wyczyść cały dokument': 'Очистить весь документ',
    # main_window.py:475  |  tr("Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  "
    'Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  prawy przycisk – więcej opcji': 'Перетащите, чтобы изменить порядок  ·  двойной щелчок – окно просмотра  ·  правая кнопка – другие команды',
    # main_window.py:489, widgets.py:706  |  self._rt(lambda: title.setText(tr("Podgląd")))
    'Podgląd': 'Просмотр',
    # main_window.py:559  |  tip = tr("Język interfejsu")
    'Język interfejsu': 'Язык интерфейса',
    # main_window.py:564  |  b.setAccessibleName(tr("Język interfejsu: {name}", name=i18n.LANGUAGES.get(lang, lang)))
    'Język interfejsu: {name}': 'Язык интерфейса: {name}',
    # main_window.py:577  |  self.toast.show_message(self.theme, tr("Język zmienisz po zakończeniu bieżącej operacji."), "info")
    'Język zmienisz po zakończeniu bieżącej operacji.': 'Язык можно будет сменить после завершения текущей операции.',
    # main_window.py:584  |  self.toast.show_message(self.theme, tr("Język: {name}", name=i18n.LANGUAGES.get(lang, lang)), "info")
    'Język: {name}': 'Язык: {name}',
    # main_window.py:647, main_window.py:1710  |  self.a_open = self._action(N_("Dodaj pliki…"), self.open_files, QKeySequence.Open)
    'Dodaj pliki…': 'Добавить файлы…',
    # main_window.py:648  |  self.a_save = self._action(N_("Zapisz jako PDF…"), self.save_document, QKeySequence.Save)
    'Zapisz jako PDF…': 'Сохранить как PDF…',
    # main_window.py:649  |  self.a_split = self._action(N_("Podziel na pliki…"), self.split_document, "Ctrl+Shift+S")
    'Podziel na pliki…': 'Разделить на файлы…',
    # main_window.py:650, widgets.py:727, widgets.py:732  |  self.a_help = self._action(N_("Skróty klawiszowe"), self.show_shortcuts, "F1")
    'Skróty klawiszowe': 'Сочетания клавиш',
    # main_window.py:653, main_window.py:664, main_window.py:1728, main_window.py:1709  |  self.a_select_all = self._action(N_("Zaznacz wszystkie"), self.select_all_comp, QKeySequence.SelectAll,
    'Zaznacz wszystkie': 'Выделить все',
    # main_window.py:655, main_window.py:1707  |  self.a_delete = self._action(N_("Usuń"), self.delete_selected, [QKeySequence.Delete, "Backspace"], g, wc)
    'Usuń': 'Удалить',
    # main_window.py:656, main_window.py:1697  |  self.a_rot_r = self._action(N_("Obróć w prawo"), lambda: self.rotate_selected(90), "R", g, wc)
    'Obróć w prawo': 'Повернуть вправо',
    # main_window.py:657, main_window.py:1698  |  self.a_rot_l = self._action(N_("Obróć w lewo"), lambda: self.rotate_selected(-90), "Shift+R", g, wc)
    'Obróć w lewo': 'Повернуть влево',
    # main_window.py:658, main_window.py:1699  |  self.a_dup = self._action(N_("Duplikuj"), self.duplicate_selected, "Ctrl+D", g, wc)
    'Duplikuj': 'Дублировать',
    # main_window.py:659, main_window.py:1472, main_window.py:1700  |  self.a_cut = self._action(N_("Cięcie za stroną"), self.toggle_cut, "K", g, wc)
    'Cięcie za stroną': 'Разрез после страницы',
    # main_window.py:660  |  self.a_left = self._action(N_("Przesuń w lewo"), lambda: self.move_selected(-1), "Ctrl+Left", g, wc)
    'Przesuń w lewo': 'Сдвинуть влево',
    # main_window.py:661  |  self.a_right = self._action(N_("Przesuń w prawo"), lambda: self.move_selected(1), "Ctrl+Right", g, wc)
    'Przesuń w prawo': 'Сдвинуть вправо',
    # main_window.py:662, main_window.py:1702  |  self.a_home = self._action(N_("Przenieś na początek"), lambda: self.move_selected_to(0), "Ctrl+Home", g, wc)
    'Przenieś na początek': 'Переместить в начало',
    # main_window.py:663, main_window.py:1703  |  self.a_end = self._action(N_("Przenieś na koniec"), lambda: self.move_selected_to(None), "Ctrl+End", g, wc)
    'Przenieś na koniec': 'Переместить в конец',
    # main_window.py:666, widgets.py:388  |  self.a_remove_file = self._action(N_("Usuń plik z listy"), self._remove_current_file, QKeySequence.Delete,
    'Usuń plik z listy': 'Удалить файл из списка',
    # main_window.py:704, main_window.py:1435  |  self.a_undo = self.ws.undo.createUndoAction(self, tr("Cofnij"))
    'Cofnij': 'Отменить',
    # main_window.py:706  |  self.a_redo = self.ws.undo.createRedoAction(self, tr("Ponów"))
    'Ponów': 'Повторить',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    'Cofnij: {action} (Ctrl+Z)': 'Отменить: {action} (Ctrl+Z)',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    'Cofnij (Ctrl+Z)': 'Отменить (Ctrl+Z)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów: {action} (Ctrl+Y)': 'Повторить: {action} (Ctrl+Y)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów (Ctrl+Y)': 'Повторить (Ctrl+Y)',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw jasny': 'Включить светлую тему',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw ciemny': 'Включить темную тему',
    # main_window.py:845  |  self.toast.show_message(self.theme, tr("Za mało miejsca na panel podglądu – użyj dużego "
    'Za mało miejsca na panel podglądu – użyj dużego podglądu (Spacja).': 'Недостаточно места для панели просмотра – используйте окно просмотра (Пробел).',
    # main_window.py:919  |  box.setText(tr("Nowy dokument nie został zapisany."))
    'Nowy dokument nie został zapisany.': 'Новый документ не сохранен.',
    # main_window.py:920  |  box.setInformativeText(tr("Czy zapisać go przed zamknięciem programu?"))
    'Czy zapisać go przed zamknięciem programu?': 'Сохранить его перед закрытием программы?',
    # main_window.py:921  |  save = box.addButton(tr("Zapisz…"), QMessageBox.AcceptRole)
    'Zapisz…': 'Сохранить…',
    # main_window.py:922  |  discard = box.addButton(tr("Zamknij bez zapisu"), QMessageBox.DestructiveRole)
    'Zamknij bez zapisu': 'Закрыть без сохранения',
    # main_window.py:923, main_window.py:1871, split_dialog.py:205, widgets.py:220  |  box.addButton(tr("Anuluj"), QMessageBox.RejectRole)
    'Anuluj': 'Отмена',
    # main_window.py:981  |  msg = tr("Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:", name=name)
    'Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:': 'Неверный пароль для «{name}». Попробуйте еще раз.\n\nПароль:',
    # main_window.py:983  |  msg = tr("Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:", name=name)
    'Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:': 'Файл «{name}» защищен паролем.\n\nПароль:',
    # main_window.py:985  |  text, ok = QInputDialog.getText(self, tr("Plik zabezpieczony"), msg, QLineEdit.Password)
    'Plik zabezpieczony': 'Защищенный файл',
    # main_window.py:1008  |  self.toast.show_message(self.theme, tr("W podanym folderze nie ma plików PDF ani zdjęć."), "info")
    'W podanym folderze nie ma plików PDF ani zdjęć.': 'В указанной папке нет PDF-файлов и изображений.',
    # main_window.py:1015  |  errors: list[str] = [tr("Folder „{folder}” nie zawiera plików PDF ani zdjęć.", folder=d)
    'Folder „{folder}” nie zawiera plików PDF ani zdjęć.': 'В папке «{folder}» нет PDF-файлов и изображений.',
    # main_window.py:1029, main_window.py:1039  |  self.overlay.start(tr("Wczytywanie plików…"), "", cancellable=False)
    'Wczytywanie plików…': 'Загрузка файлов…',
    # main_window.py:1035  |  detail = tr("{i} z {n}: {name}", i=i + 1, n=len(paths), name=os.path.basename(path))
    '{i} z {n}: {name}': '{i} из {n}: {name}',
    # main_window.py:1067  |  errors.append(tr("„{name}”: {error}", name=os.path.basename(path), error=exc))
    '„{name}”: {error}': '«{name}»: {error}',
    # main_window.py:1099  |  label = Lazy.n(n, "Dodaj {n} plik", "Dodaj {n} pliki", "Dodaj {n} plików") if n else Lazy("Dodaj strony")
    'Dodaj strony': 'Добавление страниц',
    # main_window.py:1109  |  QMessageBox.warning(self, APP_NAME, tr("Nie wszystkie pliki udało się dodać:\n\n{errors}",
    'Nie wszystkie pliki udało się dodać:\n\n{errors}': 'Не все файлы удалось добавить:\n\n{errors}',
    # main_window.py:1128  |  self.toast.show_message(self.theme, tr("Ten plik jest już na liście."), "info")
    'Ten plik jest już na liście.': 'Этот файл уже есть в списке.',
    # main_window.py:1130  |  self.toast.show_message(self.theme, tr("Pominięto plik zabezpieczony hasłem."), "info")
    'Pominięto plik zabezpieczony hasłem.': 'Файл, защищенный паролем, пропущен.',
    # main_window.py:1167  |  raise PdfError(tr("Nie udało się przetworzyć obrazu „{name}”.", name=name))
    'Nie udało się przetworzyć „{name}”.': 'Не удалось обработать «{name}».',
    # main_window.py:1169, pdfcore.py:296  |  raise PdfError(tr("Nie udało się otworzyć obrazu „{name}” – plik jest uszkodzony "
    'Nie udało się otworzyć „{name}” – plik jest uszkodzony lub ma nieobsługiwany format.': 'Не удалось открыть «{name}» – файл поврежден или имеет неподдерживаемый формат.',
    # main_window.py:1224  |  self.src_hint.setText(tr("Tu pojawią się strony wybranego pliku.") if n == 0
    'Tu pojawią się strony wybranego pliku.': 'Здесь появятся страницы выбранного файла.',
    # main_window.py:1225  |  else tr("Wybierz plik z listy, aby zobaczyć jego strony."))
    'Wybierz plik z listy, aby zobaczyć jego strony.': 'Выберите файл в списке, чтобы увидеть его страницы.',
    # main_window.py:1232, main_window.py:592  |  src.name = tr("{name} (poprzednia wersja)", name=src.name)
    '{name} (poprzednia wersja)': '{name} (предыдущая версия)',
    # main_window.py:1290  |  self.ws.apply(Lazy("Usuń plik {name}", name=src.name), items=items, order=order)
    'Usuń plik {name}': 'Удаление файла {name}',
    # main_window.py:1296  |  msg = tr("Usunięto „{name}”", name=src.name)
    'Usunięto „{name}”': 'Удалено: «{name}»',
    # main_window.py:1306  |  self.ws.apply(Lazy("Dodaj strony z {name}", name=src.name), items=list(self.ws.items) + pages, select=[])
    'Dodaj strony z {name}': 'Добавление страниц из {name}',
    # main_window.py:1330  |  short, tiny = tr("Dodaj ({n})", n=n), str(n)
    'Dodaj ({n})': 'Добавить ({n})',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    'Dodaj zaznaczone': 'Добавить выделенные',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    ('przycisk', 'Dodaj'): 'Добавить',
    # main_window.py:1455  |  self.ws.apply(Lazy("Obróć strony"), items=pdfcore.rotate_items(self.ws.items, uids, delta), select=uids)
    'Obróć strony': 'Поворот страниц',
    # main_window.py:1462  |  self.ws.apply(Lazy("Duplikuj strony"), items=items, select=copies)
    'Duplikuj strony': 'Дублирование страниц',
    # main_window.py:1470  |  self.toast.show_message(self.theme, tr("Za ostatnią stroną nie trzeba wstawiać cięcia."), "info")
    'Za ostatnią stroną nie trzeba wstawiać cięcia.': 'После последней страницы разрез не нужен.',
    # main_window.py:1475  |  self.ws.apply(Lazy("Usuń cięcia"), items=pdfcore.clear_cuts(self.ws.items))
    'Usuń cięcia': 'Удаление разрезов',
    # main_window.py:1481  |  self.ws.apply(Lazy("Przesuń strony"), items=pdfcore.step_items(self.ws.items, uids, delta), select=uids)
    'Przesuń strony': 'Сдвиг страниц',
    # main_window.py:1488  |  self.ws.apply(Lazy("Przenieś strony"), items=pdfcore.move_items(self.ws.items, uids, t), select=uids)
    'Przenieś strony': 'Перемещение страниц',
    # main_window.py:1493  |  self.ws.apply(Lazy("Zmień kolejność"), items=pdfcore.move_items(self.ws.items, uids, index), select=uids)
    'Zmień kolejność': 'Изменение порядка',
    # main_window.py:1500  |  self.ws.apply(Lazy("Odwróć kolejność zaznaczonych"), items=pdfcore.reverse_items(self.ws.items, uids),
    'Odwróć kolejność zaznaczonych': 'Обратный порядок выделенных',
    # main_window.py:1503  |  self.ws.apply(Lazy("Odwróć kolejność"), items=pdfcore.reverse_items(self.ws.items))
    'Odwróć kolejność': 'Обратный порядок',
    # main_window.py:1508  |  self.ws.apply(Lazy("Uporządkuj według plików"), items=pdfcore.sort_by_source(self.ws.items, self.ws.order))
    'Uporządkuj według plików': 'Сортировка по файлам',
    # main_window.py:1514  |  self.ws.apply(Lazy("Wyczyść dokument"), items=[], select=[])
    'Wyczyść dokument': 'Очистка документа',
    # main_window.py:1515  |  self._undo_toast(tr("Usunięto wszystkie strony ({n})", n=n))
    'Usunięto wszystkie strony ({n})': 'Удалены все страницы ({n})',
    # main_window.py:1612  |  detail = tr("{name}, s. {page}", name=src.name, page=it.page + 1)
    '{name}, s. {page}': '{name}, стр. {page}',
    # main_window.py:1621, main_window.py:1615  |  label = tr("Strona {n} z {count}", n=row + 1, count=src.page_count)
    'Strona {n} z {count}': 'Страница {n} из {count}',
    # main_window.py:1705  |  add(tr("Zapisz zaznaczone jako PDF…"), self.save_selected, "file-down")
    'Zapisz zaznaczone jako PDF…': 'Сохранить выделенные как PDF…',
    # main_window.py:1713  |  add(tr("Usuń wszystkie cięcia"), self.clear_cuts, "eraser")
    'Usuń wszystkie cięcia': 'Удалить все разрезы',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu ({n})': 'Добавить в документ ({n})',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu': 'Добавить в документ',
    # main_window.py:1725, main_window.py:1694  |  self._menu_add(m, tr("Duży podgląd"), lambda: self._open_large_preview("src", row), "eye", "Space",
    'Duży podgląd': 'Окно просмотра',
    # main_window.py:1729, main_window.py:1742, widgets.py:588  |  self._menu_add(m, tr("Dodaj wszystkie strony"), lambda: self.add_all_pages(self.src_model.sid), "files")
    'Dodaj wszystkie strony': 'Добавить все страницы',
    # main_window.py:1743  |  self._menu_add(m, tr("Podziel ten plik…"), lambda: self.split_document(source=sid), "scissors")
    'Podziel ten plik…': 'Разделить этот файл…',
    # main_window.py:1745, main_window.py:1816  |  self._menu_add(m, tr("Pokaż w folderze"), lambda: self._reveal(src.path), reveal_icon)
    'Pokaż w folderze': 'Показать в папке',
    # main_window.py:1747  |  self._menu_add(m, tr("Usuń z listy"), lambda: self.remove_source(sid), "x", "Delete")
    'Usuń z listy': 'Удалить из списка',
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    '{stem}_nowy.pdf': '{stem}_новый.pdf',
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    'dokument.pdf': 'документ.pdf',
    # main_window.py:1759  |  return tr("połączony.pdf")
    'połączony.pdf': 'объединенный.pdf',
    # main_window.py:1765  |  QMessageBox.warning(self, APP_NAME, tr("Plik „{name}” jest bardzo duży i pozostaje otwarty jako "
    'Plik „{name}” jest bardzo duży i pozostaje otwarty jako źródło – nie można go nadpisać. Wybierz inną nazwę.': 'Файл «{name}» очень большой и остается открытым как источник – его нельзя перезаписать. Выберите другое имя.',
    # main_window.py:1788  |  self.toast.show_message(self.theme, tr("Dokument jest pusty – najpierw dodaj strony."), "warn")
    'Dokument jest pusty – najpierw dodaj strony.': 'Документ пуст – сначала добавьте страницы.',
    # main_window.py:1791  |  path, _ = QFileDialog.getSaveFileName(self, tr("Zapisz jako PDF"),
    'Zapisz jako PDF': 'Сохранить как PDF',
    # main_window.py:1793  |  tr("Dokument PDF ({patterns})", patterns="*.pdf"))
    'Dokument PDF ({patterns})': 'Документ PDF ({patterns})',
    # main_window.py:1818  |  self._set_status(lambda: tr("Zapisano: {path}", path=path))
    'Zapisano: {path}': 'Сохранено: {path}',
    # main_window.py:1822  |  self._run_job(tr("Zapisywanie dokumentu…"), job, done)
    'Zapisywanie dokumentu…': 'Сохранение документа…',
    # main_window.py:1834  |  self.toast.show_message(self.theme, tr("Najpierw dodaj plik PDF do podzielenia."), "warn")
    'Najpierw dodaj plik PDF do podzielenia.': 'Сначала добавьте PDF-файл для разделения.',
    # main_window.py:1870  |  yes = box.addButton(tr("Zastąp"), QMessageBox.AcceptRole)
    'Zastąp': 'Заменить',
    # main_window.py:1888  |  self.toast.show_message(self.theme, msg, "ok", tr("Otwórz folder"), lambda: self._open_folder(plan.folder),
    'Otwórz folder': 'Открыть папку',
    # main_window.py:1893  |  self._run_job(tr("Dzielenie na pliki…"), job, done)
    'Dzielenie na pliki…': 'Разделение на файлы…',
    # main_window.py:1914  |  self.toast.show_message(self.theme, tr("Anulowano."), "info")
    'Anulowano.': 'Отменено.',
    # main_window.py:1932  |  bridge.failed.emit(tr("Nieoczekiwany błąd: {error}", error=exc))
    'Nieoczekiwany błąd: {error}': 'Непредвиденная ошибка: {error}',
    # main_window.py:1939  |  self.overlay.set_detail(Lazy("Przerywanie…"))
    'Przerywanie…': 'Остановка…',
    # models.py:188  |  parts = [tr("Strona {n} · {file}, s. {page}", n=index.row() + 1, file=name, page=it.page + 1)]
    'Strona {n} · {file}, s. {page}': 'Страница {n} · {file}, стр. {page}',
    # models.py:192  |  parts.append(tr("cięcie za stroną"))
    'cięcie za stroną': 'разрез после страницы',
    # models.py:195, models.py:255, models.py:252  |  return tr("Strona {n}", n=index.row() + 1)
    'Strona {n}': 'Страница {n}',
    # models.py:248  |  head = tr("Strona {n} · jest już w nowym dokumencie", n=p + 1)
    'Strona {n} · jest już w nowym dokumencie': 'Страница {n} · уже есть в новом документе',
    # models.py:250  |  head = tr("Strona {n} · w nowym dokumencie {count}×", n=p + 1, count=n)
    'Strona {n} · w nowym dokumencie {count}×': 'Страница {n} · в новом документе {count}×',
    # models.py:253  |  return "\n".join((head, tr("Przeciągnij do dokumentu albo naciśnij Enter")))
    'Przeciągnij do dokumentu albo naciśnij Enter': 'Перетащите в документ или нажмите Enter',
    # pdfcore.py:260  |  raise PdfError(tr("„{path}” jest folderem.", path=path))
    '„{path}” jest folderem.': '«{path}» – это папка.',
    # pdfcore.py:262  |  raise PdfError(tr("Nie znaleziono pliku „{path}”.", path=path))
    'Nie znaleziono pliku „{path}”.': 'Файл «{path}» не найден.',
    # pdfcore.py:264  |  raise PdfError(tr("„{name}” nie jest plikiem PDF ani obrazem.", name=name))
    '„{name}” nie jest plikiem PDF ani obrazem.': '«{name}» не является ни PDF-файлом, ни изображением.',
    # pdfcore.py:271  |  raise PdfError(tr("Plik „{name}” jest pusty (0 B).", name=name))
    'Plik „{name}” jest pusty (0 B).': 'Файл «{name}» пуст (0 Б).',
    # pdfcore.py:291  |  raise PdfError(tr("Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?",
    'Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?': 'Нет доступа к файлу «{name}». Возможно, он открыт в другой программе?',
    # pdfcore.py:298  |  raise PdfError(tr("Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.",
    'Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.': 'Не удалось открыть «{name}»: файл поврежден или не является PDF.',
    # pdfcore.py:309  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.': 'Файл «{name}» имеет расширение .pdf, но это поврежденное изображение.',
    # pdfcore.py:312  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.': 'Файл «{name}» имеет расширение .pdf, но это не документ PDF.',
    # pdfcore.py:321  |  raise PasswordCancelled(tr("Pominięto zabezpieczony plik „{name}”.", name=name))
    'Pominięto zabezpieczony plik „{name}”.': 'Защищенный файл «{name}» пропущен.',
    # pdfcore.py:330  |  raise PdfError(tr("Plik „{name}” nie zawiera żadnych stron.", name=name))
    'Plik „{name}” nie zawiera żadnych stron.': 'В файле «{name}» нет ни одной страницы.',
    # pdfcore.py:516  |  raise RangeError(tr("Zakres „{part}” wykracza poza strony 1–{n}.", part=part.strip(), n=n))
    'Zakres „{part}” wykracza poza strony 1–{n}.': 'Диапазон «{part}» выходит за пределы страниц 1–{n}.',
    # pdfcore.py:522  |  raise RangeError(tr("Strona {page} nie istnieje (dostępne 1–{n}).", page=v, n=n))
    'Strona {page} nie istnieje (dostępne 1–{n}).': 'Страницы {page} нет (доступны 1–{n}).',
    # pdfcore.py:524  |  raise RangeError(tr("Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-", part=part.strip()[:30]))
    'Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-': 'Непонятный фрагмент «{part}». Пример: 1-3, 5, 8-',
    # pdfcore.py:541  |  raise RangeError(tr("Wpisz zakresy stron, np. 1-3, 4-6, 7-"))
    'Wpisz zakresy stron, np. 1-3, 4-6, 7-': 'Введите диапазоны страниц, напр. 1-3, 4-6, 7-',
    # pdfcore.py:615  |  return name or tr("dokument", ctx="domyślna nazwa pliku")
    ('domyślna nazwa pliku', 'dokument'): 'документ',
    # pdfcore.py:652  |  raise RangeError(tr("Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} "
    'Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} i {to_field}.': 'Шаблон имени может содержать только поля {name_field}, {nr_field}, {from_field} и {to_field}.',
    # pdfcore.py:662  |  raise RangeError(tr("Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól "
    'Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól ({name_field}, {nr_field}, {from_field}, {to_field}).': 'Неверный шаблон имени – проверьте скобки {braces} и имена полей ({name_field}, {nr_field}, {from_field}, {to_field}).',
    # pdfcore.py:903  |  raise PdfError(tr("Brakuje pliku źródłowego dla części stron."))
    'Brakuje pliku źródłowego dla części stron.': 'Для некоторых страниц нет исходного файла.',
    # pdfcore.py:921  |  raise PdfError(tr("Nie udało się skopiować stron z „{name}”.", name=src.name))
    'Nie udało się skopiować stron z „{name}”.': 'Не удалось скопировать страницы из «{name}».',
    # pdfcore.py:973  |  return None if os.path.isabs(folder) else tr("Podaj pełną ścieżkę folderu.")
    'Podaj pełną ścieżkę folderu.': 'Укажите полный путь к папке.',
    # pdfcore.py:979, pdfcore.py:991  |  return tr("Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.", folder=folder)
    'Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.': 'Нет прав на запись в папку «{folder}». Выберите другую папку.',
    # pdfcore.py:981  |  return tr("Nie można użyć folderu „{folder}”.", folder=folder)
    'Nie można użyć folderu „{folder}”.': 'Невозможно использовать папку «{folder}».',
    # pdfcore.py:993  |  raise PdfError(tr("Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.",
    'Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.': 'Невозможно использовать папку «{folder}» – проверьте правильность пути.',
    # pdfcore.py:1005  |  raise PdfError(tr("Nie można zapisać „{name}” – plik jest otwarty w innym programie "
    'Nie można zapisać „{name}” – plik jest otwarty w innym programie albo brak uprawnień do folderu.': 'Не удается сохранить «{name}» – файл открыт в другой программе или нет прав на запись в папку.',
    # pdfcore.py:1009  |  raise PdfError(tr("Nie można zapisać „{name}”: {reason}.", name=base, reason=exc.strerror or exc))
    'Nie można zapisać „{name}”: {reason}.': 'Не удается сохранить «{name}»: {reason}.',
    # pdfcore.py:1013  |  raise PdfError(tr("Brak uprawnień do zapisu w folderze „{folder}”.", folder=folder))
    'Brak uprawnień do zapisu w folderze „{folder}”.': 'Нет прав на запись в папку «{folder}».',
    # pdfcore.py:1016  |  raise PdfError(tr("Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.",
    'Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.': 'Не удалось сохранить «{name}». Проверьте, есть ли свободное место на диске.',
    # pdfcore.py:1030  |  raise PdfError(tr("Dokument nie ma żadnych stron."))
    'Dokument nie ma żadnych stron.': 'В документе нет ни одной страницы.',
    # pdfcore.py:1087  |  return tr("{size} B", ctx="rozmiar pliku", size=int(v))
    ('rozmiar pliku', '{size} B'): '{size} Б',
    # pdfcore.py:1090  |  return tr("{size} KB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} KB'): '{size} КБ',
    # pdfcore.py:1093  |  return tr("{size} MB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} MB'): '{size} МБ',
    # pdfcore.py:1094  |  return tr("{size} GB", ctx="rozmiar pliku", size=_decimal(v / 1024))
    ('rozmiar pliku', '{size} GB'): '{size} ГБ',
    # preview.py:111  |  self._rt(lambda: self.fail_text.setText(tr("Nie udało się wyświetlić tej strony")))
    'Nie udało się wyświetlić tej strony': 'Не удалось отобразить эту страницу',
    # preview.py:446  |  tr("Brak strony do podglądu.") if large else
    'Brak strony do podglądu.': 'Нет страницы для просмотра.',
    # preview.py:447  |  tr("Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.")))
    'Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.': 'Щелкните страницу, чтобы увидеть ее здесь.\nДвойной щелчок или пробел открывает окно просмотра.',
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona (←)': 'Предыдущая страница (←)',
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona': 'Предыдущая страница',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona (→)': 'Следующая страница (→)',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona': 'Следующая страница',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz (−)': 'Уменьшить (−)',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz': 'Уменьшить',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ (+)': 'Увеличить (+)',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ': 'Увеличить',
    # preview.py:478  |  self._rt(lambda: self.btn_zoom.setToolTip(tr("Wybierz powiększenie")))
    'Wybierz powiększenie': 'Выбрать масштаб',
    # preview.py:482  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości (W)': 'По ширине (W)',
    # preview.py:482, preview.py:493  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości': 'По ширине',
    # preview.py:484  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    'Cała strona (0)': 'Страница целиком (0)',
    # preview.py:484, preview.py:496  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    ('zoom', 'Cała strona'): 'Страница целиком',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Duży podgląd (Spacja)': 'Окно просмотра (Пробел)',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Zamknij (Esc)': 'Закрыть (Esc)',
    # preview.py:628  |  self._rt(lambda: self.setWindowTitle(tr("Podgląd strony")))
    'Podgląd strony': 'Просмотр страницы',
    # split_dialog.py:50  |  self.setWindowTitle(tr("Podziel na pliki"))
    'Podziel na pliki': 'Разделить на файлы',
    # split_dialog.py:58  |  title = QLabel(tr("Podziel na osobne pliki PDF"))
    'Podziel na osobne pliki PDF': 'Разделить на отдельные PDF-файлы',
    # split_dialog.py:62  |  sub = QLabel(tr("Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian."))
    'Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian.': 'Выберите, какие страницы и каким способом разделить. Исходные файлы останутся без изменений.',
    # split_dialog.py:78  |  grid.addWidget(QLabel(tr("Strony z:")), row, 0)
    'Strony z:': 'Страницы из:',
    # split_dialog.py:95  |  grid.addWidget(self._section(tr("SPOSÓB PODZIAŁU", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'SPOSÓB PODZIAŁU'): 'СПОСОБ РАЗДЕЛЕНИЯ',
    # split_dialog.py:123  |  self.ranges.setPlaceholderText(tr("np. 1-3, 4-10, 11-"))
    'np. 1-3, 4-10, 11-': 'напр. 1-3, 4-10, 11-',
    # split_dialog.py:125  |  add("ranges", tr("Według zakresów"), self.ranges,
    'Według zakresów': 'По диапазонам',
    # split_dialog.py:126  |  tr("Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca."))
    'Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca.': 'Запятая разделяет файлы, «+» объединяет фрагменты в один файл (напр. 1-2+5), «7-» означает с 7-й страницы до конца.',
    # split_dialog.py:132  |  add("every", tr("Co ile stron"), self._left(self.every, "every"))
    'Co ile stron': 'Частями по',
    # split_dialog.py:138  |  add("equal", tr("Na równe części"), self._left(self.parts, "equal"))
    'Na równe części': 'На равные части',
    # split_dialog.py:140  |  add("each", tr("Każda strona osobno"), None)
    'Każda strona osobno': 'Каждая страница отдельно',
    # split_dialog.py:148  |  add("selected", tr("Zaznaczone strony"), self.sel_label)
    'Zaznaczone strony': 'Выделенные страницы',
    # split_dialog.py:150  |  grid.addWidget(self._section(tr("ZAPIS", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'ZAPIS'): 'СОХРАНЕНИЕ',
    # split_dialog.py:153  |  grid.addWidget(QLabel(tr("Folder:")), row, 0)
    'Folder:': 'Папка:',
    # split_dialog.py:158  |  self.browse = QPushButton(tr("Wybierz…"))
    'Wybierz…': 'Обзор…',
    # split_dialog.py:164  |  grid.addWidget(QLabel(tr("Nazwy plików:")), row, 0)
    'Nazwy plików:': 'Имена файлов:',
    # split_dialog.py:174  |  ph = QLabel(tr("{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona",
    ('pola wzorca', '{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona'): '{name} – имя файла, {nr} – номер части, {from} / {to} – первая и последняя страница',
    # split_dialog.py:194  |  lay.addWidget(self._section(tr("WYNIK", ctx="nagłówek sekcji")))
    ('nagłówek sekcji', 'WYNIK'): 'РЕЗУЛЬТАТ',
    # split_dialog.py:208  |  self.ok = QPushButton(tr("Podziel"))
    'Podziel': 'Разделить',
    # split_dialog.py:272  |  d = QFileDialog.getExistingDirectory(self, tr("Wybierz folder na pliki"),
    'Wybierz folder na pliki': 'Выберите папку для файлов',
    # split_dialog.py:309, split_dialog.py:311  |  return tr("dokument", ctx="nazwa pliku")
    ('nazwa pliku', 'dokument'): 'документ',
    # split_dialog.py:319  |  self.cuts_label.setText(tr("dostępne dla nowego dokumentu"))
    'dostępne dla nowego dokumentu': 'доступно для нового документа',
    # split_dialog.py:321  |  self.cuts_label.setText(tr("{cuts} → {files}", ctx="cięcia → pliki",
    ('cięcia → pliki', '{cuts} → {files}'): '{cuts} → {files}',
    # split_dialog.py:325  |  self.cuts_label.setText(tr("brak cięć – zaznacz stronę w dokumencie i naciśnij K"))
    'brak cięć – zaznacz stronę w dokumencie i naciśnij K': 'нет разрезов – выделите страницу в документе и нажмите K',
    # split_dialog.py:330  |  else tr("brak zaznaczonych stron"))
    'brak zaznaczonych stron': 'нет выделенных страниц',
    # split_dialog.py:361  |  raise RangeError(tr("Brak stron do podziału."))
    'Brak stron do podziału.': 'Нет страниц для разделения.',
    # split_dialog.py:379  |  raise RangeError(tr("Nie zaznaczono stron."))
    'Nie zaznaczono stron.': 'Страницы не выделены.',
    # split_dialog.py:388  |  self.result.setText(_span(t.muted, tr("Wpisz zakresy stron, np. 1-3, 4-6, 7- "
    'Wpisz zakresy stron, np. 1-3, 4-6, 7- albo wybierz inny sposób podziału.': 'Введите диапазоны страниц, напр. 1-3, 4-6, 7- или выберите другой способ разделения.',
    # split_dialog.py:406  |  self.result.setText(_span(t.danger, tr("Wybierz folder, w którym zapisać pliki.")))
    'Wybierz folder, w którym zapisać pliki.': 'Выберите папку для сохранения файлов.',
    # split_dialog.py:410  |  self.result.setText(_span(t.danger, tr("Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.")))
    'Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.': 'Укажите полный путь к папке, напр. C:\\Users\\…\\Документы.',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strona {pages}': 'страница {pages}',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strony {pages}': 'страницы {pages}',
    # widgets.py:280  |  self.title.setText(tr("Proszę czekać…") if self._title_src is None else str(self._title_src))
    'Proszę czekać…': 'Подождите…',
    # widgets.py:387  |  self._rt(lambda: self.btn_add.setToolTip(tr("Dodaj wszystkie strony do dokumentu")))
    'Dodaj wszystkie strony do dokumentu': 'Добавить все страницы в документ',
    # widgets.py:416  |  self.pill.setToolTip(tr("Stron tego pliku w nowym dokumencie: {n}", n=self.used))
    'Stron tego pliku w nowym dokumencie: {n}': 'Страниц этого файла в новом документе: {n}',
    # widgets.py:524  |  TITLE_NO_FILES = N_("Ułóż swój nowy dokument")
    'Ułóż swój nowy dokument': 'Соберите новый документ',
    # widgets.py:525  |  TITLE_HAS_FILES = N_("Dokument jest pusty")
    'Dokument jest pusty': 'Документ пуст',
    # widgets.py:526  |  TEXT_NO_FILES = N_("Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, "
    'Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, usuwać, łączyć w jeden plik i dzielić na części.': 'Перетащите сюда PDF-файлы или изображения. Затем страницы можно переставлять, поворачивать, удалять, объединять в один файл и разделять на части.',
    # widgets.py:528  |  TEXT_HAS_FILES = N_("Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie "
    'Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie strony wybranego pliku.': 'Выделите страницы на панели «Файлы» и перетащите их сюда или сразу добавьте все страницы выбранного файла.',
    # widgets.py:691  |  (("Ctrl+S",), N_("Zapisz nowy dokument jako PDF")),
    'Zapisz nowy dokument jako PDF': 'Сохранить новый документ как PDF',
    # widgets.py:692  |  (("Ctrl+Shift+S",), N_("Podziel na osobne pliki")),
    'Podziel na osobne pliki': 'Разделить на отдельные файлы',
    # widgets.py:693  |  (("Ctrl+Z", "Ctrl+Y"), N_("Cofnij / ponów")),
    'Cofnij / ponów': 'Отменить / повторить',
    # widgets.py:694  |  (("F1",), N_("Ta lista skrótów")),
    'Ta lista skrótów': 'Этот список сочетаний клавиш',
    # widgets.py:696  |  ("pages", N_("Strony"), [
    'Strony': 'Страницы',
    # widgets.py:698  |  (("Del",), N_("Usuń zaznaczone strony")),
    'Usuń zaznaczone strony': 'Удалить выделенные страницы',
    # widgets.py:699  |  (("R", "Shift+R"), N_("Obróć w prawo / w lewo")),
    'Obróć w prawo / w lewo': 'Повернуть вправо / влево',
    # widgets.py:700  |  (("Ctrl+D",), N_("Duplikuj zaznaczone")),
    'Duplikuj zaznaczone': 'Дублировать выделенные',
    # widgets.py:701  |  (("Ctrl+←", "Ctrl+→"), N_("Przesuń zaznaczone o jedno miejsce")),
    'Przesuń zaznaczone o jedno miejsce': 'Сдвинуть выделенные на одну позицию',
    # widgets.py:702  |  (("Ctrl+Home", "Ctrl+End"), N_("Przenieś zaznaczone na początek / koniec")),
    'Przenieś zaznaczone na początek / koniec': 'Переместить выделенные в начало / конец',
    # widgets.py:703  |  (("K",), N_("Wstaw lub usuń cięcie za stroną")),
    'Wstaw lub usuń cięcie za stroną': 'Вставить или удалить разрез после страницы',
    # widgets.py:704  |  (("Enter",), N_("Dodaj strony zaznaczone w panelu „Pliki”")),
    'Dodaj strony zaznaczone w panelu „Pliki”': 'Добавить страницы, выделенные на панели «Файлы»',
    # widgets.py:707  |  ((N_("Spacja"),), N_("Duży podgląd strony (także dwuklik)")),
    'Duży podgląd strony (także dwuklik)': 'Окно просмотра страницы (также двойной щелчок)',
    # widgets.py:708  |  (("←", "→"), N_("Poprzednia / następna strona (duży podgląd)")),
    'Poprzednia / następna strona (duży podgląd)': 'Предыдущая / следующая страница (окно просмотра)',
    # widgets.py:709  |  (("+", "−"), N_("Powiększ / pomniejsz (duży podgląd)")),
    'Powiększ / pomniejsz (duży podgląd)': 'Увеличить / уменьшить (окно просмотра)',
    # widgets.py:710  |  (("0", "W"), N_("Cała strona / dopasuj do szerokości (duży podgląd)")),
    'Cała strona / dopasuj do szerokości (duży podgląd)': 'Страница целиком / по ширине (окно просмотра)',
    # widgets.py:711  |  (("Esc",), N_("Zamknij duży podgląd")),
    'Zamknij duży podgląd': 'Закрыть окно просмотра',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Ctrl + kółko myszy': 'Ctrl + колесо мыши',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Powiększenie podglądu albo rozmiar miniatur': 'Масштаб просмотра или размер миниатюр',
    # widgets.py:782  |  ok = QPushButton(tr("Zamknij"))
    'Zamknij': 'Закрыть',
    # aktualizacje
    "Ustawienia": "Настройки",
    "Aktualizację zainstalujesz po zakończeniu bieżącej operacji.": "Обновление можно будет установить после завершения текущей операции.",
    "Nowa wersja {version}": "Новая версия {version}",
    "Pobieranie wersji {version}": "Загрузка версии {version}",
    "Sprawdzanie pobranego pliku…": "Проверка загруженного файла…",
    "Wersja {version} jest gotowa do instalacji": "Версия {version} готова к установке",
    "Wersja {version} zainstaluje się przy następnym uruchomieniu": "Версия {version} будет установлена при следующем запуске",
    "Nie udało się pobrać aktualizacji": "Не удалось загрузить обновление",
    "Pobrany plik jest nieprawidłowy – został usunięty": "Загруженный файл недействителен – он удалён",
    "Nie udało się zapisać aktualizacji na dysku": "Не удалось сохранить обновление на диск",
    "Uruchamianie instalatora…": "Запуск установщика…",
    "Instalacja nie została rozpoczęta": "Установка не начата",
    "Zamknij pozostałe okna SoM PDF i spróbuj ponownie": "Закройте другие окна SoM PDF и повторите попытку",
    "{done} z {total} MB": "{done} из {total} МБ",
    "Przy każdym uruchomieniu": "При каждом запуске",
    "Raz dziennie": "Раз в день",
    "Raz w tygodniu": "Раз в неделю",
    "Raz w miesiącu": "Раз в месяц",
    "Zainstaluj teraz": "Установить сейчас",
    "Przy następnym uruchomieniu": "При следующем запуске",
    "Pobierz": "Скачать",
    "Spróbuj ponownie": "Повторить",
    "Co nowego": "Что нового",
    "Sprawdzaj automatycznie, czy jest nowa wersja": "Автоматически проверять наличие новой версии",
    "Jak często:": "Как часто:",
    "Sprawdź teraz": "Проверить сейчас",
    "Program łączy się z GitHub tylko po numer wersji i plik aktualizacji. Twoje pliki i dane nie są wysyłane.": "Программа соединяется с GitHub только ради номера версии и файла обновления. Ваши файлы и данные не отправляются.",
    "Wersja przenośna tylko powiadamia o nowej wersji – pobierzesz ją ze strony programu.": "Портативная версия только сообщает о новой версии – её можно скачать со страницы программы.",
    "Wolne oprogramowanie na licencji {name}": "Свободное программное обеспечение по лицензии {name}",
    "Sprawdzanie…": "Проверка…",
    "Masz najnowszą wersję": "У вас последняя версия",
    "Brak połączenia z Internetem": "Нет подключения к Интернету",
    "Nie udało się sprawdzić – spróbuj później": "Не удалось проверить – повторите позже",
    "Aktualizacje działają w podpisanej wersji programu": "Обновления работают в подписанной версии программы",
    "Aktualizacje": "Обновления",
    "O programie": "О программе",
    "Kod źródłowy": "Исходный код",
    "Licencje składników": "Лицензии компонентов",
    "Kontakt": "Контакты",
    "Ostatnie sprawdzenie: {when}": "Последняя проверка: {when}",
    "Zaktualizowano do wersji {version}": "Обновлено до версии {version}",
    "Nie udało się zainstalować aktualizacji": "Не удалось установить обновление",
    'Szukaj języka…': 'Поиск языка…',
    'Proponowane': 'Рекомендуемые',
    'Wszystkie języki': 'Все языки',
    'Nie ma takiego języka.': 'Такого языка нет.',
    'Uwagi do plików pokażą się po wskazaniu pliku na liście.': 'Примечания к файлам появятся при наведении на файл в списке.',
    'Zapisany plik nie deklaruje już zgodności z {formats}.': 'Сохраненный файл больше не заявляет о соответствии {formats}.',
    '„{name}”: ta odmiana formatu nie jest obsługiwana.': '«{name}»: этот вариант формата не поддерживается.',
    '„{name}”: plik jest zbyt duży, żeby zamienić go na PDF.': '«{name}»: файл слишком большой для преобразования в PDF.',
    '„{name}”: zamiana na PDF trwała zbyt długo i została przerwana.': '«{name}»: преобразование в PDF заняло слишком много времени и было прервано.',
    'Obraz 16-bitowy zapisano z 8 bitami na kolor.': '16-битное изображение сохранено с 8 битами на цвет.',
    'Dodano tylko pierwszą klatkę animacji.': 'Добавлен только первый кадр анимации.',
    'Obraz HDR – kolory mogą wyglądać inaczej.': 'Изображение HDR – цвета могут выглядеть иначе.',
    'Pominięto elementy wczytywane z innych plików.': 'Элементы, загружаемые из других файлов, пропущены.',
    'Pominięto część efektów, których program nie obsługuje.': 'Часть эффектов, которые программа не поддерживает, пропущена.',
    'Część czcionek zastąpiono podobnymi.': 'Часть шрифтов заменена похожими.',
    'Plik zapisano bez podglądu złożonych warstw – strona może być pusta.': 'Файл сохранен без сведенного изображения слоев – страница может оказаться пустой.',
    'Plik deklaruje zgodność z {formats}.': 'Файл заявляет о соответствии {formats}.',
    'Plik zawiera podpis cyfrowy.': 'Файл содержит цифровую подпись.',
    # main_window.py
    'Drukuj (Ctrl+P)': 'Печать (Ctrl+P)',
    'Udostępnij – kliknij albo przeciągnij, aby upuścić plik w innym programie': 'Поделиться – щелкните или перетащите, чтобы отпустить файл в другой программе',
    'Drukuj…': 'Печать…',
    'Drukuj ten plik…': 'Распечатать этот файл…',
    'Drukuj zaznaczone…': 'Распечатать выделенные…',
    # outputs.py
    'Zapisz wydruk jako': 'Сохранить печать как',
    'Drukowanie…': 'Печать…',
    'Kopiuj plik': 'Копировать файл',
    'Otwórz w innym programie…': 'Открыть в другой программе…',
    'Przygotowywanie pliku…': 'Подготовка файла…',
    'Program pocztowy nie przyjął załącznika. Plik jest w schowku – wklej go (Ctrl+V) do wiadomości.': 'Почтовая программа не приняла вложение. Файл находится в буфере обмена – вставьте его (Ctrl+V) в письмо.',
    'Właściciel pliku „{name}” nie pozwala go drukować. Aby wydrukować, podaj hasło właściciela.\n\nHasło:': 'Владелец файла «{name}» не разрешает его печатать. Чтобы распечатать файл, введите пароль владельца.\n\nПароль:',
    'Udostępnij w Windows…': 'Поделиться через Windows…',
    'Wyślij e-mailem…': 'Отправить по почте…',
    'Plik jest w schowku – wklej go (Ctrl+V) w wiadomości lub folderze.': 'Файл находится в буфере обмена – вставьте его (Ctrl+V) в письмо или папку.',
    'Otwieranie wiadomości w programie „{name}”…': 'Открытие письма в программе «{name}»…',
    'To nie jest hasło właściciela pliku „{name}”.\n\nHasło:': 'Это не пароль владельца файла «{name}».\n\nПароль:',
    'Drukowanie zablokowane': 'Печать запрещена',
    'Wyślij e-mailem ({name})…': 'Отправить по почте ({name})…',
    'Nie udało się otworzyć listy programów.': 'Не удалось открыть список программ.',
    'Nie udało się otworzyć okna udostępniania.': 'Не удалось открыть окно «Поделиться».',
    # print_dialog.py
    'Drukuj': 'Печать',
    'Szukanie drukarek…': 'Поиск принтеров…',
    'Drukarka:': 'Принтер:',
    'Inne opcje drukarki…': 'Другие параметры принтера…',
    'Układaj kompletami': 'Разобрать по копиям',
    'Kopie:': 'Копии:',
    'Papier:': 'Бумага:',
    'Orientacja:': 'Ориентация:',
    'Rozmiar:': 'Размер:',
    'Strony kartki:': 'Стороны листа:',
    'Kolor:': 'Цвет:',
    'Jakość:': 'Качество:',
    'Odczytywanie ustawień drukarki…': 'Чтение параметров принтера…',
    'Ta drukarka tworzy plik z obrazami stron. Aby zachować tekst, użyj „{button}”.': 'Этот принтер создает файл с изображениями страниц. Чтобы сохранить текст, используйте «{button}».',
    'Drukarka „{name}” zgłosiła błąd w trakcie drukowania.': 'Принтер «{name}» сообщил об ошибке во время печати.',
    'Wszystkie ({n})': 'Все ({n})',
    'Zaznaczone ({n})': 'Выделенные ({n})',
    'Bieżąca (nr {n})': 'Текущая (№ {n})',
    'Numery:': 'Номера:',
    'Układ': 'Макет',
    'Brak drukarek. Dodaj drukarkę w ustawieniach Windows.': 'Принтеров нет. Добавьте принтер в параметрах Windows.',
    'Własny ({w} × {h} mm)': 'Другой ({w} × {h} мм)',
    'Nie udało się odczytać listy drukarek.': 'Не удалось прочитать список принтеров.',
    'Automatycznie': 'Автоматически',
    'Pionowo': 'Книжная',
    'Poziomo': 'Альбомная',
    'Zmniejsz zbyt duże strony': 'Уменьшить большие страницы',
    'Dopasuj do papieru': 'По размеру бумаги',
    'Rozmiar rzeczywisty (100%)': 'Фактический размер (100%)',
    'Jednostronnie': 'Односторонняя печать',
    'Dwustronnie, dłuższa krawędź': 'Двусторонняя, длинный край',
    'Dwustronnie, krótsza krawędź': 'Двусторонняя, короткий край',
    'Kolorowo': 'Цветная печать',
    'Odcienie szarości': 'Оттенки серого',
    'Wysoka (600 dpi)': 'Высокое (600 dpi)',
    'Standardowa (300 dpi)': 'Стандартное (300 dpi)',
    '{name} (domyślna)': '{name} (по умолчанию)',
    'Drukarka „{name}” jest niedostępna.': 'Принтер «{name}» недоступен.',
    'Drukarka „{name}” nie przyjęła wydruku.': 'Принтер «{name}» не принял задание печати.',
    'Nie udało się przygotować stron do druku.': 'Не удалось подготовить страницы к печати.',
    'Drukowanie zakończyło się nieoczekiwanie. Sprawdź drukarkę i spróbuj ponownie.': 'Печать неожиданно прервалась. Проверьте принтер и попробуйте еще раз.',
    # widgets.py
    'Drukuj nowy dokument': 'Распечатать новый документ',
    # main_window.py
    'Edytuj stronę (Ctrl+E)': 'Редактировать страницу (Ctrl+E)',
    'Edytuj stronę': 'Редактировать страницу',
    'Edytuj stronę…': 'Редактировать страницу…',
    # models.py
    'zmieniona': 'изменена',
    # props.py
    'Tekst': 'Текст',
    'Obraz': 'Изображение',
    'Prostokąt': 'Прямоугольник',
    'Elipsa': 'Эллипс',
    'Linia': 'Линия',
    'Strzałka': 'Стрелка',
    'Rysunek odręczny': 'Рисунок от руки',
    'Znak wodny': 'Водяной знак',
    'Podpis': 'Подпись',
    'Ciągła': 'Сплошная',
    'Kreskowana': 'Штриховая',
    'Kropkowana': 'Пунктирная',
    'Kolor': 'Цвет',
    'Podaj hasło właściciela…': 'Ввести пароль владельца…',
    'Pogrubienie': 'Полужирный',
    'Kursywa': 'Курсив',
    'Podkreślenie': 'Подчеркнутый',
    'Wypełnienie': 'Заливка',
    'Obrót (°)': 'Поворот (°)',
    ('kolor', 'Brak'): 'Нет',
    'Czcionka': 'Шрифт',
    'Rozmiar (pt)': 'Размер (pt)',
    'Odstęp wierszy': 'Междустрочный интервал',
    'Kolor linii': 'Цвет линии',
    'Grubość (pt)': 'Толщина (pt)',
    'Rodzaj linii': 'Тип линии',
    'Krycie': 'Непрозрачность',
    'Przenieś na wierzch': 'На передний план',
    'Przenieś na spód': 'На задний план',
    'Usuń (Del)': 'Удалить (Del)',
    'Do lewej': 'По левому краю',
    'Do środka': 'По центру',
    'Do prawej': 'По правому краю',
    'Wyjustuj': 'По ширине',
    'Właściwości': 'Свойства',
    'Wybierz narzędzie na górze albo kliknij obiekt dopisany do strony.\n\nDwuklik na tekście – zmiana wpisu.': 'Выберите инструмент вверху или щелкните объект, добавленный на страницу.\n\nДвойной щелчок по тексту – изменение надписи.',
    'Inny kolor…': 'Другой цвет…',
    'Zaznaczone obiekty: {n}': 'Выделенные объекты: {n}',
    'Narysuj kształt na stronie (Shift – równe boki albo kąty co 15°).': 'Нарисуйте фигуру на странице (Shift – равные стороны или углы с шагом 15°).',
    'Kliknij na stronie, gdzie ma być tekst, albo narysuj pole o stałej szerokości.': 'Щелкните на странице место для текста или нарисуйте поле постоянной ширины.',
    'Rysuj po stronie z wciśniętym przyciskiem myszy.': 'Рисуйте на странице, удерживая кнопку мыши.',
    # signature.py
    'Nowy podpis': 'Новая подпись',
    'Zapamiętaj ten podpis na tym komputerze': 'Запомнить эту подпись на этом компьютере',
    'To obraz podpisu, a nie podpis elektroniczny z certyfikatem.': 'Это изображение подписи, а не электронная подпись с сертификатом.',
    'Wstaw': 'Вставить',
    'Grubość kreski': 'Толщина штриха',
    'Cofnij kreskę': 'Отменить штрих',
    'Wyczyść': 'Очистить',
    'Imię i nazwisko': 'Имя и фамилия',
    'Wybierz obraz…': 'Выбрать изображение…',
    'Usuń jasne tło': 'Удалить светлый фон',
    'Ile tła usunąć': 'Сколько фона удалить',
    'Wstaw podpis': 'Вставить подпись',
    'Usuń zapamiętany podpis': 'Удалить сохраненную подпись',
    'Narysuj': 'Нарисовать',
    'Wpisz': 'Ввести',
    'Z obrazka': 'Из изображения',
    # watermark.py
    'KOPIA': 'КОПИЯ',
    'WZÓR': 'ОБРАЗЕЦ',
    'POUFNE': 'КОНФИДЕНЦИАЛЬНО',
    'PROJEKT': 'ЧЕРНОВИК',
    'DO AKCEPTACJI': 'НА УТВЕРЖДЕНИЕ',
    'Wielkość': 'Размер',
    'Nad treścią': 'Над содержимым',
    'Pod treścią': 'Под содержимым',
    'Tylko ta strona': 'Только эта страница',
    'np. 1-3, 7': 'напр. 1-3, 7',
    'Usuń znak wodny': 'Удалить водяной знак',
    'Może to być plik graficzny albo pierwsza strona pliku PDF.': 'Это может быть файл изображения или первая страница файла PDF.',
    'Kąt (°)': 'Угол (°)',
    'Położenie': 'Положение',
    'Twórca czcionki „{name}” nie pozwala dołączać jej do plików PDF. Wybierz inną.': 'Создатель шрифта «{name}» не разрешает встраивать его в файлы PDF. Выберите другой.',
    'Pominięte strony, których nie można zmieniać: {pages}': 'Пропущены страницы, которые нельзя изменять: {pages}',
    # window.py
    'Właściciel pliku „{name}” nie pozwala go zmieniać. Aby zmieniać strony, podaj hasło właściciela.\n\nHasło:': 'Владелец файла «{name}» не разрешает его изменять. Чтобы изменять страницы, введите пароль владельца.\n\nПароль:',
    'Edycja strony': 'Редактирование страницы',
    'Figura': 'Фигура',
    'Prostokąt, elipsa, linia, strzałka, rysunek odręczny': 'Прямоугольник, эллипс, линия, стрелка, рисунок от руки',
    'Gotowe': 'Готово',
    'Wstaw obraz': 'Вставить изображение',
    'Wytnij': 'Вырезать',
    'Kopiuj': 'Копировать',
    'Wklej': 'Вставить',
    'Zmiany zablokowane': 'Изменение запрещено',
    'Zmień znak wodny…': 'Изменить водяной знак…',
    'Nie udało się zmienić strony {n}.\n\n{error}': 'Не удалось изменить страницу {n}.\n\n{error}',
    'Odrzucić zmiany wprowadzone w tym oknie?': 'Отменить изменения, внесенные в этом окне?',
    'Odrzuć': 'Не сохранять',
    'Wróć do edycji': 'Вернуться к редактированию',
    'Tej strony nie da się zmieniać.': 'Эту страницу нельзя изменить.',
    'Właściciel pliku „{name}” nie pozwala go zmieniać.': 'Владелец файла «{name}» не разрешает его изменять.',
    'Nie udało się wstawić pliku „{name}”.': 'Не удалось вставить файл «{name}».',
    'Zmień tekst': 'Изменить текст',
    'Wprowadzanie zmian…': 'Внесение изменений…',
    'Zaznacz': 'Выделить',
    'Zaznaczanie i przesuwanie (Esc)': 'Выделение и перемещение (Esc)',
    'Dopisz tekst': 'Добавить текст',
    'Wstaw obraz albo stronę innego pliku': 'Вставить изображение или страницу другого файла',
    'Znak wodny na wybranych stronach': 'Водяной знак на выбранных страницах',
    'Nowy podpis…': 'Новая подпись…',
    # props.py
    'Kształt': 'Фигура',
    'Gradient': 'Градиент',
    'Grupa': 'Группа',
    'Zamień obraz…': 'Заменить изображение…',
    'Przytnij': 'Обрезать',
    'Edytuj węzły': 'Изменить узлы',
    'Otwórz grupę': 'Открыть группу',
    'Przywróć oryginał': 'Восстановить оригинал',
    'Przesuwaj węzły. Dwuklik na linii dodaje węzeł, Del usuwa zaznaczony, Esc kończy.': 'Перемещайте узлы. Двойной щелчок по линии добавляет узел, Del удаляет выделенный, Esc завершает.',
    'Przesuń krawędzie ramki. Esc kończy. Odcięta część zostaje w pliku.': 'Переместите края рамки. Esc завершает. Обрезанная часть остается в файле.',
    # window.py
    'Zmienione strony: {n}': 'Измененные страницы: {n}',
    'Treści tej strony nie da się zmieniać.': 'Содержимое этой страницы нельзя изменить.',
    'Tego obiektu nie da się tak zmienić.': 'Этот объект нельзя изменить таким образом.',
    'Odczytywanie strony…': 'Чтение страницы…',
    'Usuń ze wszystkich stron': 'Удалить со всех страниц',
    'Treść': 'Содержимое',
    'Zmień tak samo na wszystkich stronach': 'Изменить так же на всех страницах',
    # props.py
    'Znaki, których nie ma w czcionkach tej strony: {chars}. Zapisuje je czcionka {font}.': 'Символы, которых нет в шрифтах этой страницы: {chars}. Они записываются шрифтом {font}.',
    'Znaki, których nie da się zapisać: {chars}': 'Символы, которые нельзя записать: {chars}',
    'Kliknij tekst, obraz, kształt albo grupę na stronie – można je przesuwać, zmieniać i usuwać.\n\nDwuklik – zmiana wpisu, węzły kształtu, przycinanie obrazu, wnętrze grupy.': 'Щелкните текст, изображение, фигуру или группу на странице – их можно перемещать, изменять и удалять.\n\nДвойной щелчок – изменение слов, узлы фигуры, обрезка изображения, содержимое группы.',
    # window.py
    'W tym wierszu nie da się zmienić wpisu. Można go przesunąć, usunąć albo zmienić jego wygląd.': 'Слова в этой строке изменить нельзя. Строку можно переместить, удалить или изменить ее вид.',
    'Zmieniaj tekst, obrazy i rysunki, które są już na stronie': 'Изменить текст, изображения и рисунки, которые уже есть на странице',
    # main_window.py
    'Zapisz i podpisz cyfrowo': 'Сохранить и подписать цифровой подписью',
    '{stem}_podpisany.pdf': '{stem}_подписан.pdf',
    'Wcześniejszy podpis cyfrowy nie przeszedł do zapisanego pliku.': 'Прежняя цифровая подпись не перенесена в сохраненный файл.',
    'Zapisz i podpisz': 'Сохранить и подписать',
    'Zapisano i podpisano „{name}”': 'Сохранено и подписано: «{name}»',
    'Zapisywanie i podpisywanie…': 'Сохранение и подписание…',
    # note_props.py
    'Zakreślenie': 'Выделение',
    'Przekreślenie': 'Зачеркивание',
    'Notatka': 'Заметка',
    'Pole tekstowe': 'Текстовое поле',
    'Pole wyboru': 'Флажок',
    'Lista': 'Список',
    'Przycisk': 'Кнопка',
    'Pole podpisu cyfrowego': 'Поле цифровой подписи',
    'Zakreśl': 'Выделить',
    'Podkreśl': 'Подчеркнуть',
    'Przekreśl': 'Зачеркнуть',
    'Strona': 'Страница',
    'może być pusty': 'можно не указывать',
    'Autor': 'Автор',
    'Wyczyść pole': 'Очистить поле',
    'Ten odnośnik wykonuje inną czynność (np. otwiera plik). Można go usunąć albo zmienić jego cel.': 'Эта ссылка выполняет другое действие (напр. открывает файл). Ее можно удалить или изменить ее цель.',
    'Podpis cyfrowy wstawia „Zapisz i podpisz…” w oknie programu.': 'Цифровая подпись вставляется командой «Сохранить и подписать…» в окне программы.',
    'Prowadzi do': 'Ведет на',
    'adres@przyklad.pl': 'adres@example.ru',
    'Adres WWW': 'Веб-адрес',
    'E-mail': 'Эл. почта',
    'Strony, do której prowadzi ten odnośnik, nie ma w nowym dokumencie – nie zostanie zapisany.': 'Страницы, на которую ведет эта ссылка, нет в новом документе – ссылка не будет сохранена.',
    'Przycisków formularza program nie uruchamia.': 'Программа не выполняет действия кнопок формы.',
    'To nie jest poprawny adres.': 'Это неправильный адрес.',
    'To pole jest tylko do odczytu.': 'Это поле только для чтения.',
    'Tego pola nie da się tu wypełnić.': 'Это поле нельзя заполнить здесь.',
    'Najwięcej znaków: {n}': 'Максимум символов: {n}',
    'Ten komentarz jest zablokowany przed zmianami.': 'Этот комментарий защищен от изменений.',
    'Ten komentarz można tylko usunąć.': 'Этот комментарий можно только удалить.',
    # window.py
    'Odnośnik': 'Ссылка',
    'Odnośniki na stronie': 'Ссылки на странице',
    'Komentarz': 'Комментарий',
    'Zakreślenia i notatki': 'Выделения и заметки',
    'Formularz': 'Форма',
    'Wypełnij pola formularza': 'Заполнить поля формы',
    'Narysuj ramkę w miejscu, które ma prowadzić do strony WWW, adresu e-mail albo innej strony.\n\nRamki pokazują odnośniki, które już tu są.': 'Нарисуйте рамку на месте, которое должно вести на веб-страницу, адрес электронной почты или другую страницу.\n\nРамки показывают ссылки, которые здесь уже есть.',
    'Podaj, dokąd prowadzi odnośnik – bez tego ramka zniknie.': 'Укажите, куда ведет ссылка, – без этого рамка исчезнет.',
    'Na tej stronie nie ma pól do wypełnienia.': 'На этой странице нет полей для заполнения.',
    'Kliknij miejsce na stronie.': 'Щелкните место на странице.',
    'Przeciągnij po tekście strony albo kliknij dwukrotnie słowo.': 'Проведите по тексту страницы или дважды щелкните слово.',
    'Kliknij pole i wpisz tekst albo wybierz. Tab – następne pole, spacja – zaznacz.': 'Щелкните поле и введите текст или выберите значение. Tab – следующее поле, пробел – установить флажок.',
    'Ten formularz wylicza część pól skryptem. Program skryptów nie uruchamia – sprawdź te pola.': 'Эта форма вычисляет часть полей скриптом. Программа не выполняет скрипты – проверьте эти поля.',
    # dialog.py
    'Nie ma dostępu do klucza prywatnego tego certyfikatu. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i spróbuj ponownie.': 'Нет доступа к закрытому ключу этого сертификата. Вставьте карту или войдите в программу поставщика сертификата и повторите попытку.',
    'Kod PIN jest błędny albo karta jest zablokowana.': 'Неверный PIN-код или карта заблокирована.',
    'Tego certyfikatu nie ma już w Windows. Odśwież listę i wybierz go ponownie.': 'Этого сертификата больше нет в Windows. Обновите список и выберите его снова.',
    'Kontrola gotowego podpisu nie powiodła się – plik nie został zapisany.': 'Проверка готовой подписи не удалась – файл не сохранен.',
    'Nie udało się pobrać znacznika czasu – plik nie został zapisany. Sprawdź adres serwera i połączenie z internetem albo podpisz bez znacznika czasu.': 'Не удалось получить метку времени – файл не сохранен. Проверьте адрес сервера и подключение к Интернету или подпишите без метки времени.',
    'Tego pliku PDF nie da się podpisać.': 'Этот PDF-файл нельзя подписать.',
    'Autor zamknął ten plik podpisem, który nie pozwala dodać tu kolejnego.': 'Автор закрыл этот файл подписью, которая не позволяет добавить сюда еще одну.',
    'W zapisanym pliku nie ma wybranego pola podpisu.': 'В сохраненном файле нет выбранного поля подписи.',
    'Windows nie złożył podpisu (kod {code}).': 'Windows не создала подпись (код {code}).',
    '{issuer} · ważny do {date}': '{issuer} · действителен до {date}',
    'Podpis pokazuje, kto podpisał plik i czy ktoś go potem zmienił.': 'Подпись показывает, кто подписал файл и изменил ли его кто-нибудь потом.',
    'Certyfikat': 'Сертификат',
    'Odśwież': 'Обновить',
    'Nie ma tu żadnego certyfikatu z kluczem prywatnym. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i kliknij „{button}”.': 'Здесь нет сертификатов с закрытым ключом. Вставьте карту или войдите в программу поставщика сертификата и нажмите «{button}».',
    'np. Zatwierdzam treść': 'напр. Утверждаю содержание',
    'Dodaj znacznik czasu z serwera': 'Добавить метку времени с сервера',
    'Adres serwera': 'Адрес сервера',
    'Adres serwera podaje dostawca certyfikatu. Wychodzi do niego tylko skrót podpisu, bez dokumentu.': 'Адрес сервера сообщает поставщик сертификата. На сервер отправляется только хэш подписи, без документа.',
    'Zapisz i podpisz…': 'Сохранить и подписать…',
    'Stracił ważność {date} · {issuer}': 'Срок действия истек {date} · {issuer}',
    'Ważny dopiero od {date} · {issuer}': 'Действителен только с {date} · {issuer}',
    'Nie służy do podpisywania dokumentów · {issuer}': 'Не предназначен для подписания документов · {issuer}',
    'Podpisano cyfrowo': 'Подписано цифровой подписью',
    'W polu „{name}” na stronie {page}': 'В поле «{name}» на странице {page}',
    'Prawy dolny róg': 'Правый нижний угол',
    'Lewy dolny róg': 'Левый нижний угол',
    'Prawy górny róg': 'Правый верхний угол',
    'Lewy górny róg': 'Левый верхний угол',
    'Widoczny znak': 'Видимая отметка',
    'Powód (opcjonalnie)': 'Причина (необязательно)',
    'Bez znaku': 'Без отметки',
    'Na pierwszej stronie': 'На первой странице',
    'Na ostatniej stronie': 'На последней странице',
    # update_ui.py
    'Adres skopiowany': 'Адрес скопирован',
    'Nie udało się otworzyć programu „{name}”.': 'Не удалось открыть программу «{name}».',
    'Nie znaleziono programu pocztowego': 'Почтовая программа не найдена',
    'Kopiuj adres e-mail': 'Копировать адрес электронной почты',
    # props.py
    'Zmieniaj cały akapit': 'Изменять весь абзац',
    'Tekst zawija się i przechodzi do następnych wierszy akapitu': 'Текст переносится и продолжается на следующих строках абзаца',
}

PLURALS: dict = {
    # main_window.py:1099  |  pl: Dodaj {n} plik / Dodaj {n} pliki / Dodaj {n} plików  |  form: 3
    'Dodaj {n} plik': ('Добавление {n} файла', 'Добавление {n} файлов', 'Добавление {n} файлов'),
    # main_window.py:1114, main_window.py:1539, widgets.py:412  |  pl: {n} strona / {n} strony / {n} stron  |  form: 3
    '{n} strona': ('{n} страница', '{n} страницы', '{n} страниц'),
    # main_window.py:1116  |  pl: Dodano {n} plik ({pages}) / Dodano {n} pliki ({pages}) / Dodano {n} plików ({pages})  |  form: 3
    'Dodano {n} plik ({pages})': ('Добавлен {n} файл ({pages})', 'Добавлено {n} файла ({pages})', 'Добавлено {n} файлов ({pages})'),
    # main_window.py:1119  |  pl: Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} pliki ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} plików ({pages}) – wybierz strony w panelu „{panel}”  |  form: 3
    'Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}”': ('Добавлен {n} файл ({pages}) – выберите страницы на панели «{panel}»', 'Добавлено {n} файла ({pages}) – выберите страницы на панели «{panel}»', 'Добавлено {n} файлов ({pages}) – выберите страницы на панели «{panel}»'),
    # main_window.py:1126  |  pl: Dodano {n} stronę / Dodano {n} strony / Dodano {n} stron  |  form: 3
    'Dodano {n} stronę': ('Добавлена {n} страница', 'Добавлено {n} страницы', 'Добавлено {n} страниц'),
    # main_window.py:1292  |  pl: Usunięto „{name}” i {n} stronę z dokumentu / Usunięto „{name}” i {n} strony z dokumentu / Usunięto „{name}” i {n} stron z dokumentu  |  form: 3
    'Usunięto „{name}” i {n} stronę z dokumentu': ('Удалено: «{name}» и {n} страница из документа', 'Удалено: «{name}» и {n} страницы из документа', 'Удалено: «{name}» и {n} страниц из документа'),
    # main_window.py:1309  |  pl: Dodano {n} stronę z „{name}” / Dodano {n} strony z „{name}” / Dodano {n} stron z „{name}”  |  form: 3
    'Dodano {n} stronę z „{name}”': ('Добавлена {n} страница из «{name}»', 'Добавлено {n} страницы из «{name}»', 'Добавлено {n} страниц из «{name}»'),
    # main_window.py:1329, main_window.py:1401  |  pl: Dodaj {n} stronę / Dodaj {n} strony / Dodaj {n} stron  |  form: 3
    'Dodaj {n} stronę': ('Добавить {n} страницу', 'Добавить {n} страницы', 'Добавить {n} страниц'),
    # main_window.py: nazwa kroku w historii cofania („Cofnij: …”)
    ('krok cofania', 'Dodaj {n} stronę'): ('Добавление {n} страницы', 'Добавление {n} страниц', 'Добавление {n} страниц'),
    # main_window.py:1403  |  pl: Dodano {n} stronę do dokumentu / Dodano {n} strony do dokumentu / Dodano {n} stron do dokumentu  |  form: 3
    'Dodano {n} stronę do dokumentu': ('Добавлена {n} страница в документ', 'Добавлено {n} страницы в документ', 'Добавлено {n} страниц в документ'),
    # main_window.py:1447  |  pl: Usuń {n} stronę / Usuń {n} strony / Usuń {n} stron  |  form: 3
    'Usuń {n} stronę': ('Удаление {n} страницы', 'Удаление {n} страниц', 'Удаление {n} страниц'),
    # main_window.py:1449  |  pl: Usunięto {n} stronę / Usunięto {n} strony / Usunięto {n} stron  |  form: 3
    'Usunięto {n} stronę': ('Удалена {n} страница', 'Удалено {n} страницы', 'Удалено {n} страниц'),
    # main_window.py:1542  |  pl: ✂ {n} część / ✂ {n} części / ✂ {n} części  |  form: 3
    '✂ {n} część': ('✂ {n} часть', '✂ {n} части', '✂ {n} частей'),
    # main_window.py:1545  |  pl: Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”)  |  form: 3
    'Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”)': ('Разрезов: {cuts} – документ можно разделить на {n} часть ({split} → «{mode}»)', 'Разрезов: {cuts} – документ можно разделить на {n} части ({split} → «{mode}»)', 'Разрезов: {cuts} – документ можно разделить на {n} частей ({split} → «{mode}»)'),
    # main_window.py:1587, main_window.py:1599  |  pl: zaznaczono {n} / zaznaczono {n} / zaznaczono {n}  |  form: 3
    'zaznaczono {n}': ('выделено {n}', 'выделено {n}', 'выделено {n}'),
    # main_window.py:1596, split_dialog.py:323  |  pl: {n} plik / {n} pliki / {n} plików  |  form: 3
    '{n} plik': ('{n} файл', '{n} файла', '{n} файлов'),
    # main_window.py:1597  |  pl: {n} strona w dokumencie / {n} strony w dokumencie / {n} stron w dokumencie  |  form: 3
    '{n} strona w dokumencie': ('{n} страница в документе', '{n} страницы в документе', '{n} страниц в документе'),
    # main_window.py:1814  |  pl: Zapisano „{name}” · {n} strona / Zapisano „{name}” · {n} strony / Zapisano „{name}” · {n} stron  |  form: 3
    'Zapisano „{name}” · {n} strona': ('Сохранено: «{name}» · {n} страница', 'Сохранено: «{name}» · {n} страницы', 'Сохранено: «{name}» · {n} страниц'),
    # main_window.py:1864  |  pl: … i {n} inny / … i {n} inne / … i {n} innych  |  form: 3
    '… i {n} inny': ('… и еще {n}', '… и еще {n}', '… и еще {n}'),
    # main_window.py:1865  |  pl: W folderze istnieje już {n} plik o tej nazwie:
    #
    #   {names}
    #
    #   Zastąpić go? / W folderze istnieją już {n} pliki o tych nazwach:
    #
    #   {names}
    #
    #   Zastąpić je? / W folderze istnieje już {n} plików o tych nazwach:
    #
    #   {names}
    #
    #   Zastąpić je?  |  form: 3
    'W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go?': ('В папке уже есть {n} файл с совпадающим именем:\n\n{names}\n\nЗаменить?', 'В папке уже есть {n} файла с совпадающими именами:\n\n{names}\n\nЗаменить их?', 'В папке уже есть {n} файлов с совпадающими именами:\n\n{names}\n\nЗаменить их?'),
    # main_window.py:1886  |  pl: Zapisano {n} plik w „{folder}” / Zapisano {n} pliki w „{folder}” / Zapisano {n} plików w „{folder}”  |  form: 3
    'Zapisano {n} plik w „{folder}”': ('Сохранен {n} файл в папке «{folder}»', 'Сохранено {n} файла в папке «{folder}»', 'Сохранено {n} файлов в папке «{folder}»'),
    # main_window.py:1890  |  pl: Podzielono na {n} plik: {folder} / Podzielono na {n} pliki: {folder} / Podzielono na {n} plików: {folder}  |  form: 3
    'Podzielono na {n} plik: {folder}': ('Разделено на {n} файл: {folder}', 'Разделено на {n} файла: {folder}', 'Разделено на {n} файлов: {folder}'),
    # split_dialog.py:85  |  pl: Nowy dokument  ({n} strona) / Nowy dokument  ({n} strony) / Nowy dokument  ({n} stron)  |  form: 3
    'Nowy dokument  ({n} strona)': ('Новый документ  ({n} страница)', 'Новый документ  ({n} страницы)', 'Новый документ  ({n} страниц)'),
    # split_dialog.py:88  |  pl: {name}  ({n} strona) / {name}  ({n} strony) / {name}  ({n} stron)  |  form: 3
    '{name}  ({n} strona)': ('{name}  ({n} страница)', '{name}  ({n} страницы)', '{name}  ({n} страниц)'),
    # split_dialog.py:268  |  pl:  str. /  str. /  str.  |  form: 3
    ('przyrostek liczby', ' str.'): (' стр.', ' стр.', ' стр.'),
    # split_dialog.py:269  |  pl:  część /  części /  części  |  form: 3
    ('przyrostek liczby', ' część'): (' часть', ' части', ' частей'),
    # split_dialog.py:322  |  pl: {n} cięcie / {n} cięcia / {n} cięć  |  form: 3
    '{n} cięcie': ('{n} разрез', '{n} разреза', '{n} разрезов'),
    # split_dialog.py:328  |  pl: {n} strona → jeden plik / {n} strony → jeden plik / {n} stron → jeden plik  |  form: 3
    '{n} strona → jeden plik': ('{n} страница → один файл', '{n} страницы → один файл', '{n} страниц → один файл'),
    # split_dialog.py:368  |  pl: Nie da się podzielić {n} strony na {parts} części. / Nie da się podzielić {n} stron na {parts} części. / Nie da się podzielić {n} stron na {parts} części.  |  form: 3
    'Nie da się podzielić {n} strony na {parts} części.': ('Невозможно разделить: частей ({parts}) больше, чем страниц ({n}).', 'Невозможно разделить: частей ({parts}) больше, чем страниц ({n}).', 'Невозможно разделить: частей ({parts}) больше, чем страниц ({n}).'),
    # split_dialog.py:420  |  pl: … i {n} więcej / … i {n} więcej / … i {n} więcej  |  form: 3
    ('lista plików', '… i {n} więcej'): ('… и еще {n}', '… и еще {n}', '… и еще {n}'),
    # split_dialog.py:423  |  pl: Powstanie {n} plik w folderze {folder} / Powstaną {n} pliki w folderze {folder} / Powstanie {n} plików w folderze {folder}  |  form: 3
    'Powstanie {n} plik w folderze {folder}': ('Будет создан {n} файл в папке {folder}', 'Будут созданы {n} файла в папке {folder}', 'Будет создано {n} файлов в папке {folder}'),
    # widgets.py:288  |  pl: {done} z {n} strony / {done} z {n} stron / {done} z {n} stron  |  form: 3
    '{done} z {n} strony': ('{done} из {n} страницы', '{done} из {n} страниц', '{done} из {n} страниц'),
    # outputs.py
    'Wysłano do drukarki „{name}” · {n} strona': ('Отправлено на принтер «{name}» · {n} страница', 'Отправлено на принтер «{name}» · {n} страницы', 'Отправлено на принтер «{name}» · {n} страниц'),
    # print_dialog.py
    '{n} kartka': ('{n} лист', '{n} листа', '{n} листов'),
    # main_window.py
    'Zmień {n} stronę': ('Изменение {n} страницы', 'Изменение {n} страниц', 'Изменение {n} страниц'),


}
