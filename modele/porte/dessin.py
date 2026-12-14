"""Les vues des plans, calculées par TechDraw, et leur mise en page sur une
planche A3 : échelle, cotes, cartouche. Copié d’alektor (plans/alektor/dessin.py),
sans les repères de niveau, propres à un bâtiment.

Une vue est la projection orthogonale d’un ensemble de pièces, lignes cachées
retirées par TechDraw (projectEx, qui tourne sans interface graphique). Elle est
exprimée dans le repère de l’écran (u vers la droite, v vers le haut), en
millimètres du modèle ; un Repere la pose sur le papier à une échelle donnée.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import FreeCAD
import Part
import TechDraw

from porte.pdf import Document, Page, largeur_texte
from porte.piece import Piece

V = FreeCAD.Vector

# Écart de corde (mm du modèle) pour dessiner un arc ou un cercle en segments :
# fin, car les perçages du boîtier (Ø 6 à 16) se dessinent au 1:2.
FLECHE = 0.05
# Échelles normalisées, de la plus grande à la plus petite (1:n).
ECHELLES = (1, 2, 5, 10, 20, 25, 50, 75, 100, 125, 200, 250, 500)

# Épaisseurs des traits (mm sur le papier).
TRAIT_VU = 0.18
TRAIT_COUPE = 0.5
TRAIT_COTE = 0.13
TRAIT_CADRE = 0.5

# Le papier : A3 paysage, cadre à 10 mm (15 à gauche pour la reliure), et le
# cartouche en bas à droite.
PAPIER = (420.0, 297.0)
CADRE = (15.0, 10.0, 410.0, 287.0)  # x0, y0, x1, y1
CARTOUCHE = (230.0, 10.0, 410.0, 52.0)


# --- Projection --------------------------------------------------------------


def axes(direction) -> tuple[FreeCAD.Vector, FreeCAD.Vector, FreeCAD.Vector]:
    """Le repère de l’écran pour un observateur placé dans `direction` (depuis
    le modèle) : u vers sa droite, v vers le haut, w vers lui. Vu de dessus, u
    suit x et v suit y."""
    w = V(direction) if isinstance(direction, FreeCAD.Vector) else V(*direction)
    w.normalize()
    haut = V(0, 0, 1)
    if abs(abs(w.dot(haut)) - 1) < 1e-9:
        return V(1, 0, 0), V(0, 1, 0) if w.z > 0 else V(0, -1, 0), w
    u = haut.cross(w).normalize()
    v = w.cross(u).normalize()
    return u, v, w


def _vers_ecran(direction) -> FreeCAD.Matrix:
    """La rotation qui amène (u, v, w) sur (x, y, z) : vu de dessus, TechDraw
    projette alors sans changer de repère."""
    u, v, w = axes(direction)
    return FreeCAD.Matrix(u.x, u.y, u.z, 0, v.x, v.y, v.z, 0, w.x, w.y, w.z, 0,
                          0, 0, 0, 1)


Polyligne = tuple[tuple[float, float], ...]


def _polylignes(aretes) -> list[Polyligne]:
    sortie = []
    for arete in aretes:
        if isinstance(arete.Curve, Part.Line):
            points = [arete.Vertexes[0].Point, arete.Vertexes[-1].Point]
        else:
            points = arete.discretize(Deflection=FLECHE)
        trait = tuple((round(p.x, 1) + 0.0, round(p.y, 1) + 0.0) for p in points)
        if len(trait) >= 2 and len(set(trait)) >= 2:
            sortie.append(trait)
    return sortie


@dataclass(frozen=True)
class Vue:
    """Une vue à plat, dans le repère de l’écran (mm du modèle) : les traits
    vus, et les traits de coupe (contour des pièces tranchées), plus épais."""

    traits: tuple[Polyligne, ...]
    coupes: tuple[Polyligne, ...] = ()

    def boite(self) -> tuple[float, float, float, float]:
        points = [p for trait in self.traits + self.coupes for p in trait]
        us = [p[0] for p in points]
        vs = [p[1] for p in points]
        return min(us), min(vs), max(us), max(vs)


# Deux traits à moins de ça (mm du modèle, le pas d’arrondi des points) sont la
# même encre : au 1:1, la moitié d’un trait vu.
MEME_ENCRE = 0.1
CASE = 5.0  # mm : la grille qui range les segments


def segments(traits):
    for trait in traits:
        yield from zip(trait, trait[1:])


def _distance(p, a, b) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    longueur2 = dx * dx + dy * dy
    t = 0.0 if longueur2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / longueur2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


class Grille:
    """Les segments de traits, rangés par case, pour trouver vite si un point
    tombe sur l’un d’eux, à `tolerance` près."""

    def __init__(self, traits=(), tolerance: float = MEME_ENCRE):
        self.cases: dict[tuple[int, int], list] = {}
        self.tolerance = tolerance + 1e-9  # une distance d’un pas tout juste compte
        self.ajouter(traits)

    def ajouter(self, traits) -> None:
        for a, b in segments(traits):
            for i in range(math.floor((min(a[0], b[0]) - self.tolerance) / CASE),
                           math.floor((max(a[0], b[0]) + self.tolerance) / CASE) + 1):
                for j in range(math.floor((min(a[1], b[1]) - self.tolerance) / CASE),
                               math.floor((max(a[1], b[1]) + self.tolerance) / CASE) + 1):
                    self.cases.setdefault((i, j), []).append((a, b))

    def contient(self, p) -> bool:
        case = (math.floor(p[0] / CASE), math.floor(p[1] / CASE))
        return any(_distance(p, a, b) <= self.tolerance for a, b in self.cases.get(case, ()))


def _sans_points_inutiles(trait: Polyligne) -> Polyligne:
    """Le trait sans ses points répétés ni ceux qui tombent pile sur la droite
    de leurs voisins (une courbe vue par la tranche). Calcul en dixièmes
    entiers : exact, donc le même partout."""
    garde: list[tuple[int, int]] = []
    for q in ((round(x * 10), round(y * 10)) for x, y in trait):
        if garde and q == garde[-1]:
            continue
        while len(garde) >= 2:
            (ax, ay), (bx, by) = garde[-2:]
            ux, uy, vx, vy = bx - ax, by - ay, q[0] - bx, q[1] - by
            if ux * vy - uy * vx or ux * vx + uy * vy < 0:
                break
            garde.pop()
        garde.append(q)
    return tuple((x / 10, y / 10) for x, y in garde)


def _recoller(droits: set[Polyligne]) -> list[Polyligne]:
    """Les segments bout à bout et alignés, d’un seul tenant. Chaque jointure
    effacée reste à MEME_ENCRE du segment recollé."""
    par_bout: dict[tuple[float, float], set[Polyligne]] = {}
    for s in droits:
        for p in s:
            par_bout.setdefault(p, set()).add(s)

    def prolonger(a, b, jointures):
        """Le segment a → b, prolongé au-delà de b tant qu’il reste droit."""
        while True:
            suite = None
            for s in sorted(par_bout.get(b, ())):
                c = s[1] if s[0] == b else s[0]
                devant = (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]) > 0
                if devant and all(_distance(j, a, c) <= MEME_ENCRE for j in (*jointures, b)):
                    suite = s, c
                    break
            if suite is None:
                return b
            s, c = suite
            for p in s:
                par_bout[p].discard(s)
            restants.discard(s)
            jointures.append(b)
            b = c

    restants, sortie = set(droits), []
    for s in sorted(droits):
        if s not in restants:
            continue
        restants.discard(s)
        for p in s:
            par_bout[p].discard(s)
        a, b = s
        jointures: list[tuple[float, float]] = []
        b = prolonger(a, b, jointures)
        a = prolonger(b, a, jointures)
        sortie.append(min((a, b), (b, a)))
    return sortie


def _temoins_serres(trait: Polyligne):
    """Des points du trait, à MEME_ENCRE au plus l’un de l’autre."""
    yield from trait
    for (ax, ay), (bx, by) in segments([trait]):
        n = math.ceil(math.hypot(bx - ax, by - ay) / MEME_ENCRE)
        for k in range(1, n):
            yield ax + (bx - ax) * k / n, ay + (by - ay) * k / n


def epurer(traits) -> list[Polyligne]:
    """Les mêmes traits à l’encre, écrits d’une seule façon.

    Quand deux arêtes se projettent l’une sur l’autre (le pied d’un plot vu
    dans son axe tombe sur le cercle de son sommet), « vue » ou « cachée » se
    joue à un arrondi du calcul d’OCC, que macOS et Linux ne tranchent pas
    pareil : l’un rend un arc déjà dessiné, une arête coupée en deux ou un point
    de plus sur une droite, l’autre non. Le dessin est le même, pas le fichier.
    Ici : pas de point inutile, les segments alignés recollés,
    et aucun trait déjà couvert par de plus longs."""
    nets = {t for t in map(_sans_points_inutiles, traits) if len(t) >= 2}
    droits = {min(t, t[::-1]) for t in nets if len(t) == 2}
    nets = {t for t in nets if len(t) > 2} | set(_recoller(droits))

    def longueur(t):
        return sum(math.dist(a, b) for a, b in segments([t]))

    encre, gardes = Grille(), []
    for trait in sorted(nets, key=lambda t: (-round(longueur(t), 6), t)):
        if not all(encre.contient(p) for p in _temoins_serres(trait)):
            encre.ajouter([trait])
            gardes.append(trait)
    return sorted(gardes)


def _lignes_cachees(forme: Part.Shape) -> list:
    """TechDraw : lignes cachées calculées sur les surfaces exactes, vues de
    dessus (les formes sont déjà tournées vers l’écran).

    Le calcul d’OCC (TableauRejection, libTKHLR) déborde parfois de son tas
    sur ce modèle : lancé depuis un interpréteur Python ordinaire, il plante
    au hasard ; sous freecadcmd il tient. Les plans se génèrent et se testent
    donc sous freecadcmd (generer.py, CI, tests/conftest.py)."""
    resultat = TechDraw.projectEx(forme, V(0, 0, 1))
    # 0 : arêtes vives vues ; 1 : raccords vus ; 3 : contours apparents vus.
    return [a for indice in (0, 1, 3) for a in resultat[indice].Edges]


def projeter(formes, direction, coupes=()) -> Vue:
    """La vue des formes depuis `direction`, lignes cachées retirées. `coupes` :
    des arêtes dans le plan de coupe, face à l’observateur, dessinées telles
    quelles. Les traits sont triés : l’ordre ne dépend pas du calcul ; les
    dessiner passe par `epurer`."""
    matrice = _vers_ecran(direction)
    # checkScale : une rotation reste une transformation rigide (gp_Trsf) ;
    # sinon OCC convertit les formes en B-splines.
    formes = [f.transformed(matrice, False, True) for f in formes]
    traits: list[Polyligne] = []
    if formes:
        traits = _polylignes(_lignes_cachees(Part.makeCompound(formes)))
    traces_coupe = _polylignes([a.transformed(matrice, False, True) for a in coupes])
    return Vue(tuple(sorted(set(traits))), tuple(sorted(set(traces_coupe))))


def couper(pieces, normale, distance) -> tuple[list[Part.Shape], list[Part.Edge]]:
    """Coupe les pièces par le plan {p · normale = distance} et garde ce qui est
    derrière lui (p · normale ≤ distance, côté opposé à l’observateur placé
    dans `normale`). Rend les formes gardées et le contour des sections."""
    n = V(*normale).normalize()
    gardees, sections = [], []
    grand = 100_000
    # Le demi-espace gardé, en boîte : centrée sur l’origine, reculée de grand/2.
    demi = Part.makeBox(grand, grand, grand, V(-grand / 2, -grand / 2, -grand))
    demi.transformShape(_vers_ecran(n).inverse(), False, True)
    demi.translate(n * distance)
    for piece in pieces:
        forme = piece.forme if isinstance(piece, Piece) else piece
        b = forme.BoundBox
        coins = [V(x, y, z) for x in (b.XMin, b.XMax) for y in (b.YMin, b.YMax)
                 for z in (b.ZMin, b.ZMax)]
        cotes = [c.dot(n) - distance for c in coins]
        if max(cotes) <= 1e-6:
            gardees.append(forme)
        elif min(cotes) < -1e-6:
            gardees.append(forme.common(demi))
            for fil in forme.slice(n, distance):
                sections += fil.Edges
    return gardees, sections


def formes(pieces) -> list[Part.Shape]:
    return [piece.forme for piece in pieces]


# --- Mise en page ------------------------------------------------------------


def echelle_pour(vue: Vue, largeur: float, hauteur: float) -> int:
    """La plus grande échelle normalisée où la vue tient dans largeur × hauteur
    (mm de papier)."""
    u0, v0, u1, v1 = vue.boite()
    for n in ECHELLES:
        if (u1 - u0) / n <= largeur and (v1 - v0) / n <= hauteur:
            return n
    return ECHELLES[-1]


def mm(valeur: float) -> str:
    """Une cote en millimètres, au dixième, sans zéro inutile, virgule
    décimale : 16.5 → « 16,5 », 20.0 → « 20 »."""
    texte = f"{round(valeur, 1) + 0.0:.1f}".rstrip("0").rstrip(".").replace(".", ",")
    return "0" if texte in ("-0", "") else texte


class Repere:
    """Pose une vue sur le papier : un point (u, v) du modèle va en
    (x0 + (u - u0) / échelle, y0 + (v - v0) / échelle)."""

    def __init__(self, page: Page, vue: Vue, echelle: int, x0: float, y0: float):
        self.page, self.vue, self.echelle = page, vue, echelle
        self.u0, self.v0, self.u1, self.v1 = vue.boite()
        self.x0, self.y0 = x0, y0

    def p(self, u: float, v: float) -> tuple[float, float]:
        return (self.x0 + (u - self.u0) / self.echelle,
                self.y0 + (v - self.v0) / self.echelle)

    @property
    def gauche(self) -> float:
        return self.p(self.u0, 0)[0]

    @property
    def droite(self) -> float:
        return self.p(self.u1, 0)[0]

    @property
    def bas(self) -> float:
        return self.p(0, self.v0)[1]

    @property
    def haut(self) -> float:
        return self.p(0, self.v1)[1]

    def dessiner(self) -> None:
        for trait in epurer(self.vue.traits):
            self.page.trait([self.p(*q) for q in trait], epaisseur=TRAIT_VU)
        for trait in self.vue.coupes:
            self.page.trait([self.p(*q) for q in trait], epaisseur=TRAIT_COUPE)

    def ligne(self, points, tirets=None, epaisseur=TRAIT_COTE) -> None:
        self.page.trait([self.p(*q) for q in points], epaisseur=epaisseur,
                        tirets=tirets)

    def cote(self, a, b, decalage: float, texte: str | None = None) -> None:
        """Une cote entre deux points du modèle, horizontale si `a` et `b` ont
        le même v, sinon verticale ; ligne de cote décalée de `decalage` mm de
        papier (vers le haut ou la droite si positif). Texte : la longueur en
        mm (voir mm), sauf `texte`."""
        (xa, ya), (xb, yb) = self.p(*a), self.p(*b)
        horizontale = abs(a[1] - b[1]) < 1e-6
        if horizontale:
            longueur = abs(b[0] - a[0])
            y = ya + decalage
            for x, y_pied in ((xa, ya), (xb, yb)):
                self._attache((x, y_pied), (x, y))
            self.page.trait([(xa, y), (xb, y)], epaisseur=TRAIT_COTE)
            for x in (xa, xb):
                self._tick(x, y)
            self._texte_cote((xa + xb) / 2, y + 0.8, texte or mm(longueur), 0,
                             abs(xb - xa))
        else:
            longueur = abs(b[1] - a[1])
            x = xa + decalage
            for x_pied, y in ((xa, ya), (xb, yb)):
                self._attache((x_pied, y), (x, y))
            self.page.trait([(x, ya), (x, yb)], epaisseur=TRAIT_COTE)
            for y in (ya, yb):
                self._tick(x, y)
            self._texte_cote(x - 0.8, (ya + yb) / 2, texte or mm(longueur), 90,
                             abs(yb - ya))

    def chaine(self, valeurs, v: float, decalage: float, verticale=False) -> None:
        """Une chaîne de cotes entre des positions successives (u le long d’une
        horizontale en v, ou v le long d’une verticale en u = `v`)."""
        valeurs = sorted(set(round(x, 1) for x in valeurs))
        for a, b in zip(valeurs, valeurs[1:]):
            if verticale:
                self.cote((v, a), (v, b), decalage)
            else:
                self.cote((a, v), (b, v), decalage)

    def _attache(self, pied, bout) -> None:
        (x0, y0), (x1, y1) = pied, bout
        longueur = math.hypot(x1 - x0, y1 - y0)
        if longueur < 1.5:
            return
        ux, uy = (x1 - x0) / longueur, (y1 - y0) / longueur
        self.page.trait([(x0 + ux * 1.0, y0 + uy * 1.0), (x1 + ux * 1.0, y1 + uy * 1.0)],
                        epaisseur=TRAIT_COTE)

    def _tick(self, x, y) -> None:
        self.page.trait([(x - 0.9, y - 0.9), (x + 0.9, y + 0.9)], epaisseur=0.3)

    def _texte_cote(self, x, y, texte, rotation, place) -> None:
        taille = 2.2 if largeur_texte(texte, 2.2) < place - 1 else 1.6
        if rotation and largeur_texte(texte, taille) > place - 1:
            # Trop court pour le texte : écrit à plat, à gauche de la cote.
            self.page.texte(x - 1.2, y - 0.8, texte, taille=2.0, ancre="droite")
        elif rotation:
            self.page.texte(x, y, texte, taille=taille, ancre="centre", rotation=90)
        else:
            self.page.texte(x, y, texte, taille=taille, ancre="centre")

    def titre(self, texte: str, sous_titre: str = "", ecart: float = 15.0) -> None:
        x = (self.gauche + self.droite) / 2
        y = self.bas - ecart
        self.page.texte(x, y, texte, taille=3.2, ancre="centre", gras=True)
        self.page.trait([(x - largeur_texte(texte, 3.2, True) / 2, y - 0.8),
                         (x + largeur_texte(texte, 3.2, True) / 2, y - 0.8)],
                        epaisseur=0.25)
        if sous_titre:
            self.page.texte(x, y - 4.5, sous_titre, taille=2.2, ancre="centre")


def couper_lignes(texte: str, largeur: float, taille: float) -> list[str]:
    """Coupe un texte en lignes d’au plus `largeur` mm, entre les mots."""
    lignes, courante = [], ""
    for mot in texte.split():
        essai = f"{courante} {mot}".strip()
        if courante and largeur_texte(essai, taille) > largeur:
            lignes.append(courante)
            courante = mot
        else:
            courante = essai
    if courante:
        lignes.append(courante)
    return lignes


@dataclass(frozen=True)
class Case:
    """Une zone rectangulaire du papier (mm)."""

    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def largeur(self) -> float:
        return self.x1 - self.x0

    @property
    def hauteur(self) -> float:
        return self.y1 - self.y0

    def grille(self, lignes: int, colonnes: int, poids=None) -> list[list["Case"]]:
        """Découpe la case en lignes × colonnes (de haut en bas, de gauche à
        droite) ; `poids` : largeurs relatives des colonnes."""
        poids = poids or [1] * colonnes
        total = sum(poids)
        h = self.hauteur / lignes
        sortie = []
        for i in range(lignes):
            y1 = self.y1 - i * h
            ligne, x = [], self.x0
            for c in range(colonnes):
                l = self.largeur * poids[c] / total
                ligne.append(Case(x, y1 - h, x + l, y1))
                x += l
            sortie.append(ligne)
        return sortie


class Planche:
    """Une page A3 avec son cadre et son cartouche."""

    def __init__(self, titre: str, reference: str, lignes_cartouche: list[str]):
        self.document = Document()
        self.page = self.document.page()
        self.titre = titre
        x0, y0, x1, y1 = CADRE
        self.page.rectangle(x0, y0, x1 - x0, y1 - y0, epaisseur=TRAIT_CADRE)
        self._cartouche(titre, reference, lignes_cartouche)

    def _cartouche(self, titre, reference, lignes) -> None:
        x0, y0, x1, y1 = CARTOUCHE
        p = self.page
        p.rectangle(x0, y0, x1 - x0, y1 - y0, epaisseur=TRAIT_CADRE)
        p.trait([(x0, y1 - 14), (x1, y1 - 14)], epaisseur=0.25)
        p.trait([(x1 - 30, y1 - 14), (x1 - 30, y1)], epaisseur=0.25)
        p.texte(x0 + 3, y1 - 5.5, "Thyra — porte automatique (écosystème ArgOS)", taille=2.4)
        p.texte(x0 + 3, y1 - 11.5, titre, taille=4.2, gras=True)
        p.texte(x1 - 15, y1 - 6, "Planche", taille=2.0, ancre="centre")
        p.texte(x1 - 15, y1 - 11.5, reference, taille=4.2, ancre="centre", gras=True)
        y = y1 - 18.5
        for ligne in lignes:
            p.texte(x0 + 3, y, ligne, taille=2.1)
            y -= 3.6

    def zone(self) -> Case:
        """La zone de dessin : au-dessus du cartouche."""
        x0, _, x1, y1 = CADRE
        return Case(x0 + 4, CARTOUCHE[3] + 4, x1 - 4, y1 - 4)

    def bandeau(self) -> Case:
        """La bande à gauche du cartouche, pour les notes."""
        x0, y0, _, _ = CADRE
        return Case(x0 + 4, y0 + 3, CARTOUCHE[0] - 4, CARTOUCHE[3])

    def placer(self, vue: Vue, case: Case, marges=(14, 24, 14, 8),
               echelle: int | None = None) -> Repere:
        """Pose la vue centrée dans la case, à la plus grande échelle normalisée
        qui laisse les marges (gauche, bas, droite, haut ; mm) aux cotes et au
        titre, ou à `echelle`."""
        g, b, d, h = marges
        largeur, hauteur = case.largeur - g - d, case.hauteur - b - h
        n = echelle or echelle_pour(vue, largeur, hauteur)
        u0, v0, u1, v1 = vue.boite()
        x0 = case.x0 + g + (largeur - (u1 - u0) / n) / 2
        y0 = case.y0 + b + (hauteur - (v1 - v0) / n) / 2
        repere = Repere(self.page, vue, n, x0, y0)
        repere.dessiner()
        return repere

    def notes(self, case: Case, paragraphes, taille: float = 2.2,
              titre: str = "") -> float:
        """Des paragraphes coupés à la largeur de la case (une chaîne vide
        saute une ligne) ; rend le bas du texte."""
        y = case.y1 - 3
        if titre:
            self.page.texte(case.x0, y, titre, taille=2.6, gras=True)
            y -= 4.5
        for paragraphe in paragraphes:
            for ligne in couper_lignes(paragraphe, case.largeur, taille) or [""]:
                self.page.texte(case.x0, y, ligne, taille=taille)
                y -= taille * 1.55
        return y

    def tableau(self, x: float, y: float, colonnes, lignes, largeurs,
                taille: float = 2.1) -> float:
        """Un tableau dont le coin haut gauche est en (x, y) ; rend le bas."""
        pas = taille * 1.7
        total = sum(largeurs)
        self.page.trait([(x, y), (x + total, y)], epaisseur=0.25)
        for rang, ligne in enumerate([colonnes] + list(lignes)):
            xc = x
            for valeur, l in zip(ligne, largeurs):
                self.page.texte(xc + 1, y - pas + 1, str(valeur), taille=taille,
                                gras=rang == 0)
                xc += l
            y -= pas
            self.page.trait([(x, y), (x + total, y)],
                            epaisseur=0.25 if rang == 0 else 0.1)
        return y

    def octets(self) -> bytes:
        return self.document.octets()

    def svg(self) -> str:
        """L’aperçu de la planche en SVG : la même page que le PDF."""
        return self.page.svg()
