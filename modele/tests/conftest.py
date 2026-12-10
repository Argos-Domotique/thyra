"""Les tests tournent sous ``freecadcmd``, comme dans la CI.

Lancés depuis le ``.venv`` (créé depuis le Python de FreeCAD), ils se relancent
d’eux-mêmes sous ``freecadcmd``, avec les mêmes arguments : le calcul des lignes
cachées de TechDraw (OCC, libTKHLR) déborde parfois de son tas depuis un
interpréteur Python ordinaire et plante au hasard ; sous freecadcmd il tient.
``THYRA_SANS_FREECADCMD=1`` garde l’interpréteur courant.
"""

import os
import sys

_lib = os.environ.get("FREECAD_LIB") or os.path.join(sys.base_prefix, "lib")
if os.path.isdir(_lib) and _lib not in sys.path:
    sys.path.append(_lib)

_DRAPEAU = "THYRA_SOUS_FREECADCMD"


def _freecadcmd() -> str | None:
    chemin = os.path.join(sys.base_prefix, "bin", "freecadcmd")
    return chemin if os.access(chemin, os.X_OK) else None


def _relancer_sous_freecadcmd(config) -> None:
    freecadcmd = _freecadcmd()
    if (freecadcmd is None or os.environ.get(_DRAPEAU)
            or os.environ.get("THYRA_SANS_FREECADCMD")
            or "freecadcmd" in os.path.basename(sys.executable)):
        return
    import pytest

    chemins = [os.path.dirname(os.path.dirname(pytest.__file__)), os.getcwd()]
    code = (
        "import os, sys\n"
        f"sys.path[:0] = {chemins!r}\n"
        f"os.chdir({os.getcwd()!r})\n"
        "import pytest\n"
        f"code = pytest.main({sys.argv[1:]!r})\n"
        "sys.stdout.flush(); sys.stderr.flush()\n"
        "os._exit(int(code))\n"
    )
    # pytest capture déjà la sortie : rendre les descripteurs d’origine avant
    # de passer la main, sinon freecadcmd écrit dans le fichier de capture.
    capture = config.pluginmanager.getplugin("capturemanager")
    if capture is not None:
        capture.stop_global_capturing()
    sys.stdout.flush()
    sys.stderr.flush()
    os.environ[_DRAPEAU] = "1"
    os.execv(freecadcmd, [freecadcmd, "-c", code])


def pytest_configure(config):
    if os.path.basename(sys.argv[0]) in ("pytest", "py.test", "__main__.py"):
        _relancer_sous_freecadcmd(config)
