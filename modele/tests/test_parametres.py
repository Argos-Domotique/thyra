import dataclasses

import pytest

from parametres import (
    HAUTEUR_MAX,
    HAUTEUR_MIN,
    LARGEUR_MAX,
    LARGEUR_MIN,
    PREREGLAGES,
    ParametreHorsLimites,
    Parametres,
)


def test_deux_prereglages_nommes_par_leurs_cotes():
    assert list(PREREGLAGES) == ["350 × 450", "400 × 500"]
    for nom, p in PREREGLAGES.items():
        assert nom == f"{p.largeur} × {p.hauteur}"


def test_vantail_de_4_mm_en_350_x_450_et_de_3_mm_en_400_x_500():
    assert PREREGLAGES["350 × 450"].epaisseur_vantail == 4
    assert PREREGLAGES["400 × 500"].epaisseur_vantail == 3


def test_la_plage_est_250_600_par_300_700_mm():
    assert (LARGEUR_MIN, LARGEUR_MAX, HAUTEUR_MIN, HAUTEUR_MAX) == (250, 600, 300, 700)


@pytest.mark.parametrize("largeur, hauteur", [(250, 300), (600, 700), (425, 512)])
def test_des_cotes_dans_la_plage_sont_acceptees(largeur, hauteur):
    Parametres(largeur, hauteur)


@pytest.mark.parametrize(
    "largeur, hauteur",
    [(249, 450), (601, 450), (350, 299), (350, 701), (0, 0), (1000, 1000)],
)
def test_des_cotes_hors_plage_sont_refusees_avec_un_message_qui_cite_la_plage(largeur, hauteur):
    with pytest.raises(ParametreHorsLimites) as erreur:
        Parametres(largeur, hauteur)
    message = str(erreur.value)
    assert "250–600 × 300–700 mm" in message
    assert f"{largeur} × {hauteur} mm" in message


def test_le_cote_de_rangement_est_gauche_ou_droite():
    assert Parametres(350, 450).cote_rangement == "droite"
    Parametres(350, 450, cote_rangement="gauche")
    with pytest.raises(ParametreHorsLimites, match="gauche ou droite"):
        Parametres(350, 450, cote_rangement="haut")


def test_un_vantail_d_epaisseur_nulle_est_refuse():
    with pytest.raises(ParametreHorsLimites, match="épaisseur"):
        Parametres(350, 450, epaisseur_vantail=0)


def test_les_parametres_sont_figes():
    with pytest.raises(dataclasses.FrozenInstanceError):
        PREREGLAGES["350 × 450"].largeur = 360
