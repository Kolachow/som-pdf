"""Punkt wejścia programu SoM PDF (także dla PyInstaller)."""
import multiprocessing
import sys

if __name__ == "__main__":
    # proces renderujący uruchamiany przez multiprocessing (spawn) – musi być pierwszy
    multiprocessing.freeze_support()
    from spinacz.app import main
    sys.exit(main())
