"""Compile les décisions de la carte et la porte simulée en une bibliothèque.

Il ne faut qu’un compilateur C++17 (``c++``, ou celui de ``CXX``). La
bibliothèque porte l’empreinte de ses sources : elle n’est recompilée que si
elles changent.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path

ICI = Path(__file__).resolve().parent
DECISIONS = ICI.parent / "decisions"
CARTE = ICI.parent / "esp32" / "main"  # seuls ses calculs se compilent ici, pas ses pilotes
CONSTRUIT = ICI / "construit"

OPTIONS = ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Wconversion", "-Werror",
           "-fno-exceptions", "-fno-rtti", "-fPIC", "-shared", "-I", str(DECISIONS)]


def _sources() -> list[Path]:
    return sorted([*DECISIONS.glob("*.cpp"), *ICI.glob("*.cpp")])


def _empreinte(compilateur: str) -> str:
    h = hashlib.sha256(" ".join([compilateur, *OPTIONS]).encode())
    for chemin in [*_sources(), *sorted(DECISIONS.glob("*.h")), *sorted(CARTE.glob("*.h"))]:
        h.update(chemin.name.encode() + b"\0" + chemin.read_bytes())
    return h.hexdigest()[:16]


def bibliotheque() -> Path:
    """Le chemin de la bibliothèque, compilée s’il le faut."""
    compilateur = os.environ.get("CXX", "c++")
    cible = CONSTRUIT / f"porte-simulee-{_empreinte(compilateur)}.so"
    if cible.exists():
        return cible
    CONSTRUIT.mkdir(exist_ok=True)
    # Plusieurs tests peuvent compiler à la fois : chacun le sien, puis un renommage.
    provisoire = cible.with_suffix(f".{os.getpid()}")
    subprocess.run([compilateur, *OPTIONS, "-o", str(provisoire), *map(str, _sources())], check=True)
    for ancienne in CONSTRUIT.glob("*.so"):
        ancienne.unlink(missing_ok=True)
    provisoire.replace(cible)
    return cible
