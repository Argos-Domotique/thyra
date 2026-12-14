"""L’implantation de l’électronique : où se pose chaque composant sur ses deux
cartes à pastilles, à ses vraies cotes, et quels trous relier.

Deux cartes à pastilles au pas de 2,54 mm, et le chargeur à part :

- la **carte principale** (120 × 80) porte les modules, les borniers et les
  petites pièces. Une carte de 9 × 5 cm ne suffit pas : les modules, à leurs
  cotes, couvrent déjà presque toute sa surface ;
- la **carte de la réserve** (90 × 50, recoupée dans une plaque de 100 × 50)
  porte les six supercondensateurs debout ;
- le **chargeur** est un module complet, vissé à côté d’elles.

Chaque carte a son repère (mm) : X vers la droite, Y vers le haut, vue du côté
des composants ; h est la hauteur au-dessus de cette face (négative du côté des
soudures). Un trou se nomme par sa colonne (A à Z, puis AA, AB…, de gauche à
droite) et sa rangée (1 en bas) : « K6 ».

``h`` et l’ordre des broches viennent des fiches citées dans ``source``. Une
cote que personne ne donne le dit (« estimation »). Les liaisons, elles, ne sont
pas écrites ici : elles se lisent dans la liste des modules du schéma
électronique (``modules.json``, rubrique « reseaux »), et ce fichier dit
seulement dans quel trou est chaque broche.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import cached_property

import FreeCAD
import Part

PAS = 2.54
EPAISSEUR_CARTE = 1.6
ENTRETOISE = 10  # mm : les cartes et le chargeur au-dessus de la platine
TROU_VIS = 3.2

EPOXY = "Époxy (carte à pastilles)"
MODULE = "Module électronique (époxy)"
PLASTIQUE = "Polyamide (bornier, support)"
COMPOSANT = "Composant électronique (résine)"
CONDENSATEUR = "Supercondensateur (aluminium gainé)"
CHARGEUR_MATERIAU = "Module chargeur (radiateur aluminium)"


# --- Formes --------------------------------------------------------------------

@dataclass(frozen=True)
class Pave:
    x0: float
    x1: float
    y0: float
    y1: float
    h0: float
    h1: float

    def miroir(self, largeur: float) -> "Pave":
        return Pave(largeur - self.x1, largeur - self.x0, self.y0, self.y1, self.h0, self.h1)

    def solide(self) -> Part.Shape:
        """Le volume dans le repère (X, −h, Y) : celui du modèle."""
        return Part.makeBox(self.x1 - self.x0, self.h1 - self.h0, self.y1 - self.y0,
                            FreeCAD.Vector(self.x0, -self.h1, self.y0))


@dataclass(frozen=True)
class Cylindre:
    """Debout (axe « h »), ou couché selon « x » ou « y » et posé en h0."""
    x: float
    y: float
    h0: float
    diametre: float
    longueur: float
    axe: str = "h"

    @property
    def emprise(self) -> Pave:
        r, l = self.diametre / 2, self.longueur / 2
        if self.axe == "h":
            return Pave(self.x - r, self.x + r, self.y - r, self.y + r, self.h0, self.h0 + self.longueur)
        dx, dy = (l, r) if self.axe == "x" else (r, l)
        return Pave(self.x - dx, self.x + dx, self.y - dy, self.y + dy, self.h0, self.h0 + self.diametre)

    def miroir(self, largeur: float) -> "Cylindre":
        return Cylindre(largeur - self.x, self.y, self.h0, self.diametre, self.longueur, self.axe)

    def solide(self) -> Part.Shape:
        r, l = self.diametre / 2, self.longueur
        if self.axe == "h":
            return Part.makeCylinder(r, l, FreeCAD.Vector(self.x, -self.h0, self.y), FreeCAD.Vector(0, -1, 0))
        h = -(self.h0 + r)
        if self.axe == "x":
            return Part.makeCylinder(r, l, FreeCAD.Vector(self.x - l / 2, h, self.y), FreeCAD.Vector(1, 0, 0))
        return Part.makeCylinder(r, l, FreeCAD.Vector(self.x, h, self.y - l / 2), FreeCAD.Vector(0, 0, 1))


Corps = Pave | Cylindre
Detail = tuple[Corps, str]  # un élément visible et sa teinte (porte.export.TEINTES)


def emprise(corps: Corps) -> Pave:
    return corps if isinstance(corps, Pave) else corps.emprise


def nom_colonne(c: int) -> str:
    """0 → « A », 25 → « Z », 26 → « AA »."""
    lettre = chr(ord("A") + c % 26)
    return lettre if c < 26 else "A" + lettre


@dataclass(frozen=True)
class Point:
    """Une broche : un trou de la carte (colonne, rangée), ou un point du
    module lui-même, hors de la grille (``lieu`` le dit)."""
    x: float
    y: float
    trou: str = ""
    lieu: str = ""

    @property
    def ou(self) -> str:
        return self.trou or self.lieu


@dataclass(frozen=True)
class Composant:
    reference: str  # celle du schéma électronique
    designation: str
    section: str
    materiau: str
    corps: tuple[Corps, ...]
    broches: tuple[tuple[str, Point], ...]  # (numéro de broche du schéma, où elle est)
    cotes: str
    source: str
    etiquette: str = ""
    precision: str = ""  # ce qu’il faut savoir pour le poser dans le bon sens
    lieu: str = ""  # distingue les pièces d’une même référence (les deux supports de U1)
    # Ce qu’on voit d’un module (circuit, puce, connecteurs) : sa forme dans le
    # modèle. ``corps`` reste son enveloppe, celle de la fiche.
    details: tuple[Detail, ...] = ()

    @property
    def nom(self) -> str:
        return f"{self.designation} {self.lieu or self.reference} 1"

    @property
    def volumes(self) -> tuple[Corps, ...]:
        """Toute la place qu’il prend : son enveloppe et ses éléments."""
        return self.corps + tuple(c for c, _ in self.details)

    @property
    def emprise(self) -> Pave:
        b = [emprise(c) for c in self.corps]
        return Pave(min(p.x0 for p in b), max(p.x1 for p in b), min(p.y0 for p in b),
                    max(p.y1 for p in b), min(p.h0 for p in b), max(p.h1 for p in b))

    def points(self, numero: str) -> list[Point]:
        return [p for n, p in self.broches if n == numero]


@dataclass(frozen=True)
class Plaque:
    """Une carte à pastilles : ses cotes, sa grille de trous, ses vis."""
    designation: str
    section: str
    largeur: float
    hauteur: float
    colonnes: int
    rangees: int
    vis: tuple[tuple[float, float], ...]
    source: str
    composants: tuple[Composant, ...] = ()
    # Sur une carte commandée toute faite (porte/commandee.py) : ce que le
    # fabricant a déjà soudé. Il arrive avec elle : ce ne sont pas des pièces.
    soudes: tuple[Composant, ...] = ()
    materiau: str = EPOXY

    @cached_property
    def origine(self) -> tuple[float, float]:
        """Le premier trou, en bas à gauche : la grille est centrée."""
        return ((self.largeur - (self.colonnes - 1) * PAS) / 2,
                (self.hauteur - (self.rangees - 1) * PAS) / 2)

    def xy(self, c: float, r: float) -> tuple[float, float]:
        return self.origine[0] + c * PAS, self.origine[1] + r * PAS

    def trou(self, c: int, r: int) -> Point:
        if not (0 <= c < self.colonnes and 0 <= r < self.rangees):
            raise ValueError(f"trou ({c}, {r}) hors de la {self.designation}")
        return Point(*self.xy(c, r), trou=f"{nom_colonne(c)}{r + 1}")

    @property
    def imprimee(self) -> bool:
        """Un circuit imprimé, nu ou équipé : ses places sont écrites dessus, il
        n’a pas de grille de trous à repérer."""
        return self.colonnes == 0

    @property
    def nom(self) -> str:
        return f"{self.designation} 1"

    def composant(self, nom: str) -> Composant:
        return next(c for c in self.composants if c.nom == nom)

    def points(self, reference: str, numero: str) -> list[Point]:
        return [p for c in self.composants if c.reference == reference for p in c.points(numero)]

    @property
    def epaisseur(self) -> float:
        """De la platine au plus haut composant."""
        return ENTRETOISE + EPAISSEUR_CARTE + max(c.emprise.h1 for c in (*self.composants, *self.soudes))


# --- Sources des cotes ------------------------------------------------------------

GOTRONIC = "https://www.gotronic.fr/art-"
S_PLAQUE = GOTRONIC + "carte-d-essai-ee80120-21096.htm (cotes ; trous comptés sur la photo)"
S_PLAQUE_RESERVE = GOTRONIC + "plaque-d-essais-bcs050-6931.htm (100 × 50, à recouper)"
S_ESP32 = "https://dl.espressif.com/dl/schematics/esp_idf/DXF_ESP32-S3-DevKitC-1_V1.1_20220429.pdf"
S_SUPPORT = GOTRONIC + "connecteur-fh1x24-35649.htm"
S_DRV = "https://github.com/adafruit/Adafruit-DRV8871-Breakout-PCB"
S_INA = "https://github.com/adafruit/Adafruit-INA219-Current-Sensor-PCB"
S_RS485 = GOTRONIC + "convertisseur-uart-vers-rs485-34886.htm"
S_DS3231 = GOTRONIC + "module-rtc-i2c-ds3231-ada3013-24708.htm"
S_POLOLU = "https://www.pololu.com/product/3792"
S_SOT23 = ("https://www.reichelt.com/fr/fr/shop/produit/"
           "adaptateur_sot23-3_ecartement_0_95_mm_pas_2_54_mm-167706")
S_BORNIER = GOTRONIC.replace("art-", "") + "pj2-fiche-technique-bornier-sc02-5-08-49112-1539.pdf"
S_DIP = GOTRONIC.replace("art-", "") + "pj2-dimensions-dip-switch-ds08-07220-548.pdf (longueur : estimation)"
S_RESISTANCE = GOTRONIC + "10-resistances-1-4w-10k-8486-19.htm"
S_100N = GOTRONIC + "condensateur-multicouches-100-nf-3222.htm (pas ; corps : estimation)"
S_100U = GOTRONIC + "condensateur-radial-100uf-25v-3375.htm"
S_PTC = GOTRONIC + "polyswitch-ruef185-11362.htm"
S_1N5822 = "https://diodes.com/datasheet/download/1N5821.pdf"
S_1N4007 = GOTRONIC + "1n4007-107.htm (boîtier DO-41, cotes de la norme)"
S_SUPERCAP = "https://www.tme.eu/fr/details/brp002r8s107fa/supercondensateurs/bigcap/"
S_CHARGEUR = ("https://ja-bots.com/wp-content/uploads/2025/03/ZK-4KX.pdf "
              "(entraxe des trous : estimation)")

# Hauteurs au-dessus de la carte : un module soudé sur ses barrettes est levé
# de l’épaisseur de leur plastique ; le DevKitC-1 est enfiché dans deux supports.
BARRETTE = 2.5
SUPPORT_H = 8.5
LEVE_DS3231 = 3.5  # son porte-pile (3 mm : 7,2 moins le circuit et la puce) est sous lui
BORNIER_H, BORNIER_PROFONDEUR, BORNIER_PAS = 13.5, 7.6, 5.08

_P = Plaque("Carte principale", "Plaque à pastilles 120×80×1,6, pas 2,54", 120, 80, 42, 30,
            ((3, 3), (117, 3), (3, 77), (117, 77)), S_PLAQUE)
_R = Plaque("Carte de la réserve", "Plaque à pastilles 100×50 recoupée à 90×50", 90, 50, 34, 18,
            ((4, 4), (86, 4), (4, 46), (86, 46)), S_PLAQUE_RESERVE)


# --- Composants ---------------------------------------------------------------------

def _f(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def _resistance(plaque: Plaque, reference: str, valeur: str, a, b, dessous: bool = False) -> Composant:
    pa, pb = plaque.trou(*a), plaque.trou(*b)
    axe = "x" if a[1] == b[1] else "y"
    h0 = -EPAISSEUR_CARTE - 2.3 if dessous else 0
    return Composant(
        reference, "Résistance", f"1/4 W, {valeur}", COMPOSANT,
        (Cylindre((pa.x + pb.x) / 2, (pa.y + pb.y) / 2, h0, 2.3, 6.5, axe),),
        (("1", pa), ("2", pb)), "Ø 2,3 × 6,5", S_RESISTANCE,
        precision="côté soudures" if dessous else "")


def _c100n(reference: str, c: int, r: int) -> Composant:
    pa, pb = _P.trou(c, r), _P.trou(c, r + 2)
    return Composant(reference, "Condensateur 100 nF", "Céramique, pas 5,08", COMPOSANT,
                     (Pave(pa.x - 1.25, pa.x + 1.25, (pa.y + pb.y) / 2 - 3, (pa.y + pb.y) / 2 + 3, 0, 6),),
                     (("1", pa), ("2", pb)), "6 × 2,5 × 6 (estimation)", S_100N)


def _bornier(plaque: Plaque, reference: str, numeros: tuple[str, ...], c: int, r: int,
             vertical: bool = False) -> list[Composant]:
    """Des borniers à deux bornes, côte à côte : une pièce par bloc."""
    sortie = []
    for k in range(0, len(numeros), 2):
        trous = [plaque.trou(c, r + 2 * (k + i)) if vertical else plaque.trou(c + 2 * (k + i), r)
                 for i in range(2)]
        x, y = (trous[0].x + trous[1].x) / 2, (trous[0].y + trous[1].y) / 2
        dx, dy = BORNIER_PAS, BORNIER_PROFONDEUR / 2
        if vertical:
            dx, dy = dy, dx
        sortie.append(Composant(
            reference, "Bornier", "À vis, 2 bornes, pas 5,08", PLASTIQUE,
            (Pave(x - dx, x + dx, y - dy, y + dy, 0, BORNIER_H),),
            tuple(zip(numeros[k:k + 2], trous)), "10,2 × 7,6 × 13,5", S_BORNIER,
            lieu=reference if len(numeros) == 2 else f"{reference} bornes {numeros[k]}-{numeros[k + 1]}",
            precision="entrée des fils vers le bord de la carte"))
    return sortie


def _element(x, y, dx, dy, h0, h) -> Pave:
    """Un élément centré en x, y, de dx × dy, posé en h0 et haut de h."""
    return Pave(x - dx / 2, x + dx / 2, y - dy / 2, y + dy / 2, h0, h0 + h)


def _module(reference, designation, section, emprise_xy, broches, h_dessus, cotes, source,
            precision="", en_plus=(), circuit="circuit bleu", elements=(), leve=BARRETTE) -> Composant:
    """Un module du commerce : son circuit, levé de ``leve`` sur ses barrettes,
    et l’enveloppe de ses composants au-dessus. ``elements`` : ce qui le fait
    reconnaître, en (x, y, dx, dy, hauteur, teinte) depuis le coin bas gauche du
    circuit, posé dessus ; leur place est relevée sur la photo du vendeur
    (``source``), au millimètre près."""
    x0, x1, y0, y1 = emprise_xy
    dessus = leve + 1.6
    plaque = Pave(x0, x1, y0, y1, leve, dessus)
    corps = (plaque, Pave(x0 + 2, x1 - 2, y0 + 2, y1 - 2, dessus, dessus + h_dessus), *en_plus)
    trous = [p for _, p in broches if p.trou]
    barrette = Pave(min(p.x for p in trous) - 1.27, max(p.x for p in trous) + 1.27,
                    min(p.y for p in trous) - 1.27, max(p.y for p in trous) + 1.27, 0, leve)
    details = ((plaque, circuit), (barrette, "barrette"),
               *((_element(x0 + x, y0 + y, dx, dy, dessus, h), teinte)
                 for x, y, dx, dy, h, teinte in elements))
    return Composant(reference, designation, section, MODULE, corps, tuple(broches), cotes, source,
                     precision=precision, details=details)


def _esp32() -> list[Composant]:
    """Le DevKitC-1, antenne à gauche, au bord de la carte, loin du métal : son
    connecteur J1 en bas, J3 en haut ; enfiché dans deux supports de 22
    contacts, sous lui la place des petites pièces."""
    rangs = {"J1": 17, "J3": 26}
    broches = [(f"{j}-{k + 1}", _P.trou(k, r)) for j, r in rangs.items() for k in range(22)]
    x0 = _P.xy(0, 0)[0] - 1.4
    y0, y1 = _P.xy(0, 17)[1] - 1.27, _P.xy(0, 26)[1] + 1.27
    ym = (y0 + y1) / 2
    h = SUPPORT_H + BARRETTE
    dessus = h + 1.6
    barrettes = tuple(Pave(x0 + 0.2, x0 + 55.9, *(_P.xy(0, r)[1] + d for d in (-1.2, 1.2)), SUPPORT_H, h)
                      for r in rangs.values())
    details = (
        (Pave(x0, x0 + 62.74, y0, y1, h, dessus), "circuit noir"),
        *((b, "barrette") for b in barrettes),
        (Pave(x0 - 6, x0 + 19.5, ym - 9, ym + 9, dessus, dessus + 0.8), "circuit noir"),  # le module, son antenne
        (Pave(x0 + 1, x0 + 18.5, ym - 8, ym + 8, dessus + 0.8, dessus + 3.1), "métal"),  # son blindage
        *((_element(x0 + 59, ym + d, 7.4, 8.9, dessus, 3.1), "métal") for d in (-6, 6)),  # les deux USB-C
        *((_element(x0 + 49, ym + d, 3.5, 3.5, dessus, 1.8), "métal") for d in (-5, 5)),  # BOOT et RESET
        (_element(x0 + 42.5, ym, 5, 5, dessus, 1), "puce"),  # le convertisseur USB
        (_element(x0 + 29, ym + 1, 3.5, 6.5, dessus, 1.7), "puce"),  # le régulateur
        (_element(x0 + 35, ym - 5, 3.5, 3.5, dessus, 1.5), "connecteur blanc"),  # la LED RGB
    )
    esp32 = Composant(
        "U1", "Module ESP32-S3", "ESP32-S3-DevKitC-1, 62,7×25,4", MODULE,
        (Pave(x0, x0 + 62.74, y0, y1, h, h + 1.6),
         Pave(x0 - 6, x0 + 19.5, ym - 9, ym + 9, h + 1.6, h + 4.7),
         *barrettes),
        tuple(broches), "62,7 × 25,4 ; antenne : 6 de plus", S_ESP32,
        precision="antenne à gauche, au bord de la carte ; broche 3V3 en bas à gauche", details=details)
    supports = [Composant(
        "U1", "Support de l’ESP32", "Barrette femelle 24 contacts, coupée à 22", PLASTIQUE,
        (Pave(*(_P.xy(c, 0)[0] for c in (-0.5, 21.5)), _P.xy(0, r)[1] - 1.27, _P.xy(0, r)[1] + 1.27,
              0, SUPPORT_H),),
        (), "55,9 × 2,5 × 8,5", S_SUPPORT, lieu=lieu, etiquette=lieu,
        precision=f"de {_P.trou(0, r).trou} à {_P.trou(21, r).trou}")
        for lieu, r in (("du bas", rangs["J1"]), ("du haut", rangs["J3"]))]
    return [*supports, esp32]


def _modules() -> list[Composant]:
    def rang(c, r, n, vertical=False, sens=1):
        return [_P.trou(c, r + sens * i) if vertical else _P.trou(c + i, r) for i in range(n)]

    # DRV8871 : barrette à droite, bornier du moteur au bord gauche de la carte.
    in2, in1, vm, gnd = rang(6, 6, 4, vertical=True)
    x1, y0 = in2.x + 2.54, in2.y - 6.35
    x0 = x1 - 24.13
    out2, out1 = (Point(x1 - 20.32, y0 + dy, lieu=f"bornier du module, OUT{n}")
                  for n, dy in ((2, 4.04), (1, 7.54)))
    ilim = [Point(x0 + 14, y0 + 15.5, lieu="pastille de la résistance de limite du module"),
            Point(x0 + 14, y0 + 18.5, lieu="autre pastille de la résistance de limite du module")]
    drv = _module("U2", "Module DRV8871", "Pilote de moteur Adafruit 3190, 24,1×20,3",
                  (x0, x1, y0, y0 + 20.32),
                  [("2", in2), ("1", in1), ("5", vm), ("4", gnd), ("7", out2), ("6", out1),
                   ("3", ilim[0]), ("4", ilim[1])],
                  2, "24,1 × 20,3 ; bornier : 8,5 de haut", S_DRV,
                  "bornier du moteur vers le bord gauche ; ne pas monter celui de l’alimentation",
                  (Pave(x1 - 23.8, x1 - 16.8, y0 + 1.9, y0 + 9.7, BARRETTE + 1.6, BARRETTE + 10.1),),
                  elements=((3.83, 5.8, 7, 7.8, 8.5, "bornier vert"), (11.5, 6, 4, 5, 1.6, "puce")))
    # Son condensateur, rond et debout (Ø et hauteur : estimation).
    drv = replace(drv, details=(*drv.details, (Cylindre(x0 + 9.3, y0 + 15, BARRETTE + 1.6, 6.3, 6), "métal")))
    r3 = Composant("R3", "Résistance", "1/4 W, 220 kΩ", COMPOSANT,
                   (Cylindre(x0 + 14, y0 + 17, BARRETTE + 1.6 + 2, 2.3, 3.9, "y"),),
                   (("1", ilim[0]), ("2", ilim[1])), "Ø 2,3 × 6,5, pattes repliées", S_RESISTANCE,
                   precision="soudée sur le DRV8871, à la place de sa résistance de limite")
    # INA219 : barrette en bas ; son bornier bleu n’est pas monté.
    ina = rang(10, 5, 6)
    x0, y0 = ina[0].x - 6.35, ina[0].y - 2.54
    ina219 = _module("U3", "Module INA219", "Mesure de courant Adafruit 904, 25,4×20,3",
                     (x0, x0 + 25.4, y0, y0 + 20.32), [(str(i + 1), p) for i, p in enumerate(ina)],
                     3.4, "25,4 × 20,3 × 5", S_INA, "barrette en bas ; ne pas monter son bornier",
                     circuit="circuit noir",
                     elements=((2.8, 10.2, 4.5, 6, 3, "connecteur blanc"), (22.6, 10.2, 4.5, 6, 3, "connecteur blanc"),
                               (12.7, 9.5, 3, 3, 1.4, "puce"), (12.7, 14, 6.4, 3.2, 0.7, "céramique")))
    # DS3231 : barrette de 8 en bas, puce dessus. Son porte-pile est dessous (photo
    # du vendeur) : le module se tient plus haut que les autres, pour lui.
    ds = rang(19, 5, 8)
    x0, y0 = ds[0].x - 2.54, ds[0].y - 2.54
    ds3231 = _module("U5", "Module DS3231", "Horloge Adafruit 3013, 22,9×17,8",
                     (x0, x0 + 22.86, y0, y0 + 17.78), [(str(i + 1), p) for i, p in enumerate(ds)],
                     2.6, "22,9 × 17,8 × 7,2", S_DS3231, "barrette en bas, puce dessus, pile CR1220 dessous ; "
                     f"circuit à {_f(LEVE_DS3231)} mm de la carte", leve=LEVE_DS3231,
                     elements=((11.4, 10.2, 7.5, 10.3, 2.6, "puce"),))
    pile = (Cylindre(x0 + 11.4, y0 + 10.5, LEVE_DS3231 - 3, 12.5, 3), "pile")
    ds3231 = replace(ds3231, details=(*ds3231.details, pile))
    # RS-485 Joy-IT : barrette à gauche, VCC en haut ; A, B en bout, à droite.
    rs = rang(25, 25, 4, vertical=True, sens=-1)
    x0, ym = rs[0].x - 1.5, (rs[0].y + rs[3].y) / 2
    bus = [("5", Point(x0 + 44, ym + 4, lieu="pastille A+ du module")),
           ("6", Point(x0 + 44, ym, lieu="pastille B− du module"))]
    rs485 = _module("U4", "Module RS-485", "Joy-IT COM-TTL-RS485, 45×15", (x0, x0 + 45, ym - 7.5, ym + 7.5),
                    [(str(i + 1), p) for i, p in enumerate(rs)] + bus, 1.4, "45 × 15 × 3", S_RS485,
                    "barrette à gauche, VCC en haut", circuit="circuit noir",
                    elements=((9.5, 7.5, 4, 10, 1.4, "puce"), (20, 7.5, 5, 4, 1.4, "puce"),
                              (32, 7.5, 5, 4, 1.4, "puce"), (26, 11.5, 3, 1.6, 0.8, "céramique"),
                              *((44, 3.5 + 4 * i, 1.8, 2.4, 0.1, "métal") for i in range(3))))  # E, B−, A+
    # Abaisseur et transistor : broches à gauche, dans l’ordre du module.
    vout, gnd, vin, shdn = rang(10, 13, 4, vertical=True)
    x0, ym = vout.x - 1.27, (vout.y + shdn.y) / 2
    abaisseur = _module("U6", "Abaisseur 5 V", "Pololu D36V6F5, 12,7×10,2", (x0, x0 + 12.7, ym - 5.08, ym + 5.08),
                        [("1", shdn), ("2", vin), ("3", gnd), ("4", vout)], 1.4, "13 × 10 × 3", S_POLOLU,
                        "SHDN en haut, VOUT en bas", circuit="circuit vert",
                        elements=((9.5, 6.6, 4.4, 4.4, 1.4, "puce"),  # la bobine
                                  (4.6, 7.6, 1.6, 2.9, 1.1, "puce"), (5, 3, 2, 2.5, 1.2, "céramique"),
                                  (8, 2.4, 2, 2.5, 1.2, "céramique"), (10.7, 2.4, 2, 2.5, 1.2, "céramique")))
    g, d, s = rang(1, 13, 3, vertical=True)
    x0 = g.x - 1.27
    transistor = _module("Q1", "Transistor de coupure", "IRLML6402 sur adaptateur SOT-23, 13,2×8,6",
                         (x0, x0 + 13.2, d.y - 4.3, d.y + 4.3), [("1", g), ("2", s), ("3", d)], 1.2,
                         "13,2 × 8,6", S_SOT23, "les trois broches à gauche : S en haut, D, G en bas",
                         circuit="circuit vert",
                         elements=((8.5, 4.3, 1.4, 3, 1.1, "puce"), (6.9, 3.35, 1, 0.5, 0.2, "métal"),
                                   (6.9, 5.25, 1, 0.5, 0.2, "métal"), (10.1, 4.3, 1, 0.5, 0.2, "métal")))
    return [drv, r3, ina219, ds3231, rs485, abaisseur, transistor]


def _puissance() -> list[Composant]:
    f1 = [_P.trou(30, 7), _P.trou(32, 7)]
    d1 = [_P.trou(29, 10), _P.trou(35, 10)]
    d3 = [_P.trou(30, 13), _P.trou(34, 13)]
    c2 = [_P.trou(16, 14), _P.trou(17, 14)]
    dip = [_P.trou(20 + i, 16) for i in range(4)] + [_P.trou(20 + i, 13) for i in range(4)]
    xm = (dip[0].x + dip[3].x) / 2
    ym = (dip[0].y + dip[4].y) / 2

    def deux(points):
        return (("1", points[0]), ("2", points[1]))

    def milieu(points):
        return (points[0].x + points[1].x) / 2, points[0].y

    x, y = milieu(f1)
    return [
        Composant("F1", "Fusible réarmable", "RUEF185, 1,85 A", COMPOSANT,
                  (Pave(x - 6, x + 6, y - 1.6, y + 1.6, 0, 12),), deux(f1),
                  "12 de large (épaisseur et hauteur : estimation)", S_PTC),
        Composant("D1", "Diode Schottky", "1N5822, 3 A", COMPOSANT,
                  (Cylindre(*milieu(d1), 0, 5.3, 9.5, "x"),), deux(d1), "Ø 5,3 × 9,5", S_1N5822,
                  precision="anneau à droite"),
        Composant("D3", "Diode anti-retour", "1N4007, 1 A", COMPOSANT,
                  (Cylindre(*milieu(d3), 0, 2.7, 5.2, "x"),), deux(d3), "Ø 2,7 × 5,2", S_1N4007,
                  precision="anneau à droite"),
        Composant("C2", "Condensateur 100 µF", "Chimique radial, 25 V", COMPOSANT,
                  (Cylindre(*milieu(c2), 0, 7, 12),), deux(c2), "Ø 7 × 12", S_100U,
                  precision="patte + (la plus longue) à gauche"),
        Composant("S5", "Micro-interrupteurs", "DIP à 4 voies", PLASTIQUE,
                  (Pave(xm - 6, xm + 6, ym - 4.9, ym + 4.9, 0, 6.6),),
                  tuple((str(i + 1), p) for i, p in enumerate(dip)), "12 × 9,8 × 6,6", S_DIP,
                  precision="voie 1 à gauche"),
    ]


def _petites_pieces() -> list[Composant]:
    """Sous le DevKitC-1, entre ses deux supports : deux rangs de onze places."""
    bas = (("R7", "100 kΩ"), ("R8", "10 kΩ"), ("R10", "10 kΩ"), ("R12", "10 kΩ"), ("R14", "10 kΩ"),
           ("R15", "330 Ω"), ("R16", "330 Ω"), ("R9", "100 kΩ"), ("R4", "10 kΩ"), ("R5", "10 kΩ"),
           ("R11", "100 kΩ"))
    haut = (("R6", "100 kΩ"), ("R1", "33 kΩ"), ("R2", "10 kΩ"), ("R13", "100 kΩ"), ("R17", "330 Ω"))
    return ([_resistance(_P, r, v, (2 * i, 18), (2 * i, 21)) for i, (r, v) in enumerate(bas)]
            + [_resistance(_P, r, v, (2 * i, 22), (2 * i, 25)) for i, (r, v) in enumerate(haut)]
            + [_c100n(r, 2 * i, 22) for i, r in enumerate(("C1", "C3", "C4", "C5", "C6"), len(haut))])


CELLULE_DIAMETRE, CELLULE_HAUTEUR = 22.4, 45.5


def _reserve() -> list[Composant]:
    """Six cellules debout, en série : de la borne + (en haut à droite) à la
    borne − (en bas à droite), en faisant le tour."""
    places = ((25, 13, 1), (16, 13, 1), (7, 13, 1), (7, 4, -1), (16, 4, -1), (25, 4, -1))
    cellules, resistances = [], []
    for i, (c, r, sens) in enumerate(places):
        plus, moins = _R.trou(c + 2 * sens, r), _R.trou(c - 2 * sens, r)
        numero = 6 - i
        cellules.append(Composant(
            "U8", "Supercondensateur", "BIGCAP 100 F 2,8 V, Ø 22,4×45,5", CONDENSATEUR,
            (Cylindre(*_R.xy(c, r), 0, CELLULE_DIAMETRE, CELLULE_HAUTEUR),),
            ((str(i + 1), plus), (str(i + 2), moins)), "Ø 22,4 × 45,5", S_SUPERCAP,
            lieu=f"cellule {numero}", etiquette=f"cellule {numero}",
            precision=f"patte + en {plus.trou}, − en {moins.trou}"))
        resistances.append(_resistance(_R, f"R{18 + i}", "100 kΩ", (c + 2 * sens, r), (c - 2 * sens, r),
                                       dessous=True))
    return cellules + resistances + _bornier(_R, "J8", ("2", "1"), 32, 7, vertical=True)


QUATRE = ("1", "2", "3", "4")


def _carte_principale() -> Plaque:
    borniers = [b for reference, c in (("J4", 1), ("J6", 9), ("J7", 17), ("J5", 25), ("J1", 33))
                for b in _bornier(_P, reference, QUATRE, c, 1)]
    borniers += _bornier(_P, "J2", QUATRE, 41, 4, vertical=True)
    borniers += _bornier(_P, "J3", ("1", "2"), 41, 12, vertical=True)
    supports_et_esp32 = _esp32()
    return Plaque(_P.designation, _P.section, _P.largeur, _P.hauteur, _P.colonnes, _P.rangees, _P.vis,
                  _P.source, tuple(_petites_pieces() + supports_et_esp32 + borniers + _puissance()
                                   + _modules()))


CARTE_PRINCIPALE = _carte_principale()
CARTE_RESERVE = Plaque(_R.designation, _R.section, _R.largeur, _R.hauteur, _R.colonnes, _R.rangees,
                       _R.vis, _R.source, tuple(_reserve()))
PLAQUES = (CARTE_PRINCIPALE, CARTE_RESERVE)

# Le chargeur ZK-4KX : couché (79 le long de x), vissé par ses quatre coins.
CHARGEUR = (79, 43, 26)
CHARGEUR_VIS = 4  # du bord au trou : estimation, à relever sur le module
CHARGEUR_SECTION = "ZK-4KX, 79×43×26"
# Ce qu’on en voit, l’écran vers le couvercle : la façade de la photo de sa
# notice (S_CHARGEUR), mise à l’échelle de ses 79 × 43 ; épaisseurs estimées.
# h part ici du dos du module.
CHARGEUR_DETAILS: tuple[Detail, ...] = (
    (Pave(0, 79, 0, 43, 0, 18), "gris"),
    (Pave(5.5, 73.5, 5.5, 37.5, 18, 18.5), "circuit noir"),
    (Pave(21, 54, 12, 28, 18.5, 19), "écran"),
    (Cylindre(11.5, 27.5, 18.5, 6, 3), "bouton bleu"),  # SW, en haut
    (Cylindre(11.5, 13.5, 18.5, 6, 3), "bouton bleu"),  # U/I, en bas
    (Pave(24.5, 28.5, 33, 35, 18.5, 18.8), "voyant rouge"),  # CC : le courant est limité
    (Pave(45.5, 49.5, 33, 35, 18.5, 18.8), "voyant vert"),  # ON : la sortie est allumée
    (Cylindre(66, 19.5, 18.5, 14, 7.5), "métal"),  # la molette
)

# --- Le volume que demande l’électronique -------------------------------------------

def blocs(marge: float) -> dict[str, tuple[float, float, float, float]]:
    """Où se pose chaque bloc sur la platine (u, v, largeur, hauteur), depuis
    le coin bas gauche de l’électronique, `marge` entre deux voisins : la carte
    principale à gauche ; à droite, le chargeur, et la réserve au-dessus. Le
    chargeur laisse à sa droite la place d’une vis de la platine."""
    u = CARTE_PRINCIPALE.largeur + marge
    return {
        CARTE_PRINCIPALE.designation: (0, 0, CARTE_PRINCIPALE.largeur, CARTE_PRINCIPALE.hauteur),
        "Chargeur": (u, 0, CHARGEUR[0], CHARGEUR[1]),
        CARTE_RESERVE.designation: (u, CHARGEUR[1] + marge, CARTE_RESERVE.largeur, CARTE_RESERVE.hauteur),
    }


def volume(marge: float) -> tuple[float, float, float]:
    """(largeur, hauteur, profondeur) de toute l’électronique, entretoises
    comprises, sans marge autour."""
    places = blocs(marge).values()
    return (max(u + l for u, _, l, _ in places), max(v + h for _, v, _, h in places),
            max(*(p.epaisseur for p in PLAQUES), ENTRETOISE + CHARGEUR[2]))


# --- Les liaisons --------------------------------------------------------------------

@dataclass(frozen=True)
class Broche:
    """Une broche d’un réseau du schéma."""
    reference: str
    numero: str
    nom: str


@dataclass(frozen=True)
class Liaison:
    """Des broches d’un même réseau à relier entre elles."""
    reseau: str
    broches: tuple[Broche, ...]
    points: tuple[Point, ...] = ()  # sur la carte, dans l’ordre où le fil passe
    texte: str = ""


def _broches(modules: dict) -> dict[str, list[Broche]]:
    return {reseau: [Broche(b["reference"], b["numero"], b["broche"]) for b in liste]
            for reseau, liste in modules["reseaux"].items()}


def _libelle(b: Broche, c: Composant | None = None) -> str:
    """« U3 SCL », « R8 », « J5 FERMÉE », « cellule 6 + » : la broche, en clair."""
    if c is not None and c.designation == "Supercondensateur":
        return f"{c.lieu} {'+' if c.broches[0][0] == b.numero else '−'}"
    if b.reference == "U1":
        return f"U1 {b.nom}"
    if b.reference.startswith("J"):
        return f"{b.reference} {b.nom}"
    if b.nom == b.numero and b.reference[0] in "RCFDS" and b.reference != "S5":
        return b.reference
    return f"{b.reference} {b.nom}"


def _chaine(points: list) -> list:
    """Les points dans l’ordre où un fil les joint au plus court : du plus à
    gauche, toujours le plus proche."""
    reste = sorted(points, key=lambda p: (p[1].x, p[1].y))
    ordre = [reste.pop(0)]
    while reste:
        suivant = min(reste, key=lambda p: (round(math.dist((p[1].x, p[1].y),
                                                            (ordre[-1][1].x, ordre[-1][1].y)), 3),
                                            p[1].x, p[1].y))
        reste.remove(suivant)
        ordre.append(suivant)
    return ordre


# Ce qui se relie dans chaque sous-étape de câblage de la carte principale.
CABLAGES = {
    "alimentation": ("+12V_BORNIER", "0V_BORNIER", "+12V_FUSIBLE", "+12V", "V_CHARGE", "V_RESERVE",
                     "V_MOTEUR", "+5V"),
    "0 V et 3,3 V": ("GND", "+3V3", "+3V3_PERIPH", "ALIM_PERIPH"),
    "moteur, horloge et bus": ("MOTEUR_IN1", "MOTEUR_IN2", "CODEUR_A", "CODEUR_B", "I2C_SCL", "I2C_SDA",
                               "RTC_ALARME", "RS485_TX", "RS485_RX", "RS485_A", "RS485_B"),
    "capteurs et commandes": ("PRESENCE_12V", "REED_FERMEE", "CAPTEUR_FERMEE", "REED_OUVERTE",
                              "CAPTEUR_OUVERTE", "CONTACT_DEBRAYAGE", "DEBRAYEE", "BOUTON_CONTACT",
                              "BOUTON", "LED_ROUGE", "LED_ROUGE_A", "LED_VERTE", "LED_VERTE_A",
                              "LED_BLEUE", "LED_BLEUE_A", "ADRESSE_0", "ADRESSE_1", "ADRESSE_2",
                              "ADRESSE_3"),
}


def liaisons_plaque(plaque: Plaque, modules: dict, reseaux=None) -> list[Liaison]:
    """Les liaisons à souder sur une carte, réseau par réseau : les broches
    qu’il joint et leurs trous, dans l’ordre du fil."""
    sortie = []
    for reseau, broches in _broches(modules).items():
        if reseaux is not None and reseau not in reseaux:
            continue
        places = [(b, p, c) for b in broches for c in plaque.composants if c.reference == b.reference
                  for p in c.points(b.numero)
                  if not p.lieu.startswith(("pastille de la", "autre")) and b.reference != "R3"]
        if len(places) < 2:
            continue
        ordre = _chaine(places)
        texte = " → ".join(f"{_libelle(b, c)} ({p.ou})" for b, p, c in ordre)
        sortie.append(Liaison(reseau, tuple(b for b, _, _ in ordre), tuple(p for _, p, _ in ordre), texte))
    if reseaux is not None:
        sortie.sort(key=lambda l: reseaux.index(l.reseau))
    return sortie


def liaisons_module(modules: dict) -> list[Liaison]:
    """R3, soudée sur le DRV8871 lui-même."""
    r = _broches(modules)
    ilim = tuple(r["DRV_ILIM"])
    gnd = tuple(b for b in r["GND"] if b.reference in ("R3", "U2"))
    return [Liaison("DRV_ILIM", ilim, texte="R3, une patte : pastille ILIM du DRV8871, où était sa résistance de limite"),
            Liaison("GND", gnd, texte="R3, autre patte : l’autre pastille, au 0 V du module (aucun fil)")]


# Les fils qui partent des cartes, par sous-étape de la notice : la pièce du
# schéma, son nom, le bornier où ils vont et celles de ses broches qui y vont
# (toutes si vide).
FILS = {
    "chargeur": (("U7", "chargeur", "J2", ()),),
    "moteur": (("M1", "moteur", "U2", ("1", "2")), ("M1", "codeur", "J4", ("3", "4", "5", "6"))),
    "réserve": (("J8", "carte de la réserve J8", "J3", ()),),
    "contact": (("S3", "contact « débrayée »", "J6", ()),),
    "boîtier": (("S1", "capteur « fermée »", "J5", ()), ("S2", "capteur « ouverte »", "J5", ()),
                ("S4", "bouton", "J6", ()), ("D2", "LED", "J7", ())),
}
# La borne 0 V de chaque fil de retour, quand le bornier en a deux.
RETOURS = {"S1": "2", "S2": "4", "S3": "2", "S4": "4"}


# Les bornes du moteur sur la carte commandée, telles qu’elles y sont imprimées :
# la broche du pilote, la borne de J9.
BORNES_J9 = {"OUT1": "M+", "OUT2": "M-"}


def liaisons_fils(cle: str, modules: dict, commandee: bool = False) -> list[Liaison]:
    """Les fils entre une pièce du boîtier et son bornier, un par broche. Sur la
    carte commandée, les fils du moteur vont à J9, pas au module DRV8871."""
    sortie = []
    for reference, quoi, bornier, numeros in FILS[cle]:
        fils = sorted(((b, reseau, broches) for reseau, broches in _broches(modules).items() for b in broches
                       if b.reference == reference and (not numeros or b.numero in numeros)),
                      key=lambda f: f[0].numero)
        for b, reseau, broches in fils:
            bornes = [x for x in broches if x.reference == bornier]
            if reseau == "GND" and reference in RETOURS:
                bornes = [x for x in bornes if x.numero == RETOURS[reference]]
            borne = bornes[0]
            cote = f"fil {b.numero}" if b.nom == b.numero else b.nom
            if bornier.startswith("J"):
                ou = f"{bornier}, borne {borne.numero} ({borne.nom})"
            elif commandee:
                ou = f"J9, borne {BORNES_J9[borne.nom]}"
            else:
                ou = f"bornier du DRV8871, {borne.nom}"
            sortie.append(Liaison(reseau, (b, borne), texte=f"{quoi}, {cote} → {ou}"))
    return sortie


@dataclass(frozen=True)
class Pose:
    """Où se posent les composants d’un même article : ce que dit le tableau
    sous le plan de la carte."""
    objet: str
    texte: str
    noms: tuple[str, ...]

    @property
    def ligne(self) -> str:
        return f"{self.objet} : {self.texte}"


def poses(plaque: Plaque, noms, modules: dict) -> list[Pose]:
    """Les trous de chaque composant nommé, les articles identiques réunis. Un
    composant à deux pattes dit ses deux trous dans l’ordre du schéma ; un
    module, le premier et le dernier trou de sa barrette."""
    broches = {(b.reference, b.numero): b.nom for l in _broches(modules).values() for b in l}
    groupes: dict[tuple[str, str], list[Composant]] = {}
    for c in plaque.composants:
        if c.nom in noms:
            # Un bornier à quatre bornes : ses deux moitiés sur la même ligne.
            cle = (f"Bornier {c.reference}", "") if c.designation == "Bornier" else (c.designation, c.section)
            groupes.setdefault(cle, []).append(c)
    sortie = []
    for (designation, section), composants in groupes.items():
        precisions = {c.precision for c in composants}
        textes = []
        for c in composants:
            trous = [(n, p) for n, p in c.broches if p.trou]
            bouts = sorted((p for _, p in trous), key=lambda p: (p.y, p.x))
            if c.designation == "Bornier":
                ou = ", ".join(f"borne {n} {broches[c.reference, n]} en {p.trou}"
                               for n, p in sorted(trous, key=lambda t: t[0])) or c.precision
            elif len(trous) == 2:
                ou = f"{trous[0][1].trou} et {trous[1][1].trou}"
            elif trous:
                ou = f"de {bouts[0].trou} à {bouts[-1].trou}"
            else:
                ou = ""
            qui = "" if c.designation == "Bornier" else c.etiquette or c.reference
            if len(precisions) > 1 and c.precision:
                ou = f"{ou}, {c.precision}" if ou else c.precision
            textes.append(f"{qui} {ou}".strip())
        commun = next(iter(precisions)) if len(precisions) == 1 else ""
        textes = list(dict.fromkeys(textes))  # sur un circuit imprimé, les deux moitiés d’un bornier disent la même chose
        if commun in textes:  # un circuit imprimé n’a pas de trous à dire
            commun = ""
        texte = (", " if designation.startswith("Bornier") else " ; ").join(textes) + (f" ({commun})" if commun else "")
        objet = f"{designation} {section.removeprefix('1/4 W, ')}" if designation == "Résistance" else designation
        sortie.append(Pose(objet, texte, tuple(c.nom for c in composants)))
    return sortie


def formes_details(details, largeur: float, x0: float, y_face: float, z0: float, retourner: bool
                   ) -> list[tuple[Part.Shape, str]]:
    """Les éléments (corps, teinte) à leur place dans le modèle : coin bas
    gauche en x0, z0 ; h = 0 en y_face."""
    sortie = []
    for corps, teinte in details:
        solide = (corps.miroir(largeur) if retourner else corps).solide()
        solide.translate(FreeCAD.Vector(x0, y_face, z0))
        sortie.append((solide, teinte))
    return sortie


def reunir(solides: list[Part.Shape]) -> Part.Shape:
    """Des volumes qui se touchent, en une seule forme."""
    return solides[0] if len(solides) == 1 else solides[0].fuse(solides[1:]).removeSplitter()


def formes_plaque(plaque: Plaque, x0: float, z0: float, y_platine: float, retourner: bool
                  ) -> dict[str, tuple[Part.Shape, list[tuple[Part.Shape, str]]]]:
    """Les volumes de la carte et de ses composants, à leur place dans le modèle
    (coin bas gauche en x0, z0 ; la platine en y_platine), chacun avec ses
    éléments colorés s’il en a. Le modèle se retourne en miroir pour une porte
    rangée à gauche : la carte, elle, ne change pas de sens, donc on la retourne
    d’avance (`retourner`)."""
    y_face = y_platine - ENTRETOISE - EPAISSEUR_CARTE

    def place(corps) -> list[tuple[Part.Shape, str]]:
        return formes_details(corps, plaque.largeur, x0, y_face, z0, retourner)

    (carte, _), = place([(Pave(0, plaque.largeur, 0, plaque.hauteur, -EPAISSEUR_CARTE, 0), "")])
    for x, y in plaque.vis:
        carte = carte.cut(Part.makeCylinder(TROU_VIS / 2, EPAISSEUR_CARTE + 2, FreeCAD.Vector(
            x0 + (plaque.largeur - x if retourner else x), y_face - 1, z0 + y), FreeCAD.Vector(0, 1, 0)))
    soudes = [e for c in plaque.soudes for e in place(c.details)]
    elements = [(carte, "circuit vert"), *soudes] if plaque.imprimee else []
    sortie = {plaque.nom: (reunir([carte, *(f for f, _ in soudes)]), elements)}
    for c in plaque.composants:
        elements = place(c.details)
        volumes = elements or place([(corps, "") for corps in c.corps])
        sortie[c.nom] = reunir([f for f, _ in volumes]), elements
    return sortie
