import pytest

from bilan import (
    CAPACITE_BANC_F,
    CHUTE_DIODE_FIN_DE_CHARGE_V,
    DUREE_COURSE_MAX_S,
    FORCE_PLAFOND_N,
    MARGE_RESERVE,
    TENSION_CHARGE_V,
    TENSION_MIN_V,
    TENSION_REGLEE_V,
    bilan_12v,
    e24_precedente,
    force_au_calage,
    puissance_sur_reserve,
    reserve,
    resistance_ilim,
)


def test_le_banc_est_six_supercondensateurs_de_100_f_en_serie():
    assert CAPACITE_BANC_F == pytest.approx(100 / 6)
    # 2,5 V par cellule, sous les 2,7 V annoncés : durée de vie et froid.
    assert TENSION_CHARGE_V / 6 <= 2.7


def test_l_energie_utile_du_banc_est_d_environ_1500_j():
    r = reserve()
    attendu = 0.5 * CAPACITE_BANC_F * (TENSION_CHARGE_V ** 2 - TENSION_MIN_V ** 2)
    assert r.energie_utile_J == pytest.approx(attendu)
    assert 1300 <= r.energie_utile_J <= 1700


def test_la_reserve_couvre_une_fermeture_et_24_h_de_veille_avec_une_marge_de_2():
    r = reserve()
    fermeture = puissance_sur_reserve("mouvement") * DUREE_COURSE_MAX_S
    veille = puissance_sur_reserve("veille") * 24 * 3600
    assert r.energie_fermeture_J == pytest.approx(fermeture)
    assert r.energie_veille_J == pytest.approx(veille)
    assert MARGE_RESERVE == 2
    assert r.energie_besoin_J == pytest.approx(2 * (fermeture + veille))
    assert r.energie_utile_J >= r.energie_besoin_J


def test_le_chargeur_est_regle_plus_haut_que_la_reserve_de_la_chute_de_sa_diode():
    assert TENSION_REGLEE_V - CHUTE_DIODE_FIN_DE_CHARGE_V == pytest.approx(TENSION_CHARGE_V)
    # Même si la diode ne gardait rien, aucune cellule équilibrée ne passerait 2,7 V.
    assert TENSION_REGLEE_V / 6 <= 2.7
    # Réglé à 15 V, la réserve perdrait sa marge.
    sans_correction = 0.5 * CAPACITE_BANC_F * ((15 - CHUTE_DIODE_FIN_DE_CHARGE_V) ** 2 - TENSION_MIN_V ** 2)
    assert sans_correction < reserve().energie_besoin_J


def test_la_course_la_plus_longue_compte_1_5_fois_la_duree_normale():
    # Passage de 600 mm, course de 642 mm, pignon de 20 dents module 1 à 10 tr/min.
    vitesse = 10 / 60 * 3.141592653589793 * 20
    assert DUREE_COURSE_MAX_S == pytest.approx(1.5 * 642 / vitesse)


def test_la_veille_sur_reserve_tient_sous_10_mw():
    assert puissance_sur_reserve("veille") < 0.010


def test_la_recharge_est_limitee_a_0_5_a_et_borne_le_pic_au_12_v():
    b = bilan_12v()
    assert b["recharge"]["courant_A"] >= b["mouvement"]["courant_A"] >= b["repos"]["courant_A"]
    assert b["pic"] == b["recharge"]
    assert b["recharge"]["puissance_W"] == pytest.approx(15.8 * 0.5 / 0.88 + 12 * 0.020, rel=1e-3)


def test_la_resistance_de_limite_tient_la_force_sous_le_plafond():
    r_kohm = resistance_ilim()
    assert force_au_calage(r_kohm) <= FORCE_PLAFOND_N
    # La valeur E24 juste en dessous dépasserait le plafond.
    assert force_au_calage(e24_precedente(r_kohm)) > FORCE_PLAFOND_N
