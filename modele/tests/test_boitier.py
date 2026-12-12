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
from porte.carte import ENTRETOISE, PLAQUES
from porte.boitier import (
    BESOIN,
    BOITE,
    BOITE_EP,
    CALE_PLATINE,
    COUVERCLE_EP,
    DEBATTEMENT_DEBRAYAGE,
    MARGE_ENGRENEMENT,
    ECROUS_CAPTEURS,
    PORTEE_REED,
    RIVETS_PATTES,
    RONDELLES_CAPTEURS,
    VIS_CAPTEURS,
    VIS_PLATINE,
    VOLUME_ELECTRONIQUE,
    BoiteTropPetite,
    FOND_EP,
    PIEDS,
    PLATINE_EP,
    PLOT_HAUTEUR,
    PLOTS,
)
from porte.debrayage import BERCEAU_EP
from porte.livrables import nom_fichier
from porte.modele import MODULE, construire

NOMS = list(PREREGLAGES)
VIDE = 1e-6  # mm³
RONDELLE_M3_EP = 0.5  # mm (ISO 7089)
COMMITES = Path(__file__).resolve().parents[2] / "docs-site" / "static" / "porte"

PIECES_NOMMEES = [
    "Boîte étanche 1", "Couvercle 1", "Platine moteur 1", "Berceau du moteur 1", "Moteur 1", "Accouplement 1", "Arbre 1",
    "Joint à lèvre 1", "Pignon 1", "Levier de débrayage 1", "Contact débrayée 1",
    "Carte principale 1", "Carte de la réserve 1", "Chargeur 1", "Module ESP32-S3 U1 1",
    "Module DRV8871 U2 1", "Supercondensateur cellule 1 1", "Bornier J3 1", "Capteur reed fermée 1", "Capteur reed ouverte 1",
    "Patte du capteur fermée 1", "Patte du capteur ouverte 1", "Aimant 1", "LED tricolore 1", "Bouton local 1",
    "Presse-étoupe câble 1", "Presse-étoupe capteurs 1", "Support du boîtier 1",
    "Axe du levier 1", "Ressort du levier 1", "Patte du ressort 1", "Presse-étoupe du levier 1",
    "Bague d’arrêt 1", "Manivelle 1", "Moyeu du levier 1", "Moyeu de la manivelle 1", "Mousse du joint 1",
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
    # Les deux boîtiers se font face, ampoule et aimant à la même hauteur ; le
    # capteur est du côté protégé de l’aimant, à portée d’après sa fiche.
    assert (a.ZMin, a.ZMax) == pytest.approx((c.ZMin, c.ZMax), abs=0.01)
    assert 0 < a.YMin - c.YMax <= PORTEE_REED
    # L’autre capteur est bien au-delà de la distance où il se relâche (19 mm).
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
    fond = _bb(modele, "Boîte étanche 1").YMax - PIEDS
    contact = support.forme.common(_boite_y(support.forme.BoundBox, fond, fond + 0.1))
    assert contact.Volume > 0.1 * 1000  # plus de 10 cm² sur 0,1 mm


def _boite_y(b, y0, y1):
    return Part.makeBox(b.XLength, y1 - y0, b.ZLength, FreeCAD.Vector(b.XMin, y0, b.ZMin))


def _ecart(a, b):
    """La distance entre deux boîtes englobantes."""
    axes = (("XMin", "XMax"), ("YMin", "YMax"), ("ZMin", "ZMax"))
    return sum(max(getattr(b, bas) - getattr(a, haut), getattr(a, bas) - getattr(b, haut), 0) ** 2
               for bas, haut in axes) ** 0.5


# --- La boîte Gewiss GW 44 208 (ticket #34) ---------------------------------------
# Cotes de la fiche et du modèle STEP du fabricant (sources dans porte/boitier.py).

PORTES_PAR_LE_COUVERCLE = {"Presse-étoupe du levier 1", "Axe du levier 1", "Bague d’arrêt 1",
                           "Moyeu de la manivelle 1", "Manivelle 1"}


def test_la_boite_et_son_couvercle_ont_les_cotes_de_la_fiche(fermee):
    """Dehors 254 × 200 × 98, dont 2 mm de pieds et un couvercle de 28 ; dedans
    la fiche annonce 240 × 190 × 90."""
    corps, couvercle = _bb(fermee, "Boîte étanche 1"), _bb(fermee, "Couvercle 1")
    tout = corps.united(couvercle)
    assert (tout.XLength, tout.ZLength, tout.YLength) == pytest.approx((254, 200, 98), abs=0.1)
    assert couvercle.YLength == pytest.approx(28, abs=0.1)
    assert PIEDS == 2
    largeur, hauteur, profondeur = fermee.boite.interieur()
    assert (largeur, hauteur, profondeur) == pytest.approx((240, 190, 90), abs=6)
    assert largeur <= 240 and hauteur <= 190  # au plus étroit, dans le couvercle
    assert fermee.boite.reference == "GW 44 208"
    assert "gewiss.com" in fermee.boite.source


def test_la_boite_a_ses_quatre_colonnes_de_vis_et_ses_plots(fermee):
    """Le contenu ne peut aller ni dans les coins, où sont les vis du
    couvercle, ni dans les plots du fond."""
    boite, b = fermee.piece("Boîte étanche 1").forme, _bb(fermee, "Boîte étanche 1")
    couvercle, c = fermee.piece("Couvercle 1").forme, _bb(fermee, "Couvercle 1")
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = b.Center.x + sx * 112, b.Center.z + sz * 85
            assert boite.isInside(FreeCAD.Vector(x, b.Center.y, z), 1e-6, True)
            assert couvercle.isInside(FreeCAD.Vector(x, c.YMin + 10, z), 1e-6, True)
    y_plot = b.YMax - PIEDS - FOND_EP - PLOT_HAUTEUR
    for x, z in PLOTS:
        def dans(y):
            return boite.isInside(FreeCAD.Vector(b.Center.x + x + 2.5, y, b.Center.z + z), 1e-6, True)
        assert dans(y_plot + 0.1) and not dans(y_plot - 0.1)


@pytest.mark.parametrize("cote", ["droite", "gauche"])
@pytest.mark.parametrize("pose", [0.0, 1.0])
def test_tout_tient_dans_la_boite_avec_la_marge(nom, cote, pose):
    """Le moteur, l’électronique, la réserve et le débrayage, levier baissé ou
    levé : MARGE_BOITIER au moins jusqu’aux parois, aux colonnes des vis et à la
    face du couvercle (sauf ce que le couvercle porte)."""
    modele = construire(replace(PREREGLAGES[nom], cote_rangement=cote), debrayage=pose)
    boite, couvercle = modele.piece("Boîte étanche 1"), modele.piece("Couvercle 1")
    dedans = [p for p in modele.groupe("Électronique")] + [
        modele.piece(n) for n in ("Moteur 1", "Berceau du moteur 1", "Moyeu de la manivelle 1", "Manivelle 1")]
    assert {"Supercondensateur", "Chargeur", "Carte principale"} <= {p.designation for p in dedans}
    assert MARGE_BOITIER > 0
    for piece in dedans:
        assert piece.forme.distToShape(boite.forme)[0] >= MARGE_BOITIER - 1e-6, piece.nom
        assert piece.forme.distToShape(couvercle.forme)[0] >= MARGE_BOITIER - 1e-6, piece.nom
    for n in PORTES_PAR_LE_COUVERCLE | {"Platine moteur 1", "Accouplement 1"}:
        assert modele.piece(n).forme.common(boite.forme).Volume < VIDE, n


def test_le_boitier_garde_la_marge_entre_le_moteur_et_les_modules(fermee):
    """Entre deux blocs ; au fond, le moteur est vissé sur le berceau, le contact
    sur la platine, une rondelle entre eux, les cartes et le chargeur sur leurs
    entretoises."""
    au_fond = {"Moteur 1": BERCEAU_EP, "Contact débrayée 1": RONDELLE_M3_EP}
    # Chaque bloc : la carte avec tous ses composants, d’un seul tenant.
    blocs = {"Moteur 1": ["Moteur 1"], "Contact débrayée 1": ["Contact débrayée 1"],
             "Chargeur 1": ["Chargeur 1"],
             **{p.nom: [p.nom, *(c.nom for c in p.composants)] for p in PLAQUES}}
    assert {n for noms in blocs.values() for n in noms} == {"Moteur 1"} | {
        p.nom for p in fermee.groupe("Électronique")}
    for nom_piece, noms in blocs.items():
        assert fermee.piece(nom_piece).forme.distToShape(
            fermee.piece("Platine moteur 1").forme)[0] == pytest.approx(
                au_fond.get(nom_piece, ENTRETOISE), abs=1e-6)
        for autre, autres in blocs.items():
            if autre == nom_piece:
                continue
            for n in noms:
                for m in autres:
                    ecart = _ecart(_bb(fermee, n), _bb(fermee, m))
                    assert ecart >= MARGE_BOITIER - 1e-6, (n, m, ecart)


def test_la_boite_loge_le_besoin_que_calcule_le_modele():
    """Ticket #32 : le volume nécessaire ; une boîte trop petite est refusée."""
    largeur, hauteur, profondeur = VOLUME_ELECTRONIQUE
    assert BESOIN[0] >= largeur + 2 * MARGE_BOITIER
    assert BESOIN[1] >= hauteur + 3 * MARGE_BOITIER
    assert BESOIN[2] >= profondeur + MARGE_BOITIER
    BOITE.verifier(BESOIN)
    with pytest.raises(BoiteTropPetite, match="GW 44 208"):
        BOITE.verifier((10_000, 1, 1))


@pytest.mark.parametrize("cote", ["droite", "gauche"])
def test_la_platine_se_visse_dans_quatre_plots_par_devant_cartes_posees(nom, cote):
    """Une vis M3 × 20 et une cale de 10 mm par plot : la tête est accessible au
    tournevis par la boîte ouverte, et il reste de quoi tenir dans le plot."""
    modele = construire(replace(PREREGLAGES[nom], cote_rangement=cote))
    platine, b = _bb(modele, "Platine moteur 1"), _bb(modele, "Boîte étanche 1")
    vis = modele.fixations[VIS_PLATINE]
    assert len(vis) == 4
    plots = {(round(b.Center.x + x, 1), round(b.Center.z + z, 1)) for x, z in PLOTS}
    for e in vis:
        x, y, z = e.point
        assert (round(x, 1), round(z, 1)) in plots
        assert y == pytest.approx(platine.YMin)
        tournevis = Part.makeCylinder(3, 200, FreeCAD.Vector(x, y, z), FreeCAD.Vector(0, -1, 0))
        tete = Part.makeCylinder(2.9, 3, FreeCAD.Vector(x, y, z), FreeCAD.Vector(0, -1, 0))
        for piece in modele.pieces:
            # Le couvercle et ce qu’il porte viennent après.
            if piece.groupe in ("Motorisation", "Électronique") or piece.nom == "Boîte étanche 1":
                assert piece.forme.common(tournevis).Volume < VIDE, piece.nom
                assert piece.forme.common(tete).Volume < VIDE, piece.nom
        tige = Part.makeCylinder(1.5, PLATINE_EP, FreeCAD.Vector(x, y, z), FreeCAD.Vector(0, 1, 0))
        assert modele.piece("Platine moteur 1").forme.common(tige).Volume < VIDE
    assert platine.YMax + CALE_PLATINE + PLOT_HAUTEUR + FOND_EP + PIEDS == pytest.approx(b.YMax)
    assert 6 <= 20 - PLATINE_EP - CALE_PLATINE < PLOT_HAUTEUR


@pytest.mark.parametrize("pose", [0.0, 1.0])
def test_l_accouplement_tient_entre_le_reducteur_et_le_fond(nom, pose):
    """Ø 14 × 25, dans l’axe de l’arbre : il traversait le fond avant."""
    modele = construire(PREREGLAGES[nom], debrayage=pose)
    a, arbre, moteur = (_bb(modele, n) for n in ("Accouplement 1", "Arbre 1", "Moteur 1"))
    assert (a.XLength, a.YLength, a.ZLength) == pytest.approx((14, 25, 14), abs=0.01)
    assert (a.Center.x, a.Center.z) == pytest.approx((arbre.Center.x, arbre.Center.z), abs=0.01)
    assert a.YMin > moteur.YMax
    assert a.YMax < _bb(modele, "Boîte étanche 1").YMax - PIEDS - FOND_EP - 1
    assert a.YMax - arbre.YMin >= 12  # l’arbre y entre d’une moitié


@pytest.mark.parametrize("cote", ["droite", "gauche"])
def test_les_vis_du_support_ne_touchent_que_le_fond(nom, cote):
    """Têtes et rondelles Ø 9 à plat dedans, entre les nervures, sous la platine."""
    modele = construire(replace(PREREGLAGES[nom], cote_rangement=cote))
    b, trous = _bb(modele, "Boîte étanche 1"), [p for p in modele.percages_boitier
                                                if p.nom.startswith("Vis du support")]
    assert len(trous) == 4
    y = b.YMax - PIEDS - FOND_EP
    support = modele.piece("Support du boîtier 1").forme
    for p in trous:
        tete = Part.makeCylinder(4.5, 5, FreeCAD.Vector(p.x_mm, y, p.h_mm), FreeCAD.Vector(0, -1, 0))
        for piece in modele.groupe("Boîtier") + modele.groupe("Motorisation"):
            assert piece.forme.common(tete).Volume < VIDE, piece.nom
        tige = Part.makeCylinder(2, 5.4, FreeCAD.Vector(p.x_mm, y, p.h_mm), FreeCAD.Vector(0, 1, 0))
        assert support.common(tige).Volume < VIDE
        assert support.isInside(FreeCAD.Vector(p.x_mm + 4, y + FOND_EP + 1, p.h_mm), 1e-6, True)


def test_chaque_percage_de_la_boite_dit_ce_qui_le_rend_etanche(fermee):
    """La boîte est annoncée IP56 entière : chaque trou reçoit une pièce ou un
    joint."""
    attendu = {"Passage de l’arbre": "joint à lèvre", "Bouton local": "joint du bouton",
               "LED tricolore": "support", "Axe du levier": "presse-étoupe",
               "Presse-étoupe câble": "presse-étoupe", "Presse-étoupe capteurs": "presse-étoupe",
               **{f"Vis du support {i}": "mastic" for i in range(1, 5)}}
    assert {p.nom for p in fermee.percages_boitier} == set(attendu)
    for p in fermee.percages_boitier:
        assert attendu[p.nom] in p.etancheite, p.nom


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
                 "Axe du levier", "Presse-étoupe câble", "Presse-étoupe capteurs",
                 *(f"Vis du support {i}" for i in range(1, 5))}


def _paroi(percage) -> str:
    return "Couvercle 1" if percage.face == "couvercle" else "Boîte étanche 1"


def _traverse(percage, modele) -> Part.Shape:
    """Un cylindre un peu plus fin que le perçage, qui traverse sa paroi."""
    rayon = (percage.diametre_mm - 0.2) / 2
    b = _bb(modele, _paroi(percage))
    if percage.face == "dessous":
        return Part.makeCylinder(rayon, BOITE_EP + 2, FreeCAD.Vector(percage.x_mm, percage.h_mm, b.ZMin - 1),
                                 FreeCAD.Vector(0, 0, 1))
    y = b.YMax - PIEDS - FOND_EP if percage.face == "fond" else b.YMin
    ep = FOND_EP if percage.face == "fond" else COUVERCLE_EP
    return Part.makeCylinder(rayon, ep + 2, FreeCAD.Vector(percage.x_mm, y - 1, percage.h_mm),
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


# --- Le capteur Littelfuse 59140-010 (ticket #29) -------------------------------
# Cotes de la fiche « 59140 Series », Littelfuse, révision du 20 septembre 2023.

CAPTEURS = ("Capteur reed fermée 1", "Capteur reed ouverte 1")


@pytest.mark.parametrize("boitier", [*CAPTEURS, "Aimant 1"])
def test_le_capteur_et_son_aimant_ont_les_cotes_de_la_fiche(fermee, boitier):
    """Boîtier de 23 × 14 × 6 mm, bride de 3 mm d’épais sur 6,5 de haut, deux
    trous de 3,2 × 3,81 à 14 mm d’entraxe, à 11 mm du bord du corps."""
    forme = fermee.piece(boitier).forme
    b = forme.BoundBox
    assert (b.XLength, b.YLength, b.ZLength) == pytest.approx((23, 6, 14), abs=0.01)
    corps = 23 * 6 * 7.5
    bride = 23 * 3 * 6.5 - 2 * 3 * 3.2 * 3.81
    assert forme.Volume == pytest.approx(corps + bride, rel=0.01)
    for dx in (-7, 7):
        vis = Part.makeCylinder(1.5, 8, FreeCAD.Vector(_centre_x(b) + dx, b.YMin - 1, b.ZMax - 11),
                                FreeCAD.Vector(0, 1, 0))
        assert forme.common(vis).Volume < VIDE  # une vis M3 y passe
        assert vis.BoundBox.ZMin > b.ZMin


def test_la_portee_retenue_est_celle_que_la_fiche_garantit():
    assert PORTEE_REED == 6.8


@pytest.mark.parametrize("cote", ["droite", "gauche"])
@pytest.mark.parametrize("lieu", ["fermée", "ouverte"])
def test_le_capteur_se_visse_par_sa_bride_sur_une_patte_rivetee_au_u(nom, cote, lieu):
    """La patte est rivetée sur l’aile avant du U, au-dessus des patins, et
    porte le capteur derrière elle : chaque rivet passe dans un trou de la
    patte, chaque vis dans un trou de la patte et un de la bride."""
    modele = construire(replace(PREREGLAGES[nom], cote_rangement=cote))
    patte, capteur = f"Patte du capteur {lieu} 1", f"Capteur reed {lieu} 1"
    assert _bb(modele, patte).YMax == pytest.approx(_bb(modele, "U du haut 1").YMin)
    assert _bb(modele, capteur).YMin == pytest.approx(_bb(modele, patte).YMax)

    def places(cle, piece):
        return [e for e in modele.fixations[cle] if set(e.sur) == {patte, piece}]

    vis, rivets = places(VIS_CAPTEURS, capteur), places(RIVETS_PATTES, "U du haut 1")
    assert len(vis) == len(rivets) == 2
    for cle in (ECROUS_CAPTEURS, RONDELLES_CAPTEURS):
        assert sorted((e.point[0], e.point[2]) for e in places(cle, capteur)) == \
            sorted((e.point[0], e.point[2]) for e in vis), cle
    for e, diametre, pieces in [(e, 3, (patte, capteur)) for e in vis] + [(e, 4.8, (patte,)) for e in rivets]:
        x, y, z = e.point
        tige = Part.makeCylinder(diametre / 2, 12, FreeCAD.Vector(x, y - 1, z), FreeCAD.Vector(0, 1, 0))
        for piece in pieces:
            b = _bb(modele, piece)
            assert modele.piece(piece).forme.common(tige).Volume < VIDE, piece
            assert b.XMin < x < b.XMax and b.ZMin < z < b.ZMax
    for e in rivets:  # le bulbe, dans le U, au-dessus du patin
        assert e.point[2] - 4 > _bb(modele, "Patin PEHD 1").ZMax


@pytest.mark.parametrize("position", ["fermee", "ouverte"])
def test_la_visserie_du_capteur_ne_touche_pas_l_aimant(nom, position):
    """Vis M3 × 10 sous la patte de 1,5 mm : le bout de la vis et son écrou
    restent en deçà de l’aimant qui défile devant eux."""
    modele = construire(PREREGLAGES[nom], position=position)
    bout = _bb(modele, "Patte du capteur fermée 1").YMin + 10
    serre = 1.5 + 3 + 0.5 + 4  # patte, bride, rondelle, écrou frein : la vis dépasse
    assert serre <= 10
    assert bout + 2 <= _bb(modele, "Aimant 1").YMin
