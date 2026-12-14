"""Les circuits nus à souder soi-même (ticket #39) dans le modèle : les pièces
de la carte à pastilles, aux mêmes places, sans trou ni fil à chercher."""

import pytest

from parametres import PREREGLAGES
from porte.carte import PLAQUES, poses
from porte.commande import lire_fabrication
from porte.fiche import lire_modules
from porte.modele import construire
from porte.nue import PLAQUES_NUES

CIRCUITS = {c["remplace"]: c for c in lire_fabrication()["circuits_nus"]}


@pytest.fixture(params=zip(PLAQUES, PLAQUES_NUES), ids=lambda p: p[0].designation)
def paire(request):
    return request.param


def test_les_memes_pieces_que_sur_la_carte_a_pastilles(paire):
    pastilles, nue = paire
    assert [(c.nom, c.section) for c in nue.composants] == [(c.nom, c.section) for c in pastilles.composants]
    assert (nue.largeur, nue.hauteur, nue.vis) == (pastilles.largeur, pastilles.hauteur, pastilles.vis)
    assert not nue.soudes


def test_chaque_piece_est_sur_son_dessin_imprime(paire):
    """Le modèle et le circuit envoyé au fabricant la mettent au même endroit."""
    _, nue = paire
    places = {c["reference"]: c for c in CIRCUITS[nue.designation]["composants"]}
    vues = set()
    for c in nue.composants:
        reference = {"U8": f"SC{c.lieu[-1:]}"}.get(c.reference, c.reference)
        if reference not in places:
            assert reference in ("U1", "R3")  # l’ESP32 va dans ses supports, R3 sur le DRV8871
            continue
        vues.add(reference)
        x0, x1, y0, y1 = places[reference]["emprise"]
        e = c.emprise
        assert x0 - 1 <= (e.x0 + e.x1) / 2 <= x1 + 1 and y0 - 1 <= (e.y0 + e.y1) / 2 <= y1 + 1, c.nom
        if c.designation != "Bornier":  # deux blocs par bornier à quatre bornes
            jeu = 1.5 if c.reference == "U4" else 0.4  # son dessin déborde de 1,4 mm, pour les deux trous allongés
            assert abs(x0 + x1 - e.x0 - e.x1) <= jeu and abs(y0 + y1 - e.y0 - e.y1) <= 0.4, c.nom
        assert (places[reference]["face"] == "dessous") == (e.h1 <= 0)
    assert set(places) - vues <= {"P1", "P2"}


def test_les_poses_ne_parlent_plus_de_trous(paire):
    _, nue = paire
    for p in poses(nue, {c.nom for c in nue.composants}, lire_modules()):
        assert " en " not in p.texte.replace("en haut", "").replace("en bas", "") and p.texte, p.ligne


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_la_porte_a_autant_de_pieces_qu_a_la_main(nom):
    main, nue = construire(PREREGLAGES[nom]), construire(PREREGLAGES[nom], plaques=PLAQUES_NUES)
    assert [p.nom for p in main.pieces] == [p.nom for p in nue.pieces]
