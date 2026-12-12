import json

import pytest

import contrat
import generer


def test_les_fichiers_commites_sont_a_jour(tmp_path):
    for chemin in generer.ecrire_tout(tmp_path):
        commite = generer.LIVRABLES / chemin.name
        assert commite.exists(), f"{commite.name} manque : lance « python3 api/generer.py »"
        assert commite.read_text("utf-8") == chemin.read_text("utf-8"), (
            f"{commite.name} n’est plus à jour : lance « python3 api/generer.py »")


def test_deux_generations_donnent_les_memes_fichiers(tmp_path):
    a = [p.read_bytes() for p in generer.ecrire_tout(tmp_path / "a")]
    b = [p.read_bytes() for p in generer.ecrire_tout(tmp_path / "b")]
    assert a == b


def test_la_table_csv(tmp_path):
    generer.ecrire_tout(tmp_path)
    entete, *lignes = (tmp_path / generer.NOM_CSV).read_text("utf-8").splitlines()
    assert entete.split(";")[:5] == ["table", "fonctions", "adresse", "mots", "nom"]
    latitude = next(l for l in lignes if ";latitude;" in l).split(";")
    assert latitude[entete.split(";").index("echelle")] == "0,000001"
    assert all(len(l.split(";")) == len(entete.split(";")) for l in lignes)


def test_le_contrat_json_reprend_le_yaml(tmp_path):
    generer.ecrire_tout(tmp_path)
    publie = json.loads((tmp_path / generer.NOM_CONTRAT).read_text("utf-8"))
    assert publie["contrat"] == contrat.charger()
    assert publie["registres"][0]["nom"] == "version_majeure"


def test_la_generation_echoue_si_un_element_manque_sur_un_transport(tmp_path, monkeypatch):
    monkeypatch.setattr(generer.coherence, "manquants", lambda *a: ["courant manque sur HTTP"])
    with pytest.raises(SystemExit, match="courant manque sur HTTP"):
        generer.ecrire_tout(tmp_path)
