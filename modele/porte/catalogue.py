"""Le catalogue de quincaillerie : pour chaque référence de quincaillerie de la
liste d’achat (REGLES_QUINCAILLERIE), une fiche et un modèle 3D. Adapté du
catalogue d’alektor (plans/alektor/catalogue.py), réduit.

La fiche dit ce qu’est l’article indépendamment du vendeur cité : ses cotes,
sa matière, sa norme et les mots pour le chercher ailleurs, à l’unité plutôt
qu’en boîte. Les cotes sont celles de la norme quand l’article en suit une
(ou celles que donne la page du vendeur, relevée le 11 décembre 2026), pas une
mesure. Le modèle 3D vient des cotes, pas d’un fichier : la visserie avec sa
tête, son empreinte et un filet figuré (des nervures de révolution au pas
réel, pas une hélice), les autres articles sous leur forme du commerce.

Sorties, communes aux préréglages (la quincaillerie est la même, seules les
quantités changent) : ``catalogue.json`` (les fiches, lues par la page
« Catalogue de quincaillerie ») et ``catalogue.glb`` (un nœud par référence,
nommé par elle, sa fiche dans ses extras). Déterministes, comme les autres
livrables.

Une référence de quincaillerie sans fiche ici est refusée : on ajoute sa
ligne à CATALOGUE.
"""

from __future__ import annotations

import json
import math
import struct
from array import array
from dataclasses import dataclass
from typing import Callable

import FreeCAD
import Part

from porte.export import Rendu, _chunk, _triangles
from porte.prix import Article

V = FreeCAD.Vector

# Triangulation : 16 facettes autour d’une tige (une vis M2 reste ronde), un
# écart de corde de 0,1 mm au plus sur les grandes formes ; le fichier reste léger.
TOLERANCE_MAILLAGE = 0.1  # mm
ANGLE_MAILLAGE = 22.5  # degrés
DECIMALES = 5  # m : au centième de millimètre
ECART_MM = 15  # entre deux modèles côte à côte

INOX = "inox"
ALUMINIUM = "aluminium"
NYLON = "nylon"
CARTOUCHE = "cartouche"
SERINGUE = "seringue"
GAINE = "gaine"
RENDUS = {
    INOX: Rendu((0.70, 0.70, 0.72), 0.9, 0.25),
    ALUMINIUM: Rendu((0.80, 0.81, 0.83), 0.9, 0.35),
    NYLON: Rendu((0.92, 0.92, 0.88), 0.0, 0.55),
    CARTOUCHE: Rendu((0.85, 0.85, 0.83), 0.0, 0.50),
    SERINGUE: Rendu((0.75, 0.80, 0.85), 0.0, 0.20),
    GAINE: Rendu((0.05, 0.05, 0.06), 0.0, 0.60),
}


class QuincaillerieSansFiche(ValueError):
    """Une référence de quincaillerie n’a pas de fiche au catalogue."""


@dataclass(frozen=True)
class Fiche:
    """Une référence de quincaillerie : ce qu’elle est, de quoi la chercher
    ailleurs, et son modèle (forme et encombrement x, y, z en mm, z vers le
    haut)."""

    designation: str
    cotes: tuple[tuple[str, str], ...]
    matiere: str
    norme: str
    recherche: str  # les mots pour la trouver chez un autre vendeur
    rendu: str
    construire: Callable[[], Part.Shape]
    encombrement_mm: tuple[float, float, float]

    def forme(self) -> Part.Shape:
        return self.construire()


def _mm(x: float) -> str:
    return f"{x:g}".replace(".", ",")


# --- Formes de base (mm, axe z) ---------------------------------------------


def _revolution(profil: list[tuple[float, float]]) -> Part.Shape:
    """Le solide de révolution autour de z d’un profil (rayon, z) qui part de
    l’axe et y revient."""
    points = [V(r, 0, z) for r, z in profil]
    face = Part.Face(Part.makePolygon(points + [points[0]]))
    return face.revolve(V(0, 0, 0), V(0, 0, 1), 360)


def _filet(debut: float, fin: float, pas: float, crete: float, fond: float) -> list[tuple[float, float]]:
    """Le profil en dents de scie d’un filet de `debut` à `fin` : fond, crête,
    fond… au pas donné."""
    profil, z = [], debut
    while z + pas <= fin + 1e-9:
        profil += [(fond, z), (crete, z + 0.4 * pas)]
        z += pas
    profil.append((fond, z))
    return [(round(r, 3), round(h, 3)) for r, h in profil]


def _hexagone(surplat: float, z0: float, hauteur: float) -> Part.Shape:
    """Prisme hexagonal, deux sommets sur l’axe x."""
    e = surplat / math.sqrt(3)
    points = [V(e * math.cos(math.pi / 3 * i), e * math.sin(math.pi / 3 * i), z0) for i in range(6)]
    return Part.Face(Part.makePolygon(points + [points[0]])).extrude(V(0, 0, hauteur))


def _trou(diametre: float, z0: float, hauteur: float) -> Part.Shape:
    return Part.makeCylinder(diametre / 2, hauteur, V(0, 0, z0))


def _empreinte_six_pans(surplat: float, z_haut: float, profondeur: float) -> Part.Shape:
    return _hexagone(surplat, z_haut - profondeur, profondeur + 1)


def _empreinte_pozidriv(diametre: float, z_haut: float, profondeur: float) -> Part.Shape:
    """Une croix : deux fentes croisées."""
    l, w = diametre, 0.22 * diametre
    return Part.makeBox(l, w, profondeur + 1, V(-l / 2, -w / 2, z_haut - profondeur)).fuse(
        Part.makeBox(w, l, profondeur + 1, V(-w / 2, -l / 2, z_haut - profondeur))).removeSplitter()


# --- Visserie ---------------------------------------------------------------

HEXAGONALE = "hexagonale"
CYLINDRIQUE_BTR = "cylindrique à six pans creux"
FRAISEE_BTR = "fraisée à six pans creux"
BOMBEE_POZIDRIV = "cylindrique bombée, empreinte Pozidriv"


def _tige(d: float, longueur: float, pas: float, filetage: float, pointe: str) -> list:
    """Le profil (rayon, z) d’une tige filetée sur `filetage` depuis sa pointe
    (z = 0) : pointe conique (« vis à bois » ou « tôle »), à foret ou plate
    (« métrique »)."""
    crete, fond = d / 2, round(0.62 * d / 2, 3)
    if pointe == "métrique":
        debut, profil = 0, [(0, 0), (fond, 0)]
    elif pointe == "foret":
        debut = 1.6 * d
        profil = [(0, 0), (0.35 * d, 0.3 * d), (0.35 * d, debut)]
    else:  # conique
        debut = 1.2 * d
        profil = [(0, 0), (fond, debut)]
    profil += _filet(debut, filetage, pas, crete, fond)[1:]
    lisse = crete if pointe == "métrique" else round(0.85 * crete, 3)
    profil += [(lisse, profil[-1][1]), (lisse, longueur)]
    return profil


def _vis(d: float, longueur: float, pas: float, tete: str, pointe: str,
         filetage: float | None = None, tete_d: float = 0, tete_k: float = 0,
         surplat: float = 0) -> tuple[Callable[[], Part.Shape], tuple[float, float, float]]:
    """La forme et l’encombrement d’une vis, pointe en z = 0 ; longueur sous
    tête (hors tout pour une tête fraisée)."""
    filetage = longueur if filetage is None else filetage
    if tete == FRAISEE_BTR:
        hauteur_tete = (tete_d - d) / 2  # fraisure à 90°
        corps = longueur - hauteur_tete
    else:
        corps = longueur

    def construire() -> Part.Shape:
        profil = _tige(d, corps, pas, min(filetage, corps - 0.5 * pas), pointe)
        if tete == HEXAGONALE:
            tige = _revolution(profil + [(0, corps)])
            return tige.fuse(_hexagone(surplat, corps, tete_k)).removeSplitter()
        if tete == FRAISEE_BTR:
            forme = _revolution(profil + [(tete_d / 2, longueur), (0, longueur)])
            return forme.cut(_empreinte_six_pans(surplat, longueur, 0.6 * hauteur_tete + 0.3))
        haut = corps + tete_k
        if tete == CYLINDRIQUE_BTR:
            forme = _revolution(profil + [(tete_d / 2, corps), (tete_d / 2, haut - 0.1 * tete_k),
                                          (0.9 * tete_d / 2, haut), (0, haut)])
            return forme.cut(_empreinte_six_pans(surplat, haut, 0.5 * tete_k))
        forme = _revolution(profil + [(tete_d / 2, corps), (tete_d / 2, corps + 0.5 * tete_k),
                                      (0.8 * tete_d / 2, corps + 0.9 * tete_k), (0.4 * tete_d / 2, haut),
                                      (0, haut)])
        return forme.cut(_empreinte_pozidriv(0.5 * tete_d, haut, 0.5 * tete_k))

    if tete == HEXAGONALE:
        x, y, z = 2 * surplat / math.sqrt(3), surplat, corps + tete_k
    elif tete == FRAISEE_BTR:
        x = y = tete_d
        z = longueur
    else:
        x = y = tete_d
        z = corps + tete_k
    return construire, (round(x, 2), round(y, 2), round(z, 2))


def _fiche_vis(designation: str, cotes, matiere, norme, recherche, **forme) -> Fiche:
    construire, encombrement = _vis(**forme)
    return Fiche(designation, tuple(cotes), matiere, norme, recherche, INOX, construire, encombrement)


# --- Écrous et rondelles ----------------------------------------------------


def _ecrou(d: float, surplat: float, hauteur: float, frein: bool) -> tuple[Callable, tuple]:
    def construire() -> Part.Shape:
        if not frein:
            return _hexagone(surplat, 0, hauteur).cut(_trou(0.85 * d, -1, hauteur + 2))
        metal = 0.7 * hauteur
        corps = _hexagone(surplat, 0, metal).fuse(
            Part.makeCylinder(0.45 * surplat, hauteur - metal, V(0, 0, metal))).removeSplitter()
        return corps.cut(_trou(0.85 * d, -1, hauteur + 2))
    return construire, (round(2 * surplat / math.sqrt(3), 2), surplat, hauteur)


def _rondelle(trou: float, exterieur: float, epaisseur: float) -> tuple[Callable, tuple]:
    def construire() -> Part.Shape:
        return _revolution([(trou / 2, 0), (exterieur / 2, 0), (exterieur / 2, epaisseur),
                            (trou / 2, epaisseur)])
    return construire, (exterieur, exterieur, epaisseur)


# --- Autres articles ------------------------------------------------------


def _rivet() -> Part.Shape:
    """Rivet aveugle Ø 4,8 × 10 : corps creux, tête plate Ø 9,5, tige de
    traction Ø 2,9 qui dépasse de 25 mm."""
    corps = _revolution([(1.5, 0), (2.4, 0), (2.4, 10), (4.75, 10), (4.75, 11.5),
                         (1.5, 11.5)])
    tige = _revolution([(0, -0.0), (1.45, 0), (1.45, 36.5), (0, 36.5)])
    return Part.makeCompound([corps, tige])


def _cheville() -> Part.Shape:
    """Cheville universelle 10 × 50 : corps fendu, ailettes figurées par des
    gorges, collerette, alésage pour la vis."""
    profil = [(0, 0), (4, 0)]
    for z in range(4, 44, 5):
        profil += [(5, z), (4.3, z + 2.5)]
    profil += [(5, 46), (7, 46), (7, 50), (0, 50)]
    forme = _revolution(profil).cut(_trou(5.5, 1, 50))
    return forme.cut(Part.makeBox(1.5, 12, 32, V(-0.75, -6, 3)))


def _entretoise() -> Part.Shape:
    return _revolution([(1.25, 0), (2.7, 0), (2.7, 10), (1.25, 10)])


def _accouplement() -> Part.Shape:
    """Accouplement rigide Ø 14 × 25 : alésages 6 et 8, quatre vis de
    pression M4 (deux par alésage, à 90°)."""
    forme = Part.makeCylinder(7, 25).cut(_trou(6, -1, 13.5)).cut(_trou(8, 12.5, 13.5))
    for z in (6, 19):
        for axe in (V(1, 0, 0), V(0, 1, 0)):
            forme = forme.cut(Part.makeCylinder(1.65, 8, V(0, 0, z), axe))
    return forme


def _cable_rond() -> Part.Shape:
    """60 mm de câble rond Ø 4,9, ses quatre fils dénudés de la gaine."""
    fils = [Part.makeCylinder(0.65, 75, V(x, y, 0)) for x in (-1, 1) for y in (-1, 1)]
    return Part.makeCompound([Part.makeCylinder(2.45, 60), *fils])


def _manchon_a_souder() -> Part.Shape:
    """Manchon thermorétractable Ø 1,7 × 26 : l’anneau d’étain au milieu, un
    anneau de colle à chaque bout (diamètres figurés, non donnés par le vendeur)."""
    tube = _revolution([(0.65, 0), (0.85, 0), (0.85, 26), (0.65, 26)])
    anneaux = [_revolution([(0.85, z), (1.1, z), (1.1, z + h), (0.85, z + h)])
               for z, h in ((3, 3), (11.5, 3), (20, 3))]
    return tube.fuse(anneaux).removeSplitter()


def _equerre() -> Part.Shape:
    """30 mm de cornière 30 × 30 × 3, deux trous Ø 4,9 dans chaque aile pour
    les rivets."""
    forme = Part.makeBox(30, 30, 3).fuse(Part.makeBox(30, 3, 30)).removeSplitter()
    for x in (9, 21):
        forme = forme.cut(Part.makeCylinder(2.45, 5, V(x, 18, -1)))
        forme = forme.cut(Part.makeCylinder(2.45, 5, V(x, -1, 18), V(0, 1, 0)))
    return forme


def _cartouche() -> Part.Shape:
    """Cartouche de 290 ml, Ø 47, et sa canule."""
    return _revolution([(0, 0), (23.5, 0), (23.5, 205), (20, 210), (7, 214), (6, 225),
                        (2.5, 290), (0, 290)])


def _seringue() -> Part.Shape:
    """Seringue double de 24 ml : deux corps Ø 16, embout, poussoir."""
    corps = [Part.makeCylinder(8, 100, V(x, 0, 10)) for x in (-8.5, 8.5)]
    embout = Part.makeCone(1.5, 8, 10)
    tiges = [Part.makeCylinder(3, 8, V(x, 0, 110)) for x in (-8.5, 8.5)]
    poussoir = Part.makeBox(40, 18, 3, V(-20, -9, 118))
    return Part.makeCompound([*corps, embout, *tiges, poussoir])


def _fiche(designation, cotes, matiere, norme, recherche, rendu, construire, encombrement) -> Fiche:
    return Fiche(designation, tuple(cotes), matiere, norme, recherche, rendu, construire, encombrement)


A2 = "Acier inoxydable A2 (304)"
A4 = "Acier inoxydable A4 (316)"

CATALOGUE: dict[str, Fiche] = {
    "TIRE-FOND-INOX-6x120": _fiche_vis(
        "Tire-fond à tête hexagonale 6 × 120",
        [("Diamètre", "6 mm"), ("Longueur sous tête", "120 mm"), ("Filetage", "72 mm (≈ 0,6 × L)"),
         ("Pas", "2,5 mm"), ("Tête", "hexagonale, surplat 10 mm, hauteur 4 mm"),
         ("Perçage", "Ø 10 dans le mur, avec la cheville")],
        A2, "DIN 571", "tire-fond DIN 571 6x120 inox A2",
        d=6, longueur=120, pas=2.5, tete=HEXAGONALE, pointe="conique", filetage=72,
        tete_k=4, surplat=10),
    "VIS-INOX-M4x16": _fiche_vis(
        "Vis à tête cylindrique six pans creux M4 × 16",
        [("Filetage", "M4 × 0,7, sur toute la longueur"), ("Longueur sous tête", "16 mm"),
         ("Tête", "Ø 7 mm, hauteur 4 mm"), ("Empreinte", "six pans creux de 3 mm")],
        A2, "ISO 4762 (DIN 912)", "vis CHC M4x16 inox A2 ISO 4762",
        d=4, longueur=16, pas=0.7, tete=CYLINDRIQUE_BTR, pointe="métrique",
        tete_d=7, tete_k=4, surplat=3),
    "VIS-INOX-M3x10": _fiche_vis(
        "Vis à tête cylindrique six pans creux M3 × 10",
        [("Filetage", "M3 × 0,5, sur toute la longueur"), ("Longueur sous tête", "10 mm"),
         ("Tête", "Ø 5,5 mm, hauteur 3 mm"), ("Empreinte", "six pans creux de 2,5 mm")],
        A2, "ISO 4762 (DIN 912)", "vis CHC M3x10 inox A2 ISO 4762",
        d=3, longueur=10, pas=0.5, tete=CYLINDRIQUE_BTR, pointe="métrique",
        tete_d=5.5, tete_k=3, surplat=2.5),
    "VIS-INOX-M3x6": _fiche_vis(
        "Vis à tête cylindrique six pans creux M3 × 6",
        [("Filetage", "M3 × 0,5, sur toute la longueur"), ("Longueur sous tête", "6 mm"),
         ("Tête", "Ø 5,5 mm, hauteur 3 mm"), ("Empreinte", "six pans creux de 2,5 mm"),
         ("Longueur", "6 mm, pas plus : deux vis se font face dans une entretoise de 10 mm")],
        A2, "ISO 4762 (DIN 912)", "vis CHC M3x6 inox A2 ISO 4762",
        d=3, longueur=6, pas=0.5, tete=CYLINDRIQUE_BTR, pointe="métrique",
        tete_d=5.5, tete_k=3, surplat=2.5),
    "VIS-INOX-M2x10": _fiche_vis(
        "Vis à tête fraisée six pans creux M2 × 10",
        [("Filetage", "M2 × 0,4, sur toute la longueur"), ("Longueur hors tout", "10 mm"),
         ("Tête", "fraisée à 90°, Ø 4 mm"), ("Empreinte", "six pans creux de 1,3 mm")],
        A4, "ISO 10642 (DIN 7991) pour la forme ; la norme commence à M3, cotes de tête du commerce",
        "vis FHC M2x10 inox", d=2, longueur=10, pas=0.4, tete=FRAISEE_BTR, pointe="métrique",
        tete_d=4, surplat=1.3),
    "VIS-AUTOPERCEUSE-4,2x13": _fiche_vis(
        "Vis autoperceuse à tête cylindrique bombée 4,2 × 13",
        [("Diamètre", "4,2 mm (ST 4,2)"), ("Longueur sous tête", "13 mm"), ("Pas", "1,4 mm"),
         ("Tête", "Ø 8,2 mm, hauteur 3,1 mm"), ("Empreinte", "Pozidriv PZ2"),
         ("Pointe", "foret, perce l’aluminium jusqu’à ≈ 2,8 mm")],
        A2, "DIN 7504 forme N (ISO 15481) ; le vendeur cité donne la tête de la DIN 7981 / ISO 7049",
        "vis autoperceuse tête cylindrique bombée 4,2x13 inox A2 DIN 7504 N",
        d=4.2, longueur=13, pas=1.4, tete=BOMBEE_POZIDRIV, pointe="foret", tete_d=8.2, tete_k=3.1),
    "VIS-TOLE-3,5x13": _fiche_vis(
        "Vis autotaraudeuse à tête cylindrique bombée 3,5 × 13",
        [("Diamètre", "3,5 mm (ST 3,5)"), ("Longueur sous tête", "13 mm"), ("Pas", "1,3 mm"),
         ("Tête", "Ø 6,9 mm, hauteur 2,6 mm"), ("Empreinte", "Pozidriv PZ2"),
         ("Pointe", "pointue (forme C)")],
        A4, "DIN 7981 forme C (ISO 7049)", "vis tôle tête cylindrique bombée 3,5x13 inox A4 DIN 7981",
        d=3.5, longueur=13, pas=1.3, tete=BOMBEE_POZIDRIV, pointe="conique", tete_d=6.9, tete_k=2.6),
    "ECROU-FREIN-M4": _fiche(
        "Écrou hexagonal autofreiné M4, bague nylon",
        [("Filetage", "M4 × 0,7"), ("Surplat", "7 mm"), ("Hauteur", "5 mm")],
        f"{A2}, bague polyamide", "DIN 985 (ISO 10511)", "écrou frein nylstop M4 inox A2 DIN 985",
        INOX, *_ecrou(4, 7, 5, True)),
    "ECROU-FREIN-M3": _fiche(
        "Écrou hexagonal autofreiné M3, bague nylon",
        [("Filetage", "M3 × 0,5"), ("Surplat", "5,5 mm"), ("Hauteur", "4 mm")],
        f"{A2}, bague polyamide", "DIN 985 (ISO 10511)", "écrou frein nylstop M3 inox A2 DIN 985",
        INOX, *_ecrou(3, 5.5, 4, True)),
    "ECROU-INOX-M2": _fiche(
        "Écrou hexagonal M2",
        [("Filetage", "M2 × 0,4"), ("Surplat", "4 mm"), ("Hauteur", "1,6 mm (2 mm chez le vendeur cité)")],
        A2, "ISO 4032 (DIN 934)", "écrou hexagonal M2 inox A2 ISO 4032",
        INOX, *_ecrou(2, 4, 1.6, False)),
    "RONDELLE-INOX-M6": _fiche(
        "Rondelle plate large M6",
        [("Trou", "Ø 6,4 mm"), ("Extérieur", "Ø 18 mm"), ("Épaisseur", "1,6 mm")],
        A2, "ISO 7093-1 (DIN 9021)", "rondelle large M6 inox A2 ISO 7093 6,4x18",
        INOX, *_rondelle(6.4, 18, 1.6)),
    "RONDELLE-INOX-M4": _fiche(
        "Rondelle plate M4",
        [("Trou", "Ø 4,3 mm"), ("Extérieur", "Ø 9 mm"), ("Épaisseur", "0,8 mm")],
        A2, "ISO 7089 (DIN 125-A)", "rondelle plate M4 inox A2 ISO 7089 4,3x9",
        INOX, *_rondelle(4.3, 9, 0.8)),
    "RONDELLE-INOX-M3": _fiche(
        "Rondelle plate M3",
        [("Trou", "Ø 3,2 mm"), ("Extérieur", "Ø 7 mm (6,7 mm chez le vendeur cité)"),
         ("Épaisseur", "0,5 mm")],
        A2, "ISO 7089 (DIN 125-A)", "rondelle plate M3 inox A2 ISO 7089 3,2x7",
        INOX, *_rondelle(3.2, 7, 0.5)),
    "CABLE-4x0,22": _fiche(
        "Câble blindé rond à 4 conducteurs de 0,22 mm²",
        [("Conducteurs", "4 × 0,22 mm², multibrins"), ("Diamètre extérieur", "4,9 mm, rond"),
         ("Longueur", "1 m")],
        "Cuivre, écran, gaine souple noire",
        "Aucune citée : choisir un câble rond, que le presse-étoupe M16 serre",
        "câble blindé rond 4x0,22 mm²", GAINE, _cable_rond, (4.9, 4.9, 75)),
    "RACCORD-ETANCHE-0,25": _fiche(
        "Manchon thermorétractable à souder, 0,25 à 0,34 mm²",
        [("Fils", "0,25 à 0,34 mm² (AWG 26 à 24) : les manchons blancs"), ("Longueur", "26 mm"),
         ("Étain", "un anneau au milieu, fondu à 115 °C"),
         ("Étanchéité", "un anneau de colle à chaque bout ; indice non donné par le vendeur")],
        "Gaine thermorétractable, étain, colle", "Aucune : manchon du commerce",
        "manchon à souder thermorétractable étanche blanc AWG 26-24", NYLON,
        _manchon_a_souder, (2.2, 2.2, 26)),
    "RIVET-ALU-4,8x10": _fiche(
        "Rivet aveugle à tête plate Ø 4,8 × 10",
        [("Diamètre du corps", "4,8 mm"), ("Longueur du corps", "10 mm"),
         ("Tête", "plate, Ø 9,5 mm"), ("Serrage", "4 à 7 mm d’épaisseur cumulée"),
         ("Perçage", "Ø 4,9 mm"), ("Tige", "Ø 2,9 mm, cassée à la pose")],
        "Corps aluminium, tige acier", "ISO 15977 (corps aluminium, tige acier, tête plate)",
        "rivet aveugle aluminium 4,8x10 tête plate ISO 15977",
        ALUMINIUM, _rivet, (9.5, 9.5, 36.5)),
    "CHEVILLE-NYLON-10": _fiche(
        "Cheville universelle Ø 10 × 50",
        [("Diamètre", "10 mm"), ("Longueur", "50 mm"), ("Perçage", "Ø 10 mm, 60 mm de profondeur"),
         ("Vis", "Ø 6 à 8 mm (ici le tire-fond de 6)")],
        "Polyamide (nylon)", "Aucune : cheville du commerce, choisir le même diamètre et la même longueur",
        "cheville nylon universelle 10x50", NYLON, _cheville, (14, 14, 50)),
    "ENTRETOISE-M3-10": _fiche(
        "Entretoise femelle-femelle M3 × 10",
        [("Filetage", "M3 aux deux bouts"), ("Longueur", "10 mm"), ("Corps", "rond, Ø 5,4 mm")],
        "Polyamide (nylon)", "Aucune : entretoise du commerce", "entretoise nylon femelle femelle M3x10",
        NYLON, _entretoise, (5.4, 5.4, 10)),
    "ACCOUPLEMENT-6x8": _fiche(
        "Accouplement rigide 6 → 8 mm",
        [("Alésages", "6 et 8 mm"), ("Diamètre extérieur", "14 mm"), ("Longueur", "25 mm"),
         ("Serrage", "4 vis de pression M4 fournies")],
        "Alliage d’aluminium", "Aucune : accouplement du commerce",
        "accouplement rigide 6x8 mm D14 L25", ALUMINIUM, _accouplement, (14, 14, 25)),
    "ALU-CORNIERE-30x30x3": _fiche(
        "Équerre coupée dans la cornière 30 × 30 × 3",
        [("Cornière", "30 × 30 × 3 mm, à angles vifs"), ("Équerre", "30 mm de long"),
         ("Trous", "2 × Ø 4,9 mm par aile, pour les rivets")],
        "Aluminium 6060 (EN 573-3)", "EN 755-9 (profilés filés : cotes et tolérances)",
        "cornière aluminium 30x30x3 6060", ALUMINIUM, _equerre, (30, 30, 30)),
    "MASTIC-COLLE-MS": _fiche(
        "Mastic-colle polymère (MS) en cartouche de 290 ml",
        [("Contenance", "290 ml"), ("Cartouche", "Ø 47 mm, pour pistolet standard"),
         ("Cordon", "≈ 12 m de cordon de 5 mm par cartouche")],
        "Polymère MS (silyl modifié)", "Aucune citée : choisir un mastic-colle MS intérieur-extérieur",
        "mastic colle polymère MS 290 ml", CARTOUCHE, _cartouche, (47, 47, 290)),
    "COLLE-EPOXY": _fiche(
        "Colle époxy bi-composant en seringue double de 24 ml",
        [("Contenance", "24 ml"), ("Mélange", "1 : 1, par la seringue double"),
         ("Prise", "rapide (≈ 5 min), à poncer avant")],
        "Résine époxy et durcisseur", "Aucune citée : choisir une époxy structurale bi-composant",
        "colle époxy bi-composant seringue 24 ml", SERINGUE, _seringue, (40, 18, 121)),
}


def cotes(reference: str) -> Fiche:
    if reference not in CATALOGUE:
        raise QuincaillerieSansFiche(
            f"quincaillerie sans fiche au catalogue : {reference} ; "
            f"ajouter sa fiche à catalogue.CATALOGUE")
    return CATALOGUE[reference]


def _references() -> list[str]:
    from porte.chiffrage import REGLES_QUINCAILLERIE

    return sorted({r.reference for r in REGLES_QUINCAILLERIE})


def _donnees(reference: str, prix: dict[str, Article]) -> dict:
    f = cotes(reference)
    a = prix.get(reference)
    return {
        "reference": reference,
        "designation": f.designation,
        "cotes": [{"cote": nom, "valeur": valeur} for nom, valeur in f.cotes],
        "matiere": f.matiere,
        "norme": f.norme,
        "recherche": f.recherche,
        "article": a.article if a else "",
        "conditionnement": a.unite_achat if a else "",
        "vendeur": a.type_fournisseur if a else "",
        "lien": a.lien if a else "",
    }


def json_catalogue(prix: dict[str, Article]) -> str:
    """Les fiches, une par référence de quincaillerie, dans l’ordre des
    références."""
    fiches = [_donnees(r, prix) for r in _references()]
    return json.dumps(fiches, ensure_ascii=False, indent=2) + "\n"


def glb(prix: dict[str, Article]) -> bytes:
    """Le catalogue en glTF 2.0 binaire : un nœud par référence, nommé par
    elle, côte à côte le long de x, posé sur y = 0 ; sa fiche dans ses
    extras ; un matériau par rendu."""
    donnees = bytearray()
    vues, accesseurs, maillages, noeuds = [], [], [], []
    rendus = list(RENDUS)
    x = 0.0

    def ajouter(valeurs: array, avec_bornes: bool) -> int:
        donnees.extend(b"\x00" * (-len(donnees) % 4))
        vues.append({"buffer": 0, "byteOffset": len(donnees),
                     "byteLength": len(valeurs) * 4, "target": 34962})
        donnees.extend(valeurs.tobytes())
        accesseur = {"bufferView": len(vues) - 1, "componentType": 5126,
                     "count": len(valeurs) // 3, "type": "VEC3"}
        if avec_bornes:
            accesseur["min"] = [min(valeurs[i::3]) for i in range(3)]
            accesseur["max"] = [max(valeurs[i::3]) for i in range(3)]
        accesseurs.append(accesseur)
        return len(accesseurs) - 1

    for reference in _references():
        fiche = cotes(reference)
        forme = fiche.forme()
        positions, normales = _triangles(forme, TOLERANCE_MAILLAGE, DECIMALES, ANGLE_MAILLAGE)
        maillages.append({"name": reference, "primitives": [{
            "attributes": {"POSITION": ajouter(positions, True),
                           "NORMAL": ajouter(normales, False)},
            "material": rendus.index(fiche.rendu)}]})
        b = forme.BoundBox
        noeuds.append({
            "name": reference,
            "mesh": len(maillages) - 1,
            "translation": [round((x - b.XMin) / 1000, DECIMALES) + 0.0,
                            round(-b.ZMin / 1000, DECIMALES) + 0.0,
                            round((b.YMin + b.YMax) / 2000, DECIMALES) + 0.0],
            "extras": _donnees(reference, prix),
        })
        x += b.XLength + ECART_MM

    materiaux = [{"name": nom, "pbrMetallicRoughness": {
        "baseColorFactor": [*r.couleur, 1.0], "metallicFactor": r.metal,
        "roughnessFactor": r.rugosite}} for nom, r in RENDUS.items()]
    document = {
        "asset": {"version": "2.0", "generator": "thyra/modele"},
        "scene": 0,
        "scenes": [{"name": "Catalogue de quincaillerie", "nodes": list(range(len(noeuds)))}],
        "nodes": noeuds,
        "meshes": maillages,
        "materials": materiaux,
        "accessors": accesseurs,
        "bufferViews": vues,
        "buffers": [{"byteLength": len(donnees)}],
    }
    texte = json.dumps(document, ensure_ascii=False, separators=(",", ":"))
    chunks = (_chunk(b"JSON", texte.encode("utf-8"), b" ")
              + _chunk(b"BIN\x00", bytes(donnees), b"\x00"))
    return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks
