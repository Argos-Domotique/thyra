import copy

import pytest

import contrat
import modbus


@pytest.fixture(scope="module")
def c():
    return contrat.charger()


@pytest.fixture(scope="module")
def table(c):
    return modbus.table(c)


def _ligne(table, nom):
    return next(l for l in table if l["nom"] == nom)


def test_chaque_element_du_contrat_a_sa_ligne(c, table):
    noms = {l["nom"] for l in table}
    for _cat, e in contrat.elements_a_valeur(c):
        assert e["nom"] in noms
    for e in c["commandes"]:
        assert e["nom"] in noms


def test_la_version_du_contrat_ouvre_les_registres_d_entree(c, table):
    assert _ligne(table, "version_majeure")["adresse"] == 0
    assert _ligne(table, "version_mineure")["adresse"] == 1
    assert _ligne(table, "version_majeure")["valeur"] == contrat.version(c)[0]


def test_tables_et_fonctions(table):
    assert _ligne(table, "etat")["table"] == "entree"
    assert _ligne(table, "etat")["fonctions"] == "04"
    assert _ligne(table, "ouvrir")["table"] == "bobine"
    assert _ligne(table, "ouvrir")["fonctions"] == "05"
    assert _ligne(table, "en_coupure")["table"] == "maintien"
    assert _ligne(table, "en_coupure")["fonctions"] == "03, 06, 16"
    # Un réglage en lecture seule se lit dans les registres d’entrée.
    assert _ligne(table, "adresse")["table"] == "entree"


def test_types_et_largeurs(table):
    assert _ligne(table, "latitude")["format"] == "int32"
    assert _ligne(table, "latitude")["mots"] == 2
    assert _ligne(table, "latitude")["echelle"] == 1e-6
    assert _ligne(table, "latitude")["absente"] == -2**31
    assert _ligne(table, "heure")["format"] == "uint32"
    assert _ligne(table, "date_dernier_defaut")["absente"] == 2**32 - 1
    assert _ligne(table, "decalage_crepuscule")["format"] == "int16"
    assert _ligne(table, "delai_perte_contact")["format"] == "uint16"
    assert _ligne(table, "defauts")["format"] == "bits"


def test_valeurs_d_usine_codees(table):
    assert _ligne(table, "en_coupure")["usine"] == 0
    assert _ligne(table, "perte_contact_fermer")["usine"] == 0
    assert _ligne(table, "perte_contact_ouvrir_au_lever")["usine"] == 0
    assert _ligne(table, "delai_perte_contact")["usine"] == 10
    assert _ligne(table, "latitude")["usine"] == -2**31


def test_les_valeurs_sont_decrites(table):
    assert _ligne(table, "etat")["valeurs"] == "0 ouverte, 1 fermee, 2 en_mouvement, 3 alarme"
    assert _ligne(table, "defauts")["valeurs"].startswith("bit 0 bloquee, bit 1 obstacle")
    assert _ligne(table, "dernier_defaut")["valeurs"].startswith("0 aucun, 1 bloquee")


def test_les_defauts_de_la_1_1_sont_dans_la_table(table):
    assert _ligne(table, "defauts")["valeurs"].endswith("bit 5 a_apprendre, bit 6 heure_inconnue")
    assert _ligne(table, "dernier_defaut")["valeurs"].endswith("6 a_apprendre, 7 heure_inconnue")


def test_aucun_registre_partage(table):
    occupes = {}
    for l in table:
        for k in range(l["mots"]):
            cle = (l["table"], l["adresse"] + k)
            assert cle not in occupes, f"{l['nom']} et {occupes[cle]} partagent {cle}"
            occupes[cle] = l["nom"]


def test_deux_elements_sur_le_meme_registre_sont_refuses(c):
    brut = copy.deepcopy(c)
    next(e for e in brut["reglages"] if e["nom"] == "decalage_crepuscule")["registre"] = 103
    with pytest.raises(modbus.TableInvalide, match="longitude.*decalage_crepuscule|decalage_crepuscule.*longitude"):
        modbus.table(brut)


def test_deux_commandes_sur_la_meme_bobine_sont_refusees(c):
    brut = copy.deepcopy(c)
    brut["commandes"][1]["bobine"] = 0
    with pytest.raises(modbus.TableInvalide, match="ouvrir"):
        modbus.table(brut)


def test_un_element_sans_registre_manque_sur_modbus(c):
    brut = copy.deepcopy(c)
    del brut["mesures"][0]["registre"]
    with pytest.raises(modbus.TableInvalide, match="courant.*Modbus"):
        modbus.table(brut)


def test_la_version_reserve_ses_registres(c):
    brut = copy.deepcopy(c)
    brut["mesures"][0]["registre"] = 1
    with pytest.raises(modbus.TableInvalide, match="version_mineure"):
        modbus.table(brut)


def test_la_table_est_triee_par_table_puis_adresse(table):
    ordre = [(modbus.TABLES.index(l["table"]), l["adresse"]) for l in table]
    assert ordre == sorted(ordre)
