"""Régénère les en-têtes que le programme tire d’une autre source.

    python3 programme/generer.py

- ``decisions/contrat.h`` depuis ``api/contrat.yaml`` ;
- ``decisions/seuils.h`` depuis ``seuils.py`` ;
- ``esp32/main/broches.h`` depuis ``electronique/carte.py``, la source du schéma ;
- ``esp32/main/montage.h`` depuis ``electronique/moteur.py`` et ``bilan.py``.

Adresses Modbus, bornes, broches, données du moteur : rien n’est recopié dans le
programme, et la CI compare ces en-têtes à leurs sources.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parent
sys.path.insert(0, str(DEPOT / "api"))

import contrat  # noqa: E402
import modbus  # noqa: E402

import seuils  # noqa: E402  (met aussi electronique/ sur le chemin)

import bilan  # noqa: E402
import carte  # noqa: E402
import moteur  # noqa: E402

ENTETE = ICI / "decisions" / "contrat.h"
ENTETE_SEUILS = ICI / "decisions" / "seuils.h"
ENTETE_BROCHES = ICI / "esp32" / "main" / "broches.h"
ENTETE_MONTAGE = ICI / "esp32" / "main" / "montage.h"


def _enumeration(nom: str, valeurs: list[tuple[str, int]]) -> list[str]:
    return [f"enum class {nom} : uint16_t {{",
            *(f"    {v} = {code}," for v, code in valeurs), "};", ""]


def _nom_de_type(nom: str) -> str:
    return "".join(mot.capitalize() for mot in nom.split("_"))


def _bornes(e: dict) -> tuple[int, int]:
    """La plus petite et la plus grande valeur admises, telles que Modbus les porte."""
    if e["type"] == "enumeration":
        codes = sorted(v["code"] for v in e["valeurs"])
        if codes != list(range(codes[0], codes[0] + len(codes))):
            raise ValueError(f"{e['nom']} : le programme attend des codes qui se suivent, pas {codes}")
        return codes[0], codes[-1]
    if e["type"] == "booleen":
        return 0, 1
    if e["type"] == "horodatage":
        # Tous les bits à 1 se lit « absente » : ce n’est pas une heure.
        return 0, modbus.coder(e, None) - 1
    return modbus.coder(e, e["min"]), modbus.coder(e, e["max"])


def _valeurs_au_soleil(e: dict) -> int:
    """Un bit par code qui exige des coordonnées."""
    if e["type"] == "booleen":
        return 0b10 if e.get("exige_coordonnees") else 0
    return sum(1 << v["code"] for v in e.get("valeurs", []) if v.get("exige_coordonnees"))


def _booleen(valeur: bool) -> str:
    return "true" if valeur else "false"


def _entier(valeur: int) -> str:
    return f"INT64_C({valeur})"


def entete(c: dict) -> str:
    table = modbus.table(c)
    lectures = [l for l in table if l["table"] == "entree"]
    reglages = [l for l in table if l["table"] == "maintien"]
    elements = {e["nom"]: e for _, e in contrat.elements_a_valeur(c)}
    majeure, mineure = contrat.version(c)
    verrouilles = sum(1 << d["code"] - 1 for d in c["defauts"] if d["verrouille"])

    lignes = [
        "// Généré depuis api/contrat.yaml par « python3 programme/generer.py » : ne pas retoucher.",
        "#pragma once", "",
        "#include <cstdint>", "",
        "namespace thyra::contrat {", "",
        f"inline constexpr uint16_t VERSION_MAJEURE = {majeure};",
        f"inline constexpr uint16_t VERSION_MINEURE = {mineure};",
        f"inline constexpr uint32_t VITESSE_BAUDS = {c['transports']['modbus']['vitesse_bauds']};",
        "",
        *_enumeration("Etat", [(v["nom"], v["code"]) for v in c["etat_principal"]["valeurs"]]),
        *_enumeration("Defaut", [("aucun", 0)] + [(d["nom"], d["code"]) for d in c["defauts"]]),
        "// Un bit par défaut (code - 1), comme le registre « defauts ».",
        f"inline constexpr uint16_t DEFAUTS_VERROUILLES = {verrouilles:#06x};", "",
        "// Le code d’une commande est sa bobine.",
        *_enumeration("Commande", [(e["nom"], e["bobine"]) for e in c["commandes"]]),
    ]
    for l in reglages:
        e = elements[l["nom"]]
        if e["type"] == "enumeration":
            lignes += _enumeration(_nom_de_type(e["nom"]), [(v["nom"], v["code"]) for v in e["valeurs"]])

    lignes += [
        "// Ce qui se lit seulement (registres d’entrée), dans l’ordre de REGISTRES_LECTURES.",
        *_enumeration("Lecture", [(l["nom"], k) for k, l in enumerate(lectures)]),
        "struct Registre {", "    uint16_t adresse;", "    uint8_t mots;", "};", "",
        "inline constexpr Registre REGISTRES_LECTURES[] = {",
        *(f"    {{{l['adresse']}, {l['mots']}}},  // {l['nom']}" for l in lectures),
        "};", "",
        "// Les réglages (registres de maintien), dans l’ordre de REGLAGES.",
        *_enumeration("Reglage", [(l["nom"], k) for k, l in enumerate(reglages)]),
        "// Les valeurs sont telles que Modbus les porte (latitude en millionièmes de degré).",
        "struct DescriptionReglage {",
        "    Registre registre;",
        "    bool signe;",
        "    int64_t min;",
        "    int64_t max;",
        "    bool facultatif;",
        "    int64_t absente;  // seulement si « facultatif »",
        "    int64_t usine;    // 0 pour l’heure, qui n’en a pas",
        "    uint32_t au_soleil;  // un bit par valeur qui exige des coordonnées",
        "};", "",
        "inline constexpr DescriptionReglage REGLAGES[] = {",
    ]
    for l in reglages:
        e = elements[l["nom"]]
        mini, maxi = _bornes(e)
        champs = [
            f"{{{l['adresse']}, {l['mots']}}}", _booleen(l["format"].startswith("int")),
            _entier(mini), _entier(maxi),
            _booleen(l["absente"] is not None), _entier(l["absente"] or 0),
            _entier(l["usine"] or 0), f"{_valeurs_au_soleil(e):#x}",
        ]
        lignes.append(f"    {{{', '.join(champs)}}},  // {l['nom']}")
    lignes += [
        "};", "",
        f"inline constexpr unsigned NOMBRE_REGLAGES = {len(reglages)};", "",
        "// Un horodatage facultatif sans valeur.",
        f"inline constexpr uint32_t HORODATAGE_ABSENT = {modbus.coder({'type': 'horodatage'}, None):#x};", "",
        "}  // namespace thyra::contrat",
    ]
    return "\n".join(lignes) + "\n"


def entete_seuils() -> str:
    return f"""\
// Généré depuis programme/seuils.py par « python3 programme/generer.py » : ne pas retoucher.
//
// Seuils PROVISOIRES, tirés d’annonces de vendeurs : à calibrer à « essai-porte ».
#pragma once

#include <cstdint>

namespace thyra::seuils {{

inline constexpr uint16_t COURANT_OBSTACLE_MA = {seuils.COURANT_OBSTACLE_MA};
inline constexpr uint32_t PERSISTANCE_COURANT_MS = {seuils.PERSISTANCE_COURANT_MS};
inline constexpr int32_t VITESSE_OBSTACLE_UM_S = {seuils.VITESSE_OBSTACLE_UM_S};
inline constexpr uint32_t FENETRE_VITESSE_MS = {seuils.FENETRE_VITESSE_MS};
inline constexpr uint32_t DEMARRAGE_MS = {seuils.DEMARRAGE_MS};
inline constexpr int32_t TOLERANCE_BOUT_DE_COURSE_UM = {seuils.TOLERANCE_BOUT_DE_COURSE_UM};
inline constexpr uint8_t ALLURE_APPRENTISSAGE_POURCENT = {seuils.ALLURE_APPRENTISSAGE_POURCENT};
inline constexpr uint32_t DUREE_MAX_APPRENTISSAGE_MS = {seuils.DUREE_MAX_APPRENTISSAGE_MS};

// Part de la durée normale d’une course : une règle de la spec, pas un seuil à calibrer.
inline constexpr uint32_t DUREE_MAX_POURCENT = {seuils.DUREE_MAX_POURCENT};

}}  // namespace thyra::seuils
"""


def entete_broches() -> str:
    broches = [f"inline constexpr gpio_num_t {reseau} = GPIO_NUM_{gpio.removeprefix('GPIO')};  // {usage}"
               for gpio, (reseau, usage) in carte.AFFECTATION_ESP32.items()]
    return "\n".join([
        "// Généré depuis electronique/carte.py, la source du schéma, par « python3 programme/generer.py » :",
        "// ne pas retoucher.",
        "#pragma once", "",
        '#include "soc/gpio_num.h"', "",
        "namespace thyra::broches {", "",
        *broches, "",
        "}  // namespace thyra::broches",
    ]) + "\n"


def entete_montage() -> str:
    return f"""\
// Généré depuis electronique/moteur.py et bilan.py par « python3 programme/generer.py » : ne pas retoucher.
//
// Le codeur est une annonce de vendeur : à mesurer à « essai-porte ».
#pragma once

#include <cstdint>

namespace thyra::montage {{

// Le chemin du vantail pour un tour de pignon, et les fronts du codeur pendant ce tour.
inline constexpr int32_t PERIMETRE_PIGNON_UM = {round(math.pi * moteur.DIAMETRE_PRIMITIF_MM * 1000)};
inline constexpr int32_t FRONTS_CODEUR_PAR_TOUR = {moteur.FRONTS_CODEUR_PAR_TOUR};

inline constexpr uint16_t TENSION_MOTEUR_MV = {round(bilan.TENSION_MOTEUR_V * 1000)};  // moyenne, à pleine allure
inline constexpr uint16_t TENSION_RESERVE_PLEINE_MV = {round(bilan.TENSION_CHARGE_V * 1000)};

}}  // namespace thyra::montage
"""


if __name__ == "__main__":
    for chemin, texte in [(ENTETE, entete(contrat.charger())), (ENTETE_SEUILS, entete_seuils()),
                          (ENTETE_BROCHES, entete_broches()), (ENTETE_MONTAGE, entete_montage())]:
        chemin.write_text(texte, encoding="utf-8")
        print(chemin.relative_to(DEPOT))
