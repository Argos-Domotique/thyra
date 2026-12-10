"""Écrit les livrables du modèle dans un dossier, par préréglage : une vue 3D
.glb, vantail fermé, et la liste des pièces chiffrée en CSV."""

from __future__ import annotations

from pathlib import Path

from parametres import PREREGLAGES, Parametres
from porte.chiffrage import chiffrer, csv_chiffrage
from porte.export import glb
from porte.modele import construire
from porte.prix import table_versionnee


def _suffixe(prereglage: str) -> str:
    return prereglage.replace(" × ", "x")


def nom_fichier(prereglage: str) -> str:
    """« 350 × 450 » → « porte-350x450.glb »."""
    return f"porte-{_suffixe(prereglage)}.glb"


def nom_csv(prereglage: str) -> str:
    """« 350 × 450 » → « pieces-350x450.csv »."""
    return f"pieces-{_suffixe(prereglage)}.csv"


def ecrire_livrables(dossier: Path,
                     prereglages: dict[str, Parametres] | None = None) -> list[Path]:
    prereglages = PREREGLAGES if prereglages is None else prereglages
    prix = table_versionnee()
    dossier.mkdir(parents=True, exist_ok=True)
    ecrits = []
    for nom, parametres in prereglages.items():
        modele = construire(parametres)
        chemin = dossier / nom_fichier(nom)
        chemin.write_bytes(glb(modele, nom))
        ecrits.append(chemin)
        chemin = dossier / nom_csv(nom)
        chemin.write_text(csv_chiffrage(chiffrer(modele.pieces, prix)), "utf-8")
        ecrits.append(chemin)
    return ecrits
