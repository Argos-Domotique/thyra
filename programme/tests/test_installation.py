"""L’installation par USB, depuis le site : le code même de la page écrit le
programme livré dans la puce émulée.

Il faut Docker, le programme compilé et les dépendances du site (``npm ci`` dans
``docs-site/``) ; sinon ces essais sont sautés, sauf si ``EMULATEUR_EXIGE`` est
défini. Le câble, le choix du port et le redémarrage de la carte
restent à voir sur une vraie carte (``programme/esp32/A-VERIFIER.md``).
"""

import json
import os
import subprocess
from pathlib import Path

import pytest

from controleur import Controleur
from esp32 import emulateur, livrer
from test_emulateur import A_APPRENDRE  # saute aussi ce fichier si le programme est à compiler
from test_memoire import PREMIERE_MEMOIRE

INSTALLER = Path(__file__).with_name("installer.mjs")
ESPTOOL = Path(__file__).resolve().parents[2] / "docs-site" / "node_modules" / "esptool-js"

if not ESPTOOL.exists():
    raison = "dépendances du site à installer : npm ci dans docs-site/"
    if "EMULATEUR_EXIGE" in os.environ:
        pytest.fail(raison, pytrace=False)
    pytest.skip(raison, allow_module_level=True)


@pytest.fixture(scope="module")
def livraison(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("livraison")
    livrer.livrer(emulateur.CONSTRUIT, dossier, "v0.0.0")
    return dossier


@pytest.fixture
def carte():
    """Une carte dont la mémoire flash est vierge."""
    with emulateur.Emulateur(vierge=True) as c:
        yield c


def _installer(carte, livraison, **env):
    port = carte.attendre_une_installation()
    try:
        return subprocess.run(["node", str(INSTALLER), str(port), str(livraison)], capture_output=True, text=True,
                              timeout=180, env={**os.environ, **env})
    finally:
        carte.eteindre()


def test_une_carte_neuve_recoit_le_programme_et_redemarre(carte, livraison):
    resultat = _installer(carte, livraison)
    assert resultat.returncode == 0, resultat.stderr
    vu = json.loads(resultat.stdout.splitlines()[-1])  # esptool-js écrit aussi sur la console
    assert vu["avancement"] == sorted(vu["avancement"]) and vu["avancement"][-1] == 1
    # RTS tient la puce éteinte puis la relâche ; DTR, relâché, la laisse démarrer son programme.
    assert vu["signaux"][-2:] == [{"dataTerminalReady": False, "requestToSend": True},
                                  {"dataTerminalReady": False, "requestToSend": False}]
    carte.allumer()
    assert Controleur(carte, emulateur.ADRESSE).lire("defauts") & A_APPRENDRE


def test_une_mise_a_jour_ne_touche_pas_aux_reglages_ni_a_l_apprentissage(carte, livraison):
    carte.garder(PREMIERE_MEMOIRE)
    zone = emulateur.DEBUT_MEMOIRE, emulateur.TAILLE_MEMOIRE
    avant = carte.lire(*zone)
    resultat = _installer(carte, livraison)
    assert resultat.returncode == 0, resultat.stderr
    programme = (livraison / "thyra-porte.bin").read_bytes()
    assert carte.lire(0x20000, len(programme)) == programme
    assert carte.lire(*zone) == avant

    carte.allumer()
    controleur = Controleur(carte, emulateur.ADRESSE)
    assert not controleur.lire("defauts") & A_APPRENDRE
    assert controleur.lire("delai_perte_contact") == 42


def test_une_autre_puce_est_refusee_sans_rien_ecrire(carte, livraison):
    resultat = _installer(carte, livraison, PUCE="ESP32-C3")
    assert "Cette carte porte une puce ESP32-S3. Le programme est fait pour une ESP32-C3." in resultat.stderr
    assert set(carte.lire(0, emulateur.TAILLE_FLASH)) == {0xFF}
