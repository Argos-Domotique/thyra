import copy

import pytest

import contrat


@pytest.fixture(scope="module")
def c():
    return contrat.charger()


def test_l_etat_principal_n_a_que_les_quatre_valeurs(c):
    assert [v["nom"] for v in c["etat_principal"]["valeurs"]] == [
        "ouverte", "fermee", "en_mouvement", "alarme"]


def test_un_etat_principal_a_cinq_valeurs_est_refuse(c):
    brut = copy.deepcopy(c)
    brut["etat_principal"]["valeurs"].append({"nom": "entrouverte", "code": 4, "titre": "Entrouverte"})
    with pytest.raises(contrat.ContratInvalide, match="quatre valeurs"):
        contrat.valider(brut)


def test_les_defauts_sont_ceux_de_la_spec(c):
    assert [d["nom"] for d in c["defauts"]] == [
        "bloquee", "obstacle", "debrayee", "sur_reserve", "contact_perdu",
        "a_apprendre", "heure_inconnue"]
    verrouilles = {d["nom"] for d in c["defauts"] if d["verrouille"]}
    assert verrouilles == {"bloquee", "obstacle"}


def test_acquitter_leve_les_defauts_verrouilles(c):
    acquitter = next(e for e in c["commandes"] if e["nom"] == "acquitter")
    assert "verrouill" in acquitter["description"]


def test_les_commandes_et_les_mesures(c):
    assert [e["nom"] for e in c["commandes"]] == ["ouvrir", "fermer", "arreter", "acquitter"]
    assert [e["nom"] for e in c["mesures"]] == ["courant", "tension_reserve"]


def test_les_reglages_et_leurs_valeurs_d_usine(c):
    reglages = {e["nom"]: e for e in c["reglages"]}
    assert set(reglages) == {
        "latitude", "longitude", "decalage_crepuscule", "decalage_lever",
        "delai_perte_contact", "perte_contact_fermer", "perte_contact_ouvrir_au_lever",
        "en_coupure", "heure", "adresse"}
    assert reglages["latitude"]["usine"] is None and reglages["latitude"]["facultatif"]
    assert reglages["longitude"]["usine"] is None and reglages["longitude"]["facultatif"]
    assert reglages["decalage_crepuscule"]["usine"] == 30
    assert reglages["delai_perte_contact"]["usine"] == 10
    assert reglages["perte_contact_fermer"]["usine"] == "jamais"
    assert reglages["perte_contact_ouvrir_au_lever"]["usine"] is False
    assert reglages["en_coupure"]["usine"] == "fermer_a_la_tombee_de_la_nuit"
    assert [v["nom"] for v in reglages["perte_contact_fermer"]["valeurs"]] == [
        "jamais", "crepuscule", "tout_de_suite"]
    assert [v["nom"] for v in reglages["en_coupure"]["valeurs"]] == [
        "fermer_a_la_tombee_de_la_nuit", "fermer_tout_de_suite", "rester"]
    assert reglages["adresse"]["lecture_seule"]


def test_les_choix_lies_au_soleil_exigent_des_coordonnees(c):
    reglages = {e["nom"]: e for e in c["reglages"]}
    crepuscule = next(v for v in reglages["perte_contact_fermer"]["valeurs"] if v["nom"] == "crepuscule")
    assert crepuscule.get("exige_coordonnees")
    assert reglages["perte_contact_ouvrir_au_lever"].get("exige_coordonnees")


def test_une_valeur_d_usine_hors_bornes_est_refusee(c):
    brut = copy.deepcopy(c)
    delai = next(e for e in brut["reglages"] if e["nom"] == "delai_perte_contact")
    delai["usine"] = delai["max"] + 1
    with pytest.raises(contrat.ContratInvalide, match="delai_perte_contact"):
        contrat.valider(brut)


def test_une_valeur_d_usine_hors_enumeration_est_refusee(c):
    brut = copy.deepcopy(c)
    coupure = next(e for e in brut["reglages"] if e["nom"] == "en_coupure")
    coupure["usine"] = "partir"
    with pytest.raises(contrat.ContratInvalide, match="en_coupure"):
        contrat.valider(brut)


def test_un_reglage_modifiable_sans_valeur_d_usine_est_refuse(c):
    brut = copy.deepcopy(c)
    delai = next(e for e in brut["reglages"] if e["nom"] == "delai_perte_contact")
    del delai["usine"]
    with pytest.raises(contrat.ContratInvalide, match="usine"):
        contrat.valider(brut)


def test_deux_elements_de_meme_nom_sont_refuses(c):
    brut = copy.deepcopy(c)
    brut["mesures"].append(copy.deepcopy(brut["mesures"][0]))
    with pytest.raises(contrat.ContratInvalide, match="courant"):
        contrat.valider(brut)


def test_le_contrat_est_en_version_1_1(c):
    assert contrat.version(c) == (1, 1)


def test_le_contrat_n_est_servi_qu_en_modbus(c):
    assert set(c["transports"]) == {"modbus"}


def test_a_apprendre_fait_refuser_d_ouvrir_et_de_fermer(c):
    commandes = {e["nom"]: e for e in c["commandes"]}
    for nom in ("ouvrir", "fermer"):
        assert "« à apprendre »" in commandes[nom]["description"]
