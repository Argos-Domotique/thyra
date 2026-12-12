"""Les cotes de pose de la notice : où se pose chaque pièce et chaque fixation
d’une sous-étape, mesuré depuis un bord ou un repère visible (bord, bout, haut,
bas, milieu d’une pièce déjà posée, ou le bord de l’ouverture du mur), même là
où la précision importe peu.

Tout vient du modèle :

- une pièce posée se cote contre la pièce qui la porte (APPUIS de
  porte/notice.py, ou Modele.appuis pour les équerres), axe par axe, sauf
  l’axe selon lequel elle s’appuie contre elle : la distance la plus courte
  entre un bord de l’une et un bord de l’autre, avec son sens (« 12 mm à
  droite du bord gauche du U », « au ras du haut du U »), ou son milieu pour
  une petite pièce (MILIEU) ; la première pièce d’un ensemble se cote par ses
  dimensions ;
- une fixation se cote sur la première pièce qu’elle assemble (celle où l’on
  trace et perce, porte/fixations.py), dans le plan de la face où elle entre :
  la position de chacune depuis le bord le plus proche, ou la première, le
  pas et la dernière quand elles sont plus de trois à pas régulier ;
- un cordon de colle ou de mastic se cote par sa longueur, le long de la pièce
  collée ;
- quelques cotes viennent d’ailleurs que d’une pièce : l’ouverture du mur, les
  perçages de la boîte (planche 4), le chemin du câble.

x se lit de gauche à droite vu du côté protégé (« bord gauche », « bord
droit »), y de l’avant (côté protégé) vers le mur, z de bas en haut. Les mêmes
lignes, mot pour mot, forment le tableau des positions de pose des plans A3
(porte/planches.py) : notice et plans concordent.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from porte.dessin import mm
from porte.piece import Emplacement, Piece, Point

PETIT = 28  # mm : selon un axe où elle est au plus aussi longue, une pièce de MILIEU se cote par son milieu
RAS = 0.05  # mm : deux bords plus proches que ça sont au ras l’un de l’autre
# Les petites pièces qu’on place par leur milieu (en face de l’aimant, dans un trou).
MILIEU = {"Aimant", "Capteur reed", "Patte du capteur", "Presse-étoupe", "Bouton local", "LED tricolore",
          "Joint à lèvre", "Pignon", "Arbre", "Accouplement", "Contact débrayée", "Axe du levier",
          "Presse-étoupe du levier"}
# Les axes selon lesquels une pièce s’appuie contre son appui sans que leurs
# boîtes se touchent (le patin contre l’aile du U, le couvercle sur la boîte) :
# pas de cote selon ceux-là.
CONTRE = {"Patin PEHD": (1,)}
# Les pièces enfilées sur l’axe du levier : seule compte leur place le long de
# lui, depuis son bout le plus proche.
ENFILEES = {"Bague d’arrêt", "Moyeu", "Manivelle"}
# Les pièces bien plus longues que leur contact avec leur appui : leurs lignes
# de cote se dessinent en haut de ce contact, pas au milieu de la pièce (celui
# d’un montant tombe sur un trou de fixation au mur), et hors de la loupe,
# qui reste serrée sur la visserie.
AU_CONTACT = {"Montant"}
# Les pièces dont la ligne de cote arrive au coin avant de leur pied, sur une
# arête qui se voit (leur milieu est derrière leur aile) ; une ligne d’attache
# suit le bord de l’appui d’où elle part, puis la rejoint.
AU_PIED = {"Support du boîtier"}


@dataclass(frozen=True)
class Cote:
    """Une ligne de cotes : ce qu’elle place, la phrase qui le place, les
    lignes de cote à dessiner (deux points du modèle chacune, du repère à
    l’objet) et où mettre son numéro sur l’image."""

    objet: str
    texte: str
    traits: tuple[tuple[Point, Point], ...] = ()
    ancre: Point | None = None
    valeurs: tuple[float, ...] = ()
    pieces: tuple[str, ...] = ()  # les pièces qu’elle place (noms)
    fixations: tuple[Point, ...] = ()  # les fixations qu’elle place (points)
    hors_loupe: bool = False  # toujours sur le dessin, son numéro au-dessus de sa ligne
    attaches: tuple[tuple[Point, Point], ...] = ()  # du bord coté au bout de sa ligne, s’il est à côté

    @property
    def ligne(self) -> str:
        return f"{self.objet} : {self.texte}"


# --- Les noms ------------------------------------------------------------------

NOMS = {
    "U du haut": "le U",
    "Patin PEHD": "le patin",
    "Vantail": "le vantail",
    "Crémaillère": "la crémaillère",
    "Boudin EPDM": "le boudin",
    "Aimant": "l’aimant",
    "Montant": "le montant",
    "Équerre": "l’équerre",
    "Cornière de la fente basse": "la cornière",
    "Couvre-joint": "le couvre-joint",
    "Capteur reed": "le capteur",
    "Patte du capteur": "la patte",
    "Cloison arrière": "la cloison",
    "Support du boîtier": "le support du boîtier",
    "Boîte étanche": "la boîte",
    "Couvercle": "le couvercle",
    "Presse-étoupe": "le presse-étoupe",
    "Joint à lèvre": "le joint à lèvre",
    "Mousse du joint": "la mousse du joint",
    "Platine moteur": "la platine",
    "Berceau du moteur": "le berceau",
    "Moteur": "le motoréducteur",
    "Accouplement": "l’accouplement",
    "Arbre": "l’arbre",
    "Carte principale": "la carte principale",
    "Carte de la réserve": "la carte de la réserve",
    "Chargeur": "le chargeur",
    "Contact débrayée": "le contact « débrayée »",
    "Pignon": "le pignon",
    "Capot": "le capot",
    "Bouton local": "le bouton",
    "LED tricolore": "la LED",
    "Levier de débrayage": "le levier",
    "Axe du levier": "l’axe du levier",
    "Ressort du levier": "le ressort",
    "Patte du ressort": "la patte du ressort",
    "Presse-étoupe du levier": "le presse-étoupe du levier",
    "Bague d’arrêt": "la bague d’arrêt",
    "Manivelle": "la manivelle",
    "Moyeu": "le moyeu",
}

# Les pièces de même désignation, distinguées par leur nom.
PRECISIONS = {
    "Montant 1": "le montant côté fermeture",
    "Montant 2": "le montant côté rangement",
    "Cornière de la fente basse 1": "la cornière avant",
    "Cornière de la fente basse 2": "la cornière arrière",
    "Équerre du U 1": "l’équerre du U côté fermeture",
    "Équerre du U 2": "l’équerre du U côté rangement",
    "Équerre de la cornière avant 1": "l’équerre de la cornière avant côté fermeture",
    "Équerre de la cornière avant 2": "l’équerre de la cornière avant côté rangement",
    "Équerre de la cornière arrière 1": "l’équerre de la cornière arrière côté fermeture",
    "Équerre de la cornière arrière 2": "l’équerre de la cornière arrière côté rangement",
    "Équerre de la cloison 1": "l’équerre du haut de la cloison",
    "Équerre de la cloison 2": "l’équerre du bas de la cloison",
    "Capteur reed fermée 1": "le capteur « fermée »",
    "Capteur reed ouverte 1": "le capteur « ouverte »",
    "Patte du capteur fermée 1": "la patte « fermée »",
    "Patte du capteur ouverte 1": "la patte « ouverte »",
    "Presse-étoupe câble 1": "le presse-étoupe du câble",
    "Presse-étoupe capteurs 1": "le presse-étoupe des capteurs",
    "Moyeu du levier 1": "le moyeu du levier",
    "Moyeu de la manivelle 1": "le moyeu de la manivelle",
    "Patin PEHD 1": "le patin avant",
    "Patin PEHD 2": "le patin arrière",
}


def nom(piece: Piece) -> str:
    """« le montant côté fermeture » : la pièce, avec son article."""
    if piece.nom in PRECISIONS:
        return PRECISIONS[piece.nom]
    if piece.designation not in NOMS:
        raise KeyError(f"aucun nom pour la pièce {piece.designation!r} (porte/cotes.py)")
    return NOMS[piece.designation]


def de(texte: str) -> str:
    """« le U » → « du U », « la cloison » → « de la cloison »."""
    for article, devient in (("le ", "du "), ("les ", "des "), ("la ", "de la "), ("l’", "de l’")):
        if texte.startswith(article):
            return devient + texte[len(article):]
    return "de " + texte


def capitale(texte: str) -> str:
    """« l’aimant » → « Aimant », « le U » → « U » : l’objet d’une ligne."""
    for article in ("le ", "la ", "les ", "l’"):
        if texte.startswith(article):
            texte = texte[len(article):]
            break
    return texte[:1].upper() + texte[1:]


BORDS = (("bord gauche", "bord droit"), ("bord avant", "bord côté mur"), ("bas", "haut"))


def du_bord(axe: int, maxi: bool, de_quoi: str) -> str:
    """« du bord gauche du U », « du haut du montant »."""
    return f"du {BORDS[axe][maxi]} {de_quoi}"


def le_bord(axe: int, maxi: bool, de_quoi: str) -> str:
    """« le bord gauche du U », « le haut du montant »."""
    return f"le {BORDS[axe][maxi]} {de_quoi}"


def relatif(d: float, axe: int, maxi: bool, de_quoi: str) -> str:
    """Où est un point à `d` mm (signé, selon l’axe) d’un bord : « au ras du
    bas du U », « 12 mm à droite du bord gauche du U », « 20 mm devant le bord
    avant du U », « 27 mm sous le haut du vantail »."""
    if abs(d) < RAS:
        return f"au ras {du_bord(axe, maxi, de_quoi)}"
    if axe == 0:
        return f"{mm(abs(d))} mm {'à droite' if d > 0 else 'à gauche'} {du_bord(axe, maxi, de_quoi)}"
    if axe == 1:
        return f"{mm(abs(d))} mm {'derrière' if d > 0 else 'devant'} {le_bord(axe, maxi, de_quoi)}"
    if d > 0:
        return f"{mm(d)} mm au-dessus {du_bord(axe, maxi, de_quoi)}"
    return f"{mm(-d)} mm sous {le_bord(axe, maxi, de_quoi)}"


def _distance(v: float) -> str:
    return "au ras" if v < RAS else f"à {mm(v)} mm"


def _liste(valeurs: list[str]) -> str:
    if len(valeurs) == 1:
        return valeurs[0]
    return ", ".join(valeurs[:-1]) + " et " + valeurs[-1]


def _bornes(b, axe: int) -> tuple[float, float]:
    return ((b.XMin, b.XMax), (b.YMin, b.YMax), (b.ZMin, b.ZMax))[axe]


def _avec(point, axe: int, valeur: float) -> Point:
    p = list(point)
    p[axe] = valeur
    return tuple(p)


def _centre(b) -> Point:
    return (b.Center.x, b.Center.y, b.Center.z)


def _haut_du_contact(bp, br) -> Point:
    """Le milieu de ce que deux boîtes ont en commun, à son bord haut."""
    milieux = [(max(p0, r0) + min(p1, r1)) / 2
               for (p0, p1), (r0, r1) in ((_bornes(bp, a), _bornes(br, a)) for a in range(2))]
    return (*milieux, min(bp.ZMax, br.ZMax))


# --- Les pièces ----------------------------------------------------------------

def position(piece: Piece, appui: Piece, butee: Piece | None = None) -> Cote:
    """Où se pose `piece` contre `appui`, axe par axe ; d’avant en arrière,
    contre le bord avant de `butee` si elle en a une (elle cache celui de
    l’appui)."""
    bp, br = piece.forme.BoundBox, appui.forme.BoundBox
    de_appui = de(nom(appui))
    au_contact = piece.designation in AU_CONTACT
    au_pied = piece.designation in AU_PIED
    enfilee = piece.designation in ENFILEES
    centre = _haut_du_contact(bp, br) if au_contact else _centre(bp)
    if au_pied:
        centre = (bp.Center.x, bp.YMin, bp.ZMin)
    parts, traits, valeurs, attaches = [], [], [], []
    for axe in range(3):
        p0, p1 = _bornes(bp, axe)
        r0, r1 = _bornes(br, axe)
        if abs(p0 - r1) < RAS or abs(p1 - r0) < RAS or axe in CONTRE.get(piece.designation, ()):
            continue  # posée contre l’appui selon cet axe
        if enfilee and axe != 1:
            continue
        if axe == 1 and butee is not None:
            if abs(p1 - butee.forme.BoundBox.YMin) >= RAS:
                raise ValueError(f"{piece.nom} ne touche pas {butee.nom}")
            parts.append(f"bord côté mur contre {le_bord(1, False, de(nom(butee)))}")
            valeurs.append(0.0)
            continue
        ecart, val, bord_r, maxi = min(
            (abs(p0 - r0), p0, r0, False), (abs(p1 - r1), p1, r1, True),
            (abs(p0 - r1), p0, r1, False), (abs(p1 - r0), p1, r0, True),
            key=lambda c: c[0])
        quoi = BORDS[axe][maxi]
        if ecart >= RAS and piece.designation in MILIEU and p1 - p0 <= PETIT:
            val = (p0 + p1) / 2
            bord_r = r1 if abs(val - r1) < abs(val - r0) else r0
            quoi = "milieu"
        d = val - bord_r
        parts.append(f"{quoi} {relatif(d, axe, bord_r == r1 and r1 != r0, de_appui)}")
        valeurs.append(round(abs(d), 1))
        if abs(d) >= RAS:
            traits.append((_avec(centre, axe, bord_r), _avec(centre, axe, val)))
            if au_pied:
                coin = _avec((0, br.YMin, br.ZMax), axe, bord_r)
                attaches += [(_avec(coin, 2, br.ZMin), coin), (coin, traits[-1][0])]
    texte = " ; ".join(parts) if parts else f"contre {nom(appui)}"
    return Cote(capitale(nom(piece)), texte, tuple(traits), centre, tuple(valeurs), (piece.nom,),
                hors_loupe=au_contact, attaches=tuple(attaches))


def dimensions(piece: Piece) -> Cote:
    """La première pièce d’un ensemble : ses dimensions."""
    b = piece.forme.BoundBox
    coin = (b.XMin, b.YMin, b.ZMin)
    traits = ((coin, (b.XMax, b.YMin, b.ZMin)), (coin, (b.XMin, b.YMin, b.ZMax)))
    texte = (f"{mm(b.XLength)} mm de gauche à droite, {mm(b.YLength)} mm d’avant en arrière, "
             f"{mm(b.ZLength)} mm de haut")
    return Cote(capitale(nom(piece)), texte, traits, _centre(b),
                tuple(round(x, 1) for x in (b.XLength, b.YLength, b.ZLength)), (piece.nom,))


# --- Les perçages de la boîte ---------------------------------------------------

def origine_percage(modele, percage) -> tuple[float, float, str, str]:
    """D’où se cote un perçage, sur la pièce que l’on perce : son x et sa
    hauteur (ou sa profondeur, dessous) d’origine, et leurs noms. Le couvercle
    déborde du corps : chacun a ses bords."""
    if percage.face == "couvercle":
        b = modele.piece("Couvercle 1").forme.BoundBox
        return b.XMin, b.ZMin, "du bord gauche du couvercle", "du bas du couvercle"
    b = modele.piece("Boîte étanche 1").forme.BoundBox
    if percage.face == "fond":
        return b.XMin, b.ZMin, "du bord gauche de la boîte", "du bas de la boîte"
    return b.XMin, b.YMin, "du bord gauche de la boîte", "de son bord ouvert, côté couvercle"


# --- Les fixations -------------------------------------------------------------

@dataclass(frozen=True)
class Gabarit:
    """D’où se cotent des fixations : un nom (« du montant »), une boîte, et
    si les cotes partent toujours du bas et de la gauche (l’ouverture)."""

    de_quoi: str
    boite: tuple[tuple[float, float], tuple[float, float], tuple[float, float]]
    depuis_le_coin: bool = False
    masculin: bool = False  # l’article coté : « le premier » (rivet, écrou) ou « la première » (vis)


def gabarit(piece: Piece) -> Gabarit:
    """Les fixations se cotent depuis les bords de la pièce où l’on perce,
    nommée court (« de l’équerre ») : la ligne la nomme déjà en entier."""
    b = piece.forme.BoundBox
    return Gabarit(de(NOMS[piece.designation]), tuple(_bornes(b, a) for a in range(3)))


def _serie(points: list[Point], axe: int, g: Gabarit) -> tuple[str, list, list[float]]:
    """Les positions de fixations le long d’un axe, depuis un bord : rend la
    phrase, les lignes de cote et les valeurs."""
    m0, m1 = g.boite[axe]
    valeurs = sorted({round(p[axe], 2) for p in points})
    premier = min(points, key=lambda p: p[axe])
    if g.depuis_le_coin or abs(valeurs[0] - m0) <= abs(valeurs[-1] - m1) + RAS:
        bord, maxi = m0, False
    else:
        bord, maxi = m1, True
        valeurs.reverse()
        premier = max(points, key=lambda p: p[axe])
    signes = [v - bord if not maxi else bord - v for v in valeurs]
    traits = [(_avec(premier, axe, bord), premier)] if abs(signes[0]) >= RAS else []
    de_bord = du_bord(axe, maxi, g.de_quoi)
    if any(s < -RAS for s in signes):  # hors du gabarit (les chevilles hors de l’ouverture)
        cotes = []
        for s in signes:
            if s < -RAS:
                dehors = ("à gauche", "devant", "au-dessous")[axe] if not maxi else (
                    "à droite", "derrière", "au-dessus")[axe]
                cotes.append(f"à {mm(-s)} mm {dehors} {de_bord}")
            else:
                cotes.append(f"à {mm(s)} mm {de_bord}")
        return _liste(cotes), traits, [round(abs(s), 1) for s in signes]
    distances = [abs(s) for s in signes]
    pas = [b - a for a, b in zip(distances, distances[1:])]
    if len(distances) > 3 and max(pas) - min(pas) < 0.15:
        dernier = abs((m1 if not maxi else m0) - valeurs[-1])
        second = next(p for p in points if abs(p[axe] - valeurs[1]) < 0.01)
        traits.append((premier, _avec(premier, axe, second[axe])))
        premiere, derniere = ("le premier", "le dernier") if g.masculin else ("la première", "la dernière")
        texte = (f"{premiere} à {mm(distances[0])} mm {de_bord}, puis tous les {mm(pas[0])} mm, "
                 f"{derniere} à {mm(dernier)} mm {du_bord(axe, not maxi, g.de_quoi)}")
        return texte, traits, [round(distances[0], 1), round(pas[0], 1), round(dernier, 1)]
    if len(distances) == 1 and abs(distances[0] - (m1 - m0) / 2) < RAS and not g.depuis_le_coin:
        return f"au milieu, à {mm(distances[0])} mm {de_bord}", traits, [round(distances[0], 1)]
    return (f"à {_liste([mm(d) for d in distances])} mm {de_bord}", traits,
            [round(d, 1) for d in distances])


MASCULINS = ("RIVET", "ECROU", "TIRE-FOND", "ACCOUPLEMENT", "RACCORD")


def fixations(groupe: list[Emplacement], reference: str, g: Gabarit, dans: str) -> Cote:
    """Les fixations d’un même article entrant par une même face : leur
    position dans le plan de cette face, depuis les bords de `g`."""
    g = replace(g, masculin=reference.startswith(MASCULINS))
    points = [e.point for e in groupe]
    sens = groupe[0].sens
    parts, traits, valeurs = [], [], []
    for axe in range(3):
        if abs(sens[axe]) > 0.5:
            continue
        texte, t, v = _serie(points, axe, g)
        parts.append(texte)
        traits += t
        valeurs += v
    return Cote(f"{len(groupe)} × {reference}", f"{dans}, " + " ; ".join(parts), tuple(traits),
                points[0], tuple(valeurs), fixations=tuple(points))


def cordon(article: str, collees: list[Piece], longueur_mm: float) -> Cote:
    """Un cordon de colle ou de mastic, le long de chaque pièce collée."""
    b = collees[0].forme.BoundBox
    axe = max(range(3), key=lambda a: _bornes(b, a)[1] - _bornes(b, a)[0])
    # Le long d’une arête de la pièce (le bas, ou le bord gauche d’une pièce
    # debout) : pas sur les lignes de cote qui partent de son milieu.
    c = _avec(_centre(b), 2, b.ZMin) if axe != 2 else _avec(_centre(b), 0, b.XMin)
    a0, a1 = _bornes(b, axe)
    if len(collees) > 1:
        le_long = "de chaque " + capitale(NOMS[collees[0].designation]).lower()
    else:
        le_long = de(nom(collees[0]))
    texte = f"{mm(longueur_mm)} mm, le long {le_long}, de son {BORDS[axe][0]} à son {BORDS[axe][1]}"
    return Cote(capitale(article), texte, ((_avec(c, axe, a0), _avec(c, axe, a1)),), c,
                (round(longueur_mm, 1),), tuple(p.nom for p in collees))


def distance_points(a: Point, b: Point) -> float:
    return math.dist(a, b)
