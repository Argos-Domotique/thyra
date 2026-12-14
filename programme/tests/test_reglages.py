import pytest

from controleur import REGISTRES, Refus, adresse_de, en_mots

REGLAGES = {n: l for n, l in REGISTRES.items() if l["table"] == "maintien"}
ABSENTE = -2**31
JAMAIS, CREPUSCULE, TOUT_DE_SUITE = 0, 1, 2


def _refus(appel, *args) -> int:
    with pytest.raises(Refus) as refus:
        appel(*args)
    return refus.value.code


def _situer(controleur):
    controleur.ecrire("latitude", 45_000_000)
    controleur.ecrire("longitude", -3_500_000)


def test_les_valeurs_d_usine_sont_celles_du_contrat(controleur):
    for nom, ligne in REGLAGES.items():
        if ligne["usine"]:
            assert controleur.lire(nom) == int(ligne["usine"]), nom


@pytest.mark.parametrize("nom, valeurs", [
    ("latitude", [-90_000_000, 0, 90_000_000, ABSENTE]),
    ("longitude", [-180_000_000, 180_000_000, ABSENTE]),
    ("decalage_crepuscule", [-180, -1, 180]),
    ("decalage_lever", [-180, 180]),
    ("delai_perte_contact", [1, 1440]),
    ("perte_contact_fermer", [TOUT_DE_SUITE, JAMAIS]),
    ("en_coupure", [2, 1, 0]),
    ("heure", [0, 1_800_000_000, 2**32 - 2]),
])
def test_un_reglage_s_ecrit_et_se_relit(controleur, nom, valeurs):
    for valeur in valeurs:
        controleur.ecrire(nom, valeur)
        assert controleur.lire(nom) == valeur


@pytest.mark.parametrize("nom, valeurs", [
    ("latitude", [-90_000_001, 90_000_001, 2**31 - 1]),
    ("longitude", [-180_000_001, 180_000_001]),
    ("decalage_crepuscule", [-181, 181]),
    ("decalage_lever", [-181, 181]),
    ("delai_perte_contact", [0, 1441, 65535]),
    ("perte_contact_fermer", [3]),
    ("perte_contact_ouvrir_au_lever", [2]),
    ("en_coupure", [3]),
    ("heure", [2**32 - 1]),
])
def test_une_valeur_hors_bornes_est_refusee(controleur, nom, valeurs):
    avant = controleur.lire(nom)
    for valeur in valeurs:
        assert _refus(controleur.ecrire, nom, valeur) == 3
        assert controleur.lire(nom) == avant


def test_la_fonction_06_ecrit_un_reglage_d_un_registre(controleur):
    controleur.ecrire_un(adresse_de("delai_perte_contact"), 25)
    assert controleur.lire("delai_perte_contact") == 25
    assert _refus(controleur.ecrire_un, adresse_de("delai_perte_contact"), 0) == 3


def test_une_valeur_de_32_bits_ne_s_ecrit_pas_a_moitie(controleur):
    assert _refus(controleur.ecrire_un, adresse_de("latitude"), 1) == 2
    assert _refus(controleur.ecrire_registres, adresse_de("latitude") + 1, [1]) == 2
    assert _refus(controleur.ecrire_registres, adresse_de("latitude"), [0, 0, 0]) == 2
    assert controleur.lire("latitude") == ABSENTE


@pytest.mark.parametrize("nom, choix", [
    ("perte_contact_fermer", CREPUSCULE), ("perte_contact_ouvrir_au_lever", 1)])
def test_un_choix_lie_au_soleil_exige_les_deux_coordonnees(controleur, nom, choix):
    assert _refus(controleur.ecrire, nom, choix) == 3
    controleur.ecrire("latitude", 45_000_000)
    assert _refus(controleur.ecrire, nom, choix) == 3
    controleur.ecrire("longitude", -3_500_000)
    controleur.ecrire(nom, choix)
    assert controleur.lire(nom) == choix


def test_les_coordonnees_ne_s_effacent_pas_tant_qu_un_choix_les_exige(controleur):
    _situer(controleur)
    controleur.ecrire("perte_contact_fermer", CREPUSCULE)
    assert _refus(controleur.ecrire, "latitude", ABSENTE) == 3
    controleur.ecrire("perte_contact_fermer", JAMAIS)
    controleur.ecrire("latitude", ABSENTE)


def test_coordonnees_et_choix_s_ecrivent_ensemble(controleur):
    mots = (en_mots("latitude", 45_000_000) + en_mots("longitude", -3_500_000)
            + [0, 0, 10, CREPUSCULE, 1])
    controleur.ecrire_registres(adresse_de("latitude"), mots)
    assert controleur.lire_registres(3, adresse_de("latitude"), len(mots)) == mots


def test_une_ecriture_refusee_ne_change_rien(controleur):
    # Le premier réglage est bon, le second hors bornes.
    assert _refus(controleur.ecrire_registres, adresse_de("decalage_crepuscule"), [60, 500]) == 3
    assert controleur.lire("decalage_crepuscule") == 30


def test_l_heure_ecrite_avance_avec_le_temps(porte, controleur):
    controleur.ecrire("heure", 1_800_000_000)
    assert controleur.lire("heure") == 1_800_000_000
    porte.avancer(3600)
    assert controleur.lire("heure") in (1_800_003_599, 1_800_003_600)
