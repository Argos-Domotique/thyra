"""La largeur des pistes pour leur courant, et le contrôle de chaque trajet.

Règle IPC-2221, couche extérieure : I = 0,048 × ΔT^0,44 × A^0,725 (A en mil²).
Les deux faces sont extérieures, cuivre de 35 µm, échauffement visé 10 °C.
"""

from __future__ import annotations

import math

import moteur
import pcb
from commandee import Circuit

ECHAUFFEMENT_C = 10.0
CUIVRE_MM = 0.035
_MIL = 0.0254

# Les courants, au pire (A).
FUSIBLE_A = 4.0        # ce qui déclenche F1 (SMD1812P200TF16) : le 12 V doit le tenir jusque-là
CHARGE_A = 0.5         # limite réglée sur le chargeur
MOTEUR_A = moteur.COURANT_CALAGE_A  # au calage ; R3 le borne plus bas
ABAISSEUR_A = 0.42     # 0,5 A sous 5 V, tirés d’une réserve à 7 V, rendement 85 %
CINQ_VOLTS_A = 0.5     # l’ESP32, majoré : crêtes du Wi-Fi, qui reste éteint
RESERVE_A = MOTEUR_A + ABAISSEUR_A
PURGE_A = 2.75 / 4.1   # une cellule au plus haut, dans ses deux résistances de 8,2 Ω

# Les trajets qui portent ces courants : réseau, d’une pastille à une autre.
TRAJETS: dict[str, tuple[tuple[str, tuple[str, str], tuple[str, str], float], ...]] = {
    "principale": (
        ("+12V_BORNIER", ("J1", "1"), ("F1", "1"), FUSIBLE_A),
        ("+12V_FUSIBLE", ("F1", "2"), ("D1", "2"), FUSIBLE_A),
        ("+12V", ("D1", "1"), ("J2", "1"), FUSIBLE_A),
        ("0V_BORNIER", ("J1", "2"), ("J2", "2"), FUSIBLE_A),
        ("V_CHARGE", ("J2", "3"), ("D3", "2"), CHARGE_A),
        ("V_RESERVE", ("D3", "1"), ("J3", "1"), CHARGE_A),
        ("GND", ("J2", "4"), ("J3", "2"), CHARGE_A),
        ("V_RESERVE", ("J3", "1"), ("R24", "2"), RESERVE_A),
        ("V_MOTEUR", ("R24", "1"), ("U2", "5"), MOTEUR_A),
        ("V_MOTEUR", ("R24", "1"), ("C2", "1"), MOTEUR_A),
        ("MOTEUR_OUT1", ("U2", "6"), ("J9", "1"), MOTEUR_A),
        ("MOTEUR_OUT2", ("U2", "8"), ("J9", "2"), MOTEUR_A),
        ("GND", ("U2", "7"), ("J3", "2"), RESERVE_A),
        ("V_RESERVE", ("J3", "1"), ("U6", "3"), ABAISSEUR_A),
        ("GND", ("U6", "4"), ("C10", "2"), ABAISSEUR_A),
        ("5V_SW", ("U6", "5"), ("L1", "1"), CINQ_VOLTS_A),
        ("+5V", ("L1", "2"), ("P1", "21"), CINQ_VOLTS_A),
    ),
    "reserve": (
        ("V_RESERVE", ("J8", "1"), ("SC6", "1"), RESERVE_A),
        *((f"RESERVE_{k - 1}", (f"SC{k}", "2"), (f"SC{k - 1}", "1"), RESERVE_A) for k in range(6, 1, -1)),
        ("GND", ("SC1", "2"), ("J8", "2"), RESERVE_A),
        *(t for k in range(1, 7) for i in (0, 1) for t in (
            ("V_RESERVE" if k == 6 else f"RESERVE_{k}", (f"SC{k}", "1"), (f"R{29 + 2 * k + i}", "1"), PURGE_A / 2),
            (f"DRAIN_{k}", (f"R{29 + 2 * k + i}", "2"), (f"Q{10 + k}", "3"), PURGE_A / 2))),
        *(("GND" if k == 1 else f"RESERVE_{k - 1}", (f"Q{10 + k}", "2"), (f"SC{k}", "2"), PURGE_A)
          for k in range(1, 7)),
    ),
    # Le circuit nu : le shunt est dans le module INA219, les fils du moteur sur le DRV8871.
    "nue-principale": (
        ("+12V_BORNIER", ("J1", "1"), ("F1", "1"), FUSIBLE_A),
        ("+12V_FUSIBLE", ("F1", "2"), ("D1", "1"), FUSIBLE_A),
        ("+12V", ("D1", "2"), ("J2", "1"), FUSIBLE_A),
        ("0V_BORNIER", ("J1", "2"), ("J2", "2"), FUSIBLE_A),
        ("V_CHARGE", ("J2", "3"), ("D3", "1"), CHARGE_A),
        ("V_RESERVE", ("D3", "2"), ("J3", "1"), CHARGE_A),
        ("GND", ("J2", "4"), ("J3", "2"), CHARGE_A),
        ("V_RESERVE", ("J3", "1"), ("U3", "6"), RESERVE_A),
        ("V_MOTEUR", ("U3", "5"), ("U2", "5"), MOTEUR_A),
        ("V_MOTEUR", ("U3", "5"), ("C2", "1"), MOTEUR_A),
        ("GND", ("U2", "4"), ("J3", "2"), RESERVE_A),
        ("V_RESERVE", ("J3", "1"), ("U6", "2"), ABAISSEUR_A),
        ("GND", ("U6", "3"), ("J3", "2"), ABAISSEUR_A),
        ("+5V", ("U6", "4"), ("P1", "21"), CINQ_VOLTS_A),
    ),
    "nue-reserve": (
        ("V_RESERVE", ("J8", "1"), ("SC6", "1"), RESERVE_A),
        *((f"RESERVE_{k - 1}", (f"SC{k}", "2"), (f"SC{k - 1}", "1"), RESERVE_A) for k in range(6, 1, -1)),
        ("GND", ("SC1", "2"), ("J8", "2"), RESERVE_A),
    ),
}


def largeur_min(courant: float) -> float:
    """La plus petite largeur (mm) qui porte ce courant."""
    section_mil2 = (courant / (0.048 * ECHAUFFEMENT_C ** 0.44)) ** (1 / 0.725)
    return section_mil2 * _MIL ** 2 / CUIVRE_MM


def _distance(p, a, b) -> float:
    ux, uy = b[0] - a[0], b[1] - a[1]
    l2 = ux * ux + uy * uy
    t = min(1, max(0, ((p[0] - a[0]) * ux + (p[1] - a[1]) * uy) / l2)) if l2 else 0
    return math.dist(p, (a[0] + t * ux, a[1] + t * uy))


def relie(circuit: Circuit, reseau: str, depart: tuple[str, str], arrivee: tuple[str, str], largeur: float,
          par_traversee: bool = True) -> bool:
    """Vrai si des pistes d’au moins ``largeur`` joignent ces deux pastilles, sans
    compter sur le plan de masse ; ``par_traversee`` faux : sans changer de face
    ailleurs que dans le trou d’une pièce."""
    pistes, traversees = pcb.pistes_du_routeur(circuit)
    segments = [({p.couche}, a, b, p.largeur / 2) for p in (*circuit.pistes, *pistes)
                if p.reseau == reseau and p.largeur >= largeur - 1e-9 for a, b in zip(p.points, p.points[1:])]
    # Une traversée de 0,3 percée porte ≈ 1 A ; sous un courant plus fort il y en a plusieurs.
    segments += [({"F.Cu", "B.Cu"}, (t.x, t.y), (t.x, t.y), t.diametre / 2)
                 for t in (*circuit.traversees, *traversees) if par_traversee and t.reseau == reseau]
    pastilles = [(q.cle, q) for q in pcb.pastilles_posees(circuit) if q.reseau == reseau]

    def touche_segment(s, t):
        return bool(s[0] & t[0]) and min(_distance(s[1], t[1], t[2]) - t[3], _distance(s[2], t[1], t[2]) - t[3],
                                         _distance(t[1], s[1], s[2]) - s[3], _distance(t[2], s[1], s[2]) - s[3]) <= 0

    def touche_pastille(q, s):
        return bool(q.faces & s[0]) and any(abs(p[0] - q.x) <= q.dx and abs(p[1] - q.y) <= q.dy for p in s[1:3])

    vus, a_voir = set(), [i for i, (cle, _) in enumerate(pastilles) if cle == depart]
    n = len(pastilles)
    while a_voir:
        i = a_voir.pop()
        if i in vus:
            continue
        vus.add(i)
        if i < n:
            if pastilles[i][0] == arrivee:
                return True
            a_voir += [n + j for j, s in enumerate(segments) if touche_pastille(pastilles[i][1], s)]
            # Deux pastilles du même numéro qui se recouvrent (la semelle d’une puce et ses traversées).
            a_voir += [j for j, (cle, q) in enumerate(pastilles) if cle == pastilles[i][0]
                       and abs(q.x - pastilles[i][1].x) <= q.dx + pastilles[i][1].dx
                       and abs(q.y - pastilles[i][1].y) <= q.dy + pastilles[i][1].dy
                       and q.faces & pastilles[i][1].faces]
        else:
            s = segments[i - n]
            a_voir += [j for j, (_, q) in enumerate(pastilles) if touche_pastille(q, s)]
            a_voir += [n + j for j, t in enumerate(segments) if touche_segment(s, t)]
    return False
