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

from cable_usb import regler
from controleur import Controleur
from esp32 import emulateur
from test_memoire import PREMIERE_MEMOIRE

if not emulateur.programme_a_jour():
    raison = "programme de la carte à compiler : programme/esp32/compiler.sh"
    if "EMULATEUR_EXIGE" in os.environ:
        pytest.fail(raison, pytrace=False)
    pytest.skip(raison, allow_module_level=True)

SUR_RESERVE, A_APPRENDRE = 1 << 3, 1 << 5
# Causes de redémarrage d’ESP-IDF (esp_reset_reason_t).
PANNE, CHIEN_DE_GARDE, REVEIL = 4, 6, 8


@pytest.fixture
def carte():
    with emulateur.Emulateur() as c:
        yield c


def _controleur(carte) -> Controleur:
    return Controleur(carte, emulateur.ADRESSE)


def test_la_carte_tourne_sans_redemarrer_repond_en_modbus_puis_dort(carte):
    """L’émulateur n’a pas de 12 V : la carte se croit en coupure, donc s’endort au bout de 10 s."""
    carte.allumer()
    assert _controleur(carte).lire("version_majeure") == 1
    assert _controleur(carte).lire("defauts") & (A_APPRENDRE | SUR_RESERVE) == A_APPRENDRE | SUR_RESERVE
    carte.attendre("la carte dort", 60)  # dix secondes, cinq fois le chien de garde
    assert "1000 tours" in carte.console
    assert carte.console.count("démarrage, cause") == 1, carte.console


def test_la_carte_se_regle_sur_le_port_serie_de_son_journal(carte):
    """Avec le code de la page du site ; l’horloge, absente de l’émulateur, ne garde pas l’heure."""
    carte.allumer()
    etat, ecrit, lus, refus = regler(carte.port_usb, ["etat"], ["regler", {"latitude": "10", "longitude": "-20,5"}],
                                     ["lire"], ["regler", {"delai_perte_contact": "0"}])["rendus"]
    assert etat["defauts"] & (A_APPRENDRE | SUR_RESERVE) == A_APPRENDRE | SUR_RESERVE
    assert ecrit is None
    assert (lus["latitude"], lus["longitude"]) == ("10", "-20,5")
    assert refus["refus"].startswith("Délai de perte de contact")
    assert _controleur(carte).lire("longitude") == -20_500_000
    assert "la porte tourne" in carte.console and carte.console.count("démarrage, cause") == 1

    carte.eteindre()
    carte.allumer()
    assert _controleur(carte).lire("latitude") == 10_000_000


# Les broches du schéma : 12 V sur GPIO2, bouton sur GPIO7, alarme sur GPIO10.
SECTEUR, BOUTON, ALARME = 2, 7, 10
VOIR_LES_REVEILS = ("hbreak rtc_sleep_start", "continue",
                    "printf \"REVEILS %u %u %u %u\\n\", s_config.ext0_rtc_gpio_num, s_config.ext0_trigger_level, "
                    "s_config.ext1_rtc_gpio_mask, s_config.ext1_rtc_gpio_mask & s_config.ext1_trigger_mode")


@pytest.mark.parametrize("bouton_enfonce, avec_alarme, seul, ensemble", [
    (0, 1, (SECTEUR, 1), ({BOUTON, ALARME}, 0)),
    (1, 1, (ALARME, 0), ({BOUTON, SECTEUR}, 1)),
    (1, 0, (SECTEUR, 1), ({BOUTON}, 1)),
])
def test_la_carte_coupe_ses_peripheriques_et_dort_jusqu_au_12_v_au_bouton_ou_a_l_alarme(
        carte, bouton_enfonce, avec_alarme, seul, ensemble):
    carte.allumer()
    # À l’entrée d’une fonction, ses arguments sont encore dans les registres de l’appelant.
    vu = carte.deboguer(
        "hbreak thyra::carte::Mesures::eteindre", "continue",
        "hbreak gpio_set_level", "continue", "printf \"BROCHE %u %u\\n\", $a10, $a11",
        "delete",  # une interruption au départ d’un point d’arrêt y ramène parfois gdb
        "hbreak thyra::carte::dormir", "continue",
        f"set $a10 = {bouton_enfonce}", f"set $a11 = {avec_alarme}", "delete",
        *VOIR_LES_REVEILS)
    assert _arrets(vu) == ["thyra::carte::Mesures::eteindre", "gpio_set_level", "thyra::carte::dormir",
                           "rtc_sleep_start"], vu
    assert "BROCHE 1 1" in vu  # GPIO1 haut : codeur et RS-485 sans courant
    broches, niveau = ensemble
    masque = sum(1 << b for b in broches)
    assert f"REVEILS {seul[0]} {seul[1]} {masque} {masque if niveau else 0}\n" in vu, vu


def _reveiller(carte) -> None:
    """L’émulateur ne réveille pas la puce : on la redémarre, et on lui dit que c’est un réveil."""
    vu = carte.deboguer("hbreak app_main", "monitor system_reset", "continue",
                        f"set var s_reset_reason = {REVEIL}")
    assert _arrets(vu) == ["app_main"], vu
    carte.attendre("la porte tourne", 60, fois=2)


def test_au_reveil_la_carte_reprend_ce_qu_elle_savait(carte):
    carte.garder(PREMIERE_MEMOIRE)
    carte.allumer()
    controleur = _controleur(carte)
    # Un choix lié au soleil, sans heure : un défaut de plus, que seule la mémoire vive compte.
    controleur.ecrire("perte_contact_fermer", 1)
    controleur.ecrire("perte_contact_fermer", 0)
    controleur.ecrire("en_coupure", 2)
    noms = ("compteur_evenements", "dernier_defaut", "defauts")
    su = {nom: controleur.lire(nom) for nom in noms}
    assert su["compteur_evenements"] > 0
    carte.attendre("la carte dort", 60)

    _reveiller(carte)
    assert "réveil : la porte reprend" in carte.console
    assert {nom: controleur.lire(nom) for nom in noms} == su
    carte.attendre("la carte dort", 60, fois=2)  # et se rendort

    carte.eteindre()
    carte.allumer()
    assert controleur.lire("compteur_evenements") == 0  # éteinte pour de bon, elle repart de sa mémoire permanente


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
