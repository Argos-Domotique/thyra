import copy

import pytest
from openapi_spec_validator import validate

import coherence
import contrat
import modbus
import openapi


@pytest.fixture(scope="module")
def c():
    return contrat.charger()


@pytest.fixture(scope="module")
def doc(c):
    return openapi.document(c)


def _schema(doc, nom):
    return doc["components"]["schemas"][nom]


def test_l_openapi_est_valide(doc):
    validate(doc)
    assert doc["openapi"].startswith("3.1")


def test_l_openapi_porte_la_version_du_contrat(c, doc):
    assert doc["info"]["version"] == c["version"]


def test_une_cle_est_exigee_sur_toute_requete(doc):
    assert doc["security"] == [{"cle": []}]
    assert doc["components"]["securitySchemes"]["cle"]["type"] == "apiKey"
    for route, operations in doc["paths"].items():
        for methode, op in operations.items():
            assert "security" not in op, f"{methode} {route} ne doit pas lever la clé"
            assert "401" in op["responses"]


def test_l_etat_principal_n_a_que_quatre_valeurs(doc):
    assert _schema(doc, "Etat")["properties"]["etat"]["enum"] == [
        "ouverte", "fermee", "en_mouvement", "alarme"]


def test_les_defauts_sont_une_liste_de_noms(doc):
    defauts = _schema(doc, "Etat")["properties"]["defauts"]
    assert defauts["type"] == "array"
    assert defauts["items"]["enum"][:2] == ["bloquee", "obstacle"]
    assert _schema(doc, "Etat")["properties"]["dernier_defaut"]["type"] == ["string", "null"]


def test_chaque_commande_a_sa_route(c, doc):
    for e in c["commandes"]:
        op = doc["paths"][f"/commandes/{e['nom']}"]["post"]
        assert "409" in op["responses"]


def test_les_reglages_portent_leur_valeur_d_usine(doc):
    props = _schema(doc, "Reglages")["properties"]
    assert props["en_coupure"]["default"] == "fermer_a_la_tombee_de_la_nuit"
    assert props["delai_perte_contact"]["default"] == 10
    assert props["latitude"]["type"] == ["number", "null"]
    assert props["latitude"]["default"] is None
    assert props["adresse"]["readOnly"] is True
    assert props["heure"]["format"] == "date-time"
    assert "default" not in props["heure"]


def test_les_reglages_se_modifient_en_partie(doc):
    op = doc["paths"]["/reglages"]["patch"]
    assert op["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith("/Reglages")
    assert "422" in op["responses"]


def test_le_flux_d_evenements_est_en_sse(doc):
    op = doc["paths"]["/evenements"]["get"]
    assert "text/event-stream" in op["responses"]["200"]["content"]
    assert "503" in op["responses"]  # plus de trois clients


def test_le_webhook_est_signe(doc):
    webhook = doc["webhooks"]["evenement"]["post"]
    entetes = {p["name"] for p in webhook["parameters"] if p["in"] == "header"}
    assert "X-Thyra-Signature" in entetes
    assert "/webhook" in doc["paths"]


def test_chaque_element_existe_sur_les_deux_transports(c, doc):
    assert coherence.manquants(c, modbus.table(c), doc) == []


def test_un_element_absent_de_l_openapi_est_signale(c, doc):
    amputee = copy.deepcopy(doc)
    del amputee["components"]["schemas"]["Mesures"]["properties"]["courant"]
    del amputee["paths"]["/commandes/acquitter"]
    assert coherence.manquants(c, modbus.table(c), amputee) == [
        "acquitter manque sur HTTP", "courant manque sur HTTP"]


def test_un_element_absent_de_la_table_modbus_est_signale(c, doc):
    table = [l for l in modbus.table(c) if l["nom"] != "heure"]
    assert coherence.manquants(c, table, doc) == ["heure manque sur Modbus"]
