"""Un écrivain PDF vectoriel minimal : des traits et du texte sur des pages A3
(les plans) ou A4 (la notice de montage). Copié d’alektor (plans/alektor/pdf.py).

Les plans se dessinent en millimètres sur le papier, origine en bas à gauche.
La sortie est déterministe octet par octet (nombres arrondis au centième de
point, aucune date, aucune métadonnée, aucune compression) : la CI régénère et
compare avec les PDF commités. Le texte utilise les polices standard Helvetica
(aucune police embarquée) en WinAnsiEncoding : les caractères hors de ce jeu
sont remplacés par un équivalent lisible.

Chaque page s’écrit aussi en SVG (Page.svg), avec les mêmes nombres, en
points : l’aperçu d’un plan que montre le site, aussi déterministe que le PDF.
Le texte y garde ses caractères (UTF-8) et la police Helvetica (ou une
sans empattement voisine).

Pourquoi pas l’export PDF de TechDraw : il demande l’interface graphique de
FreeCAD (absente de freecadcmd et de la CI) et date chaque fichier. TechDraw
calcule les vues (voir porte.dessin) ; ce module ne fait que les écrire.
"""

from __future__ import annotations

import math

POINT = 72 / 25.4  # points par millimètre
A3_PAYSAGE = (420 * POINT, 297 * POINT)
A4_PORTRAIT = (210 * POINT, 297 * POINT)

# Chasses Helvetica (millièmes de corps) de l’espace au tilde ; les lettres
# accentuées prennent celle de leur lettre de base.
_CHASSES = (
    "278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 "
    "556 556 556 556 556 556 556 556 556 556 278 278 584 584 584 556 "
    "1015 667 667 722 722 667 611 778 722 278 500 667 556 833 722 778 "
    "667 778 722 667 611 722 667 944 667 667 611 278 278 278 469 556 "
    "333 556 556 500 556 556 278 556 556 222 222 500 222 833 556 556 "
    "556 556 333 500 278 556 500 722 500 500 500 334 260 334 584"
)
CHASSES = {chr(32 + i): int(c) for i, c in enumerate(_CHASSES.split())}
_BASES = str.maketrans(
    "àâäáãåçéèêëíìîïñóòôöõúùûüýÿÀÂÄÁÃÅÇÉÈÊËÍÌÎÏÑÓÒÔÖÕÚÙÛÜÝ’‘",
    "aaaaaaceeeeiiiinooooouuuuyyAAAAAACEEEEIIIINOOOOOUUUUY''",
)
_REMPLACEMENTS = {"≥": ">=", "≤": "<=", "→": "->", "←": "<-", "≈": "~", "−": "-", "Ω": "ohm",
                  " ": " ", " ": " "}


def _winansi(texte: str) -> str:
    sortie = []
    for c in texte:
        c = _REMPLACEMENTS.get(c, c)
        try:
            c.encode("cp1252")
        except UnicodeEncodeError:
            c = "?"
        sortie.append(c)
    return "".join(sortie)


def largeur_texte(texte: str, taille: float, gras: bool = False) -> float:
    """Largeur approchée d’un texte, dans l’unité de sa taille (corps)."""
    milliemes = sum(CHASSES.get(c.translate(_BASES), 556) for c in _winansi(texte))
    return milliemes * taille / 1000 * (1.06 if gras else 1.0)


def _n(valeur: float) -> str:
    """Un nombre PDF : au centième, sans zéro inutile, jamais « -0 »."""
    texte = f"{round(valeur, 2) + 0.0:.2f}".rstrip("0").rstrip(".")
    return "0" if texte in ("-0", "") else texte


def _chaine(texte: str) -> bytes:
    octets = _winansi(texte).encode("cp1252")
    return b"(" + octets.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(
        b")", b"\\)") + b")"


def _xml(texte: str) -> str:
    return texte.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _gris_svg(gris: float) -> str:
    """Un niveau de gris PDF (0 noir, 1 blanc) en couleur SVG."""
    niveau = round(min(max(gris, 0.0), 1.0) * 255)
    return "#000" if niveau == 0 else f"#{niveau:02x}{niveau:02x}{niveau:02x}"


def _points_svg(points, hauteur: float = A3_PAYSAGE[1]) -> str:
    """(x, y) en mm du papier, origine en bas → points SVG, origine en haut."""
    return " ".join(f"{_n(x * POINT)},{_n(hauteur - y * POINT)}" for x, y in points)


def couleur_pdf(couleur: tuple[float, float, float], operateur: str) -> str:
    """Une couleur RVB (0 à 1) en opérateur PDF : « rg » (remplissage) ou
    « RG » (trait)."""
    return " ".join(_n(c) for c in couleur) + f" {operateur}"


class Page:
    """Une page, A3 paysage par défaut ; coordonnées en millimètres sur le
    papier."""

    def __init__(self, taille: tuple[float, float] = A3_PAYSAGE) -> None:
        self.taille = taille
        self._operations: list[bytes] = []
        self._svg: list[str] = []

    def brut(self, operations: bytes) -> None:
        """Des opérateurs PDF écrits tels quels (en points), encadrés par q…Q :
        la notice y dessine ses images. Ils n’entrent pas dans l’aperçu SVG."""
        self._operations.append(b"q\n" + operations + b"\nQ")

    def trait(self, points, epaisseur: float = 0.25, tirets=None,
              ferme: bool = False, gris: float = 0.0) -> None:
        """Une ligne brisée ; épaisseur et tirets (trait, blanc) en mm."""
        points = list(points)
        if len(points) < 2:
            return
        morceaux = [f"{_n(epaisseur * POINT)} w", f"{_n(gris)} G"]
        if tirets:
            morceaux.append("[" + " ".join(_n(t * POINT) for t in tirets) + "] 0 d")
        else:
            morceaux.append("[] 0 d")
        x, y = points[0]
        morceaux.append(f"{_n(x * POINT)} {_n(y * POINT)} m")
        for x, y in points[1:]:
            morceaux.append(f"{_n(x * POINT)} {_n(y * POINT)} l")
        morceaux.append("s" if ferme else "S")
        self._operations.append(" ".join(morceaux).encode("ascii"))
        balise = "polygon" if ferme else "polyline"
        style = f'stroke="{_gris_svg(gris)}" stroke-width="{_n(epaisseur * POINT)}"'
        if tirets:
            style += ' stroke-dasharray="' + " ".join(_n(t * POINT) for t in tirets) + '"'
        self._svg.append(f'<{balise} points="{_points_svg(points, self.taille[1])}" {style}/>')

    def plein(self, points, gris: float = 0.0) -> None:
        """Un polygone rempli (flèches, repères de niveau)."""
        points = list(points)
        morceaux = [f"{_n(gris)} g"]
        x, y = points[0]
        morceaux.append(f"{_n(x * POINT)} {_n(y * POINT)} m")
        for x, y in points[1:]:
            morceaux.append(f"{_n(x * POINT)} {_n(y * POINT)} l")
        morceaux.append("f")
        self._operations.append(" ".join(morceaux).encode("ascii"))
        self._svg.append(f'<polygon points="{_points_svg(points, self.taille[1])}" '
                         f'fill="{_gris_svg(gris)}" stroke="none"/>')

    def rectangle(self, x, y, largeur, hauteur, epaisseur: float = 0.25) -> None:
        self.trait([(x, y), (x + largeur, y), (x + largeur, y + hauteur),
                    (x, y + hauteur)], epaisseur=epaisseur, ferme=True)

    def texte(self, x, y, texte: str, taille: float = 2.5, ancre: str = "gauche",
              rotation: float = 0.0, gras: bool = False,
              couleur: tuple[float, float, float] | None = None) -> None:
        """Un texte dont la ligne de base passe en (x, y) ; taille en mm
        (hauteur du corps) ; ancre gauche, centre ou droite ; une couleur RVB
        (0 à 1), noir par défaut."""
        decalage = {"gauche": 0.0, "centre": 0.5, "droite": 1.0}[ancre]
        recul = largeur_texte(texte, taille, gras) * decalage
        a = math.radians(rotation)
        cos, sin = math.cos(a), math.sin(a)
        x0, y0 = x - recul * cos, y - recul * sin
        police = "F2" if gras else "F1"
        operation = (
            f"BT /{police} {_n(taille * POINT)} Tf "
            f"{_n(cos)} {_n(sin)} {_n(-sin)} {_n(cos)} {_n(x0 * POINT)} {_n(y0 * POINT)} Tm "
        ).encode("ascii") + _chaine(texte) + b" Tj ET"
        if couleur is not None:
            operation = (b"q " + couleur_pdf(couleur, "rg").encode("ascii") + b" "
                         + operation + b" Q")
        self._operations.append(operation)
        x_svg, y_svg = _points_svg([(x0, y0)], self.taille[1]).split(",")
        attributs = f'x="{x_svg}" y="{y_svg}" font-size="{_n(taille * POINT)}" fill="#000"'
        if gras:
            attributs += ' font-weight="bold"'
        if rotation:
            attributs += f' transform="rotate({_n(-rotation)} {x_svg} {y_svg})"'
        self._svg.append(f"<text {attributs}>{_xml(texte)}</text>")

    def contenu(self) -> bytes:
        return b"0 g 0 G 1 J 1 j\n" + b"\n".join(self._operations) + b"\n"

    def svg(self) -> str:
        """La page en SVG, en points comme le PDF (même cadrage, mêmes traits,
        même ordre), fond blanc ; texte placé comme dans le PDF, par la chasse
        Helvetica."""
        largeur, hauteur = (_n(v) for v in self.taille)
        l_mm, h_mm = (_n(v / POINT) for v in self.taille)
        return "\n".join([
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largeur} {hauteur}" '
            f'width="{l_mm}mm" height="{h_mm}mm">',
            f'<rect width="{largeur}" height="{hauteur}" fill="#fff"/>',
            '<g fill="none" stroke-linecap="round" stroke-linejoin="round" '
            'font-family="Helvetica, Arial, \'Liberation Sans\', sans-serif">',
            *self._svg,
            "</g>",
            "</svg>",
            "",
        ])


class Document:
    """Des pages (A3 paysage par défaut), écrites en un PDF 1.4."""

    def __init__(self) -> None:
        self.pages: list[Page] = []

    def page(self, taille: tuple[float, float] = A3_PAYSAGE) -> Page:
        page = Page(taille)
        self.pages.append(page)
        return page

    def octets(self) -> bytes:
        objets: list[bytes] = []  # objet n° i + 1
        premier = 5
        kids = " ".join(f"{premier + 2 * i} 0 R" for i in range(len(self.pages)))
        objets.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        objets.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(self.pages)} >>"
                      .encode("ascii"))
        for police in ("Helvetica", "Helvetica-Bold"):
            objets.append(f"<< /Type /Font /Subtype /Type1 /BaseFont /{police} "
                          f"/Encoding /WinAnsiEncoding >>".encode("ascii"))
        for i, page in enumerate(self.pages):
            numero = premier + 2 * i
            largeur, hauteur = page.taille
            objets.append(
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {largeur:.2f} {hauteur:.2f}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                f"/Contents {numero + 1} 0 R >>".encode("ascii")
            )
            contenu = page.contenu()
            objets.append(f"<< /Length {len(contenu)} >>\nstream\n".encode("ascii")
                          + contenu + b"endstream")
        sortie = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        decalages = []
        for numero, objet in enumerate(objets, start=1):
            decalages.append(len(sortie))
            sortie += f"{numero} 0 obj\n".encode("ascii") + objet + b"\nendobj\n"
        debut_xref = len(sortie)
        sortie += f"xref\n0 {len(objets) + 1}\n0000000000 65535 f \n".encode("ascii")
        for decalage in decalages:
            sortie += f"{decalage:010d} 00000 n \n".encode("ascii")
        sortie += (f"trailer\n<< /Size {len(objets) + 1} /Root 1 0 R >>\n"
                   f"startxref\n{debut_xref}\n%%EOF\n").encode("ascii")
        return bytes(sortie)
