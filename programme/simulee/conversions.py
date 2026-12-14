"""Les calculs des pilotes de la carte (``esp32/main/conversions.h``), vus de Python."""

from __future__ import annotations

import ctypes
from functools import cache

from .construction import bibliotheque


@cache
def _fonction(nom: str, resultat, *arguments):
    f = getattr(ctypes.CDLL(str(bibliotheque())), f"conversions_{nom}")
    f.restype, f.argtypes = resultat, arguments
    return f


def chemin_um(fronts: int) -> int:
    return _fonction("chemin_um", ctypes.c_int32, ctypes.c_int32)(fronts)


def rapport_pourmille(allure_pourcent: int, tension_mv: int) -> int:
    return _fonction("rapport_pourmille", ctypes.c_uint16, ctypes.c_uint8, ctypes.c_uint16)(allure_pourcent, tension_mv)


def courant_moteur_ma(brut: int, rapport: int) -> int:
    return _fonction("courant_moteur_ma", ctypes.c_uint16, ctypes.c_int16, ctypes.c_uint16)(brut, rapport)


def tension_mv(brut: int) -> int:
    return _fonction("tension_mv", ctypes.c_uint16, ctypes.c_uint16)(brut)
