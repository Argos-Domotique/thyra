"""La fiche d’intégration d’un préréglage : ce qu’un intégrateur lit pour
placer, fixer, câbler, alimenter et budgéter la porte sans redessiner son
encombrement.

Tout vient d’ailleurs, rien n’est recopié à la main :

- l’encombrement (vantail fermé et ouvert), les trous de fixation, l’entrée du
  câble et la masse viennent du modèle (porte/modele.py) ;
- la consommation au 12 V vient de la liste des modules du schéma
  (docs-site/static/electronique/modules.json, écrite par
  electronique/generer.py) ;
- le prix total et sa date viennent du chiffrage (porte/chiffrage.py).

La fiche est générique : aucune zone propre à un usage (antennes, passages
réservés) ; un intégrateur les place lui-même autour de l’encombrement.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from porte import carte
from porte.boitier import (
    BESOIN,
    VOLUME_ELECTRONIQUE,
    ABS,
    ACIER,
    EPOXY,
    INOX,
    MOUSSE,
    NBR,
    PBT,
    POLYAMIDE,
    POLYCARBONATE,
    PRESSE_ETOUPE,
    TECHNOPOLYMERE,
)
from porte.chiffrage import OUTILLAGE, Chiffrage
from porte.modele import ALU_PROFILE, ALU_TOLE, EPDM, MONTANT_Y, PEHD, POM, Modele

FORMAT = 1  # version du format de la fiche : change si un champ change de sens

MODULES = Path(__file__).resolve().parents[2] / "docs-site" / "static" / "electronique" / "modules.json"

# Masse volumique (g/cm³) de chaque matériau du modèle : valeurs usuelles des
# fiches matière, arrondies vers le haut quand la matière exacte n’est pas
# connue (la boîte Gewiss : polystyrène ≈ 1,05, PVC ≈ 1,4).
DENSITES_G_CM3 = {
    ALU_PROFILE: 2.70,
    ALU_TOLE: 2.67,
    PEHD: 0.96,
    POM: 1.41,
    EPDM: 1.20,
    TECHNOPOLYMERE: 1.40,
    NBR: 1.20,
    MOUSSE: 0.13,
    ABS: 1.05,
    POLYCARBONATE: 1.20,
    POLYAMIDE: 1.14,
    ACIER: 7.85,
    INOX: 7.90,
    EPOXY: 1.85,
    # L’électronique : des enveloppes, comptées à la masse annoncée ou estimée
    # de leur contenu (une cellule de 100 F : ≈ 22 g ; le chargeur : ≈ 80 g) ; un
    # module, par ses éléments visibles, comme l’époxy de son circuit.
    carte.MODULE: 1.85,
    carte.PLASTIQUE: 1.14,
    carte.COMPOSANT: 1.85,
    carte.CONDENSATEUR: 1.25,
    carte.CHARGEUR_MATERIAU: 1.3,
    # Boîtier plein de PBT chargé à 20 % de verre ; l’aimant du 57140 compté de même.
    PBT: 1.45,
}

REPERE = {
    "unite": "mm",
    "x": "le long du passage, vu du côté protégé : x = 0 au bord gauche du passage, croissant vers la droite",
    "y": f"du côté protégé vers le mur : le cadre s’appuie au mur par sa face arrière, en y = {MONTANT_Y}",
    "z": "vers le haut : z = 0 au seuil du passage",
}

PERIMETRE_PRIX = ("pièces du modèle et leur quincaillerie (vis, rivets, chevilles, colle) ; "
                  "l’électronique (cartes câblées à la main), la réserve et son chargeur compris ; "
                  "ni l’outillage (chiffré à part), ni le câble du bus")
NOTE_MASSE = ("majorée : chaque pièce est comptée pleine dans son enveloppe du modèle "
              "(le moteur surtout)")
NOTE_VEILLE = ("Veille : porte immobile, réserve pleine ; majorée, car elle compte le Wi-Fi allumé alors qu’il reste éteint. "
               "Pic : le plus fort des trois, borné par le courant du chargeur")


def lire_modules(chemin: Path = MODULES) -> dict:
    """La liste des modules du schéma électronique."""
    return json.loads(chemin.read_text("utf-8"))


def _nombre(valeur: float) -> float | int:
    """Au dixième ; entier s’il tombe juste ; jamais « -0.0 »."""
    r = round(valeur, 1) + 0.0
    return int(r) if r.is_integer() else r


def _encombrement(modele: Modele) -> dict:
    """La boîte qui contient toutes les pièces, arrondie au dixième vers
    l’extérieur. La boîte exacte (sans triangulation) : la même sous macOS et
    sous Linux."""
    boites = [p.forme.optimalBoundingBox(False, False) for p in modele.pieces]

    def bas(v):
        return _nombre(math.floor(v * 10 + 1e-6) / 10)

    def haut(v):
        return _nombre(math.ceil(v * 10 - 1e-6) / 10)

    sortie = {}
    for axe in "XYZ":
        sortie[f"{axe.lower()}_min_mm"] = bas(min(getattr(b, f"{axe}Min") for b in boites))
        sortie[f"{axe.lower()}_max_mm"] = haut(max(getattr(b, f"{axe}Max") for b in boites))
    return sortie


def _masse_kg(modele: Modele) -> float:
    grammes = 0.0
    for piece in modele.pieces:
        densite = DENSITES_G_CM3.get(piece.materiau)
        if densite is None:
            raise ValueError(f"{piece.nom} : aucune densité pour le matériau « {piece.materiau} »")
        grammes += piece.forme.Volume / 1000 * densite
    return round(grammes / 1000, 2)


def _entree_cable(modele: Modele, modules: dict) -> dict:
    percage = next(p for p in modele.percages_boitier if p.nom == "Presse-étoupe câble")
    boite = next(p for p in modele.pieces if p.designation == "Boîte étanche")
    return {
        "x_mm": _nombre(percage.x_mm),
        "y_mm": _nombre(percage.h_mm),
        "z_mm": _nombre(boite.forme.optimalBoundingBox(False, False).ZMin),
        "sens": "vers le bas",
        "presse_etoupe": PRESSE_ETOUPE,
        "conducteurs": [borne["signal"] for borne in modules["bornier"]],
    }


def _volume(cotes) -> dict:
    """Un volume dans la boîte : le long du passage, de haut en bas, d’avant en
    arrière. L’intérieur nécessaire compte aussi le moteur, la platine et la
    marge."""
    return dict(zip(("largeur", "hauteur", "profondeur"), (_nombre(c) for c in cotes)))


def _consommation(modules: dict) -> dict:
    c = modules["consommation_12V"]
    return {
        "tension_V": 12,
        "pic": c["pic"],
        "mouvement": c["mouvement"],
        "veille": c["repos"],
        "recharge": c["recharge"],
        "premiere_charge_s": modules["reserve"]["duree_recharge_s"],
        "note": f"{modules['avertissement']} {NOTE_VEILLE}.",
    }


def _prix(chiffrage: Chiffrage) -> dict:
    date = chiffrage.date_releve
    return {
        "total_eur": chiffrage.total,
        "date_releve": date.isoformat() if date else None,
        "lignes_sans_prix": len(chiffrage.sans_prix),
        "lignes_sans_lien": len(chiffrage.sans_lien),
        "outillage_eur": chiffrage.sous_totaux[OUTILLAGE],
        "perimetre": PERIMETRE_PRIX,
    }


def fiche(prereglage: str, ferme: Modele, ouvert: Modele, chiffrage: Chiffrage,
          modules: dict) -> dict:
    """La fiche d’un préréglage, depuis son modèle fermé et ouvert, son
    chiffrage et la liste des modules du schéma."""
    p = ferme.parametres
    return {
        "format": FORMAT,
        "prereglage": prereglage,
        "passage": {"largeur_mm": p.largeur, "hauteur_mm": p.hauteur},
        "cote_rangement": p.cote_rangement,
        "repere": REPERE,
        "encombrement": {"fermee": _encombrement(ferme), "ouverte": _encombrement(ouvert)},
        "cadre": {"longueur_mm": ferme.longueur_cadre, "appui_mur_y_mm": MONTANT_Y},
        "trous_fixation": [{"x_mm": _nombre(t.x_mm), "z_mm": _nombre(t.z_mm),
                            "diametre_mm": _nombre(t.diametre_mm)} for t in ferme.trous_fixation],
        "entree_cable": _entree_cable(ferme, modules),
        "electronique": {"volume_necessaire_mm": _volume(VOLUME_ELECTRONIQUE),
                         "interieur_necessaire_mm": _volume(BESOIN)},
        "masse_kg": _masse_kg(ferme),
        "masse_note": NOTE_MASSE,
        "consommation": _consommation(modules),
        "prix": _prix(chiffrage),
    }


def json_fiche(contenu: dict) -> str:
    """La fiche en JSON, indentée, dans l’ordre de ses champs."""
    return json.dumps(contenu, ensure_ascii=False, indent=2) + "\n"
