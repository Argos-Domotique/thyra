"""La table des registres Modbus RTU, tirée du contrat.

Trois tables Modbus :

- ``entree`` (registres d’entrée, fonction 04) : ce qui se lit seulement, état,
  défauts, suivi, mesures et réglages en lecture seule ; la version du contrat
  occupe toujours les registres 0 et 1 ;
- ``maintien`` (registres de maintien, fonctions 03, 06 et 16) : les réglages ;
- ``bobine`` (bobines, fonction 05) : les commandes ; écrire 1 lance la commande.

Une valeur sur 32 bits prend deux registres, mot de poids fort en premier.
``table`` refuse un élément sans place dans la table, ou deux éléments qui
partagent un registre.
"""

from __future__ import annotations

import contrat

TABLES = ["entree", "maintien", "bobine"]
FONCTIONS = {"entree": "04", "maintien": "03, 06, 16", "bobine": "05"}
ACCES = {"entree": "lecture", "maintien": "lecture et écriture", "bobine": "écriture"}


class TableInvalide(ValueError):
    pass


def _format(e: dict) -> str:
    t = e["type"]
    if t == "defauts":
        return "bits"
    if t in ("decimal", "horodatage"):
        return "int32" if t == "decimal" else "uint32"
    if t == "entier":
        if e["min"] < 0:
            return "int16" if e["min"] >= -2**15 and e["max"] < 2**15 else "int32"
        return "uint16" if e["max"] < 2**16 else "uint32"
    return "uint16"


def _absente(fmt: str) -> int:
    return {"uint16": 2**16 - 1, "int16": -2**15, "uint32": 2**32 - 1, "int32": -2**31}[fmt]


def _valeurs(c: dict, e: dict) -> str:
    t = e["type"]
    if t == "enumeration":
        return ", ".join(f"{v['code']} {v['nom']}" for v in e["valeurs"])
    if t == "booleen":
        return "0 non, 1 oui"
    if t == "defauts":
        return ", ".join(f"bit {d['code'] - 1} {d['nom']}" for d in c["defauts"])
    if t == "defaut":
        return ", ".join(["0 aucun"] + [f"{d['code']} {d['nom']}" for d in c["defauts"]])
    if t == "horodatage":
        return "secondes depuis le 1er janvier 1970, UTC"
    return f"{e['min']} à {e['max']}"


def coder(e: dict, valeur, fmt: str | None = None) -> int:
    """La valeur du contrat telle que Modbus la porte."""
    fmt = fmt or _format(e)
    if valeur is None:
        return _absente(fmt)
    t = e["type"]
    if t == "enumeration":
        return next(v["code"] for v in e["valeurs"] if v["nom"] == valeur)
    if t == "booleen":
        return int(valeur)
    if t == "decimal":
        return round(valeur * 10 ** e["decimales"])
    return int(valeur)


def _ligne(c: dict, table: str, e: dict) -> dict:
    fmt = _format(e)
    ligne = {
        "table": table,
        "fonctions": FONCTIONS[table],
        "adresse": e["registre"],
        "mots": 2 if fmt.endswith("32") else 1,
        "nom": e["nom"],
        "titre": e["titre"],
        "format": fmt,
        "unite": e.get("unite", ""),
        "echelle": 10 ** -e["decimales"] if e["type"] == "decimal" else 1,
        "valeurs": _valeurs(c, e),
        "absente": _absente(fmt) if e.get("facultatif") else None,
        "acces": ACCES[table],
        "usine": coder(e, e["usine"], fmt) if "usine" in e else None,
    }
    return ligne


def _lignes_version(c: dict) -> list[dict]:
    majeure, mineure = contrat.version(c)
    lignes = []
    for adresse, (nom, titre, valeur) in enumerate([
        ("version_majeure", "Version du contrat (majeure)", majeure),
        ("version_mineure", "Version du contrat (mineure)", mineure),
    ]):
        lignes.append({
            "table": "entree", "fonctions": FONCTIONS["entree"], "adresse": adresse, "mots": 1,
            "nom": nom, "titre": titre, "format": "uint16", "unite": "", "echelle": 1,
            "valeurs": str(valeur), "absente": None, "acces": ACCES["entree"], "usine": None,
            "valeur": valeur,
        })
    return lignes


def table(c: dict) -> list[dict]:
    lignes = _lignes_version(c)
    for categorie, e in contrat.elements_a_valeur(c):
        if "registre" not in e:
            raise TableInvalide(f"{e['nom']} manque sur Modbus : aucun « registre »")
        modifiable = categorie == "reglages" and not e.get("lecture_seule")
        lignes.append(_ligne(c, "maintien" if modifiable else "entree", e))
    for e in c["commandes"]:
        if "bobine" not in e:
            raise TableInvalide(f"{e['nom']} manque sur Modbus : aucune « bobine »")
        lignes.append({
            "table": "bobine", "fonctions": FONCTIONS["bobine"], "adresse": e["bobine"], "mots": 1,
            "nom": e["nom"], "titre": e["titre"], "format": "bit", "unite": "", "echelle": 1,
            "valeurs": "écrire 1 (0xFF00) lance la commande", "absente": None,
            "acces": ACCES["bobine"], "usine": None,
        })

    occupes: dict[tuple[str, int], str] = {}
    for l in lignes:
        if not isinstance(l["adresse"], int) or not 0 <= l["adresse"] <= 0xFFFF - l["mots"] + 1:
            raise TableInvalide(f"{l['nom']} : adresse Modbus {l['adresse']!r} invalide")
        for k in range(l["mots"]):
            cle = (l["table"], l["adresse"] + k)
            if cle in occupes:
                raise TableInvalide(
                    f"{occupes[cle]} et {l['nom']} partagent le registre {cle[1]} ({cle[0]})")
            occupes[cle] = l["nom"]

    return sorted(lignes, key=lambda l: (TABLES.index(l["table"]), l["adresse"]))
