"""Le circuit nu à souder soi-même : deux circuits imprimés, **leur seule source**.

Ce sont les cartes à pastilles (``carte.py``) dont les fils sont devenus des
pistes : les mêmes modules du commerce, les mêmes pièces à pattes, aux mêmes
trous (``modele/porte/carte.py``). Rien n’y demande plus qu’un fer ordinaire ;
le circuit des cartes commandées toutes faites (``commandee.py``), lui, a des
puces trop fines pour être soudées à la main.

Deux gestes ne tombent pas dans un trou de la grille :

- les pastilles A+ et B− du module RS-485 sont au bout de son circuit. Une patte
  coupée les joint droit dessous au circuit imprimé, dans un trou allongé : leur
  place exacte n’est relevée que sur photo ;
- les résistances d’équilibrage se soudent à plat, sous la carte de la réserve :
  un trou sortirait sous une cellule.

Repère, types et écriture des fichiers : ceux de ``commandee.py``.
Aucune de ces cartes n’a été commandée ni essayée (version ``essai-porte``).
"""

from __future__ import annotations

from dataclasses import replace

import carte
import pcb
from carte import Broche, Composant
from commandee import PAS, RESERVE as RESERVE_MONTEE, Circuit, Piece, Piste, Plan, _avec, _barrette, _dipole, noeuds

DOSSIER = "nue"
GRILLE_PRINCIPALE, GRILLE_RESERVE = (7.93, 3.17), (3.09, 3.41)  # le premier trou de chaque carte à pastilles
JEU_SUPPORT = 0.5  # l’abaisseur et les micro-interrupteurs, reculés du support de l’ESP32 qu’ils touchaient
BORNIER_H = 13.5


def trou(c: float, r: float, grille=GRILLE_PRINCIPALE) -> tuple[float, float]:
    """Le trou de colonne ``c`` et de rangée ``r`` (comptées de 0)."""
    return round(grille[0] + c * PAS, 3), round(grille[1] + r * PAS, 3)


def _garde(reference: str, numeros: str, valeur: str) -> Composant:
    """Un module, réduit aux broches qui ont un trou dans la carte."""
    c = carte.composant(reference)
    return replace(c, valeur=valeur, module=False,
                   broches=tuple(b for b in c.broches if b.numero in numeros))


def _bornier(reference: str, c: int, r: int, angle: float = 0) -> Piece:
    """``c``, ``r`` : le trou de la borne 1."""
    composant = carte.composant(reference)
    n = len(composant.broches)
    x, y = trou(c, r)
    d = (n - 1) * PAS
    x, y = (x, y + d) if angle else (x + d, y)
    return Piece(composant, "Bornier_SC02_P5.08mm" if n == 2 else "Bornier_SC02x2_P5.08mm", x, y, angle,
                 hauteur=BORNIER_H)


def _debout(reference: str, i: int, r: int) -> Piece:
    """Une résistance sous l’ESP32, la patte 1 en bas."""
    return Piece(carte.composant(reference), "R_Axial_P7.62mm", *trou(2 * i, r), 90, hauteur=2.3)


def _principale() -> tuple[Piece, ...]:
    c = carte.composant
    u6 = trou(10, 13)
    sur_module = Composant("U20", "DRV8871, sur son module", "Le bornier du moteur et la résistance de limite : sur le "
                           "module U2, pas sur la carte", "module", "Moteur",
                           tuple(b for b in c("U2").broches if b.numero in "367"))
    pieces = (
        *(_bornier(j, col, 1) for j, col in (("J4", 1), ("J6", 9), ("J7", 17), ("J5", 25), ("J1", 33))),
        _bornier("J2", 41, 4, 90), _bornier("J3", 41, 12, 90),
        _barrette("P1", "J1", trou(0, 17)[1]), _barrette("P2", "J3", trou(0, 26)[1]),
        # Les modules, à l’origine de leur première broche.
        Piece(_garde("U2", "1245", "Module DRV8871"), "Module_DRV8871", *trou(6, 6), hauteur=12.6),
        Piece(_avec(c("U3"), "Module INA219"), "Module_INA219", *trou(10, 5), hauteur=7.5),
        Piece(_avec(c("U5"), "Module DS3231"), "Module_DS3231", *trou(19, 5), hauteur=7.7),
        Piece(_avec(c("U4"), "Module RS-485"), "Module_RS485", *trou(25, 25), hauteur=5.5),
        Piece(_avec(c("U6"), "Module D36V6F5"), "Module_D36V6F5", u6[0], round(u6[1] - JEU_SUPPORT, 3), hauteur=5.5),
        Piece(_avec(c("Q1"), "IRLML6402 sur adaptateur"), "Module_SOT23", *trou(1, 13), hauteur=5.3),
        # L’entrée 12 V, la réserve du moteur et l’adresse.
        Piece(c("F1"), "Fusible_RUEF_P5.08mm", *trou(30, 7), hauteur=12),
        Piece(c("D1"), "D_DO-201_P15.24mm", *trou(29, 10), hauteur=5.3),
        Piece(c("D3"), "D_DO-41_P10.16mm", *trou(30, 13), hauteur=2.7),
        Piece(c("C2"), "CP_Radial_D7.0mm_P2.54mm", *trou(16, 14), hauteur=12),
        Piece(c("S5"), "DIP_4voies", trou(20, 16)[0], round(trou(20, 16)[1] - JEU_SUPPORT, 3), hauteur=6.6),
        # Sous l’ESP32 : les deux rangs de petites pièces.
        *(_debout(r, i, 18) for i, r in enumerate(
            ("R7", "R8", "R10", "R12", "R14", "R15", "R16", "R9", "R4", "R5", "R11"))),
        *(_debout(r, i, 22) for i, r in enumerate(("R6", "R1", "R2", "R13", "R17"))),
        *(Piece(c(r), "C_Disque_P5.08mm", *trou(2 * i, 22), 90, hauteur=6)
          for i, r in enumerate(("C1", "C3", "C4", "C5", "C6"), 5)),
    )
    # Au bout d’un fil, enfiché, ou soudé sur le module DRV8871.
    ailleurs = (c("U1"), c("U7"), c("M1"), c("S1"), c("S2"), c("S3"), c("S4"), c("D2"), c("R3"), sur_module)
    return pieces + tuple(Piece(x) for x in ailleurs)


PIECES = _principale()


def _bornes() -> tuple[tuple[str, float, float, float, float], ...]:
    """Le nom de chaque borne, imprimé à côté d’elle."""
    courts = {"DÉBRAYÉE": "DEBR", "FERMÉE": "FERM", "OUVERTE": "OUV", "BOUTON": "BOUT"}
    sortie = []
    for j, col in (("J4", 1), ("J6", 9), ("J7", 17), ("J5", 25), ("J1", 33)):
        sortie.append((j, trou(col, 1)[0] - 2.9, 10.9, 0.9, 0))
        sortie += [(courts.get(b.nom, b.nom), trou(col + 2 * i, 1)[0], 10.9, 0.9, 0)
                   for i, b in enumerate(carte.composant(j).broches)]
    for j, r, noms in (("J2", 4, ("IN+", "IN-", "OUT+", "OUT-")), ("J3", 12, ("RES+", "RES-"))):
        sortie += [(n, 106, trou(41, r + 2 * i)[1], 0.9, 0) for i, n in enumerate(noms)]
        sortie.append((j, 102.6, trou(41, r + 1)[1], 0.9, 0))
    return tuple(sortie)


def _reperes(pieces: tuple[Piece, ...]) -> tuple[tuple[str, float, float, float, float], ...]:
    """Dans le contour de chaque pièce, son nom et sa valeur : ce qu’on lit avant de la poser."""
    modules = {"U2": ("U2 DRV8871", "moteur vers le bord"), "U3": ("U3 INA219", ""), "U5": ("U5 DS3231", "pile dessous"),
               "U4": ("U4 RS-485", ""), "U6": ("U6", "5 V"), "Q1": ("Q1", "IRLML6402")}
    sortie = []
    for p in pieces:
        if not p.empreinte or p.reference[0] not in "RCUQDFS":
            continue
        x0, x1, y0, y1 = pcb.emprise(p)
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        if p.reference in modules:
            x += 2 if p.reference in ("U6", "Q1") else 0  # à droite de ses broches
            nom, note = modules[p.reference]
            sortie += [(t, x, y + dy, 1, 0) for t, dy in ((nom, 1), (note, -1)) if t]
        elif p.empreinte.startswith("R_"):
            sortie += [(t, x + dx, y, 0.8, 90) for t, dx in ((p.reference, -0.65), (p.composant.valeur, 0.65))]
        elif p.reference == "C2":
            sortie += [("C2", x, y + 2, 0.9, 0), ("+", x - 2.55, y, 1, 0)]
        elif p.empreinte.startswith("C_"):
            sortie.append((p.reference, x, y, 0.8, 90))
        else:
            sortie.append((p.reference, x, y, 0.9, 0))
    return tuple(sortie)


PRINCIPALE = Circuit(
    "nue-principale", "Thyra : carte principale, circuit nu à souder", "Carte principale", 120, 80,
    ((3, 3), (117, 3), (3, 77), (117, 77)), PIECES,
    blocs={
        "Alimentation": (15.24, 20.32, 2, 45.72),
        "ESP32-S3": (106.68, 20.32, 2, 55.88),
        "Moteur": (218.44, 20.32, 1, 66.04),
        "Bus et horloge": (284.48, 20.32, 1, 60.96),
        "Commandes et capteurs": (345.44, 20.32, 1, 60.96),
    },
    # Plus d’un ampère : de la réserve au shunt, et le retour du moteur, sans petite
    # traversée. Le routeur trace toutes les autres pistes.
    pistes=(Piste("V_RESERVE", "F.Cu", 1.2, (trou(41, 12), (54, 33.65), (46.03, 25.68), trou(15, 5))),
            Piste("GND", "B.Cu", 1.5, (trou(41, 14), (106.54, 33.2), (30.34, 33.2), trou(6, 9))),),
    plans=(Plan("GND", ("F.Cu", "B.Cu"), ((0.5, 0.5), (119.5, 0.5), (119.5, 79.5), (0.5, 79.5))),),
    sans_cuivre=((0.0, 47.8, 6.4, 67.8),),  # sous l’antenne de l’ESP32
    textes=(*_bornes(), *_reperes(PIECES), ("antenne", 4.8, 44.6, 0.9, 0), ("Thyra - carte principale, a souder", 92, 74.5, 1.2, 0),
            ("0V du cable et GND : ne jamais les relier", 92, 72.3, 0.9, 0)),
    notes=(
        "L’ESP32-S3 DevKitC-1 (U1) s’enfiche dans P1 et P2 ; les pièces du boîtier sont au bout d’un fil.",
        "U20 et R3 sont sur le module DRV8871 (U2) : les fils du moteur vont à son bornier.",
        "Le 0 V du câble (0V_BORNIER) et celui de la carte (GND) ne se joignent que dans le chargeur U7.",
    ),
    dossier=DOSSIER,
)


# Les centres des cellules de la carte à pastilles, et le côté de leur patte +.
CELLULES = {6: (25, 13, 1), 5: (16, 13, 1), 4: (7, 13, 1), 3: (7, 4, -1), 2: (16, 4, -1), 1: (25, 4, -1)}
PATTES = 5.0
CELLULE_H = 45.5


def _resistance_en(k: int) -> tuple[float, float]:
    """Le milieu de la résistance de la cellule k : sous la carte, côté bord."""
    c, r, _ = CELLULES[k]
    x, y = trou(c, r, GRILLE_RESERVE)
    return x, y + (5 if y > 25 else -5)


def _cellule(k: int) -> list[Piece]:
    c, r, s = CELLULES[k]
    x, y = trou(c, r, GRILLE_RESERVE)
    haut, bas = noeuds(k)
    tourne = 180 if s > 0 else 0
    resistance = carte.composant(f"R{24 - k}")
    assert [b.reseau for b in resistance.broches] == [haut, bas]
    return [
        Piece(_dipole(f"SC{k}", "100F 2,8V", f"Supercondensateur, cellule {k}", "CP", f"Cellule {k}", haut, bas),
              "CP_Radial_D22.0mm_P10.00mm_SnapIn", x + s * PATTES, y, tourne, hauteur=CELLULE_H, nom_visible=False),
        Piece(_avec(resistance, bloc=f"Cellule {k}"), "R_Axial_a_plat", *_resistance_en(k), tourne, True, hauteur=2.3),
    ]


def _chaine() -> tuple[Piste, ...]:
    """Les cellules en série, au plus court, sur les deux faces ; et J8."""
    def patte(k, signe):
        c, r, s = CELLULES[k]
        x, y = trou(c, r, GRILLE_RESERVE)
        return x + signe * s * PATTES, y
    (xj, moins), (_, plus) = trou(32, 7, GRILLE_RESERVE), trou(32, 9, GRILLE_RESERVE)
    (x6, y6), (x1, y1) = patte(6, 1), patte(1, -1)
    sortie = []
    for couche in ("F.Cu", "B.Cu"):
        sortie += [Piste(f"RESERVE_{k - 1}", couche, 3, (patte(k, -1), patte(k - 1, 1))) for k in range(6, 1, -1)]
        sortie.append(Piste("V_RESERVE", couche, 3, ((x6, y6), (xj - (y6 - plus), y6), (xj, plus))))
        sortie.append(Piste("GND", couche, 3, ((x1, y1), (xj - (moins - y1), y1), (xj, moins))))
    return tuple(sortie)


RESERVE = Circuit(
    "nue-reserve", "Thyra : carte de la réserve, circuit nu à souder", "Carte de la réserve", 90, 50,
    RESERVE_MONTEE.vis,
    (Piece(carte.composant("J8"), "Bornier_SC02_P5.08mm_inverse", *trou(32, 8, GRILLE_RESERVE), 90, hauteur=BORNIER_H),
     *(p for k in range(6, 0, -1) for p in _cellule(k))),
    blocs={"Réserve": (15.24, 20.32, 1, 45.72),
           **{f"Cellule {k}": (60.96 + (6 - k) % 3 * 111.76, 20.32 if k > 3 else 121.92, 2, 50.8)
              for k in range(6, 0, -1)}},
    pistes=_chaine(),
    textes=(
        ("RES+", 84.37, 30.6, 0.9, 0), ("RES-", 84.37, 16.8, 0.9, 0), ("J8", 84.37, 32.2, 0.9, 0),
        *((f"{k}", trou(c, r, GRILLE_RESERVE)[0] + s * 1.9, trou(c, r, GRILLE_RESERVE)[1], 1.5, 0)
          for k, (c, r, s) in CELLULES.items()),
        *(("+", trou(c, r, GRILLE_RESERVE)[0] + s * 8.6, trou(c, r, GRILLE_RESERVE)[1], 1.5, 0)
          for c, r, s in CELLULES.values()),
        ("Thyra - reserve", 32.3, 25, 1, 0),
    ),
    textes_dessous=tuple((f"R{24 - k} 100k", *_resistance_en(k), 0.8, 0) for k in CELLULES),
    notes=(
        "Équilibrer les six cellules une par une à 2,5 V avant la première charge, comme sur la carte à pastilles.",
        "R18 à R23 se soudent à plat sous la carte, sur leurs pastilles sans trou.",
    ),
    dossier=DOSSIER,
)

CIRCUITS = (PRINCIPALE, RESERVE)
