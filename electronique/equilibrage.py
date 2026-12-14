"""L’équilibrage des six cellules de la carte commandée, simulé.

Sur la carte à pastilles, une résistance de 100 kΩ par cellule ne rattrape que
les fuites : il faut charger les cellules une à une avant de les poser. Ici,
chaque cellule a son détecteur de tension XC61CC2502 (à hystérésis) : au-dessus de
≈ 2,6 V il ferme un transistor, et deux résistances de 8,2 Ω la vident plus vite
que le chargeur ne la remplit, jusqu’à ≈ 2,5 V. Les autres continuent de monter.

Données : fiche Torex du XC61C (seuil de 2,5 V ± 2 %, hystérésis de 2 à 8 %, 5 %
en moyenne), notice du ZK-4KX (15 V, 0,5 A). Reste à mesurer à ``essai-porte``.
"""

from __future__ import annotations

from dataclasses import dataclass

from bilan import CAPACITE_CELLULE_F, CELLULES, COURANT_RECHARGE_A, TENSION_CHARGE_V

SEUIL_V, SEUIL_TOLERANCE = 2.5, 0.02
HYSTERESIS = (0.02, 0.05, 0.08)  # la plus faible, la moyenne, la plus forte
RESISTANCE_OHM = 8.2 / 2
TENSION_MAX_CELLULE_V = 3.0      # fiche CDA de la série CXP ; 3,15 V en pointe
PUISSANCE_RESISTANCE_W = 2.0


@dataclass(frozen=True)
class Cellule:
    capacite_F: float = CAPACITE_CELLULE_F
    tension_V: float = 0.0
    seuil_V: float = SEUIL_V
    hysteresis: float = HYSTERESIS[1]

    @property
    def declenche_V(self) -> float:
        return self.seuil_V * (1 + self.hysteresis)


DECLENCHEMENT_MAX_V = SEUIL_V * (1 + SEUIL_TOLERANCE) * (1 + HYSTERESIS[2])
COURANT_PURGE_MIN_A = SEUIL_V * (1 - SEUIL_TOLERANCE) / RESISTANCE_OHM


@dataclass(frozen=True)
class Charge:
    tension_max_V: tuple[float, ...]   # la plus haute qu’ait vue chaque cellule
    tensions_V: tuple[float, ...]      # à la fin
    duree_s: float                     # pour atteindre la tension du chargeur


def charger(cellules: tuple[Cellule, ...], duree_s: float = 4 * 3600, pas_s: float = 0.5) -> Charge:
    """Charge les cellules en série à courant limité, puis à tension tenue."""
    assert len(cellules) == CELLULES
    v = [c.tension_V for c in cellules]
    haut, purge = list(v), [False] * CELLULES
    atteinte = None
    for n in range(int(duree_s / pas_s)):
        purge = [vi >= c.declenche_V or (p and vi > c.seuil_V) for vi, c, p in zip(v, cellules, purge)]
        fuite = [vi / RESISTANCE_OHM if p else 0.0 for vi, p in zip(v, purge)]
        # À 15 V le chargeur ne fournit plus que ce qui tient la somme constante.
        souplesse = sum(1 / c.capacite_F for c in cellules)
        tient = (sum(f / c.capacite_F for f, c in zip(fuite, cellules))
                 + (TENSION_CHARGE_V - sum(v)) / pas_s) / souplesse
        courant = min(COURANT_RECHARGE_A, max(0.0, tient))
        v = [vi + (courant - f) * pas_s / c.capacite_F for vi, f, c in zip(v, fuite, cellules)]
        haut = [max(a, b) for a, b in zip(haut, v)]
        if atteinte is None and sum(v) >= TENSION_CHARGE_V - 1e-3:
            atteinte = (n + 1) * pas_s
    return Charge(tuple(haut), tuple(v), atteinte if atteinte is not None else float("inf"))
