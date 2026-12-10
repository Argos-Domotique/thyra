import FreeCAD
import Part
import pytest

from porte.dessin import Case, axes, couper, echelle_pour, mm, projeter

V = FreeCAD.Vector


def _boite():
    return Part.makeBox(100, 200, 300, V(1000, 2000, 3000))


@pytest.mark.parametrize("direction, u, v", [
    ((0, -1, 0), (1, 0, 0), (0, 0, 1)),   # de face, depuis le côté protégé
    ((0, 1, 0), (-1, 0, 0), (0, 0, 1)),   # depuis le mur
    ((-1, 0, 0), (0, -1, 0), (0, 0, 1)),  # de gauche
    ((1, 0, 0), (0, 1, 0), (0, 0, 1)),    # de droite
    ((0, 0, 1), (1, 0, 0), (0, 1, 0)),    # de dessus
])
def test_repere_de_l_ecran(direction, u, v):
    eu, ev, ew = axes(direction)
    assert tuple(eu) == pytest.approx(u)
    assert tuple(ev) == pytest.approx(v)
    assert tuple(ew) == pytest.approx(direction)


def test_vue_de_face_garde_les_cotes_du_modele():
    vue = projeter([_boite()], (0, -1, 0))
    assert vue.boite() == pytest.approx((1000, 3000, 1100, 3300))
    assert len(vue.traits) == 4  # un rectangle, arêtes cachées retirées


def test_vue_de_dessus_et_de_cote():
    assert projeter([_boite()], (0, 0, 1)).boite() == pytest.approx((1000, 2000, 1100, 2200))
    assert projeter([_boite()], (1, 0, 0)).boite() == pytest.approx((2000, 3000, 2200, 3300))


def test_les_traits_sont_tries():
    vue = projeter([_boite(), Part.makeCylinder(50, 100, V(0, 0, 0))], (1, -1, 1))
    assert list(vue.traits) == sorted(vue.traits)


def test_couper_garde_l_arriere_du_plan_et_trace_la_section():
    gardees, sections = couper([_boite()], (1, 0, 0), 1040)
    assert len(gardees) == 1
    assert gardees[0].BoundBox.XMax == pytest.approx(1040)
    assert gardees[0].BoundBox.XMin == pytest.approx(1000)
    assert len(sections) == 4
    vue = projeter(gardees, (1, 0, 0), sections)
    assert len(vue.coupes) == 4
    assert vue.boite() == pytest.approx((2000, 3000, 2200, 3300))
    # Une pièce entièrement devant le plan disparaît ; derrière, elle reste entière.
    assert couper([_boite()], (1, 0, 0), 900) == ([], [])
    gardees, sections = couper([_boite()], (1, 0, 0), 2000)
    assert len(gardees) == 1 and sections == []


def test_echelle_normalisee():
    vue = projeter([_boite()], (0, -1, 0))  # 100 × 300 mm
    assert echelle_pour(vue, 50, 50) == 10
    assert echelle_pour(vue, 50, 20) == 20


def test_mm():
    assert mm(20) == "20"
    assert mm(16.5) == "16,5"
    assert mm(-0.01) == "0"
    assert mm(12.34) == "12,3"


def test_grille():
    lignes = Case(0, 0, 300, 100).grille(2, 3, poids=[1, 1, 1])
    assert lignes[0][0] == Case(0, 50, 100, 100)
    assert lignes[1][2] == Case(200, 0, 300, 50)
