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
from porte.modele import ENGAGEMENT_MIN, construire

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
    for d, g in zip(droite.pieces, gauche.pieces):
        bd, bg = d.forme.BoundBox, g.forme.BoundBox
        assert bg.XMin == pytest.approx(largeur - bd.XMax, abs=1e-6), d.nom
        assert bg.XMax == pytest.approx(largeur - bd.XMin, abs=1e-6), d.nom
        for axe in ("YMin", "YMax", "ZMin", "ZMax"):
            assert getattr(bg, axe) == pytest.approx(getattr(bd, axe), abs=1e-6), d.nom
        assert g.forme.Volume == pytest.approx(d.forme.Volume, rel=1e-9), d.nom
        miroir = d.forme.mirror(FreeCAD.Vector(largeur / 2, 0, 0), FreeCAD.Vector(1, 0, 0))
        assert miroir.common(g.forme).Volume == pytest.approx(g.forme.Volume, rel=1e-6), d.nom
    assert sorted((largeur - t.x_mm, t.z_mm) for t in droite.trous_fixation) == \
        sorted((t.x_mm, t.z_mm) for t in gauche.trous_fixation)
