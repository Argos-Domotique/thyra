"""Ce que les pilotes de la carte ont d’essayable sans elle, vu de Python :
``conversions.h``, ``ds3231.h`` et ``reprise.h`` de ``esp32/main``."""

from __future__ import annotations

import ctypes
from functools import cache
from typing import NamedTuple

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


def ds3231_ecrire(heure_utc: int) -> bytes | None:
    """Les registres de l’horloge à cette heure ; ``None`` si elle ne compte pas cette année-là."""
    registres = ctypes.create_string_buffer(7)
    ecrite = _fonction("ds3231_ecrire", ctypes.c_bool, ctypes.c_uint32, ctypes.c_char_p)(heure_utc, registres)
    return registres.raw if ecrite else None


def ds3231_lire(registres: bytes) -> int | None:
    heure = ctypes.c_uint32()
    lue = _fonction("ds3231_lire", ctypes.c_bool, ctypes.c_char_p, ctypes.POINTER(ctypes.c_uint32))(
        registres, ctypes.byref(heure))
    return heure.value if lue else None


def ds3231_alarme(heure_utc: int) -> bytes | None:
    registres = ctypes.create_string_buffer(4)
    ecrite = _fonction("ds3231_alarme", ctypes.c_bool, ctypes.c_uint32, ctypes.c_char_p)(heure_utc, registres)
    return registres.raw if ecrite else None


def ds3231_heure_perdue(etat: int) -> bool:
    return _fonction("ds3231_heure_perdue", ctypes.c_bool, ctypes.c_uint8)(etat)


def heure_suivie(lectures: list[int | None]) -> int | None:
    """L’heure que donne le pilote après ces lectures, une par tour ; ``None`` : lecture manquée."""
    lues = (ctypes.c_uint32 * len(lectures))(*(l or 0 for l in lectures))
    return _fonction("heure_suivie", ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.c_size_t)(
        lues, len(lectures)) or None


SIGNAUX = ("secteur", "bouton", "alarme")  # l’énumération « Signal »


class Reveils(NamedTuple):
    """Ce que la puce endormie surveille : un signal seul, et un ensemble au même niveau."""

    seul: str
    seul_haut: bool
    ensemble: set[str]
    ensemble_haut: bool


def reveils(bouton_enfonce: bool, avec_alarme: bool) -> Reveils:
    r = ctypes.create_string_buffer(4)
    _fonction("reveils", None, ctypes.c_bool, ctypes.c_bool, ctypes.c_char_p)(bouton_enfonce, avec_alarme, r)
    seul, seul_haut, ensemble, ensemble_haut = r.raw
    return Reveils(SIGNAUX[seul], bool(seul_haut), {s for k, s in enumerate(SIGNAUX) if ensemble >> k & 1},
                   bool(ensemble_haut))


def retenue_taille() -> int:
    return _fonction("retenue_taille", ctypes.c_size_t)()


def retenue_relue(octet_abime: int | None) -> bool:
    """Une porte retenue pour un sommeil se relit-elle, cet octet abîmé entre-temps ?"""
    return _fonction("retenue_relue", ctypes.c_bool, ctypes.c_int32)(-1 if octet_abime is None else octet_abime)


def retenue_vierge_relue(octet: int) -> bool:
    """Et une mémoire où rien n’a été retenu, remplie de cet octet ?"""
    return _fonction("retenue_vierge_relue", ctypes.c_bool, ctypes.c_uint8)(octet)
