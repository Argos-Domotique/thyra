import copy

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
