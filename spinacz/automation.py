"""Narzędzia testowe: zrzut ekranu okna i skrypty sterujące (tylko w wersji deweloperskiej)."""
from __future__ import annotations

import sys
import traceback

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication


def wait_idle(win, then, extra_ms: int = 350, timeout_ms: int = 30000) -> None:
    waited = [0]

    def tick():
        QApplication.processEvents()
        if win.render.is_idle() or waited[0] > timeout_ms:
            QTimer.singleShot(extra_ms, then)
        else:
            waited[0] += 100
            QTimer.singleShot(100, tick)

    QTimer.singleShot(100, tick)


def grab(widget, path: str) -> None:
    widget.grab().save(path)


def _abort() -> None:
    traceback.print_exc()
    QApplication.instance().exit(1)       # exit() pomija closeEvent – skrypt testowy nie zawiśnie


def run_script(win, script: "str | None", screenshot: "str | None") -> None:
    ns = {"__file__": script, "win": win, "app": QApplication.instance(), "wait_idle": wait_idle,
          "grab": grab, "QTimer": QTimer}

    def finish():
        if getattr(win, "_busy", False):
            QTimer.singleShot(200, lambda: wait_idle(win, finish))
            return
        if screenshot:
            grab(win, screenshot)
        if ns.get("keep_open"):
            return
        win.mark_saved()          # bez pytania o niezapisany dokument
        QApplication.instance().quit()

    def after_load():
        if script and not getattr(sys, "frozen", False):
            with open(script, encoding="utf-8") as fh:
                code = fh.read()
            try:
                exec(compile(code, script, "exec"), ns)
            except Exception:
                _abort()
                return
            steps = ns.get("steps")
            if steps:
                _run_steps(win, list(steps), lambda: wait_idle(win, finish))
                return
        wait_idle(win, finish)

    wait_idle(win, after_load)


def _run_steps(win, steps, done) -> None:
    if not steps:
        done()
        return
    step = steps.pop(0)
    try:
        step()
    except Exception:
        _abort()
        return
    wait_idle(win, lambda: _run_steps(win, steps, done), extra_ms=250)
