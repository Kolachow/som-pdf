"""Próbki PDF (tests/samples) nie leżą w repozytorium – tworzy je make_samples.py przy pierwszym uruchomieniu testów."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "samples")


def pytest_configure(config):
    if not os.path.isfile(os.path.join(SAMPLES, "duzy_200_stron.pdf")):
        subprocess.run([sys.executable, os.path.join(HERE, "make_samples.py")], check=True, capture_output=True)
