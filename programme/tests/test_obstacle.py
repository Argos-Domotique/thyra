"""Ce que fait la porte quand quelque chose la retient, ou qu’un capteur se tait."""

import pytest

from controleur import Controleur, Refus
from simulee.porte import PorteSimulee

BLOQUEE = 1 << 0
OBSTACLE = 1 << 1
DEBRAYEE = 1 << 2

COURSE_S = 40  # une course normale de la porte de 350, un peu majorée
PAUSE_S = 60
SERIE_S = 600  # bien plus que trois essais
OBSTACLE_MM = 150


@pytest.fixture
def ouverte():
    with PorteSimulee(ouverte=True) as p:
        yield p


def avancer_jusqu_a(porte, condition, *, au_plus_s: float = SERIE_S) -> float:
    """Le temps passé, en secondes, jusqu’à ce que la condition soit vraie."""
    for dixiemes in range(round(au_plus_s * 10)):
        if condition():
            return dixiemes / 10
        porte.avancer(0.1)
    raise AssertionError(f"rien après {au_plus_s} s")


def essais(porte, duree_s: float) -> int:
    """Combien de fois le vantail vient buter sur l’obstacle pendant cette durée."""
    nombre, contre = 0, False
    for _ in range(round(duree_s * 10)):
        porte.avancer(0.1)
        touche = porte.position_mm == pytest.approx(OBSTACLE_MM, abs=0.01)
        nombre += touche and not contre
        contre = touche
    return nombre


# En fermeture


def test_un_obstacle_en_fermeture_fait_reculer_la_porte_puis_reessayer_une_minute_plus_tard(ouverte):
    c = Controleur(ouverte)
    ouverte.poser_obstacle(OBSTACLE_MM)
    c.commander("fermer")
    avancer_jusqu_a(ouverte, lambda: ouverte.position_mm == pytest.approx(OBSTACLE_MM))
    avancer_jusqu_a(ouverte, lambda: ouverte.position_mm > OBSTACLE_MM + 5, au_plus_s=2)
    avancer_jusqu_a(ouverte, lambda: c.etat == "ouverte", au_plus_s=COURSE_S)
    assert c.lire("defauts") == 0
    pause = avancer_jusqu_a(ouverte, lambda: c.etat == "en_mouvement")
    assert pause == pytest.approx(PAUSE_S, abs=0.3)


def test_apres_trois_essais_la_porte_reste_ou_elle_est_obstacle_verrouille(ouverte):
    c = Controleur(ouverte)
    ouverte.poser_obstacle(OBSTACLE_MM)
    c.commander("fermer")
    assert essais(ouverte, SERIE_S) == 3
    assert c.etat == "alarme"
    assert c.lire("defauts") == OBSTACLE
    assert ouverte.position_mm == pytest.approx(OBSTACLE_MM, abs=0.2)
    ouverte.retirer_obstacle()
    ouverte.avancer(3600)
    assert c.lire("defauts") == OBSTACLE, "verrouillé, même une fois l’obstacle parti"
    assert ouverte.position_mm == pytest.approx(OBSTACLE_MM, abs=0.2)


def test_un_obstacle_retire_avant_la_fin_des_essais_laisse_la_porte_se_fermer(ouverte):
    c = Controleur(ouverte)
    ouverte.poser_obstacle(OBSTACLE_MM)
    c.commander("fermer")
    for _ in range(2):
        avancer_jusqu_a(ouverte, lambda: c.etat == "en_mouvement")
        avancer_jusqu_a(ouverte, lambda: c.etat == "ouverte")
    ouverte.retirer_obstacle()
    ouverte.avancer(PAUSE_S + COURSE_S)
    assert c.etat == "fermee"
    assert c.lire("defauts") == 0
    assert c.lire("dernier_defaut") == 0


def test_une_fermeture_reussie_rend_ses_trois_essais_a_la_suivante(ouverte):
    c = Controleur(ouverte)
    ouverte.poser_obstacle(OBSTACLE_MM)
    c.commander("fermer")
    avancer_jusqu_a(ouverte, lambda: c.etat == "ouverte")
    ouverte.retirer_obstacle()
    ouverte.avancer(PAUSE_S + COURSE_S)
    assert c.etat == "fermee"
    c.commander("ouvrir")
    ouverte.avancer(COURSE_S)
    ouverte.poser_obstacle(OBSTACLE_MM)
    c.commander("fermer")
    assert essais(ouverte, SERIE_S) == 3


def test_repeter_fermer_n_ajoute_pas_d_essai_et_n_abrege_pas_la_minute(ouverte):
    c = Controleur(ouverte)
    ouverte.poser_obstacle(OBSTACLE_MM)
    nombre = 0
    while c.lire("defauts") == 0:
        c.commander("fermer")
        nombre += essais(ouverte, 5)
        assert nombre <= 3
    assert nombre == 3


@pytest.mark.parametrize("commande", ["ouvrir", "arreter"])
def test_une_autre_commande_pendant_la_minute_annule_les_essais(ouverte, commande):
    c = Controleur(ouverte)
    ouverte.poser_obstacle(OBSTACLE_MM)
    c.commander("fermer")
    avancer_jusqu_a(ouverte, lambda: c.etat == "ouverte")
    c.commander(commande)
    assert essais(ouverte, SERIE_S) == 0
    assert c.etat == "ouverte"


def test_arreter_pendant_le_recul_arrete_la_porte_pour_de_bon(ouverte):
    c = Controleur(ouverte)
    ouverte.poser_obstacle(OBSTACLE_MM)
    c.commander("fermer")
    avancer_jusqu_a(ouverte, lambda: ouverte.position_mm == pytest.approx(OBSTACLE_MM))
    avancer_jusqu_a(ouverte, lambda: ouverte.position_mm > OBSTACLE_MM + 5)
    c.commander("arreter")
    position = ouverte.position_mm
    ouverte.avancer(SERIE_S)
    assert ouverte.position_mm == pytest.approx(position, abs=0.2)


def test_ouvrir_pendant_le_recul_mene_a_ouverte_sans_nouvel_essai(ouverte):
    c = Controleur(ouverte)
    ouverte.poser_obstacle(OBSTACLE_MM)
    c.commander("fermer")
    avancer_jusqu_a(ouverte, lambda: ouverte.position_mm == pytest.approx(OBSTACLE_MM))
    avancer_jusqu_a(ouverte, lambda: ouverte.position_mm > OBSTACLE_MM + 5)
    c.commander("ouvrir")
    assert essais(ouverte, SERIE_S) == 0
    assert c.etat == "ouverte"


def test_un_obstacle_pendant_le_recul_est_un_obstacle_en_ouverture(ouverte):
    c = Controleur(ouverte)
    ouverte.poser_obstacle(OBSTACLE_MM)
    c.commander("fermer")
    avancer_jusqu_a(ouverte, lambda: ouverte.position_mm == pytest.approx(OBSTACLE_MM))
    avancer_jusqu_a(ouverte, lambda: ouverte.position_mm > OBSTACLE_MM + 5)
    ouverte.poser_obstacle(OBSTACLE_MM + 50)
    ouverte.avancer(COURSE_S)
    assert c.lire("defauts") == OBSTACLE
    assert ouverte.position_mm == pytest.approx(OBSTACLE_MM + 50, abs=0.2)


# En ouverture


def test_un_obstacle_en_ouverture_arrete_la_porte(porte, controleur):
    porte.poser_obstacle(OBSTACLE_MM)
    controleur.commander("ouvrir")
    avancer_jusqu_a(porte, lambda: porte.position_mm == pytest.approx(OBSTACLE_MM))
    porte.avancer(1)
    assert controleur.etat == "alarme"
    assert controleur.lire("defauts") == OBSTACLE
    assert controleur.lire("courant") == 0
    porte.avancer(SERIE_S)
    assert porte.position_mm == pytest.approx(OBSTACLE_MM)


@pytest.mark.parametrize("allure", [{"courant_ma": 260}, {"vitesse": 0.3}], ids=["courant", "vitesse"])
def test_le_courant_ou_la_vitesse_suffit_a_trahir_un_obstacle(porte, controleur, allure):
    controleur.commander("ouvrir")
    porte.avancer(5)
    assert controleur.etat == "en_mouvement"
    porte.changer_allure(**allure)
    porte.avancer(1)
    assert controleur.lire("defauts") == OBSTACLE


def test_un_vantail_un_peu_freine_n_est_pas_un_obstacle(porte, controleur):
    porte.changer_allure(vitesse=0.8, courant_ma=150)
    controleur.commander("ouvrir")
    porte.avancer(1.4 * COURSE_S)
    assert controleur.etat == "ouverte"


# Bloquée


@pytest.mark.parametrize("commande, depart_ouvert", [("ouvrir", False), ("fermer", True)])
def test_une_course_trop_longue_arrete_la_porte_bloquee(commande, depart_ouvert):
    with PorteSimulee(ouverte=depart_ouvert) as porte:
        c = Controleur(porte)
        porte.changer_allure(vitesse=0.6)
        c.commander(commande)
        normale_s = (porte.course_mm - 2) / 10.472  # à la vitesse du moteur, d’un capteur à l’autre
        duree = avancer_jusqu_a(porte, lambda: c.etat == "alarme")
        assert duree == pytest.approx(1.5 * normale_s, abs=0.3)
        assert c.lire("defauts") == BLOQUEE
        position = porte.position_mm
        porte.avancer(SERIE_S)
        assert porte.position_mm == pytest.approx(position, abs=0.2)


@pytest.mark.parametrize("commande, depart_ouvert, capteur",
                         [("ouvrir", False, "ouverte"), ("fermer", True, "fermee")])
def test_un_capteur_muet_arrete_la_porte_bloquee(commande, depart_ouvert, capteur):
    with PorteSimulee(ouverte=depart_ouvert) as porte:
        c = Controleur(porte)
        porte.taire_capteur(capteur)
        c.commander(commande)
        porte.avancer(COURSE_S)
        assert c.etat == "alarme"
        assert c.lire("defauts") == BLOQUEE
        arrivee = porte.position_mm
        porte.avancer(SERIE_S)
        assert porte.position_mm == arrivee, "un capteur muet n’est pas un obstacle : pas de recul"


# Débrayée


def test_debrayer_pendant_la_minute_annule_les_essais(ouverte):
    c = Controleur(ouverte)
    ouverte.poser_obstacle(OBSTACLE_MM)
    c.commander("fermer")
    avancer_jusqu_a(ouverte, lambda: c.etat == "ouverte")
    ouverte.debrayer()
    ouverte.avancer(1)
    assert c.lire("defauts") == DEBRAYEE
    with pytest.raises(Refus) as refus:
        c.commander("fermer")
    assert refus.value.code == 4
    ouverte.rembrayer()
    ouverte.avancer(1)
    assert c.lire("defauts") == 0
    assert essais(ouverte, SERIE_S) == 0
    assert c.etat == "ouverte"


def test_un_vantail_pousse_a_la_main_ne_trompe_pas_la_porte(porte, controleur):
    """Débrayé, le codeur ne suit plus : l’ancienne position ne dit plus rien."""
    porte.debrayer()
    porte.avancer(1)
    porte.pousser(300)
    porte.rembrayer()
    porte.avancer(1)
    porte.poser_obstacle(OBSTACLE_MM)
    controleur.commander("fermer")
    avancer_jusqu_a(porte, lambda: controleur.etat == "ouverte")
    assert controleur.lire("defauts") == 0


# Acquitter


def test_un_defaut_verrouille_refuse_les_commandes_jusqu_a_acquitter(porte, controleur):
    porte.poser_obstacle(OBSTACLE_MM)
    controleur.commander("ouvrir")
    porte.avancer(COURSE_S)
    for commande in ("ouvrir", "fermer"):
        with pytest.raises(Refus) as refus:
            controleur.commander(commande)
        assert refus.value.code == 4
    porte.retirer_obstacle()
    controleur.commander("acquitter")
    assert controleur.lire("defauts") == 0
    controleur.commander("ouvrir")
    porte.avancer(COURSE_S)
    assert controleur.etat == "ouverte"


def test_un_obstacle_toujours_la_revient_apres_acquitter(porte, controleur):
    porte.poser_obstacle(OBSTACLE_MM)
    controleur.commander("ouvrir")
    porte.avancer(COURSE_S)
    controleur.commander("acquitter")
    assert controleur.lire("defauts") == 0
    controleur.commander("ouvrir")
    porte.avancer(2)
    assert controleur.lire("defauts") == OBSTACLE


def test_un_capteur_toujours_muet_revient_apres_acquitter(porte, controleur):
    porte.taire_capteur("ouverte")
    controleur.commander("ouvrir")
    porte.avancer(COURSE_S)
    controleur.commander("acquitter")
    assert controleur.lire("defauts") == 0
    controleur.commander("ouvrir")
    porte.avancer(2)
    assert controleur.lire("defauts") == BLOQUEE
    porte.taire_capteur("ouverte", False)
    controleur.commander("acquitter")
    porte.avancer(1)
    assert controleur.etat == "ouverte"


def test_acquitter_ne_leve_pas_debrayee(porte, controleur):
    porte.debrayer()
    porte.avancer(1)
    controleur.commander("acquitter")
    assert controleur.lire("defauts") == DEBRAYEE
