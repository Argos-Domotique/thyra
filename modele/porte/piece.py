"""Une pièce du modèle : sa forme FreeCAD et ce qu’il faut pour la débiter."""

from __future__ import annotations

from dataclasses import dataclass

import FreeCAD
import Part


@dataclass(frozen=True)
class Piece:
    nom: str  # unique dans le modèle, ex. « Montant 2 »
    groupe: str  # ce que la vue 3D affiche ou masque, ex. « Cadre »
    designation: str  # ligne de la liste des pièces, ex. « Montant »
    materiau: str
    section: str  # profil ou dimensions, ex. « Tube 40×80×2 »
    longueur_mm: int  # longueur de découpe
    locale: Part.Shape  # la forme dans son propre repère
    position: FreeCAD.Vector  # où son repère est posé dans le modèle (mm)
    # Les éléments qui la font reconnaître en 3D (forme dans son repère, teinte
    # de porte.export.TEINTES) ; vide : toute la pièce a la couleur de son matériau.
    teintes: tuple[tuple[Part.Shape, str], ...] = ()

    @property
    def forme(self) -> Part.Shape:
        """La forme à sa place dans le modèle."""
        forme = self.locale.copy()
        forme.translate(self.position)
        return forme


def boite(x0, x1, y0, y1, z0, z1) -> Part.Shape:
    """Un pavé donné par ses bornes (mm)."""
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, FreeCAD.Vector(x0, y0, z0))


def depuis_forme(nom, groupe, designation, materiau, section, longueur,
                 forme: Part.Shape, teintes=()) -> Piece:
    """Une pièce dont la forme est déjà à sa place : son repère est posé au coin
    bas de sa boîte englobante (au millième de mm, pour un export stable).
    `teintes` : ses éléments colorés, eux aussi à leur place."""
    boite = forme.BoundBox
    position = FreeCAD.Vector(
        round(boite.XMin, 3), round(boite.YMin, 3), round(boite.ZMin, 3)
    )

    def dans_son_repere(f: Part.Shape) -> Part.Shape:
        f = f.copy()
        f.translate(-position)
        return f

    return Piece(nom, groupe, designation, materiau, section, round(longueur),
                 dans_son_repere(forme), position,
                 tuple((dans_son_repere(f), teinte) for f, teinte in teintes))


class Collecte:
    """Rassemble les pièces par groupe et leur donne un nom unique :
    « <désignation> <lieu> <n> »."""

    def __init__(self, groupes: tuple[str, ...]):
        self.groupes = groupes
        self.par_groupe: dict[str, list[Piece]] = {g: [] for g in groupes}
        self.compte: dict[str, int] = {}

    def ajouter(self, groupe, designation, materiau, section, longueur, forme,
                lieu="", teintes=()) -> Piece:
        cle = f"{designation} {lieu}".strip()
        self.compte[cle] = self.compte.get(cle, 0) + 1
        nom = f"{cle} {self.compte[cle]}"
        piece = depuis_forme(nom, groupe, designation, materiau, section, longueur, forme, teintes)
        self.par_groupe[groupe].append(piece)
        return piece

    def liste(self) -> list[Piece]:
        return [piece for g in self.groupes for piece in self.par_groupe[g]]


Point = tuple[float, float, float]


@dataclass(frozen=True)
class Emplacement:
    """Où se pose un article de visserie : un point du modèle (mm), sur la face
    de la pièce par laquelle il entre, le sens où il entre dans la matière
    (vecteur unitaire) et les pièces qu’il assemble (noms ; la première est
    celle où l’on trace et perce, celle d’où la notice le cote)."""

    point: Point
    sens: Point
    sur: tuple[str, ...]

    def miroir(self, largeur: float) -> "Emplacement":
        """Le même emplacement dans la porte rangée de l’autre côté (miroir par
        le plan médian du passage, x = largeur / 2)."""
        x, y, z = self.point
        return Emplacement((round(largeur - x, 2) + 0.0, y, z),
                           (-self.sens[0] + 0.0, self.sens[1], self.sens[2]), self.sur)


def emplacement(point, sens, *sur: str) -> Emplacement:
    """Un emplacement, son point arrondi au centième de mm."""
    return Emplacement(tuple(round(float(c), 2) + 0.0 for c in point),
                       tuple(float(c) + 0.0 for c in sens), tuple(sur))
