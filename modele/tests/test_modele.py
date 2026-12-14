"""La mécanique de la porte, vérifiée sur la géométrie des deux préréglages.

Repère du modèle (mm) : x le long du passage (de 0 à la largeur), de gauche à
droite vu du côté protégé ; y du côté protégé vers le mur ; z vers le haut
(seuil du passage en z = 0).
"""

import math
from dataclasses import replace

import FreeCAD
import Part
import pytest

from parametres import PREREGLAGES
from porte.cable import chemin_cable_capteurs, forme_cable
from porte.carte import PLAQUES
from porte.modele import CAPOT_EP, ENGAGEMENT_MIN, JEU_FENTE, VIS_PATINS, construire

NOMS = list(PREREGLAGES)
VIDE = 1e-6  # mm³ : en dessous, deux formes ne se touchent pas


@pytest.fixture(scope="module", params=NOMS)
def nom(request):
    return request.param


@pytest.fixture(scope="module")
def fermee(nom):
    return construire(PREREGLAGES[nom], position="fermee")


@pytest.fixture(scope="module")
def ouverte(nom):
    return construire(PREREGLAGES[nom], position="ouverte")


def _boite(x0, x1, y0, y1, z0, z1) -> Part.Shape:
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, FreeCAD.Vector(x0, y0, z0))


def _touchent(modele, volume: Part.Shape) -> list[str]:
    """Les pièces qui ont de la matière dans `volume`."""
    return [p.nom for p in modele.pieces if p.forme.common(volume).Volume > VIDE]


def _vantail(modele):
    return modele.piece("Vantail 1").forme.BoundBox


def test_le_passage_ouvert_est_libre_de_toute_piece(ouverte):
    p = ouverte.parametres
    passage = _boite(0, p.largeur, -1000, 1000, 0, p.hauteur)
    assert _touchent(ouverte, passage) == []


def test_le_vantail_ferme_couvre_tout_le_passage(fermee):
    p, v = fermee.parametres, _vantail(fermee)
    assert v.XMin < 0 and v.XMax > p.largeur
    assert v.ZMin < 0 and v.ZMax > p.hauteur


@pytest.mark.parametrize("position", ["fermee", "ouverte"])
def test_le_vantail_est_engage_d_au_moins_10_mm_en_haut_et_en_bas(nom, position):
    modele = construire(PREREGLAGES[nom], position=position)
    v = _vantail(modele)
    u = modele.piece("U du haut 1").forme.BoundBox
    assert ENGAGEMENT_MIN == 10
    assert v.ZMax - u.ZMin >= ENGAGEMENT_MIN
    assert u.YMin < v.YMin and v.YMax < u.YMax
    assert u.XMin <= v.XMin and v.XMax <= u.XMax
    for cote in (1, 2):
        c = modele.piece(f"Cornière de la fente basse {cote}").forme.BoundBox
        assert c.ZMax - v.ZMin >= ENGAGEMENT_MIN
        assert c.XMin <= v.XMin and v.XMax <= c.XMax


def test_la_fente_basse_est_formee_de_deux_cornieres_de_part_et_d_autre_du_vantail(fermee):
    v = _vantail(fermee)
    c1 = fermee.piece("Cornière de la fente basse 1").forme.BoundBox
    c2 = fermee.piece("Cornière de la fente basse 2").forme.BoundBox
    assert c1.YMax < v.YMin and c2.YMin > v.YMax


def test_la_fente_basse_est_ouverte_en_dessous_sur_toute_la_course(fermee, ouverte):
    """Rien sous le chant bas du vantail, entre les deux cornières, de la
    position fermée à la position rangée : la saleté tombe."""
    vf, vo = _vantail(fermee), _vantail(ouverte)
    c1 = fermee.piece("Cornière de la fente basse 1").forme.BoundBox
    c2 = fermee.piece("Cornière de la fente basse 2").forme.BoundBox
    dessous = _boite(vf.XMin, vo.XMax, c1.YMax, c2.YMin, -1000, vf.ZMin)
    for modele in (fermee, ouverte):
        assert _touchent(modele, dessous) == []


LONGUEUR_CADRE = {"350 × 450": 916, "400 × 500": 1016}


def test_longueur_du_cadre(nom, fermee, ouverte):
    """Le cadre porte le vantail fermé et rangé : deux montants de 40 mm, le
    boudin, le vantail (sa course + 2 × 15 mm de marge d’engrènement), sa
    course (passage + 42 mm) et un jeu de 10 mm en fin de rangement :
    2 × largeur + 216 mm."""
    cadre = fermee.boite_englobante()
    assert round(cadre.XLength) == LONGUEUR_CADRE[nom] == fermee.longueur_cadre
    for modele in (fermee, ouverte):
        v = _vantail(modele)
        assert cadre.XMin < v.XMin and v.XMax < cadre.XMax


def test_la_course_range_le_vantail_hors_du_passage(fermee, ouverte):
    p = fermee.parametres
    course = _vantail(ouverte).XMin - _vantail(fermee).XMin
    assert course == pytest.approx(fermee.course)
    assert _vantail(ouverte).XMin > p.largeur


def test_les_trous_de_fixation_sont_cotes_et_perces_dans_les_montants(fermee):
    trous = fermee.trous_fixation
    assert len(trous) >= 4
    montants = [p for p in fermee.pieces if p.designation == "Montant"]
    assert len(montants) == 2
    for trou in trous:
        assert trou.diametre_mm == 7
        axe = Part.makeCylinder(trou.diametre_mm / 2 - 0.5, 1000,
                                FreeCAD.Vector(trou.x_mm, -500, trou.z_mm), FreeCAD.Vector(0, 1, 0))
        # Le trou traverse la matière d’un montant : un fil plus fin n’y touche rien.
        assert any(m.forme.BoundBox.isInside(FreeCAD.Vector(trou.x_mm, 1, trou.z_mm)) for m in montants)
        assert _touchent(fermee, axe) == []


def test_les_angles_du_vantail_sont_arrondis_d_au_moins_5_mm(fermee):
    arcs = [a for a in fermee.piece("Vantail 1").forme.Edges
            if isinstance(a.Curve, Part.Circle)]
    assert len(arcs) == 8  # 4 angles, sur les deux faces
    assert min(a.Curve.Radius for a in arcs) >= 5


def test_vantail_en_aluminium_de_l_epaisseur_du_prereglage(nom, fermee):
    vantail = fermee.piece("Vantail 1")
    assert "Aluminium" in vantail.materiau
    assert vantail.forme.BoundBox.YLength == pytest.approx(PREREGLAGES[nom].epaisseur_vantail)


def test_la_cremaillere_module_1_est_vissee_sur_le_chant_haut_du_vantail(fermee):
    v = _vantail(fermee)
    c = fermee.piece("Crémaillère 1")
    assert "module 1" in c.section
    b = c.forme.BoundBox
    assert b.ZMin == pytest.approx(v.ZMax)
    assert b.XMin == pytest.approx(v.XMin) and b.XMax == pytest.approx(v.XMax)
    u = fermee.piece("U du haut 1").forme.BoundBox
    assert b.ZMax < u.ZMax and u.YMin < b.YMin and b.YMax < u.YMax
    # Une dent tous les π mm (module 1).
    assert fermee.dents_cremaillere == math.floor(b.XLength / math.pi)


def test_le_vantail_glisse_entre_des_patins_pehd_dans_le_u(fermee):
    patins = [p for p in fermee.pieces if p.designation == "Patin PEHD"]
    assert len(patins) == 2
    u = fermee.piece("U du haut 1").forme.BoundBox
    v = _vantail(fermee)
    for patin in patins:
        b = patin.forme.BoundBox
        assert "PEHD" in patin.materiau
        assert u.YMin <= b.YMin and b.YMax <= u.YMax and b.ZMin >= u.ZMin
        assert b.ZMax < v.ZMax
    assert sorted(p.forme.BoundBox.YMax < v.YMin for p in patins) == [False, True]


@pytest.mark.parametrize("nom", PREREGLAGES)
@pytest.mark.parametrize("cote", ["droite", "gauche"])
def test_les_patins_sont_visses_a_travers_les_ailes_du_u_sans_rien_toucher(nom, cote):
    """Ticket #30 : aucune colle ne tient sur le PEHD. Chaque vis 3,5 × 13
    entre par une aile du U dans son patin, sans atteindre la face où glisse le
    vantail ; sa tête ne touche ni une autre pièce ni la rallonge des capteurs."""
    modele = construire(replace(PREREGLAGES[nom], cote_rangement=cote))
    u = modele.piece("U du haut 1").forme.BoundBox
    vis = modele.fixations[VIS_PATINS]
    rallonge = forme_cable(chemin_cable_capteurs(modele))
    for i in (1, 2):
        patin = modele.piece(f"Patin PEHD {i}")
        siennes = [e for e in vis if e.sur == ("U du haut 1", patin.nom)]
        assert len(siennes) == math.ceil(patin.longueur_mm / 200) + 1
        xs = sorted(e.point[0] for e in siennes)
        assert xs[0] - u.XMin <= 60 and u.XMax - xs[-1] <= 60
        assert all(100 < b - a <= 220 for a, b in zip(xs, xs[1:]))
        for e in siennes:
            x, y, z = e.point
            s = e.sens[1]
            assert y == pytest.approx(u.YMin if s > 0 else u.YMax)
            pointe = Part.Vertex(x, y + s * 13, z)
            assert patin.forme.isInside(pointe.Point, 0.01, False)
            glisse = patin.forme.BoundBox.YMax if s > 0 else patin.forme.BoundBox.YMin
            assert abs(glisse - pointe.Point.y) >= 3
            tete = Part.makeCylinder(6.9 / 2, 2.6, FreeCAD.Vector(x, y, z), FreeCAD.Vector(0, -s, 0))
            for p in modele.pieces:
                assert p.forme.common(tete).Volume < 0.01, (p.nom, e)
            assert rallonge.distToShape(tete)[0] > 0, e


@pytest.mark.parametrize("nom", PREREGLAGES)
@pytest.mark.parametrize("cote", ["droite", "gauche"])
def test_la_lumiere_du_u_laisse_passer_le_pignon_et_l_arbre(nom, cote):
    modele = construire(replace(PREREGLAGES[nom], cote_rangement=cote))
    u, l = modele.piece("U du haut 1").forme, modele.lumiere_u
    b = u.BoundBox
    vide = Part.makeBox(l.largeur - 0.2, l.profondeur - 0.2, l.hauteur - 0.2,
                        FreeCAD.Vector(l.x0 + 0.1, b.YMin + 0.1, b.ZMax - l.hauteur + 0.1))
    assert u.common(vide).Volume < 0.01
    pignon = modele.piece("Pignon 1").forme.BoundBox
    assert l.x0 < pignon.XMin and pignon.XMax < l.x1
    assert b.YMin + l.profondeur > pignon.YMax and b.ZMax - l.hauteur < pignon.ZMin


def test_le_boudin_epdm_est_sur_le_bord_de_fermeture(fermee):
    """Rangé à droite, le vantail ferme vers la gauche : le boudin est sur son
    bord gauche."""
    v = _vantail(fermee)
    boudin = fermee.piece("Boudin EPDM 1")
    assert "EPDM" in boudin.materiau
    b = boudin.forme.BoundBox
    assert b.XMax == pytest.approx(v.XMin)
    assert v.ZMin < b.ZMin and b.ZMax < v.ZMax


def test_le_capot_couvre_le_vantail_range(ouverte):
    v = _vantail(ouverte)
    capot = ouverte.piece("Capot 1").forme.BoundBox
    assert capot.XMin <= v.XMin and v.XMax <= capot.XMax
    assert capot.YMin < v.YMin  # côté protégé
    assert capot.ZMax > ouverte.piece("Crémaillère 1").forme.BoundBox.ZMax


@pytest.mark.parametrize("position", ["fermee", "ouverte"])
def test_le_cote_gauche_est_le_miroir_exact_du_cote_droit(nom, position):
    droite = construire(PREREGLAGES[nom], position=position)
    gauche = construire(replace(PREREGLAGES[nom], cote_rangement="gauche"), position=position)
    largeur = droite.parametres.largeur
    assert [p.nom for p in gauche.pieces] == [p.nom for p in droite.pieces]
    # Une carte change de côté avec la porte, mais garde son sens : ses composants
    # ne se retournent pas, on ne soude qu’une seule carte.
    carte = {c.nom: plaque.nom for plaque in PLAQUES for c in plaque.composants}
    for d, g in zip(droite.pieces, gauche.pieces):
        bd, bg = d.forme.BoundBox, g.forme.BoundBox
        if d.nom in carte:
            cd, cg = (m.piece(carte[d.nom]).forme.BoundBox for m in (droite, gauche))
            assert bg.XMin - cg.XMin == pytest.approx(bd.XMin - cd.XMin, abs=1e-6), d.nom
            assert (bg.ZMin, bg.YMin) == pytest.approx((bd.ZMin, bd.YMin), abs=1e-6), d.nom
            assert g.forme.Volume == pytest.approx(d.forme.Volume, rel=1e-9), d.nom
            continue
        assert bg.XMin == pytest.approx(largeur - bd.XMax, abs=1e-6), d.nom
        assert bg.XMax == pytest.approx(largeur - bd.XMin, abs=1e-6), d.nom
        for axe in ("YMin", "YMax", "ZMin", "ZMax"):
            assert getattr(bg, axe) == pytest.approx(getattr(bd, axe), abs=1e-6), d.nom
        assert g.forme.Volume == pytest.approx(d.forme.Volume, rel=1e-9), d.nom
        if d.designation == "Chargeur":
            # Sa place est le miroir, pas lui : son écran et ses boutons gardent leur sens.
            meme = d.forme.copy()
            meme.translate(FreeCAD.Vector(bg.XMin - bd.XMin, 0, 0))
            assert meme.common(g.forme).Volume == pytest.approx(g.forme.Volume, rel=1e-6), d.nom
            continue
        miroir = d.forme.mirror(FreeCAD.Vector(largeur / 2, 0, 0), FreeCAD.Vector(1, 0, 0))
        assert miroir.common(g.forme).Volume == pytest.approx(g.forme.Volume, rel=1e-6), d.nom
    assert sorted((largeur - t.x_mm, t.z_mm) for t in droite.trous_fixation) == \
        sorted((t.x_mm, t.z_mm) for t in gauche.trous_fixation)


# --- La zone de rangement fermée ---------------------------------------------

COTES = ["droite", "gauche"]
# Ce qui coulisse avec le vantail.
MOBILES = ("Vantail 1", "Crémaillère 1", "Boudin EPDM 1", "Aimant 1")


def _boite_x(largeur, cote, x0, x1, y0, y1, z0, z1) -> Part.Shape:
    """Un pavé donné en x comme si la porte était rangée à droite : rangée à
    gauche, x devient largeur − x."""
    if cote == "gauche":
        x0, x1 = largeur - x1, largeur - x0
    return _boite(x0, x1, y0, y1, z0, z1)


def _x_droite(largeur, cote, b) -> tuple[float, float]:
    """XMin et XMax d’une boîte englobante, ramenés au côté droit."""
    return (b.XMin, b.XMax) if cote == "droite" else (largeur - b.XMax, largeur - b.XMin)


@pytest.mark.parametrize("cote", COTES)
def test_porte_fermee_aucun_chemin_ne_contourne_le_vantail_par_la_zone_de_rangement(nom, cote):
    """Le vide autour du vantail fermé, de part et d’autre de la limite entre le
    passage et la zone de rangement, du dessous du cadre au toit du capot.

    Le vantail est épaissi du jeu de la fente basse de chaque côté : les fentes
    de ce jeu le long du vantail sont admises (ce sont celles du guidage), tout
    jour plus large ouvrirait un chemin. Le côté du mur (derrière le vantail,
    dans le passage) et le côté protégé (devant) doivent être deux vides
    séparés. Au-dessus du passage, le vide s’arrête au dos du U : la fente
    entre le U et le mur se vérifie dans la zone de rangement."""
    modele = construire(replace(PREREGLAGES[nom], cote_rangement=cote), position="fermee")
    p = modele.parametres
    L, H = p.largeur, p.hauteur
    v = _vantail(modele)
    capot = modele.piece("Capot 1").forme.BoundBox
    u = modele.piece("U du haut 1").forme.BoundBox
    cadre = _boite_englobante(modele.groupe("Cadre"))
    debut_capot, _ = _x_droite(L, cote, capot)
    montant = next(m for m in modele.groupe("Cadre")
                   if _x_droite(L, cote, m.forme.BoundBox)[0] > L).forme.BoundBox
    fin_rangement, _ = _x_droite(L, cote, montant)
    toit = capot.ZMax - CAPOT_EP
    mur = cadre.YMax
    avant = L - 15

    zone = _boite_x(L, cote, debut_capot, fin_rangement, 0, mur, cadre.ZMin, toit).fuse([
        _boite_x(L, cote, avant, debut_capot, 0, mur, cadre.ZMin, H),
        _boite_x(L, cote, avant, debut_capot, 0, u.YMax, H, toit),
    ])
    epaissi = _boite(v.XMin, v.XMax, v.YMin - JEU_FENTE - 0.01, v.YMax + JEU_FENTE + 0.01,
                     v.ZMin, v.ZMax)
    pleins = [x.forme for x in modele.pieces if x.forme.BoundBox.intersect(zone.BoundBox)]
    vide = zone.cut(pleins + [epaissi])

    x = L - 10 if cote == "droite" else 10
    mur_cote = FreeCAD.Vector(x, (v.YMax + mur) / 2, H / 2)
    protege = FreeCAD.Vector(x, v.YMin / 2, H / 2)

    def poche(point):
        return next(i for i, s in enumerate(vide.Solids) if s.isInside(point, 1e-6, False))

    assert poche(mur_cote) != poche(protege)


@pytest.mark.parametrize("cote", COTES)
def test_le_vantail_coulisse_le_long_de_la_cloison_au_jeu_de_la_fente_basse(nom, cote):
    """Ce qui ferme la zone de rangement derrière le vantail : la cloison arrière
    et le couvre-joint. Le vantail et ce qu’il porte ne coulissent que le long
    de x : leur volume balayé est la boîte de leurs deux positions extrêmes."""
    parametres = replace(PREREGLAGES[nom], cote_rangement=cote)
    fermee = construire(parametres, position="fermee")
    ouverte = construire(parametres, position="ouverte")
    for nom_piece in ("Cloison arrière 1", "Couvre-joint 1"):
        fixe = fermee.piece(nom_piece).forme
        assert fixe.BoundBox.isInside(ouverte.piece(nom_piece).forme.BoundBox)  # fixe
        for mobile in MOBILES:
            b = fermee.piece(mobile).forme.BoundBox
            b.add(ouverte.piece(mobile).forme.BoundBox)
            balaye = _boite(b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax)
            assert fixe.distToShape(balaye)[0] >= JEU_FENTE - 1e-6, (nom_piece, mobile)
    # Le jeu entre le vantail et la cloison est celui de la fente basse.
    cloison = fermee.piece("Cloison arrière 1").forme
    for modele in (fermee, ouverte):
        assert cloison.distToShape(modele.piece("Vantail 1").forme)[0] == \
            pytest.approx(JEU_FENTE, abs=1e-6)


def test_le_couvre_joint_ferme_le_dessus_entre_le_u_et_le_mur(fermee):
    """Sans lui, une fente de 20 mm monte du côté du mur, entre le dos du U et
    le mur, sur toute la longueur du cadre."""
    u = fermee.piece("U du haut 1").forme.BoundBox
    c = fermee.piece("Couvre-joint 1").forme.BoundBox
    cadre = _boite_englobante(fermee.groupe("Cadre"))
    assert c.ZMin == pytest.approx(u.ZMax)
    assert c.YMin < u.YMax and c.YMax == pytest.approx(cadre.YMax)
    assert c.XMin == pytest.approx(u.XMin) and c.XMax == pytest.approx(u.XMax)
    assert fermee.piece("Couvre-joint 1").forme.distToShape(fermee.piece("U du haut 1").forme)[0] \
        == pytest.approx(0, abs=1e-6)


def _boite_englobante(pieces) -> FreeCAD.BoundBox:
    b = FreeCAD.BoundBox()
    for piece in pieces:
        b.add(piece.forme.BoundBox)
    return b


@pytest.mark.parametrize("cote", ["droite", "gauche"])
def test_les_pieces_mobiles_sont_celles_qui_glissent_de_la_course(nom, cote):
    """L’animation de l’accueil fait glisser les pièces mobiles du modèle :
    ce sont exactement celles qui bougent du vantail fermé au vantail rangé,
    toutes de la course, vers le côté de rangement."""
    parametres = replace(PREREGLAGES[nom], cote_rangement=cote)
    fermee = construire(parametres, position="fermee")
    ouverte = construire(parametres, position="ouverte")
    assert fermee.mobiles == ouverte.mobiles
    assert {"Vantail 1", "Crémaillère 1", "Boudin EPDM 1", "Aimant 1"} == set(fermee.mobiles)
    sens = 1 if cote == "droite" else -1
    for avant in fermee.pieces:
        apres = ouverte.piece(avant.nom)
        dx = apres.forme.BoundBox.XMin - avant.forme.BoundBox.XMin
        if avant.nom in fermee.mobiles:
            assert dx == pytest.approx(sens * fermee.course, abs=0.01), avant.nom
        else:
            assert dx == pytest.approx(0, abs=0.01), avant.nom
