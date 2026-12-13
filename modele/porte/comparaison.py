"""Câbler les cartes à la main ou les commander toutes faites : le prix de
chaque façon, pour une porte et pour trois (cartes-comparees.json, que lit le
site). Seules les lignes d’achat qui changent d’une façon à l’autre comptent
comme « les cartes » ; le total est celui de la porte entière.
"""

from __future__ import annotations

import json
from collections import Counter

from porte import commande
from porte.chiffrage import ACHATS, Chiffrage, chiffrer, chiffrer_commandee
from porte.modele import Modele
from porte.notice import A_LA_MAIN, COMMANDEE
from porte.prix import Article

PORTES = (1, 3)


def _montants(chiffrage: Chiffrage) -> Counter:
    return Counter((l.reference, l.montant) for l in chiffrage.lignes if l.categorie in ACHATS)


def _propres(a: Chiffrage, b: Chiffrage) -> float:
    """Ce que coûtent les lignes de a qui ne sont pas les mêmes dans b."""
    return round(sum((montant or 0) * n for (_, montant), n in (_montants(a) - _montants(b)).items()), 2)


def comparer(a_la_main: dict[str, Modele], toutes_faites: dict[str, Modele], prix: dict[str, Article]) -> dict:
    """Par nombre de portes et par façon ; les cartes coûtent autant dans
    tous les préréglages, le total de la porte non."""
    portes = []
    for n in PORTES:
        devis = commande.devis(n)
        listes = {nom: {A_LA_MAIN: chiffrer(a_la_main[nom].pieces * n, prix),
                        COMMANDEE: chiffrer_commandee(toutes_faites[nom].pieces * n, prix, devis)}
                  for nom in a_la_main}
        cartes = {(_propres(l[A_LA_MAIN], l[COMMANDEE]), _propres(l[COMMANDEE], l[A_LA_MAIN]))
                  for l in listes.values()}
        if len(cartes) != 1:
            raise ValueError(f"les cartes n’ont pas le même prix dans tous les préréglages : {cartes}")
        (main, commandee), = cartes
        portes.append({
            "portes": n,
            "cartes_equipees": devis.cartes,
            "cartes_eur": {A_LA_MAIN: main, COMMANDEE: commandee},
            "total_eur": {nom: {f: c.total for f, c in l.items()} for nom, l in listes.items()},
            "devis": {
                "postes": [{"circuit": p.circuit, "poste": p.poste, "eur": p.eur, "nature": p.nature}
                           for p in devis.postes],
                "marchandise_eur": devis.marchandise,
                "tva_eur": round(devis.ttc("principale") + devis.ttc("reserve") - devis.marchandise, 2),
                "douane_eur": devis.douane,
            },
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
