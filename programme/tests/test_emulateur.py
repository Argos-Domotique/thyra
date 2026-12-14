"""Le programme de la carte, démarré dans l’émulateur de l’ESP32-S3.

Il faut Docker et le programme compilé (``programme/esp32/compiler.sh``) depuis
le dernier changement de ses sources ; sinon ces essais sont sautés, sauf si
``EMULATEUR_EXIGE`` est défini, comme en CI. Ce que l’émulateur ne montre pas est
listé dans ``programme/esp32/A-VERIFIER.md``.
"""

import json
import os
import re

import pytest

from controleur import Controleur
from esp32 import emulateur
from test_memoire import PREMIERE_MEMOIRE

if not emulateur.programme_a_jour():
    raison = "programme de la carte à compiler : programme/esp32/compiler.sh"
    if "EMULATEUR_EXIGE" in os.environ:
        pytest.fail(raison, pytrace=False)
    pytest.skip(raison, allow_module_level=True)

A_APPRENDRE = 1 << 5
# Causes de redémarrage d’ESP-IDF (esp_reset_reason_t).
PANNE, CHIEN_DE_GARDE = 4, 6


@pytest.fixture
def carte():
    with emulateur.Emulateur() as c:
        yield c


def _controleur(carte) -> Controleur:
    return Controleur(carte, emulateur.ADRESSE)


def test_la_carte_tourne_sans_redemarrer_et_repond_en_modbus(carte):
    carte.allumer()
    assert _controleur(carte).lire("version_majeure") == 1
    assert _controleur(carte).lire("defauts") & A_APPRENDRE
    carte.attendre("2000 tours", 60)  # vingt secondes, dix fois le chien de garde
    assert carte.console.count("démarrage, cause") == 1, carte.console


def test_une_mise_a_jour_garde_les_reglages_et_l_apprentissage(carte):
    carte.garder(PREMIERE_MEMOIRE)
    carte.allumer()
    controleur = _controleur(carte)
    assert not controleur.lire("defauts") & A_APPRENDRE
    assert controleur.lire("delai_perte_contact") == 42
    controleur.ecrire("delai_perte_contact", 77)
    assert controleur.lire("delai_perte_contact") == 77

    carte.eteindre()
    carte.installer()
    carte.allumer()
    assert not controleur.lire("defauts") & A_APPRENDRE
    assert controleur.lire("delai_perte_contact") == 77
    assert controleur.lire("latitude") == 10_000_000


# Ce qui suit une panne : arrêter le moteur, puis l’écrire sur la console ; et
# au redémarrage, arrêter le moteur avant d’ouvrir le moindre pilote.
SUIVRE_LA_PANNE = ("hbreak thyra::carte::couper_le_moteur", "hbreak esp_panic_handler", "continue", "continue",
                   "hbreak thyra::carte::Moteur::Moteur", "continue", "continue")
SUITE_D_UNE_PANNE = ["thyra::carte::couper_le_moteur", "esp_panic_handler",
                     "thyra::carte::couper_le_moteur", "thyra::carte::Moteur::Moteur"]


def _arrets(gdb: str) -> list[str]:
    return re.findall(r"hit Breakpoint \d+, (?:0x\w+ in )?([\w:]+) ", gdb)


def _verifier_le_redemarrage(carte, cause: int) -> None:
    carte.attendre("la porte tourne", 60, fois=2)
    assert re.findall(r"démarrage, cause (\d+)", carte.console)[-1] == str(cause)
    assert _controleur(carte).lire("version_majeure") == 1


def test_une_panne_coupe_le_moteur_puis_redemarre_la_carte(carte):
    carte.allumer()
    vu = carte.deboguer("hbreak thyra::carte::Moteur::tourner", "continue", "delete",
                        "set $pc = abort", *SUIVRE_LA_PANNE)
    assert _arrets(vu) == ["thyra::carte::Moteur::tourner", *SUITE_D_UNE_PANNE], vu
    _verifier_le_redemarrage(carte, PANNE)


def test_une_porte_figee_est_denoncee_par_le_chien_de_garde_puis_redemarre(carte):
    """L’émulateur ne fait jamais expirer ce chien de garde : on vérifie qu’il
    est armé, puis on se présente à sa place à la porte figée."""
    carte.allumer()
    vu = carte.deboguer(
        "printf \"WDT %u %u %u\\n\", *(unsigned*)0x6001f048 >> 31, *(unsigned*)0x6001f048 >> 29 & 3, *(unsigned*)0x6001f050",
        # La boucle de la porte attend son prochain tour 1 000 s au lieu de 10 ms.
        "hbreak xTaskDelayUntil", "continue", "set $a11 = 1000000", "delete",
        "hbreak esp_vApplicationIdleHook", "ignore $bpnum 50", "continue", "delete",
        "set $pc = task_wdt_isr", *SUIVRE_LA_PANNE)
    # TIMG0 : en marche, une interruption à la première échéance, 4 000 pas de 0,5 ms.
    assert "WDT 1 1 4000" in vu
    assert _arrets(vu)[-4:] == SUITE_D_UNE_PANNE, vu
    _verifier_le_redemarrage(carte, CHIEN_DE_GARDE)
    fautives = re.search(r"did not reset the watchdog in time:(.*?)Tasks currently running", carte.console, re.S)
    assert re.findall(r"- (\S+)", fautives[1]) == ["main"], carte.console


def test_ni_wifi_ni_bluetooth_dans_le_programme():
    composants = json.loads((emulateur.CONSTRUIT / "project_description.json").read_text("utf-8"))["build_components"]
    assert "main" in composants
    assert not {"esp_wifi", "esp_phy", "esp_coex", "wpa_supplicant", "bt", "ieee802154"} & set(composants)
