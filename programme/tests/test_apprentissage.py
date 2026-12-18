"""Une porte neuve apprend sa course au bouton, et ne bouge pas avant."""

import pytest

from controleur import Controleur, Refus
from simulee.porte import COURSE_AU_DELA_DU_PASSAGE_MM, PorteSimulee

BLOQUEE = 1 << 0
OBSTACLE = 1 << 1
DEBRAYEE = 1 << 2
A_APPRENDRE = 1 << 5

VITESSE_MM_S = 10.472  # celle du moteur, à pleine allure
APPRENTISSAGE_S = 400  # plus que l’aller-retour lent de la porte de 400
COURSE_S = 60


def neuve(**options) -> PorteSimulee:
    return PorteSimulee(neuve=True, **options)


def apprendre(porte) -> None:
    porte.appuyer(0.3)
    porte.avancer(APPRENTISSAGE_S)


def test_une_porte_neuve_est_en_alarme_et_ne_bouge_jamais_d_elle_meme():
    with neuve() as porte:
        c = Controleur(porte)
        assert c.etat == "alarme"
        assert c.lire("defauts") == A_APPRENDRE
        porte.avancer(24 * 3600)
        assert porte.position_mm == 0
        assert c.lire("courant") == 0


def test_une_porte_neuve_refuse_ouvrir_et_fermer_en_modbus():
    with neuve() as porte:
        c = Controleur(porte)
        for commande in ("ouvrir", "fermer"):
            with pytest.raises(Refus) as refus:
                c.commander(commande)
            assert refus.value.code == 4
        c.commander("acquitter")
        porte.avancer(60)
        assert porte.position_mm == 0
        assert c.lire("defauts") == A_APPRENDRE


@pytest.mark.parametrize("passage_mm", [350, 400])
@pytest.mark.parametrize("rangement", ["gauche", "droite"])
@pytest.mark.parametrize("depart", [0, 0.5, 1], ids=["fermee", "au milieu", "ouverte"])
def test_un_appui_court_apprend_la_course(passage_mm, rangement, depart):
    course_mm = passage_mm + COURSE_AU_DELA_DU_PASSAGE_MM
    with neuve(course_mm=course_mm, rangement=rangement, position_mm=depart * course_mm) as porte:
        c = Controleur(porte)
        apprendre(porte)
        assert c.lire("defauts") == 0
        assert c.etat in ("ouverte", "fermee")
        for commande, arrivee, position in [("fermer", "fermee", 0), ("ouvrir", "ouverte", course_mm),
                                            ("fermer", "fermee", 0)]:
            c.commander(commande)
            porte.avancer(COURSE_S)
            assert c.etat == arrivee
            assert porte.position_mm == pytest.approx(position, abs=2)


def test_l_apprentissage_parcourt_toute_la_course_deux_fois_et_lentement():
    with neuve() as porte:
        c = Controleur(porte)
        porte.appuyer(0.3)
        positions = [porte.position_mm]
        while c.lire("defauts") == A_APPRENDRE:
            porte.avancer(0.1)
            positions.append(porte.position_mm)
            assert len(positions) < 10 * APPRENTISSAGE_S
        assert max(positions) == pytest.approx(porte.course_mm, abs=2)
        assert c.etat == "fermee"
        plus_vite = max(abs(b - a) for a, b in zip(positions, positions[1:])) / 0.1
        assert plus_vite < 0.6 * VITESSE_MM_S


@pytest.mark.parametrize("rangement", ["gauche", "droite"])
def test_la_duree_apprise_est_celle_d_une_course_a_pleine_allure(rangement):
    with neuve(rangement=rangement) as porte:
        c = Controleur(porte)
        apprendre(porte)
        porte.changer_allure(vitesse=0.6)
        c.commander("ouvrir")
        normale_s = (porte.course_mm - 2) / VITESSE_MM_S
        porte.avancer(1.5 * normale_s - 2)
        assert c.etat == "en_mouvement"
        porte.avancer(4)
        assert c.lire("defauts") == BLOQUEE


def test_la_longueur_apprise_distingue_un_capteur_muet_d_un_obstacle():
    with neuve() as porte:
        c = Controleur(porte)
        apprendre(porte)
        porte.taire_capteur("ouverte")
        c.commander("ouvrir")
        porte.avancer(COURSE_S)
        assert c.lire("defauts") == BLOQUEE


# Ce qui arrête l’apprentissage


@pytest.mark.parametrize("rangement", ["gauche", "droite"])
@pytest.mark.parametrize("depart_mm", [0, 250, 392])
def test_un_obstacle_arrete_l_apprentissage(rangement, depart_mm):
    with neuve(rangement=rangement, position_mm=depart_mm) as porte:
        c = Controleur(porte)
        porte.poser_obstacle(150)
        apprendre(porte)
        assert c.lire("defauts") == OBSTACLE | A_APPRENDRE
        assert porte.position_mm == pytest.approx(150, abs=0.2)
        position = porte.position_mm
        porte.avancer(3600)
        assert porte.position_mm == position


def test_un_obstacle_au_retour_arrete_l_apprentissage():
    with neuve() as porte:
        c = Controleur(porte)
        porte.appuyer(0.3)
        while porte.position_mm < 300:
            porte.avancer(0.1)
        porte.poser_obstacle(150)
        porte.avancer(APPRENTISSAGE_S)
        assert c.lire("defauts") == OBSTACLE | A_APPRENDRE
        assert porte.position_mm == pytest.approx(150, abs=0.2)


def test_un_vantail_coince_sur_son_capteur_arrete_l_apprentissage():
    with neuve() as porte:
        c = Controleur(porte)
        porte.poser_obstacle(0.5)
        apprendre(porte)
        assert c.lire("defauts") == OBSTACLE | A_APPRENDRE


@pytest.mark.parametrize("muets", [["ouverte"], ["fermee"], ["ouverte", "fermee"]])
@pytest.mark.parametrize("depart_mm", [0, 200, 392])
def test_un_capteur_muet_arrete_l_apprentissage(muets, depart_mm):
    with neuve(position_mm=depart_mm) as porte:
        c = Controleur(porte)
        for nom in muets:
            porte.taire_capteur(nom)
        apprendre(porte)
        assert c.lire("courant") == 0
        assert c.lire("defauts") & A_APPRENDRE
        assert c.lire("defauts") & (BLOQUEE | OBSTACLE)


def test_un_capteur_introuvable_dans_la_duree_de_la_plus_longue_course_bloque_la_porte():
    # Le pignon entraîne un vantail qui n’arrive jamais : plus long que toute porte.
    with neuve(course_mm=2000) as porte:
        c = Controleur(porte)
        porte.appuyer(0.3)
        plus_longue_s = 642 / VITESSE_MM_S * 2 * 1.5  # à demi-allure
        porte.avancer(plus_longue_s - 5)
        assert c.lire("defauts") == A_APPRENDRE
        assert c.lire("courant") > 0
        porte.avancer(10)
        assert c.lire("defauts") == BLOQUEE | A_APPRENDRE
        assert c.lire("courant") == 0


def test_debrayer_arrete_l_apprentissage():
    with neuve() as porte:
        c = Controleur(porte)
        porte.appuyer(0.3)
        porte.avancer(10)
        porte.debrayer()
        porte.avancer(1)
        assert c.lire("defauts") == DEBRAYEE | A_APPRENDRE
        porte.rembrayer()
        position = porte.position_mm
        porte.avancer(APPRENTISSAGE_S)
        assert porte.position_mm == position
        assert c.lire("defauts") == A_APPRENDRE


def test_arreter_en_modbus_arrete_l_apprentissage():
    with neuve() as porte:
        c = Controleur(porte)
        porte.appuyer(0.3)
        porte.avancer(10)
        c.commander("arreter")
        position = porte.position_mm
        porte.avancer(APPRENTISSAGE_S)
        assert porte.position_mm == pytest.approx(position, abs=0.2)
        assert c.lire("defauts") == A_APPRENDRE


def test_l_apprentissage_manque_se_reprend_apres_acquittement():
    with neuve() as porte:
        c = Controleur(porte)
        porte.poser_obstacle(150)
        apprendre(porte)
        porte.retirer_obstacle()
        c.commander("acquitter")
        apprendre(porte)
        assert c.lire("defauts") == 0


# Redémarrage


@pytest.mark.parametrize("rangement", ["gauche", "droite"])
def test_l_apprentissage_survit_a_un_redemarrage(rangement):
    with neuve(rangement=rangement) as porte:
        c = Controleur(porte)
        apprendre(porte)
        porte.redemarrer()
        assert c.lire("defauts") == 0
        assert c.etat == "fermee"
        c.commander("ouvrir")
        porte.avancer(COURSE_S)
        assert c.etat == "ouverte"


def test_un_apprentissage_interrompu_par_un_redemarrage_est_a_refaire():
    with neuve() as porte:
        c = Controleur(porte)
        porte.appuyer(0.3)
        porte.avancer(100)
        porte.redemarrer()
        position = porte.position_mm
        porte.avancer(APPRENTISSAGE_S)
        assert porte.position_mm == position
        assert c.lire("defauts") == A_APPRENDRE


def test_les_reglages_survivent_a_un_redemarrage(porte, controleur):
    controleur.ecrire("delai_perte_contact", 25)
    porte.avancer(1)
    porte.redemarrer()
    assert controleur.lire("delai_perte_contact") == 25
