"""Prépare le programme compilé pour la Release et pour le site.

    programme/esp32/compiler.sh
    python3 programme/esp32/livrer.py v0.1.0

Écrit ``construit/livraison/`` : les images à écrire dans la carte, et
``thyra-programme.json`` qui dit où. Les images restent séparées : réunies en un
seul fichier, elles effaceraient la mémoire permanente, qui est entre elles.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
CONSTRUIT = ICI / "construit"
LIVRAISON = CONSTRUIT / "livraison"
MANIFESTE = "thyra-programme.json"

_NOMS = {0x0: "thyra-amorce.bin", 0x8000: "thyra-partitions.bin", 0x20000: "thyra-porte.bin"}
_PUCES = {"esp32s3": "ESP32-S3"}  # nom d’ESP-IDF : nom que la puce se donne à l’installation
_SECTEUR = 0x1000  # la mémoire flash s’efface par secteurs entiers


class Refus(Exception):
    """Ce programme ne peut pas être livré."""


def partitions() -> dict[str, tuple[int, int]]:
    """Début et taille de chaque partition de ``partitions.csv``."""
    lignes = (ligne.split("#")[0].split(",") for ligne in (ICI / "partitions.csv").read_text("utf-8").splitlines())
    return {c[0].strip(): (int(c[3], 0), int(c[4], 0)) for c in lignes if len(c) >= 5}


def _verifier(debut: int, taille: int) -> None:
    fin = -(-(debut + taille) // _SECTEUR) * _SECTEUR
    memoire, longueur = partitions()["memoire"]
    if debut < memoire + longueur and memoire < fin:
        raise Refus(f"l’image écrite en {debut:#x} effacerait la partition « memoire » : réglages et apprentissage")
    if debut not in _NOMS:
        raise Refus(f"image inattendue en {debut:#x}")


def livrer(construit: Path, livraison: Path, version: str) -> None:
    """Écrit dans ``livraison`` les images de ``construit`` et leur manifeste."""
    arguments = json.loads((construit / "flasher_args.json").read_text("utf-8"))
    images = {int(debut, 16): (construit / nom).read_bytes() for debut, nom in arguments["flash_files"].items()}
    for debut, octets in images.items():
        _verifier(debut, len(octets))

    shutil.rmtree(livraison, ignore_errors=True)
    livraison.mkdir(parents=True)
    fichiers = []
    for debut, octets in sorted(images.items()):
        (livraison / _NOMS[debut]).write_bytes(octets)
        # MD5 : le seul calcul que la puce sache faire sur ce qu’elle vient d’écrire.
        fichiers.append({"nom": _NOMS[debut], "adresse": debut, "taille": len(octets),
                         "md5": hashlib.md5(octets, usedforsecurity=False).hexdigest()})
    manifeste = {"version": version, "puce": _PUCES[arguments["extra_esptool_args"]["chip"]], "fichiers": fichiers}
    (livraison / MANIFESTE).write_text(json.dumps(manifeste, indent=2) + "\n", "utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage : python3 programme/esp32/livrer.py <version>")
    try:
        livrer(CONSTRUIT, LIVRAISON, sys.argv[1])
    except Refus as refus:
        sys.exit(f"pas livré : {refus}")
    print(LIVRAISON)
