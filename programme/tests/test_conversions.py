"""Ce que les pilotes tirent de leurs composants : des calculs, essayés sans carte.

Les valeurs attendues viennent des fiches des composants et de la mécanique de
la porte (pignon de 20 dents, module 1), calculées à la main.
"""

import pytest

from simulee import conversions


def test_un_tour_de_pignon_fait_avancer_le_vantail_de_son_perimetre():
    # 11 impulsions par tour de moteur, 4 fronts chacune, réducteur 1:600.
    assert conversions.chemin_um(11 * 4 * 600) == pytest.approx(62_832, abs=1)
    assert conversions.chemin_um(-11 * 4 * 600) == pytest.approx(-62_832, abs=1)


def test_la_plus_longue_course_se_compte_sans_deborder():
    # 100 allers-retours dans le même sens ne rebouclent pas.
    assert conversions.chemin_um(100 * 2 * 270_000) == pytest.approx(128_520_000, rel=0.001)


@pytest.mark.parametrize("allure, tension_mv, attendu", [
    (100, 15_000, 80),  # 12 V moyens sur 15 V
    (50, 15_000, 40),
    (100, 12_000, 100),
    (100, 7_000, 100),  # la réserve presque vide : tout ce qu’elle a
    (50, 7_000, 85.7),
    (0, 15_000, 0),
    (100, 0, 80),  # tension pas mesurée : supposée pleine, le moteur n’a jamais trop
])
def test_le_moteur_recoit_12_v_moyens_quelle_que_soit_la_reserve(allure, tension_mv, attendu):
    assert conversions.rapport_pourmille(allure, tension_mv) / 10 == pytest.approx(attendu, abs=0.1)


def test_le_courant_du_moteur_se_deduit_de_celui_de_la_reserve():
    # INA219 : 10 µV par pas, sur 0,1 Ω, soit 0,1 mA. 1 500 pas : 150 mA.
    assert conversions.courant_moteur_ma(1_500, 1_000) == 150
    # À 40 % du temps relié à la réserve, le moteur reçoit 150 mA quand elle en donne 60.
    assert conversions.courant_moteur_ma(600, 400) == 150
    assert conversions.courant_moteur_ma(-30, 400) == 0  # bruit autour de zéro
    assert conversions.courant_moteur_ma(32_000, 10) == 65_535  # borné, sans reboucler
    assert conversions.courant_moteur_ma(50, 0) == 5  # à l’arrêt


def test_la_tension_de_la_reserve():
    # INA219 : 4 mV par pas, à partir du bit 3. 15 V : 3 750 pas.
    assert conversions.tension_mv(3_750 << 3) == 15_000
    assert conversions.tension_mv(3_750 << 3 | 0b010) == 15_000  # les bits d’état ne comptent pas
