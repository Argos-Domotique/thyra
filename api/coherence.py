"""Chaque élément du contrat existe-t-il sur les deux transports ?"""

from __future__ import annotations

import contrat
from openapi import SCHEMA_DE_CATEGORIE


def manquants(c: dict, table: list[dict], doc: dict) -> list[str]:
    """Les éléments absents de la table Modbus ou de l’OpenAPI, triés."""
    sur_modbus = {l["nom"] for l in table}
    schemas = doc["components"]["schemas"]
    absents = []
    for categorie, e in contrat.elements_a_valeur(c):
        if e["nom"] not in sur_modbus:
            absents.append(f"{e['nom']} manque sur Modbus")
        if e["nom"] not in schemas.get(SCHEMA_DE_CATEGORIE[categorie], {}).get("properties", {}):
            absents.append(f"{e['nom']} manque sur HTTP")
    for e in c["commandes"]:
        if e["nom"] not in sur_modbus:
            absents.append(f"{e['nom']} manque sur Modbus")
        if "post" not in doc["paths"].get(f"/commandes/{e['nom']}", {}):
            absents.append(f"{e['nom']} manque sur HTTP")
    return sorted(absents)
