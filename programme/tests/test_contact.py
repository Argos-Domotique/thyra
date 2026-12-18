"""Ce que fait une porte sans contact : contact perdu, ou porte autonome."""

import pytest

from controleur import REGISTRES, Controleur, Refus, sceller
from simulee.porte import PorteSimulee
from test_soleil import HEURE_S, fermee, instant, ouverte, porte_au_soleil

CONTACT_PERDU = 1 << 4
A_APPRENDRE = 1 << 5
HEURE_INCONNUE = 1 << 6
DEBRAYEE = 1 << 2

JAMAIS, CREPUSCULE, TOUT_DE_SUITE = 0, 1, 2
RESTER = 2
DELAI_S = 600  # le réglage d’usine
COURSE_S = 60
COURT_S = 0.3
OUBLI_S = 10.5

# Paris, 15 octobre 2027 : lever à 06:10, crépuscule civil à 17:33 (test_soleil.py).
JOUR = "2027-10-15"
MIDI = instant(JOUR, "12:00")
SOIR = instant(JOUR, "17:00")
NUIT = instant(JOUR, "21:00")
AVANT_LE_LEVER = instant(JOUR, "05:30")


def a_paris(heure_utc: int, *, ouverte: bool = True, fermer: int = CREPUSCULE, ouvrir: int = 0) -> PorteSimulee:
    return porte_au_soleil("Paris", heure_utc, ouverte=ouverte, fermer=fermer, ouvrir=ouvrir)


# Contact perdu


def test_le_contact_est_perdu_apres_le_delai_regle(porte, controleur):
    for delai_min in (10, 3):
        controleur.ecrire("delai_perte_contact", delai_min)
        porte.avancer(delai_min * 60 - 1)
        assert porte.lire("defauts") == 0
        porte.avancer(2)
        assert porte.lire("defauts") == CONTACT_PERDU
        assert porte.led == "orange"


def test_une_trame_valide_leve_le_contact_perdu_et_relance_le_delai(porte, controleur):
    controleur.lire("etat")
    porte.avancer(DELAI_S + 1)
    assert porte.lire("defauts") == CONTACT_PERDU
    assert controleur.lire("defauts") == 0, "la trame qui le lit l’a déjà levé"
    assert controleur.lire("dernier_defaut") == 5
    porte.avancer(DELAI_S - 1)
    assert porte.lire("defauts") == 0


def test_une_demande_refusee_est_quand_meme_une_trame_valide(porte, controleur):
    with pytest.raises(Refus):
        controleur.demander(0x2B, b"")
    porte.avancer(DELAI_S + 1)
    assert porte.lire("defauts") == CONTACT_PERDU
    with pytest.raises(Refus):
        controleur.demander(0x2B, b"")
    assert porte.lire("defauts") == 0


@pytest.mark.parametrize("trame", [
    sceller(bytes([2, 4, 0, 10, 0, 1])),  # à une autre porte
    sceller(bytes([0, 4, 0, 10, 0, 1])),  # à toutes
    sceller(bytes([1, 4, 0, 10, 0, 1]))[:-1] + b"\xff",  # abîmée
])
def test_une_trame_fausse_ou_pour_une_autre_ne_compte_pas(porte, controleur, trame):
    assert porte.echanger(trame) == b""
    porte.avancer(2 * DELAI_S)
    assert porte.lire("defauts") == 0, "aucun contrôleur ne lui a parlé"

    controleur.lire("etat")
    porte.avancer(DELAI_S - 10)
    porte.echanger(trame)
    porte.avancer(20)
    assert porte.lire("defauts") == CONTACT_PERDU


def test_la_porte_se_souvient_du_controleur_apres_un_redemarrage(porte, controleur):
    controleur.lire("etat")
    porte.avancer(1)
    porte.redemarrer()
    porte.avancer(DELAI_S - 1)
    assert porte.lire("defauts") == 0, "il a le temps de se manifester"
    porte.avancer(2)
    assert porte.lire("defauts") == CONTACT_PERDU


# Porte autonome


def test_une_porte_autonome_ne_perd_jamais_le_contact(porte):
    porte.regler(delai_perte_contact=1)
    porte.avancer(48 * HEURE_S)
    porte.redemarrer()
    porte.avancer(HEURE_S)
    assert porte.lire("defauts") == 0
    assert porte.lire("compteur_evenements") == 0


def test_l_appui_de_10_s_fait_oublier_le_controleur(porte, controleur):
    controleur.lire("etat")
    porte.avancer(DELAI_S + 1)
    porte.appuyer(OUBLI_S)
    assert porte.lire("defauts") == A_APPRENDRE
    porte.redemarrer()
    porte.avancer(2 * DELAI_S)
    assert porte.lire("defauts") == A_APPRENDRE, "oublié pour de bon"


# Sans contact : fermer et ouvrir seule


@pytest.fixture(params=["autonome", "contact perdu"])
def perdre(request):
    """Met une porte sans contact, des deux façons."""
    def _perdre(porte):
        if request.param == "contact perdu":
            Controleur(porte).lire("etat")
            porte.avancer(DELAI_S)
    return _perdre


@pytest.mark.parametrize("depart", [True, False])
def test_reglage_d_usine_la_porte_ne_fait_rien(perdre, depart):
    with PorteSimulee(ouverte=depart, heure_utc=MIDI) as porte:
        perdre(porte)
        avant = porte.position_mm
        for _ in range(48):
            porte.avancer(HEURE_S)
            assert porte.position_mm == avant


def test_au_crepuscule_la_porte_ferme_puis_reste_fermee_au_lever(perdre):
    with a_paris(SOIR) as porte:
        perdre(porte)
        porte.avancer(60)
        assert ouverte(porte)
        porte.avancer(HEURE_S)
        assert fermee(porte)
        porte.avancer(18 * HEURE_S)
        assert fermee(porte), "« ouvrir au lever » n’est pas réglé"


def test_au_lever_la_porte_ouvre_puis_reste_ouverte_au_crepuscule(perdre):
    with a_paris(AVANT_LE_LEVER, ouverte=False, fermer=JAMAIS, ouvrir=1) as porte:
        perdre(porte)
        porte.avancer(60)
        assert fermee(porte)
        porte.avancer(HEURE_S)
        assert ouverte(porte)
        porte.avancer(15 * HEURE_S)
        assert ouverte(porte), "« fermer » est réglé sur jamais"


def test_la_porte_suit_le_soleil_plusieurs_jours(perdre):
    with a_paris(MIDI, ouvrir=1) as porte:
        perdre(porte)
        for _ in range(3):
            porte.avancer(12 * HEURE_S)
            assert fermee(porte)
            porte.avancer(12 * HEURE_S)
            assert ouverte(porte)


def test_tout_de_suite_la_porte_ferme_en_plein_jour_sans_coordonnees(perdre):
    with PorteSimulee(ouverte=True, heure_utc=MIDI) as porte:
        porte.regler(perte_contact_fermer=TOUT_DE_SUITE)
        perdre(porte)
        porte.avancer(COURSE_S)
        assert fermee(porte)


def test_tant_que_le_controleur_parle_la_porte_ne_fait_rien_seule():
    for reglages in ({"fermer": CREPUSCULE, "ouvrir": 1}, {"fermer": TOUT_DE_SUITE}):
        with a_paris(SOIR, **reglages) as porte:
            c = Controleur(porte)
            for _ in range(16 * 12):
                c.lire("etat")
                porte.avancer(300)
                assert ouverte(porte)


def test_un_controleur_qui_revient_reprend_la_main():
    with a_paris(NUIT) as porte:
        c = Controleur(porte)
        c.lire("etat")
        porte.avancer(DELAI_S + COURSE_S)
        assert fermee(porte)
        c.commander("ouvrir")
        porte.avancer(COURSE_S)
        assert c.etat == "ouverte"


def test_contact_perdu_en_pleine_nuit_la_porte_ferme_tout_de_suite():
    with a_paris(NUIT) as porte:
        Controleur(porte).lire("etat")
        porte.avancer(DELAI_S - 5)
        assert ouverte(porte)
        porte.avancer(COURSE_S)
        assert fermee(porte)


def test_contact_perdu_en_plein_jour_la_porte_n_ouvre_pas():
    """Quelqu’un, ou le contrôleur, l’a fermée : elle n’ouvre qu’au lever suivant."""
    with a_paris(MIDI, ouverte=False, ouvrir=1) as porte:
        Controleur(porte).lire("etat")
        porte.avancer(2 * HEURE_S)
        assert fermee(porte)


# Le geste humain


def test_rouverte_au_bouton_la_porte_reste_ouverte_jusqu_au_crepuscule_suivant(perdre):
    with a_paris(NUIT) as porte:
        perdre(porte)
        porte.avancer(COURSE_S)
        assert fermee(porte)
        porte.appuyer(COURT_S)
        porte.avancer(COURSE_S)
        assert ouverte(porte)
        porte.avancer(19 * HEURE_S)
        assert ouverte(porte), "16 h le lendemain"
        porte.avancer(3 * HEURE_S)
        assert fermee(porte)


def test_arretee_au_bouton_pendant_sa_fermeture_la_porte_ne_repart_pas(perdre):
    with a_paris(NUIT) as porte:
        perdre(porte)
        porte.avancer(10)
        porte.appuyer(COURT_S)
        arretee = porte.position_mm
        assert 0 < arretee < porte.course_mm
        porte.avancer(HEURE_S)
        assert porte.position_mm == arretee


def test_sans_contact_l_appui_court_ferme_une_porte_ouverte():
    """« Contact perdu » met la porte en alarme ; le bouton sait quand même où elle est."""
    with PorteSimulee(ouverte=True) as porte:
        Controleur(porte).lire("etat")
        porte.avancer(1)
        porte.redemarrer()
        porte.avancer(DELAI_S + 1)
        assert porte.lire("defauts") == CONTACT_PERDU
        porte.appuyer(COURT_S)
        porte.avancer(COURSE_S)
        assert fermee(porte)


# Quand la porte ne peut pas bouger


def test_une_fermeture_empechee_se_fait_des_que_possible(perdre):
    with a_paris(SOIR) as porte:
        perdre(porte)
        porte.debrayer()
        porte.avancer(HEURE_S)
        assert ouverte(porte)
        porte.rembrayer()
        porte.avancer(COURSE_S)
        assert fermee(porte)


def test_une_ouverture_empechee_ne_se_fait_plus_la_nuit_venue():
    with a_paris(AVANT_LE_LEVER, ouverte=False, fermer=JAMAIS, ouvrir=1) as porte:
        porte.debrayer()
        porte.avancer(15 * HEURE_S)
        porte.rembrayer()
        porte.avancer(HEURE_S)
        assert fermee(porte)


def test_une_fermeture_empechee_ne_se_fait_plus_le_jour_venu():
    with a_paris(SOIR) as porte:
        porte.debrayer()
        porte.avancer(19 * HEURE_S)
        porte.rembrayer()
        porte.avancer(HEURE_S)
        assert ouverte(porte), "13 h le lendemain"


def test_apprendre_sa_course_la_nuit_ne_referme_pas_la_porte_ensuite():
    """L’appui court qui lance l’apprentissage est un geste humain, respecté comme les autres."""
    with PorteSimulee(neuve=True, ouverte=True) as porte:
        porte.regler(perte_contact_fermer=TOUT_DE_SUITE)
        porte.avancer(1)
        porte.appuyer(COURT_S)
        porte.avancer(400)
        assert porte.lire("defauts") == 0
        porte.avancer(HEURE_S)
        assert ouverte(porte)


def test_une_porte_neuve_ne_bouge_pas_d_elle_meme():
    with PorteSimulee(neuve=True, ouverte=True) as porte:
        porte.regler(perte_contact_fermer=TOUT_DE_SUITE)
        porte.avancer(HEURE_S)
        assert ouverte(porte)


def test_une_porte_qui_vient_d_oublier_sa_course_ne_bouge_pas_d_elle_meme(porte):
    """L’oubli rend la porte sans contrôleur, mais aussi sans course : elle ne ferme pas seule."""
    c = Controleur(porte)
    c.ecrire("perte_contact_fermer", TOUT_DE_SUITE)
    c.commander("ouvrir")
    porte.avancer(COURSE_S)
    position = porte.position_mm
    porte.appuyer(OUBLI_S)
    porte.avancer(COURSE_S)
    assert c.lire("defauts") == A_APPRENDRE
    assert porte.position_mm == position


def test_un_obstacle_suit_les_memes_regles_que_sur_commande(perdre):
    with a_paris(NUIT) as porte:
        porte.poser_obstacle(150)
        perdre(porte)
        porte.avancer(600)
        assert porte.lire("defauts") & 1 << 1
        assert porte.position_mm == 150


# Heure inconnue


def test_heure_inconnue_seulement_si_un_reglage_utilise_le_soleil(porte):
    porte.perdre_l_heure()
    porte.avancer(1)
    assert porte.lire("defauts") == 0, "réglages d’usine, sans coordonnées"
    porte.regler(perte_contact_fermer=TOUT_DE_SUITE)
    assert porte.lire("defauts") == 0

    # Situées, les valeurs d’usine ferment en coupure à la tombée de la nuit.
    porte.regler(latitude=48_850_000, longitude=2_350_000)
    assert porte.lire("defauts") == HEURE_INCONNUE
    porte.regler(en_coupure=RESTER)
    assert porte.lire("defauts") == 0
    for reglage in ("perte_contact_fermer", "perte_contact_ouvrir_au_lever"):
        porte.regler(perte_contact_fermer=JAMAIS, perte_contact_ouvrir_au_lever=0)
        assert porte.lire("defauts") == 0
        porte.regler(**{reglage: 1})
        assert porte.lire("defauts") == HEURE_INCONNUE
    porte.avancer(1)
    assert porte.led == "orange"


def test_ecrire_l_heure_leve_l_heure_inconnue():
    with a_paris(MIDI) as porte:
        c = Controleur(porte)
        porte.perdre_l_heure()
        porte.avancer(1)
        assert c.lire("defauts") == HEURE_INCONNUE
        c.ecrire("heure", MIDI)
        assert c.lire("defauts") == 0
        porte.avancer(60)
        assert c.lire("defauts") == 0
        assert c.lire("heure") in (MIDI + 59, MIDI + 60)


def test_un_defaut_survenu_sans_l_heure_n_a_pas_de_date():
    with a_paris(MIDI) as porte:
        porte.perdre_l_heure()
        porte.avancer(1)
        assert porte.lire("dernier_defaut") == 7
        assert porte.lire("date_dernier_defaut") == int(REGISTRES["date_dernier_defaut"]["absente"])


def test_heure_inconnue_avec_un_controleur_la_porte_lui_obeit():
    with a_paris(MIDI, ouvrir=1) as porte:
        c = Controleur(porte)
        c.lire("etat")
        porte.perdre_l_heure()
        porte.avancer(DELAI_S - 5)
        assert ouverte(porte)
        c.commander("fermer")
        porte.avancer(COURSE_S)
        assert fermee(porte)


def test_heure_inconnue_sans_contact_la_porte_ferme_tout_de_suite_et_n_ouvre_plus_seule(perdre):
    with a_paris(MIDI, ouvrir=1) as porte:
        perdre(porte)
        porte.avancer(1)
        assert ouverte(porte)
        porte.perdre_l_heure()
        porte.avancer(COURSE_S)
        assert fermee(porte)
        porte.avancer(48 * HEURE_S)
        assert fermee(porte)
        porte.appuyer(COURT_S)
        porte.avancer(COURSE_S)
        assert ouverte(porte), "le bouton marche toujours"
        porte.avancer(48 * HEURE_S)
        assert ouverte(porte), "et la porte respecte son geste"


def test_heure_inconnue_une_porte_qui_ne_ferme_jamais_reste_ou_elle_est():
    with a_paris(AVANT_LE_LEVER, ouverte=False, fermer=JAMAIS, ouvrir=1) as porte:
        porte.perdre_l_heure()
        porte.avancer(48 * HEURE_S)
        assert fermee(porte)
        porte.appuyer(COURT_S)
        porte.avancer(48 * HEURE_S)
        assert ouverte(porte)


def test_mettre_la_porte_a_l_heure_en_plein_jour_ne_l_ouvre_pas():
    with a_paris(NUIT, ouverte=False, ouvrir=1) as porte:
        porte.avancer(60)
        porte.regler(heure=MIDI)
        porte.avancer(HEURE_S)
        assert fermee(porte)
        porte.avancer(24 * HEURE_S)
        assert ouverte(porte), "au lever suivant, si"
