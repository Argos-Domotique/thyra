"""La couleur de la LED, et si elle clignote, dans chaque état."""

import pytest

from controleur import Controleur
from simulee.porte import PorteSimulee, led_montree


def voir(porte, duree_s: float = 3) -> tuple[str, bool]:
    """La couleur que montre la LED pendant ce temps, et si elle clignote."""
    vues = []
    for _ in range(round(duree_s * 20)):
        porte.avancer(0.05)
        vues.append(porte.led)
    couleurs = set(vues) - {"eteinte"}
    assert len(couleurs) == 1, couleurs
    return couleurs.pop(), "eteinte" in vues


@pytest.mark.parametrize("ouverte", [False, True])
def test_vert_fixe_au_repos(ouverte):
    with PorteSimulee(ouverte=ouverte) as porte:
        assert voir(porte) == ("verte", False)


@pytest.mark.parametrize("ouverte, commande", [(False, "ouvrir"), (True, "fermer")])
def test_vert_clignotant_en_mouvement(ouverte, commande):
    with PorteSimulee(ouverte=ouverte) as porte:
        c = Controleur(porte)
        c.commander(commande)
        assert voir(porte) == ("verte", True)
        porte.avancer(60)
        assert voir(porte) == ("verte", False)


def test_rouge_a_apprendre_meme_pendant_l_apprentissage():
    with PorteSimulee(neuve=True) as porte:
        assert voir(porte) == ("rouge", False)
        porte.appuyer(0.3)
        assert voir(porte) == ("rouge", False)
        porte.avancer(400)
        assert voir(porte) == ("verte", False)


def test_rouge_debrayee_obstacle_et_bloquee(porte, controleur):
    porte.debrayer()
    assert voir(porte) == ("rouge", False)
    porte.rembrayer()
    assert voir(porte) == ("verte", False)

    porte.taire_capteur("ouverte")
    controleur.commander("ouvrir")
    porte.avancer(60)
    assert voir(porte) == ("rouge", False)
    porte.taire_capteur("ouverte", False)
    controleur.commander("acquitter")
    assert voir(porte) == ("verte", False)

    porte.poser_obstacle(150)
    controleur.commander("fermer")
    porte.avancer(600)
    assert voir(porte) == ("rouge", False)


def test_rouge_arretee_entre_les_capteurs(porte, controleur):
    controleur.commander("ouvrir")
    porte.avancer(10)
    controleur.commander("arreter")
    assert voir(porte) == ("rouge", False)


# « Sur réserve », « contact perdu » et « heure inconnue » n’ont pas encore de
# cause que la porte simulée sache imiter : on donne leurs défauts à la LED.

ALARME = 3
DEFAUTS = {"bloquee": 1, "obstacle": 2, "debrayee": 3, "sur_reserve": 4, "contact_perdu": 5,
           "a_apprendre": 6, "heure_inconnue": 7}  # les codes du contrat
ORANGES = ["sur_reserve", "contact_perdu", "heure_inconnue"]


def montrees(*defauts: str) -> set[str]:
    bits = sum(1 << DEFAUTS[d] - 1 for d in defauts)
    return {led_montree(ALARME, bits, t) for t in range(0, 3000, 50)}


@pytest.mark.parametrize("defauts", [*([d] for d in ORANGES), ORANGES])
def test_orange_fixe_sur_reserve_sans_contact_ou_sans_heure(defauts):
    assert montrees(*defauts) == {"orange"}


@pytest.mark.parametrize("rouge", sorted(set(DEFAUTS) - set(ORANGES)))
def test_le_rouge_l_emporte_sur_l_orange(rouge):
    assert montrees(rouge) == {"rouge"}
    assert montrees(rouge, *ORANGES) == {"rouge"}
