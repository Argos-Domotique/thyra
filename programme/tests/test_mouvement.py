import pytest

from controleur import Controleur, Refus
from simulee.porte import PorteSimulee

COURSE_MAX_S = 70
ELAN_MM = 0.2  # ce que le vantail parcourt avant que l’arrêt commandé prenne effet


def test_une_porte_fermee_se_dit_fermee(controleur):
    assert controleur.etat == "fermee"


def test_ouvrir_puis_fermer_mene_le_vantail_d_un_capteur_a_l_autre(porte, controleur):
    controleur.commander("ouvrir")
    assert controleur.etat == "en_mouvement"
    porte.avancer(5)
    assert controleur.etat == "en_mouvement"
    assert 0 < porte.position_mm < porte.course_mm
    porte.avancer(COURSE_MAX_S)
    assert controleur.etat == "ouverte"
    assert porte.position_mm == pytest.approx(porte.course_mm, abs=2)

    controleur.commander("fermer")
    porte.avancer(5)
    assert controleur.etat == "en_mouvement"
    porte.avancer(COURSE_MAX_S)
    assert controleur.etat == "fermee"
    assert porte.position_mm == pytest.approx(0, abs=2)


def test_le_vantail_ne_bouge_plus_une_fois_arrive(porte, controleur):
    controleur.commander("ouvrir")
    porte.avancer(COURSE_MAX_S)
    arrivee = porte.position_mm
    porte.avancer(3600)
    assert porte.position_mm == arrivee


def test_sans_commande_la_porte_ne_bouge_pas(porte, controleur):
    porte.avancer(12 * 3600)
    assert porte.position_mm == 0
    assert controleur.etat == "fermee"


def test_arreter_laisse_la_porte_entre_les_capteurs_en_alarme_sans_defaut(porte, controleur):
    controleur.commander("ouvrir")
    porte.avancer(10)
    controleur.commander("arreter")
    assert controleur.etat == "alarme"
    position = porte.position_mm
    porte.avancer(600)
    assert porte.position_mm == pytest.approx(position, abs=ELAN_MM)
    assert controleur.etat == "alarme"
    assert controleur.lire("defauts") == 0


@pytest.mark.parametrize("commande, arrivee", [("ouvrir", "ouverte"), ("fermer", "fermee")])
def test_une_porte_arretee_au_milieu_repart(porte, controleur, commande, arrivee):
    controleur.commander("ouvrir")
    porte.avancer(10)
    controleur.commander("arreter")
    controleur.commander(commande)
    porte.avancer(COURSE_MAX_S)
    assert controleur.etat == arrivee


def test_fermer_pendant_l_ouverture_inverse_le_mouvement(porte, controleur):
    controleur.commander("ouvrir")
    porte.avancer(10)
    controleur.commander("fermer")
    assert controleur.etat == "en_mouvement"
    porte.avancer(COURSE_MAX_S)
    assert controleur.etat == "fermee"


def test_ouvrir_une_porte_ouverte_ne_fait_rien():
    with PorteSimulee(ouverte=True) as porte:
        c = Controleur(porte)
        c.commander("ouvrir")
        assert c.etat == "ouverte"
        assert c.lire("compteur_evenements") == 0


def test_le_courant_se_lit_en_mouvement_et_vaut_zero_a_l_arret(porte, controleur):
    assert controleur.lire("courant") == 0
    controleur.commander("ouvrir")
    porte.avancer(1)
    assert controleur.lire("courant") > 0
    assert controleur.lire("tension_reserve") == 15000
    controleur.commander("arreter")
    porte.avancer(1)
    assert controleur.lire("courant") == 0


def test_une_porte_debrayee_s_arrete_et_refuse_de_bouger(porte, controleur):
    controleur.commander("ouvrir")
    porte.avancer(10)
    porte.debrayer()
    porte.avancer(1)
    position = porte.position_mm
    assert controleur.etat == "alarme"
    for commande in ("ouvrir", "fermer"):
        with pytest.raises(Refus) as refus:
            controleur.commander(commande)
        assert refus.value.code == 4
    controleur.commander("arreter")
    porte.avancer(60)
    assert porte.position_mm == position

    porte.rembrayer()
    porte.avancer(60)
    assert porte.position_mm == position, "réembrayer ne relance pas la course"
    controleur.commander("fermer")
    porte.avancer(COURSE_MAX_S)
    assert controleur.etat == "fermee"
