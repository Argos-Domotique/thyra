"""Les trois gestes du bouton, selon l’état de la porte."""

import pytest

from controleur import REGISTRES, Controleur
from simulee.porte import PorteSimulee

OBSTACLE = 1 << 1
DEBRAYEE = 1 << 2
A_APPRENDRE = 1 << 5

COURSE_S = 60
APPRENTISSAGE_S = 400
COURT_S = 0.3
LONG_S = 3
OUBLI_S = 10.5
OBSTACLE_MM = 150


def _au_milieu(porte, commande: str) -> None:
    """Arrête la porte en route vers « ouvrir » ou « fermer »."""
    c = Controleur(porte)
    c.commander("ouvrir")
    if commande == "fermer":
        porte.avancer(COURSE_S)
        c.commander("fermer")
    porte.avancer(15)
    c.commander("arreter")
    porte.avancer(1)


# Appui court


def test_un_appui_court_ouvre_une_porte_fermee_puis_ferme_une_porte_ouverte(porte, controleur):
    porte.appuyer(COURT_S)
    assert controleur.etat == "en_mouvement"
    porte.avancer(COURSE_S)
    assert controleur.etat == "ouverte"
    porte.appuyer(COURT_S)
    porte.avancer(COURSE_S)
    assert controleur.etat == "fermee"


def test_un_appui_court_arrete_une_porte_en_mouvement(porte, controleur):
    porte.appuyer(COURT_S)
    porte.avancer(10)
    porte.appuyer(COURT_S)
    position = porte.position_mm
    porte.avancer(COURSE_S)
    assert 0 < porte.position_mm < porte.course_mm
    assert porte.position_mm == position


@pytest.mark.parametrize("mouvement, arrivee", [("ouvrir", "fermee"), ("fermer", "ouverte")])
def test_une_porte_arretee_au_milieu_repart_dans_l_autre_sens(porte, controleur, mouvement, arrivee):
    _au_milieu(porte, mouvement)
    porte.appuyer(COURT_S)
    porte.avancer(COURSE_S)
    assert controleur.etat == arrivee


def test_apres_un_redemarrage_au_milieu_l_appui_court_ouvre():
    with PorteSimulee(position_mm=200) as porte:
        porte.appuyer(COURT_S)
        porte.avancer(COURSE_S)
        assert Controleur(porte).etat == "ouverte"


def test_un_appui_court_pendant_l_apprentissage_l_arrete():
    with PorteSimulee(neuve=True) as porte:
        c = Controleur(porte)
        porte.appuyer(COURT_S)
        porte.avancer(20)
        porte.appuyer(COURT_S)
        position = porte.position_mm
        assert position > 0
        porte.avancer(APPRENTISSAGE_S)
        assert porte.position_mm == position
        assert c.lire("defauts") == A_APPRENDRE


@pytest.mark.parametrize("neuve", [False, True])
def test_un_appui_court_ne_fait_rien_sur_une_porte_debrayee(neuve):
    with PorteSimulee(neuve=neuve, debrayee=True) as porte:
        porte.appuyer(COURT_S)
        porte.rembrayer()
        porte.avancer(COURSE_S)
        assert porte.position_mm == 0


@pytest.mark.parametrize("neuve", [False, True])
def test_un_appui_court_ne_fait_rien_tant_qu_un_defaut_est_verrouille(neuve):
    with PorteSimulee(neuve=neuve) as porte:
        c = Controleur(porte)
        porte.poser_obstacle(OBSTACLE_MM)
        porte.appuyer(COURT_S)
        porte.avancer(APPRENTISSAGE_S)
        assert c.lire("defauts") & OBSTACLE
        porte.retirer_obstacle()
        position = porte.position_mm
        porte.appuyer(COURT_S)
        porte.avancer(COURSE_S)
        assert porte.position_mm == position


def test_un_appui_court_entre_deux_essais_ferme_sans_attendre_la_minute():
    with PorteSimulee(ouverte=True) as porte:
        c = Controleur(porte)
        porte.poser_obstacle(OBSTACLE_MM)
        c.commander("fermer")
        porte.avancer(1)
        while c.etat != "ouverte":
            porte.avancer(1)
        porte.retirer_obstacle()
        porte.appuyer(COURT_S)
        assert c.etat == "en_mouvement"
        porte.avancer(COURSE_S)
        assert c.etat == "fermee"


def test_un_parasite_n_est_pas_un_appui(porte, controleur):
    porte.appuyer(0.01)
    porte.avancer(5)
    assert controleur.etat == "fermee"


def test_un_bouton_coince_a_la_mise_sous_tension_ne_fait_rien_avant_d_etre_relache(porte, controleur):
    porte.enfoncer()
    porte.redemarrer()
    porte.avancer(60)
    assert controleur.lire("defauts") == 0, "l’apprentissage n’est pas oublié"
    porte.relacher()
    porte.avancer(5)
    assert controleur.etat == "fermee"
    porte.appuyer(COURT_S)
    assert controleur.etat == "en_mouvement"


# Appui long


def test_un_appui_long_acquitte_un_defaut_verrouille(porte, controleur):
    porte.poser_obstacle(OBSTACLE_MM)
    porte.appuyer(COURT_S)
    porte.avancer(COURSE_S)
    assert controleur.lire("defauts") == OBSTACLE
    position = porte.position_mm
    porte.appuyer(LONG_S)
    assert controleur.lire("defauts") == 0
    porte.avancer(COURSE_S)
    assert porte.position_mm == position, "acquitter ne relance pas la porte"


def test_un_appui_long_ne_fait_que_cela(porte, controleur):
    porte.appuyer(LONG_S)
    porte.avancer(COURSE_S)
    assert controleur.etat == "fermee"
    porte.debrayer()
    porte.appuyer(LONG_S)
    assert controleur.lire("defauts") == DEBRAYEE


def test_un_appui_long_n_apprend_rien_a_une_porte_neuve():
    with PorteSimulee(neuve=True) as porte:
        porte.appuyer(LONG_S)
        porte.avancer(COURSE_S)
        assert porte.position_mm == 0
        assert Controleur(porte).lire("defauts") == A_APPRENDRE


# Appui de 10 s


def test_un_appui_de_10_s_oublie_l_apprentissage_et_garde_les_reglages(porte, controleur):
    controleur.ecrire("latitude", 45_000_000)
    controleur.ecrire("delai_perte_contact", 25)
    reglages = [n for n, l in REGISTRES.items() if l["table"] == "maintien" and n != "heure"]
    avant = {n: controleur.lire(n) for n in reglages}

    porte.appuyer(OUBLI_S)
    assert controleur.lire("defauts") == A_APPRENDRE
    porte.redemarrer()
    assert controleur.lire("defauts") == A_APPRENDRE, "oublié pour de bon"
    assert {n: controleur.lire(n) for n in reglages} == avant
    porte.avancer(COURSE_S)
    assert porte.position_mm == 0, "relâcher le bouton ne lance pas l’apprentissage"

    porte.appuyer(COURT_S)
    porte.avancer(APPRENTISSAGE_S)
    assert controleur.lire("defauts") == 0


def test_l_oubli_vient_a_10_s_sans_attendre_le_relachement(porte, controleur):
    porte.enfoncer()
    porte.avancer(9.5)
    assert controleur.lire("defauts") == 0
    porte.avancer(1)
    assert controleur.lire("defauts") == A_APPRENDRE


def test_un_appui_de_10_s_arrete_une_porte_en_mouvement(porte, controleur):
    controleur.commander("ouvrir")
    porte.appuyer(OUBLI_S)
    position = porte.position_mm
    assert 0 < position < porte.course_mm
    porte.avancer(COURSE_S)
    assert porte.position_mm == position


def test_un_appui_de_10_s_ne_leve_pas_un_defaut_verrouille(porte, controleur):
    porte.poser_obstacle(OBSTACLE_MM)
    porte.appuyer(COURT_S)
    porte.avancer(COURSE_S)
    porte.appuyer(OUBLI_S)
    assert controleur.lire("defauts") == OBSTACLE | A_APPRENDRE
