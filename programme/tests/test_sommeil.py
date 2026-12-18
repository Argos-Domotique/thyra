"""Ce qui réveille la carte, et ce qu’elle garde en dormant : essayé sans carte.

La puce surveille en dormant une broche seule, à un niveau, et un ensemble de
broches, toutes au même niveau.
"""

from itertools import product

import pytest

import generer
from simulee import conversions

SECTEUR, BOUTON, ALARME = conversions.SIGNAUX


def reveillee(r: conversions.Reveils, niveaux: dict[str, bool]) -> bool:
    return niveaux[r.seul] == r.seul_haut or any(niveaux[s] == r.ensemble_haut for s in r.ensemble)


@pytest.mark.parametrize("bouton_enfonce, avec_alarme", list(product([False, True], repeat=2)))
def test_le_12_v_le_bouton_et_l_alarme_reveillent_la_carte_et_rien_d_autre(bouton_enfonce, avec_alarme):
    r = conversions.reveils(bouton_enfonce, avec_alarme)
    # Bouton et alarme ferment au 0 V ; le 12 V, lui, met sa broche à 1.
    endormie = {SECTEUR: False, BOUTON: not bouton_enfonce, ALARME: True}
    assert not reveillee(r, endormie)
    assert reveillee(r, endormie | {SECTEUR: True})
    assert reveillee(r, endormie | {BOUTON: bouton_enfonce})  # enfoncé ou relâché
    assert reveillee(r, endormie | {ALARME: False}) == avec_alarme


def test_ce_que_la_carte_retient_se_relit_et_une_memoire_abimee_est_refusee():
    taille = conversions.retenue_taille()
    assert conversions.retenue_relue(None)
    for octet in range(0, taille, 7):
        assert not conversions.retenue_relue(octet), octet


def test_une_memoire_jamais_ecrite_est_refusee():
    assert not conversions.retenue_vierge_relue(0x00)
    assert not conversions.retenue_vierge_relue(0xFF)


def _kohm(reference: str) -> float:
    return float(generer.carte.composant(reference).valeur.removesuffix("k"))


def _reseau(reference: str, broche: str) -> str:
    return next(b.reseau for b in generer.carte.composant(reference).broches if b.nom == broche)


def test_le_12_v_se_voit_a_travers_le_diviseur_du_schema():
    # Fiche de l’ESP32-S3 : 1 au-dessus de 0,75 × 3,3 V, 0 au-dessous de 0,25 × 3,3 V, 3,6 V au plus.
    part = _kohm("R2") / (_kohm("R1") + _kohm("R2"))
    assert 12 * 0.95 * part > 0.75 * 3.3
    assert 12 * 1.1 * part < 3.6


def test_la_tension_de_la_reserve_se_mesure_sans_diviseur():
    # L’INA219 supporte 26 V : sa borne est sur la réserve même, et sa lecture est la tension.
    assert _reseau("U3", "VIN+") == _reseau("J3", "+") == "V_RESERVE"
