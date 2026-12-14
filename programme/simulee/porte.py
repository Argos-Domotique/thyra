"""Une porte simulée, vue de Python : on agit sur elle comme le monde extérieur.

Les décisions qui tournent sont celles de la carte (``programme/decisions``) ;
seuls la mécanique et les composants sont imités (``porte_simulee.cpp``).
"""

from __future__ import annotations

import ctypes
import sys
from functools import cache
from pathlib import Path

from .construction import bibliotheque

DEPOT = Path(__file__).resolve().parents[2]
sys.path.append(str(DEPOT / "electronique"))

import moteur  # noqa: E402

TRAME_MAX = 256
LEDS = ("eteinte", "verte", "rouge", "orange")  # l’énumération « Led » des décisions

# Ce que la course ajoute à la largeur du passage, la même pour toutes les portes.
COURSE_AU_DELA_DU_PASSAGE_MM = moteur.COURSE_MAX_MM - moteur.LARGEUR_MAX_MM
COURSE_350_MM = 350 + COURSE_AU_DELA_DU_PASSAGE_MM

COURANT_MOUVEMENT_MA = round(moteur.COURANT_A_VIDE_A * 1000)
# Vantail retenu : le pilote du moteur borne le courant (R3 de la carte).
COURANT_CALAGE_MA = round(moteur.CONSTANTE_ILIM / moteur.resistance_ilim() * 1000)


class _Caracteristiques(ctypes.Structure):
    """La structure ``Caracteristiques`` de ``porte_simulee.cpp``."""

    _fields_ = [
        ("adresse", ctypes.c_uint8),
        ("position_mm", ctypes.c_double),
        ("rangee_a_droite", ctypes.c_bool),
        ("neuve", ctypes.c_bool),
        ("debrayee", ctypes.c_bool),
        ("heure_utc", ctypes.c_uint32),
        ("course_mm", ctypes.c_double),
        ("vitesse_mm_s", ctypes.c_double),
        ("courant_mouvement_ma", ctypes.c_uint16),
        ("courant_calage_ma", ctypes.c_uint16),
    ]


@cache
def _bibliotheque() -> ctypes.CDLL:
    b = ctypes.CDLL(str(bibliotheque()))
    porte = ctypes.c_void_p
    for nom, resultat, arguments in [
        ("porte_creer", porte, [ctypes.POINTER(_Caracteristiques)]),
        ("porte_detruire", None, [porte]),
        ("porte_avancer", None, [porte, ctypes.c_uint64]),
        ("porte_debrayer", None, [porte, ctypes.c_bool]),
        ("porte_enfoncer_bouton", None, [porte, ctypes.c_bool]),
        ("porte_redemarrer", None, [porte]),
        ("porte_poser_obstacle", None, [porte, ctypes.c_double]),
        ("porte_retirer_obstacle", None, [porte]),
        ("porte_changer_allure", None, [porte, ctypes.c_double, ctypes.c_uint16]),
        ("porte_taire_capteur", None, [porte, ctypes.c_bool, ctypes.c_bool]),
        ("porte_pousser", None, [porte, ctypes.c_double]),
        ("porte_led", ctypes.c_uint8, [porte]),
        ("led_montree", ctypes.c_uint8, [ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint64]),
        ("porte_position_mm", ctypes.c_double, [porte]),
        ("porte_echanger", ctypes.c_size_t, [porte, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p]),
    ]:
        fonction = getattr(b, nom)
        fonction.restype, fonction.argtypes = resultat, arguments
    return b


def led_montree(etat: int, defauts: int, temps_ms: int) -> str:
    """Ce que les décisions montrent à la LED pour cet état et ces défauts (codes du contrat)."""
    return LEDS[_bibliotheque().led_montree(etat, defauts, temps_ms)]


class PorteSimulee:
    """Une porte et son temps, qui n’avance que par ``avancer``. À fermer (``with``).

    Elle connaît déjà sa course, sauf ``neuve``. ``position_mm`` remplace
    ``ouverte`` pour un vantail trouvé entre les deux.
    """

    def __init__(self, *, adresse: int = 1, ouverte: bool = False, debrayee: bool = False,
                 heure_utc: int = 1_800_000_000, course_mm: float = COURSE_350_MM,
                 position_mm: float | None = None, rangement: str = "droite", neuve: bool = False):
        if not 1 <= adresse <= 16:
            raise ValueError(f"adresse {adresse} : attendue de 1 à 16")
        if rangement not in ("gauche", "droite"):
            raise ValueError(f"rangement {rangement} : attendu « gauche » ou « droite »")
        if position_mm is None:
            position_mm = course_mm if ouverte else 0
        self.course_mm = course_mm
        self._b = _bibliotheque()
        self._porte = self._b.porte_creer(_Caracteristiques(
            adresse=adresse, position_mm=position_mm, rangee_a_droite=rangement == "droite", neuve=neuve,
            debrayee=debrayee, heure_utc=heure_utc,
            course_mm=course_mm, vitesse_mm_s=moteur.VITESSE_MM_S,
            courant_mouvement_ma=COURANT_MOUVEMENT_MA, courant_calage_ma=COURANT_CALAGE_MA))

    def __enter__(self) -> PorteSimulee:
        return self

    def __exit__(self, *_) -> None:
        self._b.porte_detruire(self._porte)
        self._porte = None

    def avancer(self, duree_s: float) -> None:
        """Fait passer le temps."""
        self._b.porte_avancer(self._porte, round(duree_s * 1000))

    def echanger(self, trame: bytes) -> bytes:
        """La réponse de la porte à une trame Modbus RTU ; vide si elle se tait."""
        reponse = ctypes.create_string_buffer(TRAME_MAX)
        longueur = self._b.porte_echanger(self._porte, trame, len(trame), reponse)
        return reponse.raw[:longueur]

    def enfoncer(self) -> None:
        self._b.porte_enfoncer_bouton(self._porte, True)

    def relacher(self) -> None:
        self._b.porte_enfoncer_bouton(self._porte, False)

    def appuyer(self, duree_s: float) -> None:
        """Tient le bouton enfoncé ce temps-là, le relâche, et laisse la porte s’en apercevoir."""
        self.enfoncer()
        self.avancer(duree_s)
        self.relacher()
        self.avancer(0.05)

    def redemarrer(self) -> None:
        """Coupe et remet le courant de la carte : il ne lui reste que sa mémoire permanente."""
        self._b.porte_redemarrer(self._porte)

    def debrayer(self) -> None:
        self._b.porte_debrayer(self._porte, True)

    def rembrayer(self) -> None:
        self._b.porte_debrayer(self._porte, False)

    def pousser(self, position_mm: float) -> None:
        """Coulisse le vantail à la main ; sans effet sur une porte embrayée."""
        self._b.porte_pousser(self._porte, position_mm)

    def poser_obstacle(self, position_mm: float) -> None:
        """Retient le vantail à cette position, du côté où il se trouve."""
        self._b.porte_poser_obstacle(self._porte, position_mm)

    def retirer_obstacle(self) -> None:
        self._b.porte_retirer_obstacle(self._porte)

    def changer_allure(self, *, vitesse: float = 1, courant_ma: int = COURANT_MOUVEMENT_MA) -> None:
        """L’allure du vantail que rien ne retient : part de la vitesse normale, et courant."""
        self._b.porte_changer_allure(self._porte, vitesse * moteur.VITESSE_MM_S, courant_ma)

    def taire_capteur(self, nom: str, muet: bool = True) -> None:
        """Le capteur « ouverte » ou « fermee » ne voit plus le vantail."""
        if nom not in ("ouverte", "fermee"):
            raise ValueError(f"capteur {nom} : attendu « ouverte » ou « fermee »")
        self._b.porte_taire_capteur(self._porte, nom == "ouverte", muet)

    @property
    def led(self) -> str:
        """Ce que montre la LED à cet instant ; « eteinte » aussi entre deux clignotements."""
        return LEDS[self._b.porte_led(self._porte)]

    @property
    def position_mm(self) -> float:
        """Où est le vantail : 0 fermé, ``course_mm`` ouvert."""
        return self._b.porte_position_mm(self._porte)
