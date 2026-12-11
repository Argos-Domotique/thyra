"""La notice de montage : chaque pièce posée une fois, toute la liste d’achat
utilisée, rien hors de la liste, une image par étape où l’étape se voit."""

import functools
import json
import re
from dataclasses import replace
from fractions import Fraction

import pytest

from parametres import PREREGLAGES
from porte.chiffrage import FOURNIES_AVEC, PIECES, QUINCAILLERIE, REGLES_QUINCAILLERIE, chiffrer
from porte.modele import MONTANT_Y, construire
from porte.notice import (ETAPES, image, image_mur, json_notice, nom_image, nom_image_mur,
                          notice, ouverture, poser)
from porte.prix import table_versionnee

CAS = [(nom, cote) for nom in PREREGLAGES for cote in ("droite", "gauche")]


@functools.cache
def _modele(nom, cote="droite"):
    return construire(replace(PREREGLAGES[nom], cote_rangement=cote))


@functools.cache
def _notice(nom, cote="droite"):
    modele = _modele(nom, cote)
    return notice(nom, modele, chiffrer(modele.pieces, table_versionnee()))


@pytest.mark.parametrize("nom,cote", CAS)
def test_chaque_piece_du_modele_est_posee_par_une_seule_etape(nom, cote):
    modele = _modele(nom, cote)
    posees = [p.nom for etape in poser(modele) for p in etape.nouvelles]
    assert sorted(posees) == sorted(p.nom for p in modele.pieces)


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_toute_la_liste_d_achat_sert_et_rien_n_en_sort(nom):
    modele = _modele(nom)
    chiffrage = chiffrer(modele.pieces, table_versionnee())
    contenu = _notice(nom)
    pieces = {l.designation for l in chiffrage.lignes if l.categorie == PIECES}
    references = {l.reference for l in chiffrage.lignes}
    quincaillerie = {l.reference for l in chiffrage.lignes if l.categorie == QUINCAILLERIE}
    utilisees, visserie = set(), set()
    for etape in contenu["etapes"]:
        for p in etape["pieces"]:
            utilisees.add(p["designation"])
            if p["designation"] in FOURNIES_AVEC:
                assert p["fournie_avec"] == FOURNIES_AVEC[p["designation"]]
                assert FOURNIES_AVEC[p["designation"]] in pieces
            else:
                assert p["references"], p
                assert set(p["references"]) <= references, p
        for q in etape["quincaillerie"]:
            assert q["reference"] in quincaillerie, q
            visserie.add(q["reference"])
    assert pieces <= utilisees
    assert utilisees <= pieces | set(FOURNIES_AVEC)
    assert visserie == quincaillerie


def test_chaque_regle_de_quincaillerie_est_partagee_entierement_entre_les_etapes():
    parts: dict[str, Fraction] = {}
    for etape in ETAPES:
        for designation, part in etape.quincaillerie:
            parts[designation] = parts.get(designation, Fraction(0)) + part
    assert parts == {r.designation: 1 for r in REGLES_QUINCAILLERIE}


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_la_visserie_d_une_etape_se_compte_en_pieces_entieres(nom):
    for etape in _notice(nom)["etapes"]:
        for q in etape["quincaillerie"]:
            if q["mesure"] == "u":
                assert isinstance(q["quantite"], int) and q["quantite"] > 0, (etape["titre"], q)
            else:
                assert q["quantite"] > 0


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_les_etapes_sont_numerotees_et_ont_chacune_une_image_et_des_consignes(nom):
    contenu = _notice(nom)
    assert [e["numero"] for e in contenu["etapes"]] == list(range(1, len(ETAPES) + 1))
    for etape in contenu["etapes"]:
        assert etape["image"] == nom_image(nom, etape["numero"])
        assert etape["consignes"]
        assert etape["pieces"] or etape["quincaillerie"] or etape["reprend"]
    reprend = {e["titre"]: e["reprend"] for e in contenu["etapes"]}
    assert reprend["Glisser le vantail et fermer le cadre"] == [2]
    assert reprend["Fixer le boîtier sur son support"] == [10, 11, 12]


@pytest.mark.parametrize("nom,cote", CAS)
def test_l_image_montre_les_pieces_de_l_etape_mises_en_valeur(nom, cote):
    for etape in poser(_modele(nom, cote)):
        svg = image(etape)
        assert svg.startswith("<svg ")
        assert 'class="etape"' in svg, (nom, cote, etape.numero, etape.titre)
        if etape.numero > 1 and etape.deja_posees:
            assert 'class="posee"' in svg, (nom, etape.numero)


def test_une_image_est_deterministe():
    etape = poser(_modele("350 × 450"))[2]
    assert image(etape) == image(etape)


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_avant_le_montage_debit_percages_et_pliages_suivent_le_modele(nom):
    modele = _modele(nom)
    contenu = _notice(nom)
    debit = {(d["designation"], d["longueur_mm"]): d for d in contenu["avant_le_montage"]["debit"]}
    for p in modele.pieces:
        if p.designation in ("Montant", "U du haut", "Cornière de la fente basse", "Couvre-joint"):
            assert (p.designation, p.longueur_mm) in debit
    assert debit[("Équerre", 30)]["quantite"] == 2 * 3 + 2  # U, deux cornières, la cloison
    percages = contenu["avant_le_montage"]["percages_boitier"]
    assert [p["nom"] for p in percages] == [p.nom for p in modele.percages_boitier]
    pliages = {p["piece"]: p for p in contenu["avant_le_montage"]["pliages"]}
    capot = modele.piece("Capot 1").forme.BoundBox
    assert pliages["Capot"]["longueur_mm"] == round(capot.XLength)
    assert pliages["Capot"]["ailes_mm"] == [round(capot.ZLength), round(capot.YLength)]
    assert "Support du boîtier" in pliages


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_les_reglages_au_premier_essai_viennent_du_modele(nom):
    reglages = _notice(nom)["reglages"]
    assert reglages["debrayage_mm"] == 4
    assert 0 < reglages["capteurs"]["ecart_mm"] <= 12
    assert reglages["capteurs"]["ecart_mm"] <= reglages["capteurs"]["portee_mm"]
    assert reglages["engrenement"] == {"module": 1, "dents_pignon": 20, "marge_mm": 15}
    assert reglages["adresse_modbus"] == {"interrupteurs": 4, "premiere": 1, "derniere": 16}


def test_la_notice_json_est_stable_et_ne_nomme_aucun_usage():
    texte = json_notice(_notice("350 × 450"))
    assert json.loads(texte)["prereglage"] == "350 × 450"
    for mot in ("poulailler", "poule", "préau", "trappe", "alektor"):
        assert mot not in texte.lower()
    assert not re.search(r"\d\.\d{4,}", texte)  # aucun flottant à rallonge


# --- Le mur déjà percé ---------------------------------------------------------

FIXATION = "Fixer le cadre au mur"


@pytest.mark.parametrize("nom,cote", CAS)
def test_la_notice_donne_la_cote_de_l_ouverture_a_preparer_dans_le_mur(nom, cote):
    """L’ouverture du mur est le passage ; le mur reste plein partout où le
    cadre s’appuie, et les trous de fixation se tracent depuis son coin bas."""
    modele = _modele(nom, cote)
    p = modele.parametres
    contenu = _notice(nom, cote)["avant_le_montage"]["ouverture"]
    assert (contenu["largeur_mm"], contenu["hauteur_mm"]) == (p.largeur, p.hauteur)
    assert contenu["image"] == nom_image_mur(nom)
    plein = contenu["mur_plein_mm"]
    au_mur = [x for x in modele.pieces if x.forme.BoundBox.YMax >= MONTANT_Y - 0.01]
    assert {x.designation for x in au_mur} >= {"Montant", "Couvre-joint", "Cloison arrière"}
    for x in au_mur:
        b = x.forme.BoundBox
        assert -plein["gauche"] <= b.XMin and b.XMax <= p.largeur + plein["droite"], x.nom
        assert -plein["dessous"] <= b.ZMin and b.ZMax <= p.hauteur + plein["dessus"], x.nom
    assert plein["dessous"] == 30
    assert min(plein["gauche"], plein["droite"]) == 72  # côté fermeture : montant et son retrait
    assert (plein["droite"] > plein["gauche"]) == (cote == "droite")  # le rangement, plus large
    assert contenu["retrait_montant_mm"] == 32
    assert [(t["x_mm"], t["z_mm"]) for t in contenu["trous_fixation"]] == [
        (t.x_mm, t.z_mm) for t in modele.trous_fixation]


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_l_image_du_mur_perce_porte_les_cotes_de_l_ouverture(nom):
    contenu = _notice(nom)["avant_le_montage"]["ouverture"]
    svg = image_mur(nom, ouverture(_modele(nom)))
    assert svg.startswith("<svg ")
    assert 'class="mur"' in svg and 'class="ouverture"' in svg
    for valeur in (contenu["largeur_mm"], contenu["hauteur_mm"], *contenu["mur_plein_mm"].values()):
        assert f">{valeur}<" in svg, valeur
    assert svg.count('class="trou"') == len(contenu["trous_fixation"])
    assert image_mur(nom, ouverture(_modele(nom))) == svg


@pytest.mark.parametrize("nom,cote", CAS)
def test_les_images_dessinent_le_mur_perce_des_la_pose(nom, cote):
    """Le cadre se monte sur l’établi, puis se pose sur le mur : dès cette
    étape, les images de la porte dessinent le mur percé derrière elle."""
    pose = None
    for etape in poser(_modele(nom, cote)):
        if etape.titre == FIXATION:
            pose = etape.numero
        au_mur = pose is not None and etape.etape.ensemble == "porte"
        assert (etape.mur is not None) == au_mur, (etape.numero, etape.titre)
        if au_mur:
            svg = image(etape)
            assert 'class="mur"' in svg, (nom, cote, etape.numero, etape.titre)
            assert 'class="ouverture"' in svg, (nom, cote, etape.numero)  # en tirets
            assert 'class="etape"' in svg, (nom, cote, etape.numero, etape.titre)
    assert pose is not None


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_l_etape_de_pose_part_du_mur_deja_perce(nom):
    contenu = _notice(nom)
    etape = next(e for e in contenu["etapes"] if e["titre"] == FIXATION)
    texte = " ".join(etape["consignes"])
    assert f"{nom} mm" in texte  # la cote de l’ouverture
    assert "ouverture" in texte and "32 mm" in texte  # le retrait du montant
    assert "{" not in texte and "}" not in texte
