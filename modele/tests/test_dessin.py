import math

import FreeCAD
import Part
import pytest

from porte.dessin import (MEME_ENCRE, Case, Planche, axes, couper, echelle_pour, epurer, mm,
                          projeter)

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


# --- Une seule écriture pour la même encre ---
# Les écarts relevés entre FreeCAD 26.3 sous macOS (ARM) et sous Linux (x86).


def _cercle(cx, cy, rayon, points=24, de=0.0, a=2 * math.pi):
    angles = [de + (a - de) * i / points for i in range(points + 1)]
    return tuple((round(cx + rayon * math.cos(t), 1), round(cy + rayon * math.sin(t), 1))
                 for t in angles)


CADRE_VU = [((0.0, 0.0), (0.0, 50.0)), ((0.0, 0.0), (80.0, 0.0))]


@pytest.mark.parametrize("macos, linux", [
    # Une arête coupée en deux là où un sommet la touche (notice 18.3).
    ([((292.5, 298.9), (320.7, 292.2)), ((320.7, 292.2), (335.4, 288.7))],
     [((292.5, 298.9), (335.4, 288.7))]),
    # Une courbe vue par la tranche, un point de plus (planche 1).
    ([((389.4, 497.5), (389.4, 498.3), (389.4, 499.7), (389.4, 500.3), (389.4, 505.7))],
     [((389.4, 497.5), (389.4, 498.3), (389.4, 500.3), (389.4, 505.7))]),
    # Un point répété une fois arrondi (notice 18.6).
    ([((349.5, 383.5), (349.8, 383.6), (349.8, 383.6), (350.0, 383.5))],
     [((349.5, 383.5), (349.8, 383.6), (350.0, 383.5))]),
    # Le pied d’un plot, confondu avec le cercle de son sommet (planche 4).
    ([_cercle(40, 40, 3.3)],
     [_cercle(40, 40, 3.3), _cercle(40, 40, 3.3, 7, de=0.43, a=2.71)]),
    # Le même segment, dans l’autre sens.
    ([((10.0, 5.0), (20.0, 9.0))], [((20.0, 9.0), (10.0, 5.0))]),
])
def test_la_meme_encre_s_ecrit_d_une_seule_facon(macos, linux):
    assert epurer(CADRE_VU + macos) == epurer(CADRE_VU + linux)
    assert len(epurer(CADRE_VU + macos)) == len(CADRE_VU) + 1
    assert epurer(epurer(macos)) == epurer(macos)


TRAIT = ((10.0, 10.0), (60.0, 10.0))


@pytest.mark.parametrize("change", [
    [],                                                                # trait disparu
    [((10.0, 10.0), (60.2, 10.0))],                                    # plus long de 0,2 mm
    [((10.0, 10.2), (60.0, 10.2))],                                    # décalé de 0,2 mm
    [TRAIT, ((10.0, 10.2), (60.0, 10.2))],                             # doublé d’un trait voisin
    [((10.0, 10.0), (30.0, 10.0)), ((31.0, 10.0), (60.0, 10.0))],      # interrompu
    [((10.0, 10.0), (35.0, 10.2)), ((35.0, 10.2), (60.0, 10.0))],      # coudé
    [((10.0, 10.0), (35.0, 10.2), (60.0, 10.0))],                      # cintré
    [TRAIT, ((35.0, 10.0), (35.0, 10.5))],                             # une amorce en plus
    [TRAIT, _cercle(40, 40, 3.3)],                                     # un trou en plus
])
def test_un_trait_qui_change_reste_un_ecart(change):
    assert epurer(CADRE_VU + change) != epurer(CADRE_VU + [TRAIT])


def test_un_trou_dont_le_diametre_ou_la_place_change_reste_un_ecart():
    trou = epurer([_cercle(40, 40, 3.3)])
    assert epurer([_cercle(40, 40, 3.5)]) != trou
    assert epurer([_cercle(40.2, 40, 3.3)]) != trou
    # Deux cercles voisins restent deux cercles.
    assert len(epurer([_cercle(40, 40, 3.3), _cercle(40, 40, 3.5)])) == 2


def test_epurer_garde_toute_l_encre_d_une_piece():
    """Un plot rond dépasse d’une nervure plus étroite que lui, vu dans son axe :
    son pied tombe sur le cercle de son sommet, vu ou caché selon le système."""
    nervure = Part.makeBox(6, 60, 8, V(-3, -30, 0))
    plot = Part.makeCylinder(3.3, 11, V(0, 10, 0))
    vue = projeter([nervure.fuse(plot)], (0, 0, 1))
    traits = epurer(vue.traits)
    assert not [t for t in traits if len(t) > 2
                and any(abs(math.dist(p, (0, 10)) - 3.3) > MEME_ENCRE for p in t)]
    tour = sum(math.dist(a, b) for t in traits if len(t) > 2 for a, b in zip(t, t[1:]))
    assert tour == pytest.approx(2 * math.pi * 3.3, rel=0.02)  # le cercle, une seule fois
    us, vs = zip(*(p for t in traits for p in t))
    assert (min(us), min(vs), max(us), max(vs)) == vue.boite()


def test_la_planche_dessine_la_meme_chose_quelle_que_soit_la_coupure_des_aretes():
    def svg(traits):
        planche = Planche("Essai", "1/1", [])
        planche.placer(type(projeter([], (0, 0, 1)))(tuple(traits)), planche.zone())
        return planche.svg()

    entier = CADRE_VU + [TRAIT]
    coupe = CADRE_VU + [((10.0, 10.0), (35.0, 10.0)), ((35.0, 10.0), (60.0, 10.0))]
    assert svg(coupe) == svg(entier)
    assert svg(CADRE_VU + [((10.0, 10.0), (60.2, 10.0))]) != svg(entier)
