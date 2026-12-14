"""La page du site, construite, règle la porte simulée dans un vrai navigateur.

Il faut les dépendances du site, le site construit (``npm run build`` dans
``docs-site/``) depuis le dernier changement de la page, et le navigateur de
Playwright ; sinon cet essai est sauté.
"""

import json
import subprocess
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from cable_usb import CableUsb
from simulee.porte import DEPOT, PorteSimulee

SITE = DEPOT / "docs-site"
PAGE = SITE / "build" / "docs" / "porte" / "installer-le-programme.html"
SOURCES = [DEPOT / "docs" / "porte" / "installer-le-programme.mdx", SITE / "static" / "api" / "contrat.json",
           *(SITE / "src" / "components" / nom for nom in ("ReglerPorte.tsx", "dialogueUsb.mjs", "portSerie.ts"))]


def _raison_de_sauter() -> str | None:
    page = next((p for p in (PAGE, PAGE.with_suffix("") / "index.html") if p.exists()), None)
    if page is None or any(s.stat().st_mtime > page.stat().st_mtime for s in SOURCES):
        return "site à construire : npm run build dans docs-site/"
    script = "process.exit(require('fs').existsSync(require('playwright').chromium.executablePath()) ? 0 : 1)"
    try:
        navigateur = subprocess.run(["node", "-e", script], cwd=SITE, capture_output=True)
    except FileNotFoundError:
        return "node absent"
    return None if navigateur.returncode == 0 else "navigateur absent : npx playwright install chromium dans docs-site/"


raison = _raison_de_sauter()
if raison:
    pytest.skip(raison, allow_module_level=True)


class _Site(SimpleHTTPRequestHandler):
    """Le site construit, sous « /thyra/ » comme en ligne."""

    def translate_path(self, path: str) -> str:
        chemin = path.split("?")[0].removeprefix("/thyra")
        trouve = super().translate_path(chemin)
        return trouve + ".html" if Path(trouve + ".html").exists() else trouve

    def log_message(self, *_):
        pass


@pytest.fixture
def site():
    serveur = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Site, directory=str(SITE / "build")))
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{serveur.server_port}/thyra/docs/porte/installer-le-programme"
    serveur.shutdown()
    serveur.server_close()


def test_la_page_regle_la_porte_et_la_position_ne_va_nulle_part_ailleurs(site, tmp_path):
    with PorteSimulee() as porte, CableUsb(porte) as cable:
        porte.perdre_l_heure()
        resultat = subprocess.run(
            ["node", str(Path(__file__).with_name("page.mjs")), str(cable.port), site, str(tmp_path / "page.png")],
            capture_output=True, text=True, timeout=120)
        assert resultat.returncode == 0, resultat.stderr
        assert (porte.lire("latitude"), porte.lire("longitude")) == (45_678_901, -123_456_789)
        assert porte.lire("perte_contact_fermer") == 1
        assert abs(porte.lire("heure") - time.time()) < 60
    rendu = json.loads(resultat.stdout)
    assert rendu["erreurs"] == []
    assert "Fermée" in rendu["vus"]["avant"] and "pas à l’heure" in rendu["vus"]["avant"]
    assert "la porte demande sa latitude et sa longitude" in rendu["vus"]["refus"]
    assert rendu["vus"]["relue"] == "45,678901"
    assert len(rendu["requetes"]) > 3
    for trace in [*rendu["requetes"], rendu["garde"]]:
        assert not any(chiffres in trace for chiffres in ("678901", "456789")), trace
