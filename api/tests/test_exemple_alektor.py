"""L’exemple du poulailler alektor (page « Exemple : le poulailler alektor »)
nomme ses réglages comme le contrat, et ses portes comme les fiches d’intégration."""

import json
from pathlib import Path

import pytest

import contrat

DEPOT = Path(__file__).resolve().parents[2]
EXEMPLE = DEPOT / "docs-site" / "src" / "data" / "exemple-alektor.json"
FICHES = DEPOT / "docs-site" / "static" / "porte"


@pytest.fixture(scope="module")
def c():
    return contrat.charger()


@pytest.fixture(scope="module")
def exemple():
    return json.loads(EXEMPLE.read_text("utf-8"))


def _reglage(c, nom):
    return next(r for r in c["reglages"] if r["nom"] == nom)


def test_trois_portes_aux_preréglages_et_cotes_de_la_spec(exemple):
    portes = [(p["prereglage"], p["cote_rangement"]) for p in exemple["portes"]]
    assert portes == [("350 × 450", "droite"), ("400 × 500", "droite"), ("400 × 500", "gauche")]


def test_chaque_preréglage_a_sa_fiche_d_integration(exemple):
    for p in exemple["portes"]:
        fiche = FICHES / f"integration-{p['prereglage'].replace(' × ', 'x')}.json"
        assert json.loads(fiche.read_text("utf-8"))["prereglage"] == p["prereglage"]


def test_les_adresses_sont_distinctes_et_dans_la_plage_du_contrat(c, exemple):
    adresse = _reglage(c, "adresse")
    adresses = [p["adresse"] for p in exemple["portes"]]
    assert len(set(adresses)) == len(adresses)
    assert all(adresse["min"] <= a <= adresse["max"] for a in adresses)


def test_les_reglages_portent_les_noms_et_valeurs_du_contrat(c, exemple):
    for p in exemple["portes"]:
        for nom, valeur in p["reglages"].items():
            r = _reglage(c, nom)
            assert not r.get("lecture_seule"), nom
            if r["type"] == "enumeration":
                assert valeur in [v["nom"] for v in r["valeurs"]], (nom, valeur)
            elif r["type"] == "booleen":
                assert isinstance(valeur, bool), nom
            else:
                assert r["min"] <= valeur <= r["max"], nom


def test_coupure_et_perte_de_contact_comme_la_spec(exemple):
    abri, *trappes = exemple["portes"]
    assert abri["reglages"]["perte_contact_fermer"] == "crepuscule"
    assert abri["reglages"]["perte_contact_ouvrir_au_lever"] is True
    for t in trappes:
        assert t["reglages"]["perte_contact_fermer"] == "crepuscule"
        assert t["reglages"]["perte_contact_ouvrir_au_lever"] is False
    for p in exemple["portes"]:
        assert "en_coupure" in p["reglages"]


def test_l_interrogation_respecte_le_maximum_du_contrat(c, exemple):
    assert exemple["interrogation_s"] == 5
    assert exemple["interrogation_s"] <= c["transports"]["modbus"]["interrogation_max_s"]
