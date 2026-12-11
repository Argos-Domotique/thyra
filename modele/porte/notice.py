"""La notice de montage d’un préréglage : des étapes numérotées dans l’ordre du
montage, chacune avec son image dessinée depuis le modèle, les pièces qu’elle
pose et la visserie qu’elle utilise ; ce qu’il faut préparer avant (débit,
perçages, pliages) et les réglages du premier essai.

ETAPES dit l’ordre du montage ; tout le reste vient du modèle et de la liste
d’achat :

- une étape pose des pièces du modèle, désignées par leur nom (« Montant 1 »)
  ou leur désignation (« Patin PEHD » : toutes celles qui restent). Chaque
  pièce est posée par une seule étape ;
- elle prend une part de règles de quincaillerie (porte/chiffrage.py,
  REGLES_QUINCAILLERIE), désignées par leur désignation : la moitié des
  équerres à un montant, l’autre moitié à l’autre. La somme des parts d’une
  règle fait 1 : toute la visserie de la liste d’achat sert, une fois ;
- elle se monte dans un ensemble (la porte, le vantail, la platine…) : son
  image montre en gris les pièces déjà posées dans cet ensemble, et en couleur
  celles de l’étape. Une étape qui en réunit un autre (le vantail équipé glissé
  dans le guidage) met ses pièces en valeur.

La porte se pose sur un mur déjà percé : l’ouverture du mur est le passage,
le mur reste plein partout où le cadre s’appuie (ouverture()). La notice en
donne les cotes et un dessin coté (image_mur) ; dès l’étape qui pose le cadre
sur le mur (au_mur), les images de la porte dessinent ce mur derrière elle.

L’image est une projection orthogonale, lignes cachées retirées par TechDraw
(porte.dessin.projeter) : la scène entière est projetée, puis chaque trait vu
est classé selon qu’il appartient aux pièces mises en valeur (projetées
seules). Sortie SVG déterministe, au dixième de pixel.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from fractions import Fraction

import FreeCAD
import Part

from porte.boitier import (
    DEBATTEMENT_DEBRAYAGE,
    DENTS_PIGNON,
    MARGE_ENGRENEMENT,
    MODULE,
    PORTEE_REED,
)
from porte.chiffrage import (
    EQUERRE_M,
    FOURNIES_AVEC,
    PIECES,
    REGLES_QUINCAILLERIE,
    Chiffrage,
    RegleQuincaillerie,
)
from porte.dessin import Polyligne, formes, projeter
from porte.modele import MONTANT_Y, Modele
from porte.piece import Piece, boite

FORMAT = 1  # version du format de la notice : change si un champ change de sens

# Directions d’où l’on regarde (depuis le modèle), porte rangée à droite ; rangée
# à gauche, x change de signe. Côté protégé : y < 0.
DEVANT = (1, -2, 1.2)  # côté protégé, au-dessus, du côté du rangement
DESSOUS = (1, -2, -1.2)  # côté protégé, par en dessous (l’intérieur du U)
DERRIERE = (1, 2, 1.2)  # côté du mur, au-dessus (avant la pose : le mur cacherait tout)
DESSUS = (1, -1, 2.5)  # côté protégé, de haut (la porte posée, mur derrière)

PORTE, VANTAIL, PLATINE, BOITIER, COUVERCLE = (
    "porte", "vantail", "platine", "boîtier", "couvercle")

TOUT = Fraction(1)
MOITIE = Fraction(1, 2)

# Les pièces de tôle pliées : leur débit est un flan, longueur × somme des ailes.
PLIEES = ("Capot", "Support du boîtier")


@dataclass(frozen=True)
class Etape:
    titre: str
    ensemble: str  # où elle se monte ; l’image en montre les pièces déjà posées
    consignes: tuple[str, ...]
    pieces: tuple[str, ...] = ()  # noms ou désignations des pièces qu’elle pose
    quincaillerie: tuple[tuple[str, Fraction], ...] = ()  # (désignation de la règle, part)
    reunit: tuple[str, ...] = ()  # ensembles montés à part, apportés ici
    montre: tuple[str, ...] = ()  # pièces déjà posées, mises en valeur
    vue: tuple[float, float, float] = DEVANT
    au_mur: bool = False  # pose l’ensemble sur le mur percé : les images le dessinent dès lors


def _q(designation: str, part: Fraction = TOUT) -> tuple[str, Fraction]:
    return designation, part


ETAPES: list[Etape] = [
    Etape("Coller les patins dans le U", PORTE, (
        "Poser le U du haut à l’envers, ouverture vers le haut.",
        "Coller un patin PEHD contre chaque aile, sur toute la longueur, au mastic-colle ; "
        "laisser sécher selon la cartouche.",
        "Le vantail doit glisser entre les deux patins sans forcer : vérifier avec une chute de tôle.",
    ), pieces=("U du haut", "Patin PEHD"),
        quincaillerie=(_q("Patins PEHD collés dans le U (un cordon par patin)"),), vue=DESSOUS),
    Etape("Équiper le vantail", VANTAIL, (
        "Dégraisser le chant haut du vantail ; y coller la crémaillère à l’époxy, dents vers le "
        "haut, bout à bout avec le vantail. La tenir aux serre-joints le temps de la prise.",
        "Coller le boudin EPDM sur le bord de fermeture, au mastic-colle.",
        "Coller l’aimant sur la face protégée du vantail, à son bord arrière, à l’époxy "
        "(position sur la planche 2/4).",
    ), pieces=("Vantail", "Crémaillère", "Boudin EPDM", "Aimant"),
        quincaillerie=(_q("Crémaillère collée sur le chant haut du vantail"),
                       _q("Boudin EPDM collé sur le bord de fermeture"),
                       _q("Aimant collé sur le vantail"))),
    Etape("Assembler le guidage sur le montant côté fermeture", PORTE, (
        "Couper les équerres dans la cornière 30 × 30 × 3 (voir le débit).",
        "Riveter une équerre au bout du U et de chaque cornière de la fente basse, puis chaque "
        "équerre sur le montant côté fermeture : le U en haut, les cornières en bas, ailes debout "
        "face à face, à 2 mm du vantail de chaque côté.",
        "Percer les trous des rivets à Ø 4,9 en place, à travers l’équerre.",
    ), pieces=("Montant 1", "Cornière de la fente basse"),
        quincaillerie=(_q("Équerres du U et des cornières sur les montants "
                          "(30 mm de cornière à chaque bout)", MOITIE),
                       _q("Rivets des équerres du U et des cornières (4 par équerre)", MOITIE))),
    Etape("Glisser le vantail et fermer le cadre", PORTE, (
        "Glisser le vantail équipé par le bout ouvert du guidage : en haut entre les patins, en bas "
        "dans la fente, crémaillère vers le haut, boudin du côté fermeture.",
        "Riveter le montant côté rangement comme le premier.",
        "Faire courir le vantail à la main d’un bout à l’autre : il ne doit ni frotter ni coincer.",
    ), pieces=("Montant 2",), reunit=(VANTAIL,),
        quincaillerie=(_q("Équerres du U et des cornières sur les montants "
                          "(30 mm de cornière à chaque bout)", MOITIE),
                       _q("Rivets des équerres du U et des cornières (4 par équerre)", MOITIE))),
    Etape("Poser le couvre-joint", PORTE, (
        "Poser le couvre-joint sur le dessus du U, contre le côté du mur, d’un montant à l’autre.",
        "Le riveter sur le U tous les 200 mm.",
    ), pieces=("Couvre-joint",),
        quincaillerie=(_q("Rivets du couvre-joint sur le U (tous les 200 mm)"),)),
    Etape("Poser les capteurs", PORTE, (
        "Visser un capteur reed sous le U, contre son aile côté protégé, en face de l’aimant à "
        "chaque bout de course : vantail fermé, puis vantail ouvert.",
        "Percer à Ø 3,5 à travers l’aile ; écrous frein côté U. Laisser les câbles libres "
        "jusqu’au câblage du boîtier.",
    ), pieces=("Capteur reed",),
        quincaillerie=(_q("Capteurs reed vissés sous le U (2 vis M3 par capteur)"),
                       _q("Écrous des vis des capteurs (2 par capteur)")), vue=DESSOUS),
    Etape("Fermer la zone de rangement", PORTE, (
        "Riveter une équerre en haut et en bas de la cloison arrière.",
        "Poser la cloison derrière le vantail, côté mur, à 2 mm du dos du vantail et au-delà de "
        "son boudin quand il est rangé ; la riveter sous le U et sur la cornière côté mur.",
        "Vérifier à la main que le vantail passe sans toucher la cloison.",
    ), pieces=("Cloison arrière",),
        quincaillerie=(_q("Équerres de la cloison arrière, en haut et en bas "
                          "(30 mm de cornière chacune)"),
                       _q("Rivets des équerres de la cloison arrière (4 par équerre)")),
        vue=DERRIERE),
    Etape("Poser le support du boîtier", PORTE, (
        "Poser l’aile basse du support sur le dessus du U, au-dessus du passage, aile haute côté "
        "protégé (position sur la planche 3/4).",
        "La riveter sur le U (4 rivets).",
    ), pieces=("Support du boîtier",),
        quincaillerie=(_q("Support du boîtier riveté sur le U (4 rivets)"),)),
    Etape("Fixer le cadre au mur", PORTE, (
        "Partir du mur percé : vérifier l’ouverture, {largeur} × {hauteur} mm d’équerre, et le "
        "mur plein autour (voir « Avant le montage »).",
        "Présenter le cadre contre le mur, côté protégé vers soi, le passage en face de "
        "l’ouverture : le dessus des cornières de la fente basse au ras du bas de l’ouverture, le "
        "dessous du U au ras de son haut, la face intérieure du montant côté fermeture à "
        "{retrait} mm de son bord. Le mettre de niveau.",
        "Pointer les trous des montants sur le mur (ou les tracer depuis le coin bas de "
        "l’ouverture, cotes sur le dessin du mur), percer à Ø 10 et poser les chevilles.",
        "Visser un tire-fond avec sa rondelle dans chaque trou, sans déformer les montants.",
    ), montre=("Montant",), au_mur=True,
        quincaillerie=(_q("Fixation au mur : un tire-fond par trou des montants"),
                       _q("Fixation au mur : une rondelle par tire-fond"),
                       _q("Fixation au mur : une cheville par tire-fond (mur en maçonnerie)"))),
    Etape("Préparer la boîte", BOITIER, (
        "Percer la boîte et son couvercle selon la planche 4/4 (foret étagé), ébavurer.",
        "Visser les deux presse-étoupes dessous ; enfoncer le joint à lèvre dans le passage de "
        "l’arbre, au fond.",
    ), pieces=("Boîte étanche", "Presse-étoupe", "Joint à lèvre")),
    Etape("Monter le moteur sur la platine", PLATINE, (
        "Percer la platine (passage de l’arbre, vis du moteur, des entretoises et du contact) en "
        "la présentant dans la boîte.",
        "Visser le motoréducteur sur la platine, sortie du réducteur vers l’arrière.",
        "Emmancher l’arbre dans l’accouplement et l’accouplement sur la sortie du réducteur ; "
        "serrer les vis de pression.",
    ), pieces=("Platine moteur", "Moteur", "Arbre"),
        quincaillerie=(_q("Moteur vissé sur la platine (4 vis M3)"),
                       _q("Accouplement de l’arbre sur la sortie du réducteur"))),
    Etape("Monter la carte et le contact « débrayée »", PLATINE, (
        "Souder les modules sur la carte à pastilles et la câbler selon le schéma électronique.",
        "Visser la carte sur ses quatre entretoises, au-dessus du moteur.",
        "Visser le contact « débrayée » à côté du réducteur, sous le levier.",
    ), pieces=("Carte à pastilles", "Contact débrayée"),
        quincaillerie=(_q("Entretoises de la carte sur la platine (4)"),
                       _q("Vis des entretoises de la carte (2 par entretoise)"),
                       _q("Contact « débrayée » vissé sur la platine (2 vis M2)"),
                       _q("Écrous du contact « débrayée » (2)"))),
    Etape("Poser la platine dans la boîte", BOITIER, (
        "Glisser l’arbre dans le joint à lèvre et poser la platine équipée au fond de la boîte.",
        "La visser dans les plots de la boîte (4 vis).",
    ), reunit=(PLATINE,),
        quincaillerie=(_q("Platine vissée dans les plots de la boîte (4 vis)"),)),
    Etape("Fixer le boîtier sur son support", PORTE, (
        "Engager l’arbre dans la lumière du U et adosser le fond de la boîte à l’aile haute du "
        "support.",
        "Visser la boîte sur le support par les trous du fond : un cordon de mastic autour de "
        "chaque vis, côté intérieur, une rondelle de chaque côté, écrou frein.",
    ), reunit=(BOITIER,),
        quincaillerie=(_q("Boîte vissée sur le support par les trous du fond (4 vis M4)"),
                       _q("Écrous des vis du support (4)"),
                       _q("Rondelles des vis du support (2 par vis)"),
                       _q("Étanchéité des vis du support dans le fond de la boîte"))),
    Etape("Monter le pignon", PORTE, (
        "Enfiler le pignon sur l’arbre dans la lumière du U, centré sur la crémaillère.",
        "Serrer sa vis de pression ; régler l’engrènement (voir « Réglages au premier essai »).",
    ), pieces=("Pignon",), vue=DESSUS),
    Etape("Poser le capot", PORTE, (
        "Plier le capot (voir « Avant le montage »).",
        "Le poser sur la zone de rangement, l’arbre dans sa lumière ; le visser sur le "
        "couvre-joint tous les 150 mm et sur le montant côté rangement (2 vis).",
    ), pieces=("Capot",),
        quincaillerie=(_q("Vis du capot sur le couvre-joint (tous les 150 mm) et sur le montant (2)"),)),
    Etape("Équiper le couvercle", COUVERCLE, (
        "Monter le bouton local et la LED tricolore dans leurs trous du couvercle.",
        "Monter le levier de débrayage sur son axe, ressort en place.",
    ), pieces=("Couvercle", "Bouton local", "LED tricolore", "Levier de débrayage")),
    Etape("Câbler et fermer le boîtier", PORTE, (
        "Passer le câble du bus et les câbles des capteurs par leurs presse-étoupes ; les "
        "brancher selon le schéma électronique (bornier, capteurs).",
        "Brancher le bouton, la LED ; régler l’adresse Modbus (voir « Réglages au premier essai »).",
        "Fermer le couvercle : le levier doit appuyer sur l’ensemble moteur.",
    ), reunit=(COUVERCLE,)),
]


@dataclass(frozen=True)
class Posee:
    """Une étape posée sur un modèle : ses pièces et sa scène."""

    numero: int
    etape: Etape
    nouvelles: tuple[Piece, ...]  # les pièces qu’elle pose
    en_valeur: tuple[Piece, ...]  # nouvelles, réunies et montrées
    deja_posees: tuple[Piece, ...]  # le reste de la scène, en gris
    vue: tuple[float, float, float]
    mur: Ouverture | None = None  # le mur percé derrière l’ensemble, une fois posé

    @property
    def titre(self) -> str:
        return self.etape.titre


def _designe(piece: Piece, cles) -> bool:
    return piece.nom in cles or piece.designation in cles


def poser(modele: Modele, etapes: list[Etape] | None = None) -> list[Posee]:
    """Les étapes sur le modèle, dans l’ordre ; refuse une pièce posée deux
    fois, une désignation qui ne pose rien et une pièce jamais posée."""
    etapes = ETAPES if etapes is None else etapes
    restantes = list(modele.pieces)
    ensembles: dict[str, list[Piece]] = {}
    au_mur: set[str] = set()
    mur = None
    gauche = modele.parametres.cote_rangement == "gauche"
    posees = []
    for numero, etape in enumerate(etapes, 1):
        nouvelles = []
        for cle in etape.pieces:
            trouvees = [p for p in restantes if _designe(p, (cle,))]
            if not trouvees:
                raise ValueError(f"étape {numero} « {etape.titre} » : aucune pièce {cle!r} à poser")
            nouvelles += trouvees
            restantes = [p for p in restantes if not _designe(p, (cle,))]
        reunies = [p for e in etape.reunit for p in ensembles.pop(e)]
        scene = ensembles.setdefault(etape.ensemble, [])
        montrees = [p for p in scene if _designe(p, etape.montre)]
        deja = [p for p in scene if not _designe(p, etape.montre)]
        if etape.au_mur:
            au_mur.add(etape.ensemble)
            mur = ouverture(modele)
        x, y, z = etape.vue
        posees.append(Posee(numero, etape, tuple(nouvelles),
                            tuple(nouvelles + reunies + montrees), tuple(deja),
                            (-x if gauche else x, y, z),
                            mur if etape.ensemble in au_mur else None))
        scene += reunies + nouvelles
    if restantes:
        raise ValueError(f"pièces posées par aucune étape : {[p.nom for p in restantes]}")
    return posees


# --- Le mur percé --------------------------------------------------------------

EPAISSEUR_MUR = 60  # mm, pour le dessin seulement : la notice ne dépend pas du mur
MUR_AUTOUR = 60  # mm de mur dessinés au-delà du mur plein


@dataclass(frozen=True)
class Ouverture:
    """L’ouverture à préparer dans le mur, dans le repère du modèle (son coin
    bas à gauche, vu du côté protégé, en x = 0, z = 0) : le passage. Le mur
    reste plein autour, de quoi porter tout ce qui s’appuie contre lui (le
    cadre, le couvre-joint, la cloison arrière)."""

    largeur: int
    hauteur: int
    gauche: int  # mur plein, de chaque côté de l’ouverture (mm)
    droite: int
    dessous: int
    dessus: int
    retrait_montant: int  # du bord de l’ouverture à la face intérieure du montant côté fermeture
    trous: tuple[tuple[float, float], ...]  # (x, z) des trous de fixation


def ouverture(modele: Modele) -> Ouverture:
    p = modele.parametres
    au_mur = [x.forme.BoundBox for x in modele.pieces
              if x.forme.BoundBox.YMax >= MONTANT_Y - 0.01]
    montants = [x.forme.BoundBox for x in modele.pieces if x.designation == "Montant"]
    retrait = min(max(-b.XMax, b.XMin - p.largeur) for b in montants)
    return Ouverture(
        largeur=p.largeur, hauteur=p.hauteur,
        gauche=math.ceil(-min(b.XMin for b in au_mur) - 0.001),
        droite=math.ceil(max(b.XMax for b in au_mur) - p.largeur - 0.001),
        dessous=math.ceil(-min(b.ZMin for b in au_mur) - 0.001),
        dessus=math.ceil(max(b.ZMax for b in au_mur) - p.hauteur - 0.001),
        retrait_montant=round(retrait),
        trous=tuple((t.x_mm, t.z_mm) for t in modele.trous_fixation))


def forme_mur(o: Ouverture) -> Part.Shape:
    """Le mur percé, derrière le cadre : son ouverture, le mur plein autour et
    MUR_AUTOUR de plus."""
    y0, y1 = MONTANT_Y, MONTANT_Y + EPAISSEUR_MUR
    plein = boite(-o.gauche - MUR_AUTOUR, o.largeur + o.droite + MUR_AUTOUR, y0, y1,
                  -o.dessous - MUR_AUTOUR, o.hauteur + o.dessus + MUR_AUTOUR)
    return plein.cut(boite(0, o.largeur, y0 - 1, y1 + 1, 0, o.hauteur))


def bord_ouverture(o: Ouverture) -> list[Part.Edge]:
    """Le bord de l’ouverture sur la face du mur, que le vantail fermé cache :
    l’image le trace en tirets."""
    coins = [(0, 0), (o.largeur, 0), (o.largeur, o.hauteur), (0, o.hauteur), (0, 0)]
    return [Part.LineSegment(FreeCAD.Vector(x0, MONTANT_Y, z0),
                             FreeCAD.Vector(x1, MONTANT_Y, z1)).toShape()
            for (x0, z0), (x1, z1) in zip(coins, coins[1:])]


def nom_image_mur(prereglage: str) -> str:
    """« 350 × 450 » → « notice-350x450-mur.svg »."""
    return f"notice-{prereglage.replace(' × ', 'x')}-mur.svg"


# --- Image -------------------------------------------------------------------

LARGEUR_IMAGE, HAUTEUR_IMAGE, MARGE_IMAGE = 800, 560, 20
GRIS, COULEUR, MUR = "#8a9099", "#d9480f", "#a0785a"
TOLERANCE = 0.2  # mm du modèle : un trait vu est sur un trait de l’étape
CASE = 5.0  # mm : la grille qui range les segments de l’étape


def _segments(traits):
    for trait in traits:
        yield from zip(trait, trait[1:])


def _distance(p, a, b) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    longueur2 = dx * dx + dy * dy
    t = 0.0 if longueur2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / longueur2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


class _Grille:
    """Les segments de l’étape, rangés par case, pour trouver vite si un point
    tombe sur l’un d’eux."""

    def __init__(self, traits):
        self.cases: dict[tuple[int, int], list] = {}
        for a, b in _segments(traits):
            for i in range(math.floor((min(a[0], b[0]) - TOLERANCE) / CASE),
                           math.floor((max(a[0], b[0]) + TOLERANCE) / CASE) + 1):
                for j in range(math.floor((min(a[1], b[1]) - TOLERANCE) / CASE),
                               math.floor((max(a[1], b[1]) + TOLERANCE) / CASE) + 1):
                    self.cases.setdefault((i, j), []).append((a, b))

    def contient(self, p) -> bool:
        case = (math.floor(p[0] / CASE), math.floor(p[1] / CASE))
        return any(_distance(p, a, b) <= TOLERANCE for a, b in self.cases.get(case, ()))


def _temoins(trait: Polyligne) -> list[tuple[float, float]]:
    """Les deux bouts d’un trait et les milieux de son premier, de son dernier
    et de son segment du milieu : un trait est à l’étape si tous tombent sur
    elle (un seul point prendrait une longue arête qui croise une pièce de
    l’étape)."""
    sortie = [trait[0], trait[-1]]
    for i in sorted({0, (len(trait) - 2) // 2, len(trait) - 2}):
        (ax, ay), (bx, by) = trait[i], trait[i + 1]
        sortie.append(((ax + bx) / 2, (ay + by) / 2))
    return sortie


def _n(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}"


def _chemin(traits, place) -> str:
    morceaux = []
    for trait in traits:
        points = [place(*p) for p in trait]
        morceaux.append("M" + " L".join(f"{_n(x)} {_n(y)}" for x, y in points))
    return "".join(morceaux)


def _cadrage(boite_uv):
    """La mise à l’échelle qui centre la boîte (u0, v0, u1, v1) dans l’image."""
    u0, v0, u1, v1 = boite_uv
    echelle = min((LARGEUR_IMAGE - 2 * MARGE_IMAGE) / max(u1 - u0, 1),
                  (HAUTEUR_IMAGE - 2 * MARGE_IMAGE) / max(v1 - v0, 1))
    dx = (LARGEUR_IMAGE - (u1 - u0) * echelle) / 2
    dy = (HAUTEUR_IMAGE - (v1 - v0) * echelle) / 2

    def place(u, v):
        return dx + (u - u0) * echelle, dy + (v1 - v) * echelle

    return place, echelle


def _entete(titre: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {LARGEUR_IMAGE} {HAUTEUR_IMAGE}" '
        f'width="{LARGEUR_IMAGE}" height="{HAUTEUR_IMAGE}">',
        f"<title>{titre}</title>",
        f'<rect width="{LARGEUR_IMAGE}" height="{HAUTEUR_IMAGE}" fill="#ffffff"/>',
    ]


def image(posee: Posee) -> str:
    """L’image d’une étape en SVG : les pièces déjà posées en gris, celles de
    l’étape en couleur, le mur percé (une fois l’ensemble posé) en trait fin,
    lignes cachées retirées."""
    murs = [forme_mur(posee.mur)] if posee.mur is not None else []
    bord = projeter([], posee.vue, bord_ouverture(posee.mur)).coupes if murs else ()
    scene = projeter(formes(posee.deja_posees + posee.en_valeur) + murs, posee.vue)
    etape = projeter(formes(posee.en_valeur), posee.vue)
    grille = _Grille(etape.traits)
    a_l_etape = [all(grille.contient(p) for p in _temoins(t)) for t in scene.traits]
    en_valeur = [t for t, oui in zip(scene.traits, a_l_etape) if oui]
    reste = [t for t, oui in zip(scene.traits, a_l_etape) if not oui]
    mur = []
    if murs:
        grille_mur = _Grille(projeter(murs, posee.vue).traits)
        au_mur = [all(grille_mur.contient(p) for p in _temoins(t)) for t in reste]
        mur = [t for t, oui in zip(reste, au_mur) if oui]
        reste = [t for t, oui in zip(reste, au_mur) if not oui]
    place, _ = _cadrage(scene.boite())

    lignes = _entete(f"Étape {posee.numero} : {posee.titre}")
    lignes.append('<g fill="none" stroke-linecap="round" stroke-linejoin="round">')
    if bord:
        lignes.append(f'<path class="ouverture" stroke="{MUR}" stroke-width="1" '
                      f'stroke-dasharray="6 4" d="{_chemin(bord, place)}"/>')
    if mur:
        lignes.append(f'<path class="mur" stroke="{MUR}" stroke-width="0.8" '
                      f'd="{_chemin(mur, place)}"/>')
    if reste:
        lignes.append(f'<path class="posee" stroke="{GRIS}" stroke-width="0.8" '
                      f'd="{_chemin(reste, place)}"/>')
    if en_valeur:
        lignes.append(f'<path class="etape" stroke="{COULEUR}" stroke-width="1.6" '
                      f'd="{_chemin(en_valeur, place)}"/>')
    lignes += ["</g>", "</svg>", ""]
    return "\n".join(lignes)


COTE_TEXTE = 14  # px


def _cote(lignes, a, b, texte, decale):
    """Une cote entre deux points de l’image (déjà placés) : trait, flèches
    en butée, texte au milieu, décalé de `decale` (px) perpendiculairement."""
    (ax, ay), (bx, by) = a, b
    lignes.append(f'<path class="cote" d="M{_n(ax)} {_n(ay)} L{_n(bx)} {_n(by)}" '
                  f'marker-start="url(#fleche)" marker-end="url(#fleche)"/>')
    mx, my = (ax + bx) / 2 + decale[0], (ay + by) / 2 + decale[1]
    lignes.append(f'<text x="{_n(mx)}" y="{_n(my)}">{texte}</text>')


def image_mur(prereglage: str, o: Ouverture) -> str:
    """Le mur percé vu du côté protégé, en SVG : l’ouverture et ses cotes, le
    mur plein à garder autour et les trous de fixation, cotés en mm."""
    x0, x1 = -o.gauche - MUR_AUTOUR, o.largeur + o.droite + MUR_AUTOUR
    z0, z1 = -o.dessous - MUR_AUTOUR, o.hauteur + o.dessus + MUR_AUTOUR
    place, echelle = _cadrage((x0, z0, x1, z1))

    def rect(classe, u0, v0, u1, v1, extra=""):
        (a, b), (c, d) = place(u0, v1), place(u1, v0)
        return (f'<rect class="{classe}" x="{_n(a)}" y="{_n(b)}" width="{_n(c - a)}" '
                f'height="{_n(d - b)}"{extra}/>')

    lignes = _entete(f"Ouverture du mur : {prereglage}, vue du côté protégé")
    lignes += [
        '<defs><marker id="fleche" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" '
        'markerHeight="6" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" '
        f'fill="{COULEUR}"/></marker></defs>',
        f'<g stroke-linejoin="round" font-family="sans-serif" font-size="{COTE_TEXTE}" '
        'text-anchor="middle" dominant-baseline="middle">',
        rect("mur", x0, z0, x1, z1, f' fill="#f1ebe4" stroke="{MUR}" stroke-width="0.8"'),
        rect("plein", -o.gauche, -o.dessous, o.largeur + o.droite, o.hauteur + o.dessus,
             f' fill="none" stroke="{GRIS}" stroke-width="0.8" stroke-dasharray="6 4"'),
        rect("ouverture", 0, 0, o.largeur, o.hauteur,
             f' fill="#ffffff" stroke="{COULEUR}" stroke-width="1.6"'),
    ]
    rayon = max(2.0, 5 * echelle)  # le trou de la cheville, Ø 10
    for x, z in o.trous:
        u, v = place(x, z)
        lignes.append(f'<circle class="trou" cx="{_n(u)}" cy="{_n(v)}" r="{_n(rayon)}" '
                      f'fill="none" stroke="{GRIS}" stroke-width="1"/>')
    lignes.append(f'<g class="cotes" stroke="{COULEUR}" stroke-width="1" fill="{COULEUR}">')
    milieu_x = o.largeur / 2
    _cote(lignes, place(0, o.hauteur * 0.3), place(o.largeur, o.hauteur * 0.3), o.largeur,
          (0, -COTE_TEXTE))
    _cote(lignes, place(o.largeur * 0.25, 0), place(o.largeur * 0.25, o.hauteur), o.hauteur,
          (COTE_TEXTE * 1.8, 0))
    haut = o.hauteur * 0.8
    _cote(lignes, place(-o.gauche, haut), place(0, haut), o.gauche, (0, -COTE_TEXTE))
    _cote(lignes, place(o.largeur, haut), place(o.largeur + o.droite, haut), o.droite,
          (0, -COTE_TEXTE))
    _cote(lignes, place(milieu_x, -o.dessous), place(milieu_x, 0), o.dessous,
          (COTE_TEXTE * 1.8, 0))
    _cote(lignes, place(milieu_x, o.hauteur), place(milieu_x, o.hauteur + o.dessus), o.dessus,
          (COTE_TEXTE * 1.8, 0))
    lignes += ["</g>", "</g>", "</svg>", ""]
    return "\n".join(lignes)


def nom_image(prereglage: str, numero: int) -> str:
    """(« 350 × 450 », 3) → « notice-350x450-03.svg »."""
    return f"notice-{prereglage.replace(' × ', 'x')}-{numero:02d}.svg"


# --- Notice ------------------------------------------------------------------


def _nombre(x: float) -> float | int:
    x = round(x, 3)
    return int(x) if float(x).is_integer() else x


def _regle(designation: str) -> RegleQuincaillerie:
    for regle in REGLES_QUINCAILLERIE:
        if regle.designation == designation:
            return regle
    raise KeyError(f"aucune règle de quincaillerie {designation!r} (porte/chiffrage.py)")


def _articles(chiffrage: Chiffrage) -> dict[str, str]:
    return {l.reference: l.article.article for l in chiffrage.lignes if l.article is not None}


def _pieces(posee: Posee, chiffrage: Chiffrage) -> list[dict]:
    """Les pièces que pose l’étape, identiques réunies, avec leurs références
    dans la liste d’achat (ou la pièce avec laquelle elles sont vendues)."""
    sortie: dict[tuple[str, str], dict] = {}
    for p in posee.nouvelles:
        cle = (p.designation, p.section)
        if cle in sortie:
            sortie[cle]["quantite"] += 1
            continue
        entree = {"designation": p.designation, "section": p.section, "quantite": 1}
        if p.designation in FOURNIES_AVEC:
            entree["fournie_avec"] = FOURNIES_AVEC[p.designation]
        else:
            entree["references"] = list(dict.fromkeys(
                l.reference for l in chiffrage.lignes
                if l.categorie == PIECES and l.designation == p.designation
                and l.section == p.section and l.reference))
        sortie[cle] = entree
    return list(sortie.values())


def _reprend(posee: Posee, posees: list[Posee]) -> list[int]:
    """Les étapes dont l’étape apporte les pièces (un ensemble monté à part)."""
    noms = {p.nom for p in posee.en_valeur} - {p.nom for p in posee.nouvelles}
    return [x.numero for x in posees if x.numero < posee.numero
            and x.etape.ensemble != posee.etape.ensemble
            and any(p.nom in noms for p in x.nouvelles)]


def _quincaillerie(posee: Posee, modele: Modele, articles: dict[str, str]) -> list[dict]:
    sortie = []
    for designation, part in posee.etape.quincaillerie:
        regle = _regle(designation)
        besoin = Fraction(regle.compte(modele.pieces)).limit_denominator(1000) * part
        if regle.mesure == "u":
            if besoin.denominator != 1:
                raise ValueError(f"étape {posee.numero} : {designation!r} × {part} = {besoin}, "
                                 "pas un nombre entier de pièces")
            quantite = int(besoin)
        else:
            quantite = _nombre(float(besoin))
        sortie.append({"designation": designation, "reference": regle.reference,
                       "article": articles.get(regle.reference, ""),
                       "quantite": quantite, "mesure": regle.mesure})
    return sortie


def _dimensions(piece: Piece, mesure: str) -> list[int]:
    b = piece.locale.BoundBox
    if mesure == "m":
        return [piece.longueur_mm]
    if piece.designation in PLIEES:
        return [round(b.XLength), round(b.ZLength) + round(b.YLength)]
    return sorted((round(b.XLength), round(b.YLength), round(b.ZLength)), reverse=True)[:2]


def _debit(modele: Modele, chiffrage: Chiffrage) -> list[dict]:
    """Ce qu’il faut couper avant de monter : profilés et tôles, puis les
    équerres coupées dans la cornière."""
    sortie = []
    for l in chiffrage.lignes:
        if l.categorie != PIECES or l.mesure not in ("m", "m²"):
            continue
        piece = next(p for p in modele.pieces if p.designation == l.designation
                     and p.section == l.section and p.longueur_mm == l.longueur_mm)
        sortie.append({"designation": l.designation, "section": l.section,
                       "materiau": l.materiau, "quantite": l.quantite,
                       "longueur_mm": l.longueur_mm,
                       "dimensions_mm": _dimensions(piece, l.mesure),
                       "reference": l.reference})
    equerres = [r for r in REGLES_QUINCAILLERIE if r.designation.startswith("Équerres")]
    nombre = round(sum(r.compte(modele.pieces) for r in equerres) / EQUERRE_M)
    if nombre:
        section = "Cornière 30×30×3"
        sortie.append({"designation": "Équerre", "section": section,
                       "materiau": next(l.materiau for l in chiffrage.lignes
                                        if l.reference == equerres[0].reference and l.materiau),
                       "quantite": nombre, "longueur_mm": round(EQUERRE_M * 1000),
                       "dimensions_mm": [round(EQUERRE_M * 1000)],
                       "reference": equerres[0].reference})
    return sortie


def _pliages(modele: Modele) -> list[dict]:
    sortie = []
    for designation in PLIEES:
        piece = next(p for p in modele.pieces if p.designation == designation)
        b = piece.locale.BoundBox
        sortie.append({"piece": designation, "section": piece.section,
                       "longueur_mm": round(b.XLength),
                       "ailes_mm": [round(b.ZLength), round(b.YLength)], "angle_deg": 90})
    return sortie


def _reglages(modele: Modele, modules: dict) -> dict:
    capteur = modele.piece("Capteur reed fermée 1").forme.BoundBox
    aimant = modele.piece("Aimant 1").forme.BoundBox
    interrupteurs = sum(1 for b in modules["broches_esp32"] if (b["signal"] or "").startswith("ADRESSE_"))
    return {
        "engrenement": {"module": int(MODULE), "dents_pignon": DENTS_PIGNON,
                        "marge_mm": MARGE_ENGRENEMENT},
        "debrayage_mm": DEBATTEMENT_DEBRAYAGE,
        "capteurs": {"portee_mm": PORTEE_REED, "ecart_mm": _nombre(aimant.YMin - capteur.YMax)},
        "adresse_modbus": {"interrupteurs": interrupteurs, "premiere": 1,
                           "derniere": 2 ** interrupteurs},
    }


def notice(prereglage: str, modele: Modele, chiffrage: Chiffrage, modules: dict | None = None,
           posees: list[Posee] | None = None) -> dict:
    """La notice d’un préréglage, porte fermée : avant le montage, les étapes
    (une image chacune, nommée par nom_image) et les réglages du premier essai."""
    if modules is None:
        from porte.fiche import lire_modules
        modules = lire_modules()
    posees = poser(modele) if posees is None else posees
    articles = _articles(chiffrage)
    p = modele.parametres
    trous = modele.trous_fixation
    o = ouverture(modele)
    cotes = {"largeur": o.largeur, "hauteur": o.hauteur, "retrait": o.retrait_montant}
    return {
        "format": FORMAT,
        "prereglage": prereglage,
        "passage_mm": {"largeur": p.largeur, "hauteur": p.hauteur},
        "cote_rangement": p.cote_rangement,
        "avant_le_montage": {
            "ouverture": {
                "image": nom_image_mur(prereglage),
                "largeur_mm": o.largeur, "hauteur_mm": o.hauteur,
                "mur_plein_mm": {"gauche": o.gauche, "droite": o.droite,
                                 "dessous": o.dessous, "dessus": o.dessus},
                "retrait_montant_mm": o.retrait_montant,
                "trous_fixation": [{"x_mm": _nombre(x), "z_mm": _nombre(z)} for x, z in o.trous],
            },
            "debit": _debit(modele, chiffrage),
            "trous_fixation": {"nombre": len(trous), "diametre_mm": _nombre(trous[0].diametre_mm)},
            "percages_boitier": [{"nom": x.nom, "face": x.face, "diametre_mm": _nombre(x.diametre_mm)}
                                 for x in modele.percages_boitier],
            "pliages": _pliages(modele),
        },
        "etapes": [{
            "numero": x.numero,
            "titre": x.titre,
            "image": nom_image(prereglage, x.numero),
            "consignes": [c.format(**cotes) for c in x.etape.consignes],
            "pieces": _pieces(x, chiffrage),
            "reprend": _reprend(x, posees),
            "quincaillerie": _quincaillerie(x, modele, articles),
        } for x in posees],
        "reglages": _reglages(modele, modules),
    }


def json_notice(contenu: dict) -> str:
    return json.dumps(contenu, ensure_ascii=False, indent=2) + "\n"
