"""Lecture et validation du contrat d’API (``api/contrat.yaml``).

Le contrat est un dictionnaire tel que YAML le lit ; ``valider`` refuse ce qui
le rendrait ambigu pour un transport (nom en double, type inconnu, valeur
d’usine hors bornes, état principal autre que les quatre valeurs).
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ICI = Path(__file__).resolve().parent
SOURCE = ICI / "contrat.yaml"

ETATS = ["ouverte", "fermee", "en_mouvement", "alarme"]
TYPES = {"enumeration", "booleen", "entier", "decimal", "horodatage", "defauts", "defaut"}
CATEGORIES = ["suivi", "mesures", "reglages"]
"""Les listes d’éléments qui portent une valeur (l’état principal mis à part)."""

_NOM = re.compile(r"^[a-z][a-z0-9_]*$")


class ContratInvalide(ValueError):
    pass


def charger(chemin: Path = SOURCE) -> dict:
    with open(chemin, encoding="utf-8") as f:
        c = yaml.safe_load(f)
    valider(c)
    return c


def version(c: dict) -> tuple[int, int]:
    majeure, mineure = str(c["version"]).split(".")
    return int(majeure), int(mineure)


def elements_a_valeur(c: dict) -> list[tuple[str, dict]]:
    """(catégorie, élément) pour l’état principal puis chaque élément à valeur."""
    etat = {**c["etat_principal"], "type": "enumeration"}
    return [("etat_principal", etat)] + [(cat, e) for cat in CATEGORIES for e in c[cat]]


def _verifier_valeurs(e: dict) -> None:
    valeurs = e.get("valeurs") or []
    if not valeurs:
        raise ContratInvalide(f"{e['nom']} : une énumération sans valeurs")
    for cle in ("nom", "code"):
        vues = [v[cle] for v in valeurs]
        if len(set(vues)) != len(vues):
            raise ContratInvalide(f"{e['nom']} : {cle} de valeur en double")
    for v in valeurs:
        if not _NOM.match(v["nom"]) or not isinstance(v["code"], int) or v["code"] < 0:
            raise ContratInvalide(f"{e['nom']} : valeur {v!r} invalide")


def _valeur_admise(e: dict, valeur) -> bool:
    if valeur is None:
        return bool(e.get("facultatif"))
    t = e["type"]
    if t == "enumeration":
        return valeur in {v["nom"] for v in e["valeurs"]}
    if t == "booleen":
        return isinstance(valeur, bool)
    if t in ("entier", "decimal"):
        if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
            return False
        if t == "entier" and not isinstance(valeur, int):
            return False
        return e["min"] <= valeur <= e["max"]
    return False


def _verifier_element(e: dict) -> None:
    nom = e.get("nom", "")
    if not _NOM.match(nom):
        raise ContratInvalide(f"nom d’élément invalide : {nom!r}")
    for cle in ("titre", "description"):
        if not e.get(cle):
            raise ContratInvalide(f"{nom} : {cle} manquant")
    t = e.get("type")
    if t not in TYPES:
        raise ContratInvalide(f"{nom} : type inconnu {t!r}")
    if t == "enumeration":
        _verifier_valeurs(e)
    if t in ("entier", "decimal"):
        if "min" not in e or "max" not in e or e["min"] > e["max"]:
            raise ContratInvalide(f"{nom} : bornes min et max manquantes ou inversées")
    if t == "decimal" and not isinstance(e.get("decimales"), int):
        raise ContratInvalide(f"{nom} : nombre de décimales manquant")


def _verifier_reglage(e: dict) -> None:
    modifiable = not e.get("lecture_seule")
    if modifiable and e["type"] != "horodatage":
        if "usine" not in e:
            raise ContratInvalide(f"{e['nom']} : valeur d’usine manquante")
        if not _valeur_admise(e, e["usine"]):
            raise ContratInvalide(f"{e['nom']} : valeur d’usine {e['usine']!r} hors du type ou des bornes")


def valider(c: dict) -> None:
    if not re.fullmatch(r"\d+\.\d+", str(c.get("version", ""))):
        raise ContratInvalide("version du contrat attendue sous la forme majeure.mineure")

    etat = c["etat_principal"]
    if [v["nom"] for v in etat["valeurs"]] != ETATS:
        raise ContratInvalide(f"l’état principal doit avoir exactement les quatre valeurs {ETATS}")

    codes = [d["code"] for d in c["defauts"]]
    noms_defauts = [d["nom"] for d in c["defauts"]]
    if len(set(codes)) != len(codes) or len(set(noms_defauts)) != len(noms_defauts):
        raise ContratInvalide("défauts : nom ou code en double")
    if any(not 1 <= k <= 16 for k in codes):
        raise ContratInvalide("défauts : code attendu de 1 à 16 (un bit d’un registre Modbus)")
    for d in c["defauts"]:
        if not isinstance(d.get("verrouille"), bool) or not _NOM.match(d["nom"]):
            raise ContratInvalide(f"défaut {d['nom']!r} invalide")

    vus: set[str] = set()
    commandes = [("commandes", {**e, "type": "booleen"}) for e in c["commandes"]]
    for categorie, e in elements_a_valeur(c) + commandes:
        _verifier_element(e)
        if e["nom"] in vus:
            raise ContratInvalide(f"{e['nom']} : nom d’élément en double")
        vus.add(e["nom"])
        if categorie == "reglages":
            _verifier_reglage(e)
