"""Próbki PDF (tests/samples) nie leżą w repozytorium – tworzy je make_samples.py przy pierwszym uruchomieniu testów."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "samples")


def pytest_configure(config):
    if not os.path.isfile(os.path.join(SAMPLES, "duzy_200_stron.pdf")):
        subprocess.run([sys.executable, os.path.join(HERE, "make_samples.py")], check=True, capture_output=True)


def pytest_unconfigure(config):
    """Okna pozostawione przez testy (deleteLater bez pętli zdarzeń) – PySide przy zamykaniu procesu usuwa je w przypadkowej
    kolejności, co przy kilkudziesięciu oknach kończy się awarią. Tu po kolei, z kontrolą każdego."""
    widgets = sys.modules.get("PySide6.QtWidgets")
    app = widgets.QApplication.instance() if widgets else None
    if app is None:
        return
    import shiboken6
    from PySide6.QtCore import QObject
    for o in [x for x in shiboken6.getAllValidWrappers() if isinstance(x, QObject) and x is not app]:
        if shiboken6.isValid(o) and shiboken6.ownedByPython(o):
            shiboken6.delete(o)
