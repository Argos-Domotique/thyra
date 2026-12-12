"""Les chemins des deux câbles du boîtier.

Celui du bus va du presse-étoupe « câble » au mur : une recommandation de pose, dessinée sur le plan du boîtier (porte/planches.py) et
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

Celui des capteurs : leurs fils (300 mm, porte/boitier.py) n’atteignent pas la
boîte. Ils se raccordent, à mi-chemin des deux capteurs, à une rallonge à 4
conducteurs, comptée dans la liste d’achat. Elle court sur la face avant du U,
sous le capot, sort par le bout ouvert du capot, au-dessus du passage, longe la
face avant du capot sous la boîte et remonte au presse-étoupe « capteurs » par
sa propre boucle d’égouttage.

Même repère que porte/modele.py ; le chemin se calcule rangé à droite depuis
les pièces du modèle, puis se retourne en miroir pour une porte rangée à
gauche.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import FreeCAD
import Part

from porte.boitier import CORPS_CAPTEUR
from porte.modele import MONTANT_Y, Modele

DIAMETRE_CABLE = 6  # câble à 4 conducteurs (12 V, 0 V, A, B)
BOUCLE = 60  # du dessous du presse-étoupe au creux de la boucle
RAYON_BOUCLE = 15
REMONTEE = 30  # du creux de la boucle à la course le long du capot
PAS_ATTACHES = 150  # mm au plus entre deux attaches
BORD_ATTACHE = 20  # de la première et de la dernière attache au bout de leur course
SUITE_MUR = 150  # longueur dessinée le long du mur ; le câble continue vers le contrôleur
ARC = 8  # points sur la demi-boucle

# La rallonge des capteurs : câble blindé rond 4 × 0,22 mm², Ø 4,9 (page du vendeur).
DIAMETRE_RALLONGE = 4.9
BOUCLE_CAPTEURS = 40  # du dessous du presse-étoupe au creux de sa boucle
HAUT_RALLONGE = 12  # son axe, au-dessus du bas du U : entre les vis des patins et les rivets des pattes
INTERIEUR_BOITE = 150  # du presse-étoupe à la carte, dans la boîte
LONGUEUR_RACCORD = 26  # un manchon à souder (page du vendeur, porte/catalogue.py)
ECART_RACCORDS = (18, 4)  # du bout de la rallonge au milieu de chaque manchon : le long du U, de haut en bas

Point = tuple[float, float, float]


@dataclass(frozen=True)
class Fil:
    """Un fil d’un capteur, de son corps au bout d’un manchon, et le conducteur
    de la rallonge qui entre par l’autre bout."""

    capteur: str
    points: tuple[Point, ...]
    conducteur: tuple[Point, ...]  # du bout de la rallonge au manchon


@dataclass(frozen=True)
class CheminCable:
    """Le chemin d’un câble (mm, repère du modèle) : de la sortie de son
    presse-étoupe à son bout, le long du mur (bus) ou aux raccords des fils des
    capteurs, sous le capot (capteurs)."""

    points: tuple[Point, ...]
    creux: Point | None  # le point le plus bas de la boucle d’égouttage
    attaches: tuple[Point, ...]  # une attache au capot, au montant ou au mur
    coin: Point  # où il quitte le cadre pour le mur (bus), où il entre sous le capot (capteurs)
    vers: str = "câble du bus, vers le contrôleur"  # ce que l’image écrit à son bout
    diametre: float = DIAMETRE_CABLE
    fils: tuple[Fil, ...] = ()  # ceux des capteurs, là où on les raccorde

    @property
    def presse_etoupe(self) -> Point:
        return self.points[0]

    @property
    def bout(self) -> Point:
        return self.points[-1]

    @property
    def longueur(self) -> float:
        return sum(math.dist(a, b) for a, b in zip(self.points, self.points[1:]))

    def depuis_le_coin(self) -> "CheminCable":
        """Sa seule partie posée avant le boîtier : du coin à son bout."""
        return replace(self, points=self.points[self.points.index(self.coin):], creux=None)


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


NOMS_CAPTEURS = ("Capteur reed fermée 1", "Capteur reed ouverte 1")


def _en_x_droite(modele: Modele):
    """La cote x d’un point comme si la porte était rangée à droite ; la même
    fonction revient au modèle (miroir)."""
    largeur = modele.parametres.largeur
    if modele.parametres.cote_rangement == "gauche":
        return lambda x: largeur - x
    return lambda x: x


def _raccords(modele: Modele) -> Point:
    """Où les fils des capteurs rejoignent la rallonge (x rangée à droite) :
    à mi-chemin des deux, devant l’aile avant du U et les pattes."""
    x_droite = _en_x_droite(modele)
    milieux = [x_droite(modele.piece(n).forme.BoundBox.Center.x) for n in NOMS_CAPTEURS]
    patte = modele.piece("Patte du capteur fermée 1").forme.BoundBox
    u = modele.piece("U du haut 1").forme.BoundBox
    return sum(milieux) / 2, patte.YMin - DIAMETRE_RALLONGE / 2 - 0.5, u.ZMin + HAUT_RALLONGE


def chemin_cable_capteurs(modele: Modele) -> CheminCable:
    """Le chemin de la rallonge, du presse-étoupe des capteurs aux raccords."""
    x_droite = _en_x_droite(modele)
    presse = modele.piece("Presse-étoupe capteurs 1").forme.BoundBox
    capot = modele.piece("Capot 1").forme.BoundBox
    r, rb = DIAMETRE_RALLONGE / 2, RAYON_BOUCLE
    xr, yr, zr = _raccords(modele)
    x0, y0, z0 = x_droite(presse.Center.x), presse.Center.y, presse.ZMin
    # Contre le bout ouvert du capot (côté passage, au-dessus de lui), puis
    # contre sa face avant.
    x_sortie = min(x_droite(capot.XMin), x_droite(capot.XMax)) - r
    y_capot = capot.YMin - r
    z_creux = z0 - BOUCLE_CAPTEURS
    x1 = x0 - 2 * rb
    points: list[Point] = [(x0, y0, z0), (x0, y0, z_creux + rb)]
    for i in range(1, ARC):
        a, t = math.pi * i / ARC, i / ARC
        points.append((x0 - rb * (1 - math.cos(a)), y0 + (y_capot - y0) * t,
                       z_creux + rb * (1 - math.sin(a))))
    points += [(x1, y_capot, z_creux + rb), (x_sortie + 4 * r, y_capot, zr),
               (x_sortie, y_capot, zr), (x_sortie, yr, zr), (xr, yr, zr)]
    creux = min(points, key=lambda p: (p[2], p[0]))
    attaches = [(x, yr, zr) for x in _repartir(x_sortie + BORD_ATTACHE, xr - BORD_ATTACHE)]

    def miroir(p: Point) -> Point:
        return (round(x_droite(p[0]), 3) + 0.0, round(p[1], 3) + 0.0, round(p[2], 3) + 0.0)

    return CheminCable(tuple(miroir(p) for p in points), miroir(creux),
                       tuple(miroir(p) for p in attaches), miroir((x_sortie, yr, zr)),
                       "raccords des fils des capteurs", DIAMETRE_RALLONGE)


def _sortie_des_fils(modele: Modele, capteur: str, z: float) -> list[Point]:
    """Le début du chemin des fils d’un capteur, jusque devant le U à la
    hauteur z. Les fils sortent à droite du corps vu par sa face avant (fiche
    du fabricant), tournée vers le mur : à gauche vu du côté protégé, quel que
    soit le côté de rangement ; ils contournent le bord de la patte par-dessous
    le U."""
    b = modele.piece(capteur).forme.BoundBox
    bord = b.Center.x - modele.piece("Patte du capteur fermée 1").forme.BoundBox.XLength / 2 - 2
    y_devant, z_corps = _raccords(modele)[1], b.ZMax - CORPS_CAPTEUR / 2
    return [(b.XMin, b.Center.y, z_corps), (bord, b.Center.y, z_corps), (bord, y_devant, z_corps),
            (bord, y_devant, z)]


def fils_capteurs(modele: Modele) -> dict[str, float]:
    """La longueur de fil que demande chaque capteur jusqu’aux raccords."""
    bout = chemin_cable_capteurs(modele).bout
    sortie = {}
    for nom in NOMS_CAPTEURS:
        points = _sortie_des_fils(modele, nom, bout[2]) + [bout]
        sortie[nom] = sum(math.dist(p, q) for p, q in zip(points, points[1:]))
    return sortie


def raccords_capteurs(modele: Modele) -> list[Point]:
    """Le milieu des quatre manchons, devant la face avant du U : deux de
    chaque côté du bout de la rallonge, l’un au-dessus de l’autre."""
    x, y, z = chemin_cable_capteurs(modele).bout
    dx, dz = ECART_RACCORDS
    return [(x + i * dx, y, z + j * dz) for i in (-1, 1) for j in (-1, 1)]


def rallonge_raccordee(modele: Modele) -> CheminCable:
    """La rallonge posée avant le boîtier, et les fils des capteurs qu’elle
    prolonge : chaque manchon reçoit un fil du capteur de son côté et un
    conducteur de la rallonge (dans l’ordre de raccords_capteurs)."""
    chemin = chemin_cable_capteurs(modele).depuis_le_coin()
    a_gauche, a_droite = sorted(NOMS_CAPTEURS, key=lambda n: modele.piece(n).forme.BoundBox.Center.x)
    fils = []
    for x, y, z in raccords_capteurs(modele):
        cote, capteur = (-1, a_gauche) if x < chemin.bout[0] else (1, a_droite)
        dehors = x + cote * LONGUEUR_RACCORD / 2
        dedans = x - cote * LONGUEUR_RACCORD / 2
        fils.append(Fil(capteur, (*_sortie_des_fils(modele, capteur, z), (dehors, y, z)),
                        (chemin.bout, (dedans, y, z))))
    return replace(chemin, fils=tuple(fils))


def forme_cable(chemin: CheminCable, rayon: float | None = None) -> Part.Shape:
    """Le câble en volume (un cylindre par segment), pour vérifier qu’il ne
    traverse aucune pièce ; à son rayon réel si `rayon` n’est pas donné."""
    rayon = chemin.diametre / 2 if rayon is None else rayon
    morceaux = []
    for a, b in zip(chemin.points, chemin.points[1:]):
        va, vb = FreeCAD.Vector(*a), FreeCAD.Vector(*b)
        if (vb - va).Length > 1e-6:
            morceaux.append(Part.makeCylinder(rayon, (vb - va).Length, va, vb - va))
    return Part.makeCompound(morceaux)
