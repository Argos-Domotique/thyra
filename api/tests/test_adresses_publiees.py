"""Ce qui a été publié en 1.0 ne bouge plus : un contrôleur l’a peut-être écrit en dur.

Ces valeurs sont recopiées à la main de la table publiée en 1.0, exprès : elles
ne se régénèrent pas. Un ajout au contrat n’a pas à les changer.
"""

import pytest

import contrat
import modbus

# nom : (table, adresse, mots, format)
PUBLIES_EN_1_0 = {
    "version_majeure": ("entree", 0, 1, "uint16"),
    "version_mineure": ("entree", 1, 1, "uint16"),
    "etat": ("entree", 10, 1, "uint16"),
    "defauts": ("entree", 11, 1, "bits"),
    "compteur_evenements": ("entree", 20, 1, "uint16"),
    "dernier_defaut": ("entree", 21, 1, "uint16"),
    "date_dernier_defaut": ("entree", 22, 2, "uint32"),
    "courant": ("entree", 30, 1, "uint16"),
    "tension_reserve": ("entree", 31, 1, "uint16"),
    "adresse": ("entree", 40, 1, "uint16"),
    "latitude": ("maintien", 100, 2, "int32"),
    "longitude": ("maintien", 102, 2, "int32"),
    "decalage_crepuscule": ("maintien", 104, 1, "int16"),
    "decalage_lever": ("maintien", 105, 1, "int16"),
    "delai_perte_contact": ("maintien", 106, 1, "uint16"),
    "perte_contact_fermer": ("maintien", 107, 1, "uint16"),
    "perte_contact_ouvrir_au_lever": ("maintien", 108, 1, "uint16"),
    "en_coupure": ("maintien", 109, 1, "uint16"),
    "heure": ("maintien", 110, 2, "uint32"),
    "ouvrir": ("bobine", 0, 1, "bit"),
    "fermer": ("bobine", 1, 1, "bit"),
    "arreter": ("bobine", 2, 1, "bit"),
    "acquitter": ("bobine", 3, 1, "bit"),
}

CODES_PUBLIES_EN_1_0 = {
    "etat": {"ouverte": 0, "fermee": 1, "en_mouvement": 2, "alarme": 3},
    "perte_contact_fermer": {"jamais": 0, "crepuscule": 1, "tout_de_suite": 2},
    "en_coupure": {"fermer_a_la_tombee_de_la_nuit": 0, "fermer_tout_de_suite": 1, "rester": 2},
}

DEFAUTS_PUBLIES_EN_1_0 = {
    "bloquee": 1, "obstacle": 2, "debrayee": 3, "sur_reserve": 4, "contact_perdu": 5}


@pytest.fixture(scope="module")
def c():
    return contrat.charger()


def test_aucune_adresse_publiee_n_a_change(c):
    table = {l["nom"]: (l["table"], l["adresse"], l["mots"], l["format"]) for l in modbus.table(c)}
    assert {nom: table.get(nom) for nom in PUBLIES_EN_1_0} == PUBLIES_EN_1_0


def test_aucun_code_publie_n_a_change(c):
    elements = {e["nom"]: e for _, e in contrat.elements_a_valeur(c)}
    for nom, codes in CODES_PUBLIES_EN_1_0.items():
        actuels = {v["nom"]: v["code"] for v in elements[nom]["valeurs"]}
        assert {v: actuels.get(v) for v in codes} == codes


def test_aucun_code_de_defaut_publie_n_a_change(c):
    actuels = {d["nom"]: d["code"] for d in c["defauts"]}
    assert {nom: actuels.get(nom) for nom in DEFAUTS_PUBLIES_EN_1_0} == DEFAUTS_PUBLIES_EN_1_0
