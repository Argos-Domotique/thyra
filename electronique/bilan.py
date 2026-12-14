"""Consommation de la carte et dimensionnement de la réserve.

La réserve doit fermer la porte une fois après 24 h de veille, avec une marge
de 2 (ADR 0003) : le cas d’une coupure en plein jour, la carte dort jusqu’au
crépuscule, puis ferme. Toutes les données d’entrée sont des annonces de
vendeurs (``carte.py``, ``moteur.py``) : à mesurer à la version ``essai-porte``.
"""

from __future__ import annotations

from dataclasses import dataclass

from carte import POSTES, RAIL_12V, RAIL_3V3, RAIL_5V, RAIL_MOTEUR, RAIL_RESERVE
from moteur import (  # noqa: F401  (réexportés pour les tests et la page)
    DUREE_COURSE_MAX_S,
    FORCE_PLAFOND_N,
    e24_precedente,
    force_au_calage,
    resistance_ilim,
)

# Le banc : 6 × 100 F en série, chargé à 2,5 V par cellule (sous les 2,8 V
# annoncés, pour la durée de vie et le froid), utile jusqu’à 7 V (le DRV8871
# s’arrête sous 6,5 V et l’abaisseur ne tient plus son 5 V).
CELLULES = 6
CAPACITE_CELLULE_F = 100
CAPACITE_BANC_F = CAPACITE_CELLULE_F / CELLULES
TENSION_CHARGE_V = 15.0
# Le chargeur se règle plus haut : D3 le sépare de la réserve et garde ≈ 0,7 V
# en fin de charge, quand il ne fournit plus que la carte. Réglé à 15 V, il
# laisserait la réserve à ≈ 14,3 V, sous la marge de 2.
CHUTE_DIODE_FIN_DE_CHARGE_V = 0.7
TENSION_REGLEE_V = TENSION_CHARGE_V + CHUTE_DIODE_FIN_DE_CHARGE_V
TENSION_MIN_V = 7.0
TENSION_MOYENNE_V = (TENSION_CHARGE_V + TENSION_MIN_V) / 2
MARGE_RESERVE = 2
DUREE_VEILLE_S = 24 * 3600

# Conversions (annonces des vendeurs).
RENDEMENT_ABAISSEUR = 0.85
RENDEMENT_CHARGEUR = 0.88
CHUTE_DIODE_V = 0.8  # D3, entre le chargeur et la réserve, en pleine charge
COURANT_RECHARGE_A = 0.5
TENSION_ENTREE_V = 12.0
TENSION_MOTEUR_V = 12.0  # MLI : le moteur voit 12 V moyens quelle que soit la réserve

MODES = ("repos", "mouvement", "veille")


def _courant(mode: str, rails: tuple[str, ...], postes=POSTES) -> float:
    """Somme des courants (A) annoncés sur ces rails, dans ce mode."""
    return sum(getattr(c, f"{mode}_mA") for _, c in postes if c.rail in rails) / 1000


def puissance_sur_reserve(mode: str, tension_reserve: float = TENSION_MOYENNE_V, postes=POSTES) -> float:
    """Puissance (W) tirée sur la réserve dans ce mode ; ``postes`` : ceux des
    cartes à pastilles, ou ``commandee.POSTES``.

    Le 3,3 V vient du régulateur linéaire de la DevKitC-1 : son courant se
    retrouve tel quel sur le 5 V, que l’abaisseur tire de la réserve.
    """
    if mode not in MODES:
        raise ValueError(f"mode {mode!r} : {', '.join(MODES)}")
    p_5v = _courant(mode, (RAIL_5V, RAIL_3V3), postes) * 5.0
    return (p_5v / RENDEMENT_ABAISSEUR
            + _courant(mode, (RAIL_RESERVE,), postes) * tension_reserve
            + _courant(mode, (RAIL_MOTEUR,), postes) * TENSION_MOTEUR_V)


def _au_12v(puissance_reserve: float) -> dict:
    p = puissance_reserve * (1 + CHUTE_DIODE_V / TENSION_CHARGE_V) / RENDEMENT_CHARGEUR + _courant("repos", (RAIL_12V,)) * TENSION_ENTREE_V
    return {"puissance_W": round(p, 3), "courant_A": round(p / TENSION_ENTREE_V, 3)}


def bilan_12v() -> dict:
    """Ce que la porte tire sur son 12 V, réserve pleine (repos, mouvement) ou
    en recharge. Tout passe par le chargeur : son courant limité borne le pic."""
    repos = _au_12v(puissance_sur_reserve("repos", TENSION_CHARGE_V))
    mouvement = _au_12v(puissance_sur_reserve("mouvement", TENSION_CHARGE_V))
    recharge = _au_12v(TENSION_CHARGE_V * COURANT_RECHARGE_A)
    pic = max((repos, mouvement, recharge), key=lambda b: b["puissance_W"])
    return {"repos": repos, "mouvement": mouvement, "recharge": recharge, "pic": pic}


@dataclass(frozen=True)
class Reserve:
    energie_utile_J: float
    energie_fermeture_J: float
    energie_veille_J: float
    energie_besoin_J: float
    duree_recharge_s: float


def reserve() -> Reserve:
    utile = 0.5 * CAPACITE_BANC_F * (TENSION_CHARGE_V ** 2 - TENSION_MIN_V ** 2)
    fermeture = puissance_sur_reserve("mouvement") * DUREE_COURSE_MAX_S
    veille = puissance_sur_reserve("veille") * DUREE_VEILLE_S
    besoin = MARGE_RESERVE * (fermeture + veille)
    recharge = CAPACITE_BANC_F * TENSION_CHARGE_V / COURANT_RECHARGE_A
    return Reserve(utile, fermeture, veille, besoin, recharge)
