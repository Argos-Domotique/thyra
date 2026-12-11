"""Le chemin du câble du bus : boucle d’égouttage sous le presse-étoupe, puis
le long du cadre et du mur, du côté protégé, loin du passage ; sur les deux
préréglages, rangés à droite et à gauche, porte fermée et ouverte."""

from dataclasses import replace

import pytest

from parametres import PREREGLAGES
from porte.cable import (
    BOUCLE,
    DIAMETRE_CABLE,
    PAS_ATTACHES,
    chemin_cable_bus,
    forme_cable,
)
from porte.modele import GARDE, MONTANT_Y, construire

CAS = [(nom, cote) for nom in PREREGLAGES for cote in ("droite", "gauche")]
VIDE = 1e-3  # mm³


def _modele(nom, cote, position="fermee"):
    return construire(replace(PREREGLAGES[nom], cote_rangement=cote), position=position)


@pytest.mark.parametrize("nom,cote", CAS)
def test_le_cable_sort_par_dessous_du_presse_etoupe_du_bus(nom, cote):
    modele = _modele(nom, cote)
    chemin = chemin_cable_bus(modele)
    presse = modele.piece("Presse-étoupe câble 1").forme.BoundBox
    x, y, z = chemin.presse_etoupe
    assert x == pytest.approx((presse.XMin + presse.XMax) / 2)
    assert y == pytest.approx((presse.YMin + presse.YMax) / 2)
    assert z == pytest.approx(presse.ZMin)
    # Il en sort vers le bas.
    assert chemin.points[1][2] < z and chemin.points[1][:2] == (x, y)


@pytest.mark.parametrize("nom,cote", CAS)
def test_le_creux_de_la_boucle_est_le_point_le_plus_bas(nom, cote):
    chemin = chemin_cable_bus(_modele(nom, cote))
    z_creux = chemin.creux[2]
    assert z_creux == pytest.approx(chemin.presse_etoupe[2] - BOUCLE)
    assert z_creux == min(p[2] for p in chemin.points)
    # Passé le creux, le câble ne redescend jamais : l’eau qui le suit, d’où
    # qu’elle vienne, goutte au creux et n’atteint pas le presse-étoupe.
    apres = chemin.points[chemin.points.index(chemin.creux):]
    assert all(b[2] >= a[2] - 1e-9 for a, b in zip(apres, apres[1:]))


@pytest.mark.parametrize("nom,cote", CAS)
def test_le_chemin_reste_loin_du_passage_du_cote_protege(nom, cote):
    modele = _modele(nom, cote)
    chemin = chemin_cable_bus(modele)
    largeur = modele.parametres.largeur
    for x, y, _ in chemin.points:
        # Au-dessus de la zone de rangement ou au-delà : jamais devant le passage.
        if cote == "droite":
            assert x >= largeur + GARDE
        else:
            assert x <= -GARDE
        # Du côté protégé du mur.
        assert y <= MONTANT_Y


@pytest.mark.parametrize("nom,cote", CAS)
def test_le_chemin_longe_le_capot_puis_le_mur_au_dela_du_montant(nom, cote):
    modele = _modele(nom, cote)
    chemin = chemin_cable_bus(modele)
    capot = modele.piece("Capot 1").forme.BoundBox
    montants = [p.forme.BoundBox for p in modele.pieces if p.designation == "Montant"]
    # Le coin : contre le mur, juste au-delà du montant côté rangement.
    x, y, z = chemin.coin
    assert y == pytest.approx(MONTANT_Y - DIAMETRE_CABLE / 2)
    if cote == "droite":
        assert x == pytest.approx(max(b.XMax for b in montants) + DIAMETRE_CABLE / 2)
    else:
        assert x == pytest.approx(min(b.XMin for b in montants) - DIAMETRE_CABLE / 2)
    # La course le long du cadre est contre la face avant du capot, à sa hauteur.
    course = [p for p in chemin.points if p[1] == pytest.approx(capot.YMin - DIAMETRE_CABLE / 2)]
    assert course and all(capot.ZMin < p[2] < capot.ZMax for p in course)
    # Puis il monte le long du mur.
    assert chemin.bout[:2] == chemin.coin[:2] and chemin.bout[2] > chemin.coin[2]


@pytest.mark.parametrize("nom,cote", CAS)
def test_une_attache_au_moins_tous_les_pas_le_long_du_cadre_et_du_mur(nom, cote):
    chemin = chemin_cable_bus(_modele(nom, cote))
    cadre = sorted(p[0] for p in chemin.attaches if p[1] < 0)
    mur = sorted(p[2] for p in chemin.attaches if p[1] > 0)
    assert len(cadre) >= 2 and len(mur) >= 2
    for suite in (cadre, mur):
        assert all(b - a <= PAS_ATTACHES + 1e-6 for a, b in zip(suite, suite[1:]))


@pytest.mark.parametrize("nom,cote", CAS)
@pytest.mark.parametrize("position", ["fermee", "ouverte"])
def test_le_cable_ne_traverse_aucune_piece(nom, cote, position):
    modele = _modele(nom, cote, position)
    # Un peu plus fin que le câble : il touche le capot, le montant et le mur.
    cable = forme_cable(chemin_cable_bus(modele), rayon=DIAMETRE_CABLE / 2 - 0.5)
    for piece in modele.pieces:
        assert cable.common(piece.forme).Volume < VIDE, piece.nom
