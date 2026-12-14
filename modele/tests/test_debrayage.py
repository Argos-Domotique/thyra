"""Le débrayage (ticket #33) : lever le levier sort le pignon de la
crémaillère et actionne le contact « débrayée », sans que rien ne se heurte
entre les deux ; lâché, le ressort ramène tout."""

import functools
import math
from dataclasses import replace

import pytest

from parametres import MARGE_BOITIER, PREREGLAGES
from porte import debrayage
from porte.boitier import COIN, COUVERCLE_EP, _tourne, DEBATTEMENT_DEBRAYAGE, JOINT_EP, MODULE, PIEDS
from porte.modele import construire

CAS = [(nom, cote) for nom in PREREGLAGES for cote in ("droite", "gauche")]
MONTENT = ["Berceau du moteur 1", "Moteur 1", "Accouplement 1", "Arbre 1", "Pignon 1", "Joint à lèvre 1"]
TOURNENT = ["Levier de débrayage 1", "Axe du levier 1", "Moyeu du levier 1",
            "Moyeu de la manivelle 1", "Manivelle 1"]
PIECES = [*MONTENT, *TOURNENT, "Ressort du levier 1", "Patte du ressort 1", "Bague d’arrêt 1",
          "Presse-étoupe du levier 1", "Contact débrayée 1"]


@functools.cache
def _modele(nom="350 × 450", cote="droite", position="fermee", pose=0.0):
    return construire(replace(PREREGLAGES[nom], cote_rangement=cote), position, pose)


def _bb(modele, nom):
    return modele.piece(nom).forme.BoundBox


def _volume_commun(a, b):
    if not a.forme.BoundBox.intersect(b.forme.BoundBox):
        return 0
    return a.forme.common(b.forme).Volume


@pytest.mark.parametrize("nom,cote", CAS)
def test_lever_le_levier_sort_le_pignon_et_actionne_le_contact(nom, cote):
    embraye, debraye = _modele(nom, cote), _modele(nom, cote, pose=1.0)
    haut_dents = _bb(embraye, "Crémaillère 1").ZMax
    assert _bb(embraye, "Pignon 1").ZMin < haut_dents - MODULE  # il engrène
    assert _bb(debraye, "Pignon 1").ZMin > haut_dents  # il est sorti
    for piece in ("Pignon 1", "Arbre 1", "Joint à lèvre 1"):
        assert _bb(debraye, piece).ZMin - _bb(embraye, piece).ZMin == pytest.approx(
            DEBATTEMENT_DEBRAYAGE, abs=0.05), piece
    m = embraye.mecanisme
    assert not m.pose(0).contact_actionne and m.pose(1).contact_actionne
    # La poignée monte, des deux côtés de rangement.
    assert _bb(debraye, "Levier de débrayage 1").ZMax > _bb(embraye, "Levier de débrayage 1").ZMax + 40


def test_le_contact_n_agit_que_si_le_pignon_est_sorti_de_la_cremaillere():
    """Les dents s’engagent de 2 mm : actionné, le contact dit vrai."""
    m = _modele().mecanisme
    engagement = _bb(_modele(), "Crémaillère 1").ZMax - _bb(_modele(), "Pignon 1").ZMin
    for i in range(101):
        if m.pose(i / 100).contact_actionne:
            assert m.montee(i / 100 * m.levier_leve) > engagement
    # En butée, le poussoir n’est pas écrasé : la lame reste au-dessus du corps.
    enfonce = debrayage.POUSSOIR * math.sin(-m.pose(1).lame)
    assert 0 < enfonce < debrayage.LAME_AGIT - debrayage.LAME_EP


@pytest.mark.parametrize("nom,cote,position", [("350 × 450", "droite", "fermee"),
                                               ("350 × 450", "gauche", "ouverte"),
                                               ("400 × 500", "droite", "ouverte")])
@pytest.mark.parametrize("pose", [0.0, 0.25, 0.5, 0.75, 1.0])
def test_rien_ne_se_heurte_du_repos_a_la_butee(nom, cote, position, pose):
    modele = _modele(nom, cote, position, pose)
    for nom_piece in PIECES:
        piece = modele.piece(nom_piece)
        for autre in modele.pieces:
            if autre.nom == nom_piece or {nom_piece, autre.nom} == {"Pignon 1", "Crémaillère 1"}:
                continue
            assert _volume_commun(piece, autre) < 1e-2, (nom_piece, autre.nom)


@pytest.mark.parametrize("pose", [0.0, 0.25, 0.5, 0.75, 1.0])
def test_la_visserie_du_debrayage_ne_heurte_rien(pose):
    """Les vis, écrous et têtes ne sont pas dessinés dans le modèle : leurs
    volumes sont essayés ici."""
    modele = _modele(pose=pose)
    m = modele.mecanisme
    b = _bb(modele, "Boîte étanche 1")
    r = debrayage.Repere(b.XMin + COIN[0], b.ZMin + COIN[1], _bb(modele, "Platine moteur 1").YMin)
    p = m.pose(pose)
    teton = [m.teton(p.levier)]
    moyeu = debrayage.points_moyeu(m, p.levier)
    d_levier = r.y - _bb(modele, "Levier de débrayage 1").YMin
    volumes = {
        "pivot et guidage": [r.cylindre(c, *d) for c in (m.pivot, m.guide)
                             for d in ((-3, 13, 4), (3, 3.8, 9), (3.8, 8.8, 8.1))],
        "téton": [r.cylindre(c, *d) for c in teton for d in ((0.5, 16.5, 4), (16.5, 20.5, 7), (8.5, 13.5, 8.1))],
        "moteur": [r.cylindre(_tourne(m.pivot, c, p.berceau), *d) for c in m.vis_moteur
                   for d in ((-3, 0, 5.5),)],
        "moyeu de la manivelle": [r.cylindre(c, 10.5, 13.5, 5.5) for c in moyeu],
        "moyeu du levier": [r.cylindre(c, d_levier, d_levier + 3, 5.5) for c in moyeu],
        "contact": [r.cylindre(c, *d) for c in m.trous_contact for d in ((10.8, 13.8, 5.5), (-3, 10.8, 3))],
    }
    for cle, formes in volumes.items():
        for forme in formes:
            for piece in modele.pieces:
                if piece.forme.BoundBox.intersect(forme.BoundBox):
                    assert piece.forme.common(forme).Volume < 1e-2, (cle, piece.nom)
            for autre, autres in volumes.items():
                if autre != cle:
                    assert all(forme.common(a).Volume < 1e-2 for a in autres), (cle, autre)


def test_au_repos_la_cremaillere_ne_peut_pas_chasser_le_pignon():
    """Le téton est juste sous l’axe : une poussée du berceau vers le haut passe
    par l’axe et ne fait pas tourner le levier."""
    m = _modele().mecanisme
    assert m.teton(0)[0] == pytest.approx(m.axe[0]) and m.teton(0)[1] < m.axe[1]
    petit = 0.01
    assert m.montee(petit) < 0.005 * petit * debrayage.RAYON_MANIVELLE * 10


@pytest.mark.parametrize("nom,cote", CAS)
def test_le_levier_son_axe_et_son_ressort_sont_des_pieces_distinctes(nom, cote):
    modele = _modele(nom, cote)
    levier, axe, ressort = (modele.piece(n) for n in
                            ("Levier de débrayage 1", "Axe du levier 1", "Ressort du levier 1"))
    assert levier.longueur_mm == 101 and "Aluminium" in levier.materiau
    b = axe.forme.BoundBox
    assert (b.XLength, b.ZLength) == pytest.approx((8, 8), abs=0.01)
    assert b.YLength == pytest.approx(axe.longueur_mm, abs=0.5)
    # Le ressort de l’article (HPC ET4138) : fil 0,8, Ø 9, des spires et deux boucles.
    r = ressort.forme
    assert r.optimalBoundingBox(False, False).XLength == pytest.approx(9, abs=0.1)
    assert len(r.Solids) == debrayage.SPIRES + 2
    assert "Ø 9, fil 0,8" in ressort.section


def test_le_ressort_reste_tendu_et_sous_sa_charge_et_ramene_le_levier():
    m = _modele().mecanisme
    longueurs = [m.longueur_ressort(i / 20 * m.levier_leve) for i in range(21)]
    assert longueurs == sorted(longueurs)  # il tire toujours vers le repos
    assert longueurs[0] > debrayage.RESSORT_VIDE
    assert debrayage.force_ressort(longueurs[0]) > 2  # N, au repos
    assert debrayage.force_ressort(longueurs[-1]) < 0.8 * debrayage.RESSORT_CHARGE_MAX


@pytest.mark.parametrize("nom,cote", CAS)
def test_le_ressort_tient_dans_le_trou_du_levier_et_dans_celui_de_la_patte(nom, cote):
    modele = _modele(nom, cote)
    ressort = modele.piece("Ressort du levier 1").forme
    for autre in ("Levier de débrayage 1", "Patte du ressort 1"):
        assert ressort.distToShape(modele.piece(autre).forme)[0] < 0.2, autre


@pytest.mark.parametrize("nom,cote", CAS)
@pytest.mark.parametrize("pose", [0.0, 1.0])
def test_les_deux_passages_de_la_boite_restent_etanches(nom, cote, pose):
    """L’axe du levier passe dans un presse-étoupe serré sur lui ; le joint de
    l’arbre couvre toute la lumière du fond, pignon levé ou non."""
    modele = _modele(nom, cote, pose=pose)
    presse, axe = modele.piece("Presse-étoupe du levier 1"), modele.piece("Axe du levier 1")
    assert presse.forme.distToShape(axe.forme)[0] == pytest.approx(0, abs=1e-6)
    percages = {p.nom: p for p in modele.percages_boitier}
    p, couvercle = percages["Axe du levier"], _bb(modele, "Couvercle 1")
    b = presse.forme.BoundBox
    assert b.YMin < couvercle.YMin and b.YMax > couvercle.YMin + COUVERCLE_EP  # des deux côtés
    assert min(b.XLength, b.ZLength) > p.diametre_mm + 4
    assert (b.Center.x, b.Center.z) == pytest.approx((p.x_mm, p.h_mm), abs=0.01)

    fond, joint = percages["Passage de l’arbre"], modele.piece("Joint à lèvre 1").forme
    assert fond.course_mm == DEBATTEMENT_DEBRAYAGE
    j = joint.BoundBox
    assert j.YMin == pytest.approx(_bb(modele, "Boîte étanche 1").YMax - PIEDS)  # contre le fond
    rayon = fond.diametre_mm / 2
    for z in (fond.h_mm - rayon, fond.h_mm + fond.course_mm + rayon):
        assert math.hypot(0, z - j.Center.z) + 2 <= j.ZLength / 2
    # La mousse du capot le presse contre le fond sur tout son chemin.
    mousse = _bb(modele, "Mousse du joint 1")
    assert mousse.YMin == pytest.approx(j.YMin + JOINT_EP)
    assert mousse.YMax == pytest.approx(_bb(modele, "Capot 1").YMin)
    assert mousse.ZMin < j.ZMin and j.ZMax < mousse.ZMax
    assert mousse.XMin < j.XMin and j.XMax < mousse.XMax


@pytest.mark.parametrize("cote", ["droite", "gauche"])
def test_le_levier_reste_devant_le_couvercle(cote):
    for pose in (0.0, 1.0):
        modele = _modele(cote=cote, pose=pose)
        couvercle = _bb(modele, "Couvercle 1")
        for nom in ("Levier de débrayage 1", "Patte du ressort 1", "Ressort du levier 1"):
            b = _bb(modele, nom)
            assert couvercle.XMin < b.XMin and b.XMax < couvercle.XMax, nom
            assert couvercle.ZMin < b.ZMin and b.ZMax < couvercle.ZMax, nom
            assert b.YMax <= couvercle.YMin + 1e-6, nom


def test_le_mecanisme_garde_sa_marge_sous_l_electronique():
    modele = _modele(pose=1.0)
    bas = min(_bb(modele, p.nom).ZMin for p in modele.groupe("Électronique")
              if p.designation != "Contact débrayée")
    for nom in ("Moteur 1", "Berceau du moteur 1", "Moyeu de la manivelle 1", "Manivelle 1",
                "Contact débrayée 1"):
        assert _bb(modele, nom).ZMax <= bas - MARGE_BOITIER + 0.01, nom
