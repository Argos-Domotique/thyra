from collections import Counter

import pytest

from carte import (
    AFFECTATION_ESP32,
    BORNIER,
    BROCHES_A_EVITER,
    COMPOSANTS,
    ESP32_DEVKITC_1,
    MODULES,
    composant,
    reseaux,
)

# Ce que le ticket #6 demande sur la carte : chaque module et chaque entrée ou
# sortie, reconnus par un mot de leur valeur ou de leur rôle.
DEMANDES = [
    "ESP32-S3 DevKitC-1",
    "DRV8871",
    "INA219",
    "RS-485",
    "DS3231",
    "Abaisseur 12 → 5 V",
    "Chargeur des supercondensateurs",
    "6 × 100 F",
    "Détection de coupure du 12 V",
    "Micro-interrupteurs d’adresse",
    "Capteur reed « fermée »",
    "Capteur reed « ouverte »",
    "Contact « débrayée »",
    "Codeur",
    "LED tricolore",
    "Bouton local",
    "Bornier",
    "Limite de courant du DRV8871",
]


@pytest.mark.parametrize("demande", DEMANDES)
def test_la_carte_contient_chaque_module_et_chaque_entree_sortie(demande):
    trouves = [c for c in COMPOSANTS if demande in c.valeur or demande in c.role]
    assert trouves, f"aucun composant pour « {demande} »"


def test_les_references_sont_uniques():
    doublons = [r for r, n in Counter(c.reference for c in COMPOSANTS).items() if n > 1]
    assert doublons == []


def test_chaque_reseau_relie_au_moins_deux_broches():
    seuls = {nom: broches for nom, broches in reseaux().items() if len(broches) < 2}
    assert seuls == {}


def test_les_broches_de_l_esp32_sont_affectees_une_fois_chacune():
    esp32 = composant("U1")
    noms = [b.nom for b in esp32.broches]
    for gpio, (reseau, _usage) in AFFECTATION_ESP32.items():
        assert gpio in noms, f"{gpio} n’est pas une broche de la DevKitC-1"
        assert esp32.broche(gpio).reseau == reseau
    signaux = [r for r, _ in AFFECTATION_ESP32.values()]
    assert len(signaux) == len(set(signaux))


def test_aucune_broche_a_eviter_n_est_affectee():
    assert set(AFFECTATION_ESP32) & set(BROCHES_A_EVITER) == set()
    esp32 = composant("U1")
    for gpio in BROCHES_A_EVITER:
        assert esp32.broche(gpio).reseau is None


def test_le_brochage_est_celui_des_deux_connecteurs_de_la_devkitc_1():
    assert len(ESP32_DEVKITC_1) == 44
    assert ESP32_DEVKITC_1[0] == ("J1-1", "3V3")
    assert ESP32_DEVKITC_1[20] == ("J1-21", "5V")
    assert ESP32_DEVKITC_1[22] == ("J3-1", "GND")
    gpios = [n for _, n in ESP32_DEVKITC_1 if n.startswith("GPIO")]
    assert len(gpios) == len(set(gpios)) == 36


def test_les_entrees_qui_reveillent_la_carte_sont_sur_des_broches_rtc():
    # Sur réserve, la carte dort : l’alarme de l’horloge, le retour du 12 V et
    # le bouton doivent pouvoir la réveiller (GPIO0 à GPIO21 seulement).
    for reseau in ("RTC_ALARME", "PRESENCE_12V", "BOUTON"):
        gpio = next(g for g, (r, _) in AFFECTATION_ESP32.items() if r == reseau)
        assert int(gpio.removeprefix("GPIO")) <= 21, reseau


def test_le_bornier_a_quatre_conducteurs():
    assert [(b.numero, b.nom) for b in composant("J1").broches] == [
        ("1", "12V"), ("2", "0V"), ("3", "A"), ("4", "B")]
    assert [b["signal"] for b in BORNIER] == ["12 V", "0 V", "A", "B"]


def test_chaque_module_annonce_sa_consommation():
    for module in MODULES:
        assert module.consommation is not None, module.reference
        c = module.consommation
        assert c.repos_mA >= 0 and c.mouvement_mA >= 0 and c.veille_mA >= 0
