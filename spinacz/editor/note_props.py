"""Panel odnośnika, komentarza albo pola formularza."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (QGridLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSpinBox, QToolButton, QVBoxLayout, QWidget)

from .. import icons
from ..edit import annots as A
from ..i18n import N_, keys, tr
from ..theme import Theme
from . import notes as nt
from .notes import COMMENT, FORM, HIGHLIGHT, LINK, STICKY, STRIKE, UNDERLINE, Note
from .props import ColorButton, label, segments

STYLES = ((HIGHLIGHT, "highlighter", N_("Zakreśl")), (UNDERLINE, "underline", N_("Podkreśl")),
          (STRIKE, "strikethrough", N_("Przekreśl")), (STICKY, "sticky-note", N_("Notatka")))
MARK_NAMES = {HIGHLIGHT: N_("Zakreślenie"), UNDERLINE: N_("Podkreślenie"), STRIKE: N_("Przekreślenie"), "Squiggly": N_("Podkreślenie"),
              STICKY: N_("Notatka")}
FIELD_NAMES = {A.TEXT: N_("Pole tekstowe"), A.CHECK: N_("Pole wyboru"), A.RADIO: N_("Pole wyboru"), A.CHOICE: N_("Lista"),
               A.PUSH: N_("Przycisk"), A.SIGN: N_("Pole podpisu cyfrowego")}
WEB, MAIL, PAGE = 0, 1, 2
TYPING = 500                                                # ms – po takiej przerwie wpis staje się zmianą


class NoteBox(QWidget):
    edited = Signal(int, object, str)                       # id, {pole: wartość}, klucz łączenia zmian
    styled = Signal(str, str)                               # co powstaje (HIGHLIGHT…), kolor ("" – bez zmiany)
    authored = Signal(str)
    removed = Signal()
    cleared = Signal()                                      # wyczyścić pole

    def __init__(self, theme: Theme, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self.note: "Note | None" = None
        self.count, self.position, self.target_of = 1, (lambda target: None), (lambda page: "")
        self._filling = False
        self._typed = QTimer(self)
        self._typed.setSingleShot(True)
        self._typed.setInterval(TYPING)
        self._typed.timeout.connect(self.commit)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(10)
        self._build_link()
        self._build_comment()
        self._build_field()
        self.btn_remove = QPushButton("  " + tr("Usuń"))
        self.btn_remove.setAccessibleName(tr("Usuń"))
        self.btn_remove.setToolTip(keys("Del"))
        self.btn_remove.setIcon(icons.icon("trash-2", theme))
        self.btn_remove.setAutoDefault(False)
        self.btn_remove.setObjectName("PartButton")
        self.btn_remove.setCursor(Qt.PointingHandCursor)
        self.btn_remove.clicked.connect(self.removed)
        self.lay.addWidget(self.btn_remove)

    def _group(self) -> "tuple[QWidget, QVBoxLayout]":
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.lay.addWidget(w)
        return w, v

    def _muted(self, layout) -> QLabel:
        lab = QLabel()
        lab.setObjectName("Muted")
        lab.setWordWrap(True)
        lab.setTextFormat(Qt.PlainText)
        layout.addWidget(lab)
        return lab

    # ------------------------------------------------------------- odnośnik
    def _build_link(self) -> None:
        self.link_box, v = self._group()
        v.addWidget(label(tr("Prowadzi do")))
        self.kinds, row = segments((("", tr("Adres WWW")), ("", tr("E-mail")), ("", tr("Strona"))))
        v.addLayout(row)
        self.kinds.idClicked.connect(self._kind_clicked)
        self.address = QLineEdit()
        self.address.setMaxLength(2000)
        self.address.setLayoutDirection(Qt.LeftToRight)
        self.address.textEdited.connect(lambda _t: self._typed.start())
        self.address.editingFinished.connect(self.commit)
        v.addWidget(self.address)
        self.page = QSpinBox()
        self.page.setMinimum(1)
        self.page.setAlignment(Qt.AlignHCenter)
        self.page.setKeyboardTracking(False)
        self.page.setAccessibleName(tr("Strona"))
        self.page.valueChanged.connect(lambda n: self._page_chosen(n))
        v.addWidget(self.page)
        self.link_note = self._muted(v)

    def _kind_clicked(self, kind: int) -> None:
        self._show_kind(kind)
        if kind == PAGE:
            self._page_chosen(self.page.value())
            self.page.setFocus()
        else:
            self.address.setFocus()
            self.commit()

    def _show_kind(self, kind: int) -> None:
        self.address.setVisible(kind != PAGE)
        self.page.setVisible(kind == PAGE)
        self.address.setPlaceholderText("https://" if kind == WEB else tr("adres@przyklad.pl"))
        self.address.setAccessibleName(tr("Adres WWW") if kind == WEB else tr("E-mail"))
        self.link_note.setVisible(bool(self.link_note.text()))

    def _page_chosen(self, n: int) -> None:
        if not self._filling and self.kinds.checkedId() == PAGE:
            self.link_note.setText("")
            self.link_note.hide()
            self._edit({"target": self.target_of(n)}, "page")

    def _address_target(self) -> "str | None":
        text = self.address.text()
        return nt.web_target(text) if self.kinds.checkedId() == WEB else nt.mail_target(text)

    # ------------------------------------------------------------- komentarz
    def _build_comment(self) -> None:
        self.style_box, v = self._group()
        grid = QGridLayout()
        grid.setSpacing(6)
        self.styles: "dict[str, QToolButton]" = {}
        for k, (style, icon, name) in enumerate(STYLES):
            b = QToolButton()
            b.setObjectName("EditTool")
            b.setIcon(icons.icon(icon, self.theme, size=20))
            b.setIconSize(QSize(20, 20))
            b.setText(tr(name))
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.TabFocus)
            b.setSizePolicy(b.sizePolicy().Policy.Expanding, b.sizePolicy().Policy.Fixed)
            b.clicked.connect(lambda _=False, s=style: self.styled.emit(s, ""))
            self.styles[style] = b
            grid.addWidget(b, k // 2, k % 2)
        v.addLayout(grid)
        self.comment_box, v = self._group()
        self.kind_name = QLabel()
        self.kind_name.setObjectName("PanelTitle")
        self.kind_name.setContentsMargins(0, 8, 0, 0)
        v.addWidget(self.kind_name)
        self.color = ColorButton(self.theme)
        self.color.picked.connect(self._color_picked)
        self.color_label = label(tr("Kolor"), self.color)
        v.addWidget(self.color_label)
        v.addWidget(self.color)
        self.author = QLineEdit()
        self.author.setMaxLength(100)
        self.author.setPlaceholderText(tr("może być pusty"))
        self.author.textEdited.connect(lambda _t: self._typed.start())
        self.author.editingFinished.connect(self.commit)
        self.author_label = label(tr("Autor"), self.author)
        v.addWidget(self.author_label)
        v.addWidget(self.author)
        self.text = QPlainTextEdit()
        self.text.setTabChangesFocus(True)
        self.text.setFixedHeight(120)
        self.text.installEventFilter(self)
        self.text.textChanged.connect(lambda: None if self._filling else self._typed.start())
        self.text_label = label(tr("Treść"), self.text)
        v.addWidget(self.text_label)
        v.addWidget(self.text)
        self.comment_note = self._muted(v)

    def _color_picked(self, color: str) -> None:
        if self.note is not None:
            self._edit({"color": color}, "")
            if self.note.subtype in nt.COLORS:
                self.styled.emit("", color)
        else:
            self.styled.emit("", color)

    # ------------------------------------------------------------- pole
    def _build_field(self) -> None:
        self.field_box, v = self._group()
        self.field_name = QLabel()
        self.field_name.setWordWrap(True)
        self.field_name.setTextFormat(Qt.PlainText)
        v.addWidget(self.field_name)
        self.field_note = self._muted(v)
        self.btn_clear = QPushButton("  " + tr("Wyczyść pole"))
        self.btn_clear.setAccessibleName(tr("Wyczyść pole"))
        self.btn_clear.setIcon(icons.icon("eraser", self.theme))
        self.btn_clear.setAutoDefault(False)
        self.btn_clear.setObjectName("PartButton")
        self.btn_clear.setCursor(Qt.PointingHandCursor)
        self.btn_clear.clicked.connect(self.cleared)
        v.addWidget(self.btn_clear)

    # ------------------------------------------------------------- stan
    def _edit(self, values: dict, merge: str) -> None:
        if self.note is not None:
            self.edited.emit(self.note.id, values, merge)

    def eventFilter(self, obj, e) -> bool:
        if e.type() == QEvent.FocusOut and e.reason() != Qt.PopupFocusReason:
            self.commit()
        return False

    def commit(self) -> None:
        """Wpisane właśnie wartości stają się zmianą."""
        self._typed.stop()
        n = self.note
        if self._filling or n is None:
            if n is None and not self._filling and self.author.isVisible():
                self.authored.emit(self.author.text().strip())
            return
        if n.kind == A.LINK:
            if self.kinds.checkedId() != PAGE and self.address.isModified():
                target = self._address_target()
                bad = target is None and bool(self.address.text().strip())
                self.link_note.setText(tr("To nie jest poprawny adres.") if bad else "")
                self.link_note.setVisible(bad)
                if target is not None and target != n.target:
                    self._edit({"target": target}, "target")
            return
        values = {}
        if self.text.isVisibleTo(self) and not self.text.isReadOnly() and self.text.document().isModified():
            text = nt.plain(self.text.document())[:max(nt.MAX_TEXT, len(n.text))]
            if text != n.text:
                values["text"] = text
        author = self.author.text().strip()
        if not self.author.isReadOnly() and self.author.isModified() and author != n.author:
            values["author"] = author
            self.authored.emit(author)
        if values:
            self._edit(values, "-".join(sorted(values)))

    def show_note(self, tool: str, note: "Note | None", style: str, color: str, author: str, position) -> None:
        """position – strona nowego dokumentu, do której prowadzi odnośnik (None: nie ma jej)."""
        same = note is not None and self.note is not None and note.id == self.note.id
        if not same:
            self.commit()
        self.note = note
        self._filling = True
        try:
            self.link_box.setVisible(tool == LINK and note is not None)
            self.style_box.setVisible(tool == COMMENT)
            self.comment_box.setVisible(tool == COMMENT)
            self.field_box.setVisible(tool == FORM and note is not None)
            self.btn_remove.setVisible(note is not None and tool != FORM and not note.locked)
            if tool == LINK and note is not None:
                self._fill_link(note, same, position)
            elif tool == COMMENT:
                self._fill_comment(note, style, color, author, same)
            elif tool == FORM and note is not None:
                self._fill_field(note)
        finally:
            self._filling = False

    def _fill_link(self, n: Note, same: bool, position) -> None:
        kind = nt.target_kind(n.target)
        self.page.setMaximum(max(1, self.count))
        for b in self.kinds.buttons():
            b.setEnabled(not n.locked)
        self.address.setEnabled(not n.locked)
        self.page.setEnabled(not n.locked)
        note = ""
        if same and self.address.hasFocus():
            return                                          # wpis właśnie trwa
        if kind == "other" and n.target:
            note = tr("Ten odnośnik wykonuje inną czynność (np. otwiera plik). Można go usunąć albo zmienić jego cel.")
        elif kind == "page" and position is None:
            note = tr("Strony, do której prowadzi ten odnośnik, nie ma w nowym dokumencie – nie zostanie zapisany.")
        at = {"mail": MAIL, "page": PAGE}.get(kind, WEB)
        self.kinds.button(at).setChecked(True)
        self.address.setText(nt.shown_target(n.target) if kind in ("web", "mail") else "")
        self.address.setModified(False)
        self.address.setCursorPosition(0)
        self.page.setValue(position if position is not None else 1)
        self.link_note.setText(note)
        self._show_kind(at)

    def _fill_comment(self, n: "Note | None", style: str, color: str, author: str, same: bool) -> None:
        for s, b in self.styles.items():
            b.setChecked(s == style)
        own = n is None or n.kind in (A.MARK, A.NOTE) and (n.kind == A.NOTE or n.subtype in MARK_NAMES)
        self.kind_name.setText(tr(MARK_NAMES[n.subtype]) if n is not None and n.subtype in MARK_NAMES else tr("Komentarz"))
        self.kind_name.setVisible(n is not None)
        for w in (self.color, self.color_label):
            w.setVisible(own)
            w.setEnabled(n is None or not n.locked)
        self.color.set_color((n.color or "#FFFFFF") if n is not None else color)
        for w in (self.text, self.text_label):
            w.setVisible(n is not None and (own or bool(n.text)))
        locked = n is not None and (n.locked or not own)
        self.text.setReadOnly(locked)
        self.author.setReadOnly(locked)
        wanted = n.author if n is not None else author
        if n is not None and not same or not self.author.hasFocus() and self.author.text() != wanted:
            self.author.setMaxLength(max(100, len(wanted)))
            self.author.setText(wanted)
        for w in (self.author, self.author_label):
            w.setVisible(n is None or own or bool(n.author))
        if n is not None and (not same or not self.text.hasFocus() and nt.plain(self.text.document()) != n.text):
            self.text.setPlainText(n.text)                  # od tej chwili „niezmieniony”
        note = ""
        if n is not None:
            note = nt.date_text(n.date)
            if n.locked:
                note = "\n".join(s for s in (note, tr("Ten komentarz jest zablokowany przed zmianami.")) if s)
            elif not own:
                note = "\n".join(s for s in (note, tr("Ten komentarz można tylko usunąć.")) if s)
        self.comment_note.setText(note)
        self.comment_note.setVisible(bool(note))

    def _fill_field(self, n: Note) -> None:
        f = n.field
        self.field_name.setText(f.label or f.name)
        note = ""
        if f.type == A.SIGN:
            note = tr("Podpis cyfrowy wstawia „Zapisz i podpisz…” w oknie programu.")
        elif f.type == A.PUSH:
            note = tr("Przycisków formularza program nie uruchamia.")
        elif not f.fillable:
            note = tr("To pole jest tylko do odczytu.") if f.flags & A.READ_ONLY else tr("Tego pola nie da się tu wypełnić.")
        elif f.max_len and f.type == A.TEXT:
            note = tr("Najwięcej znaków: {n}", n=f.max_len)
        self.field_note.setText(note)
        self.field_note.setVisible(bool(note))
        empty = "Off" if f.type in (A.CHECK, A.RADIO) else ""
        self.btn_clear.setVisible(f.fillable)
        self.btn_clear.setEnabled(n.value != empty)
