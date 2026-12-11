"""Le boîtier, la motorisation, le débrayage et les capteurs, vérifiés sur la
géométrie des deux préréglages.

Repère du modèle (mm) : x le long du passage, de gauche à droite vu du côté
protégé ; y du côté protégé (y < 0) vers le mur ; z vers le haut.
"""

from dataclasses import replace
from pathlib import Path

import FreeCAD
import Part
import pytest

from lecture_glb import lire
from parametres import MARGE_BOITIER, PREREGLAGES
from porte.boitier import (
    BOITE_EP,
    BOITES_GEWISS_44,
    DEBATTEMENT_DEBRAYAGE,
    MARGE_ENGRENEMENT,
    PORTEE_REED,
    BoiteTropPetite,
    choisir_boite,
)
from porte.livrables import nom_fichier
from porte.modele import MODULE, construire

NOMS = list(PREREGLAGES)
VIDE = 1e-6  # mm³
COMMITES = Path(__file__).resolve().parents[2] / "docs-site" / "static" / "porte"

PIECES_NOMMEES = [
    "Boîte étanche 1", "Couvercle 1", "Platine moteur 1", "Moteur 1", "Arbre 1",
    "Joint à lèvre 1", "Pignon 1", "Levier de débrayage 1", "Contact débrayée 1",
    "Carte à pastilles 1", "Capteur reed fermée 1", "Capteur reed ouverte 1",
    "Aimant 1", "LED tricolore 1", "Bouton local 1",
    "Presse-étoupe câble 1", "Presse-étoupe capteurs 1", "Support du boîtier 1",
]
NOUVEAUX_GROUPES = ("Boîtier", "Motorisation", "Électronique", "Capteurs")


@pytest.fixture(scope="module", params=NOMS)
def nom(request):
    return request.param


@pytest.fixture(scope="module")
def fermee(nom):
    return construire(PREREGLAGES[nom], position="fermee")


@pytest.fixture(scope="module")
def ouverte(nom):
    return construire(PREREGLAGES[nom], position="ouverte")


def _bb(modele, nom):
    return modele.piece(nom).forme.BoundBox


def _centre_x(b):
    return (b.XMin + b.XMax) / 2


def test_les_pieces_du_boitier_sont_nommees_dans_les_glb_commites(nom):
    document = lire((COMMITES / nom_fichier(nom)).read_bytes())[0]
    noms = {n["name"] for n in document["nodes"]}
    assert set(PIECES_NOMMEES) <= noms
    racines = [document["nodes"][i]["name"] for i in document["scenes"][0]["nodes"]]
    assert set(NOUVEAUX_GROUPES) <= set(racines)


@pytest.mark.parametrize("position", ["fermee", "ouverte"])
def test_le_pignon_engrene_la_cremaillere_sur_toute_la_course(nom, position):
    modele = construire(PREREGLAGES[nom], position=position)
    pignon, cremaillere = modele.piece("Pignon 1"), modele.piece("Crémaillère 1")
    p, c = pignon.forme.BoundBox, cremaillere.forme.BoundBox
    x_axe, z_axe = _centre_x(p), (p.ZMin + p.ZMax) / 2
    # Entraxe : rayon primitif (20 dents de module 1) au-dessus de la ligne
    # primitive de la crémaillère (une saillie sous le sommet des dents).
    assert z_axe - (c.ZMax - MODULE) == pytest.approx(10, abs=0.05)
    # La crémaillère dépasse l’axe du pignon d’au moins la marge, des deux côtés.
    assert MARGE_ENGRENEMENT >= 11  # au moins le rayon de tête du pignon
    assert c.XMin <= x_axe - MARGE_ENGRENEMENT + 1e-6
    assert x_axe + MARGE_ENGRENEMENT <= c.XMax + 1e-6
    # Le pignon est dans la largeur de la crémaillère.
    assert c.YMin <= p.YMin and p.YMax <= c.YMax
    # Ses dents descendent entre celles de la crémaillère sans les traverser.
    dents = pignon.forme.common(cremaillere.forme).Volume
    assert p.ZMin < c.ZMax - MODULE
    assert dents < 0.02 * pignon.forme.Volume


def test_le_pignon_debraye_sort_de_la_cremaillere_sans_rien_toucher(fermee):
    pignon = fermee.piece("Pignon 1").forme.copy()
    pignon.translate(FreeCAD.Vector(0, 0, DEBATTEMENT_DEBRAYAGE))
    assert pignon.BoundBox.ZMin > _bb(fermee, "Crémaillère 1").ZMax
    for groupe in ("Cadre", "Guidage", "Vantail", "Capot"):
        for piece in fermee.groupe(groupe):
            assert pignon.common(piece.forme).Volume < VIDE, piece.nom


@pytest.mark.parametrize("position, capteur, autre", [
    ("fermee", "Capteur reed fermée 1", "Capteur reed ouverte 1"),
    ("ouverte", "Capteur reed ouverte 1", "Capteur reed fermée 1"),
])
def test_l_aimant_fait_face_au_bon_capteur(nom, position, capteur, autre):
    modele = construire(PREREGLAGES[nom], position=position)
    a, c, o = _bb(modele, "Aimant 1"), _bb(modele, capteur), _bb(modele, autre)
    assert _centre_x(a) == pytest.approx(_centre_x(c), abs=0.5)
    assert a.ZMin < c.ZMax and c.ZMin < a.ZMax
    assert 0 < a.YMin - c.YMax <= PORTEE_REED  # capteur côté protégé de l’aimant
    assert abs(_centre_x(a) - _centre_x(o)) > 100
    # L’aimant est collé sur le vantail, les capteurs tiennent au cadre.
    assert a.YMax == pytest.approx(_bb(modele, "Vantail 1").YMin)
    assert modele.piece(capteur).groupe == "Capteurs"


@pytest.mark.parametrize("cote", ["droite", "gauche"])
def test_levier_bouton_et_led_sont_du_cote_protege_en_miroir(nom, cote):
    droite = construire(PREREGLAGES[nom])
    modele = construire(replace(PREREGLAGES[nom], cote_rangement=cote))
    largeur = modele.parametres.largeur
    boite = _bb(modele, "Couvercle 1")
    for nom_piece in ("Levier de débrayage 1", "Bouton local 1", "LED tricolore 1"):
        b, d = _bb(modele, nom_piece), _bb(droite, nom_piece)
        assert b.YMax <= boite.YMin + 1e-6, nom_piece  # sur la face avant du couvercle
        assert b.YMax < 0, nom_piece  # côté protégé
        assert boite.XMin <= b.XMin and b.XMax <= boite.XMax, nom_piece
        x = _centre_x(d) if cote == "droite" else largeur - _centre_x(d)
        assert _centre_x(b) == pytest.approx(x, abs=1e-6), nom_piece
    # Le boîtier est à la limite entre le passage et la zone de rangement.
    limite = largeur if cote == "droite" else 0
    assert boite.XMin < limite < boite.XMax


@pytest.mark.parametrize("cote", ["droite", "gauche"])
def test_le_boitier_est_fixe_au_cadre_par_son_support(nom, cote):
    """Une équerre en tôle d’aluminium pliée, vissée sur le U du haut (la
    traverse du cadre) et contre le fond de la boîte : la seule pièce qui relie
    la boîte au cadre, à part l’arbre."""
    modele = construire(replace(PREREGLAGES[nom], cote_rangement=cote))
    support = modele.piece("Support du boîtier 1")
    assert support.groupe == "Boîtier"
    assert "Aluminium" in support.materiau
    assert support.forme.distToShape(modele.piece("Boîte étanche 1").forme)[0] == \
        pytest.approx(0, abs=1e-6)
    assert support.forme.distToShape(modele.piece("U du haut 1").forme)[0] == \
        pytest.approx(0, abs=1e-6)
    # Il porte la boîte par son fond : appui sur une vraie surface, pas une arête.
    fond = _bb(modele, "Boîte étanche 1").YMax
    contact = support.forme.common(_boite_y(support.forme.BoundBox, fond, fond + 0.1))
    assert contact.Volume > 0.1 * 1000  # plus de 10 cm² sur 0,1 mm


def _boite_y(b, y0, y1):
    return Part.makeBox(b.XLength, y1 - y0, b.ZLength, FreeCAD.Vector(b.XMin, y0, b.ZMin))


def test_le_boitier_garde_la_marge_autour_du_moteur_et_des_modules(fermee):
    """Place libre sur les côtés, en haut, en bas et vers le couvercle ; au fond,
    le moteur et les modules sont vissés sur la platine."""
    assert MARGE_BOITIER > 0
    ep = BOITE_EP
    boite = _bb(fermee, "Boîte étanche 1")
    couvercle = _bb(fermee, "Couvercle 1")
    contenu = ["Moteur 1", "Carte à pastilles 1", "Contact débrayée 1"]
    for nom_piece in contenu:
        b = _bb(fermee, nom_piece)
        marges = (b.XMin - (boite.XMin + ep), boite.XMax - ep - b.XMax,
                  b.ZMin - (boite.ZMin + ep), boite.ZMax - ep - b.ZMax,
                  b.YMin - couvercle.YMax)
        assert min(marges) >= MARGE_BOITIER - 1e-6, (nom_piece, marges)
        assert fermee.piece(nom_piece).forme.distToShape(
            fermee.piece("Platine moteur 1").forme)[0] == pytest.approx(0, abs=1e-6)
        forme = fermee.piece(nom_piece).forme
        for autre in contenu:
            if autre != nom_piece:
                assert forme.distToShape(fermee.piece(autre).forme)[0] >= MARGE_BOITIER - 1e-6


def test_la_boite_est_la_taille_au_dessus_du_necessaire(fermee):
    assert fermee.boite.reference == "GW 44 207"
    assert (fermee.boite.largeur, fermee.boite.hauteur, fermee.boite.profondeur) == (190, 140, 70)
    b = _bb(fermee, "Boîte étanche 1").united(_bb(fermee, "Couvercle 1"))
    assert (round(b.XLength), round(b.ZLength), round(b.YLength)) == (190, 140, 70)


def test_choisir_boite_prend_la_taille_au_dessus_de_la_plus_petite_qui_convient():
    petite, suivante = BOITES_GEWISS_44[0], BOITES_GEWISS_44[1]
    assert choisir_boite((1, 1, 1)) == suivante
    assert choisir_boite(petite.interieur()) == suivante
    with pytest.raises(BoiteTropPetite):
        choisir_boite(BOITES_GEWISS_44[-1].interieur())
    with pytest.raises(BoiteTropPetite):
        choisir_boite((10_000, 1, 1))


@pytest.mark.parametrize("position", ["fermee", "ouverte"])
def test_boitier_motorisation_et_capteurs_ne_heurtent_rien(nom, position):
    modele = construire(PREREGLAGES[nom], position=position)
    voulus = {("Pignon 1", "Crémaillère 1")}  # les dents engrènent
    for groupe in NOUVEAUX_GROUPES:
        for piece in modele.groupe(groupe):
            for autre in modele.pieces:
                if autre.nom == piece.nom or (piece.nom, autre.nom) in voulus:
                    continue
                if not piece.forme.BoundBox.intersect(autre.forme.BoundBox):
                    continue
                assert piece.forme.common(autre.forme).Volume < 1e-3, (piece.nom, autre.nom)



NOMS_PERCAGES = {"Passage de l’arbre", "Bouton local", "LED tricolore",
                 "Axe du levier", "Presse-étoupe câble", "Presse-étoupe capteurs"}


def _paroi(percage) -> str:
    return "Couvercle 1" if percage.face == "couvercle" else "Boîte étanche 1"


def _traverse(percage, modele) -> Part.Shape:
    """Un cylindre un peu plus fin que le perçage, qui traverse sa paroi."""
    rayon = (percage.diametre_mm - 0.2) / 2
    b = _bb(modele, _paroi(percage))
    if percage.face == "dessous":
        return Part.makeCylinder(rayon, BOITE_EP + 2, FreeCAD.Vector(percage.x_mm, percage.h_mm, b.ZMin - 1),
                                 FreeCAD.Vector(0, 0, 1))
    y = b.YMax - BOITE_EP if percage.face == "fond" else b.YMin
    return Part.makeCylinder(rayon, BOITE_EP + 2, FreeCAD.Vector(percage.x_mm, y - 1, percage.h_mm),
                             FreeCAD.Vector(0, 1, 0))


@pytest.mark.parametrize("cote", ["droite", "gauche"])
def test_chaque_percage_du_boitier_est_un_trou_dans_sa_paroi(nom, cote):
    modele = construire(replace(PREREGLAGES[nom], cote_rangement=cote))
    assert {p.nom for p in modele.percages_boitier} == NOMS_PERCAGES
    for percage in modele.percages_boitier:
        paroi = modele.piece(_paroi(percage)).forme
        trou = _traverse(percage, modele)
        assert paroi.common(trou).Volume < VIDE, percage
        # Le perçage est bien dans la paroi : un cylindre plus large la touche.
        plus_large = _traverse(replace(percage, diametre_mm=percage.diametre_mm + 4), modele)
        assert paroi.common(plus_large).Volume > 1, percage


def test_les_percages_sont_en_miroir_a_gauche(nom):
    droite = construire(PREREGLAGES[nom])
    gauche = construire(replace(PREREGLAGES[nom], cote_rangement="gauche"))
    largeur = droite.parametres.largeur
    assert sorted((p.nom, p.face, round(largeur - p.x_mm, 3), p.h_mm, p.diametre_mm)
                  for p in droite.percages_boitier) == \
        sorted((p.nom, p.face, round(p.x_mm, 3), p.h_mm, p.diametre_mm)
               for p in gauche.percages_boitier)


def test_les_percages_tombent_sur_leurs_pieces(fermee):
    par_nom = {p.nom: p for p in fermee.percages_boitier}
    pignon = _bb(fermee, "Pignon 1")
    arbre = par_nom["Passage de l’arbre"]
    assert arbre.face == "fond"
    assert (arbre.x_mm, arbre.h_mm) == pytest.approx(
        (_centre_x(pignon), (pignon.ZMin + pignon.ZMax) / 2), abs=0.05)
    for nom_piece in ("Bouton local", "LED tricolore"):
        b, p = _bb(fermee, f"{nom_piece} 1"), par_nom[nom_piece]
        assert p.face == "couvercle"
        assert (p.x_mm, p.h_mm) == pytest.approx((_centre_x(b), (b.ZMin + b.ZMax) / 2), abs=0.05)
        assert p.diametre_mm == pytest.approx(b.XLength, abs=0.05)
    levier = _bb(fermee, "Levier de débrayage 1")
    axe = par_nom["Axe du levier"]
    assert axe.face == "couvercle"
    assert levier.XMin < axe.x_mm < levier.XMax and levier.ZMin < axe.h_mm < levier.ZMax
    for lieu in ("câble", "capteurs"):
        p, pe = par_nom[f"Presse-étoupe {lieu}"], _bb(fermee, f"Presse-étoupe {lieu} 1")
        assert p.face == "dessous"
        assert (p.x_mm, p.h_mm) == pytest.approx((_centre_x(pe), (pe.YMin + pe.YMax) / 2), abs=0.05)
        assert pe.ZMax == pytest.approx(_bb(fermee, "Boîte étanche 1").ZMin)
