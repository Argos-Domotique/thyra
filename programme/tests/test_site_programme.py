"""Le site sert lui-même le programme de la dernière Release : son script de
construction, lancé par Node face à une fausse API de GitHub."""

import hashlib
import json
import os
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "docs-site" / "scripts" / "recuperer-programme.mjs"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node absent")


class FauxGithub:
    """Les Releases d’un dépôt, servies comme par GitHub."""

    def __init__(self):
        self.releases, self.fichiers, self.panne = [], {}, False
        github = self

        class Reponses(BaseHTTPRequestHandler):
            def do_GET(self):
                chemin = self.path.split("?")[0]
                corps = github.fichiers.get(chemin)
                if chemin == "/repos/ici/porte/releases":
                    corps = json.dumps(github.releases).encode()
                self.send_response(500 if github.panne else 404 if corps is None else 200)
                self.end_headers()
                self.wfile.write(corps or b"")

            def log_message(self, *_):
                pass

        self._serveur = ThreadingHTTPServer(("127.0.0.1", 0), Reponses)
        self.adresse = f"http://127.0.0.1:{self._serveur.server_port}"
        threading.Thread(target=self._serveur.serve_forever, daemon=True).start()

    def fermer(self):
        self._serveur.shutdown()
        self._serveur.server_close()

    def publier(self, version, jour, programme=b"", *, prerelease=False, draft=False, md5=None):
        """Une Release ; sans ``programme``, rien n’y est joint."""
        joints = {}
        if programme:
            manifeste = {"version": version, "puce": "ESP32-S3", "fichiers": [
                {"nom": "thyra-porte.bin", "adresse": 0x20000, "taille": len(programme),
                 "md5": md5 or hashlib.md5(programme, usedforsecurity=False).hexdigest()}]}
            joints = {"thyra-porte.bin": programme, "thyra-programme.json": json.dumps(manifeste).encode()}
        self.fichiers |= {f"/{version}/{nom}": octets for nom, octets in joints.items()}
        self.releases.append({
            "tag_name": version, "published_at": f"{jour}T10:00:00Z", "prerelease": prerelease, "draft": draft,
            "assets": [{"name": nom, "browser_download_url": f"{self.adresse}/{version}/{nom}"} for nom in joints]})


@pytest.fixture
def github():
    faux = FauxGithub()
    yield faux
    faux.fermer()


def _recuperer(github, sortie, **env):
    environnement = {k: v for k, v in os.environ.items() if k != "CI"}
    return subprocess.run(["node", str(SCRIPT), str(sortie)], capture_output=True, text=True, timeout=60, env={
        **environnement, "GITHUB_API_URL": github.adresse, "GITHUB_REPOSITORY": "ici/porte",
        "GITHUB_TOKEN": "factice", **env})


def _servi(sortie):
    return json.loads((sortie / "programme.json").read_text("utf-8"))


def test_sans_release_le_site_se_construit_et_le_dit(github, tmp_path):
    resultat = _recuperer(github, tmp_path, CI="true")
    assert resultat.returncode == 0, resultat.stderr
    assert _servi(tmp_path) == {"version": None}


def test_le_site_sert_le_programme_de_la_derniere_release(github, tmp_path):
    github.publier("v0.2.0", "2027-02-01", b"nouveau!")
    github.publier("v0.1.0", "2027-01-01", b"ancien !")
    assert _recuperer(github, tmp_path, CI="true").returncode == 0
    servi = _servi(tmp_path)
    assert (servi["version"], servi["puce"], servi["publie_le"]) == ("v0.2.0", "ESP32-S3", "2027-02-01T10:00:00Z")
    assert (tmp_path / "v0.2.0" / servi["fichiers"][0]["nom"]).read_bytes() == b"nouveau!"
    assert not (tmp_path / "v0.1.0").exists()


def test_une_version_remplacee_n_est_plus_servie(github, tmp_path):
    github.publier("v0.1.0", "2027-01-01", b"ancien !")
    _recuperer(github, tmp_path)
    github.publier("v0.2.0", "2027-02-01", b"nouveau!")
    _recuperer(github, tmp_path)
    assert _servi(tmp_path)["version"] == "v0.2.0"
    assert not (tmp_path / "v0.1.0").exists()


def test_une_pre_release_un_brouillon_ou_une_release_sans_programme_ne_comptent_pas(github, tmp_path):
    github.publier("v0.1.0", "2027-01-01", b"le bon !")
    github.publier("v0.2.0-rc.1", "2027-02-01", b"a tester", prerelease=True)
    github.publier("v0.3.0", "2027-03-01", b"pas pret", draft=True)
    github.publier("v0.4.0", "2027-04-01")  # vient d’être publiée : la CI compile encore
    _recuperer(github, tmp_path)
    assert _servi(tmp_path)["version"] == "v0.1.0"


@pytest.mark.parametrize("defaut", ["panne", "fichier abîmé"])
def test_un_echec_arrete_la_publication_au_lieu_de_retirer_le_programme(github, tmp_path, defaut):
    github.publier("v0.1.0", "2027-01-01", b"le bon !", md5="0" * 32 if defaut == "fichier abîmé" else None)
    github.panne = defaut == "panne"
    assert _recuperer(github, tmp_path, CI="true").returncode != 0


def test_hors_ligne_le_site_se_construit_quand_meme_sur_un_ordinateur(github, tmp_path):
    github.publier("v0.1.0", "2027-01-01", b"le bon !")
    github.panne = True
    assert _recuperer(github, tmp_path).returncode == 0
    assert _servi(tmp_path) == {"version": None}
    github.panne = False
    _recuperer(github, tmp_path)
    github.panne = True
    assert _recuperer(github, tmp_path).returncode == 0
    assert _servi(tmp_path)["version"] == "v0.1.0"  # celui d’avant reste là
