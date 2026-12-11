"""La porte : cadre, guidage, vantail, capot, boîtier, motorisation et
capteurs, construits depuis les paramètres.

Repère (mm) : x le long du passage, de 0 à sa largeur, de gauche à droite vu
du côté protégé ; y du côté protégé vers le mur (la face avant du cadre en
y = 0, le cadre contre le mur en y = MONTANT_Y) ; z vers le haut, seuil du
passage en z = 0. Le modèle se construit rangé à droite (le vantail se range
vers les x croissants) ; rangé à gauche, il est le miroir exact de celui-ci
par le plan médian du passage (x = largeur / 2).

Le passage reste libre : le cadre l’entoure (montants à gauche et à droite,
U au-dessus, cornières en dessous) et le vantail ouvert est rangé au-delà.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import FreeCAD
import Part

from parametres import Parametres
from porte import boitier
from porte.boitier import (
    ANGLE_PRESSION,
    ARBRE,
    DEBATTEMENT_DEBRAYAGE,
    JEU_PIGNON,
    LARGEUR_PIGNON,
    MARGE_ENGRENEMENT,
    MODULE,
    RAYON_PRIMITIF,
    RAYON_TETE,
    Boite,
    Percage,
)
from porte.piece import Collecte, Piece, boite, depuis_forme

GROUPES = ("Cadre", "Guidage", "Vantail", "Capot", *boitier.GROUPES)
POSITIONS = ("fermee", "ouverte")

ALU_PROFILE = "Aluminium 6060, profilé"
ALU_TOLE = "Aluminium 5754, tôle"
PEHD = "PEHD"
POM = "Polyacétal (POM)"
EPDM = "EPDM"

# Le vantail fermé dépasse le passage de chaque côté ; côté rangement, il
# dépasse en plus de ce qu’il faut pour que la crémaillère reste sous le pignon
# sur toute la course (voir construire).
RECOUVREMENT = 20
# Le vantail entre dans le U en haut et dans la fente en bas : au moins
# ENGAGEMENT_MIN, pour qu’aucun jour ne laisse faire levier.
ENGAGEMENT_MIN = 10
ENGAGEMENT = 20
RAYON_ANGLES = 6  # angles du vantail, R ≥ 5 mm
BOUDIN = 12  # diamètre du boudin EPDM du bord de fermeture
GARDE = 10  # le vantail rangé s’arrête à cette distance du passage
JEU_RANGEMENT = 10  # entre le vantail rangé et le montant du côté de rangement

# Montants : tube rectangulaire, 40 mm le long du passage, 80 mm du côté
# protégé jusqu’au mur.
MONTANT_X, MONTANT_Y, MONTANT_EP = 40, 80, 2
TROU = 7  # diamètre des trous de fixation
TROU_BORD = 40  # du bout du montant au premier trou
TROU_PAS_MAX = 300  # entre deux trous d’un montant

# Le U du haut (ouvert vers le bas), centré sur le plan du vantail.
U_LARGEUR, U_HAUTEUR, U_EP = 40, 40, 3
PATIN_HAUTEUR = 15
JEU_PATIN = 0.5
# Fente basse : deux cornières, chacune à JEU_FENTE du vantail.
CORNIERE, CORNIERE_EP = 30, 3
JEU_FENTE = 2
# Le plan médian du vantail, à mi-profondeur des montants.
Y_VANTAIL = MONTANT_Y / 2

# Crémaillère module 1 (porte/boitier.py), section 10 × 10, sur le chant haut
# du vantail.
CREMAILLERE_LARGEUR = 10
CREMAILLERE_HAUTEUR = 10

CAPOT_EP = 1.5
# Le plat posé sur le U, qui ferme la fente entre le dos du U et le mur.
COUVRE_JOINT_LARGEUR, COUVRE_JOINT_EP = 30, 3


@dataclass(frozen=True)
class Trou:
    """Un trou de fixation du cadre, percé de part en part selon y : x et z de
    son axe dans le repère du modèle."""
    x_mm: float
    z_mm: float
    diametre_mm: float


@dataclass(frozen=True)
class Modele:
    parametres: Parametres
    position: str
    pieces: list[Piece]
    trous_fixation: list[Trou]
    longueur_cadre: int
    course: float  # déplacement du vantail de fermé à rangé
    dents_cremaillere: int
    boite: Boite  # la boîte étanche du boîtier
    percages_boitier: tuple[Percage, ...]  # les trous à percer dans la boîte

    def groupes(self) -> list[str]:
        return [g for g in GROUPES if any(p.groupe == g for p in self.pieces)]

    def groupe(self, groupe: str) -> list[Piece]:
        return [p for p in self.pieces if p.groupe == groupe]

    def piece(self, nom: str) -> Piece:
        return next(p for p in self.pieces if p.nom == nom)

    def boite_englobante(self) -> FreeCAD.BoundBox:
        boite = FreeCAD.BoundBox()
        for piece in self.pieces:
            boite.add(piece.forme.BoundBox)
        return boite


_boite = boite


def _tube(x0, x1, y0, y1, z0, z1, ep) -> Part.Shape:
    """Tube rectangulaire vertical (le long de z)."""
    return _boite(x0, x1, y0, y1, z0, z1).cut(
        _boite(x0 + ep, x1 - ep, y0 + ep, y1 - ep, z0 - 1, z1 + 1))


def _debut_dents(x0, longueur) -> float:
    """Le milieu de la première dent d’une crémaillère commencée en x0."""
    pas = math.pi * MODULE
    return x0 + (longueur - (math.floor(longueur / pas) - 1) * pas) / 2


def _cremaillere(x0, longueur, y0, z0) -> tuple[Part.Shape, int]:
    """Crémaillère droite de module 1 : une dent tous les π mm (pas = π × m),
    saillie m, creux 1,25 m, flancs à 20° ; dents centrées sur la longueur."""
    pas = math.pi * MODULE
    dents = math.floor(longueur / pas)
    hauteur_dent = 2.25 * MODULE
    z_pied = z0 + CREMAILLERE_HAUTEUR - hauteur_dent
    z_tete = z0 + CREMAILLERE_HAUTEUR
    pied = pas / 2 + 2 * 1.25 * MODULE * math.tan(ANGLE_PRESSION)
    tete = pas / 2 - 2 * MODULE * math.tan(ANGLE_PRESSION)
    debut = _debut_dents(x0, longueur)
    points = [FreeCAD.Vector(x0, 0, z0), FreeCAD.Vector(x0, 0, z_pied)]
    for i in range(dents):
        c = debut + i * pas
        points += [FreeCAD.Vector(c - pied / 2, 0, z_pied), FreeCAD.Vector(c - tete / 2, 0, z_tete),
                   FreeCAD.Vector(c + tete / 2, 0, z_tete), FreeCAD.Vector(c + pied / 2, 0, z_pied)]
    points += [FreeCAD.Vector(x0 + longueur, 0, z_pied), FreeCAD.Vector(x0 + longueur, 0, z0),
               points[0]]
    face = Part.Face(Part.makePolygon(points))
    forme = face.extrude(FreeCAD.Vector(0, CREMAILLERE_LARGEUR, 0))
    forme.translate(FreeCAD.Vector(0, y0, 0))
    return forme, dents


def _trous(x_centre, z0, z1) -> list[float]:
    """Les cotes z des trous d’un montant : à TROU_BORD de chaque bout, et
    entre eux régulièrement, jamais à plus de TROU_PAS_MAX."""
    haut, bas = z1 - TROU_BORD, z0 + TROU_BORD
    intervalles = max(1, math.ceil((haut - bas) / TROU_PAS_MAX))
    return [round(bas + i * (haut - bas) / intervalles, 1) for i in range(intervalles + 1)]


def construire(parametres: Parametres, position: str = "fermee") -> Modele:
    """La porte, vantail fermé ou rangé (ouvert)."""
    if position not in POSITIONS:
        raise ValueError(f"position {position!r} : fermee ou ouverte")
    L, H, ep = parametres.largeur, parametres.hauteur, parametres.epaisseur_vantail

    # Le vantail et sa course. Le pignon est fixe : la crémaillère (longue
    # comme le vantail) doit le dépasser de MARGE_ENGRENEMENT aux deux bouts de
    # la course, donc être plus longue que la course de 2 marges.
    x_vantail_ferme = -RECOUVREMENT
    x_vantail_range = L + GARDE + BOUDIN  # bord du vantail, boudin devant
    course = x_vantail_range - x_vantail_ferme
    largeur_vantail = course + 2 * MARGE_ENGRENEMENT
    decalage = course if position == "ouverte" else 0
    x_pignon = x_vantail_range + MARGE_ENGRENEMENT

    # Le cadre : montant de gauche contre le boudin du vantail fermé, montant
    # de droite après le vantail rangé.
    x_gauche = x_vantail_ferme - BOUDIN  # face intérieure du montant de gauche
    x_droite = x_vantail_range + largeur_vantail + JEU_RANGEMENT
    z_bas, z_haut = -CORNIERE, H + U_HAUTEUR
    longueur_cadre = round(x_droite - x_gauche + 2 * MONTANT_X)
    longueur_guides = x_droite - x_gauche

    pieces = Collecte(GROUPES)
    trous: list[Trou] = []
    for x0 in (x_gauche - MONTANT_X, x_droite):
        montant = _tube(x0, x0 + MONTANT_X, 0, MONTANT_Y, z_bas, z_haut, MONTANT_EP)
        x_trou = x0 + MONTANT_X / 2
        for z in _trous(x_trou, z_bas, z_haut):
            montant = montant.cut(Part.makeCylinder(
                TROU / 2, MONTANT_Y + 2, FreeCAD.Vector(x_trou, -1, z), FreeCAD.Vector(0, 1, 0)))
            trous.append(Trou(x_trou, z, TROU))
        pieces.ajouter("Cadre", "Montant", ALU_PROFILE,
                       f"Tube {MONTANT_X}×{MONTANT_Y}×{MONTANT_EP}, {len(_trous(x_trou, z_bas, z_haut))} trous Ø {TROU}",
                       z_haut - z_bas, montant)

    # L’axe du pignon : son rayon primitif au-dessus de la ligne primitive de
    # la crémaillère (une saillie sous le sommet des dents).
    z_vantail_bas, z_vantail_haut = -ENGAGEMENT, H + ENGAGEMENT
    z_pignon = z_vantail_haut + CREMAILLERE_HAUTEUR - MODULE + RAYON_PRIMITIF
    haut_pignon = z_pignon + RAYON_TETE + DEBATTEMENT_DEBRAYAGE  # débrayé

    # Le U du haut, ouvert vers le bas, ses ailes posées sur le haut du passage ;
    # une lumière dans l’aile avant et l’âme laisse passer l’arbre et le pignon.
    y0, y1 = Y_VANTAIL - U_LARGEUR / 2, Y_VANTAIL + U_LARGEUR / 2
    u = _boite(x_gauche, x_droite, y0, y1, H, H + U_HAUTEUR).cut(
        _boite(x_gauche - 1, x_droite + 1, y0 + U_EP, y1 - U_EP, H - 1, H + U_HAUTEUR - U_EP))
    ecart = RAYON_TETE + JEU_PIGNON
    u = u.cut(_boite(x_pignon - ecart, x_pignon + ecart, y0 - 1,
                     Y_VANTAIL + LARGEUR_PIGNON / 2 + JEU_PIGNON,
                     z_pignon - ecart, H + U_HAUTEUR + 1))
    pieces.ajouter("Guidage", "U du haut", ALU_PROFILE, f"U {U_LARGEUR}×{U_HAUTEUR}×{U_EP}",
                   longueur_guides, u)
    # Le couvre-joint, posé sur le dos du U jusqu’au mur : sans lui, une fente
    # de MONTANT_Y − y1 monte du côté du mur sur toute la longueur du cadre, et
    # passe dans le capot par-dessus le U.
    y_couvre_joint = MONTANT_Y - COUVRE_JOINT_LARGEUR
    pieces.ajouter("Guidage", "Couvre-joint", ALU_PROFILE,
                   f"Plat {COUVRE_JOINT_LARGEUR}×{COUVRE_JOINT_EP}", longueur_guides,
                   _boite(x_gauche, x_droite, y_couvre_joint, MONTANT_Y,
                          z_haut, z_haut + COUVRE_JOINT_EP))
    face_vantail = (Y_VANTAIL - ep / 2, Y_VANTAIL + ep / 2)
    for ya, yb in ((y0 + U_EP, face_vantail[0] - JEU_PATIN), (face_vantail[1] + JEU_PATIN, y1 - U_EP)):
        pieces.ajouter("Guidage", "Patin PEHD", PEHD,
                       f"Plat {round(yb - ya, 1):g}×{PATIN_HAUTEUR}".replace(".", ","),
                       longueur_guides, _boite(x_gauche, x_droite, ya, yb, H, H + PATIN_HAUTEUR))

    # La fente basse : deux cornières, aile debout contre le vantail, aile
    # couchée vers l’extérieur ; rien entre elles sous le vantail.
    for sens, face in ((-1, face_vantail[0] - JEU_FENTE), (1, face_vantail[1] + JEU_FENTE)):
        debout = sorted((face, face + sens * CORNIERE_EP))
        couchee = sorted((face, face + sens * CORNIERE))
        corniere = _boite(x_gauche, x_droite, *debout, z_bas, 0).fuse(
            _boite(x_gauche, x_droite, *couchee, z_bas, z_bas + CORNIERE_EP)).removeSplitter()
        pieces.ajouter("Guidage", "Cornière de la fente basse", ALU_PROFILE,
                       f"Cornière {CORNIERE}×{CORNIERE}×{CORNIERE_EP}", longueur_guides, corniere)
        corniere_arriere = corniere  # la seconde, du côté du mur

    # Le vantail, sa crémaillère sur le chant haut et le boudin du bord de
    # fermeture (à gauche quand il se range à droite).
    xv = x_vantail_ferme + decalage
    vantail = _boite(xv, xv + largeur_vantail, *face_vantail, z_vantail_bas, z_vantail_haut)
    angles = [a for a in vantail.Edges
              if abs(a.Vertexes[0].Point.y - a.Vertexes[1].Point.y) > 0]
    vantail = vantail.makeFillet(RAYON_ANGLES, angles)
    pieces.ajouter("Vantail", "Vantail", ALU_TOLE,
                   f"Tôle aluminium {ep:g} mm, angles R {RAYON_ANGLES}".replace(".", ","),
                   largeur_vantail, vantail)
    cremaillere, dents = _cremaillere(xv, largeur_vantail, Y_VANTAIL - CREMAILLERE_LARGEUR / 2,
                                      z_vantail_haut)
    pieces.ajouter("Vantail", "Crémaillère", POM,
                   f"Crémaillère module 1, {CREMAILLERE_LARGEUR}×{CREMAILLERE_HAUTEUR}, {dents} dents",
                   largeur_vantail, cremaillere)
    boudin = Part.makeCylinder(BOUDIN / 2, H, FreeCAD.Vector(xv - BOUDIN / 2, Y_VANTAIL, 0),
                               FreeCAD.Vector(0, 0, 1))
    pieces.ajouter("Vantail", "Boudin EPDM", EPDM, f"Boudin Ø {BOUDIN}", H, boudin)

    # Le capot : tôle pliée sur la zone de rangement, dessus et face avant,
    # entre le passage et le montant du côté de rangement ; il passe au-dessus
    # du pignon débrayé, et sa face avant a une lumière pour l’arbre.
    x_capot = L + GARDE / 2
    z_capot = max(z_haut, haut_pignon + JEU_PIGNON)
    capot = _boite(x_capot, x_droite, -CAPOT_EP, MONTANT_Y, z_capot, z_capot + CAPOT_EP).fuse(
        _boite(x_capot, x_droite, -CAPOT_EP, 0, z_bas, z_capot)).removeSplitter()
    rayon_lumiere = ARBRE / 2 + 1
    capot = capot.cut(_boite(x_pignon - rayon_lumiere, x_pignon + rayon_lumiere, -CAPOT_EP - 1, 1,
                             z_pignon - rayon_lumiere,
                             z_pignon + rayon_lumiere + DEBATTEMENT_DEBRAYAGE))
    pieces.ajouter("Capot", "Capot", ALU_TOLE, f"Tôle aluminium {CAPOT_EP:g} mm pliée".replace(".", ","),
                   x_droite - x_capot, capot)

    # La cloison arrière ferme la zone de rangement derrière le vantail, du
    # dessous du cadre au couvre-joint : sans elle, un animal passe du côté du
    # mur au côté protégé en contournant le bord du vantail sous le capot. Elle
    # est au-delà du boudin du vantail rangé (le boudin, plus épais que le
    # vantail, ne la croise jamais) et à JEU_FENTE du dos du vantail, comme
    # les cornières de la fente basse.
    x_cloison = x_vantail_range + JEU_FENTE
    cloison = _boite(x_cloison, x_cloison + CAPOT_EP, face_vantail[1] + JEU_FENTE, MONTANT_Y,
                     z_bas, z_haut).cut([
                         _boite(x_cloison - 1, x_cloison + CAPOT_EP + 1, y0, y1, H, z_haut + 1),
                         corniere_arriere])
    pieces.ajouter("Capot", "Cloison arrière", ALU_TOLE,
                   f"Tôle aluminium {CAPOT_EP:g} mm découpée".replace(".", ","),
                   z_haut - z_bas, cloison)

    # Le boîtier, la motorisation et les capteurs.
    debut = _debut_dents(xv, largeur_vantail)
    pas = math.pi * MODULE
    dent = debut + round((x_pignon - debut) / pas) * pas
    x_aimant_ferme = x_vantail_ferme + largeur_vantail - boitier.AIMANT_DEPUIS_BORD
    choisi = boitier.ajouter(pieces, boitier.Implantation(
        largeur=L, hauteur=H, y_avant=-CAPOT_EP, x_axe=x_pignon, z_axe=z_pignon,
        y_pignon=Y_VANTAIL, ecart_dent=dent - x_pignon, y_capteurs=y0 + U_EP,
        y_vantail_avant=face_vantail[0], x_aimant=x_aimant_ferme + decalage,
        x_aimant_ferme=x_aimant_ferme, course=course, z_appui=z_haut,
        y_appui=y_couvre_joint))

    liste = pieces.liste()
    percages = choisi.percages
    if parametres.cote_rangement == "gauche":
        liste = [_miroir(p, L) for p in liste]
        trous = [Trou(round(L - t.x_mm, 1) + 0.0, t.z_mm, t.diametre_mm) for t in trous]
        percages = tuple(replace(p, x_mm=L - p.x_mm) for p in percages)
    return Modele(parametres, position, liste, trous, longueur_cadre, course, dents,
                  choisi.boite, percages)


def _miroir(piece: Piece, largeur: float) -> Piece:
    forme = piece.forme.mirror(FreeCAD.Vector(largeur / 2, 0, 0), FreeCAD.Vector(1, 0, 0))
    return depuis_forme(piece.nom, piece.groupe, piece.designation, piece.materiau,
                        piece.section, piece.longueur_mm, forme)
