"""Ce que le pilote de l’horloge écrit et lit dans les registres du DS3231, essayé sans carte.

Les valeurs attendues viennent de la fiche du DS3231 (registres en décimal codé
binaire) et du calendrier de Python.
"""

from datetime import datetime, timezone

import pytest

from simulee import conversions


def utc(*date) -> int:
    return int(datetime(*date, tzinfo=timezone.utc).timestamp())


def en_bcd(valeur: int) -> int:
    return int(str(valeur), 16)


def registres(d: datetime) -> list[int]:
    """Secondes, minutes, heures, jour de la semaine, jour, mois, année."""
    return [en_bcd(v) for v in (d.second, d.minute, d.hour, d.isoweekday(), d.day, d.month, d.year - 2000)]


# Un peu plus de 27 jours : toutes les heures, tous les mois, les années bissextiles.
HEURES = range(utc(2000, 1, 1), utc(2100, 1, 1), 2_345_678)
BORNES = [utc(2000, 1, 1), utc(2000, 2, 29, 23, 59, 59), utc(2027, 10, 15, 17, 33, 7), utc(2028, 2, 29), utc(2028, 3, 1),
          utc(2099, 12, 31, 23, 59, 59)]


def test_l_heure_s_ecrit_comme_le_ds3231_la_compte():
    for heure in [*BORNES, *HEURES]:
        d = datetime.fromtimestamp(heure, timezone.utc)
        assert list(conversions.ds3231_ecrire(heure)) == registres(d), d


def test_l_heure_se_relit():
    for heure in [*BORNES, *HEURES]:
        d = datetime.fromtimestamp(heure, timezone.utc)
        assert conversions.ds3231_lire(bytes(registres(d))) == heure, d


@pytest.mark.parametrize("heure", [0, utc(1999, 12, 31, 23, 59, 59), utc(2100, 1, 1), 2**32 - 2])
def test_une_annee_que_l_horloge_ne_compte_pas_est_refusee(heure):
    assert conversions.ds3231_ecrire(heure) is None


@pytest.mark.parametrize("octets", [
    b"\xff" * 7,
    bytes([0x60, 0, 0, 1, 1, 1, 0x27]),  # 60 secondes
    bytes([0x0A, 0, 0, 1, 1, 1, 0x27]),  # pas du décimal codé binaire
    bytes([0, 0, 0x24, 1, 1, 1, 0x27]),
    bytes([0, 0, 0x52, 1, 1, 1, 0x27]),  # compté sur douze heures : pas écrit par la porte
    bytes([0, 0, 0, 1, 0, 1, 0x27]),
    bytes([0, 0, 0, 1, 0x29, 2, 0x27]),  # 29 février d’une année ordinaire
    bytes([0, 0, 0, 1, 1, 0x13, 0x27]),
])
def test_des_registres_absurdes_ne_donnent_pas_d_heure(octets):
    assert conversions.ds3231_lire(octets) is None


def test_l_alarme_sonne_a_la_seconde_et_au_jour_du_mois_demandes():
    # Alarme 1 : secondes, minutes, heures, jour du mois. Les bits de poids fort
    # à 0 : tout doit correspondre ; DY/DT à 0 : un jour du mois, pas de la semaine.
    assert list(conversions.ds3231_alarme(utc(2027, 10, 15, 17, 33, 7))) == [0x07, 0x33, 0x17, 0x15]
    assert list(conversions.ds3231_alarme(utc(2027, 10, 31, 4, 5, 59))) == [0x59, 0x05, 0x04, 0x31]


@pytest.mark.parametrize("etat, perdue", [(0x00, False), (0x80, True), (0x88, True), (0x0B, False)])
def test_l_indicateur_d_heure_perdue(etat, perdue):
    assert conversions.ds3231_heure_perdue(etat) == perdue


def test_une_lecture_manquee_ne_fait_pas_oublier_l_heure():
    heure = BORNES[2]
    assert conversions.heure_suivie([heure, None]) == heure
    assert conversions.heure_suivie([heure, *[None] * 100]) == heure
    assert conversions.heure_suivie([heure, *[None] * 60, heure + 1, *[None] * 60]) == heure + 1


def test_une_horloge_muette_ou_arretee_rend_l_heure_inconnue():
    heure = BORNES[2]
    assert conversions.heure_suivie([heure, *[None] * 101]) is None
    assert conversions.heure_suivie([None]) is None, "au démarrage, rien à tenir"
    assert conversions.heure_suivie([heure, *[None] * 200, heure + 2]) == heure + 2
