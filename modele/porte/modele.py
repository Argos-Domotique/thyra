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
from porte.carte import PLAQUES, Plaque
from porte.debrayage import Mecanisme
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
from porte.piece import Collecte, Emplacement, Piece, boite, depuis_forme, emplacement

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
# Les patins sont vissés, pas collés : aucune colle ne tient sur le PEHD. Des
# vis à tôle 3,5 × 13 (tête Ø 6,9, 2,6 mm), tous les VIS_PATIN_PAS au plus, de
# l’extérieur à travers chaque aile du U ; leur pointe s’arrête avant la face
# où glisse le vantail. Leur axe est assez bas pour que leur tête passe sous
# les équerres derrière le U et sous la rallonge des capteurs devant lui ; une
# vis qui tomberait sur une pièce posée contre le U (la patte d’un capteur, la
# cloison) s’en écarte de VIS_PATIN_GARDE, de son axe au bord de la pièce.
VIS_PATIN_BORD, VIS_PATIN_PAS, VIS_PATIN_HAUT = 40, 200, 6
VIS_PATIN_GARDE = 7
TETE_VIS_PATIN, TETE_VIS_PATIN_EP = 6.9, 2.6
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
# Le capot couvre aussi la face avant du montant côté rangement, sur
# CAPOT_SUR_MONTANT : ses deux vis « sur le montant » y entrent dans la paroi
# avant du tube. Il s’arrête avant la rondelle des tire-fonds (Ø 12, à l’axe
# du montant) avec 2 mm de jeu.
CAPOT_SUR_MONTANT = MONTANT_X / 2 - 6 - 2
VIS_CAPOT_BORD = 15  # des deux vis du capot sur le montant aux bouts du montant
# Le plat posé sur le U, qui ferme la fente entre le dos du U et le mur.
COUVRE_JOINT_LARGEUR, COUVRE_JOINT_EP = 30, 3

# Les équerres coupées dans la cornière du guidage (EQUERRE de long), une à
# chaque bout du U et des cornières, en haut et en bas de la cloison arrière.
# Une aile contre chaque pièce assemblée, deux rivets dans chaque aile : au
# milieu de la partie libre de l’aile, à RIVETS_EQUERRE du bout de l’équerre.
# Contre le montant ou la cloison, derrière le U, il ne reste que
# MONTANT_Y − (dos du U) = 20 mm jusqu’au mur : cette aile-là est recoupée.
# Les rivets des équerres du U sont au-dessus des patins (leur bulbe, dans le
# U, ne les touche pas).
EQUERRE = 30
RIVETS_EQUERRE = (9, 21)
SECTION_EQUERRE = f"Cornière {CORNIERE}×{CORNIERE}×{CORNIERE_EP}, coupée à {EQUERRE}"

# Les points de fixation que le modèle place (Modele.fixations), par clé.
RIVETS_EQUERRES_GUIDAGE = "rivets des équerres du guidage"
RIVETS_EQUERRES_CLOISON = "rivets des équerres de la cloison"
VIS_CAPOT_MONTANT = "vis du capot sur le montant"
VIS_PATINS = "vis des patins"


@dataclass(frozen=True)
class Trou:
    """Un trou de fixation du cadre, percé de part en part selon y : x et z de
    son axe dans le repère du modèle."""
    x_mm: float
    z_mm: float
    diametre_mm: float


@dataclass(frozen=True)
class Lumiere:
    """La lumière du pignon, découpée dans l’arête haute et avant du U : de x0
    à x1 le long du U, `profondeur` dans l’âme depuis la face avant, `hauteur`
    dans l’aile avant depuis le dessus."""
    x0: float
    x1: float
    profondeur: float
    hauteur: float

    @property
    def largeur(self) -> float:
        return self.x1 - self.x0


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
    # Les points de fixation placés par le modèle (rivets des équerres, vis des
    # capteurs, vis du capot sur le montant), dans l’ordre du montage.
    fixations: dict[str, tuple[Emplacement, ...]]
    # Une pièce posée contre une autre, d’où la notice cote sa position (les
    # équerres : le guide ou la cloison qu’elles tiennent ; les capteurs : leur patte).
    appuis: dict[str, str]
    lumiere_u: Lumiere  # la découpe du U pour le pignon et son arbre
    # Les pièces qui suivent le vantail sur sa course (le vantail, sa
    # crémaillère, son boudin et l’aimant collé dessus) : l’animation de
    # l’accueil du site les fait glisser de `course` vers le côté de rangement.
    mobiles: frozenset[str] = frozenset()
    # Le débrayage, en cotes dans la boîte (porte rangée à droite).
    mecanisme: Mecanisme | None = None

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


def _equerre(coin, n_a, n_b, axe, aile_a: float, aile_b: float):
    """Une équerre de cornière (épaisseur CORNIERE_EP, EQUERRE de long selon
    `axe`) dont l’arête extérieure passe par `coin` : l’aile A s’appuie sur la
    face de normale `n_a` (sortante, vers l’équerre) et s’étend selon `n_b`
    sur `aile_a` ; l’aile B s’appuie sur la face de normale `n_b` et s’étend
    selon `n_a` sur `aile_b`. Rend la forme et les points des rivets (aile B,
    puis aile A) : (point sur la face libre de l’aile, sens d’entrée)."""
    c = FreeCAD.Vector(*coin)
    na, nb, ax = (FreeCAD.Vector(*v) for v in (n_a, n_b, axe))

    def pave(e1, l1, e2, l2):
        coins = [c + e1 * s + e2 * t + ax * u
                 for s in (0, l1) for t in (0, l2) for u in (0, EQUERRE)]
        return _boite(min(p.x for p in coins), max(p.x for p in coins),
                      min(p.y for p in coins), max(p.y for p in coins),
                      min(p.z for p in coins), max(p.z for p in coins))

    forme = pave(nb, aile_a, na, CORNIERE_EP).fuse(pave(na, aile_b, nb, CORNIERE_EP)).removeSplitter()
    rivets = []
    for aile, normale, autre, largeur in (("B", nb, na, aile_b), ("A", na, nb, aile_a)):
        milieu = (CORNIERE_EP + largeur) / 2
        for u in RIVETS_EQUERRE:
            p = c + autre * milieu + normale * CORNIERE_EP + ax * u
            rivets.append((aile, (p.x, p.y, p.z), (-normale.x, -normale.y, -normale.z)))
    return forme, rivets


def _trous(x_centre, z0, z1) -> list[float]:
    """Les cotes z des trous d’un montant : à TROU_BORD de chaque bout, et
    entre eux régulièrement, jamais à plus de TROU_PAS_MAX."""
    haut, bas = z1 - TROU_BORD, z0 + TROU_BORD
    intervalles = max(1, math.ceil((haut - bas) / TROU_PAS_MAX))
    return [round(bas + i * (haut - bas) / intervalles, 1) for i in range(intervalles + 1)]


def _vis_patins(pieces: list[Piece], longueur: float, x0: float, z: float, y_avant: float,
                y_arriere: float) -> list[Emplacement]:
    """Les vis des patins : réparties le long du U, par l’aile avant dans le
    patin avant, puis par l’aile arrière dans l’autre ; écartées des pièces
    posées contre l’aile à leur hauteur."""
    n = math.ceil(longueur / VIS_PATIN_PAS) + 1
    pas = (longueur - 2 * VIS_PATIN_BORD) / (n - 1)
    rayon = TETE_VIS_PATIN / 2
    autour = [p.forme for p in pieces if p.designation not in ("U du haut", "Patin PEHD")]
    vis = []
    for i, (y, sens) in enumerate(((y_avant, 1), (y_arriere, -1)), 1):
        ya, yb = sorted((y, y - sens * TETE_VIS_PATIN_EP))
        bande = boite(x0, x0 + longueur, ya, yb, z - rayon, z + rayon)  # où passent les têtes
        genes = [s.BoundBox for f in autour if f.BoundBox.intersect(bande.BoundBox)
                 for s in f.common(bande).Solids]
        for k in range(n):
            x = x0 + VIS_PATIN_BORD + k * pas
            for b in genes:
                bords = b.XMin - VIS_PATIN_GARDE, b.XMax + VIS_PATIN_GARDE
                if bords[0] < x < bords[1]:
                    x = min(bords, key=lambda bord: abs(bord - x))
            vis.append(emplacement((x, y, z), (0, sens, 0), "U du haut 1", f"Patin PEHD {i}"))
    return vis


def construire(parametres: Parametres, position: str = "fermee", debrayage: float = 0.0,
               plaques: tuple[Plaque, ...] = PLAQUES) -> Modele:
    """La porte, vantail fermé ou rangé (ouvert) ; débrayage de 0 (embrayé, le
    repos) à 1 (levier levé en butée, pignon sorti) ; ses deux cartes câblées
    à la main, ou celles de ``porte.commandee``."""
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
    lumiere = Lumiere(x_pignon - ecart, x_pignon + ecart,
                      Y_VANTAIL + LARGEUR_PIGNON / 2 + JEU_PIGNON - y0,
                      H + U_HAUTEUR - (z_pignon - ecart))
    u = u.cut(_boite(lumiere.x0, lumiere.x1, y0 - 1, y0 + lumiere.profondeur,
                     H + U_HAUTEUR - lumiere.hauteur, H + U_HAUTEUR + 1))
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
    x_capot_bout = x_droite + CAPOT_SUR_MONTANT
    z_capot = max(z_haut, haut_pignon + JEU_PIGNON)
    capot = _boite(x_capot, x_capot_bout, -CAPOT_EP, MONTANT_Y, z_capot, z_capot + CAPOT_EP).fuse(
        _boite(x_capot, x_capot_bout, -CAPOT_EP, 0, z_bas, z_capot)).removeSplitter()
    rayon_lumiere = ARBRE / 2 + 1
    capot = capot.cut(_boite(x_pignon - rayon_lumiere, x_pignon + rayon_lumiere, -CAPOT_EP - 1, 1,
                             z_pignon - rayon_lumiere,
                             z_pignon + rayon_lumiere + DEBATTEMENT_DEBRAYAGE))
    pieces.ajouter("Capot", "Capot", ALU_TOLE, f"Tôle aluminium {CAPOT_EP:g} mm pliée".replace(".", ","),
                   x_capot_bout - x_capot, capot)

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
    nom_cloison = pieces.ajouter("Capot", "Cloison arrière", ALU_TOLE,
                                 f"Tôle aluminium {CAPOT_EP:g} mm découpée".replace(".", ","),
                                 z_haut - z_bas, cloison).nom

    # Les équerres : au bout du U (derrière lui, contre le montant) et des
    # cornières (sur leur aile couchée, contre le montant), sur chaque
    # montant ; en haut (derrière le U) et en bas (sur la cornière côté mur)
    # de la cloison, du côté du rangement.
    fixations: dict[str, list[Emplacement]] = {RIVETS_EQUERRES_GUIDAGE: [],
                                               RIVETS_EQUERRES_CLOISON: []}
    appuis: dict[str, str] = {}
    derriere_u = MONTANT_Y - y1  # l’aile recoupée, du dos du U au mur
    sur_couchee = z_bas + CORNIERE_EP
    # Chaque cornière : (lieu, face extérieure de son aile debout, vers l’extérieur).
    cornieres = (("de la cornière avant", face_vantail[0] - JEU_FENTE - CORNIERE_EP, -1),
                 ("de la cornière arrière", face_vantail[1] + JEU_FENTE + CORNIERE_EP, 1))
    noms_cornieres = {"de la cornière avant": "Cornière de la fente basse 1",
                      "de la cornière arrière": "Cornière de la fente basse 2"}

    def equerre(groupe, lieu, appui, coin, n_a, n_b, axe, aile_a, aile_b, piece_a, piece_b, cle):
        forme, rivets = _equerre(coin, n_a, n_b, axe, aile_a, aile_b)
        section = SECTION_EQUERRE if aile_a == CORNIERE else f"{SECTION_EQUERRE}, une aile à {aile_a:g}"
        nom = pieces.ajouter(groupe, "Équerre", ALU_PROFILE, section, EQUERRE, forme, lieu=lieu).nom
        appuis[nom] = appui
        for aile, point, sens in rivets:
            fixations[cle].append(emplacement(point, sens, nom, piece_b if aile == "B" else piece_a))

    for i, (x_face, n_x) in enumerate(((x_gauche, 1), (x_droite, -1)), 1):
        montant = f"Montant {i}"
        equerre("Guidage", "du U", "U du haut 1", (x_face, y1, z_haut - EQUERRE), (n_x, 0, 0),
                (0, 1, 0), (0, 0, 1), derriere_u, CORNIERE, montant, "U du haut 1",
                RIVETS_EQUERRES_GUIDAGE)
        for lieu, y_face, sens in cornieres:
            equerre("Guidage", lieu, noms_cornieres[lieu], (x_face, y_face, sur_couchee),
                    (n_x, 0, 0), (0, 0, 1), (0, sens, 0), CORNIERE, CORNIERE, montant,
                    noms_cornieres[lieu], RIVETS_EQUERRES_GUIDAGE)
    x_equerres = x_cloison + CAPOT_EP
    equerre("Capot", "de la cloison", nom_cloison, (x_equerres, y1, z_haut - EQUERRE), (1, 0, 0),
            (0, 1, 0), (0, 0, 1), derriere_u, CORNIERE, nom_cloison, "U du haut 1",
            RIVETS_EQUERRES_CLOISON)
    equerre("Capot", "de la cloison", nom_cloison, (x_equerres, cornieres[1][1], sur_couchee),
            (1, 0, 0), (0, 0, 1), (0, 1, 0), CORNIERE, CORNIERE, nom_cloison,
            noms_cornieres["de la cornière arrière"], RIVETS_EQUERRES_CLOISON)

    # Les deux vis du capot sur le montant côté rangement, dans sa face avant.
    fixations[VIS_CAPOT_MONTANT] = [
        emplacement((x_droite + CAPOT_SUR_MONTANT / 2, -CAPOT_EP, z), (0, 1, 0), "Capot 1", "Montant 2")
        for z in (z_bas + VIS_CAPOT_BORD, z_haut - VIS_CAPOT_BORD)]

    # Le boîtier, la motorisation et les capteurs.
    debut = _debut_dents(xv, largeur_vantail)
    pas = math.pi * MODULE
    dent = debut + round((x_pignon - debut) / pas) * pas
    x_aimant_ferme = x_vantail_ferme + largeur_vantail - boitier.AIMANT_DEPUIS_BORD
    choisi = boitier.ajouter(pieces, boitier.Implantation(
        largeur=L, hauteur=H, y_avant=-CAPOT_EP, x_axe=x_pignon, z_axe=z_pignon,
        y_pignon=Y_VANTAIL, ecart_dent=dent - x_pignon,
        y_vantail_avant=face_vantail[0], x_aimant=x_aimant_ferme + decalage,
        x_aimant_ferme=x_aimant_ferme, course=course, z_appui=z_haut,
        y_appui=y_couvre_joint, y_u_avant=y0, pose=debrayage,
        miroir=parametres.cote_rangement == "gauche", plaques=plaques))
    fixations.update(choisi.fixations)
    appuis.update(choisi.appuis)

    liste = pieces.liste()
    fixations[VIS_PATINS] = _vis_patins(liste, longueur_guides, x_gauche, H + VIS_PATIN_HAUT, y0, y1)
    percages = choisi.percages
    if parametres.cote_rangement == "gauche":
        liste = [_miroir(p, L) for p in liste]
        trous = [Trou(round(L - t.x_mm, 1) + 0.0, t.z_mm, t.diametre_mm) for t in trous]
        percages = tuple(replace(p, x_mm=L - p.x_mm) for p in percages)
        lumiere = replace(lumiere, x0=L - lumiere.x1, x1=L - lumiere.x0)
        fixations = {cle: [e.miroir(L) for e in liste_e] for cle, liste_e in fixations.items()}
    mobiles = frozenset(p.nom for p in liste if p.groupe == "Vantail" or p.designation == "Aimant")
    return Modele(parametres, position, liste, trous, longueur_cadre, course, dents,
                  choisi.boite, percages, {cle: tuple(v) for cle, v in fixations.items()}, appuis,
                  lumiere, mobiles, choisi.mecanisme)


def _miroir(piece: Piece, largeur: float) -> Piece:
    def retourner(forme):
        return forme.mirror(FreeCAD.Vector(largeur / 2, 0, 0), FreeCAD.Vector(1, 0, 0))

    teintes = []
    for locale, teinte in piece.teintes:
        element = locale.copy()
        element.translate(piece.position)
        teintes.append((retourner(element), teinte))
    return depuis_forme(piece.nom, piece.groupe, piece.designation, piece.materiau,
                        piece.section, piece.longueur_mm, retourner(piece.forme), teintes)
