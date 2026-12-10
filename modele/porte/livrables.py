"""Écrit les livrables du modèle dans un dossier : une vue 3D .glb par
préréglage, vantail fermé."""

from __future__ import annotations

from pathlib import Path

from parametres import PREREGLAGES, Parametres
from porte.export import glb
from porte.modele import construire


def nom_fichier(prereglage: str) -> str:
    """« 350 × 450 » → « porte-350x450.glb »."""
    return "porte-" + prereglage.replace(" × ", "x") + ".glb"


def ecrire_livrables(dossier: Path,
                     prereglages: dict[str, Parametres] | None = None) -> list[Path]:
    prereglages = PREREGLAGES if prereglages is None else prereglages
    dossier.mkdir(parents=True, exist_ok=True)
    ecrits = []
    for nom, parametres in prereglages.items():
        chemin = dossier / nom_fichier(nom)
        chemin.write_bytes(glb(construire(parametres), nom))
        ecrits.append(chemin)
    return ecrits
