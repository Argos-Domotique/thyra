"""Le chemin du câble du bus, du presse-étoupe « câble » au mur : une
recommandation de pose, dessinée sur le plan du boîtier (porte/planches.py) et
dans la notice (porte/notice.py). Le câble n’est pas une pièce du modèle : il
n’entre ni dans la vue 3D ni dans la liste d’achat (les câbles ne sont pas
encore chiffrés, ses attaches viennent avec lui).

Les deux presse-étoupes sont sous la boîte, au-dessus de la zone de rangement :
l’eau qui coule le long d’un câble ne remonte pas jusqu’à eux. Le câble du bus
en sort vers le bas et forme une boucle d’égouttage : son creux, BOUCLE sous le
presse-étoupe, est le point le plus bas du chemin, l’eau goutte là. Il remonte
contre le capot, le suit vers le montant côté rangement (une attache tous les
PAS_ATTACHES au plus), contourne ce montant et monte le long du mur, au-delà
du cadre : tout le chemin reste du côté protégé, au-dessus de la zone de
rangement puis contre le mur, jamais devant le passage.

Même repère que porte/modele.py ; le chemin se calcule rangé à droite depuis
les pièces du modèle, puis se retourne en miroir pour une porte rangée à
gauche.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import FreeCAD
import Part

from porte.modele import MONTANT_Y, Modele

DIAMETRE_CABLE = 6  # câble à 4 conducteurs (12 V, 0 V, A, B)
BOUCLE = 60  # du dessous du presse-étoupe au creux de la boucle
RAYON_BOUCLE = 15
REMONTEE = 30  # du creux de la boucle à la course le long du capot
PAS_ATTACHES = 150  # mm au plus entre deux attaches
BORD_ATTACHE = 20  # de la première et de la dernière attache au bout de leur course
SUITE_MUR = 150  # longueur dessinée le long du mur ; le câble continue vers le contrôleur
ARC = 8  # points sur la demi-boucle

Point = tuple[float, float, float]


@dataclass(frozen=True)
class CheminCable:
    """Le chemin du câble du bus (mm, repère du modèle) : de la sortie du
    presse-étoupe au bout dessiné le long du mur."""

    points: tuple[Point, ...]
    creux: Point  # le point le plus bas de la boucle d’égouttage
    attaches: tuple[Point, ...]  # une attache au capot, au montant ou au mur
    coin: Point  # où il quitte le cadre pour le mur

    @property
    def presse_etoupe(self) -> Point:
        return self.points[0]

    @property
    def bout(self) -> Point:
        return self.points[-1]


def _repartir(debut: float, fin: float) -> list[float]:
    """Des positions de debut à fin, jamais à plus de PAS_ATTACHES."""
    intervalles = max(1, math.ceil((fin - debut) / PAS_ATTACHES))
    return [debut + i * (fin - debut) / intervalles for i in range(intervalles + 1)]


def chemin_cable_bus(modele: Modele) -> CheminCable:
    """Le chemin recommandé du câble du bus, sur ce modèle."""
    largeur = modele.parametres.largeur
    gauche = modele.parametres.cote_rangement == "gauche"

    def x_droite(x: float) -> float:  # rangée à gauche : la cote x rangée à droite
        return largeur - x if gauche else x

    def bb(nom: str) -> FreeCAD.BoundBox:
        return modele.piece(nom).forme.BoundBox

    presse = bb("Presse-étoupe câble 1")
    capot = bb("Capot 1")
    montants = [p.forme.BoundBox for p in modele.pieces if p.designation == "Montant"]
    exterieur = max(x_droite(x) for b in montants for x in (b.XMin, b.XMax))
    rayon = DIAMETRE_CABLE / 2

    x0 = x_droite((presse.XMin + presse.XMax) / 2)
    y0 = (presse.YMin + presse.YMax) / 2
    z0 = presse.ZMin
    y_capot = capot.YMin - rayon  # contre la face avant du capot
    y_mur = MONTANT_Y - rayon  # contre le mur
    x_mur = exterieur + rayon  # contre la face extérieure du montant côté rangement
    z_creux = z0 - BOUCLE
    z_course = z_creux + REMONTEE

    # Descente, demi-boucle (le câble vient contre le capot dans le creux),
    # remontée, course le long du capot et du montant, contour du montant, mur.
    points: list[Point] = [(x0, y0, z0), (x0, y0, z_creux + RAYON_BOUCLE)]
    for i in range(1, ARC):
        a = math.pi * i / ARC
        t = i / ARC
        points.append((x0 + RAYON_BOUCLE * (1 - math.cos(a)), y0 + (y_capot - y0) * t,
                       z_creux + RAYON_BOUCLE * (1 - math.sin(a))))
    x1 = x0 + 2 * RAYON_BOUCLE
    points += [(x1, y_capot, z_creux + RAYON_BOUCLE), (x1, y_capot, z_course),
               (x_mur, y_capot, z_course), (x_mur, y_mur, z_course),
               (x_mur, y_mur, z_course + SUITE_MUR)]
    creux = min(points, key=lambda p: (p[2], p[0]))

    attaches = [(x, y_capot, z_course)
                for x in _repartir(x1 + BORD_ATTACHE, exterieur - BORD_ATTACHE)]
    attaches += [(x_mur, y_mur, z)
                 for z in _repartir(z_course + BORD_ATTACHE, z_course + SUITE_MUR - BORD_ATTACHE)]

    def miroir(p: Point) -> Point:
        return (round(x_droite(p[0]), 3) + 0.0, round(p[1], 3) + 0.0, round(p[2], 3) + 0.0)

    return CheminCable(tuple(miroir(p) for p in points), miroir(creux),
                       tuple(miroir(p) for p in attaches), miroir((x_mur, y_mur, z_course)))


def forme_cable(chemin: CheminCable, rayon: float = DIAMETRE_CABLE / 2) -> Part.Shape:
    """Le câble en volume (un cylindre par segment), pour vérifier qu’il ne
    traverse aucune pièce."""
    morceaux = []
    for a, b in zip(chemin.points, chemin.points[1:]):
        va, vb = FreeCAD.Vector(*a), FreeCAD.Vector(*b)
        if (vb - va).Length > 1e-6:
            morceaux.append(Part.makeCylinder(rayon, (vb - va).Length, va, vb - va))
    return Part.makeCompound(morceaux)
