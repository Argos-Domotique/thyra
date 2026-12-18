"""Le 12 V est coupé : la porte ferme selon son réglage, dort, et se retrouve au retour du courant."""

import pytest

from controleur import Controleur, sceller
from simulee.porte import PorteSimulee
from test_soleil import HEURE_S, MARGE_S, attendre_un_depart, fermee, instant, ouverte, porte_au_soleil

OBSTACLE = 1 << 1
DEBRAYEE = 1 << 2
SUR_RESERVE = 1 << 3
CONTACT_PERDU = 1 << 4
HEURE_INCONNUE = 1 << 6

TOMBEE_DE_LA_NUIT, TOUT_DE_SUITE, RESTER = 0, 1, 2  # en coupure
JAMAIS, CREPUSCULE, CONTACT_TOUT_DE_SUITE = 0, 1, 2  # en perte de contact

DELAI_S = 600  # le réglage d’usine
COURSE_S = 60
COURT_S = 0.3
LONG_S = 3
ENDORMIE_S = 15  # plus que ce que la porte reste éveillée quand elle n’a rien à faire

# Paris, 15 octobre 2027 : lever à 06:10, crépuscule civil à 17:33 (test_soleil.py).
JOUR = "2027-10-15"
CREPUSCULE_CIVIL = instant(JOUR, "17:33")
MIDI = instant(JOUR, "12:00")
SOIR = instant(JOUR, "17:00")
NUIT = instant(JOUR, "21:00")


def a_paris(heure_utc: int, *, en_coupure: int = TOMBEE_DE_LA_NUIT, ouverte: bool = True, fermer: int = JAMAIS,
            ouvrir: int = 0) -> PorteSimulee:
    porte = porte_au_soleil("Paris", heure_utc, ouverte=ouverte, fermer=fermer, ouvrir=ouvrir)
    porte.regler(en_coupure=en_coupure)
    porte.avancer(1)
    return porte


def se_tait(porte) -> bool:
    return porte.echanger(sceller(bytes([1, 4, 0, 10, 0, 1]))) == b""


# Les trois choix


@pytest.mark.parametrize("heure", [MIDI, NUIT])
def test_rester_la_porte_ne_bouge_pas(heure):
    with a_paris(heure, en_coupure=RESTER) as porte:
        porte.couper()
        assert attendre_un_depart(porte, 30 * HEURE_S) is None


@pytest.mark.parametrize("heure", [MIDI, NUIT])
def test_tout_de_suite_la_porte_ferme_de_jour_comme_de_nuit(heure):
    with a_paris(heure, en_coupure=TOUT_DE_SUITE) as porte:
        porte.couper()
        porte.avancer(COURSE_S)
        assert fermee(porte)


def test_a_la_tombee_de_la_nuit_la_porte_attend_le_crepuscule():
    with a_paris(MIDI) as porte:
        porte.couper()
        depart = attendre_un_depart(porte, 8 * HEURE_S)
        assert abs(depart - (CREPUSCULE_CIVIL - MIDI)) <= MARGE_S
        porte.avancer(COURSE_S)
        assert fermee(porte)


def test_a_la_tombee_de_la_nuit_le_decalage_compte():
    with a_paris(MIDI) as porte:
        porte.regler(decalage_crepuscule=45)
        porte.couper()
        depart = attendre_un_depart(porte, 8 * HEURE_S)
        assert abs(depart - (CREPUSCULE_CIVIL + 45 * 60 - MIDI)) <= MARGE_S


def test_a_la_tombee_de_la_nuit_la_porte_ferme_tout_de_suite_si_la_coupure_vient_de_nuit():
    with a_paris(NUIT) as porte:
        porte.couper()
        porte.avancer(COURSE_S)
        assert fermee(porte)


@pytest.mark.parametrize("en_coupure, ferme", [(TOMBEE_DE_LA_NUIT, True), (TOUT_DE_SUITE, True), (RESTER, False)])
@pytest.mark.parametrize("sans", ["coordonnees", "heure"])
def test_sans_coordonnees_ou_l_heure_inconnue_la_tombee_de_la_nuit_est_tout_de_suite(sans, en_coupure, ferme):
    porte = a_paris(MIDI, en_coupure=en_coupure) if sans == "heure" else PorteSimulee(ouverte=True, heure_utc=MIDI)
    with porte:
        porte.regler(en_coupure=en_coupure)
        if sans == "heure":
            porte.perdre_l_heure()
        porte.avancer(60)
        assert ouverte(porte)
        porte.couper()
        porte.avancer(COURSE_S)
        assert fermee(porte) == ferme
        assert ouverte(porte) != ferme


def test_le_courant_revenu_avant_le_crepuscule_la_porte_reste_ouverte():
    with a_paris(MIDI) as porte:
        porte.couper()
        porte.avancer(2 * HEURE_S)
        porte.retablir()
        assert attendre_un_depart(porte, 12 * HEURE_S) is None


@pytest.mark.parametrize("fermer", [CREPUSCULE, CONTACT_TOUT_DE_SUITE])
def test_pendant_la_coupure_les_reglages_de_perte_de_contact_ne_comptent_pas(fermer):
    with a_paris(MIDI, en_coupure=RESTER) as porte:
        Controleur(porte).lire("etat")
        porte.regler(perte_contact_fermer=fermer)
        porte.couper()
        assert attendre_un_depart(porte, 12 * HEURE_S) is None


def test_pendant_la_coupure_la_porte_n_ouvre_pas_au_lever():
    with a_paris(NUIT, fermer=CREPUSCULE, ouvrir=1) as porte:
        porte.avancer(COURSE_S)
        porte.couper()
        assert attendre_un_depart(porte, 18 * HEURE_S) is None
        assert fermee(porte)


# Le geste humain


def test_rouverte_au_bouton_sur_reserve_la_porte_reste_ouverte_jusqu_au_crepuscule_suivant():
    with a_paris(NUIT) as porte:
        porte.couper()
        porte.avancer(HEURE_S)
        porte.appuyer(COURT_S)
        porte.avancer(COURSE_S)
        assert ouverte(porte)
        # Elle dort toute la journée : c’est le crépuscule qui la réveille.
        depart = attendre_un_depart(porte, 24 * HEURE_S)
        attendu = CREPUSCULE_CIVIL + 24 * HEURE_S - (NUIT + HEURE_S + COURSE_S)
        assert abs(depart - attendu) <= 2 * MARGE_S


def test_rouverte_au_bouton_sur_reserve_la_porte_ne_referme_pas_au_retour_du_courant():
    with a_paris(NUIT, fermer=CREPUSCULE) as porte:
        porte.couper()
        porte.avancer(HEURE_S)
        porte.appuyer(COURT_S)
        porte.avancer(COURSE_S)
        porte.retablir()
        porte.avancer(HEURE_S)
        assert ouverte(porte)


def test_rouverte_de_jour_sur_reserve_la_porte_ferme_si_le_courant_revient_de_nuit():
    """Le crépuscule est passé depuis le geste : une porte autonome réglée pour fermer la nuit ferme."""
    with a_paris(MIDI, en_coupure=TOUT_DE_SUITE, fermer=CREPUSCULE) as porte:
        porte.couper()
        porte.avancer(HEURE_S)
        porte.appuyer(COURT_S)
        porte.avancer(9 * HEURE_S)
        assert ouverte(porte)
        porte.retablir()
        porte.avancer(COURSE_S)
        assert fermee(porte)


# Signaler la coupure, dormir et se réveiller


def test_sur_reserve_est_signale_pendant_la_coupure_et_disparait_avec_elle():
    with a_paris(MIDI) as porte:
        c = Controleur(porte)
        porte.couper()
        porte.avancer(1)
        assert c.lire("defauts") == SUR_RESERVE
        assert c.etat == "alarme"
        assert porte.led == "orange"
        porte.avancer(HEURE_S)
        porte.retablir()
        porte.avancer(1)
        assert c.lire("defauts") == 0
        assert c.etat == "ouverte"
        assert c.lire("dernier_defaut") == 4
        assert porte.led == "verte"


def test_endormie_la_porte_ne_repond_pas_et_eteint_sa_led():
    with a_paris(MIDI) as porte:
        porte.couper()
        porte.avancer(5)
        assert not porte.endormie
        assert not se_tait(porte), "un contrôleur qui l’interroge toutes les 5 s lit « sur réserve »"
        porte.avancer(ENDORMIE_S)
        assert porte.endormie
        assert se_tait(porte)
        assert porte.led == "eteinte"


def test_une_porte_sous_tension_ne_dort_jamais():
    with a_paris(MIDI) as porte:
        porte.avancer(24 * HEURE_S)
        assert not porte.endormie


def test_un_controleur_qui_insiste_n_empeche_pas_la_porte_de_dormir():
    with a_paris(MIDI) as porte:
        porte.couper()
        for _ in range(ENDORMIE_S):
            porte.echanger(sceller(bytes([1, 4, 0, 10, 0, 1])))
            porte.avancer(1)
        assert porte.endormie


def test_la_porte_demande_son_reveil_au_crepuscule_et_se_rendort_une_fois_fermee():
    with a_paris(MIDI) as porte:
        porte.couper()
        porte.avancer(ENDORMIE_S)
        assert abs(porte.reveil_utc - CREPUSCULE_CIVIL) <= MARGE_S
        porte.avancer(porte.reveil_utc - (MIDI + 1 + ENDORMIE_S) - 5)
        assert porte.endormie
        porte.avancer(10)
        assert not porte.endormie
        porte.avancer(COURSE_S + ENDORMIE_S)
        assert fermee(porte)
        assert porte.endormie
        assert abs(porte.reveil_utc - (CREPUSCULE_CIVIL + 24 * HEURE_S)) <= 2 * MARGE_S


@pytest.mark.parametrize("en_coupure", [TOUT_DE_SUITE, RESTER])
def test_la_porte_que_le_soleil_ne_concerne_pas_ne_demande_pas_de_reveil(en_coupure):
    with a_paris(MIDI, en_coupure=en_coupure) as porte:
        porte.couper()
        porte.avancer(COURSE_S + ENDORMIE_S)
        assert porte.endormie
        assert porte.reveil_utc is None


def test_sous_le_soleil_de_minuit_la_porte_se_reveille_au_plus_tard_un_jour_apres():
    midi = instant("2027-06-20", "12:00")
    with porte_au_soleil("Tromsø", midi, ouverte=True, fermer=JAMAIS, ouvrir=0) as porte:
        porte.couper()
        for jour in range(3):
            porte.avancer(60 if jour == 0 else 24 * HEURE_S)
            maintenant = midi + 60 + jour * 24 * HEURE_S
            assert porte.endormie
            assert maintenant < porte.reveil_utc <= maintenant + 24 * HEURE_S
            assert ouverte(porte)


def test_le_bouton_reveille_la_porte_et_lui_obeit():
    with a_paris(MIDI) as porte:
        porte.couper()
        porte.avancer(HEURE_S)
        assert porte.endormie
        porte.appuyer(COURT_S)
        assert not porte.endormie
        porte.avancer(COURSE_S)
        assert fermee(porte)
        porte.avancer(HEURE_S)
        porte.appuyer(COURT_S)
        porte.avancer(COURSE_S)
        assert ouverte(porte)


@pytest.mark.parametrize("duree_s", [0.05, 0.1, 0.2])
def test_un_appui_relache_avant_que_la_carte_ait_redemarre_compte_quand_meme(duree_s):
    with a_paris(MIDI) as porte:
        porte.couper()
        porte.avancer(HEURE_S)
        assert porte.endormie
        porte.appuyer(duree_s)
        porte.avancer(COURSE_S)
        assert fermee(porte)


def test_l_appui_qui_reveille_se_mesure_depuis_son_debut():
    """Un appui à peine long acquitte ; pris pour un court, il ferait bouger la porte."""
    with a_paris(MIDI) as porte:
        porte.couper()
        porte.avancer(HEURE_S)
        porte.appuyer(2.1)
        porte.avancer(COURSE_S)
        assert ouverte(porte)


def test_la_porte_reprend_avec_tout_ce_qu_elle_savait():
    with a_paris(NUIT, ouvrir=1) as porte:
        porte.couper()
        porte.avancer(COURSE_S)
        su = {nom: porte.lire(nom) for nom in ("dernier_defaut", "date_dernier_defaut", "compteur_evenements")}
        assert su["dernier_defaut"] == 4 and abs(su["date_dernier_defaut"] - NUIT) < 5
        porte.avancer(LENDEMAIN_10_H_S)
        assert porte.endormie
        porte.appuyer(LONG_S)
        assert not porte.endormie
        assert {nom: porte.lire(nom) for nom in su} == su
        porte.retablir()
        porte.avancer(COURSE_S)
        assert ouverte(porte), "elle sait encore qu’elle avait fermé d’elle-même"


def test_la_porte_ne_s_endort_pas_pendant_un_appui():
    with a_paris(MIDI) as porte:
        porte.couper()
        porte.avancer(8)
        porte.appuyer(9)
        assert not porte.endormie


def test_un_bouton_coince_n_empeche_pas_la_porte_de_dormir_et_remarche_ensuite():
    with a_paris(MIDI) as porte:
        porte.enfoncer()
        porte.redemarrer()
        porte.couper()
        porte.avancer(ENDORMIE_S)
        assert porte.endormie
        porte.relacher()
        porte.avancer(HEURE_S)
        assert porte.endormie
        porte.appuyer(COURT_S)
        porte.avancer(COURSE_S)
        assert fermee(porte)


def test_la_porte_garde_ses_defauts_en_dormant():
    with a_paris(NUIT) as porte:
        porte.poser_obstacle(150)
        porte.couper()
        porte.avancer(600)
        assert porte.endormie
        porte.retablir()
        porte.avancer(1)
        assert porte.lire("defauts") == OBSTACLE


def test_l_attente_entre_deux_essais_n_est_pas_dormie():
    with a_paris(NUIT) as porte:
        porte.poser_obstacle(150)
        porte.couper()
        porte.avancer(1)
        while not ouverte(porte):
            porte.avancer(1)
        porte.avancer(30)
        assert not porte.endormie


# Obstacle et débrayage sur réserve


def test_un_obstacle_sur_reserve_suit_les_memes_regles():
    with a_paris(NUIT) as porte:
        porte.poser_obstacle(150)
        porte.couper()
        contacts = 0
        contre = False
        for _ in range(6000):
            porte.avancer(0.1)
            contacts += porte.position_mm == 150 and not contre
            contre = porte.position_mm == 150
        assert contacts == 3
        assert contre, "au troisième essai, elle reste où elle est"
        assert porte.lire("defauts") == OBSTACLE | SUR_RESERVE


def test_un_obstacle_retire_a_temps_la_porte_ferme_sur_reserve():
    with a_paris(NUIT) as porte:
        porte.poser_obstacle(150)
        porte.couper()
        porte.avancer(1)
        while not ouverte(porte):
            porte.avancer(1)
        porte.retirer_obstacle()
        porte.avancer(2 * COURSE_S)
        assert fermee(porte)
        assert porte.lire("defauts") == SUR_RESERVE


def test_debrayee_a_la_tombee_de_la_nuit_un_appui_court_la_ferme_une_fois_rembrayee():
    with a_paris(SOIR) as porte:
        porte.couper()
        porte.debrayer()
        porte.avancer(2 * HEURE_S)
        assert ouverte(porte)
        porte.rembrayer()
        porte.avancer(HEURE_S)
        assert ouverte(porte), "rien ne la réveille"
        porte.appuyer(COURT_S)
        porte.avancer(COURSE_S)
        assert fermee(porte), "l’appui qui la réveille n’arrête pas sa fermeture"


def test_acquitter_au_bouton_sur_reserve_fait_la_fermeture_empechee():
    with a_paris(SOIR) as porte:
        porte.poser_obstacle(150)
        porte.appuyer(COURT_S)
        porte.avancer(400)
        assert porte.lire("defauts") == OBSTACLE
        porte.retirer_obstacle()
        porte.couper()
        porte.avancer(2 * HEURE_S)
        assert porte.position_mm == 150
        porte.appuyer(LONG_S)
        porte.avancer(COURSE_S)
        assert fermee(porte)


# Au retour du courant


LENDEMAIN_10_H_S = 13 * HEURE_S  # depuis NUIT


def test_autonome_et_fermee_d_elle_meme_la_porte_rattrape_l_ouverture_s_il_fait_jour():
    with a_paris(NUIT, ouvrir=1) as porte:
        porte.couper()
        porte.avancer(LENDEMAIN_10_H_S)
        assert fermee(porte)
        porte.retablir()
        porte.avancer(COURSE_S)
        assert ouverte(porte)


def test_fermee_d_elle_meme_avant_la_coupure_elle_rattrape_aussi():
    with a_paris(NUIT, fermer=CREPUSCULE, ouvrir=1) as porte:
        porte.avancer(COURSE_S)
        assert fermee(porte)
        porte.couper()
        porte.avancer(LENDEMAIN_10_H_S)
        porte.retablir()
        porte.avancer(COURSE_S)
        assert ouverte(porte)


def test_reserve_videe_elle_s_en_souvient():
    """La carte s’est éteinte : il ne lui reste que sa mémoire permanente."""
    with a_paris(NUIT, ouvrir=1) as porte:
        porte.couper()
        porte.avancer(LENDEMAIN_10_H_S)
        porte.retablir()
        porte.redemarrer()
        porte.avancer(COURSE_S)
        assert ouverte(porte)


def test_le_courant_revenu_de_nuit_elle_ouvre_au_lever():
    with a_paris(NUIT, ouvrir=1) as porte:
        porte.couper()
        porte.avancer(HEURE_S)
        porte.retablir()
        porte.avancer(HEURE_S)
        assert fermee(porte)
        porte.avancer(LENDEMAIN_10_H_S)
        assert ouverte(porte)


def test_sans_ouvrir_au_lever_elle_reste_fermee():
    with a_paris(NUIT, fermer=CREPUSCULE) as porte:
        porte.couper()
        porte.avancer(LENDEMAIN_10_H_S)
        porte.retablir()
        porte.avancer(2 * HEURE_S)
        assert fermee(porte)
        porte.regler(perte_contact_ouvrir_au_lever=1)
        porte.avancer(HEURE_S)
        assert fermee(porte), "changer un réglage n’ouvre pas la porte"


def test_heure_inconnue_elle_reste_fermee():
    with a_paris(NUIT, ouvrir=1) as porte:
        porte.couper()
        porte.avancer(HEURE_S)
        porte.perdre_l_heure()
        porte.avancer(LENDEMAIN_10_H_S)
        porte.retablir()
        porte.avancer(2 * HEURE_S)
        assert fermee(porte)
        assert porte.lire("defauts") == HEURE_INCONNUE


def _fermer_au_bouton(porte):
    porte.appuyer(COURT_S)


def _fermer_au_controleur(porte):
    Controleur(porte).commander("fermer")


def _fermer_a_la_main(porte):
    porte.debrayer()
    porte.avancer(1)
    porte.pousser(0)
    porte.avancer(1)
    porte.rembrayer()


@pytest.mark.parametrize("fermer", [_fermer_au_bouton, _fermer_au_controleur, _fermer_a_la_main])
@pytest.mark.parametrize("reserve_videe", [False, True])
def test_fermee_par_quelqu_un_ou_par_le_controleur_elle_reste_fermee(fermer, reserve_videe):
    with a_paris(SOIR, ouvrir=1) as porte:
        fermer(porte)
        porte.avancer(COURSE_S)
        assert fermee(porte)
        porte.couper()
        porte.avancer(17 * HEURE_S)
        porte.retablir()
        if reserve_videe:
            porte.redemarrer()
        porte.avancer(2 * HEURE_S)
        assert fermee(porte)


def test_rouverte_puis_refermee_au_bouton_sur_reserve_elle_reste_fermee():
    with a_paris(NUIT, ouvrir=1) as porte:
        porte.couper()
        porte.avancer(HEURE_S)
        for _ in range(2):
            porte.appuyer(COURT_S)
            porte.avancer(COURSE_S)
        assert fermee(porte)
        porte.avancer(LENDEMAIN_10_H_S)
        porte.retablir()
        porte.avancer(2 * HEURE_S)
        assert fermee(porte)


def test_le_controleur_qui_confirme_la_fermeture_la_fait_sienne():
    with a_paris(NUIT, ouvrir=1) as porte:
        porte.couper()
        porte.avancer(HEURE_S)
        porte.retablir()
        porte.avancer(1)
        Controleur(porte).commander("fermer")
        porte.couper()
        porte.avancer(LENDEMAIN_10_H_S)
        porte.retablir()
        porte.avancer(2 * HEURE_S)
        assert fermee(porte)


@pytest.mark.parametrize("reserve_videe", [False, True])
def test_controleur_connu_elle_attend_le_delai_de_perte_de_contact(reserve_videe):
    with a_paris(NUIT, ouvrir=1) as porte:
        Controleur(porte).lire("etat")
        porte.couper()
        porte.avancer(LENDEMAIN_10_H_S)
        assert fermee(porte)
        porte.retablir()
        if reserve_videe:
            porte.redemarrer()
        porte.avancer(DELAI_S - 2)
        assert fermee(porte)
        assert porte.lire("defauts") == 0, "le contrôleur a tout le délai pour se manifester"
        porte.avancer(COURSE_S)
        assert ouverte(porte)
        assert porte.lire("defauts") == CONTACT_PERDU


def test_le_controleur_revenu_decide():
    with a_paris(NUIT, ouvrir=1) as porte:
        c = Controleur(porte)
        c.lire("etat")
        porte.couper()
        porte.avancer(LENDEMAIN_10_H_S)
        porte.retablir()
        porte.avancer(60)
        assert c.etat == "fermee"
        porte.avancer(2 * HEURE_S)
        assert fermee(porte), "perdu de jour, le contact n’ouvre pas la porte"


def test_la_coupure_n_est_pas_une_perte_de_contact():
    with a_paris(MIDI) as porte:
        Controleur(porte).lire("etat")
        porte.couper()
        porte.avancer(2 * HEURE_S)
        porte.appuyer(LONG_S)
        assert porte.lire("defauts") == SUR_RESERVE
