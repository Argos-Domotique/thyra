from controleur import Controleur
from simulee.porte import PorteSimulee

ABSENTE = 2**32 - 1
DEBRAYEE = 3


def test_a_la_mise_sous_tension_rien_ne_s_est_passe(controleur):
    assert controleur.lire("compteur_evenements") == 0
    assert controleur.lire("dernier_defaut") == 0
    assert controleur.lire("date_dernier_defaut") == ABSENTE


def test_chaque_changement_d_etat_compte_un_evenement(porte, controleur):
    controleur.commander("ouvrir")
    assert controleur.lire("compteur_evenements") == 1
    porte.avancer(70)
    assert controleur.etat == "ouverte"
    assert controleur.lire("compteur_evenements") == 2


def test_un_defaut_compte_a_son_apparition_et_a_sa_disparition(porte, controleur):
    porte.debrayer()
    porte.avancer(1)
    assert controleur.lire("defauts") == 1 << DEBRAYEE - 1
    assert controleur.lire("compteur_evenements") == 2  # le défaut, et l’état « alarme »
    porte.rembrayer()
    porte.avancer(1)
    assert controleur.lire("defauts") == 0
    assert controleur.etat == "fermee"
    assert controleur.lire("compteur_evenements") == 4


def test_le_dernier_defaut_et_sa_date_restent_apres_sa_disparition(porte, controleur):
    controleur.ecrire("heure", 1_800_000_000)
    porte.avancer(100)
    porte.debrayer()
    porte.avancer(50)
    porte.rembrayer()
    porte.avancer(50)
    assert controleur.lire("dernier_defaut") == DEBRAYEE
    assert 1_800_000_099 <= controleur.lire("date_dernier_defaut") <= 1_800_000_101


def test_une_porte_allumee_debrayee_date_son_defaut():
    with PorteSimulee(debrayee=True, heure_utc=1_700_000_000) as porte:
        c = Controleur(porte)
        assert c.etat == "alarme"
        assert c.lire("dernier_defaut") == DEBRAYEE
        assert c.lire("date_dernier_defaut") == 1_700_000_000


def test_le_compteur_repart_a_zero_apres_65535(porte, controleur):
    # Arrêtée au milieu, ouvrir puis arrêter compte deux événements par tour.
    controleur.commander("ouvrir")
    porte.avancer(1)
    controleur.commander("arreter")
    assert controleur.lire("compteur_evenements") == 2
    for _ in range(32766):
        controleur.commander("ouvrir")
        controleur.commander("arreter")
    assert controleur.lire("compteur_evenements") == 65534
    controleur.commander("ouvrir")
    controleur.commander("arreter")
    assert controleur.lire("compteur_evenements") == 0
