"""La notice de montage d’un préréglage en PDF, à imprimer : la même que la
page « Monter la porte » (l’ouverture du mur et son dessin, puis chaque étape
et chaque sous-étape avec son image, ses consignes, ses cotes de pose, ses
pièces et sa visserie, jusqu’aux réglages du premier essai).

Format A4 portrait : il s’imprime partout, et la notice se suit feuille à
feuille sur l’établi (les plans A3 restent pour l’atelier). Une sous-étape
par page (sa suite sur la page d’après si ses listes débordent) ; l’image
prend toute la largeur utile (186 mm pour 1000 px, ses repères à 6 pt au
moins) ; consignes, cotes, pièces et visserie sont du texte du PDF, à 9 pt,
plutôt que le tableau des cotes de l’image réduit.

Les images de la notice sont des SVG écrits par porte.notice, dans un
sous-ensemble connu (path en M/L/z, circle, rect, polygon, text et tspan,
marqueurs de flèche, une découpe circulaire pour la loupe) : dessiner_svg
les retrace en opérateurs PDF vectoriels, les mêmes traits aux mêmes
coordonnées, sans outil externe. Un élément ou une commande hors de ce
sous-ensemble est refusé plutôt qu’oublié. L’opacité d’un trait (les renvois
des repères) devient sa couleur mêlée au blanc, le fond étant blanc. La
sortie est déterministe octet pour octet, comme les plans (porte.pdf).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from porte.notice import (A_LA_MAIN, CABLE, COTE_TRAIT, COULEUR, FACONS, FINIE_TRAIT, GRIS, LIAISONS_TITRE, MUR, POSES_TITRE,
                          POSES_TITRE_IMPRIMEE, VISSERIE,
                          hauteur_dessin)
from porte.pdf import A4_PORTRAIT, POINT, Document, Page, _chaine, _n, couleur_pdf, largeur_texte

SVG = "{http://www.w3.org/2000/svg}"
KAPPA = 0.5522847498  # les quatre arcs de Bézier d’un cercle

# Chasses (millièmes de corps) des caractères hors ASCII que la notice écrit,
# que porte.pdf compte comme une lettre ordinaire.
CHASSES_EN_PLUS = {"—": 1000, "–": 556, "×": 584, "·": 278, "’": 222, "«": 556, "»": 556,
                   "Ø": 778, "°": 400}


def largeur(texte: str, taille: float, gras: bool = False) -> float:
    """La largeur d’un texte en Helvetica (mm pour une taille en mm)."""
    ecart = sum(CHASSES_EN_PLUS[c] - 556 for c in texte if c in CHASSES_EN_PLUS)
    return largeur_texte(texte, taille, gras) + ecart * taille / 1000 * (1.06 if gras else 1.0)


# --- Les images SVG en opérateurs PDF ---------------------------------------------

DEFAUT = {"fill": "#000000", "stroke": "none", "stroke-width": "1", "stroke-linecap": "butt",
          "stroke-linejoin": "miter", "stroke-dasharray": "none", "stroke-opacity": "1",
          "font-size": "16", "font-weight": "400", "text-anchor": "start",
          "dominant-baseline": "auto"}
HERITES = tuple(DEFAUT)
SANS_DESSIN = {"title", "defs", "clipPath", "marker"}
ATTRIBUTS = set(HERITES) | {
    "class", "d", "points", "x", "y", "cx", "cy", "r", "rx", "width", "height", "viewBox",
    "marker-start", "marker-end", "clip-path", "font-family", "data-repere", "data-numero",
    "id", "refX", "refY", "markerWidth", "markerHeight", "orient", "xmlns"}


def rvb(couleur: str, opacite: float = 1.0) -> tuple[float, float, float]:
    """« #d9480f » → (r, v, b) entre 0 et 1, mêlé au blanc selon l’opacité."""
    c = couleur.lstrip("#")
    if len(c) == 3:
        c = "".join(x * 2 for x in c)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", c):
        raise ValueError(f"couleur non prise en charge : {couleur!r}")
    return tuple(round(1 - opacite * (1 - int(c[i:i + 2], 16) / 255), 4) for i in (0, 2, 4))


def _chemins(d: str) -> list[tuple[list[tuple[float, float]], bool]]:
    """Un attribut d en sous-chemins (points, fermé) ; M, L et z seulement."""
    jetons = re.findall(r"[A-Za-z]|-?\d*\.?\d+(?:[eE]-?\d+)?", d)
    chemins: list[tuple[list, bool]] = []
    commande, nombres = None, []
    for j in jetons + ["M"]:
        if j.isalpha():
            if j not in "MLZz":
                raise ValueError(f"commande de chemin non prise en charge : {j!r}")
            if j in "Zz":
                if chemins:
                    chemins[-1] = (chemins[-1][0], True)
                continue
            commande = j
            continue
        nombres.append(float(j))
        if len(nombres) == 2:
            point = (nombres[0], nombres[1])
            nombres = []
            if commande == "M":
                chemins.append(([point], False))
                commande = "L"
            else:
                chemins[-1][0].append(point)
    return chemins


def _trace(chemins) -> str:
    morceaux = []
    for points, ferme in chemins:
        morceaux.append(f"{_n(points[0][0])} {_n(points[0][1])} m")
        morceaux += [f"{_n(x)} {_n(y)} l" for x, y in points[1:]]
        if ferme:
            morceaux.append("h")
    return " ".join(morceaux)


def _cercle(cx: float, cy: float, r: float) -> str:
    k = KAPPA * r
    return " ".join([
        f"{_n(cx + r)} {_n(cy)} m",
        f"{_n(cx + r)} {_n(cy + k)} {_n(cx + k)} {_n(cy + r)} {_n(cx)} {_n(cy + r)} c",
        f"{_n(cx - k)} {_n(cy + r)} {_n(cx - r)} {_n(cy + k)} {_n(cx - r)} {_n(cy)} c",
        f"{_n(cx - r)} {_n(cy - k)} {_n(cx - k)} {_n(cy - r)} {_n(cx)} {_n(cy - r)} c",
        f"{_n(cx + k)} {_n(cy - r)} {_n(cx + r)} {_n(cy - k)} {_n(cx + r)} {_n(cy)} c h"])


def _rectangle(x: float, y: float, l: float, h: float, r: float) -> str:
    if r <= 0:
        return f"{_n(x)} {_n(y)} {_n(l)} {_n(h)} re"
    r = min(r, l / 2, h / 2)
    k = (1 - KAPPA) * r
    x1, y1 = x + l, y + h
    return " ".join([
        f"{_n(x + r)} {_n(y)} m", f"{_n(x1 - r)} {_n(y)} l",
        f"{_n(x1 - k)} {_n(y)} {_n(x1)} {_n(y + k)} {_n(x1)} {_n(y + r)} c",
        f"{_n(x1)} {_n(y1 - r)} l",
        f"{_n(x1)} {_n(y1 - k)} {_n(x1 - k)} {_n(y1)} {_n(x1 - r)} {_n(y1)} c",
        f"{_n(x + r)} {_n(y1)} l",
        f"{_n(x + k)} {_n(y1)} {_n(x)} {_n(y1 - k)} {_n(x)} {_n(y1 - r)} c",
        f"{_n(x)} {_n(y + r)} l",
        f"{_n(x)} {_n(y + k)} {_n(x + k)} {_n(y)} {_n(x + r)} {_n(y)} c h"])


def _nom(element) -> str:
    return element.tag.removeprefix(SVG)


class _Rendu:
    """Parcourt un SVG de la notice et écrit ses éléments en opérateurs PDF,
    dans le repère de l’image (pixels, y vers le bas : la matrice posée par
    dessiner_svg retourne l’axe)."""

    def __init__(self, racine, sauter: tuple[str, ...]):
        self.ids = {e.get("id"): e for e in racine.iter() if e.get("id")}
        self.sauter = sauter
        self.sortie: list[str] = []

    def element(self, e, style: dict) -> None:
        nom = _nom(e)
        inconnus = set(e.attrib) - ATTRIBUTS
        if inconnus:
            raise ValueError(f"attributs SVG non pris en charge sur <{nom}> : {sorted(inconnus)}")
        if nom in SANS_DESSIN:
            return
        style = {**style, **{k: v for k, v in e.attrib.items() if k in HERITES}}
        if nom in ("svg", "g"):
            if set((e.get("class") or "").split()) & set(self.sauter):
                return
            decoupe = e.get("clip-path")
            if decoupe:
                cercle = self.ids[decoupe.removeprefix("url(#").removesuffix(")")][0]
                self.sortie.append(f"q {self._forme_cercle(cercle)} W n")
            for enfant in e:
                self.element(enfant, style)
            if decoupe:
                self.sortie.append("Q")
        elif nom == "path":
            chemins = _chemins(e.get("d"))
            self._peindre(_trace(chemins), style)
            self._marqueurs(e, chemins, style)
        elif nom == "circle":
            self._peindre(self._forme_cercle(e), style)
        elif nom == "rect":
            self._peindre(_rectangle(float(e.get("x", 0)), float(e.get("y", 0)),
                                     float(e.get("width")), float(e.get("height")),
                                     float(e.get("rx", 0))), style)
        elif nom == "polygon":
            nombres = [float(v) for v in re.split(r"[\s,]+", e.get("points").strip())]
            points = list(zip(nombres[::2], nombres[1::2]))
            self._peindre(_trace([(points, True)]), style)
        elif nom == "text":
            self._texte(e, style)
        else:
            raise ValueError(f"élément SVG non pris en charge : <{nom}>")

    @staticmethod
    def _forme_cercle(e) -> str:
        return _cercle(float(e.get("cx", 0)), float(e.get("cy", 0)), float(e.get("r")))

    def _etat_trait(self, style: dict) -> list[str]:
        opacite = float(style["stroke-opacity"])
        etat = [couleur_pdf(rvb(style["stroke"], opacite), "RG"),
                f"{_n(float(style['stroke-width']))} w",
                f"{ {'butt': 0, 'round': 1, 'square': 2}[style['stroke-linecap']] } J",
                f"{ {'miter': 0, 'round': 1, 'bevel': 2}[style['stroke-linejoin']] } j"]
        tirets = style["stroke-dasharray"]
        if tirets != "none":
            etat.append("[" + " ".join(_n(float(t)) for t in re.split(r"[\s,]+", tirets)) + "] 0 d")
        return etat

    def _peindre(self, trace: str, style: dict) -> None:
        remplir = style["fill"] != "none"
        tracer = style["stroke"] != "none"
        if not (remplir or tracer):
            return
        etat = []
        if remplir:
            etat.append(couleur_pdf(rvb(style["fill"]), "rg"))
        if tracer:
            etat += self._etat_trait(style)
        operateur = "B" if remplir and tracer else ("f" if remplir else "S")
        self.sortie.append("q " + " ".join(etat) + f" {trace} {operateur} Q")

    def _marqueurs(self, e, chemins, style: dict) -> None:
        for attribut, debut in (("marker-start", True), ("marker-end", False)):
            reference = e.get(attribut)
            if not reference:
                continue
            marqueur = self.ids[reference.removeprefix("url(#").removesuffix(")")]
            if debut:
                points = chemins[0][0]
                ici, voisin = points[0], points[1]
                dx, dy = voisin[0] - ici[0], voisin[1] - ici[1]
                if marqueur.get("orient") == "auto-start-reverse":
                    dx, dy = -dx, -dy
            else:
                points = chemins[-1][0]
                ici, voisin = points[-1], points[-2]
                dx, dy = ici[0] - voisin[0], ici[1] - voisin[1]
            longueur = (dx * dx + dy * dy) ** 0.5
            if longueur == 0:
                continue
            c, s = dx / longueur, dy / longueur
            vue = [float(v) for v in marqueur.get("viewBox").split()]
            k = float(marqueur.get("markerWidth")) / vue[2] * float(style["stroke-width"])
            rx, ry = float(marqueur.get("refX")), float(marqueur.get("refY"))
            for forme in marqueur:
                sous = []
                for pts, ferme in _chemins(forme.get("d")):
                    places = []
                    for mx, my in pts:
                        u, v = (mx - rx) * k, (my - ry) * k
                        places.append((ici[0] + u * c - v * s, ici[1] + u * s + v * c))
                    sous.append((places, ferme))
                self._peindre(_trace(sous), {**DEFAUT, "fill": forme.get("fill", "#000000")})

    def _texte(self, e, style: dict) -> None:
        morceaux = []  # (texte, style)
        if e.text:
            morceaux.append((e.text, style))
        for enfant in e:
            if _nom(enfant) != "tspan":
                raise ValueError(f"élément SVG non pris en charge dans un texte : <{_nom(enfant)}>")
            if set(enfant.attrib) - ATTRIBUTS:
                raise ValueError(f"attributs de tspan non pris en charge : {sorted(enfant.attrib)}")
            sous = {**style, **{k: v for k, v in enfant.attrib.items() if k in HERITES}}
            if enfant.text:
                morceaux.append((enfant.text, sous))
            if enfant.tail:
                morceaux.append((enfant.tail, style))
        if not morceaux:
            return
        taille = float(style["font-size"])

        def gras(st):
            return st["font-weight"] in ("bold", "600", "700", "800", "900")

        etendue = sum(largeur(t, float(st["font-size"]), gras(st)) for t, st in morceaux)
        x = float(e.get("x", 0)) - etendue * {"start": 0, "middle": 0.5, "end": 1}[style["text-anchor"]]
        y = float(e.get("y", 0))
        if style["dominant-baseline"] == "middle":
            y += 0.3 * taille
        for texte, st in morceaux:
            t = float(st["font-size"])
            etat = []
            if st["fill"] != "none":
                etat.append(couleur_pdf(rvb(st["fill"]), "rg"))
            mode = 0
            if st["stroke"] != "none":
                etat += self._etat_trait(st)
                mode = 2 if st["fill"] != "none" else 1
            police = "F2" if gras(st) else "F1"
            self.sortie.append(
                f"q {' '.join(etat)} BT {mode} Tr /{police} {_n(t)} Tf 1 0 0 -1 {_n(x)} {_n(y)} Tm "
                + _chaine(texte).decode("latin-1") + " Tj ET Q")
            x += largeur(texte, t, gras(st))


def dessiner_svg(svg: str, x_mm: float, y_haut_mm: float, largeur_mm: float,
                 hauteur_px: float | None = None, sauter: tuple[str, ...] = ()) -> tuple[bytes, float]:
    """Les opérateurs PDF qui dessinent le SVG, son coin haut gauche en
    (x_mm, y_haut_mm) du papier (origine en bas), large de largeur_mm ; on n’en
    garde que les hauteur_px premiers pixels (tout, par défaut), et les groupes
    dont la classe est dans `sauter` sont omis. Rend aussi la hauteur dessinée,
    en mm."""
    racine = ET.fromstring(svg)
    _, _, l_px, h_px = (float(v) for v in racine.get("viewBox").split())
    hauteur_px = h_px if hauteur_px is None else min(hauteur_px, h_px)
    s = largeur_mm / l_px * POINT  # points par pixel
    rendu = _Rendu(racine, sauter)
    rendu.element(racine, dict(DEFAUT))
    entete = (f"{_n(s)} 0 0 {_n(-s)} {_n(x_mm * POINT)} {_n(y_haut_mm * POINT)} cm "
              f"0 0 {_n(l_px)} {_n(hauteur_px)} re W n")
    corps = "\n".join([entete, *rendu.sortie])
    return corps.encode("latin-1"), hauteur_px * largeur_mm / l_px


# --- La mise en page -------------------------------------------------------------

LARGEUR_PAGE, HAUTEUR_PAGE = 210.0, 297.0  # mm, A4 portrait
MARGE = 12.0  # mm
UTILE = LARGEUR_PAGE - 2 * MARGE  # 186 mm
HAUT = HAUTEUR_PAGE - MARGE
BAS = MARGE + 8  # le pied de page en dessous
CORPS = 3.2  # mm de corps (≈ 9 pt)
INTERLIGNE = 4.3  # mm
NOIR = (0.0, 0.0, 0.0)
TEXTE_GRIS = rvb("#495057")
VIOLET = rvb(COTE_TRAIT)
LEGENDE = (
    (GRIS, "gris : les pièces déjà posées"),
    (COULEUR, "orange : les pièces de la sous-étape"),
    (VISSERIE, "bleu : la visserie, à sa place, avec son repère et son nombre"),
    (COTE_TRAIT, "violet : les cotes de pose, numérotées, en mm"),
    (CABLE, "vert : les câbles et les fils"),
    (MUR, "brun : le mur percé"),
    (FINIE_TRAIT, "foncé : la porte finie"),
)


def _mots(runs):
    """[(texte, gras)] → [(mot, gras, espace avant)]."""
    sortie = []
    for texte, gras in runs:
        for i, mot in enumerate(texte.split(" ")):
            if mot:
                sortie.append((mot, gras, i > 0 or (sortie and texte.startswith(" "))))
    return sortie


def couper(runs, limite: float, taille: float = CORPS) -> list[list[tuple[str, bool]]]:
    """Des morceaux de texte (texte, gras) en lignes d’au plus `limite` mm."""
    lignes: list[list[tuple[str, bool]]] = [[]]
    courante = 0.0
    espace = largeur(" ", taille)
    for mot, gras, _ in _mots(runs):
        l = largeur(mot, taille, gras)
        if lignes[-1] and courante + espace + l > limite:
            lignes.append([])
            courante = 0.0
        if lignes[-1]:
            lignes[-1].append((" ", False))
            courante += espace
        lignes[-1].append((mot, gras))
        courante += l
    return lignes


class Mise:
    """Les pages de la notice, remplies de haut en bas."""

    def __init__(self, prereglage: str):
        self.prereglage = prereglage
        self.pages: list[Page] = []
        self.page: Page | None = None
        self.y = HAUT
        self.suite = ""

    def nouvelle_page(self, suite: str = "") -> None:
        self.page = Page(A4_PORTRAIT)
        self.pages.append(self.page)
        self.y = HAUT
        self.suite = suite

    def place(self, hauteur: float) -> None:
        """Passe à la page suivante si `hauteur` mm ne tiennent plus."""
        if self.y - hauteur < BAS:
            self.nouvelle_page(self.suite)
            if self.suite:
                self.page.texte(MARGE, self.y - 4, f"{self.suite} (suite)", taille=3.6, gras=True,
                                couleur=TEXTE_GRIS)
                self.y -= 8

    def ligne(self, morceaux, x: float = MARGE, taille: float = CORPS,
              couleur=NOIR) -> None:
        self.place(INTERLIGNE)
        self.y -= INTERLIGNE
        fusion: list[tuple[str, bool]] = []
        for texte, gras in morceaux:  # un seul texte par suite de même graisse
            if fusion and (fusion[-1][1] == gras or texte == " "):
                fusion[-1] = (fusion[-1][0] + texte, fusion[-1][1])
            else:
                fusion.append((texte, gras))
        # Un seul objet texte : le lecteur avance d’une graisse à l’autre par
        # les vraies chasses de ses polices, sans blanc ni chevauchement.
        corps = " ".join(f"/{'F2' if gras else 'F1'} {_n(taille * POINT)} Tf "
                         + _chaine(texte).decode("latin-1") + " Tj" for texte, gras in fusion)
        self.page.brut((f"{couleur_pdf(couleur, 'rg')} BT 1 0 0 1 {_n(x * POINT)} "
                        f"{_n((self.y + 1.1) * POINT)} Tm {corps} ET").encode("latin-1"))

    def paragraphe(self, runs, x: float = MARGE, limite: float = UTILE, taille: float = CORPS,
                   couleur=NOIR, puce: str | None = None, couleur_puce=None) -> None:
        lignes = couper(runs, limite - (x - MARGE), taille)
        for i, morceaux in enumerate(lignes):
            if i == 0 and puce:  # avant la ligne : le texte du PDF se lit dans l’ordre
                self.place(INTERLIGNE)
                self.page.texte(x - 1.5, self.y - INTERLIGNE + 1.1, puce, taille=taille,
                                ancre="droite", gras=True, couleur=couleur_puce or couleur)
            self.ligne(morceaux, x, taille, couleur)

    def titre(self, texte: str, taille: float = 4.6, ecart: float = 2.0) -> None:
        self.place(taille * 1.6 + ecart + INTERLIGNE * 2)
        self.y -= taille * 1.3 + ecart
        self.page.texte(MARGE, self.y, texte, taille=taille, gras=True)
        self.y -= 1.0

    def image(self, svg: str, hauteur_px: float | None = None, sauter=()) -> None:
        _, _, l_px, h_px = (float(v) for v in re.search(r'viewBox="([^"]+)"', svg)[1].split())
        self.place(min(h_px, hauteur_px or h_px) * UTILE / l_px + 2)
        operations, hauteur = dessiner_svg(svg, MARGE, self.y - 1, UTILE, hauteur_px, sauter)
        self.page.brut(operations)
        self.page.trait([(MARGE, self.y - 1), (MARGE + UTILE, self.y - 1),
                         (MARGE + UTILE, self.y - 1 - hauteur), (MARGE, self.y - 1 - hauteur)],
                        epaisseur=0.2, ferme=True, gris=0.75)
        self.y -= hauteur + 3

    def numero(self, x: float, n: int, y: float) -> None:
        """Un numéro de cote cerclé de violet, comme sur l’image, sur la ligne
        dont le bas est en y."""
        centre = y + 1.1 + CORPS * 0.33
        self.page.brut(f"{couleur_pdf(VIOLET, 'RG')} 0.6 w "
                       f"{_cercle(x * POINT, centre * POINT, 1.95 * POINT)} S".encode("ascii"))
        self.page.texte(x, centre - 0.95, str(n), taille=2.6, ancre="centre", gras=True,
                        couleur=VIOLET)

    def pied(self, total: int) -> None:
        for i, page in enumerate(self.pages, 1):
            page.trait([(MARGE, MARGE + 4), (LARGEUR_PAGE - MARGE, MARGE + 4)], epaisseur=0.2,
                       gris=0.75)
            page.texte(MARGE, MARGE, f"Thyra · notice de montage · porte {self.prereglage}",
                       taille=2.6, couleur=TEXTE_GRIS)
            page.texte(LARGEUR_PAGE - MARGE, MARGE, f"page {i} / {total}", taille=2.6,
                       ancre="droite", couleur=TEXTE_GRIS)


def _nombre(x: float) -> str:
    texte = f"{round(x, 3):g}".replace(".", ",")
    return texte


def _quantite(q: dict) -> str:
    if q["mesure"] == "u":
        return f"{q['quantite']}"
    metres = q["quantite"]
    return f"{_nombre(round(metres * 1000))} mm" if metres < 1 else f"{_nombre(metres)} m"


def _references(p: dict) -> str:
    if p.get("fournie_avec"):
        return f"fourni avec « {p['fournie_avec']} »"
    return ", ".join(p.get("references", []))


def _ouverture(mise: Mise, contenu: dict, images: dict[str, str]) -> None:
    o = contenu["avant_le_montage"]["ouverture"]
    plein = o["mur_plein_mm"]
    mise.titre("L’ouverture du mur", taille=5.5)
    mise.paragraphe([("Ouverture : ", False),
                     (f"{_nombre(o['largeur_mm'])} × {_nombre(o['hauteur_mm'])} mm", True),
                     (" (largeur × hauteur), d’équerre : c’est le passage de la porte. Mur plein "
                      f"autour, où le cadre s’appuie : {_nombre(plein['gauche'])} mm à gauche, "
                      f"{_nombre(plein['droite'])} mm à droite, {_nombre(plein['dessous'])} mm "
                      f"dessous et {_nombre(plein['dessus'])} mm dessus (vu du côté protégé, porte "
                      f"rangée à {contenu['cote_rangement']}).", False)])
    mise.y -= 3
    mise.image(images[o["image"]])


def facons_de(etape: dict) -> list[tuple[str, list[dict]]]:
    """Les façons de faire une étape et leurs sous-étapes : une seule, sans
    nom, sauf pour l’électronique."""
    autres = [(nom, etape[f"sous_etapes_{f}"]) for f, nom in FACONS.items() if f"sous_etapes_{f}" in etape]
    if not autres:
        return [("", etape["sous_etapes"])]
    return [(FACONS[A_LA_MAIN], etape["sous_etapes"]), *autres]


def _sous_etape(mise: Mise, etape: dict, sous: dict, images: dict[str, str], facon: str, total: int) -> None:
    entete = f"Étape {etape['numero']}.{sous['numero']} · {etape['titre']}" + (f" · {facon}" if facon else "")
    mise.nouvelle_page(entete)
    mise.y -= 6.5
    mise.page.texte(MARGE, mise.y, f"{etape['numero']}", taille=6.5, gras=True,
                    couleur=rvb(COULEUR))
    mise.page.texte(MARGE + 4 + largeur(str(etape["numero"]), 6.5, True), mise.y,
                    etape["titre"], taille=5.0, gras=True)
    mise.y -= 5
    mise.page.texte(MARGE, mise.y, f"{etape['numero']}.{sous['numero']} — sous-étape "
                    f"{sous['numero']} sur {total}" + (f" · {facon}" if facon else ""),
                    taille=3.0, gras=bool(facon), couleur=TEXTE_GRIS)
    mise.y -= 3
    if facon and sous["numero"] == 1:
        mise.paragraphe([("Cette étape se fait de plusieurs façons, selon les cartes achetées : ne suivre que les pages "
                          f"de la sienne. Ici : « {facon} ».", False)])
    svg = images[sous["image"]]
    mise.image(svg, hauteur_dessin(svg), sauter=("tableau-cotes", "tableau-poses", "tableau-liaisons"))
    if etape["reprend"]:
        quelles = ", ".join(str(n) for n in etape["reprend"])
        mise.paragraphe([(f"Reprend l’ensemble monté "
                          f"{'aux étapes' if len(etape['reprend']) > 1 else 'à l’étape'} {quelles}.",
                          False)], couleur=TEXTE_GRIS)
    for i, consigne in enumerate(sous["consignes"], 1):
        mise.paragraphe([(consigne, False)], x=MARGE + 6, puce=f"{i}.")
    if sous["cotes"]:
        mise.y -= 2
        mise.place(INTERLIGNE * 3)
        mise.paragraphe([("Cotes de pose, en mm ", True),
                         ("(gauche et droite vus du côté protégé ; chaque cote part d’un bord ou "
                          "d’un repère visible)", False)], couleur=NOIR)
        for n, ligne in enumerate(sous["cotes"], 1):
            objet, _, reste = ligne.partition(" : ")
            runs = [(f"{objet} :", True), (f" {reste}", False)] if reste else [(ligne, False)]
            lignes = couper(runs, UTILE - 7)
            mise.place(INTERLIGNE * min(len(lignes), 2))
            for k, morceaux in enumerate(lignes):
                if k == 0:  # avant la ligne : le texte du PDF se lit dans l’ordre
                    mise.place(INTERLIGNE)
                    mise.numero(MARGE + 2.5, n, mise.y - INTERLIGNE)
                mise.ligne(morceaux, MARGE + 7)
    poses_titre = POSES_TITRE if facon in ("", FACONS[A_LA_MAIN]) else POSES_TITRE_IMPRIMEE
    for (titre, precision), lignes in ((poses_titre, sous["poses"]), (LIAISONS_TITRE, sous["liaisons"])):
        if not lignes:
            continue
        mise.y -= 2
        mise.place(INTERLIGNE * 3)
        mise.paragraphe([(f"{titre} ", True), (precision, False)])
        for n, ligne in enumerate(lignes, 1):
            mise.paragraphe([(ligne, False)], x=MARGE + 7, puce=f"{n}.")
    for titre, lignes in (
            ("Pièces", [(f"{p['quantite']} ×", f"{p['designation']} ({p['section']})",
                         _references(p)) for p in sous["pieces"]]),
            ("Visserie et collage", [(_quantite(q) + (" ×" if q["mesure"] == "u" else ""),
                                      q["designation"],
                                      f"{q['reference']}{' (' + q['article'] + ')' if q['article'] else ''}")
                                     for q in sous["quincaillerie"]])):
        if not lignes:
            continue
        mise.y -= 2
        mise.place(INTERLIGNE * 3)
        mise.paragraphe([(titre, True)])
        for quantite, quoi, repere in lignes:
            mise.paragraphe([(quoi, False), (f" · repère {repere}" if repere else "", False)],
                            x=MARGE + 17, puce=quantite)


def _couverture(page: Page, contenu: dict, sommaire: list[tuple[int, str, int]]) -> None:
    y = HAUT - 14
    page.texte(MARGE, y, "Monter la porte", taille=10, gras=True)
    y -= 9
    page.texte(MARGE, y, f"Notice de montage · porte {contenu['prereglage']}", taille=5.5)
    y -= 10
    passage = contenu["passage_mm"]
    sous = sum(len(e["sous_etapes"]) for e in contenu["etapes"])
    for texte in (
            f"Passage {passage['largeur']} × {passage['hauteur']} mm. {len(contenu['etapes'])} "
            f"étapes, {sous} sous-étapes : une page chacune, avec son image, ses consignes, ses "
            "cotes de pose, ses pièces et sa visserie.",
            *(f"Étape {e['numero']} : {len(facons)} façons, au choix. "
              + " ; ".join(f"{nom} ({len(s)} sous-étapes)" for nom, s in facons)
              + ". Les circuits et les cartes à commander n’ont encore jamais été essayés."
              for e in contenu["etapes"] if len(facons := facons_de(e)) > 1),
            f"Images vues du côté protégé, porte rangée à {contenu['cote_rangement']} ; rangée de "
            "l’autre côté, monter en miroir. On assemble la porte sur l’établi, on la fixe au mur "
            "percé, puis on monte le boîtier ; les réglages du premier essai sont la dernière étape."):
        for morceaux in couper([(texte, False)], UTILE, 3.6):
            page.texte(MARGE, y, "".join(t for t, _ in morceaux), taille=3.6)
            y -= 5
        y -= 2
    y -= 3
    page.texte(MARGE, y, "Couleurs des images", taille=4, gras=True)
    y -= 6.5
    for couleur, texte in LEGENDE:
        page.brut(f"{couleur_pdf(rvb(couleur), 'RG')} 1.6 w 1 J {_n(MARGE * POINT)} "
                  f"{_n((y + 1.1) * POINT)} m {_n((MARGE + 9) * POINT)} {_n((y + 1.1) * POINT)} l S"
                  .encode("ascii"))
        page.texte(MARGE + 12, y, texte, taille=3.4)
        y -= 5.2
    y -= 5
    page.texte(MARGE, y, "Sommaire", taille=4, gras=True)
    y -= 6.5
    for numero, titre, n_page in sommaire:
        page.texte(MARGE, y, f"{numero}" if numero else "", taille=3.4, gras=True)
        page.texte(MARGE + 8, y, titre, taille=3.4)
        page.texte(LARGEUR_PAGE - MARGE, y, f"page {n_page}", taille=3.4, ancre="droite")
        y -= 5


def notice_pdf(contenu: dict, images: dict[str, str]) -> Document:
    """La notice d’un préréglage (le dict de porte.notice.notice) et ses
    images (nom de fichier → SVG) en un PDF A4 : une couverture (couleurs,
    sommaire), l’ouverture du mur, puis une page par sous-étape."""
    mise = Mise(contenu["prereglage"])
    mise.nouvelle_page()
    _ouverture(mise, contenu, images)
    sommaire = [(0, "L’ouverture du mur", 2)]
    for etape in contenu["etapes"]:
        for rang, (facon, sous_etapes) in enumerate(facons_de(etape)):
            page = len(mise.pages) + 2
            if rang == 0:
                sommaire.append((etape["numero"], etape["titre"], page))
            if facon:
                sommaire.append((0, f"    {facon}", page))
            for sous in sous_etapes:
                _sous_etape(mise, etape, sous, images, facon, len(sous_etapes))
    couverture = Page(A4_PORTRAIT)
    _couverture(couverture, contenu, sommaire)
    mise.pages.insert(0, couverture)
    mise.pied(len(mise.pages))
    document = Document()
    document.pages = mise.pages
    return document
