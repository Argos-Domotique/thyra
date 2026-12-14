"""La carte commandée toute faite : deux circuits imprimés, **leur seule source**.

Les mêmes fonctions que les cartes à pastilles (``carte.py``), mais chaque
module y est remplacé par sa puce. Ce qui ne doit pas changer d’une version à
l’autre n’est pas réécrit : les borniers, les broches de l’ESP32, les rappels,
les filtres et les pièces du boîtier viennent de ``carte.composant``. Ce fichier
ajoute les puces, l’empreinte et la place de chaque pièce, les pistes de
puissance et l’article du catalogue du fabricant.

Repère de chaque carte, celui de ``modele/porte/carte.py`` : X vers la droite,
Y vers le haut, en mm, depuis le coin bas gauche vu du côté des composants.

Aucune de ces cartes n’a été commandée ni essayée (version ``essai-porte``).
"""

from __future__ import annotations

from dataclasses import dataclass

import carte
from carte import Broche, Composant, Consommation

PAS = 2.54
DATE_RELEVE = "2026-12-13"
CATALOGUE = "https://jlcpcb.com/partdetail/"


# --- Le catalogue du fabricant -------------------------------------------------

@dataclass(frozen=True)
class Article:
    """Un article du catalogue de JLCPCB, relevé à ``DATE_RELEVE``."""
    code: str
    modele: str
    boitier: str
    stock: int
    base: bool = False  # « basic » : déjà sur ses machines, sans supplément
    a_acheter_avant: bool = False  # en stock, mais à payer d’abord pour pouvoir le choisir

    @property
    def page(self) -> str:
        return CATALOGUE + self.code


ARTICLES: dict[str, Article] = {
    "10k": Article("C25804", "0603WAF1002T5E", "0603", 45719877, True),
    "100k": Article("C25803", "0603WAF1003T5E", "0603", 18261676, True),
    "33k": Article("C4216", "0603WAF3302T5E", "0603", 2166242, True),  # relevé le 14 décembre 2026
    "330": Article("C23138", "0603WAF3300T5E", "0603", 2186963, True),
    "4k7": Article("C23162", "0603WAF4701T5E", "0603", 18603190, True),
    "19k1": Article("C22897", "0603WAF1912T5E", "0603", 199617),
    "220k": Article("C17956", "1206W4F2203T5E", "1206", 109859),
    "0R1 2W": Article("C2962787", "HoLLR2512-2W-100mR-1%", "2512", 13423),
    "8R2 2W": Article("C876264", "RC2512FK-7W8R2L", "2512", 7590),
    "100n": Article("C14663", "CC0603KRX7R9BB104", "0603", 37449719, True),
    "33n": Article("C21117", "CL10B333KB8NNNC", "0603", 804079, True),
    "10µ 25V": Article("C15850", "CL21A106KAYNNNE", "0805", 8949864, True),
    "22µ 25V": Article("C12891", "CL31A226KAHNNNE", "1206", 2636808, True),
    "100µ 25V": Article("C2836443", "RVT100UF25V67RV0011", "SMD D6,3×7,7", 26654),
    "6µ8": Article("C57254", "SWPA6045S6R8MT", "SMD 6×6", 21175),
    "Fusible réarmable 2 A": Article("C20812", "SMD1812P200TF16", "1812", 20343),
    "SS34": Article("C8678", "SS34", "SMA", 1535424, True),
    "1N4007": Article("C95872", "M7", "SMA", 4583212, True),
    "PSM712": Article("C32677", "PSM712-LF-T7", "SOT-23", 145563, True),
    "IRLML6402": Article("C2593", "IRLML6402TRPBF", "SOT-23", 17308),
    "AO3400A": Article("C20917", "AO3400A", "SOT-23", 1411921, True),
    "XC61CC2502": Article("C216610", "XC61CC2502MR-G", "SOT-23", 2565),
    "DRV8871": Article("C75864", "DRV8871DDAR", "SO-8-EP", 8458),
    "INA219": Article("C138706", "INA219AIDR", "SOIC-8", 8018),
    "THVD1406": Article("C5215918", "THVD1406DR", "SOIC-8", 13840),
    "DS3231M": Article("C107410", "DS3231MZ+TRL", "SOIC-8", 23449),
    "TPS62933": Article("C3200405", "TPS62933DRLR", "SOT-583", 17735),
    "Support de pile CR1220": Article("C238097", "Keystone 3000", "CMS", 5179),
    "Micro-interrupteurs d’adresse ×4": Article("C99418", "DSWB04LHGET", "traversant, pas 2,54", 54529),
    "Barrette femelle 22": Article("C46595983", "PM254V-11-22-H85", "traversant, pas 2,54", 396),
    "Bornier 4": Article("C2915641", "DB128V-5.08-4P-GN-S", "traversant, pas 5,08", 48625),
    "Bornier 2": Article("C2915639", "DB128V-5.08-2P-GN-S", "traversant, pas 5,08", 10429),
    # Sa fiche l’annonce soudable, mais l’assemblage refuse de le choisir : « This
    # part was removed from our assembly library ». Il faut l’acheter avant.
    "Supercondensateur 100 F": Article("C2891382", "CXP-3R0107R-TW-S1", "traversant, Ø 22 × 45, pas 10", 174,
                                       a_acheter_avant=True),
}

# Ce que le fabricant ne pose pas, et pourquoi.
A_LA_MAIN: dict[str, tuple[dict, ...]] = {
    "principale": (
        {"quoi": "ESP32-S3 DevKitC-1", "references": ["U1"],
         "geste": "à enficher dans P1 et P2, antenne au bord de la carte", "soudure": False,
         "raison": "carte du commerce, remplaçable ; retirer d’abord sa LED d’alimentation"},
        {"quoi": "Pile CR1220", "references": ["BT1"],
         "geste": "à glisser dans son support, le + vers le haut", "soudure": False,
         "raison": "le fabricant ne pose pas de pile"},
    ),
    "reserve": (),
}


# --- Composants et places --------------------------------------------------------

@dataclass(frozen=True)
class Piece:
    """Un composant, et ce qu’en fait le circuit imprimé."""
    composant: Composant
    empreinte: str = ""      # vide : hors de la carte, au bout d’un fil ou enfiché
    x: float = 0.0           # l’origine de l’empreinte
    y: float = 0.0
    angle: float = 0.0       # degrés, sens direct, vu du dessus
    dessous: bool = False
    article: str = ""        # clé de ARTICLES ; vide : posé à la main
    hauteur: float = 0.0     # mm au-dessus de sa face
    nom_visible: bool = True

    @property
    def reference(self) -> str:
        return self.composant.reference

    def reseau(self, pastille: str) -> str | None:
        return next((b.reseau for b in self.composant.broches if b.numero == pastille), None)


@dataclass(frozen=True)
class Piste:
    """Une piste tracée ici, pour le courant ; les autres viennent du routeur."""
    reseau: str
    couche: str  # « F.Cu » (dessus) ou « B.Cu » (dessous)
    largeur: float
    points: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class Traversee:
    reseau: str
    x: float
    y: float
    diametre: float = 0.8
    percage: float = 0.4


@dataclass(frozen=True)
class Plan:
    """Un plan de cuivre, rempli par KiCad autour des pistes."""
    reseau: str
    couches: tuple[str, ...]
    contour: tuple[tuple[float, float], ...]
    priorite: int = 0


@dataclass(frozen=True, eq=False)
class Circuit:
    nom: str           # celui des fichiers
    titre: str
    remplace: str      # la carte à pastilles dont il prend la place
    largeur: float
    hauteur: float
    vis: tuple[tuple[float, float], ...]
    pieces: tuple[Piece, ...]
    blocs: dict        # mise en page du schéma, voir kicad.BLOCS
    pistes: tuple[Piste, ...] = ()
    traversees: tuple[Traversee, ...] = ()
    plans: tuple[Plan, ...] = ()
    sans_cuivre: tuple[tuple[float, float, float, float], ...] = ()  # x0, y0, x1, y1
    textes: tuple[tuple[str, float, float, float, float], ...] = ()  # texte, x, y, taille, angle (dessus)
    textes_dessous: tuple[tuple[str, float, float, float, float], ...] = ()  # les mêmes, lus carte retournée
    notes: tuple[str, ...] = ()
    dossier: str = "commandee"  # où vit son projet KiCad

    @property
    def sur_carte(self) -> tuple[Piece, ...]:
        return tuple(p for p in self.pieces if p.empreinte)

    def piece(self, reference: str) -> Piece:
        return next(p for p in self.pieces if p.reference == reference)


def _puce(reference, valeur, role, bloc, *broches, note="") -> Composant:
    """Broches : (nom, réseau[, côté]), numérotées dans l’ordre du boîtier."""
    return Composant(reference, valeur, role, "module", bloc, carte._broches(*broches), note=note)


_dipole = carte._dipole


def _diode(reference: str, valeur: str) -> Composant:
    """La diode du schéma à la main ; l’empreinte numérote la cathode 1."""
    c = carte.composant(reference)
    anode, cathode = (b.reseau for b in c.broches)
    return _dipole(reference, valeur, c.role, "DK", c.bloc, cathode, anode)


def _avec(c: Composant, valeur: str = "", bloc: str = "") -> Composant:
    return Composant(c.reference, valeur or c.valeur, c.role, c.forme, bloc or c.bloc, c.broches)


R0603, C0603 = "R_0603_1608Metric", "C_0603_1608Metric"
C0805, C1206 = "C_0805_2012Metric", "C_1206_3216Metric"
R2512, SOIC8, SOT23 = "R_2512_6332Metric", "SOIC-8_3.9x4.9mm_P1.27mm", "SOT-23"
BORNIERS = {2: "Bornier_DB128V-5.08-2P", 4: "Bornier_DB128V-5.08-4P"}
BORNIER_H = 14.0
BARRETTE_H = 8.5  # les pièces placées sous l’ESP32 doivent être plus basses


def _r(reference, x, y, angle=0, composant=None, dessous=False) -> Piece:
    c = composant or carte.composant(reference)
    return Piece(c, R0603, x, y, angle, dessous, c.valeur, 0.55, nom_visible=False)


def _c(reference, x, y, angle=0, composant=None) -> Piece:
    c = composant or carte.composant(reference)
    empreinte, hauteur = {"10µ 25V": (C0805, 1.45), "22µ 25V": (C1206, 1.8)}.get(c.valeur, (C0603, 0.95))
    return Piece(c, empreinte, x, y, angle, False, c.valeur, hauteur, nom_visible=False)


def _bornier(reference, x, y, angle=0, composant=None, empreinte="") -> Piece:
    """``x``, ``y`` : le milieu du bornier."""
    c = composant or carte.composant(reference)
    n = len(c.broches)
    return Piece(c, empreinte or BORNIERS[n], x, y, angle, article=f"Bornier {n}",
                 hauteur=BORNIER_H)


# --- Carte principale ---------------------------------------------------------------

# Les deux barrettes où s’enfiche l’ESP32 : broche par broche, celles de la DevKitC-1,
# aux mêmes trous que sur la carte à pastilles.
X_BARRETTE, Y_P1, Y_P2 = 7.93, 46.35, 69.21


def _barrette(reference: str, connecteur: str, y: float) -> Piece:
    broches = tuple(Broche(b.numero.removeprefix(f"{connecteur}-"), b.nom, b.reseau, b.cote)
                    for b in carte.composant("U1").broches if b.numero.startswith(f"{connecteur}-"))
    c = Composant(reference, f"Barrette femelle 22 ({connecteur})",
                  f"Barrette où s’enfiche le connecteur {connecteur} de la DevKitC-1", "module", "ESP32-S3", broches)
    return Piece(c, "Barrette_femelle_1x22_P2.54mm", X_BARRETTE + 10.5 * PAS, y,
                 article="Barrette femelle 22", hauteur=BARRETTE_H)


def _principale() -> tuple[Piece, ...]:
    alim, mot, bus = "Alimentation", "Moteur", "Bus et horloge"
    c = carte.composant
    y = 5.71  # le rang des borniers du bas
    pieces = (
        # Borniers : ceux de la carte à pastilles, à leur place à 3 mm près (leur
        # corps est plus large), l’entrée des fils vers le bord.
        _bornier("J4", 16.88, y), _bornier("J6", 37.71, y), _bornier("J7", 58.73, y), _bornier("J5", 79.75, y),
        _bornier("J1", 100.77, y), _bornier("J2", 112.07, 22.55, 90), _bornier("J3", 112.07, 38.79, 90),
        _bornier("J9", 5.5, 17.85, 270, _puce(
            "J9", "Bornier du moteur", "Bornier : les deux fils du moteur (sur la carte à pastilles, "
            "le bornier du module DRV8871)", mot, ("OUT1", "MOTEUR_OUT1"), ("OUT2", "MOTEUR_OUT2"))),
        _barrette("P1", "J1", Y_P1), _barrette("P2", "J3", Y_P2),

        # Entrée 12 V
        Piece(_avec(c("F1"), "Fusible réarmable 2 A"), "Fuse_1812_4532Metric", 96.5, 14.93,
              article="Fusible réarmable 2 A", hauteur=1.5, nom_visible=False),
        Piece(_diode("D1", "SS34"), "D_SMA", 103.1, 14.93, 180, article="SS34", hauteur=2.4, nom_visible=False),
        Piece(_diode("D3", "1N4007"), "D_SMA", 103.8, 28.3, 270, article="1N4007", hauteur=2.4, nom_visible=False),
        _r("R1", 98, 18.6, 180), _r("R2", 18, 63.5, 90), _c("C1", 20.6, 63.5, 90),

        # Abaisseur 5 V (fiche TI SLUSEA4D, figure 10-1)
        Piece(_puce("U6", "TPS62933", "Abaisseur 12 → 5 V à faible courant de repos (12 µA) : alimente la "
                    "DevKitC-1 (sa broche 5V)", alim,
                    ("RT", None), ("EN", None), ("VIN", "V_RESERVE"), ("GND", "GND"),
                    ("SW", "5V_SW", "droite"), ("BST", "5V_BST", "droite"), ("SS", "5V_SS", "droite"),
                    ("FB", "5V_FB", "droite"), note="RT libre : 500 kHz ; EN libre : toujours en marche"),
              "SOT-583-8", 78, 26, article="TPS62933", hauteur=0.6, nom_visible=False),
        _c("C10", 73.6, 25.5, 270, _dipole("C10", "10µ 25V", "Abaisseur : entrée", "C", alim, "V_RESERVE", "GND")),
        _c("C11", 75.9, 25.5, 270, _dipole("C11", "100n", "Abaisseur : entrée, au plus près", "C", alim,
                                           "V_RESERVE", "GND")),
        _c("C12", 79.9, 29.2, 0, _dipole("C12", "100n", "Abaisseur : amorçage", "C", alim, "5V_BST", "5V_SW")),
        _c("C13", 84.6, 30.4, 0, _dipole("C13", "33n", "Abaisseur : démarrage en ≈ 5 ms", "C", alim, "5V_SS", "GND")),
        Piece(_dipole("L1", "6µ8", "Abaisseur : bobine", "L", alim, "5V_SW", "+5V"),
              "L_Sunlord_SWPA6045S", 82.9, 24.6, article="6µ8", hauteur=4.5, nom_visible=False),
        _c("C14", 89.4, 26.2, 0, _dipole("C14", "22µ 25V", "Abaisseur : sortie", "C", alim, "+5V", "GND")),
        _c("C15", 89.4, 23.2, 0, _dipole("C15", "22µ 25V", "Abaisseur : sortie", "C", alim, "+5V", "GND")),
        _r("R25", 78.2, 36.2, 0, _dipole("R25", "100k", "Abaisseur : réglage du 5 V, haut", "R", alim, "+5V", "5V_FB")),
        _r("R26", 78.2, 34.4, 180, _dipole("R26", "19k1", "Abaisseur : réglage du 5 V, bas", "R", alim, "5V_FB", "GND")),

        # Moteur
        Piece(_puce("U2", "DRV8871", c("U2").role, mot,
                    ("GND", "GND"), ("IN2", "MOTEUR_IN2"), ("IN1", "MOTEUR_IN1"), ("ILIM", "DRV_ILIM"),
                    ("VM", "V_MOTEUR", "droite"), ("OUT1", "MOTEUR_OUT1", "droite"), ("PGND", "GND", "droite"),
                    ("OUT2", "MOTEUR_OUT2", "droite"), ("EP", "GND", "droite")),
              "Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias", 21, 17.85, 180, article="DRV8871", hauteur=1.7),
        # Plus grande que les autres : elle se change au fer, quand l’essai calibre la force.
        Piece(c("R3"), "R_1206_3216Metric", 27.6, 21.4, 90, article="220k", hauteur=0.65),
        Piece(c("C2"), "CP_Elec_6.3x7.7", 14, 27, 180, article="100µ 25V", hauteur=7.7, nom_visible=False),
        _c("C7", 15.6, 22.2, 180, _dipole("C7", "100n", "Pilote du moteur : découplage", "C", mot, "V_MOTEUR", "GND")),
        _c("C8", 22.5, 23.5, 0, _dipole("C8", "10µ 25V", "Pilote du moteur : découplage", "C", mot, "V_MOTEUR", "GND")),
        Piece(_dipole("R24", "0R1 2W", "Shunt de l’INA219, 0,1 Ω comme sur le module", "R", mot,
                      "V_MOTEUR", "V_RESERVE"), R2512, 26, 31, article="0R1 2W", hauteur=0.8, nom_visible=False),
        Piece(_puce("U3", "INA219", c("U3").role, mot,
                    ("A1", "GND"), ("A0", "GND"), ("SDA", "I2C_SDA"), ("SCL", "I2C_SCL"),
                    ("VS", "+3V3", "droite"), ("GND", "GND", "droite"), ("IN−", "V_MOTEUR", "droite"),
                    ("IN+", "V_RESERVE", "droite"), note="A0 et A1 au 0 V : adresse 0x40, celle du module"),
              SOIC8, 35.6, 24.2, 90, article="INA219", hauteur=1.75),
        _c("C9", 41, 25.6, 90, _dipole("C9", "100n", "INA219 : découplage", "C", mot, "+3V3", "GND")),
        _r("R4", 26.6, 13.7), _r("R5", 26.6, 15.4),
        Piece(c("Q1"), SOT23, 12.5, 40, article="IRLML6402", hauteur=1.1, nom_visible=False),
        _r("R6", 17, 40),

        # Bus et horloge
        Piece(_puce("U4", "THVD1406", c("U4").role, bus,
                    ("R", "RS485_RX"), ("/RE", "+3V3_PERIPH"), ("SHDN", "+3V3_PERIPH"), ("D", "RS485_TX"),
                    ("GND", "GND", "droite"), ("A", "RS485_A", "droite"), ("B", "RS485_B", "droite"),
                    ("VCC", "+3V3_PERIPH", "droite"),
                    note="/RE et SHDN au 3,3 V : le sens se gère seul ; 120 Ω entre A et B sur la dernière porte "
                         "du bus seulement"),
              SOIC8, 97, 23.6, article="THVD1406", hauteur=1.75),
        _c("C16", 97, 29, 0, _dipole("C16", "100n", "RS-485 : découplage", "C", bus, "+3V3_PERIPH", "GND")),
        Piece(_puce("D4", "PSM712", "Protège le bus des surtensions venues du câble", bus,
                    ("A", "RS485_A"), ("B", "RS485_B"), ("0V", "GND", "droite")),
              SOT23, 103.6, 19.2, article="PSM712", hauteur=1.1, nom_visible=False),
        Piece(_puce("U5", "DS3231M", "Horloge DS3231 sur pile CR1220 : heure et alarme du crépuscule", bus,
                    ("32K", None), ("VCC", "+3V3"), ("SQW", "RTC_ALARME"), ("RST", None),
                    ("GND", "GND", "droite"), ("VBAT", "PILE", "droite"), ("SDA", "I2C_SDA", "droite"),
                    ("SCL", "I2C_SCL", "droite"), note="adresse 0x68, mêmes registres que le DS3231 du module"),
              SOIC8, 79, 47.5, article="DS3231M", hauteur=1.75),
        _c("C17", 74, 43.6, 90, _dipole("C17", "100n", "Horloge : découplage", "C", bus, "+3V3", "GND")),
        Piece(_puce("BT1", "Support de pile CR1220", "Pile de l’horloge", bus,
                    ("+", "PILE"), ("−", "GND", "droite")),
              "BatteryHolder_Keystone_3000_1x12mm", 92, 60, article="Support de pile CR1220", hauteur=4.1),
        _r("R27", 41.5, 42.4, 90, _dipole("R27", "4k7", "I²C, données : rappel (il était sur les modules)", "R", bus,
                                         "+3V3", "I2C_SDA")),
        _r("R28", 44.5, 42.4, 90, _dipole("R28", "4k7", "I²C, horloge : rappel (il était sur les modules)", "R", bus,
                                         "+3V3", "I2C_SCL")),

        # Commandes et capteurs
        _r("R11", 31, 13.7), _r("R12", 31, 15.5), _c("C5", 31, 17.3),
        _r("R13", 40.5, 13.7), _r("R14", 40.5, 15.5), _c("C6", 40.5, 17.3),
        _r("R15", 51.1, 14.4, 270), _r("R16", 56.2, 14.4, 270), _r("R17", 61.3, 14.4, 270),
        _r("R7", 72.2, 13.6), _r("R8", 72.2, 15.4), _c("C3", 72.2, 17.2),
        _r("R9", 82.3, 13.6), _r("R10", 82.3, 15.4), _c("C4", 82.3, 17.2),
        Piece(c("S5"), "SW_DIP_SPSTx04_Slide_9.78x12.34mm_W7.62mm_P2.54mm", 58.73, 35.5, 90,
              article="Micro-interrupteurs d’adresse ×4", hauteur=6.6),
    )
    # Au bout d’un fil, ou enfiché : les pièces du boîtier sont les mêmes.
    return pieces + tuple(Piece(c(r)) for r in ("U1", "U7", "M1", "S1", "S2", "S3", "S4", "D2"))


PRINCIPALE = Circuit(
    "principale", "Thyra : carte principale, commandée toute faite", "Carte principale", 120, 80,
    ((3, 3), (117, 3), (3, 77), (117, 77)), _principale(),
    blocs={
        "Alimentation": (15.24, 20.32, 2, 45.72),
        "ESP32-S3": (106.68, 20.32, 2, 55.88),
        "Moteur": (218.44, 20.32, 1, 66.04),
        "Bus et horloge": (284.48, 20.32, 1, 60.96),
        "Commandes et capteurs": (345.44, 20.32, 1, 60.96),
    },
    pistes=(
        # 12 V : du câble au bornier du chargeur, par le fusible et la diode.
        Piste("+12V_BORNIER", "F.Cu", 2.2, ((93.15, 5.71), (93.15, 13.72), (94.36, 14.93))),
        Piste("+12V_FUSIBLE", "F.Cu", 2.2, ((98.64, 14.93), (101.1, 14.93))),
        Piste("+12V", "F.Cu", 2.2, ((105.1, 14.93), (112.07, 14.93))),
        Piste("0V_BORNIER", "B.Cu", 2.2, ((98.23, 5.71), (98.23, 17), (101.24, 20.01), (112.07, 20.01))),
        # Du chargeur à la réserve.
        Piste("V_CHARGE", "F.Cu", 1.5, ((112.07, 25.09), (105.01, 25.09), (103.8, 26.3))),
        Piste("V_RESERVE", "F.Cu", 1.5, ((103.8, 30.3), (109.75, 36.25), (112.07, 36.25))),
        Piste("GND", "B.Cu", 1.5, ((112.07, 30.17), (115.2, 33.3), (115.2, 38.2), (112.07, 41.33))),
        # De la réserve au pilote du moteur par le shunt, et retour.
        Piste("V_RESERVE", "B.Cu", 1.5, ((112.07, 36.25), (106.82, 31), (31, 31))),
        Piste("V_RESERVE", "F.Cu", 2.4, ((28.96, 31), (32.2, 31))),
        Piste("GND", "B.Cu", 1.5, ((112.07, 41.33), (109.53, 41.33), (101.2, 33), (26, 33), (21, 28), (21, 17.85))),
        Piste("GND", "F.Cu", 0.6, ((18.3, 17.215), (21, 17.215))),
        Piste("V_MOTEUR", "F.Cu", 1.5, ((23.04, 31), (19.04, 27), (16.7, 27))),
        Piste("V_MOTEUR", "F.Cu", 1, ((19.04, 27), (18.3, 26.26), (18.3, 19.755))),
        Piste("V_MOTEUR", "F.Cu", 0.8, ((18.3, 23.5), (21.55, 23.5))),
        Piste("V_MOTEUR", "F.Cu", 0.6, ((18.3, 22.2), (16.4, 22.2))),
        Piste("MOTEUR_OUT1", "F.Cu", 1, ((18.3, 18.485), (7.405, 18.485), (5.5, 20.39))),
        Piste("MOTEUR_OUT2", "F.Cu", 1, ((18.3, 15.945), (6.135, 15.945), (5.5, 15.31))),
        # De la réserve à l’abaisseur, et sa sortie.
        Piste("V_RESERVE", "F.Cu", 1, ((73.6, 31), (73.6, 26.45))),
        Piste("V_RESERVE", "F.Cu", 0.6, ((73.6, 26.45), (75.9, 26.45))),
        Piste("V_RESERVE", "F.Cu", 0.3, ((75.9, 26.325), (75.9, 25.75), (77.26, 25.75))),
        Piste("GND", "F.Cu", 0.3, ((75.9, 24.675), (75.9, 25.25), (77.26, 25.25))),
        Piste("GND", "F.Cu", 0.8, ((73.6, 24.55), (75.9, 24.55))),
        Piste("5V_SW", "F.Cu", 0.3, ((78.74, 25.25), (80.65, 25.25))),
        Piste("+5V", "F.Cu", 1, ((85.15, 26.2), (87.92, 26.2))),
        Piste("+5V", "F.Cu", 1, ((85.15, 23.2), (87.92, 23.2))),
    ),
    traversees=(
        *(Traversee("V_RESERVE", x, y) for x in (31, 32.2) for y in (30.5, 31.5)),
        Traversee("V_RESERVE", 73.1, 31), Traversee("V_RESERVE", 74.1, 31),
        Traversee("GND", 73, 22.9), Traversee("GND", 74.2, 22.9),
    ),
    plans=(
        Plan("GND", ("F.Cu", "B.Cu"), ((0.5, 0.5), (119.5, 0.5), (119.5, 79.5), (0.5, 79.5))),
    ),
    sans_cuivre=((0.0, 47.8, 6.4, 67.8),),  # sous l’antenne de l’ESP32
    textes=(
        *((t, x, 11.6, 0.9, 0) for t, x in (
            ("J4", 6.9), ("VCC", 9.6), ("0V", 14.45), ("A", 19.53), ("B", 24.61),
            ("J6", 27.1), ("DEBR", 30.5), ("0V", 35.17), ("BOUT", 40.25), ("0V", 45.33),
            ("J7", 48.6), ("R", 51.11), ("G", 56.19), ("B", 61.27), ("K", 66.35),
            ("J5", 69), ("FERM", 72.5), ("0V", 77.21), ("OUV", 82.29), ("0V", 87.37),
            ("J1", 90), ("12V", 93.15), ("0V", 98.23), ("A", 103.31), ("B", 108.39))),
        *((t, 118.65, y, 0.9, 90) for t, y in (
            ("IN+", 14.93), ("IN-", 20.01), ("OUT+", 25.09), ("OUT-", 30.17), ("RES+", 36.25), ("RES-", 41.33))),
        ("J2", 105.4, 21.9, 0.9, 0), ("J3", 105.4, 42.6, 0.9, 0),
        ("M+", 12.4, 20.6, 0.9, 0), ("M-", 12.4, 14.2, 0.9, 0), ("J9", 12.4, 12.9, 0.9, 0),
        ("antenne", 4.8, 44, 0.9, 0),
        ("Thyra - carte principale", 92, 74.5, 1.5, 0),
        ("0V du cable et GND : ne jamais les relier", 92, 72, 0.9, 0),
    ),
    notes=(
        "L’ESP32-S3 DevKitC-1 (U1) s’enfiche dans P1 et P2 ; les pièces du boîtier sont au bout d’un fil.",
        "Le 0 V du câble (0V_BORNIER) et celui de la carte (GND) ne se joignent que dans le chargeur U7.",
        "I²C : INA219 en 0x40, DS3231 en 0x68. Adresse Modbus = valeur des micro-interrupteurs + 1.",
    ),
)


# --- Carte de la réserve -----------------------------------------------------------------

# Le centre de chaque cellule et le côté de sa patte + (1 : à droite), dans
# l’ordre de la carte à pastilles : de la borne + (cellule 6) à la borne −
# (cellule 1). Écartées de 23,6 mm : le Ø 22 de la fiche peut faire 23,5.
CELLULES = {6: (67.1, 36.8, 1), 5: (43.5, 36.8, 1), 4: (19.9, 36.8, 1),
            3: (19.9, 13.2, -1), 2: (43.5, 13.2, -1), 1: (67.1, 13.2, -1)}
PATTES = 5.0  # du centre à une patte (pas de 10 mm)
CELLULE_H = 47  # au plus : 45 ± 2
CELLULE_DIAMETRE, CELLULE_DIAMETRE_MAX = 22.0, 23.5


def noeuds(k: int) -> tuple[str, str]:
    """Les réseaux du + et du − de la cellule k."""
    return "V_RESERVE" if k == 6 else f"RESERVE_{k}", "GND" if k == 1 else f"RESERVE_{k - 1}"


def _cellule(k: int) -> list[Piece]:
    """Une cellule et, sous la carte, ce qui la vide dès qu’elle dépasse ≈ 2,6 V
    (``equilibrage.py``)."""
    x, y, s = CELLULES[k]
    v = 1 if y > 25 else -1  # vers le bord de la carte
    haut, bas = noeuds(k)
    bloc = f"Cellule {k}"
    tourne = 180 if s > 0 else 0  # la broche 1 du côté du +
    droit = 180 - tourne          # la broche 3 des SOT-23 du côté du +
    return [
        Piece(_dipole(f"SC{k}", "100F 3V", f"Supercondensateur, cellule {k}", "CP", bloc, haut, bas),
              "CP_Radial_D22.0mm_P10.00mm_SnapIn", x + s * PATTES, y, tourne, article="Supercondensateur 100 F",
              hauteur=CELLULE_H, nom_visible=False),
        Piece(_puce(f"U{10 + k}", "XC61CC2502", "Détecteur de tension : se déclenche à ≈ 2,6 V, retombe à ≈ 2,5 V",
                    bloc, ("OUT", f"PURGE_{k}", "droite"), ("VSS", bas), ("VIN", haut)),
              SOT23, x + s * 0.5, y - v * 3.6, droit, True, "XC61CC2502", 1.1, False),
        Piece(Composant(f"Q{10 + k}", "AO3400A", f"Cellule {k} : la vide dans ses deux résistances", "Q_N", bloc,
                        carte._broches(("G", f"PURGE_{k}"), ("S", bas, "droite"), ("D", f"DRAIN_{k}", "droite"))),
              SOT23, x - s * 4.4, y + v * 5.2, droit, True, "AO3400A", 1.1, False),
        *(Piece(_dipole(f"R{29 + 2 * k + i}", "8R2 2W", f"Cellule {k} : purge", "R", bloc, haut, f"DRAIN_{k}"),
                R2512, x + s * 2.6, y + v * d, tourne, True, "8R2 2W", 0.65, False)
          for i, d in enumerate((4.6, 8.6))),
        _r(f"R{24 - k}", x - s * 0.4, y - v * 7.2, tourne, _avec(carte.composant(f"R{24 - k}"), bloc=bloc), True),
    ]


def _chaine() -> tuple[Piste, ...]:
    """Les cellules en série, au plus court, sur les deux faces."""
    def patte(k, signe):
        x, y, s = CELLULES[k]
        return x + signe * s * PATTES, y
    sortie = []
    for couche in ("F.Cu", "B.Cu"):
        sortie += [Piste(f"RESERVE_{k - 1}", couche, 3, (patte(k, -1), patte(k - 1, 1))) for k in range(6, 1, -1)]
        sortie.append(Piste("V_RESERVE", couche, 3, (patte(6, 1), (73.84, 36.8), (84.37, 26.27))))
        sortie.append(Piste("GND", couche, 3, (patte(1, -1), (76.38, 13.2), (84.37, 21.19))))
    return tuple(sortie)


RESERVE = Circuit(
    "reserve", "Thyra : carte de la réserve, commandée toute faite", "Carte de la réserve", 90, 50,
    ((4, 4), (86, 4), (4, 46), (86, 46)),
    # J8 : borne 1 (+) en haut, entrée des fils vers le bord droit, comme sur la carte à pastilles. Avec les
    # cellules au-dessus et les puces au-dessous, le fabricant équipe les deux faces.
    (_bornier("J8", 84.37, 23.73, 90, empreinte="Bornier_DB128V-5.08-2P_inverse"),
     *(p for k in range(6, 0, -1) for p in _cellule(k))),
    blocs={"Réserve": (15.24, 20.32, 1, 45.72),
           **{f"Cellule {k}": (60.96 + (6 - k) % 3 * 111.76, 20.32 if k > 3 else 121.92, 2, 50.8)
              for k in range(6, 0, -1)}},
    pistes=_chaine(),
    textes=(
        ("RES+", 84.37, 30.6, 0.9, 0), ("RES-", 84.37, 16.8, 0.9, 0), ("J8", 84.37, 32.2, 0.9, 0),
        *((f"{k}", x + s * 1.9, y, 1.5, 0) for k, (x, y, s) in CELLULES.items()),
        *(("+", x + s * 8.6, y, 1.5, 0) for x, y, s in CELLULES.values()),
        ("Thyra - reserve", 32.3, 25, 1, 0),
    ),
    notes=(
        "Au-dessus de ≈ 2,6 V, le détecteur d’une cellule ferme son transistor : deux résistances la vident plus vite "
        "que le chargeur ne la remplit, jusqu’à ≈ 2,5 V.",
        "Les six cellules arrivent soudées, déchargées ; on charge le tout à 15 V, 0,5 A au plus.",
    ),
)

CIRCUITS = (PRINCIPALE, RESERVE)


# --- Ce que la version commandée tire autrement -------------------------------------------

# Annonces des fabricants des puces ; le reste est celui de ``carte.POSTES``.
_AUTRES_POSTES = {
    "U4": Consommation(carte.RAIL_3V3, 1.7, 1.7, 0, "THVD1406 à l’écoute ; rail coupé en veille"),
    "U6": Consommation(carte.RAIL_RESERVE, 0.06, 0.06, 0.06,
                       "TPS62933 : 12 µA de repos, plus 42 µA dans son pont de réglage"),
    "U8": Consommation(carte.RAIL_RESERVE, 0.102, 0.102, 0.102,
                       "fuite des cellules et des résistances d’équilibrage, plus les détecteurs (≈ 1 µA)"),
}
POSTES = tuple((nom, _AUTRES_POSTES.get(nom, c)) for nom, c in carte.POSTES)
