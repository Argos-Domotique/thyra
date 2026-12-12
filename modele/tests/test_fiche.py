import copy
import json
import re

import pytest

from parametres import PREREGLAGES, Parametres
from porte import fiche as fiche_module
from porte.boitier import PRESSE_ETOUPE
from porte.chiffrage import chiffrer
from porte.fiche import DENSITES_G_CM3, fiche, json_fiche, lire_modules
from porte.modele import construire
from porte.prix import table_versionnee


@pytest.fixture(scope="module")
def modules():
    return lire_modules()


@pytest.fixture(scope="module")
def modeles():
    return {nom: (construire(p), construire(p, "ouverte")) for nom, p in PREREGLAGES.items()}


@pytest.fixture(scope="module")
def fiches(modeles, modules):
    prix = table_versionnee()
    return {nom: fiche(nom, ferme, ouvert, chiffrer(ferme.pieces, prix), modules)
            for nom, (ferme, ouvert) in modeles.items()}


def _contient(boite: dict, forme_boite, tolerance=1e-6) -> bool:
    return (boite["x_min_mm"] - tolerance <= forme_boite.XMin
            and forme_boite.XMax <= boite["x_max_mm"] + tolerance
            and boite["y_min_mm"] - tolerance <= forme_boite.YMin
            and forme_boite.YMax <= boite["y_max_mm"] + tolerance
            and boite["z_min_mm"] - tolerance <= forme_boite.ZMin
            and forme_boite.ZMax <= boite["z_max_mm"] + tolerance)


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_l_encombrement_contient_toutes_les_pieces_vantail_ferme_et_ouvert(nom, modeles, fiches):
    ferme, ouvert = modeles[nom]
    encombrement = fiches[nom]["encombrement"]
    for position, modele in (("fermee", ferme), ("ouverte", ouvert)):
        for piece in modele.pieces:
            assert _contient(encombrement[position], piece.forme.optimalBoundingBox(False, False)), \
                f"{nom}, {position} : {piece.nom} dépasse l’encombrement"


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_l_encombrement_est_serre_au_dixieme(nom, modeles, fiches):
    ferme, _ = modeles[nom]
    boite = fiches[nom]["encombrement"]["fermee"]
    xmin = min(p.forme.optimalBoundingBox(False, False).XMin for p in ferme.pieces)
    zmax = max(p.forme.optimalBoundingBox(False, False).ZMax for p in ferme.pieces)
    assert xmin - 0.1 < boite["x_min_mm"] <= xmin
    assert zmax <= boite["z_max_mm"] < zmax + 0.1


def test_la_fiche_dit_le_passage_le_cote_de_rangement_et_le_repere(fiches):
    f = fiches["350 × 450"]
    assert f["prereglage"] == "350 × 450"
    assert f["passage"] == {"largeur_mm": 350, "hauteur_mm": 450}
    assert f["cote_rangement"] == "droite"
    assert set(f["repere"]) == {"unite", "x", "y", "z"}
    assert f["cadre"]["longueur_mm"] == 916


def test_les_trous_de_fixation_sont_ceux_du_cadre(modeles, fiches):
    ferme, _ = modeles["400 × 500"]
    assert fiches["400 × 500"]["trous_fixation"] == [
        {"x_mm": t.x_mm, "z_mm": t.z_mm, "diametre_mm": t.diametre_mm} for t in ferme.trous_fixation]
    assert len(fiches["400 × 500"]["trous_fixation"]) >= 4


def test_l_entree_du_cable_est_le_presse_etoupe_du_cable_sous_la_boite(modeles, fiches, modules):
    ferme, _ = modeles["350 × 450"]
    entree = fiches["350 × 450"]["entree_cable"]
    percage = next(p for p in ferme.percages_boitier if p.nom == "Presse-étoupe câble")
    boite = ferme.piece("Boîte étanche 1").forme.optimalBoundingBox(False, False)
    assert (entree["x_mm"], entree["y_mm"]) == (percage.x_mm, percage.h_mm)
    assert entree["z_mm"] == pytest.approx(boite.ZMin, abs=0.05)
    assert entree["sens"] == "vers le bas"
    assert entree["presse_etoupe"] == PRESSE_ETOUPE
    assert entree["conducteurs"] == [b["signal"] for b in modules["bornier"]]


def test_rangee_a_gauche_l_entree_du_cable_est_en_miroir(modules):
    prix = table_versionnee()
    droite = construire(Parametres(350, 450))
    gauche = construire(Parametres(350, 450, cote_rangement="gauche"))
    f_d = fiche("d", droite, droite, chiffrer(droite.pieces, prix), modules)
    f_g = fiche("g", gauche, gauche, chiffrer(gauche.pieces, prix), modules)
    assert f_g["cote_rangement"] == "gauche"
    assert f_g["entree_cable"]["x_mm"] == pytest.approx(350 - f_d["entree_cable"]["x_mm"])


def test_la_consommation_vient_de_la_liste_des_modules(modeles, modules):
    ferme, ouvert = modeles["350 × 450"]
    autres = copy.deepcopy(modules)
    autres["consommation_12V"] = {
        "repos": {"puissance_W": 1.0, "courant_A": 0.1},
        "mouvement": {"puissance_W": 2.0, "courant_A": 0.2},
        "recharge": {"puissance_W": 3.0, "courant_A": 0.3},
        "pic": {"puissance_W": 3.0, "courant_A": 0.3},
    }
    autres["reserve"]["duree_recharge_s"] = 123
    c = fiche("350 × 450", ferme, ouvert, chiffrer(ferme.pieces, {}), autres)["consommation"]
    assert c["tension_V"] == 12
    assert c["pic"] == {"puissance_W": 3.0, "courant_A": 0.3}
    assert c["mouvement"] == {"puissance_W": 2.0, "courant_A": 0.2}
    assert c["veille"] == {"puissance_W": 1.0, "courant_A": 0.1}
    assert c["recharge"] == {"puissance_W": 3.0, "courant_A": 0.3}
    assert c["premiere_charge_s"] == 123
    assert c["note"].startswith(modules["avertissement"])


def test_le_prix_total_et_sa_date_viennent_du_chiffrage(modeles, fiches):
    ferme, _ = modeles["400 × 500"]
    chiffrage = chiffrer(ferme.pieces, table_versionnee())
    prix = fiches["400 × 500"]["prix"]
    assert prix["total_eur"] == chiffrage.total
    assert prix["date_releve"] == chiffrage.date_releve.isoformat()
    assert prix["lignes_sans_prix"] == len(chiffrage.sans_prix) == 0
    assert prix["lignes_sans_lien"] == len(chiffrage.sans_lien)
    assert prix["outillage_eur"] == chiffrage.sous_totaux["Outillage"] > 0
    assert "quincaillerie" in prix["perimetre"] and "outillage" in prix["perimetre"]


def test_un_chiffrage_sans_prix_se_dit_partiel(modeles, modules):
    ferme, ouvert = modeles["350 × 450"]
    prix = fiche("350 × 450", ferme, ouvert, chiffrer(ferme.pieces, {}), modules)["prix"]
    assert prix["total_eur"] == 0
    assert prix["date_releve"] is None
    assert prix["lignes_sans_prix"] > 0


def test_chaque_materiau_du_modele_a_une_densite(modeles):
    ferme, _ = modeles["350 × 450"]
    assert {p.materiau for p in ferme.pieces} <= set(DENSITES_G_CM3)


def test_la_masse_somme_les_volumes_par_leur_densite(modeles, fiches):
    ferme, _ = modeles["350 × 450"]
    attendue = sum(p.forme.Volume / 1000 * DENSITES_G_CM3[p.materiau] for p in ferme.pieces) / 1000
    assert fiches["350 × 450"]["masse_kg"] == round(attendue, 2)
    assert 3 < fiches["350 × 450"]["masse_kg"] < 15
    assert "majorée" in fiches["350 × 450"]["masse_note"]


def test_un_materiau_sans_densite_est_refuse(modeles, modules, monkeypatch):
    ferme, ouvert = modeles["350 × 450"]
    monkeypatch.setattr(fiche_module, "DENSITES_G_CM3", {})
    with pytest.raises(ValueError, match="densité"):
        fiche("350 × 450", ferme, ouvert, chiffrer(ferme.pieces, {}), modules)


POULAILLER = re.compile(r"rfid|poul|alektor|parc|abri|volaille|coffret|antenne", re.IGNORECASE)


def test_la_fiche_ne_contient_rien_de_propre_au_poulailler(fiches):
    for f in fiches.values():
        assert not POULAILLER.search(json_fiche(f))


def test_le_json_est_deterministe_et_lisible(fiches):
    texte = json_fiche(fiches["350 × 450"])
    assert texte == json_fiche(json.loads(texte))
    assert texte.endswith("}\n")
    assert "-0.0" not in texte
    assert json.loads(texte)["format"] == 1


def test_la_fiche_dit_le_volume_que_demande_l_electronique(modeles, fiches):
    """Ticket #32 : de quoi choisir une autre boîte, sans relire le modèle."""
    for nom, fiche in fiches.items():
        volume, interieur = (fiche["electronique"][c] for c in
                             ("volume_necessaire_mm", "interieur_necessaire_mm"))
        dedans = dict(zip(volume, modeles[nom][0].boite.interieur()))
        for axe in dedans:
            assert 0 < volume[axe] < interieur[axe] <= dedans[axe]
