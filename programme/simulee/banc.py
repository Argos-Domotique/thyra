"""Le banc d’essai : une porte simulée que le port série et la page se partagent.

Chacun vit dans son fil ; le banc ne laisse agir que l’un à la fois. Il retient
ce qu’on a fait autour de la porte (12 V, levier, obstacle), pour que la page le montre.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import cache
from threading import Lock

from .porte import COURSE_AU_DELA_DU_PASSAGE_MM, DEPOT, PorteSimulee

SITE = DEPOT / "docs-site" / "static"

# Des durées franches, loin des limites entre les gestes (README, « Bouton et LED »).
APPUIS_S = {"court": 0.3, "long": 3, "dix_secondes": 10.5}
AVANCE_MAX_S = 24 * 3600


class Refus(ValueError):
    """Un geste impossible, dit comme la page le montrera."""


@cache
def tailles() -> dict[str, dict]:
    """Le passage de chaque préréglage, d’après sa fiche d’intégration."""
    fiches = sorted((SITE / "porte").glob("integration-*.json"))
    return {f.stem.removeprefix("integration-"): json.loads(f.read_text(encoding="utf-8"))["passage"] for f in fiches}


@cache
def description() -> dict:
    """Ce que la page doit savoir une fois : le contrat et sa table Modbus, tels que publiés, et les tailles."""
    return {**json.loads((SITE / "api" / "contrat.json").read_text(encoding="utf-8")), "tailles": list(tailles())}


@dataclass
class _Autour:
    """Ce qu’on a fait autour de la porte."""

    presence_12v: bool = True
    debrayee: bool = False
    obstacle: dict | None = None
    bloques: list[str] = field(default_factory=list)  # les capteurs que le vantail n’atteint plus


class Banc:
    """À fermer (``with``)."""

    def __init__(self, *, adresse: int, heure_utc: int, taille: str, rangement: str, neuve: bool):
        self._verrou = Lock()
        self._adresse = adresse
        self._installer(heure_utc, taille, rangement, neuve)

    def __enter__(self) -> Banc:
        return self

    def __exit__(self, *_) -> None:
        with self._verrou:
            self._porte.__exit__()

    def _installer(self, heure_utc: int, taille: str, rangement: str, neuve: bool) -> None:
        passage = tailles()[taille]
        self._porte = PorteSimulee(
            adresse=self._adresse, heure_utc=heure_utc, rangement=rangement, neuve=neuve,
            course_mm=passage["largeur_mm"] + COURSE_AU_DELA_DU_PASSAGE_MM)
        self._modele = {"taille": taille, **passage, "course_mm": self._porte.course_mm, "rangement": rangement}
        self._autour = _Autour()

    def avancer(self, duree_s: float) -> None:
        with self._verrou:
            self._porte.avancer(duree_s)

    def echanger(self, trame: bytes) -> bytes:
        with self._verrou:
            return self._porte.echanger(trame)

    def voir(self) -> dict:
        """Ce que la page montre."""
        with self._verrou:
            return self._vue()

    def agir(self, geste: str, **details) -> dict:
        """Fait un geste de la page et rend ce qu’elle montre ensuite ; ``Refus`` s’il est impossible."""
        gestes = {
            "bouton": self._appuyer,
            "obstacle": self._poser_ou_retirer_l_obstacle,
            "bloquer": self._bloquer,
            "debrayer": self._debrayer,
            "couper": self._couper,
            "vider_la_pile": lambda: self._porte.perdre_l_heure(),
            "mettre_a_l_heure": lambda: self._regler({"heure": self._porte.heure_utc}),
            "regler": self._regler,
            "avancer": self._passer_le_temps,
            "changer_de_porte": self._changer_de_porte,
        }
        if geste not in gestes:
            raise Refus(f"geste inconnu : {geste}")
        with self._verrou:
            gestes[geste](**details)
            return self._vue()

    def _appuyer(self, appui: str) -> None:
        if appui not in APPUIS_S:
            raise Refus(f"appui inconnu : {appui}")
        self._porte.appuyer(APPUIS_S[appui])

    def _poser_ou_retirer_l_obstacle(self, position_mm: float | None) -> None:
        if position_mm is None:
            self._porte.retirer_obstacle()
            self._autour.obstacle = None
            return
        if not 0 < position_mm < self._porte.course_mm:
            raise Refus("un obstacle se met dans la course du vantail")
        self._autour.obstacle = {"position_mm": position_mm, "retient": self._porte.poser_obstacle(position_mm)}

    def _bloquer(self, capteur: str, bloque: bool) -> None:
        """Le vantail n’arrive plus jusqu’à ce capteur, qui ne le voit donc plus."""
        self._porte.taire_capteur(capteur, bloque)
        autres = [c for c in self._autour.bloques if c != capteur]
        self._autour.bloques = [*autres, capteur] if bloque else autres

    def _debrayer(self, debrayee: bool) -> None:
        (self._porte.debrayer if debrayee else self._porte.rembrayer)()
        self._autour.debrayee = debrayee

    def _couper(self, coupe: bool) -> None:
        (self._porte.couper if coupe else self._porte.retablir)()
        self._autour.presence_12v = not coupe

    def _regler(self, reglages: dict[str, int]) -> None:
        if self._porte.endormie:
            raise Refus("la porte dort sur sa réserve : elle n’écoute personne")
        try:
            self._porte.regler(**reglages)
        except (KeyError, ValueError):
            raise Refus("la porte refuse ces réglages : valeur hors bornes, "
                        "ou choix lié au soleil sans latitude et longitude") from None

    def _passer_le_temps(self, duree_s: float) -> None:
        if not 0 < duree_s <= AVANCE_MAX_S:
            raise Refus("on avance d’un jour au plus à la fois")
        self._porte.avancer(duree_s)

    def _changer_de_porte(self, taille: str, rangement: str, neuve: bool) -> None:
        """Une autre porte, fermée, à la même adresse et à la même heure."""
        if taille not in tailles():
            raise Refus(f"taille inconnue : {taille}")
        ancienne = self._porte
        self._installer(ancienne.heure_utc, taille, rangement, neuve)
        ancienne.__exit__()

    def _vue(self) -> dict:
        porte, autour, contrat = self._porte, self._autour, description()["contrat"]
        etat, defauts = porte.lire("etat"), porte.lire("defauts")
        return {
            "porte": self._modele,
            "etat": next(v["nom"] for v in contrat["etat_principal"]["valeurs"] if v["code"] == etat),
            "defauts": [d["nom"] for d in contrat["defauts"] if defauts >> d["code"] - 1 & 1],
            "led": porte.led,
            "position_mm": porte.position_mm,
            "endormie": porte.endormie,
            "heure_utc": porte.heure_utc,
            "horloge_utc": porte.lire("heure"),
            "reglages": {r["nom"]: porte.lire(r["nom"]) for r in contrat["reglages"]
                         if not r.get("lecture_seule") and r["nom"] != "heure"},
            "presence_12v": autour.presence_12v,
            "debrayee": autour.debrayee,
            "obstacle": autour.obstacle,
            "bloques": autour.bloques,
        }
