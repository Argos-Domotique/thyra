"""Câbler les cartes à la main, souder des circuits nus ou commander les cartes
toutes faites : le prix de chaque façon, pour une porte et pour trois (cartes-comparees.json, que lit le
site). Seules les lignes d’achat qui ne sont pas communes aux trois comptent
comme « les cartes » ; le total est celui de la porte entière.
"""

from __future__ import annotations

import functools
import json
from collections import Counter

from porte import commande
from porte.chiffrage import ACHATS, Chiffrage, chiffrer, chiffrer_circuits
from porte.modele import Modele
from porte.notice import A_LA_MAIN, COMMANDEE, NUE
from porte.prix import Article

PORTES = (1, 3)


def _montants(chiffrage: Chiffrage) -> Counter:
    return Counter((l.reference, l.montant) for l in chiffrage.lignes if l.categorie in ACHATS)


def _propres(listes: dict[str, Chiffrage]) -> tuple[float, ...]:
    """Ce que coûtent, dans chaque façon, les lignes que les autres n’ont pas toutes."""
    montants = [_montants(c) for c in listes.values()]
    communs = functools.reduce(lambda a, b: a & b, montants)
    return tuple(round(sum((montant or 0) * n for (_, montant), n in (m - communs).items()), 2) for m in montants)


def _devis(d: commande.Devis) -> dict:
    return {
        "cartes": d.cartes,
        "postes": [{"circuit": p.circuit, "poste": p.poste, "eur": p.eur, "nature": p.nature} for p in d.postes],
        "marchandise_eur": d.marchandise,
        "tva_eur": round(sum(d.ttc(c) for c in d.references) - d.marchandise, 2),
        "douane_eur": d.douane,
        "port_eur": d.port,
    }


def comparer(modeles: dict[str, dict[str, Modele]], prix: dict[str, Article]) -> dict:
    """``modeles`` : façon → préréglage → porte. Par nombre de portes et par façon ; les cartes coûtent autant dans
    tous les préréglages, le total de la porte non."""
    portes = []
    for n in PORTES:
        devis = {NUE: commande.devis(n, nues=True), COMMANDEE: commande.devis(n)}
        listes = {nom: {A_LA_MAIN: chiffrer(main.pieces * n, prix),
                        **{f: chiffrer_circuits(modeles[f][nom].pieces * n, prix, d) for f, d in devis.items()}}
                  for nom, main in modeles[A_LA_MAIN].items()}
        cartes = {_propres(l) for l in listes.values()}
        if len(cartes) != 1:
            raise ValueError(f"les cartes n’ont pas le même prix dans tous les préréglages : {cartes}")
        (propres,) = cartes
        portes.append({
            "portes": n,
            "cartes_eur": dict(zip((A_LA_MAIN, NUE, COMMANDEE), propres)),
            "total_eur": {nom: {f: c.total for f, c in l.items()} for nom, l in listes.items()},
            "devis": {f: _devis(d) for f, d in devis.items()},
        })
    tarifs = commande.tarifs_versionnes()
    return {
        "fabricant": commande.FABRICANT,
        "releve_le": max(t.date_releve for t in tarifs.values()).isoformat(),
        "euro_en_dollars": tarifs["euro"].montant,
        "prix_des_cartes_a_la_main_releves_le": min(
            a.date_releve for a in prix.values()).isoformat(),
        "non_connus": [{"quoi": quoi, "note": note} for quoi, note in commande.INCONNUS],
        "comparaison": portes,
    }


def json_comparaison(contenu: dict) -> str:
    return json.dumps(contenu, ensure_ascii=False, indent=2) + "\n"
