"""Régénère les projets KiCad et leurs listes depuis ``carte.py``, ``commandee.py`` et ``nue.py``.

    python3 electronique/generer.py

Écrit ``electronique/thyra.kicad_sch``, ``electronique/thyra.kicad_pro`` et
``docs-site/static/electronique/modules.json`` pour les cartes à pastilles ; pour les
circuits imprimés, ``electronique/commandee/``, ``electronique/nue/`` et, dans
``docs-site/static/electronique/fabrication/``, les listes du fabricant. Les exports du
schéma et les Gerbers viennent ensuite de ``kicad-cli`` (``exporter.py``,
``fabrication.py``).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

import bilan  # noqa: E402
import carte  # noqa: E402
import fabrication  # noqa: E402
import kicad  # noqa: E402
import moteur  # noqa: E402
import pcb  # noqa: E402
from commandee import CIRCUITS  # noqa: E402
import nue  # noqa: E402

DEPOT = ICI.parent
LIVRABLES = DEPOT / "docs-site" / "static" / "electronique"
NOM_MODULES = "modules.json"


def _arrondi(x: float, chiffres: int = 3) -> float:
    return round(x, chiffres)


def liste_des_modules() -> dict:
    """La liste des modules, lisible par machine (``modules.json``)."""
    r = bilan.reserve()
    modules = []
    for m in carte.MODULES:
        c = m.consommation
        modules.append({
            "reference": m.reference,
            "module": m.valeur,
            "role": m.role,
            "consommation_annoncee": {
                "rail": c.rail, "repos_mA": c.repos_mA, "mouvement_mA": c.mouvement_mA,
                "veille_mA": c.veille_mA, "note": c.note,
            },
            "note": m.note,
        })
    return {
        "source": "electronique/carte.py",
        "avertissement": "Consommations et données du moteur annoncées par les vendeurs (ordres de grandeur), "
                         "à mesurer à la version essai-porte.",
        "modules": modules,
        "composants": [{"reference": c.reference, "valeur": c.valeur, "role": c.role}
                       for c in carte.COMPOSANTS],
        # Chaque réseau et ses broches, « référence.nom » : ce que la notice câble.
        "reseaux": {nom: [{"reference": ref, "numero": numero,
                           "broche": next(b.nom for b in carte.composant(ref).broches if b.numero == numero)}
                          for ref, numero in broches]
                    for nom, broches in carte.reseaux().items()},
        "bornier": list(carte.BORNIER),
        "broches_esp32": [
            {"broche": nom, "connecteur": numero,
             "signal": carte.AFFECTATION_ESP32[nom][0] if nom in carte.AFFECTATION_ESP32 else None,
             "usage": (carte.AFFECTATION_ESP32[nom][1] if nom in carte.AFFECTATION_ESP32
                       else carte.BROCHES_A_EVITER.get(nom, "libre"))}
            for numero, nom in carte.ESP32_DEVKITC_1 if nom.startswith("GPIO")
        ],
        "consommation_12V": bilan.bilan_12v(),
        "reserve": {
            "banc": f"{bilan.CELLULES} × {bilan.CAPACITE_CELLULE_F} F en série",
            "capacite_F": _arrondi(bilan.CAPACITE_BANC_F),
            "tension_charge_V": bilan.TENSION_CHARGE_V,
            "tension_min_V": bilan.TENSION_MIN_V,
            "courant_recharge_A": bilan.COURANT_RECHARGE_A,
            "duree_recharge_s": round(r.duree_recharge_s),
            "puissance_mouvement_W": _arrondi(bilan.puissance_sur_reserve("mouvement")),
            "puissance_veille_mW": _arrondi(bilan.puissance_sur_reserve("veille") * 1000, 2),
            "duree_course_max_s": _arrondi(bilan.DUREE_COURSE_MAX_S, 1),
            "energie_fermeture_J": round(r.energie_fermeture_J),
            "energie_veille_24h_J": round(r.energie_veille_J),
            "marge": bilan.MARGE_RESERVE,
            "energie_besoin_J": round(r.energie_besoin_J),
            "energie_utile_J": round(r.energie_utile_J),
        },
        "limite_de_force": {
            "plafond_N": moteur.FORCE_PLAFOND_N,
            "r_ilim_kohm": carte.R_ILIM_KOHM,
            "courant_limite_A": _arrondi(moteur.CONSTANTE_ILIM / carte.R_ILIM_KOHM),
            "force_au_calage_N": _arrondi(moteur.force_au_calage(carte.R_ILIM_KOHM), 1),
        },
    }


def ecrire_tout(dossier_kicad: Path = ICI, dossier_livrables: Path = LIVRABLES) -> list[Path]:
    for dossier in (dossier_kicad, dossier_livrables):
        dossier.mkdir(parents=True, exist_ok=True)
    fichiers = {
        dossier_kicad / "thyra.kicad_sch": kicad.schema(),
        dossier_kicad / "thyra.kicad_pro": kicad.projet(),
        dossier_kicad / "thyra.kicad_sym": kicad.bibliotheque(),
        dossier_kicad / "sym-lib-table": kicad.table_des_bibliotheques(),
        dossier_livrables / NOM_MODULES: json.dumps(liste_des_modules(), ensure_ascii=False, indent=2) + "\n",
    }
    for chemin, texte in fichiers.items():
        chemin.write_text(texte, "utf-8")
    return list(fichiers)


def ecrire_les_circuits(dossier_kicad: Path = ICI, dossier_livrables: Path = fabrication.DOSSIER) -> list[Path]:
    """Le projet KiCad de chaque circuit imprimé, monté ou nu, et les listes du
    fabricant. Chaque famille a son dossier et sa bibliothèque de symboles."""
    dossier_livrables.mkdir(parents=True, exist_ok=True)
    fichiers = {dossier_livrables / nom: texte for nom, texte in fabrication.fichiers_sans_kicad().items()}
    for circuits in (CIRCUITS, nue.CIRCUITS):
        famille = circuits[0].dossier
        dossier = dossier_kicad / famille
        dossier.mkdir(parents=True, exist_ok=True)
        feuillets = {c: pcb.feuillet(c) for c in circuits}
        for c, f in feuillets.items():
            fichiers[dossier / f"{c.nom}.kicad_sch"] = kicad.schema(f)
            fichiers[dossier / f"{c.nom}.kicad_pcb"] = pcb.carte_imprimee(c)
            fichiers[dossier / f"{c.nom}.kicad_pro"] = pcb.projet(c)
        fichiers[dossier / f"{famille}.kicad_sym"] = kicad.bibliotheque(
            [composant for f in feuillets.values() for composant in f.composants])
        fichiers[dossier / "sym-lib-table"] = kicad.table_des_bibliotheques(famille)
        fichiers[dossier / "fp-lib-table"] = pcb.table_des_empreintes()
    for chemin, texte in fichiers.items():
        chemin.write_text(texte, "utf-8")
    return list(fichiers)


if __name__ == "__main__":
    for chemin in ecrire_tout() + ecrire_les_circuits():
        print(chemin.relative_to(DEPOT))
