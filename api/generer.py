"""Régénère les formes du contrat depuis ``api/contrat.yaml``.

    python3 api/generer.py

Écrit sous ``docs-site/static/api/`` :

- ``registres-modbus.csv`` : la table des registres Modbus RTU (« ; », virgule décimale) ;
- ``openapi.json`` : l’OpenAPI 3.1 du transport HTTP local ;
- ``contrat.json`` : le contrat et la table des registres, lus par la page « Contrat d’API ».

Échoue si un élément du contrat manque sur un transport.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

import coherence  # noqa: E402
import contrat  # noqa: E402
import modbus  # noqa: E402
import openapi  # noqa: E402

DEPOT = ICI.parent
LIVRABLES = DEPOT / "docs-site" / "static" / "api"
NOM_CSV = "registres-modbus.csv"
NOM_OPENAPI = "openapi.json"
NOM_CONTRAT = "contrat.json"

COLONNES = ["table", "fonctions", "adresse", "mots", "nom", "titre", "format", "unite",
            "echelle", "valeurs", "absente", "acces", "usine"]


def _cellule(valeur) -> str:
    if valeur is None:
        return ""
    if isinstance(valeur, float):
        texte = f"{valeur:.10f}".rstrip("0").rstrip(".")
        return texte.replace(".", ",")
    texte = str(valeur)
    if ";" in texte or "\n" in texte:
        raise ValueError(f"cellule CSV impossible : {texte!r}")
    return texte


def csv_modbus(table: list[dict]) -> str:
    lignes = [";".join(COLONNES)]
    lignes += [";".join(_cellule(l[k]) for k in COLONNES) for l in table]
    return "\n".join(lignes) + "\n"


def _json(donnees) -> str:
    return json.dumps(donnees, ensure_ascii=False, indent=2) + "\n"


def ecrire_tout(dossier: Path = LIVRABLES) -> list[Path]:
    c = contrat.charger()
    table = modbus.table(c)
    doc = openapi.document(c)
    absents = coherence.manquants(c, table, doc)
    if absents:
        raise SystemExit("Contrat incomplet sur un transport : " + " ; ".join(absents))
    dossier.mkdir(parents=True, exist_ok=True)
    fichiers = {
        NOM_CSV: csv_modbus(table),
        NOM_OPENAPI: _json(doc),
        NOM_CONTRAT: _json({"contrat": c, "registres": table}),
    }
    ecrits = []
    for nom, texte in fichiers.items():
        chemin = dossier / nom
        chemin.write_text(texte, encoding="utf-8")
        ecrits.append(chemin)
    return ecrits


if __name__ == "__main__":
    for chemin in ecrire_tout():
        print(chemin.relative_to(DEPOT))
