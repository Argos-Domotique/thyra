"""Le moteur, sa course et la limite de courant qui plafonne la force.

Données du motoréducteur JGY-370 12 V à 10 tr/min : **annonces de vendeurs,
ordres de grandeur**, à mesurer à la version ``essai-porte``. La limite de
courant du DRV8871 (sa résistance ``ILIM``) en découle : on ne force jamais.
"""

from __future__ import annotations

import math

# Entraînement (docs/contexte.md) : pignon module 1 de 20 dents à 10 tr/min.
VITESSE_TR_MIN = 10
DIAMETRE_PRIMITIF_MM = 1 * 20
VITESSE_MM_S = VITESSE_TR_MIN / 60 * math.pi * DIAMETRE_PRIMITIF_MM

# La course la plus longue : passage de 600 mm (le haut de la plage), plus le
# recouvrement (20 mm), la garde (10 mm) et le boudin (12 mm) du modèle
# (modele/porte/modele.py, construire).
LARGEUR_MAX_MM = 600
COURSE_MAX_MM = LARGEUR_MAX_MM + 20 + 10 + 12
# Une course qui dure plus de 1,5 fois la normale s’arrête en défaut (spec).
FACTEUR_DELAI_MAX = 1.5
DUREE_COURSE_MAX_S = FACTEUR_DELAI_MAX * COURSE_MAX_MM / VITESSE_MM_S

# Annonces de vendeurs du JGY-370 12 V 10 tr/min (à mesurer).
COURANT_A_VIDE_A = 0.08
COURANT_CALAGE_A = 1.0
COUPLE_CALAGE_NM = 20 * 0.0980665  # 20 kg·cm

# Codeur à effet Hall, sur l’arbre du moteur, avant le réducteur : 11 impulsions
# par tour et par voie, deux voies, deux fronts chacune. Réducteur annoncé de
# 1:576 à 1:600 selon les vendeurs du modèle à 10 tr/min (à mesurer).
IMPULSIONS_CODEUR = 11
REDUCTION = 600
FRONTS_CODEUR_PAR_TOUR = IMPULSIONS_CODEUR * 4 * REDUCTION  # par tour de pignon

# Plafond matériel de la force au bord du vantail, au calage (spec).
FORCE_PLAFOND_N = 50

# DRV8871 : courant de régulation I_TRIP (A) = 64 / R_ILIM (kΩ) (fiche TI).
CONSTANTE_ILIM = 64

# Série E24 (une décade).
E24 = (1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0,
       3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1)


def _e24(decalage: int, r: float) -> float:
    decade = 10 ** math.floor(math.log10(r))
    valeurs = [v * decade for v in E24] + [10 * decade]
    i = min(range(len(valeurs)), key=lambda k: abs(valeurs[k] - r))
    j = i + decalage
    if j < 0:
        return E24[-1] * decade / 10
    if j >= len(valeurs):
        return E24[1] * decade * 10
    return round(valeurs[j], 6)


def e24_precedente(r_kohm: float) -> float:
    """La valeur E24 juste en dessous d’une valeur E24."""
    return _e24(-1, r_kohm)


def courant_pour_force(force_n: float) -> float:
    """Courant du moteur (A) qui donne cette force au bord du vantail.

    Modèle linéaire du moteur à courant continu entre le courant à vide et le
    calage ; la force passe par le rayon primitif du pignon.
    """
    couple = force_n * DIAMETRE_PRIMITIF_MM / 2 / 1000
    return COURANT_A_VIDE_A + (COURANT_CALAGE_A - COURANT_A_VIDE_A) * couple / COUPLE_CALAGE_NM


def force_au_calage(r_kohm: float) -> float:
    """Force (N) au bord du vantail quand le DRV8871 limite le courant."""
    courant = CONSTANTE_ILIM / r_kohm
    couple = (courant - COURANT_A_VIDE_A) / (COURANT_CALAGE_A - COURANT_A_VIDE_A) * COUPLE_CALAGE_NM
    return couple / (DIAMETRE_PRIMITIF_MM / 2 / 1000)


def resistance_ilim() -> float:
    """La plus petite valeur E24 (kΩ) qui tient la force sous le plafond."""
    r = CONSTANTE_ILIM / courant_pour_force(FORCE_PLAFOND_N)
    valeur = _e24(0, r)
    while force_au_calage(valeur) > FORCE_PLAFOND_N:
        valeur = _e24(1, valeur)
    return valeur


def kohm(r: float) -> str:
    """« 220k », « 4k7 »."""
    if r >= 10:
        return f"{r:g}k"
    entier, _, decimales = f"{r:g}".partition(".")
    return f"{entier}k{decimales}" if decimales else f"{entier}k"
