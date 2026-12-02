"""Українська – tłumaczenie interfejsu SoM PDF."""

# Słowniczek (stosować konsekwentnie):
#   plik → файл · Pliki (panel) → Файли · Nowy dokument → Новий документ · strona → сторінка
#   miniatura → мініатюра · podgląd (panel) → попередній перегляд · duży podgląd → великий перегляд
#   cięcie → розріз · W miejscach cięć → У місцях розрізів · Podziel → Розділити · część → частина
#   zakres stron → діапазон сторінок · wzorzec nazwy → шаблон імені · nazwa pliku → ім’я файлу
#   Dopasuj do szerokości → За шириною · Cała strona → Уся сторінка · obrót/obróć → поворот/повернути
#   Odwróć kolejność → Обернути порядок · Przesuń → Посунути · Przenieś → Перемістити
#   Cofnij / Ponów → Скасувати / Повторити · Anuluj → Скасувати
#   zaznacz/zaznaczone → виділити/виділені · wybierz → вибрати/виберіть
#   Usuń (strony) → Видалити · Usuń z listy (plik) → Вилучити зі списку
#   zabezpieczony hasłem → захищений паролем · folder → папка · Spacja → Пропуск (jak w Qt)
# Polecenia w bezokoliczniku, zwracanie się per „ви”, cudzysłowy «…», apostrof ’ (U+2019).

MESSAGES: dict = {
    # app.py:42  |  QMessageBox.critical(None, tr("Błąd"),
    'Błąd': 'Помилка',
    # app.py:43  |  tr("Wystąpił nieoczekiwany błąd:\n\n{error}\n\n"
    'Wystąpił nieoczekiwany błąd:\n\n{error}\n\nSzczegóły zapisano w pliku:\n{path}': 'Сталася неочікувана помилка:\n\n{error}\n\nПодробиці збережено у файлі:\n{path}',
    # app.py:221, splash.py:224  |  screen.step(0.2, tr("Uruchamianie…"), cap=0.28)
    'Uruchamianie…': 'Запуск…',
    # app.py:237  |  screen.step(0.3, tr("Wczytywanie silnika PDF…"), cap=0.62)
    'Wczytywanie silnika PDF…': 'Завантаження рушія PDF…',
    # app.py:241  |  screen.step(0.66, tr("Przygotowywanie okna…"), cap=0.9)
    'Przygotowywanie okna…': 'Підготовка вікна…',
    # app.py:250  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    'Otwieranie plików…': 'Відкриття файлів…',
    # app.py:250, splash.py:248  |  screen.step(0.95, tr("Otwieranie plików…") if args.files else tr("Gotowe", ctx="ładowanie"))
    ('ładowanie', 'Gotowe'): 'Готово',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w prawo': 'поворот праворуч',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót o 180°': 'поворот на 180°',
    # main_window.py:29, models.py:16  |  ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
    'obrót w lewo': 'поворот ліворуч',
    # main_window.py:38  |  return ";;".join((tr("PDF i obrazy ({patterns})", patterns=OPEN_PATTERNS),
    'PDF i obrazy ({patterns})': 'PDF і зображення ({patterns})',
    # main_window.py:39  |  tr("Dokumenty PDF ({patterns})", patterns="*.pdf"),
    'Dokumenty PDF ({patterns})': 'Документи PDF ({patterns})',
    # main_window.py:40  |  tr("Wszystkie pliki ({patterns})", patterns="*.*")))
    'Wszystkie pliki ({patterns})': 'Усі файли ({patterns})',
    # main_window.py:195, splash.py:223  |  self._rt(lambda: t2.setText(tr("Łączenie i dzielenie plików PDF")))
    'Łączenie i dzielenie plików PDF': 'Об’єднання й розділення PDF',
    # main_window.py:202, main_window.py:973, widgets.py:690, widgets.py:589  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki': 'Додати файли',
    # main_window.py:202  |  self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
    'Dodaj pliki PDF lub obrazy (Ctrl+O)': 'Додати файли PDF або зображення (Ctrl+O)',
    # main_window.py:215  |  self.btn_help = self._tool("keyboard", N_("Skróty klawiszowe (F1)"))
    'Skróty klawiszowe (F1)': 'Сполучення клавіш (F1)',
    # main_window.py:216  |  self.btn_panel = self._tool("panel-right", N_("Pokaż / ukryj podgląd"), checkable=True)
    'Pokaż / ukryj podgląd': 'Показати / сховати попередній перегляд',
    # main_window.py:224, main_window.py:408, main_window.py:1550  |  self.btn_split = self._button(N_("Podziel…"), "scissors", kind="soft",
    'Podziel…': 'Розділити…',
    # main_window.py:225  |  tip=N_("Podziel na osobne pliki (Ctrl+Shift+S)"))
    'Podziel na osobne pliki (Ctrl+Shift+S)': 'Розділити на окремі файли (Ctrl+Shift+S)',
    # main_window.py:226  |  self.btn_save = self._button(N_("Zapisz PDF"), "file-down", kind="primary",
    'Zapisz PDF': 'Зберегти PDF',
    # main_window.py:227  |  tip=N_("Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)"))
    'Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)': 'Зберегти новий документ як один файл PDF (Ctrl+S)',
    # main_window.py:295, main_window.py:1122, widgets.py:689  |  self._rt(lambda: title.setText(tr("Pliki")))
    'Pliki': 'Файли',
    # main_window.py:300  |  self.btn_add_small = self._tool("plus", N_("Dodaj pliki (Ctrl+O)"))
    'Dodaj pliki (Ctrl+O)': 'Додати файли (Ctrl+O)',
    # main_window.py:322  |  tr("Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.")))
    'Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.': 'Файлів ще не додано.\nПеретягніть їх у вікно або натисніть +.',
    # main_window.py:338  |  self._rt(lambda: lab.setText(tr("STRONY PLIKU")))
    'STRONY PLIKU': 'СТОРІНКИ ФАЙЛУ',
    # main_window.py:357  |  self._rt(lambda: self.range_edit.setPlaceholderText(tr("Zaznacz strony, np. 1-3, 7")))
    'Zaznacz strony, np. 1-3, 7': 'Виділіть сторінки, напр. 1-3, 7',
    # main_window.py:359  |  tr("Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu")))
    'Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu': 'Введіть номери сторінок для виділення; Enter додає їх до документа',
    # main_window.py:371  |  tip=N_("Dodaj zaznaczone strony na koniec dokumentu (Enter)"))
    'Dodaj zaznaczone strony na koniec dokumentu (Enter)': 'Додати виділені сторінки в кінець документа (Enter)',
    # main_window.py:374  |  self.btn_add_all = self._button(lambda: tr("Wszystkie", ctx="strony pliku"), "files",
    ('strony pliku', 'Wszystkie'): 'Усі',
    # main_window.py:375  |  tip=N_("Dodaj wszystkie strony tego pliku"))
    'Dodaj wszystkie strony tego pliku': 'Додати всі сторінки цього файлу',
    # main_window.py:389  |  self._rt(lambda: self.auto_add.setText(tr("Dodawaj od razu wszystkie strony")))
    'Dodawaj od razu wszystkie strony': 'Одразу додавати всі сторінки',
    # main_window.py:391  |  tr("Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\n"
    'Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\nWyłącz, jeśli chcesz wybierać pojedyncze strony.': 'Після додавання файлу всі його сторінки одразу потраплять у кінець нового документа.\nВимкніть, якщо хочете вибирати окремі сторінки.',
    # main_window.py:402  |  self._rt(lambda: title.setText(tr("Nowy dokument")))
    'Nowy dokument': 'Новий документ',
    # main_window.py:407  |  tr("Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach",
    'Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach': 'У документі є розрізи – «{split}» → «{mode}» збереже його частинами',
    # main_window.py:408, main_window.py:1550, split_dialog.py:144  |  split=tr("Podziel…"), mode=tr("W miejscach cięć"))))
    'W miejscach cięć': 'У місцях розрізів',
    # main_window.py:421  |  self._rt(lambda: self.thumb_slider.setToolTip(tr("Rozmiar miniatur (Ctrl + kółko myszy)")))
    'Rozmiar miniatur (Ctrl + kółko myszy)': 'Розмір мініатюр (Ctrl + коліщатко миші)',
    # main_window.py:435  |  self.tb_rot_l = self._tool("rotate-ccw", N_("Obróć w lewo (Shift+R)"))
    'Obróć w lewo (Shift+R)': 'Повернути ліворуч (Shift+R)',
    # main_window.py:436  |  self.tb_rot_r = self._tool("rotate-cw", N_("Obróć w prawo (R)"))
    'Obróć w prawo (R)': 'Повернути праворуч (R)',
    # main_window.py:437  |  self.tb_dup = self._tool("copy", N_("Duplikuj (Ctrl+D)"))
    'Duplikuj (Ctrl+D)': 'Дублювати (Ctrl+D)',
    # main_window.py:438  |  self.tb_cut = self._tool("scissors", N_("Cięcie za stroną – miejsce podziału (K)"))
    'Cięcie za stroną – miejsce podziału (K)': 'Розріз після сторінки – місце розділення (K)',
    # main_window.py:439  |  self.tb_reverse = self._tool("arrow-right-left", N_("Odwróć kolejność (zaznaczonych albo wszystkich)"))
    'Odwróć kolejność (zaznaczonych albo wszystkich)': 'Обернути порядок (виділених або всіх)',
    # main_window.py:440  |  self.tb_sort = self._tool("layers", N_("Uporządkuj według plików i numerów stron"))
    'Uporządkuj według plików i numerów stron': 'Упорядкувати за файлами й номерами сторінок',
    # main_window.py:441  |  self.tb_delete = self._tool("trash-2", N_("Usuń zaznaczone strony (Del)"))
    'Usuń zaznaczone strony (Del)': 'Видалити виділені сторінки (Del)',
    # main_window.py:442  |  self.tb_clear = self._tool("eraser", N_("Wyczyść cały dokument"))
    'Wyczyść cały dokument': 'Очистити весь документ',
    # main_window.py:475  |  tr("Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  "
    'Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  prawy przycisk – więcej opcji': 'Перетягніть, щоб змінити порядок  ·  подвійне клацання – великий перегляд  ·  права кнопка – інші дії',
    # main_window.py:489, widgets.py:706  |  self._rt(lambda: title.setText(tr("Podgląd")))
    'Podgląd': 'Попередній перегляд',
    # main_window.py:559  |  tip = tr("Język interfejsu")
    'Język interfejsu': 'Мова інтерфейсу',
    # main_window.py:564  |  b.setAccessibleName(tr("Język interfejsu: {name}", name=i18n.LANGUAGES.get(lang, lang)))
    'Język interfejsu: {name}': 'Мова інтерфейсу: {name}',
    # main_window.py:577  |  self.toast.show_message(self.theme, tr("Język zmienisz po zakończeniu bieżącej operacji."), "info")
    'Język zmienisz po zakończeniu bieżącej operacji.': 'Мову можна буде змінити після завершення поточної операції.',
    # main_window.py:584  |  self.toast.show_message(self.theme, tr("Język: {name}", name=i18n.LANGUAGES.get(lang, lang)), "info")
    'Język: {name}': 'Мова: {name}',
    # main_window.py:647, main_window.py:1710  |  self.a_open = self._action(N_("Dodaj pliki…"), self.open_files, QKeySequence.Open)
    'Dodaj pliki…': 'Додати файли…',
    # main_window.py:648  |  self.a_save = self._action(N_("Zapisz jako PDF…"), self.save_document, QKeySequence.Save)
    'Zapisz jako PDF…': 'Зберегти як PDF…',
    # main_window.py:649  |  self.a_split = self._action(N_("Podziel na pliki…"), self.split_document, "Ctrl+Shift+S")
    'Podziel na pliki…': 'Розділити на файли…',
    # main_window.py:650, widgets.py:727, widgets.py:732  |  self.a_help = self._action(N_("Skróty klawiszowe"), self.show_shortcuts, "F1")
    'Skróty klawiszowe': 'Сполучення клавіш',
    # main_window.py:653, main_window.py:664, main_window.py:1728, main_window.py:1709  |  self.a_select_all = self._action(N_("Zaznacz wszystkie"), self.select_all_comp, QKeySequence.SelectAll,
    'Zaznacz wszystkie': 'Виділити все',
    # main_window.py:655, main_window.py:1707  |  self.a_delete = self._action(N_("Usuń"), self.delete_selected, [QKeySequence.Delete, "Backspace"], g, wc)
    'Usuń': 'Видалити',
    # main_window.py:656, main_window.py:1697  |  self.a_rot_r = self._action(N_("Obróć w prawo"), lambda: self.rotate_selected(90), "R", g, wc)
    'Obróć w prawo': 'Повернути праворуч',
    # main_window.py:657, main_window.py:1698  |  self.a_rot_l = self._action(N_("Obróć w lewo"), lambda: self.rotate_selected(-90), "Shift+R", g, wc)
    'Obróć w lewo': 'Повернути ліворуч',
    # main_window.py:658, main_window.py:1699  |  self.a_dup = self._action(N_("Duplikuj"), self.duplicate_selected, "Ctrl+D", g, wc)
    'Duplikuj': 'Дублювати',
    # main_window.py:659, main_window.py:1472, main_window.py:1700  |  self.a_cut = self._action(N_("Cięcie za stroną"), self.toggle_cut, "K", g, wc)
    'Cięcie za stroną': 'Розріз після сторінки',
    # main_window.py:660  |  self.a_left = self._action(N_("Przesuń w lewo"), lambda: self.move_selected(-1), "Ctrl+Left", g, wc)
    'Przesuń w lewo': 'Посунути ліворуч',
    # main_window.py:661  |  self.a_right = self._action(N_("Przesuń w prawo"), lambda: self.move_selected(1), "Ctrl+Right", g, wc)
    'Przesuń w prawo': 'Посунути праворуч',
    # main_window.py:662, main_window.py:1702  |  self.a_home = self._action(N_("Przenieś na początek"), lambda: self.move_selected_to(0), "Ctrl+Home", g, wc)
    'Przenieś na początek': 'Перемістити на початок',
    # main_window.py:663, main_window.py:1703  |  self.a_end = self._action(N_("Przenieś na koniec"), lambda: self.move_selected_to(None), "Ctrl+End", g, wc)
    'Przenieś na koniec': 'Перемістити в кінець',
    # main_window.py:666, widgets.py:388  |  self.a_remove_file = self._action(N_("Usuń plik z listy"), self._remove_current_file, QKeySequence.Delete,
    'Usuń plik z listy': 'Вилучити файл зі списку',
    # main_window.py:704, main_window.py:1435  |  self.a_undo = self.ws.undo.createUndoAction(self, tr("Cofnij"))
    'Cofnij': 'Скасувати',
    # main_window.py:706  |  self.a_redo = self.ws.undo.createRedoAction(self, tr("Ponów"))
    'Ponów': 'Повторити',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    'Cofnij: {action} (Ctrl+Z)': 'Скасувати: {action} (Ctrl+Z)',
    # main_window.py:719  |  self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=self._lc(t)) if t else tr("Cofnij (Ctrl+Z)"))
    'Cofnij (Ctrl+Z)': 'Скасувати (Ctrl+Z)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów: {action} (Ctrl+Y)': 'Повторити: {action} (Ctrl+Y)',
    # main_window.py:722  |  self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=self._lc(t)) if t else tr("Ponów (Ctrl+Y)"))
    'Ponów (Ctrl+Y)': 'Повторити (Ctrl+Y)',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw jasny': 'Увімкнути світлу тему',
    # main_window.py:818  |  self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))
    'Włącz motyw ciemny': 'Увімкнути темну тему',
    # main_window.py:845  |  self.toast.show_message(self.theme, tr("Za mało miejsca na panel podglądu – użyj dużego "
    'Za mało miejsca na panel podglądu – użyj dużego podglądu (Spacja).': 'Замало місця для панелі попереднього перегляду – скористайтеся великим переглядом (Пропуск).',
    # main_window.py:919  |  box.setText(tr("Nowy dokument nie został zapisany."))
    'Nowy dokument nie został zapisany.': 'Новий документ не збережено.',
    # main_window.py:920  |  box.setInformativeText(tr("Czy zapisać go przed zamknięciem programu?"))
    'Czy zapisać go przed zamknięciem programu?': 'Зберегти його перед закриттям програми?',
    # main_window.py:921  |  save = box.addButton(tr("Zapisz…"), QMessageBox.AcceptRole)
    'Zapisz…': 'Зберегти…',
    # main_window.py:922  |  discard = box.addButton(tr("Zamknij bez zapisu"), QMessageBox.DestructiveRole)
    'Zamknij bez zapisu': 'Закрити без збереження',
    # main_window.py:923, main_window.py:1871, split_dialog.py:205, widgets.py:220  |  box.addButton(tr("Anuluj"), QMessageBox.RejectRole)
    'Anuluj': 'Скасувати',
    # main_window.py:981  |  msg = tr("Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:", name=name)
    'Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:': 'Неправильний пароль до «{name}». Спробуйте ще раз.\n\nПароль:',
    # main_window.py:983  |  msg = tr("Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:", name=name)
    'Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:': 'Файл «{name}» захищено паролем.\n\nПароль:',
    # main_window.py:985  |  text, ok = QInputDialog.getText(self, tr("Plik zabezpieczony"), msg, QLineEdit.Password)
    'Plik zabezpieczony': 'Захищений файл',
    # main_window.py:1008  |  self.toast.show_message(self.theme, tr("W podanym folderze nie ma plików PDF ani zdjęć."), "info")
    'W podanym folderze nie ma plików PDF ani zdjęć.': 'У вказаній папці немає файлів PDF чи зображень.',
    # main_window.py:1015  |  errors: list[str] = [tr("Folder „{folder}” nie zawiera plików PDF ani zdjęć.", folder=d)
    'Folder „{folder}” nie zawiera plików PDF ani zdjęć.': 'Папка «{folder}» не містить файлів PDF чи зображень.',
    # main_window.py:1029, main_window.py:1039  |  self.overlay.start(tr("Wczytywanie plików…"), "", cancellable=False)
    'Wczytywanie plików…': 'Завантаження файлів…',
    # main_window.py:1035  |  detail = tr("{i} z {n}: {name}", i=i + 1, n=len(paths), name=os.path.basename(path))
    '{i} z {n}: {name}': '{i} з {n}: {name}',
    # main_window.py:1067  |  errors.append(tr("„{name}”: {error}", name=os.path.basename(path), error=exc))
    '„{name}”: {error}': '«{name}»: {error}',
    # main_window.py:1099  |  label = Lazy.n(n, "Dodaj {n} plik", "Dodaj {n} pliki", "Dodaj {n} plików") if n else Lazy("Dodaj strony")
    'Dodaj strony': 'Додати сторінки',
    # main_window.py:1109  |  QMessageBox.warning(self, APP_NAME, tr("Nie wszystkie pliki udało się dodać:\n\n{errors}",
    'Nie wszystkie pliki udało się dodać:\n\n{errors}': 'Не всі файли вдалося додати:\n\n{errors}',
    # main_window.py:1128  |  self.toast.show_message(self.theme, tr("Ten plik jest już na liście."), "info")
    'Ten plik jest już na liście.': 'Цей файл уже є в списку.',
    # main_window.py:1130  |  self.toast.show_message(self.theme, tr("Pominięto plik zabezpieczony hasłem."), "info")
    'Pominięto plik zabezpieczony hasłem.': 'Пропущено файл, захищений паролем.',
    # main_window.py:1167  |  raise PdfError(tr("Nie udało się przetworzyć obrazu „{name}”.", name=name))
    'Nie udało się przetworzyć „{name}”.': 'Не вдалося обробити «{name}».',
    # main_window.py:1169, pdfcore.py:296  |  raise PdfError(tr("Nie udało się otworzyć obrazu „{name}” – plik jest uszkodzony "
    'Nie udało się otworzyć „{name}” – plik jest uszkodzony lub ma nieobsługiwany format.': 'Не вдалося відкрити «{name}» – файл пошкоджено або його формат не підтримується.',
    # main_window.py:1224  |  self.src_hint.setText(tr("Tu pojawią się strony wybranego pliku.") if n == 0
    'Tu pojawią się strony wybranego pliku.': 'Тут з’являться сторінки вибраного файлу.',
    # main_window.py:1225  |  else tr("Wybierz plik z listy, aby zobaczyć jego strony."))
    'Wybierz plik z listy, aby zobaczyć jego strony.': 'Виберіть файл зі списку, щоб побачити його сторінки.',
    # main_window.py:1232, main_window.py:592  |  src.name = tr("{name} (poprzednia wersja)", name=src.name)
    '{name} (poprzednia wersja)': '{name} (попередня версія)',
    # main_window.py:1290  |  self.ws.apply(Lazy("Usuń plik {name}", name=src.name), items=items, order=order)
    'Usuń plik {name}': 'Вилучити файл {name}',
    # main_window.py:1296  |  msg = tr("Usunięto „{name}”", name=src.name)
    'Usunięto „{name}”': 'Вилучено «{name}»',
    # main_window.py:1306  |  self.ws.apply(Lazy("Dodaj strony z {name}", name=src.name), items=list(self.ws.items) + pages, select=[])
    'Dodaj strony z {name}': 'Додати сторінки з {name}',
    # main_window.py:1330  |  short, tiny = tr("Dodaj ({n})", n=n), str(n)
    'Dodaj ({n})': 'Додати ({n})',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    'Dodaj zaznaczone': 'Додати виділені',
    # main_window.py:1332  |  full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
    ('przycisk', 'Dodaj'): 'Додати',
    # main_window.py:1455  |  self.ws.apply(Lazy("Obróć strony"), items=pdfcore.rotate_items(self.ws.items, uids, delta), select=uids)
    'Obróć strony': 'Повернути сторінки',
    # main_window.py:1462  |  self.ws.apply(Lazy("Duplikuj strony"), items=items, select=copies)
    'Duplikuj strony': 'Дублювати сторінки',
    # main_window.py:1470  |  self.toast.show_message(self.theme, tr("Za ostatnią stroną nie trzeba wstawiać cięcia."), "info")
    'Za ostatnią stroną nie trzeba wstawiać cięcia.': 'Після останньої сторінки розріз не потрібен.',
    # main_window.py:1475  |  self.ws.apply(Lazy("Usuń cięcia"), items=pdfcore.clear_cuts(self.ws.items))
    'Usuń cięcia': 'Видалити розрізи',
    # main_window.py:1481  |  self.ws.apply(Lazy("Przesuń strony"), items=pdfcore.step_items(self.ws.items, uids, delta), select=uids)
    'Przesuń strony': 'Посунути сторінки',
    # main_window.py:1488  |  self.ws.apply(Lazy("Przenieś strony"), items=pdfcore.move_items(self.ws.items, uids, t), select=uids)
    'Przenieś strony': 'Перемістити сторінки',
    # main_window.py:1493  |  self.ws.apply(Lazy("Zmień kolejność"), items=pdfcore.move_items(self.ws.items, uids, index), select=uids)
    'Zmień kolejność': 'Змінити порядок',
    # main_window.py:1500  |  self.ws.apply(Lazy("Odwróć kolejność zaznaczonych"), items=pdfcore.reverse_items(self.ws.items, uids),
    'Odwróć kolejność zaznaczonych': 'Обернути порядок виділених',
    # main_window.py:1503  |  self.ws.apply(Lazy("Odwróć kolejność"), items=pdfcore.reverse_items(self.ws.items))
    'Odwróć kolejność': 'Обернути порядок',
    # main_window.py:1508  |  self.ws.apply(Lazy("Uporządkuj według plików"), items=pdfcore.sort_by_source(self.ws.items, self.ws.order))
    'Uporządkuj według plików': 'Упорядкувати за файлами',
    # main_window.py:1514  |  self.ws.apply(Lazy("Wyczyść dokument"), items=[], select=[])
    'Wyczyść dokument': 'Очистити документ',
    # main_window.py:1515  |  self._undo_toast(tr("Usunięto wszystkie strony ({n})", n=n))
    'Usunięto wszystkie strony ({n})': 'Видалено всі сторінки ({n})',
    # main_window.py:1612  |  detail = tr("{name}, s. {page}", name=src.name, page=it.page + 1)
    '{name}, s. {page}': '{name}, с. {page}',
    # main_window.py:1621, main_window.py:1615  |  label = tr("Strona {n} z {count}", n=row + 1, count=src.page_count)
    'Strona {n} z {count}': 'Сторінка {n} з {count}',
    # main_window.py:1705  |  add(tr("Zapisz zaznaczone jako PDF…"), self.save_selected, "file-down")
    'Zapisz zaznaczone jako PDF…': 'Зберегти виділені як PDF…',
    # main_window.py:1713  |  add(tr("Usuń wszystkie cięcia"), self.clear_cuts, "eraser")
    'Usuń wszystkie cięcia': 'Видалити всі розрізи',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu ({n})': 'Додати до документа ({n})',
    # main_window.py:1722  |  self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
    'Dodaj do dokumentu': 'Додати до документа',
    # main_window.py:1725, main_window.py:1694  |  self._menu_add(m, tr("Duży podgląd"), lambda: self._open_large_preview("src", row), "eye", "Space",
    'Duży podgląd': 'Великий перегляд',
    # main_window.py:1729, main_window.py:1742, widgets.py:588  |  self._menu_add(m, tr("Dodaj wszystkie strony"), lambda: self.add_all_pages(self.src_model.sid), "files")
    'Dodaj wszystkie strony': 'Додати всі сторінки',
    # main_window.py:1743  |  self._menu_add(m, tr("Podziel ten plik…"), lambda: self.split_document(source=sid), "scissors")
    'Podziel ten plik…': 'Розділити цей файл…',
    # main_window.py:1745, main_window.py:1816  |  self._menu_add(m, tr("Pokaż w folderze"), lambda: self._reveal(src.path), reveal_icon)
    'Pokaż w folderze': 'Показати в папці',
    # main_window.py:1747  |  self._menu_add(m, tr("Usuń z listy"), lambda: self.remove_source(sid), "x", "Delete")
    'Usuń z listy': 'Вилучити зі списку',
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    '{stem}_nowy.pdf': '{stem}_новий.pdf',
    # main_window.py:1758  |  return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
    'dokument.pdf': 'документ.pdf',
    # main_window.py:1759  |  return tr("połączony.pdf")
    'połączony.pdf': 'об’єднаний.pdf',
    # main_window.py:1765  |  QMessageBox.warning(self, APP_NAME, tr("Plik „{name}” jest bardzo duży i pozostaje otwarty jako "
    'Plik „{name}” jest bardzo duży i pozostaje otwarty jako źródło – nie można go nadpisać. Wybierz inną nazwę.': 'Файл «{name}» дуже великий і залишається відкритим як джерело – його не можна перезаписати. Виберіть інше ім’я.',
    # main_window.py:1788  |  self.toast.show_message(self.theme, tr("Dokument jest pusty – najpierw dodaj strony."), "warn")
    'Dokument jest pusty – najpierw dodaj strony.': 'Документ порожній – спочатку додайте сторінки.',
    # main_window.py:1791  |  path, _ = QFileDialog.getSaveFileName(self, tr("Zapisz jako PDF"),
    'Zapisz jako PDF': 'Зберегти як PDF',
    # main_window.py:1793  |  tr("Dokument PDF ({patterns})", patterns="*.pdf"))
    'Dokument PDF ({patterns})': 'Документ PDF ({patterns})',
    # main_window.py:1818  |  self._set_status(lambda: tr("Zapisano: {path}", path=path))
    'Zapisano: {path}': 'Збережено: {path}',
    # main_window.py:1822  |  self._run_job(tr("Zapisywanie dokumentu…"), job, done)
    'Zapisywanie dokumentu…': 'Збереження документа…',
    # main_window.py:1834  |  self.toast.show_message(self.theme, tr("Najpierw dodaj plik PDF do podzielenia."), "warn")
    'Najpierw dodaj plik PDF do podzielenia.': 'Спочатку додайте файл PDF, який потрібно розділити.',
    # main_window.py:1870  |  yes = box.addButton(tr("Zastąp"), QMessageBox.AcceptRole)
    'Zastąp': 'Замінити',
    # main_window.py:1888  |  self.toast.show_message(self.theme, msg, "ok", tr("Otwórz folder"), lambda: self._open_folder(plan.folder),
    'Otwórz folder': 'Відкрити папку',
    # main_window.py:1893  |  self._run_job(tr("Dzielenie na pliki…"), job, done)
    'Dzielenie na pliki…': 'Розділення на файли…',
    # main_window.py:1914  |  self.toast.show_message(self.theme, tr("Anulowano."), "info")
    'Anulowano.': 'Скасовано.',
    # main_window.py:1932  |  bridge.failed.emit(tr("Nieoczekiwany błąd: {error}", error=exc))
    'Nieoczekiwany błąd: {error}': 'Неочікувана помилка: {error}',
    # main_window.py:1939  |  self.overlay.set_detail(Lazy("Przerywanie…"))
    'Przerywanie…': 'Переривання…',
    # models.py:188  |  parts = [tr("Strona {n} · {file}, s. {page}", n=index.row() + 1, file=name, page=it.page + 1)]
    'Strona {n} · {file}, s. {page}': 'Сторінка {n} · {file}, с. {page}',
    # models.py:192  |  parts.append(tr("cięcie za stroną"))
    'cięcie za stroną': 'розріз після сторінки',
    # models.py:195, models.py:255, models.py:252  |  return tr("Strona {n}", n=index.row() + 1)
    'Strona {n}': 'Сторінка {n}',
    # models.py:248  |  head = tr("Strona {n} · jest już w nowym dokumencie", n=p + 1)
    'Strona {n} · jest już w nowym dokumencie': 'Сторінка {n} · уже є в новому документі',
    # models.py:250  |  head = tr("Strona {n} · w nowym dokumencie {count}×", n=p + 1, count=n)
    'Strona {n} · w nowym dokumencie {count}×': 'Сторінка {n} · у новому документі {count}×',
    # models.py:253  |  return "\n".join((head, tr("Przeciągnij do dokumentu albo naciśnij Enter")))
    'Przeciągnij do dokumentu albo naciśnij Enter': 'Перетягніть у документ або натисніть Enter',
    # pdfcore.py:260  |  raise PdfError(tr("„{path}” jest folderem.", path=path))
    '„{path}” jest folderem.': '«{path}» – це папка.',
    # pdfcore.py:262  |  raise PdfError(tr("Nie znaleziono pliku „{path}”.", path=path))
    'Nie znaleziono pliku „{path}”.': 'Файл «{path}» не знайдено.',
    # pdfcore.py:264  |  raise PdfError(tr("„{name}” nie jest plikiem PDF ani obrazem.", name=name))
    '„{name}” nie jest plikiem PDF ani obrazem.': '«{name}» не є ні файлом PDF, ні зображенням.',
    # pdfcore.py:271  |  raise PdfError(tr("Plik „{name}” jest pusty (0 B).", name=name))
    'Plik „{name}” jest pusty (0 B).': 'Файл «{name}» порожній (0 Б).',
    # pdfcore.py:291  |  raise PdfError(tr("Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?",
    'Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?': 'Немає доступу до файлу «{name}». Можливо, його відкрито в іншій програмі?',
    # pdfcore.py:298  |  raise PdfError(tr("Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.",
    'Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.': 'Не вдалося відкрити «{name}»: файл пошкоджено або це не PDF.',
    # pdfcore.py:309  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.': '«{name}» має розширення .pdf, але це пошкоджене зображення.',
    # pdfcore.py:312  |  raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.", name=name))
    '„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.': '«{name}» має розширення .pdf, але не є документом PDF.',
    # pdfcore.py:321  |  raise PasswordCancelled(tr("Pominięto zabezpieczony plik „{name}”.", name=name))
    'Pominięto zabezpieczony plik „{name}”.': 'Пропущено захищений файл «{name}».',
    # pdfcore.py:330  |  raise PdfError(tr("Plik „{name}” nie zawiera żadnych stron.", name=name))
    'Plik „{name}” nie zawiera żadnych stron.': 'Файл «{name}» не містить жодної сторінки.',
    # pdfcore.py:516  |  raise RangeError(tr("Zakres „{part}” wykracza poza strony 1–{n}.", part=part.strip(), n=n))
    'Zakres „{part}” wykracza poza strony 1–{n}.': 'Діапазон «{part}» виходить за межі сторінок 1–{n}.',
    # pdfcore.py:522  |  raise RangeError(tr("Strona {page} nie istnieje (dostępne 1–{n}).", page=v, n=n))
    'Strona {page} nie istnieje (dostępne 1–{n}).': 'Сторінки {page} не існує (доступні 1–{n}).',
    # pdfcore.py:524  |  raise RangeError(tr("Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-", part=part.strip()[:30]))
    'Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-': 'Незрозумілий фрагмент «{part}». Приклад: 1-3, 5, 8-',
    # pdfcore.py:541  |  raise RangeError(tr("Wpisz zakresy stron, np. 1-3, 4-6, 7-"))
    'Wpisz zakresy stron, np. 1-3, 4-6, 7-': 'Введіть діапазони сторінок, напр. 1-3, 4-6, 7-',
    # pdfcore.py:615  |  return name or tr("dokument", ctx="domyślna nazwa pliku")
    ('domyślna nazwa pliku', 'dokument'): 'документ',
    # pdfcore.py:652  |  raise RangeError(tr("Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} "
    'Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} i {to_field}.': 'Шаблон імені може містити лише поля {name_field}, {nr_field}, {from_field} і {to_field}.',
    # pdfcore.py:662  |  raise RangeError(tr("Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól "
    'Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól ({name_field}, {nr_field}, {from_field}, {to_field}).': 'Неправильний шаблон імені – перевірте дужки {braces} і назви полів ({name_field}, {nr_field}, {from_field}, {to_field}).',
    # pdfcore.py:903  |  raise PdfError(tr("Brakuje pliku źródłowego dla części stron."))
    'Brakuje pliku źródłowego dla części stron.': 'Бракує файлу-джерела для деяких сторінок.',
    # pdfcore.py:921  |  raise PdfError(tr("Nie udało się skopiować stron z „{name}”.", name=src.name))
    'Nie udało się skopiować stron z „{name}”.': 'Не вдалося скопіювати сторінки з «{name}».',
    # pdfcore.py:973  |  return None if os.path.isabs(folder) else tr("Podaj pełną ścieżkę folderu.")
    'Podaj pełną ścieżkę folderu.': 'Вкажіть повний шлях до папки.',
    # pdfcore.py:979, pdfcore.py:991  |  return tr("Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.", folder=folder)
    'Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.': 'Немає дозволу на запис у папку «{folder}». Виберіть іншу папку.',
    # pdfcore.py:981  |  return tr("Nie można użyć folderu „{folder}”.", folder=folder)
    'Nie można użyć folderu „{folder}”.': 'Не вдається використати папку «{folder}».',
    # pdfcore.py:993  |  raise PdfError(tr("Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.",
    'Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.': 'Не вдається використати папку «{folder}» – перевірте, чи правильний шлях.',
    # pdfcore.py:1005  |  raise PdfError(tr("Nie można zapisać „{name}” – plik jest otwarty w innym programie "
    'Nie można zapisać „{name}” – plik jest otwarty w innym programie albo brak uprawnień do folderu.': 'Не вдається зберегти «{name}» – файл відкрито в іншій програмі або немає дозволу на доступ до папки.',
    # pdfcore.py:1009  |  raise PdfError(tr("Nie można zapisać „{name}”: {reason}.", name=base, reason=exc.strerror or exc))
    'Nie można zapisać „{name}”: {reason}.': 'Не вдається зберегти «{name}»: {reason}.',
    # pdfcore.py:1013  |  raise PdfError(tr("Brak uprawnień do zapisu w folderze „{folder}”.", folder=folder))
    'Brak uprawnień do zapisu w folderze „{folder}”.': 'Немає дозволу на запис у папку «{folder}».',
    # pdfcore.py:1016  |  raise PdfError(tr("Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.",
    'Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.': 'Не вдалося зберегти «{name}». Перевірте, чи є вільне місце на диску.',
    # pdfcore.py:1030  |  raise PdfError(tr("Dokument nie ma żadnych stron."))
    'Dokument nie ma żadnych stron.': 'Документ не містить жодної сторінки.',
    # pdfcore.py:1087  |  return tr("{size} B", ctx="rozmiar pliku", size=int(v))
    ('rozmiar pliku', '{size} B'): '{size} Б',
    # pdfcore.py:1090  |  return tr("{size} KB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} KB'): '{size} КБ',
    # pdfcore.py:1093  |  return tr("{size} MB", ctx="rozmiar pliku", size=_decimal(v))
    ('rozmiar pliku', '{size} MB'): '{size} МБ',
    # pdfcore.py:1094  |  return tr("{size} GB", ctx="rozmiar pliku", size=_decimal(v / 1024))
    ('rozmiar pliku', '{size} GB'): '{size} ГБ',
    # preview.py:111  |  self._rt(lambda: self.fail_text.setText(tr("Nie udało się wyświetlić tej strony")))
    'Nie udało się wyświetlić tej strony': 'Не вдалося показати цю сторінку',
    # preview.py:446  |  tr("Brak strony do podglądu.") if large else
    'Brak strony do podglądu.': 'Немає сторінки для перегляду.',
    # preview.py:447  |  tr("Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.")))
    'Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.': 'Клацніть сторінку, щоб побачити її тут.\nПодвійне клацання чи Пропуск – великий перегляд.',
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona (←)': 'Попередня сторінка (←)',
    # preview.py:466  |  tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
    'Poprzednia strona': 'Попередня сторінка',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona (→)': 'Наступна сторінка (→)',
    # preview.py:468  |  tr("Następna strona (→)") if large else tr("Następna strona")))
    'Następna strona': 'Наступна сторінка',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz (−)': 'Зменшити (−)',
    # preview.py:473  |  self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
    'Pomniejsz': 'Зменшити',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ (+)': 'Збільшити (+)',
    # preview.py:474  |  self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
    'Powiększ': 'Збільшити',
    # preview.py:478  |  self._rt(lambda: self.btn_zoom.setToolTip(tr("Wybierz powiększenie")))
    'Wybierz powiększenie': 'Вибрати масштаб',
    # preview.py:482  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości (W)': 'За шириною (W)',
    # preview.py:482, preview.py:493  |  tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
    'Dopasuj do szerokości': 'За шириною',
    # preview.py:484  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    'Cała strona (0)': 'Уся сторінка (0)',
    # preview.py:484, preview.py:496  |  tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
    ('zoom', 'Cała strona'): 'Уся сторінка',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Duży podgląd (Spacja)': 'Великий перегляд (Пропуск)',
    # preview.py:486  |  tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
    'Zamknij (Esc)': 'Закрити (Esc)',
    # preview.py:628  |  self._rt(lambda: self.setWindowTitle(tr("Podgląd strony")))
    'Podgląd strony': 'Перегляд сторінки',
    # split_dialog.py:50  |  self.setWindowTitle(tr("Podziel na pliki"))
    'Podziel na pliki': 'Розділити на файли',
    # split_dialog.py:58  |  title = QLabel(tr("Podziel na osobne pliki PDF"))
    'Podziel na osobne pliki PDF': 'Розділити на окремі файли PDF',
    # split_dialog.py:62  |  sub = QLabel(tr("Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian."))
    'Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian.': 'Виберіть, які сторінки розділити і як. Оригінальні файли залишаться без змін.',
    # split_dialog.py:78  |  grid.addWidget(QLabel(tr("Strony z:")), row, 0)
    'Strony z:': 'Сторінки з:',
    # split_dialog.py:95  |  grid.addWidget(self._section(tr("SPOSÓB PODZIAŁU", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'SPOSÓB PODZIAŁU'): 'СПОСІБ РОЗДІЛЕННЯ',
    # split_dialog.py:123  |  self.ranges.setPlaceholderText(tr("np. 1-3, 4-10, 11-"))
    'np. 1-3, 4-10, 11-': 'напр. 1-3, 4-10, 11-',
    # split_dialog.py:125  |  add("ranges", tr("Według zakresów"), self.ranges,
    'Według zakresów': 'За діапазонами',
    # split_dialog.py:126  |  tr("Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca."))
    'Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca.': 'Кома розділяє файли, «+» об’єднує фрагменти в один файл (напр. 1-2+5), «7-» означає від 7 до кінця.',
    # split_dialog.py:132  |  add("every", tr("Co ile stron"), self._left(self.every, "every"))
    'Co ile stron': 'Частинами по',
    # split_dialog.py:138  |  add("equal", tr("Na równe części"), self._left(self.parts, "equal"))
    'Na równe części': 'На рівні частини',
    # split_dialog.py:140  |  add("each", tr("Każda strona osobno"), None)
    'Każda strona osobno': 'Кожна сторінка окремо',
    # split_dialog.py:148  |  add("selected", tr("Zaznaczone strony"), self.sel_label)
    'Zaznaczone strony': 'Виділені сторінки',
    # split_dialog.py:150  |  grid.addWidget(self._section(tr("ZAPIS", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
    ('nagłówek sekcji', 'ZAPIS'): 'ЗБЕРЕЖЕННЯ',
    # split_dialog.py:153  |  grid.addWidget(QLabel(tr("Folder:")), row, 0)
    'Folder:': 'Папка:',
    # split_dialog.py:158  |  self.browse = QPushButton(tr("Wybierz…"))
    'Wybierz…': 'Вибрати…',
    # split_dialog.py:164  |  grid.addWidget(QLabel(tr("Nazwy plików:")), row, 0)
    'Nazwy plików:': 'Імена файлів:',
    # split_dialog.py:174  |  ph = QLabel(tr("{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona",
    ('pola wzorca', '{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona'): '{name} – ім’я файлу, {nr} – номер частини, {from} / {to} – перша й остання сторінка',
    # split_dialog.py:194  |  lay.addWidget(self._section(tr("WYNIK", ctx="nagłówek sekcji")))
    ('nagłówek sekcji', 'WYNIK'): 'РЕЗУЛЬТАТ',
    # split_dialog.py:208  |  self.ok = QPushButton(tr("Podziel"))
    'Podziel': 'Розділити',
    # split_dialog.py:272  |  d = QFileDialog.getExistingDirectory(self, tr("Wybierz folder na pliki"),
    'Wybierz folder na pliki': 'Виберіть папку для файлів',
    # split_dialog.py:309, split_dialog.py:311  |  return tr("dokument", ctx="nazwa pliku")
    ('nazwa pliku', 'dokument'): 'документ',
    # split_dialog.py:319  |  self.cuts_label.setText(tr("dostępne dla nowego dokumentu"))
    'dostępne dla nowego dokumentu': 'доступно для нового документа',
    # split_dialog.py:321  |  self.cuts_label.setText(tr("{cuts} → {files}", ctx="cięcia → pliki",
    ('cięcia → pliki', '{cuts} → {files}'): '{cuts} → {files}',
    # split_dialog.py:325  |  self.cuts_label.setText(tr("brak cięć – zaznacz stronę w dokumencie i naciśnij K"))
    'brak cięć – zaznacz stronę w dokumencie i naciśnij K': 'немає розрізів – виділіть сторінку в документі й натисніть K',
    # split_dialog.py:330  |  else tr("brak zaznaczonych stron"))
    'brak zaznaczonych stron': 'немає виділених сторінок',
    # split_dialog.py:361  |  raise RangeError(tr("Brak stron do podziału."))
    'Brak stron do podziału.': 'Немає сторінок для розділення.',
    # split_dialog.py:379  |  raise RangeError(tr("Nie zaznaczono stron."))
    'Nie zaznaczono stron.': 'Сторінки не виділено.',
    # split_dialog.py:388  |  self.result.setText(_span(t.muted, tr("Wpisz zakresy stron, np. 1-3, 4-6, 7- "
    'Wpisz zakresy stron, np. 1-3, 4-6, 7- albo wybierz inny sposób podziału.': 'Введіть діапазони сторінок (напр. 1-3, 4-6, 7-) або виберіть інший спосіб розділення.',
    # split_dialog.py:406  |  self.result.setText(_span(t.danger, tr("Wybierz folder, w którym zapisać pliki.")))
    'Wybierz folder, w którym zapisać pliki.': 'Виберіть папку для збереження файлів.',
    # split_dialog.py:410  |  self.result.setText(_span(t.danger, tr("Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.")))
    'Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.': 'Вкажіть повний шлях до папки, напр. C:\\Users\\…\\Documents.',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strona {pages}': 'сторінка {pages}',
    # split_dialog.py:417  |  desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
    'strony {pages}': 'сторінки {pages}',
    # widgets.py:280  |  self.title.setText(tr("Proszę czekać…") if self._title_src is None else str(self._title_src))
    'Proszę czekać…': 'Зачекайте…',
    # widgets.py:387  |  self._rt(lambda: self.btn_add.setToolTip(tr("Dodaj wszystkie strony do dokumentu")))
    'Dodaj wszystkie strony do dokumentu': 'Додати всі сторінки до документа',
    # widgets.py:416  |  self.pill.setToolTip(tr("Stron tego pliku w nowym dokumencie: {n}", n=self.used))
    'Stron tego pliku w nowym dokumencie: {n}': 'Сторінок цього файлу в новому документі: {n}',
    # widgets.py:524  |  TITLE_NO_FILES = N_("Ułóż swój nowy dokument")
    'Ułóż swój nowy dokument': 'Складіть свій новий документ',
    # widgets.py:525  |  TITLE_HAS_FILES = N_("Dokument jest pusty")
    'Dokument jest pusty': 'Документ порожній',
    # widgets.py:526  |  TEXT_NO_FILES = N_("Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, "
    'Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, usuwać, łączyć w jeden plik i dzielić na części.': 'Перетягніть сюди файли PDF або зображення. Потім сторінки можна переставляти, повертати, видаляти, об’єднувати в один файл і розділяти на частини.',
    # widgets.py:528  |  TEXT_HAS_FILES = N_("Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie "
    'Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie strony wybranego pliku.': 'Виділіть сторінки на панелі «Файли» і перетягніть їх сюди або одразу додайте всі сторінки вибраного файлу.',
    # widgets.py:691  |  (("Ctrl+S",), N_("Zapisz nowy dokument jako PDF")),
    'Zapisz nowy dokument jako PDF': 'Зберегти новий документ як\xa0PDF',  # NBSP: «як PDF» не розривати
    # widgets.py:692  |  (("Ctrl+Shift+S",), N_("Podziel na osobne pliki")),
    'Podziel na osobne pliki': 'Розділити на окремі файли',
    # widgets.py:693  |  (("Ctrl+Z", "Ctrl+Y"), N_("Cofnij / ponów")),
    'Cofnij / ponów': 'Скасувати / повторити',
    # widgets.py:694  |  (("F1",), N_("Ta lista skrótów")),
    'Ta lista skrótów': 'Цей список сполучень клавіш',
    # widgets.py:696  |  ("pages", N_("Strony"), [
    'Strony': 'Сторінки',
    # widgets.py:698  |  (("Del",), N_("Usuń zaznaczone strony")),
    'Usuń zaznaczone strony': 'Видалити виділені сторінки',
    # widgets.py:699  |  (("R", "Shift+R"), N_("Obróć w prawo / w lewo")),
    'Obróć w prawo / w lewo': 'Повернути праворуч / ліворуч',
    # widgets.py:700  |  (("Ctrl+D",), N_("Duplikuj zaznaczone")),
    'Duplikuj zaznaczone': 'Дублювати виділені',
    # widgets.py:701  |  (("Ctrl+←", "Ctrl+→"), N_("Przesuń zaznaczone o jedno miejsce")),
    'Przesuń zaznaczone o jedno miejsce': 'Посунути виділені на одну позицію',
    # widgets.py:702  |  (("Ctrl+Home", "Ctrl+End"), N_("Przenieś zaznaczone na początek / koniec")),
    'Przenieś zaznaczone na początek / koniec': 'Перемістити виділені на початок / в кінець',
    # widgets.py:703  |  (("K",), N_("Wstaw lub usuń cięcie za stroną")),
    'Wstaw lub usuń cięcie za stroną': 'Вставити або видалити розріз після сторінки',
    # widgets.py:704  |  (("Enter",), N_("Dodaj strony zaznaczone w panelu „Pliki”")),
    'Dodaj strony zaznaczone w panelu „Pliki”': 'Додати сторінки, виділені на панелі «Файли»',
    # widgets.py:707  |  ((N_("Spacja"),), N_("Duży podgląd strony (także dwuklik)")),
    'Duży podgląd strony (także dwuklik)': 'Великий перегляд сторінки (також подвійне клацання)',
    # widgets.py:708  |  (("←", "→"), N_("Poprzednia / następna strona (duży podgląd)")),
    'Poprzednia / następna strona (duży podgląd)': 'Попередня / наступна сторінка (великий перегляд)',
    # widgets.py:709  |  (("+", "−"), N_("Powiększ / pomniejsz (duży podgląd)")),
    'Powiększ / pomniejsz (duży podgląd)': 'Збільшити / зменшити (великий перегляд)',
    # widgets.py:710  |  (("0", "W"), N_("Cała strona / dopasuj do szerokości (duży podgląd)")),
    'Cała strona / dopasuj do szerokości (duży podgląd)': 'Уся сторінка / за шириною (великий перегляд)',
    # widgets.py:711  |  (("Esc",), N_("Zamknij duży podgląd")),
    'Zamknij duży podgląd': 'Закрити великий перегляд',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Ctrl + kółko myszy': 'Ctrl + коліщатко миші',
    # widgets.py:712  |  (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    'Powiększenie podglądu albo rozmiar miniatur': 'Масштаб перегляду або розмір мініатюр',
    # widgets.py:782  |  ok = QPushButton(tr("Zamknij"))
    'Zamknij': 'Закрити',
    # aktualizacje
    "Ustawienia": "Налаштування",
    "Aktualizację zainstalujesz po zakończeniu bieżącej operacji.": "Оновлення можна буде встановити після завершення поточної операції.",
    "Nowa wersja {version}": "Нова версія {version}",
    "Pobieranie wersji {version}": "Завантаження версії {version}",
    "Sprawdzanie pobranego pliku…": "Перевірка завантаженого файлу…",
    "Wersja {version} jest gotowa do instalacji": "Версія {version} готова до встановлення",
    "Wersja {version} zainstaluje się przy następnym uruchomieniu": "Версію {version} буде встановлено під час наступного запуску",
    "Nie udało się pobrać aktualizacji": "Не вдалося завантажити оновлення",
    "Pobrany plik jest nieprawidłowy – został usunięty": "Завантажений файл недійсний – його видалено",
    "Nie udało się zapisać aktualizacji na dysku": "Не вдалося зберегти оновлення на диск",
    "Uruchamianie instalatora…": "Запуск інсталятора…",
    "Instalacja nie została rozpoczęta": "Встановлення не розпочато",
    "Zamknij pozostałe okna SoM PDF i spróbuj ponownie": "Закрийте інші вікна SoM PDF і спробуйте ще раз",
    "{done} z {total} MB": "{done} із {total} МБ",
    "Przy każdym uruchomieniu": "Під час кожного запуску",
    "Raz dziennie": "Раз на день",
    "Raz w tygodniu": "Раз на тиждень",
    "Raz w miesiącu": "Раз на місяць",
    "Zainstaluj teraz": "Встановити зараз",
    "Przy następnym uruchomieniu": "Під час наступного запуску",
    "Pobierz": "Завантажити",
    "Spróbuj ponownie": "Спробувати ще раз",
    "Co nowego": "Що нового",
    "Sprawdzaj automatycznie, czy jest nowa wersja": "Автоматично перевіряти наявність нової версії",
    "Jak często:": "Як часто:",
    "Sprawdź teraz": "Перевірити зараз",
    "Program łączy się z GitHub tylko po numer wersji i plik aktualizacji. Twoje pliki i dane nie są wysyłane.": "Програма з’єднується з GitHub лише заради номера версії та файлу оновлення. Ваші файли й дані не надсилаються.",
    "Wersja przenośna tylko powiadamia o nowej wersji – pobierzesz ją ze strony programu.": "Портативна версія лише повідомляє про нову версію – її можна завантажити зі сторінки програми.",
    "Wolne oprogramowanie na licencji {name}": "Вільне програмне забезпечення за ліцензією {name}",
    "Sprawdzanie…": "Перевірка…",
    "Masz najnowszą wersję": "У вас найновіша версія",
    "Brak połączenia z Internetem": "Немає з’єднання з Інтернетом",
    "Nie udało się sprawdzić – spróbuj później": "Не вдалося перевірити – спробуйте пізніше",
    "Aktualizacje działają w podpisanej wersji programu": "Оновлення працюють у підписаній версії програми",
    "Aktualizacje": "Оновлення",
    "O programie": "Про програму",
    "Kod źródłowy": "Вихідний код",
    "Licencje składników": "Ліцензії компонентів",
    "Kontakt": "Контакти",
    "Ostatnie sprawdzenie: {when}": "Остання перевірка: {when}",
    "Zaktualizowano do wersji {version}": "Оновлено до версії {version}",
    "Nie udało się zainstalować aktualizacji": "Не вдалося встановити оновлення",
    'Szukaj języka…': 'Пошук мови…',
    'Proponowane': 'Запропоновані',
    'Wszystkie języki': 'Усі мови',
    'Nie ma takiego języka.': 'Такої мови немає.',
    'Uwagi do plików pokażą się po wskazaniu pliku na liście.': 'Примітки до файлів з’являться після наведення на файл у списку.',
    'Zapisany plik nie deklaruje już zgodności z {formats}.': 'Збережений файл більше не заявляє про відповідність {formats}.',
    '„{name}”: ta odmiana formatu nie jest obsługiwana.': '«{name}»: цей різновид формату не підтримується.',
    '„{name}”: plik jest zbyt duży, żeby zamienić go na PDF.': '«{name}»: файл завеликий, щоб перетворити його на PDF.',
    '„{name}”: zamiana na PDF trwała zbyt długo i została przerwana.': '«{name}»: перетворення на PDF тривало надто довго, його перервано.',
    'Obraz 16-bitowy zapisano z 8 bitami na kolor.': '16-бітне зображення збережено з 8 бітами на колір.',
    'Dodano tylko pierwszą klatkę animacji.': 'Додано лише перший кадр анімації.',
    'Obraz HDR – kolory mogą wyglądać inaczej.': 'Зображення HDR – кольори можуть виглядати інакше.',
    'Pominięto elementy wczytywane z innych plików.': 'Пропущено елементи, що завантажуються з інших файлів.',
    'Pominięto część efektów, których program nie obsługuje.': 'Пропущено частину ефектів, які програма не підтримує.',
    'Część czcionek zastąpiono podobnymi.': 'Частину шрифтів замінено подібними.',
    'Plik zapisano bez podglądu złożonych warstw – strona może być pusta.': 'Файл збережено без зведеного зображення шарів – сторінка може бути порожньою.',
    'Plik deklaruje zgodność z {formats}.': 'Файл заявляє про відповідність {formats}.',
    'Plik zawiera podpis cyfrowy.': 'Файл містить цифровий підпис.',
    # main_window.py
    'Drukuj (Ctrl+P)': 'Друкувати (Ctrl+P)',
    'Udostępnij – kliknij albo przeciągnij, aby upuścić plik w innym programie': 'Поділитися – клацніть або перетягніть, щоб відпустити файл в іншій програмі',
    'Drukuj…': 'Друкувати…',
    'Drukuj ten plik…': 'Друкувати цей файл…',
    'Drukuj zaznaczone…': 'Друкувати виділені…',
    # outputs.py
    'Zapisz wydruk jako': 'Зберегти друк як',
    'Drukowanie…': 'Друкування…',
    'Kopiuj plik': 'Копіювати файл',
    'Otwórz w innym programie…': 'Відкрити в іншій програмі…',
    'Przygotowywanie pliku…': 'Підготовка файлу…',
    'Program pocztowy nie przyjął załącznika. Plik jest w schowku – wklej go (Ctrl+V) do wiadomości.': 'Поштова програма не прийняла вкладення. Файл у буфері обміну – вставте його (Ctrl+V) у лист.',
    'Właściciel pliku „{name}” nie pozwala go drukować. Aby wydrukować, podaj hasło właściciela.\n\nHasło:': 'Власник файлу «{name}» не дозволяє його друкувати. Щоб надрукувати файл, введіть пароль власника.\n\nПароль:',
    'Udostępnij w Windows…': 'Поділитися через Windows…',
    'Wyślij e-mailem…': 'Надіслати електронною поштою…',
    'Plik jest w schowku – wklej go (Ctrl+V) w wiadomości lub folderze.': 'Файл у буфері обміну – вставте його (Ctrl+V) у лист або папку.',
    'Otwieranie wiadomości w programie „{name}”…': 'Відкриття листа в програмі «{name}»…',
    'To nie jest hasło właściciela pliku „{name}”.\n\nHasło:': 'Це не пароль власника файлу «{name}».\n\nПароль:',
    'Drukowanie zablokowane': 'Друк заборонено',
    'Wyślij e-mailem ({name})…': 'Надіслати електронною поштою ({name})…',
    'Nie udało się otworzyć listy programów.': 'Не вдалося відкрити список програм.',
    'Nie udało się otworzyć okna udostępniania.': 'Не вдалося відкрити вікно «Поділитися».',
    # print_dialog.py
    'Drukuj': 'Друкувати',
    'Szukanie drukarek…': 'Пошук принтерів…',
    'Drukarka:': 'Принтер:',
    'Inne opcje drukarki…': 'Інші параметри принтера…',
    'Układaj kompletami': 'Розібрати по копіях',
    'Kopie:': 'Копії:',
    'Papier:': 'Папір:',
    'Orientacja:': 'Орієнтація:',
    'Rozmiar:': 'Розмір:',
    'Strony kartki:': 'Сторони аркуша:',
    'Kolor:': 'Колір:',
    'Jakość:': 'Якість:',
    'Odczytywanie ustawień drukarki…': 'Зчитування параметрів принтера…',
    'Ta drukarka tworzy plik z obrazami stron. Aby zachować tekst, użyj „{button}”.': 'Цей принтер створює файл із зображеннями сторінок. Щоб зберегти текст, скористайтеся «{button}».',
    'Drukarka „{name}” zgłosiła błąd w trakcie drukowania.': 'Принтер «{name}» повідомив про помилку під час друку.',
    'Wszystkie ({n})': 'Усі ({n})',
    'Zaznaczone ({n})': 'Виділені ({n})',
    'Bieżąca (nr {n})': 'Поточна (№ {n})',
    'Numery:': 'Номери:',
    'Układ': 'Макет',
    'Brak drukarek. Dodaj drukarkę w ustawieniach Windows.': 'Немає принтерів. Додайте принтер у налаштуваннях Windows.',
    'Własny ({w} × {h} mm)': 'Інший ({w} × {h} мм)',
    'Nie udało się odczytać listy drukarek.': 'Не вдалося прочитати список принтерів.',
    'Automatycznie': 'Автоматично',
    'Pionowo': 'Книжкова',
    'Poziomo': 'Альбомна',
    'Zmniejsz zbyt duże strony': 'Зменшити завеликі сторінки',
    'Dopasuj do papieru': 'За розміром паперу',
    'Rozmiar rzeczywisty (100%)': 'Фактичний розмір (100%)',
    'Jednostronnie': 'Односторонній друк',
    'Dwustronnie, dłuższa krawędź': 'Двосторонній, довгий край',
    'Dwustronnie, krótsza krawędź': 'Двосторонній, короткий край',
    'Kolorowo': 'Кольоровий друк',
    'Odcienie szarości': 'Відтінки сірого',
    'Wysoka (600 dpi)': 'Висока (600 dpi)',
    'Standardowa (300 dpi)': 'Стандартна (300 dpi)',
    '{name} (domyślna)': '{name} (за замовчуванням)',
    'Drukarka „{name}” jest niedostępna.': 'Принтер «{name}» недоступний.',
    'Drukarka „{name}” nie przyjęła wydruku.': 'Принтер «{name}» не прийняв завдання друку.',
    'Nie udało się przygotować stron do druku.': 'Не вдалося підготувати сторінки до друку.',
    'Drukowanie zakończyło się nieoczekiwanie. Sprawdź drukarkę i spróbuj ponownie.': 'Друк несподівано перервався. Перевірте принтер і спробуйте ще раз.',
    # widgets.py
    'Drukuj nowy dokument': 'Друкувати новий документ',
    # main_window.py
    'Edytuj stronę (Ctrl+E)': 'Редагувати сторінку (Ctrl+E)',
    'Edytuj stronę': 'Редагувати сторінку',
    'Edytuj stronę…': 'Редагувати сторінку…',
    # models.py
    'zmieniona': 'змінена',
    # props.py
    'Tekst': 'Текст',
    'Obraz': 'Зображення',
    'Prostokąt': 'Прямокутник',
    'Elipsa': 'Еліпс',
    'Linia': 'Лінія',
    'Strzałka': 'Стрілка',
    'Rysunek odręczny': 'Малюнок від руки',
    'Znak wodny': 'Водяний знак',
    'Podpis': 'Підпис',
    'Ciągła': 'Суцільна',
    'Kreskowana': 'Штрихова',
    'Kropkowana': 'Пунктирна',
    'Kolor': 'Колір',
    'Podaj hasło właściciela…': 'Ввести пароль власника…',
    'Pogrubienie': 'Жирний',
    'Kursywa': 'Курсив',
    'Podkreślenie': 'Підкреслення',
    'Wypełnienie': 'Заливка',
    'Obrót (°)': 'Поворот (°)',
    ('kolor', 'Brak'): 'Немає',
    'Czcionka': 'Шрифт',
    'Rozmiar (pt)': 'Розмір (pt)',
    'Odstęp wierszy': 'Міжрядковий інтервал',
    'Kolor linii': 'Колір лінії',
    'Grubość (pt)': 'Товщина (pt)',
    'Rodzaj linii': 'Тип лінії',
    'Krycie': 'Непрозорість',
    'Przenieś na wierzch': 'На передній план',
    'Przenieś na spód': 'На задній план',
    'Usuń (Del)': 'Видалити (Del)',
    'Do lewej': 'За лівим краєм',
    'Do środka': 'По центру',
    'Do prawej': 'За правим краєм',
    'Wyjustuj': 'За шириною',
    'Właściwości': 'Властивості',
    'Wybierz narzędzie na górze albo kliknij obiekt dopisany do strony.\n\nDwuklik na tekście – zmiana wpisu.': 'Виберіть інструмент угорі або клацніть об’єкт, доданий на сторінку.\n\nПодвійне клацання тексту – зміна напису.',
    'Inny kolor…': 'Інший колір…',
    'Zaznaczone obiekty: {n}': 'Виділені об’єкти: {n}',
    'Narysuj kształt na stronie (Shift – równe boki albo kąty co 15°).': 'Намалюйте фігуру на сторінці (Shift – рівні сторони або кути з кроком 15°).',
    'Kliknij na stronie, gdzie ma być tekst, albo narysuj pole o stałej szerokości.': 'Клацніть на сторінці там, де має бути текст, або намалюйте поле сталої ширини.',
    'Rysuj po stronie z wciśniętym przyciskiem myszy.': 'Малюйте на сторінці, утримуючи кнопку миші.',
    # signature.py
    'Nowy podpis': 'Новий підпис',
    'Zapamiętaj ten podpis na tym komputerze': 'Запам’ятати цей підпис на цьому комп’ютері',
    'To obraz podpisu, a nie podpis elektroniczny z certyfikatem.': 'Це зображення підпису, а не електронний підпис із сертифікатом.',
    'Wstaw': 'Вставити',
    'Grubość kreski': 'Товщина штриха',
    'Cofnij kreskę': 'Скасувати штрих',
    'Wyczyść': 'Очистити',
    'Imię i nazwisko': 'Ім’я та прізвище',
    'Wybierz obraz…': 'Вибрати зображення…',
    'Usuń jasne tło': 'Видалити світле тло',
    'Ile tła usunąć': 'Скільки тла видалити',
    'Wstaw podpis': 'Вставити підпис',
    'Usuń zapamiętany podpis': 'Видалити збережений підпис',
    'Narysuj': 'Намалювати',
    'Wpisz': 'Ввести',
    'Z obrazka': 'Із зображення',
    # watermark.py
    'KOPIA': 'КОПІЯ',
    'WZÓR': 'ЗРАЗОК',
    'POUFNE': 'КОНФІДЕНЦІЙНО',
    'PROJEKT': 'ЧЕРНЕТКА',
    'DO AKCEPTACJI': 'НА ЗАТВЕРДЖЕННЯ',
    'Wielkość': 'Розмір',
    'Nad treścią': 'Над вмістом',
    'Pod treścią': 'Під вмістом',
    'Tylko ta strona': 'Лише ця сторінка',
    'np. 1-3, 7': 'напр. 1-3, 7',
    'Usuń znak wodny': 'Видалити водяний знак',
    'Może to być plik graficzny albo pierwsza strona pliku PDF.': 'Це може бути файл зображення або перша сторінка файлу PDF.',
    'Kąt (°)': 'Кут (°)',
    'Położenie': 'Розташування',
    'Twórca czcionki „{name}” nie pozwala dołączać jej do plików PDF. Wybierz inną.': 'Автор шрифту «{name}» не дозволяє вбудовувати його у файли PDF. Виберіть інший.',
    'Pominięte strony, których nie można zmieniać: {pages}': 'Пропущено сторінки, які не можна змінювати: {pages}',
    # window.py
    'Właściciel pliku „{name}” nie pozwala go zmieniać. Aby zmieniać strony, podaj hasło właściciela.\n\nHasło:': 'Власник файлу «{name}» не дозволяє його змінювати. Щоб змінювати сторінки, введіть пароль власника.\n\nПароль:',
    'Edycja strony': 'Редагування сторінки',
    'Figura': 'Фігура',
    'Prostokąt, elipsa, linia, strzałka, rysunek odręczny': 'Прямокутник, еліпс, лінія, стрілка, малюнок від руки',
    'Gotowe': 'Готово',
    'Wstaw obraz': 'Вставити зображення',
    'Wytnij': 'Вирізати',
    'Kopiuj': 'Копіювати',
    'Wklej': 'Вставити',
    'Zmiany zablokowane': 'Змінення заборонено',
    'Zmień znak wodny…': 'Змінити водяний знак…',
    'Nie udało się zmienić strony {n}.\n\n{error}': 'Не вдалося змінити сторінку {n}.\n\n{error}',
    'Odrzucić zmiany wprowadzone w tym oknie?': 'Відхилити зміни, внесені в цьому вікні?',
    'Odrzuć': 'Відхилити',
    'Wróć do edycji': 'Повернутися до редагування',
    'Tej strony nie da się zmieniać.': 'Цю сторінку не можна змінити.',
    'Właściciel pliku „{name}” nie pozwala go zmieniać.': 'Власник файлу «{name}» не дозволяє його змінювати.',
    'Nie udało się wstawić pliku „{name}”.': 'Не вдалося вставити файл «{name}».',
    'Zmień tekst': 'Змінити текст',
    'Wprowadzanie zmian…': 'Внесення змін…',
    'Zaznacz': 'Виділити',
    'Zaznaczanie i przesuwanie (Esc)': 'Виділення та переміщення (Esc)',
    'Dopisz tekst': 'Додати текст',
    'Wstaw obraz albo stronę innego pliku': 'Вставити зображення або сторінку іншого файлу',
    'Znak wodny na wybranych stronach': 'Водяний знак на вибраних сторінках',
    'Nowy podpis…': 'Новий підпис…',
    # props.py
    'Kształt': 'Фігура',
    'Gradient': 'Градієнт',
    'Grupa': 'Група',
    'Zamień obraz…': 'Замінити зображення…',
    'Przytnij': 'Обітнути',
    'Edytuj węzły': 'Редагувати вузли',
    'Otwórz grupę': 'Відкрити групу',
    'Przywróć oryginał': 'Відновити оригінал',
    'Przesuwaj węzły. Dwuklik na linii dodaje węzeł, Del usuwa zaznaczony, Esc kończy.': 'Переміщуйте вузли. Подвійне клацання лінії додає вузол, Del видаляє виділений, Esc завершує.',
    'Przesuń krawędzie ramki. Esc kończy. Odcięta część zostaje w pliku.': 'Перемістіть краї рамки. Esc завершує. Обітнута частина залишається у файлі.',
    # window.py
    'Zmienione strony: {n}': 'Змінені сторінки: {n}',
    'Treści tej strony nie da się zmieniać.': 'Вміст цієї сторінки не можна змінити.',
    'Tego obiektu nie da się tak zmienić.': 'Цей об’єкт не можна змінити таким чином.',
    'Odczytywanie strony…': 'Зчитування сторінки…',
    'Usuń ze wszystkich stron': 'Видалити з усіх сторінок',
    'Treść': 'Вміст',
    'Zmień tak samo na wszystkich stronach': 'Змінити так само на всіх сторінках',
    # props.py
    'Znaki, których nie ma w czcionkach tej strony: {chars}. Zapisuje je czcionka {font}.': 'Символи, яких немає в шрифтах цієї сторінки: {chars}. Вони записуються шрифтом {font}.',
    'Znaki, których nie da się zapisać: {chars}': 'Символи, які не можна записати: {chars}',
    'Kliknij tekst, obraz, kształt albo grupę na stronie – można je przesuwać, zmieniać i usuwać.\n\nDwuklik – zmiana wpisu, węzły kształtu, przycinanie obrazu, wnętrze grupy.': 'Клацніть текст, зображення, фігуру або групу на сторінці – їх можна переміщувати, змінювати й видаляти.\n\nПодвійне клацання – зміна слів, вузли фігури, обтинання зображення, вміст групи.',
    # window.py
    'W tym wierszu nie da się zmienić wpisu. Można go przesunąć, usunąć albo zmienić jego wygląd.': 'Слова в цьому рядку не можна змінити. Рядок можна перемістити, видалити або змінити його вигляд.',
    'Zmieniaj tekst, obrazy i rysunki, które są już na stronie': 'Змінити текст, зображення й малюнки, які вже є на сторінці',
    # main_window.py
    'Zapisz i podpisz cyfrowo': 'Зберегти й підписати цифровим підписом',
    '{stem}_podpisany.pdf': '{stem}_підписаний.pdf',
    'Wcześniejszy podpis cyfrowy nie przeszedł do zapisanego pliku.': 'Попередній цифровий підпис не перенесено до збереженого файлу.',
    'Zapisz i podpisz': 'Зберегти й підписати',
    'Zapisano i podpisano „{name}”': 'Збережено й підписано: «{name}»',
    'Zapisywanie i podpisywanie…': 'Збереження та підписання…',
    # note_props.py
    'Zakreślenie': 'Виділення',
    'Przekreślenie': 'Закреслення',
    'Notatka': 'Нотатка',
    'Pole tekstowe': 'Текстове поле',
    'Pole wyboru': 'Прапорець',
    'Lista': 'Список',
    'Przycisk': 'Кнопка',
    'Pole podpisu cyfrowego': 'Поле цифрового підпису',
    'Zakreśl': 'Виділити',
    'Podkreśl': 'Підкреслити',
    'Przekreśl': 'Закреслити',
    'Strona': 'Сторінка',
    'może być pusty': 'можна не вказувати',
    'Autor': 'Автор',
    'Wyczyść pole': 'Очистити поле',
    'Ten odnośnik wykonuje inną czynność (np. otwiera plik). Można go usunąć albo zmienić jego cel.': 'Це посилання виконує іншу дію (напр. відкриває файл). Його можна видалити або змінити його ціль.',
    'Podpis cyfrowy wstawia „Zapisz i podpisz…” w oknie programu.': 'Цифровий підпис вставляє команда «Зберегти й підписати…» у вікні програми.',
    'Prowadzi do': 'Веде на',
    'adres@przyklad.pl': 'adresa@example.ua',
    'Adres WWW': 'Вебадреса',
    'E-mail': 'Ел. пошта',
    'Strony, do której prowadzi ten odnośnik, nie ma w nowym dokumencie – nie zostanie zapisany.': 'Сторінки, на яку веде це посилання, немає в новому документі – посилання не буде збережено.',
    'Przycisków formularza program nie uruchamia.': 'Програма не виконує дії кнопок форми.',
    'To nie jest poprawny adres.': 'Це неправильна адреса.',
    'To pole jest tylko do odczytu.': 'Це поле лише для читання.',
    'Tego pola nie da się tu wypełnić.': 'Це поле не можна заповнити тут.',
    'Najwięcej znaków: {n}': 'Найбільше символів: {n}',
    'Ten komentarz jest zablokowany przed zmianami.': 'Цей коментар заблоковано від змін.',
    'Ten komentarz można tylko usunąć.': 'Цей коментар можна лише видалити.',
    # window.py
    'Odnośnik': 'Посилання',
    'Odnośniki na stronie': 'Посилання на сторінці',
    'Komentarz': 'Коментар',
    'Zakreślenia i notatki': 'Виділення та нотатки',
    'Formularz': 'Форма',
    'Wypełnij pola formularza': 'Заповнити поля форми',
    'Narysuj ramkę w miejscu, które ma prowadzić do strony WWW, adresu e-mail albo innej strony.\n\nRamki pokazują odnośniki, które już tu są.': 'Намалюйте рамку на місці, яке має вести на вебсторінку, адресу електронної пошти або іншу сторінку.\n\nРамки показують посилання, які тут уже є.',
    'Podaj, dokąd prowadzi odnośnik – bez tego ramka zniknie.': 'Укажіть, куди веде посилання, – без цього рамка зникне.',
    'Na tej stronie nie ma pól do wypełnienia.': 'На цій сторінці немає полів для заповнення.',
    'Kliknij miejsce na stronie.': 'Клацніть місце на сторінці.',
    'Przeciągnij po tekście strony albo kliknij dwukrotnie słowo.': 'Проведіть по тексту сторінки або двічі клацніть слово.',
    'Kliknij pole i wpisz tekst albo wybierz. Tab – następne pole, spacja – zaznacz.': 'Клацніть поле та введіть текст або виберіть значення. Tab – наступне поле, Пропуск – установити прапорець.',
    'Ten formularz wylicza część pól skryptem. Program skryptów nie uruchamia – sprawdź te pola.': 'Ця форма обчислює частину полів скриптом. Програма не виконує скрипти – перевірте ці поля.',
    # dialog.py
    'Nie ma dostępu do klucza prywatnego tego certyfikatu. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i spróbuj ponownie.': 'Немає доступу до закритого ключа цього сертифіката. Вставте картку або ввійдіть у програму постачальника сертифіката й спробуйте ще раз.',
    'Kod PIN jest błędny albo karta jest zablokowana.': 'PIN-код неправильний або картку заблоковано.',
    'Tego certyfikatu nie ma już w Windows. Odśwież listę i wybierz go ponownie.': 'Цього сертифіката вже немає у Windows. Оновіть список і виберіть його знову.',
    'Kontrola gotowego podpisu nie powiodła się – plik nie został zapisany.': 'Перевірка готового підпису не вдалася – файл не збережено.',
    'Nie udało się pobrać znacznika czasu – plik nie został zapisany. Sprawdź adres serwera i połączenie z internetem albo podpisz bez znacznika czasu.': 'Не вдалося отримати позначку часу – файл не збережено. Перевірте адресу сервера та з’єднання з Інтернетом або підпишіть без позначки часу.',
    'Tego pliku PDF nie da się podpisać.': 'Цей файл PDF не можна підписати.',
    'Autor zamknął ten plik podpisem, który nie pozwala dodać tu kolejnego.': 'Автор закрив цей файл підписом, який не дозволяє додати тут ще один.',
    'W zapisanym pliku nie ma wybranego pola podpisu.': 'У збереженому файлі немає вибраного поля підпису.',
    'Windows nie złożył podpisu (kod {code}).': 'Windows не створила підпис (код {code}).',
    '{issuer} · ważny do {date}': '{issuer} · дійсний до {date}',
    'Podpis pokazuje, kto podpisał plik i czy ktoś go potem zmienił.': 'Підпис показує, хто підписав файл і чи хтось потім його змінив.',
    'Certyfikat': 'Сертифікат',
    'Odśwież': 'Оновити',
    'Nie ma tu żadnego certyfikatu z kluczem prywatnym. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu i kliknij „{button}”.': 'Тут немає сертифікатів із закритим ключем. Вставте картку або ввійдіть у програму постачальника сертифіката й клацніть «{button}».',
    'np. Zatwierdzam treść': 'напр. Затверджую зміст',
    'Dodaj znacznik czasu z serwera': 'Додати позначку часу із сервера',
    'Adres serwera': 'Адреса сервера',
    'Adres serwera podaje dostawca certyfikatu. Wychodzi do niego tylko skrót podpisu, bez dokumentu.': 'Адресу сервера надає постачальник сертифіката. На сервер надсилається лише геш підпису, без документа.',
    'Zapisz i podpisz…': 'Зберегти й підписати…',
    'Stracił ważność {date} · {issuer}': 'Термін дії закінчився {date} · {issuer}',
    'Ważny dopiero od {date} · {issuer}': 'Дійсний лише з {date} · {issuer}',
    'Nie służy do podpisywania dokumentów · {issuer}': 'Не призначений для підписання документів · {issuer}',
    'Podpisano cyfrowo': 'Підписано цифровим підписом',
    'W polu „{name}” na stronie {page}': 'У полі «{name}» на сторінці {page}',
    'Prawy dolny róg': 'Правий нижній кут',
    'Lewy dolny róg': 'Лівий нижній кут',
    'Prawy górny róg': 'Правий верхній кут',
    'Lewy górny róg': 'Лівий верхній кут',
    'Widoczny znak': 'Видима позначка',
    'Powód (opcjonalnie)': 'Причина (необов’язково)',
    'Bez znaku': 'Без позначки',
    'Na pierwszej stronie': 'На першій сторінці',
    'Na ostatniej stronie': 'На останній сторінці',
    # update_ui.py
    'Adres skopiowany': 'Адресу скопійовано',
    'Nie udało się otworzyć programu „{name}”.': 'Не вдалося відкрити програму «{name}».',
    'Nie znaleziono programu pocztowego': 'Поштову програму не знайдено',
    'Kopiuj adres e-mail': 'Копіювати адресу електронної пошти',
    # props.py
    'Zmieniaj cały akapit': 'Змінювати весь абзац',
    'Tekst zawija się i przechodzi do następnych wierszy akapitu': 'Текст переноситься й продовжується на наступних рядках абзацу',
}

PLURALS: dict = {
    # main_window.py:1099  |  pl: Dodaj {n} plik / Dodaj {n} pliki / Dodaj {n} plików  |  form: 3
    'Dodaj {n} plik': ('Додати {n} файл', 'Додати {n} файли', 'Додати {n} файлів'),
    # main_window.py:1114, main_window.py:1539, widgets.py:412  |  pl: {n} strona / {n} strony / {n} stron  |  form: 3
    '{n} strona': ('{n} сторінка', '{n} сторінки', '{n} сторінок'),
    # main_window.py:1116  |  pl: Dodano {n} plik ({pages}) / Dodano {n} pliki ({pages}) / Dodano {n} plików ({pages})  |  form: 3
    'Dodano {n} plik ({pages})': ('Додано {n} файл ({pages})', 'Додано {n} файли ({pages})', 'Додано {n} файлів ({pages})'),
    # main_window.py:1119  |  pl: Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} pliki ({pages}) – wybierz strony w panelu „{panel}” / Dodano {n} plików ({pages}) – wybierz strony w panelu „{panel}”  |  form: 3
    'Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}”': ('Додано {n} файл ({pages}) – виберіть сторінки на панелі «{panel}»', 'Додано {n} файли ({pages}) – виберіть сторінки на панелі «{panel}»', 'Додано {n} файлів ({pages}) – виберіть сторінки на панелі «{panel}»'),
    # main_window.py:1126  |  pl: Dodano {n} stronę / Dodano {n} strony / Dodano {n} stron  |  form: 3
    'Dodano {n} stronę': ('Додано {n} сторінку', 'Додано {n} сторінки', 'Додано {n} сторінок'),
    # main_window.py:1292  |  pl: Usunięto „{name}” i {n} stronę z dokumentu / Usunięto „{name}” i {n} strony z dokumentu / Usunięto „{name}” i {n} stron z dokumentu  |  form: 3
    'Usunięto „{name}” i {n} stronę z dokumentu': ('Вилучено «{name}» і {n} сторінку з документа', 'Вилучено «{name}» і {n} сторінки з документа', 'Вилучено «{name}» і {n} сторінок із документа'),
    # main_window.py:1309  |  pl: Dodano {n} stronę z „{name}” / Dodano {n} strony z „{name}” / Dodano {n} stron z „{name}”  |  form: 3
    'Dodano {n} stronę z „{name}”': ('Додано {n} сторінку з «{name}»', 'Додано {n} сторінки з «{name}»', 'Додано {n} сторінок із «{name}»'),
    # main_window.py:1329, main_window.py:1401  |  pl: Dodaj {n} stronę / Dodaj {n} strony / Dodaj {n} stron  |  form: 3
    'Dodaj {n} stronę': ('Додати {n} сторінку', 'Додати {n} сторінки', 'Додати {n} сторінок'),
    # main_window.py: nazwa kroku w historii cofania („Cofnij: …”)
    ('krok cofania', 'Dodaj {n} stronę'): ('Додати {n} сторінку', 'Додати {n} сторінки', 'Додати {n} сторінок'),
    # main_window.py:1403  |  pl: Dodano {n} stronę do dokumentu / Dodano {n} strony do dokumentu / Dodano {n} stron do dokumentu  |  form: 3
    'Dodano {n} stronę do dokumentu': ('Додано {n} сторінку до документа', 'Додано {n} сторінки до документа', 'Додано {n} сторінок до документа'),
    # main_window.py:1447  |  pl: Usuń {n} stronę / Usuń {n} strony / Usuń {n} stron  |  form: 3
    'Usuń {n} stronę': ('Видалити {n} сторінку', 'Видалити {n} сторінки', 'Видалити {n} сторінок'),
    # main_window.py:1449  |  pl: Usunięto {n} stronę / Usunięto {n} strony / Usunięto {n} stron  |  form: 3
    'Usunięto {n} stronę': ('Видалено {n} сторінку', 'Видалено {n} сторінки', 'Видалено {n} сторінок'),
    # main_window.py:1542  |  pl: ✂ {n} część / ✂ {n} części / ✂ {n} części  |  form: 3
    '✂ {n} część': ('✂ {n} частина', '✂ {n} частини', '✂ {n} частин'),
    # main_window.py:1545  |  pl: Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”) / Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”)  |  form: 3
    'Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”)': ('Розрізів: {cuts} – документ можна зберегти в {n} частині ({split} → «{mode}»)', 'Розрізів: {cuts} – документ можна зберегти в {n} частинах ({split} → «{mode}»)', 'Розрізів: {cuts} – документ можна зберегти в {n} частинах ({split} → «{mode}»)'),
    # main_window.py:1587, main_window.py:1599  |  pl: zaznaczono {n} / zaznaczono {n} / zaznaczono {n}  |  form: 3
    'zaznaczono {n}': ('виділено {n}', 'виділено {n}', 'виділено {n}'),
    # main_window.py:1596, split_dialog.py:323  |  pl: {n} plik / {n} pliki / {n} plików  |  form: 3
    '{n} plik': ('{n} файл', '{n} файли', '{n} файлів'),
    # main_window.py:1597  |  pl: {n} strona w dokumencie / {n} strony w dokumencie / {n} stron w dokumencie  |  form: 3
    '{n} strona w dokumencie': ('{n} сторінка в документі', '{n} сторінки в документі', '{n} сторінок у документі'),
    # main_window.py:1814  |  pl: Zapisano „{name}” · {n} strona / Zapisano „{name}” · {n} strony / Zapisano „{name}” · {n} stron  |  form: 3
    'Zapisano „{name}” · {n} strona': ('Збережено «{name}» · {n} сторінка', 'Збережено «{name}» · {n} сторінки', 'Збережено «{name}» · {n} сторінок'),
    # main_window.py:1864  |  pl: … i {n} inny / … i {n} inne / … i {n} innych  |  form: 3
    '… i {n} inny': ('… і ще {n} файл', '… і ще {n} файли', '… і ще {n} файлів'),
    # main_window.py:1865  |  pl: W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go? / W folderze istnieją już {n} pliki o tych nazwach:\n\n{names}\n\nZastąpić je? / W folderze istnieje już {n} plików o tych nazwach:\n\n{names}\n\nZastąpić je?  |  form: 3
    'W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go?': ('У папці вже є {n} файл із таким самим ім’ям:\n\n{names}\n\nЗамінити?', 'У папці вже є {n} файли з такими самими іменами:\n\n{names}\n\nЗамінити їх?', 'У папці вже є {n} файлів із такими самими іменами:\n\n{names}\n\nЗамінити їх?'),
    # main_window.py:1886  |  pl: Zapisano {n} plik w „{folder}” / Zapisano {n} pliki w „{folder}” / Zapisano {n} plików w „{folder}”  |  form: 3
    'Zapisano {n} plik w „{folder}”': ('Збережено {n} файл у папці «{folder}»', 'Збережено {n} файли в папці «{folder}»', 'Збережено {n} файлів у папці «{folder}»'),
    # main_window.py:1890  |  pl: Podzielono na {n} plik: {folder} / Podzielono na {n} pliki: {folder} / Podzielono na {n} plików: {folder}  |  form: 3
    'Podzielono na {n} plik: {folder}': ('Розділено на {n} файл: {folder}', 'Розділено на {n} файли: {folder}', 'Розділено на {n} файлів: {folder}'),
    # split_dialog.py:85  |  pl: Nowy dokument  ({n} strona) / Nowy dokument  ({n} strony) / Nowy dokument  ({n} stron)  |  form: 3
    'Nowy dokument  ({n} strona)': ('Новий документ  ({n} сторінка)', 'Новий документ  ({n} сторінки)', 'Новий документ  ({n} сторінок)'),
    # split_dialog.py:88  |  pl: {name}  ({n} strona) / {name}  ({n} strony) / {name}  ({n} stron)  |  form: 3
    '{name}  ({n} strona)': ('{name}  ({n} сторінка)', '{name}  ({n} сторінки)', '{name}  ({n} сторінок)'),
    # split_dialog.py:268  |  pl:  str. /  str. /  str.  |  form: 3
    ('przyrostek liczby', ' str.'): (' стор.', ' стор.', ' стор.'),
    # split_dialog.py:269  |  pl:  część /  części /  części  |  form: 3
    ('przyrostek liczby', ' część'): (' частина', ' частини', ' частин'),
    # split_dialog.py:322  |  pl: {n} cięcie / {n} cięcia / {n} cięć  |  form: 3
    '{n} cięcie': ('{n} розріз', '{n} розрізи', '{n} розрізів'),
    # split_dialog.py:328  |  pl: {n} strona → jeden plik / {n} strony → jeden plik / {n} stron → jeden plik  |  form: 3
    '{n} strona → jeden plik': ('{n} сторінка → один файл', '{n} сторінки → один файл', '{n} сторінок → один файл'),
    # split_dialog.py:368  |  pl: Nie da się podzielić {n} strony na {parts} części. / Nie da się podzielić {n} stron na {parts} części. / Nie da się podzielić {n} stron na {parts} części.  |  form: 3
    'Nie da się podzielić {n} strony na {parts} części.': ('Не можна розділити: частин ({parts}) більше, ніж сторінок ({n}).', 'Не можна розділити: частин ({parts}) більше, ніж сторінок ({n}).', 'Не можна розділити: частин ({parts}) більше, ніж сторінок ({n}).'),
    # split_dialog.py:420  |  pl: … i {n} więcej / … i {n} więcej / … i {n} więcej  |  form: 3
    ('lista plików', '… i {n} więcej'): ('… і ще {n}', '… і ще {n}', '… і ще {n}'),
    # split_dialog.py:423  |  pl: Powstanie {n} plik w folderze {folder} / Powstaną {n} pliki w folderze {folder} / Powstanie {n} plików w folderze {folder}  |  form: 3
    'Powstanie {n} plik w folderze {folder}': ('Буде створено {n} файл у папці {folder}', 'Буде створено {n} файли в папці {folder}', 'Буде створено {n} файлів у папці {folder}'),
    # widgets.py:288  |  pl: {done} z {n} strony / {done} z {n} stron / {done} z {n} stron  |  form: 3
    '{done} z {n} strony': ('{done} з {n} сторінки', '{done} з {n} сторінок', '{done} з {n} сторінок'),
    # outputs.py
    'Wysłano do drukarki „{name}” · {n} strona': ('Надіслано на принтер «{name}» · {n} сторінка', 'Надіслано на принтер «{name}» · {n} сторінки', 'Надіслано на принтер «{name}» · {n} сторінок'),
    # print_dialog.py
    '{n} kartka': ('{n} аркуш', '{n} аркуші', '{n} аркушів'),
    # main_window.py
    'Zmień {n} stronę': ('Змінити {n} сторінку', 'Змінити {n} сторінки', 'Змінити {n} сторінок'),


}
