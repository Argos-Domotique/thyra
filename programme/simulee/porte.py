"""Une porte simulée, vue de Python : on agit sur elle comme le monde extérieur.

Les décisions qui tournent sont celles de la carte (``programme/decisions``) ;
seuls la mécanique et les composants sont imités (``porte_simulee.cpp``).
"""

from __future__ import annotations

import csv
import ctypes
import sys
from functools import cache
from pathlib import Path

from .construction import bibliotheque

DEPOT = Path(__file__).resolve().parents[2]
sys.path.append(str(DEPOT / "electronique"))

import moteur  # noqa: E402

REGISTRES = DEPOT / "docs-site" / "static" / "api" / "registres-modbus.csv"

TRAME_MAX = 256
MEMOIRE_MAX = 256
LIGNE_USB_MAX = 513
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
        ("porte_perdre_l_heure", None, [porte]),
        ("porte_lire", ctypes.c_bool, [porte, ctypes.c_uint16, ctypes.POINTER(ctypes.c_int64)]),
        ("porte_regler", ctypes.c_bool, [porte, ctypes.POINTER(ctypes.c_uint16),
                                         ctypes.POINTER(ctypes.c_int64), ctypes.c_size_t]),
        ("porte_enfoncer_bouton", None, [porte, ctypes.c_bool]),
        ("porte_redemarrer", None, [porte]),
        ("porte_memoire", ctypes.c_size_t, [porte, ctypes.c_char_p]),
        ("porte_remplacer_memoire", None, [porte, ctypes.c_char_p, ctypes.c_size_t]),
        ("porte_alimenter", None, [porte, ctypes.c_bool]),
        ("porte_endormie", ctypes.c_bool, [porte]),
        ("porte_reveil_utc", ctypes.c_bool, [porte, ctypes.POINTER(ctypes.c_uint32)]),
        ("porte_poser_obstacle", ctypes.c_bool, [porte, ctypes.c_double]),
        ("porte_retirer_obstacle", None, [porte]),
        ("porte_changer_allure", None, [porte, ctypes.c_double, ctypes.c_uint16]),
        ("porte_taire_capteur", None, [porte, ctypes.c_bool, ctypes.c_bool]),
        ("porte_pousser", None, [porte, ctypes.c_double]),
        ("porte_led", ctypes.c_uint8, [porte]),
        ("led_montree", ctypes.c_uint8, [ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint64]),
        ("porte_position_mm", ctypes.c_double, [porte]),
        ("porte_echanger", ctypes.c_size_t, [porte, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p]),
        ("porte_recevoir_usb", ctypes.c_size_t, [porte, ctypes.c_char, ctypes.c_char_p]),
    ]:
        fonction = getattr(b, nom)
        fonction.restype, fonction.argtypes = resultat, arguments
    return b


@cache
def _registres() -> dict[str, int]:
    """Le registre de chaque lecture et de chaque réglage du contrat."""
    with open(REGISTRES, encoding="utf-8") as f:
        return {l["nom"]: int(l["adresse"]) for l in csv.DictReader(f, delimiter=";") if l["table"] != "bobine"}


def led_montree(etat: int, defauts: int, temps_ms: int) -> str:
    """Ce que les décisions montrent à la LED pour cet état et ces défauts (codes du contrat)."""
    return LEDS[_bibliotheque().led_montree(etat, defauts, temps_ms)]


class PorteSimulee:
    """Une porte et son temps, qui n’avance que par ``avancer``. À fermer (``with``).

    Elle connaît déjà sa course, sauf ``neuve``. ``position_mm`` remplace
    ``ouverte`` pour un vantail trouvé entre les deux. ``memoire`` remplace ce
    qu’elle connaît par la mémoire permanente d’une autre carte.
    """

    def __init__(self, *, adresse: int = 1, ouverte: bool = False, debrayee: bool = False,
                 heure_utc: int = 1_800_000_000, course_mm: float = COURSE_350_MM,
                 position_mm: float | None = None, rangement: str = "droite", neuve: bool = False,
                 memoire: bytes | None = None):
        if not 1 <= adresse <= 16:
            raise ValueError(f"adresse {adresse} : attendue de 1 à 16")
        if rangement not in ("gauche", "droite"):
            raise ValueError(f"rangement {rangement} : attendu « gauche » ou « droite »")
        if position_mm is None:
            position_mm = course_mm if ouverte else 0
        self.course_mm = course_mm
        self._heure_ms = heure_utc * 1000
        self._b = _bibliotheque()
        self._porte = self._b.porte_creer(_Caracteristiques(
            adresse=adresse, position_mm=position_mm, rangee_a_droite=rangement == "droite", neuve=neuve,
            debrayee=debrayee, heure_utc=heure_utc,
            course_mm=course_mm, vitesse_mm_s=moteur.VITESSE_MM_S,
            courant_mouvement_ma=COURANT_MOUVEMENT_MA, courant_calage_ma=COURANT_CALAGE_MA))
        if memoire is not None:
            self._b.porte_remplacer_memoire(self._porte, memoire, len(memoire))

    def __enter__(self) -> PorteSimulee:
        return self

    def __exit__(self, *_) -> None:
        self._b.porte_detruire(self._porte)
        self._porte = None

    def avancer(self, duree_s: float) -> None:
        """Fait passer le temps."""
        duree_ms = round(duree_s * 1000)
        self._b.porte_avancer(self._porte, duree_ms)
        self._heure_ms += duree_ms

    @property
    def heure_utc(self) -> int:
        """L’heure qu’il est autour de la porte, quoi qu’en dise son horloge."""
        return self._heure_ms // 1000

    def echanger(self, trame: bytes) -> bytes:
        """La réponse de la porte à une trame Modbus RTU ; vide si elle se tait."""
        reponse = ctypes.create_string_buffer(TRAME_MAX)
        longueur = self._b.porte_echanger(self._porte, trame, len(trame), reponse)
        return reponse.raw[:longueur]

    def echanger_usb(self, octets: bytes) -> bytes:
        """Ce que la porte rend sur son port USB à ces octets, coupés n’importe où ; vide si elle se tait."""
        ligne = ctypes.create_string_buffer(LIGNE_USB_MAX)
        rendu = b""
        for octet in octets:
            longueur = self._b.porte_recevoir_usb(self._porte, bytes([octet]), ligne)
            rendu += ligne.raw[:longueur]
        return rendu

    def lire(self, nom: str) -> int:
        """Une lecture ou un réglage du contrat, sans passer par Modbus : aucun contrôleur ne parle.

        Endormie, la porte rend ce qu’elle savait en s’endormant, l’heure comprise.
        """
        valeur = ctypes.c_int64()
        if not self._b.porte_lire(self._porte, _registres()[nom], ctypes.byref(valeur)):
            raise ValueError(f"{nom} : la porte ne le connaît pas")
        return valeur.value

    def regler(self, **reglages: int) -> None:
        """Écrit ensemble des réglages du contrat, sans passer par Modbus.

        ``ValueError`` si la porte les refuse, ou si elle dort.

        Les valeurs sont telles que Modbus les porte (latitude en millionièmes de degré).
        """
        nombre = len(reglages)
        registres = (ctypes.c_uint16 * nombre)(*(_registres()[nom] for nom in reglages))
        if not self._b.porte_regler(self._porte, registres, (ctypes.c_int64 * nombre)(*reglages.values()), nombre):
            raise ValueError(f"réglages refusés : {reglages}")

    def perdre_l_heure(self) -> None:
        """La pile de l’horloge est vide : l’heure est fausse, et la porte le sait, jusqu’à ce qu’on l’écrive."""
        self._b.porte_perdre_l_heure(self._porte)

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
        """Éteint et rallume la carte, réserve comprise : il ne lui reste que sa mémoire permanente."""
        self._b.porte_redemarrer(self._porte)

    @property
    def memoire(self) -> bytes:
        """Les octets de sa mémoire permanente."""
        octets = ctypes.create_string_buffer(MEMOIRE_MAX)
        longueur = self._b.porte_memoire(self._porte, octets)
        return octets.raw[:longueur]

    def couper(self) -> None:
        """Coupe le 12 V : la porte vit sur sa réserve, qui ne s’épuise pas ici."""
        self._b.porte_alimenter(self._porte, False)

    def retablir(self) -> None:
        """Remet le 12 V."""
        self._b.porte_alimenter(self._porte, True)

    @property
    def endormie(self) -> bool:
        return self._b.porte_endormie(self._porte)

    @property
    def reveil_utc(self) -> int | None:
        """L’heure à laquelle la porte endormie a demandé à être réveillée, si elle en a demandé une."""
        heure = ctypes.c_uint32()
        return heure.value if self._b.porte_reveil_utc(self._porte, ctypes.byref(heure)) else None

    def debrayer(self) -> None:
        self._b.porte_debrayer(self._porte, True)

    def rembrayer(self) -> None:
        self._b.porte_debrayer(self._porte, False)

    def pousser(self, position_mm: float) -> None:
        """Coulisse le vantail à la main ; sans effet sur une porte embrayée."""
        self._b.porte_pousser(self._porte, position_mm)

    def poser_obstacle(self, position_mm: float) -> str:
        """Retient le vantail à cette position, du côté où il se trouve : rend « fermeture » ou « ouverture »."""
        fermeture = self._b.porte_poser_obstacle(self._porte, position_mm)
        return "fermeture" if fermeture else "ouverture"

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
