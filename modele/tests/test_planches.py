"""Les plans A3 de fabrication : six planches par préréglage (ensemble,
vantail, cadre, perçages du boîtier, positions de pose, débrayage), PDF déterministes, cotes de fabrication
lisibles dans le texte des planches."""

from dataclasses import replace

import FreeCAD
import pytest

from lecture_pdf import formats, textes, verifier_structure
from parametres import PREREGLAGES
from porte.cable import BOUCLE
from porte.modele import construire
from porte.dessin import mm
from porte.planches import PLANCHES, planches

NOMS = list(PREREGLAGES)


@pytest.fixture(scope="module", params=NOMS)
def nom(request):
    return request.param


@pytest.fixture(scope="module")
def modele(nom):
    return construire(PREREGLAGES[nom])


@pytest.fixture(scope="module")
def pdf(modele, nom):
    return planches(modele, nom)


def _boite(modele, pieces) -> FreeCAD.BoundBox:
    boite = FreeCAD.BoundBox()
    for piece in pieces:
        boite.add(piece.forme.BoundBox)
    return boite


def test_six_planches_a3_paysage(pdf):
    assert list(pdf) == list(PLANCHES) == ["1-ensemble", "2-vantail", "3-cadre", "4-boitier",
                                           "5-pose", "6-debrayage"]
    for octets in pdf.values():
        verifier_structure(octets)
        assert formats(octets) == [pytest.approx((1190.55, 841.89), abs=0.01)]


def test_chaque_planche_a_son_cartouche(pdf, nom):
    for cle, octets in pdf.items():
        t = textes(octets)
        titre, reference = PLANCHES[cle]
        assert "Planche" in t and titre in t and reference in t
        assert "Thyra — porte automatique (écosystème ArgOS)" in t
        assert any(f"Porte {nom}" in ligne and "rangée à droite" in ligne for ligne in t)
        assert "Généré par modele/generer.py depuis modele/parametres.py" in t


def test_identiques_d_une_generation_a_l_autre(nom, pdf):
    assert planches(construire(PREREGLAGES[nom]), nom) == pdf


def test_l_ensemble_cote_le_cadre_le_passage_et_l_encombrement(modele, pdf):
    t = textes(pdf["1-ensemble"])
    p = modele.parametres
    assert mm(modele.longueur_cadre) in t
    assert mm(p.largeur) in t and mm(p.hauteur) in t
    b = modele.boite_englobante()
    assert f"{mm(b.XLength)} × {mm(b.ZLength)} × {mm(b.YLength)}" in " ".join(t)


def test_le_vantail_a_ses_cotes_de_decoupe(modele, pdf):
    t = textes(pdf["2-vantail"])
    v = modele.piece("Vantail 1")
    b = v.forme.BoundBox
    assert mm(b.XLength) in t and mm(b.ZLength) in t
    assert "4 × R 6" in t
    assert any(f"{mm(modele.parametres.epaisseur_vantail)} mm" in ligne for ligne in t)
    assert f"{modele.dents_cremaillere} dents" in " ".join(t)


def test_le_cadre_cote_ses_trous_de_fixation_et_ses_profiles(modele, pdf):
    t = textes(pdf["3-cadre"])
    tout = " ".join(t)
    cadre = _boite(modele, modele.groupe("Cadre"))  # les deux montants
    for trou in modele.trous_fixation:
        assert mm(trou.x_mm - cadre.XMin) in t
        assert mm(trou.z_mm - cadre.ZMin) in t
    assert f"Ø {mm(modele.trous_fixation[0].diametre_mm)}" in tout
    assert mm(modele.longueur_cadre) in t
    for designation in ("Montant", "U du haut", "Patin PEHD", "Cornière de la fente basse", "Capot",
                        "Couvre-joint", "Cloison arrière", "Support du boîtier"):
        piece = next(x for x in modele.pieces if x.designation == designation)
        assert designation in t
        assert mm(piece.longueur_mm) in t


def test_le_cadre_cote_la_cloison_arriere_et_le_support_du_boitier(modele, pdf):
    t = textes(pdf["3-cadre"])
    for nom in ("Cloison arrière 1", "Support du boîtier 1"):
        b = modele.piece(nom).forme.BoundBox
        assert mm(b.YLength) in t and mm(b.ZLength) in t, nom


def test_les_percages_du_boitier_sont_cotes(modele, pdf):
    t = textes(pdf["4-boitier"])
    corps, couvercle = (modele.piece(n).forme.BoundBox for n in ("Boîte étanche 1", "Couvercle 1"))
    for p in modele.percages_boitier:
        boite = couvercle if p.face == "couvercle" else corps  # la pièce que l’on perce
        assert p.nom in t
        assert f"Ø {mm(p.diametre_mm)}" in t
        assert mm(p.x_mm - boite.XMin) in t
        origine = boite.YMin if p.face == "dessous" else boite.ZMin
        assert mm(p.h_mm - origine) in t
        assert p.etancheite in t
    assert modele.boite.reference in " ".join(t)


def test_le_plan_du_boitier_montre_le_chemin_du_cable_du_bus(modele, pdf):
    t = textes(pdf["4-boitier"])
    texte = " ".join(t)
    assert "Chemin du câble du bus" in t
    for mot in ("boucle d’égouttage", "le long du mur", "vers le contrôleur", "passage"):
        assert mot in t, mot
    # Les notes disent pourquoi les presse-étoupes sont dessous et où passe le câble.
    assert "pour que l’eau ne remonte pas le long des câbles" in texte
    assert "Jamais devant le passage." in texte
    assert f"creux {mm(BOUCLE)} mm plus bas" in texte


def test_une_porte_rangee_a_gauche_a_ses_planches(nom):
    gauche = construire(replace(PREREGLAGES[nom], cote_rangement="gauche"))
    pdf = planches(gauche, nom)
    assert list(pdf) == list(PLANCHES)
    assert any("rangée à gauche" in ligne for ligne in textes(pdf["1-ensemble"]))


def test_la_planche_de_pose_reprend_mot_pour_mot_chaque_cote_de_la_notice(modele, pdf):
    """Concordance notice / plans : chaque cote d’une image de la notice est
    sur la planche 5/6, sous son numéro (« 4.2-3 »), mot pour mot."""
    from porte.planches import lignes_pose

    texte = " ".join(textes(pdf["5-pose"]))
    lignes = lignes_pose(modele)
    assert len(lignes) > 100
    for etiquette, ligne in lignes:
        assert etiquette in texte
        assert " ".join(ligne.split()) in " ".join(texte.split()), ligne


def test_les_cotes_de_la_notice_concordent_avec_les_planches_du_vantail_et_du_boitier(modele, pdf):
    """L’aimant, les perçages du boîtier et les trous des montants : mêmes
    nombres dans la notice et sur les planches 2, 3 et 4."""
    from porte.notice import cotes_percages

    vantail = " ".join(textes(pdf["2-vantail"]))
    v = modele.piece("Vantail 1").forme.BoundBox
    a = modele.piece("Aimant 1").forme.BoundBox
    assert mm(v.ZMax - (a.ZMin + a.ZMax) / 2) in vantail
    boitier = textes(pdf["4-boitier"])
    for cote in cotes_percages(modele):
        for valeur in cote.valeurs:
            assert mm(valeur) in boitier, cote.ligne


def test_la_planche_du_debrayage_cote_chaque_tole_et_les_deux_positions(modele, pdf):
    """Ticket #33 : de quoi découper le levier, la manivelle, le berceau, la
    platine et la patte, et la longueur où couper l’axe."""
    t = textes(pdf["6-debrayage"])
    texte = " ".join(t)
    for nom_piece in ("Levier de débrayage 1", "Manivelle 1", "Berceau du moteur 1", "Platine moteur 1",
                      "Patte du ressort 1"):
        b = modele.piece(nom_piece).forme.BoundBox
        assert mm(b.XLength) in t and mm(b.ZLength) in t, nom_piece
    assert "pignon 2 mm dans les dents" in texte and "pignon 2 mm au-dessus des dents" in texte
    assert f"{mm(modele.piece('Axe du levier 1').longueur_mm)} mm, coupé dans la même barre" in texte
    for trou in ("Téton", "Ressort", "Bout de l’axe du levier", "Lumière du téton (couchée), milieu"):
        assert trou in t


def test_les_trous_du_debrayage_tombent_sur_ceux_des_pieces(modele):
    """Chaque trou coté est bien vide dans la tôle dessinée, et bordé de
    matière."""
    from porte.boitier import COIN
    from porte.planches import Contexte, _trous_debrayage

    boite = modele.piece("Boîte étanche 1").forme.BoundBox
    for nom_piece, trous in _trous_debrayage(Contexte(modele, "")).items():
        forme = modele.piece(nom_piece).forme
        b = forme.BoundBox
        for quoi, (u, v), diametre in trous:
            centre = FreeCAD.Vector(boite.XMin + COIN[0] + u, b.Center.y, boite.ZMin + COIN[1] + v)
            assert not forme.isInside(centre, 1e-6, True), (nom_piece, quoi)
            largeur = float(diametre.removeprefix("Ø ").split(" × ")[0].replace(",", "."))
            for sens in (1, -1):
                # Les lumières couchées se mesurent debout, les autres à l’horizontale.
                d = (FreeCAD.Vector(0, 0, sens) if "couchée" in quoi else FreeCAD.Vector(sens, 0, 0))
                assert not forme.isInside(centre + d * (largeur / 2 - 0.1), 1e-6, True), (nom_piece, quoi)
                assert forme.isInside(centre + d * (largeur / 2 + 0.1), 1e-6, True), (nom_piece, quoi)
