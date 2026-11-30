# Hak uruchomieniowy PyInstaller: proces potomny multiprocessing (renderowanie, konwersja zdjęć)
# startuje od razu, zanim inne haki zaimportują Qt – jest wtedy lżejszy i szybszy.
import sys

if len(sys.argv) >= 2 and sys.argv[1] == "--multiprocessing-fork":
    import multiprocessing.process
    import multiprocessing.spawn

    multiprocessing.process.ORIGINAL_DIR = None
    _kw = {}
    for _a in sys.argv[2:]:
        _k, _v = _a.split("=", 1)
        _kw[_k] = None if _v == "None" else int(_v)
    multiprocessing.spawn.spawn_main(**_kw)
    sys.exit()
