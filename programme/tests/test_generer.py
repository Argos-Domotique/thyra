import copy
import re

import pytest

import generer
import seuils
from simulee.porte import COURANT_CALAGE_MA, COURANT_MOUVEMENT_MA


def test_l_entete_commite_est_a_jour():
    assert generer.ENTETE.read_text("utf-8") == generer.entete(generer.contrat.charger()), (
        "decisions/contrat.h n’est plus à jour : lance « python3 programme/generer.py »")


def test_les_seuils_commites_sont_a_jour():
    assert generer.ENTETE_SEUILS.read_text("utf-8") == generer.entete_seuils(), (
        "decisions/seuils.h n’est plus à jour : lance « python3 programme/generer.py »")


def test_les_broches_et_le_montage_commites_sont_a_jour():
    assert generer.ENTETE_BROCHES.read_text("utf-8") == generer.entete_broches(), (
        "esp32/main/broches.h n’est plus à jour : lance « python3 programme/generer.py »")
    assert generer.ENTETE_MONTAGE.read_text("utf-8") == generer.entete_montage(), (
        "esp32/main/montage.h n’est plus à jour : lance « python3 programme/generer.py »")


def test_chaque_broche_du_schema_est_dans_l_entete():
    broches = dict(re.findall(r"gpio_num_t (\w+) = GPIO_NUM_(\d+);", generer.entete_broches()))
    assert broches == {reseau: gpio.removeprefix("GPIO")
                       for gpio, (reseau, _) in generer.carte.AFFECTATION_ESP32.items()}
    # Relevées sur le schéma publié (docs-site/static/electronique/schema-electronique.pdf).
    assert (broches["MOTEUR_IN1"], broches["MOTEUR_IN2"], broches["RS485_TX"]) == ("13", "14", "17")


def test_une_broche_deplacee_au_schema_change_l_entete(monkeypatch):
    avant = generer.entete_broches()
    affectation = dict(generer.carte.AFFECTATION_ESP32)
    affectation["GPIO47"] = affectation.pop("GPIO13")
    monkeypatch.setattr(generer.carte, "AFFECTATION_ESP32", affectation)
    assert generer.entete_broches() != avant


def test_le_seuil_de_courant_est_sous_le_calage_que_permet_la_carte():
    # Au-dessus, le pilote du moteur bornerait le courant avant que la porte voie l’obstacle.
    assert COURANT_MOUVEMENT_MA < seuils.COURANT_OBSTACLE_MA < COURANT_CALAGE_MA


def test_une_borne_changee_au_contrat_change_l_entete():
    c = generer.contrat.charger()
    modifie = copy.deepcopy(c)
    next(e for e in modifie["reglages"] if e["nom"] == "delai_perte_contact")["max"] = 720
    assert generer.entete(modifie) != generer.entete(c)


def test_des_codes_d_enumeration_a_trous_sont_refuses():
    c = copy.deepcopy(generer.contrat.charger())
    next(e for e in c["reglages"] if e["nom"] == "en_coupure")["valeurs"][2]["code"] = 7
    with pytest.raises(ValueError, match="en_coupure"):
        generer.entete(c)
