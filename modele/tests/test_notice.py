"""La notice de montage : la porte finie sur le mur d’abord, chaque étape en
sous-étapes, chaque pièce posée une fois, toute la liste d’achat utilisée,
rien hors de la liste, une image par sous-étape où la sous-étape se voit, sa
visserie dessinée à sa place avec son repère et son nombre, et tout ce qui
est déjà monté repris d’une image à l’autre."""

import functools
import html
import json
import re
from dataclasses import replace
from fractions import Fraction

import FreeCAD
import pytest

from parametres import PREREGLAGES
from porte.dessin import mm
from porte.carte import PLAQUES
from porte.fiche import lire_modules
from porte.chiffrage import DECOUPEES_DANS, FOURNIES_AVEC, PIECES, QUINCAILLERIE, REGLES_QUINCAILLERIE, chiffrer
from porte.fixations import emplacements
from porte.modele import MONTANT_Y, construire
from porte.notice import (ETAPES, FINIE, MUR_SEUL, REGLAGES, genre, image, image_mur, json_notice,
                          mise_en_scene, nom_image, nom_image_mur, notice, ouverture, poser)
from porte.pdf import largeur_texte
from porte.prix import table_versionnee

CAS = [(nom, cote) for nom in PREREGLAGES for cote in ("droite", "gauche")]


@functools.cache
def _modele(nom, cote="droite"):
    return construire(replace(PREREGLAGES[nom], cote_rangement=cote))


@functools.cache
def _notice(nom, cote="droite"):
    modele = _modele(nom, cote)
    return notice(nom, modele, chiffrer(modele.pieces, table_versionnee()))


@functools.cache
def _images(nom, cote="droite"):
    """Les sous-étapes posées et leurs images, calculées une fois."""
    return [(x, image(x)) for x in poser(_modele(nom, cote))]


def _sous_etapes(contenu):
    return [se for etape in contenu["etapes"] for se in etape["sous_etapes"]]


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
    for etape in _sous_etapes(contenu):
        for p in etape["pieces"]:
            utilisees.add(p["designation"])
            if p["designation"] in FOURNIES_AVEC:
                assert p["fournie_avec"] == FOURNIES_AVEC[p["designation"]]
                assert FOURNIES_AVEC[p["designation"]] in pieces
            elif p["designation"] in DECOUPEES_DANS:
                assert p["references"] == [DECOUPEES_DANS[p["designation"]]]
            else:
                assert p["references"], p
                assert set(p["references"]) <= references, p
        for q in etape["quincaillerie"]:
            assert q["reference"] in quincaillerie, q
            visserie.add(q["reference"])
    assert pieces <= utilisees
    assert utilisees <= pieces | set(FOURNIES_AVEC) | set(DECOUPEES_DANS)
    assert visserie == quincaillerie


def test_chaque_regle_de_quincaillerie_est_partagee_entierement_entre_les_etapes():
    parts: dict[str, Fraction] = {}
    for etape in ETAPES:
        for sous_etape in etape.sous_etapes:
            for designation, part in sous_etape.quincaillerie:
                parts[designation] = parts.get(designation, Fraction(0)) + part
    assert parts == {r.designation: 1 for r in REGLES_QUINCAILLERIE}


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_la_visserie_d_une_etape_se_compte_en_pieces_entieres(nom):
    for etape in _sous_etapes(_notice(nom)):
        for q in etape["quincaillerie"]:
            if q["mesure"] == "u":
                assert isinstance(q["quantite"], int) and q["quantite"] > 0, (etape["image"], q)
            else:
                assert q["quantite"] > 0


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_chaque_etape_est_decoupee_en_sous_etapes_chacune_avec_son_image(nom):
    contenu = _notice(nom)
    assert [e["numero"] for e in contenu["etapes"]] == list(range(1, len(ETAPES) + 1))
    for etape in contenu["etapes"]:
        assert len(etape["sous_etapes"]) >= 2, etape["titre"]
        assert [se["numero"] for se in etape["sous_etapes"]] == list(
            range(1, len(etape["sous_etapes"]) + 1))
        for se in etape["sous_etapes"]:
            assert se["image"] == nom_image(nom, etape["numero"], se["numero"])
            assert se["consignes"]
    reprend = {e["titre"]: e["reprend"] for e in contenu["etapes"]}
    assert reprend["Glisser le vantail et fermer le cadre"] == [3]
    assert reprend["Fixer la boîte sur son support"] == [11]
    assert reprend["Poser la platine dans la boîte"] == [13, 14]
    assert reprend["Câbler le boîtier"] == []
    assert reprend["Régler au premier essai"] == [18]  # le couvercle équipé
    assert nom_image(nom, 3, 2) == f"notice-{nom.replace(' × ', 'x')}-03-2.svg"


@pytest.mark.parametrize("nom,cote", CAS)
def test_l_image_montre_les_pieces_de_la_sous_etape_mises_en_valeur(nom, cote):
    for etape, svg in _images(nom, cote):
        assert svg.startswith("<svg ")
        if etape.apercu:
            continue
        # Un plan de câblage ne pose rien : ce sont ses fils qui sont en valeur.
        assert 'class="etape"' in svg or 'class="etape fil"' in svg, (
            nom, cote, etape.numero, etape.sous, etape.titre)
        if etape.deja_posees:
            assert 'class="posee"' in svg, (nom, etape.numero, etape.sous)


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
def test_les_reglages_au_premier_essai_sont_la_derniere_etape(nom):
    """Ticket #25 : les réglages ne sont plus un bloc à part de la page mais
    la dernière étape de la notice, une sous-étape par réglage (adresse
    Modbus couvercle ouvert, puis débrayage, engrènement et aimants face aux
    capteurs), avec les valeurs du modèle dans leurs consignes."""
    contenu = _notice(nom)
    derniere = contenu["etapes"][-1]
    assert derniere["titre"] == REGLAGES
    consignes = [" ".join(se["consignes"]) for se in derniere["sous_etapes"]]
    r = contenu["reglages"]
    attendus = {
        "Adresse Modbus": [f"{r['adresse_modbus']['interrupteurs']} micro-interrupteurs",
                           f"de {r['adresse_modbus']['premiere']} à {r['adresse_modbus']['derniere']}"],
        "Débrayage": [f"{r['debrayage_mm']} mm", "contact « débrayée »"],
        "Engrènement": [f"module {r['engrenement']['module']}",
                        f"{r['engrenement']['dents_pignon']} dents",
                        f"au moins {r['engrenement']['marge_mm']} mm"],
        "Aimants face aux capteurs": [f"{mm(r['capteurs']['ecart_mm'])} mm",
                                      f"{mm(r['capteurs']['portee_mm'])} mm garantis"],
    }
    for reglage, valeurs in attendus.items():
        texte = next(c for c in consignes if c.startswith(reglage))
        for valeur in valeurs:
            assert valeur in texte, (reglage, valeur)
    assert consignes[0].startswith("Adresse Modbus")  # couvercle encore ouvert
    assert "Fermer le couvercle" in consignes[1]
    # Neuve, la porte refuse d’ouvrir : elle apprend sa course d’abord (ticket #53).
    marche = next(c for c in consignes if c.startswith("Engrènement"))
    assert marche.index("aller-retour lent") < marche.index("Ouvrir puis fermer la porte")
    assert "page « Utiliser la porte » du site" in marche
    texte = " ".join(c for e in contenu["etapes"] for se in e["sous_etapes"] for c in se["consignes"])
    assert "{" not in texte and "Réglages au premier essai" not in texte
    assert "Avant le montage" not in texte  # le bloc a quitté la page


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
    for etape, svg in _images(nom, cote):
        if etape.apercu:
            continue  # la première étape : la porte finie, le mur seul
        if etape.titre == FIXATION:
            pose = etape.numero
        au_mur = pose is not None and etape.etape.ensemble == "porte"
        assert (etape.mur is not None) == au_mur, (etape.numero, etape.titre)
        if au_mur:
            assert 'class="mur"' in svg, (nom, cote, etape.numero, etape.titre)
            assert 'class="ouverture"' in svg, (nom, cote, etape.numero)  # en tirets
            assert 'class="etape"' in svg, (nom, cote, etape.numero, etape.titre)
    assert pose is not None


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_l_etape_de_pose_part_du_mur_deja_perce(nom):
    contenu = _notice(nom)
    etape = next(e for e in contenu["etapes"] if e["titre"] == FIXATION)
    texte = " ".join(c for se in etape["sous_etapes"] for c in se["consignes"])
    assert f"{nom} mm" in texte  # la cote de l’ouverture
    assert "ouverture" in texte and "32 mm" in texte  # le retrait du montant
    assert "{" not in texte and "}" not in texte


# --- Une notice de meuble en kit (ticket #20) ----------------------------------


@pytest.mark.parametrize("nom,cote", CAS)
def test_la_notice_commence_par_la_porte_finie_sur_le_mur_perce(nom, cote):
    """La première étape ne pose rien : elle montre la porte finie sur le mur
    percé, puis le mur seul, et dit qu’on assemble d’abord la porte sur
    l’établi avant de la fixer à ce mur."""
    images = _images(nom, cote)
    premiere = [(x, svg) for x, svg in images if x.numero == 1]
    assert [x.apercu for x, _ in premiere] == [FINIE, MUR_SEUL]
    (finie, svg_finie), (mur, svg_mur) = premiere
    modele = _modele(nom, cote)
    assert {p.nom for p in finie.en_valeur} == {p.nom for p in modele.pieces}
    assert finie.mur is not None and mur.mur is not None
    assert 'class="finie"' in svg_finie and 'class="mur"' in svg_finie
    assert 'class="ouverture"' in svg_mur and 'class="vignette"' in svg_mur
    assert "sur l’établi" in svg_mur  # la porte de la vignette, à assembler d’abord
    contenu = _notice(nom, cote)["etapes"]
    fixation = next(e["numero"] for e in contenu if e["titre"] == FIXATION)
    assert fixation > 2
    texte = " ".join(c for se in contenu[0]["sous_etapes"] for c in se["consignes"])
    assert "établi" in texte and "mur" in texte and f"étape {fixation}" in texte
    assert not any(se["pieces"] or se["quincaillerie"] for se in contenu[0]["sous_etapes"])


@pytest.mark.parametrize("nom,cote", CAS)
def test_la_visserie_a_un_emplacement_sur_les_pieces_qu_elle_assemble(nom, cote):
    """Chaque vis, écrou, rivet, rondelle, cheville ou entretoise compté par la
    liste d’achat a un emplacement, sur une pièce qu’il assemble."""
    modele = _modele(nom, cote)
    places = emplacements(modele)
    for regle in REGLES_QUINCAILLERIE:
        if regle.mesure != "u":
            assert regle.designation not in places
            continue
        liste = places[regle.designation]
        assert len(liste) == regle.compte(modele.pieces), regle.designation
        genre(regle.reference)  # un symbole pour la dessiner
        for e in liste:
            assert abs(sum(c * c for c in e.sens) - 1) < 1e-9, e
            boites = [modele.piece(n).forme.BoundBox for n in e.sur]
            assert boites, e
            x, y, z = e.point
            assert any(b.XMin - 5 <= x <= b.XMax + 5 and b.YMin - 5 <= y <= b.YMax + 5
                       and b.ZMin - 5 <= z <= b.ZMax + 5 for b in boites), (regle.designation, e)


@pytest.mark.parametrize("nom,cote", CAS)
def test_chaque_image_dessine_la_visserie_de_la_sous_etape_avec_son_repere_et_son_nombre(nom, cote):
    """Chaque vis, écrou, rivet ou rondelle de la sous-étape est dessiné, un
    symbole par article, et son repère dit son nombre (« 4 × VIS-INOX-M3x10 »,
    un repère de chaque côté si l’article est des deux côtés)."""
    contenu = _notice(nom, cote)
    lignes = _sous_etapes(contenu)
    images = _images(nom, cote)
    assert len(lignes) == len(images)
    dessines = 0
    for ligne, (etape, svg) in zip(lignes, images):
        assert ligne["image"] == nom_image(nom, etape.numero, etape.sous)
        attendu: dict[str, int] = {}
        for q in ligne["quincaillerie"]:
            if q["mesure"] == "u":
                attendu[q["reference"]] = attendu.get(q["reference"], 0) + q["quantite"]
        dessin = {}
        for reference in set(attendu) | set(re.findall(r'class="fixation" data-repere="([^"]+)"', svg)):
            symboles = svg.count(f'class="fixation" data-repere="{reference}"')
            reperes = sum(int(n) for n in re.findall(rf">(\d+) × {re.escape(reference)}<", svg))
            dessin[reference] = symboles
            assert symboles == reperes, (ligne["image"], reference, symboles, reperes)
        assert dessin == attendu, ligne["image"]
        assert len(etape.fixations) == sum(attendu.values())
        dessines += sum(attendu.values())
    assert dessines == sum(len(v) for v in emplacements(_modele(nom, cote)).values())


@pytest.mark.parametrize("nom,cote", CAS)
def test_chaque_image_reprend_tout_ce_qui_est_deja_monte(nom, cote):
    """Après la porte finie, chaque image dessine toutes les pièces déjà
    posées et celles de la sous-étape (l’ensemble en cours, et le reste dans
    une vignette) : elle reprend donc l’image précédente."""
    posees: set[str] = set()
    precedente: set[str] | None = None
    for etape, svg in _images(nom, cote):
        if etape.apercu:
            continue
        posees |= {p.nom for p in etape.nouvelles}
        dessinees = {p.nom for p in etape.deja_posees + etape.en_valeur + etape.autres}
        assert dessinees == posees, (etape.numero, etape.sous, sorted(posees - dessinees))
        if precedente is not None:
            assert precedente <= dessinees, (etape.numero, etape.sous)
        assert ('class="vignette"' in svg) == bool(etape.autres), (etape.numero, etape.sous)
        precedente = dessinees


# --- Le chemin du câble du bus (ticket #21) ------------------------------------


@pytest.mark.parametrize("nom,cote", CAS)
def test_le_cablage_dessine_le_chemin_du_cable_du_bus_et_dit_pourquoi_les_presse_etoupes_sont_dessous(
        nom, cote):
    """Une sous-étape du câblage dessine le chemin du câble du bus (boucle
    sous le presse-étoupe, attaches, mur), et ses consignes disent pourquoi
    les presse-étoupes sont dessous et que le câble ne passe pas devant le
    passage. Aucune autre image ne le dessine."""
    images = _images(nom, cote)
    avec = [(x, svg) for x, svg in images if "vers le contrôleur" in svg]
    assert len(avec) == 1
    posee, svg = avec[0]
    assert posee.titre == "Câbler le boîtier"
    assert posee.mur is not None  # le mur, contre lequel il monte
    assert 'class="cable"' in svg and 'class="chemin"' in svg
    assert svg.count('class="attache"') == len(posee.cable.attaches)
    assert "boucle d’égouttage" in svg and "vers le contrôleur" in svg and ">passage<" in svg
    assert all('class="cable"' not in s for x, s in images if x.cable is None)

    etape = next(e for e in _notice(nom, cote)["etapes"] if e["numero"] == posee.numero)
    consignes = " ".join(etape["sous_etapes"][posee.sous - 1]["consignes"])
    assert "presse-étoupes sont sous la boîte pour que l’eau ne remonte pas" in consignes
    assert "boucle d’égouttage" in consignes and "60 mm" in consignes
    assert "150 mm" in consignes and "jamais devant le passage" in consignes
    assert "{" not in consignes and "}" not in consignes


@pytest.mark.parametrize("nom,cote", CAS)
def test_chaque_piece_et_chaque_fixation_de_chaque_sous_etape_a_sa_cote(nom, cote):
    """Ticket #27 : sur chaque image, chaque pièce posée (ou apportée d’un
    ensemble monté à part) et chaque fixation a une cote qui la place depuis
    un bord ou un repère visible, numérotée sur le dessin et dans le tableau
    sous l’image, et reprise dans la notice JSON."""
    lignes = _sous_etapes(_notice(nom, cote))
    for ligne, (x, svg) in zip(lignes, _images(nom, cote)):
        cotees = {n for c in x.cotes for n in c.pieces}
        cotees |= {n for p in x.poses for n in p.noms}  # sur une carte : ses trous
        for piece in x.nouvelles:
            assert piece.nom in cotees, (x.numero, x.sous, piece.nom)
        points = {tuple(round(v, 2) for v in q) for c in x.cotes for q in c.fixations}
        for _, e in x.fixations:
            assert tuple(round(v, 2) for v in e.point) in points, (x.numero, x.sous, e)
        assert ligne["cotes"] == [c.ligne for c in x.cotes]
        assert ligne["poses"] == [p.ligne for p in x.poses]
        for n, c in enumerate(x.cotes, 1):
            assert re.search(r"\d", c.texte) or "au ras" in c.texte, c.ligne
            assert f'data-numero="{n}"' in svg, (x.numero, x.sous, n)
            assert html.escape(c.objet, quote=False) in svg, c.objet
        if x.cotes:
            assert "Cotes de pose, en mm" in svg


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_les_equerres_sont_dessinees_et_leurs_rivets_viennent_du_modele(nom):
    """Chaque équerre est une pièce du modèle, posée par une sous-étape, avec
    quatre rivets à elle (deux par aile), cotés sur son image."""
    modele = _modele(nom)
    equerres = [p for p in modele.pieces if p.designation == "Équerre"]
    assert len(equerres) == 8
    rivets = [e for f in modele.fixations.values() for e in f if e.sur[0].startswith("Équerre")]
    assert len(rivets) == 4 * len(equerres)
    for piece in equerres:
        b = piece.forme.BoundBox
        a_elle = [e for e in rivets if e.sur[0] == piece.nom]
        assert len(a_elle) == 4, piece.nom
        for e in a_elle:
            x, y, z = e.point
            assert b.XMin - 0.01 <= x <= b.XMax + 0.01 and b.YMin - 0.01 <= y <= b.YMax + 0.01
            assert b.ZMin - 0.01 <= z <= b.ZMax + 0.01
        posee = [x for x in poser(modele) if piece in x.nouvelles]
        assert len(posee) == 1 and any(piece.nom in c.pieces for c in posee[0].cotes)


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_l_aimant_se_cote_comme_sur_la_planche_du_vantail(nom):
    modele = _modele(nom)
    x = next(x for x in poser(modele) if any(p.designation == "Aimant" for p in x.nouvelles))
    ligne = next(c.ligne for c in x.cotes if c.pieces == ("Aimant 1",))
    v = modele.piece("Vantail 1").forme.BoundBox
    a = modele.piece("Aimant 1").forme.BoundBox
    assert f"milieu {mm(v.XMax - (a.XMin + a.XMax) / 2)} mm à gauche du bord droit du vantail" in ligne
    assert f"milieu {mm(v.ZMax - (a.ZMin + a.ZMax) / 2)} mm sous le haut du vantail" in ligne


# --- L’étape 2 : le U, sa découpe et les patins (ticket #30) ---------------------


@pytest.mark.parametrize("nom,cote", CAS)
def test_l_etape_2_dit_ce_que_sont_le_u_et_les_patins_et_montre_la_decoupe(nom, cote):
    """La première sous-étape dit à quoi sert le U, où, comment et pourquoi y
    découper la lumière, et la cote sur l’image ; la seconde dit ce que sont
    les patins et les visse, sans colle."""
    modele = _modele(nom, cote)
    etape = _notice(nom, cote)["etapes"][1]
    (x, svg), (y, _) = [(x, svg) for x, svg in _images(nom, cote) if x.numero == 2]
    u, patins = [" ".join(se["consignes"]) for se in etape["sous_etapes"]]
    for mot in ("guide et porte le haut du vantail", "lumière", "scie à métaux", "Ø 5", "ébavurer",
                "pignon", "crémaillère"):
        assert mot in u, mot
    for mot in ("bandes de plastique", "glisse", "Ø 4", "Aucune colle"):
        assert mot in patins, mot
    l, b = modele.lumiere_u, modele.piece("U du haut 1").forme.BoundBox
    cotes = " ".join(c.ligne for c in x.cotes)
    for valeur in (l.largeur, l.profondeur, l.hauteur, l.x0 - b.XMin, b.XMax - l.x1):
        assert f"{mm(valeur)} mm" in cotes, valeur
    loupe = svg.split('<g class="loupe">')[1].split('class="tableau-cotes"')[0]
    assert loupe.count('class="cote"') == 2  # sa largeur et sa profondeur, sa hauteur
    assert {r for r, _ in y.fixations} == {"VIS-TOLE-3,5x13"}
    assert not [q for q in etape["sous_etapes"][1]["quincaillerie"] if q["mesure"] == "m"]
    outils = {l.reference for l in chiffrer(modele.pieces, table_versionnee()).lignes}
    assert {"SCIE-METAUX", "PERCEUSE-VISSEUSE", "FORETS-HSS", "LIME-EBAVUREUR", "TOURNEVIS"} <= outils


# --- L’étape 4 : le montant posé et riveté d’un seul geste (ticket #28) ---------

GUIDAGE = "Assembler le guidage sur le montant côté fermeture"


@pytest.mark.parametrize("nom,cote", CAS)
def test_le_montant_cote_fermeture_se_pose_et_se_rivette_sur_la_meme_image(nom, cote):
    """La première sous-étape du guidage pose le montant contre le U et le
    rivette avec l’équerre du U ; elle dit de couper les équerres (nombre,
    longueur, aile de 20 mm) et compte leur cornière."""
    posees = [(x, svg) for x, svg in _images(nom, cote) if x.titre == GUIDAGE]
    premiere, _ = posees[0]
    assert {p.nom for p in premiere.nouvelles} == {"Montant 1", "Équerre du U 1"}
    assert [r for r, _ in premiere.fixations] == ["RIVET-ALU-4,8x10"] * 4
    assert all(x.fixations for x, _ in posees)  # aucune ne fait que présenter
    etape = next(e for e in _notice(nom, cote)["etapes"] if e["titre"] == GUIDAGE)
    ligne = etape["sous_etapes"][0]
    consignes = " ".join(ligne["consignes"])
    assert "Couper trois équerres de 30 mm" in consignes and "aile de 20 mm" in consignes
    assert "contre le bout du U" in consignes and "rivets" in consignes
    corniere, = [q for q in ligne["quincaillerie"] if q["mesure"] == "m"]
    assert (corniere["reference"], corniere["quantite"]) == ("ALU-CORNIERE-30x30x3", 0.09)


@pytest.mark.parametrize("nom,cote", CAS)
def test_les_cotes_du_guidage_ne_designent_aucun_trou_de_fixation_au_mur(nom, cote):
    """Le montant se cote en haut, où il touche le U, pas à mi-hauteur sur un
    trou de fixation au mur, et sur le dessin ; la loupe reste serrée sur
    l’équerre et ses quatre rivets."""
    modele = _modele(nom, cote)
    posees = [(x, svg) for x, svg in _images(nom, cote) if x.titre == GUIDAGE]
    for x, _ in posees:
        for c in x.cotes:
            points = [q for t in c.traits for q in t] + ([c.ancre] if c.ancre else [])
            for px, _, pz in points:
                for trou in modele.trous_fixation:
                    assert max(abs(px - trou.x_mm), abs(pz - trou.z_mm)) > 10, (c.ligne, trou)
    premiere, svg = posees[0]
    montant = next(c for c in premiere.cotes if c.pieces == ("Montant 1",))
    assert montant.texte == "bord avant 20 mm devant le bord avant du U ; haut au ras du haut du U"
    u = modele.piece("U du haut 1").forme.BoundBox
    assert montant.traits
    for trait in montant.traits:
        for _, _, z in trait:
            assert u.ZMin - 0.01 <= z <= u.ZMax + 0.01
    dessin, loupe = svg.split('class="tableau-cotes"')[0].split('<g class="loupe">')
    assert loupe.count('class="fixation" data-repere="RIVET-ALU-4,8x10"') == 4
    for n, c in enumerate(premiere.cotes, 1):
        if c.pieces or c.fixations:
            ou = dessin if c is montant else loupe
            assert f'class="cote" data-numero="{n}"' in ou, c.ligne
    # Le coin grossi : 21 px de rayon au grossissement le plus fort ; plus
    # large, il prendrait le trou de fixation du haut du montant.
    petit = float(re.search(r'<circle cx="[\d.]+" cy="[\d.]+" r="([\d.]+)" fill="none"', loupe)[1])
    assert petit <= 25


# --- L’étape 7 : les capteurs en gros plan et leur rallonge (ticket #29) --------

CAPTEURS = "Poser les capteurs"


@pytest.mark.parametrize("nom,cote", CAS)
def test_chaque_capteur_se_pose_en_gros_plan_avec_sa_patte_et_sa_visserie(nom, cote):
    """Les sous-étapes 7.1 et 7.2 montrent chacune un capteur et sa patte en
    gros plan, des deux côtés, avec leurs trous et leur visserie, et disent où
    percer et comment fixer."""
    etapes = _notice(nom, cote)["etapes"]
    etape = next(e for e in etapes if e["titre"] == CAPTEURS)
    assert etape["numero"] == 7
    posees = [(x, svg) for x, svg in _images(nom, cote) if x.titre == CAPTEURS]
    for (x, svg), ligne, lieu in zip(posees, etape["sous_etapes"], ("fermée", "ouverte")):
        assert {p.nom for p in x.nouvelles} == {f"Patte du capteur {lieu} 1", f"Capteur reed {lieu} 1"}
        porte, cote_protege, cote_vantail = svg.split('class="tableau-cotes"')[0].split('class="gros-plan"')
        # La patte se cote depuis le U : sur la porte, pas dans un gros plan.
        patte = next(n for n, c in enumerate(x.cotes, 1) if c.pieces == (f"Patte du capteur {lieu} 1",))
        assert f'data-numero="{patte}"' in porte
        assert "Vu du côté protégé" in cote_protege and "Vu du côté du vantail" in cote_vantail
        # Les têtes du côté protégé, rondelles et écrous du côté du vantail.
        for reference, panneau in (("RIVET-ALU-4,8x10", cote_protege), ("VIS-INOX-M3x10", cote_protege),
                                   ("RONDELLE-INOX-M3", cote_vantail), ("ECROU-FREIN-M3", cote_vantail)):
            assert panneau.count(f'class="fixation" data-repere="{reference}"') == 2, reference
            assert f">2 × {reference}<" in panneau
        texte = " ".join(ligne["cotes"])
        assert "2 × VIS-INOX-M3x10 : dans la patte" in texte
        assert "2 × RIVET-ALU-4,8x10 : dans la patte" in texte and "et le U" in texte
    consignes = " ".join(etape["sous_etapes"][0]["consignes"])
    for mot in ("Ø 3,5", "Ø 4,9", "bride", "rondelle", "écrou frein", "rivet", "en face de l’aimant"):
        assert mot in consignes, mot


@pytest.mark.parametrize("nom,cote", CAS)
def test_les_fils_des_capteurs_se_raccordent_a_une_rallonge_jusqu_au_boitier(nom, cote):
    """Les fils de 300 mm n’atteignent pas la boîte : l’étape 7 les raccorde à
    la rallonge, le câblage du boîtier la mène à son presse-étoupe."""
    etapes = _notice(nom, cote)["etapes"]
    raccord = next(e for e in etapes if e["titre"] == CAPTEURS)["sous_etapes"][2]
    assert {"CABLE-4x0,22", "RACCORD-ETANCHE-0,25"} <= {q["reference"] for q in raccord["quincaillerie"]}
    assert "300 mm" in " ".join(raccord["consignes"])
    cablage = next(e for e in etapes if e["titre"] == "Câbler le boîtier")["sous_etapes"][0]
    assert "la rallonge des capteurs" in " ".join(cablage["consignes"])
    par_image = {nom_image(nom, x.numero, x.sous): svg for x, svg in _images(nom, cote)}
    for ligne in (raccord, cablage):
        assert "raccords des fils des capteurs" in par_image[ligne["image"]]
    assert "boucle d’égouttage" in par_image[cablage["image"]]
    assert "boucle d’égouttage" not in par_image[raccord["image"]]  # la boîte n’est pas là


# --- Voir où l’on se trouve (ticket #31) ----------------------------------------

TRAITS_DU_DESSIN = {"posee", "mur", "etape", "ouverture", "finie"}  # ni renvois ni cotes


def _segments_du_dessin(svg):
    """Les segments des pièces, du mur et de l’ouverture, en pixels."""
    for classe, d in re.findall(r'<path class="(\w+)"[^>]* d="([^"]*)"', svg):
        if classe not in TRAITS_DU_DESSIN:
            continue
        for trait in d.split("M")[1:]:
            points = [tuple(map(float, p.split())) for p in trait.split(" L")]
            yield from zip(points, points[1:])


def _boites_des_textes(svg):
    """(texte, x0, y0, x1, y1) de chaque texte, hors numéros cerclés des cotes."""
    for attributs, texte in re.findall(r"<text ([^>]*)>([^<]+)</text>", svg):
        if texte.isdigit():
            continue
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', attributs))
        taille = float(a.get("font-size", 12))
        largeur = largeur_texte(html.unescape(texte), taille)
        x = float(a["x"]) - {"start": 0, "middle": 0.5, "end": 1}[a.get("text-anchor", "start")] * largeur
        y = float(a["y"])
        yield texte, x, y - 0.72 * taille, x + largeur, y + 0.2 * taille


def _passe_dans(segment, boite):
    """Le segment passe-t-il dans la boîte (Liang-Barsky) ?"""
    (ax, ay), (bx, by) = segment
    _, x0, y0, x1, y1 = boite
    t0, t1 = 0.0, 1.0
    for p, q in ((ax - bx, ax - x0), (bx - ax, x1 - ax), (ay - by, ay - y0), (by - ay, y1 - ay)):
        if p == 0:
            if q < 0:
                return False
        elif p < 0:
            t0 = max(t0, q / p)
        else:
            t1 = min(t1, q / p)
    return t0 <= t1


def _refuser_les_textes_sur_un_trait(textes, svg):
    assert textes
    segments = list(_segments_du_dessin(svg))
    assert segments
    for boite in textes:
        for segment in segments:
            assert not _passe_dans(segment, boite), (boite, segment)


def _image_de(nom, cote, titre, sous):
    return next((x, svg) for x, svg in _images(nom, cote) if x.titre == titre and x.sous == sous)


def _etendue(svg):
    xs, ys = zip(*(p for s in _segments_du_dessin(svg) for p in s))
    return max(xs) - min(xs), max(ys) - min(ys)


@pytest.mark.parametrize("nom,cote", CAS)
@pytest.mark.parametrize("sous,lieu", [(1, "fermée"), (2, "ouverte")])
def test_chaque_capteur_se_situe_d_abord_sur_la_porte_entiere_en_grand(nom, cote, sous, lieu):
    """7.1 et 7.2 montrent la porte entière du même point de vue et aussi
    grande que la 7.3, l’emplacement du capteur cerclé et nommé, puis les deux
    gros plans."""
    x, svg = _image_de(nom, cote, CAPTEURS, sous)
    troisieme, svg3 = _image_de(nom, cote, CAPTEURS, 3)
    assert x.vue == troisieme.vue
    porte, *panneaux = svg.split('<g class="gros-plan">')
    assert len(panneaux) == 2
    assert _etendue(porte) == pytest.approx(_etendue(svg3.split('<g class="loupe">')[0]), rel=0.05)
    assert porte.count('class="emplacement"') == 1
    assert f">capteur « {lieu} »</text>" in porte


@pytest.mark.parametrize("nom,cote", CAS)
@pytest.mark.parametrize("titre,sous", [(CAPTEURS, 1), (CAPTEURS, 2), (CAPTEURS, 3),
                                        ("Câbler le boîtier", 1), ("Câbler le boîtier", 3)])
def test_aucun_texte_ne_recouvre_un_trait_du_dessin(nom, cote, titre, sous):
    _, svg = _image_de(nom, cote, titre, sous)
    dessin = re.split(r'<g class="(?:gros-plan|loupe|vignette|tableau-cotes)"', svg)[0]
    etiquettes = re.search(r'<g class="etiquettes".*?</g>', svg, re.S)[0]
    _refuser_les_textes_sur_un_trait(
        list(_boites_des_textes(dessin)) + list(_boites_des_textes(etiquettes)), dessin)


@pytest.mark.parametrize("nom,cote", CAS)
def test_la_loupe_des_raccords_montre_les_fils_et_la_rallonge_qu_ils_relient(nom, cote):
    """7.3 dit ce qu’est un raccord étanche ; sa loupe dessine les deux fils de
    chaque capteur, la rallonge et ses quatre conducteurs, et les nomme."""
    _, svg = _image_de(nom, cote, CAPTEURS, 3)
    etape = next(e for e in _notice(nom, cote)["etapes"] if e["titre"] == CAPTEURS)
    consignes = " ".join(etape["sous_etapes"][2]["consignes"])
    assert "raccord étanche est un manchon" in consignes
    for mot in ("soude", "isole", "chauffe"):
        assert mot in consignes, mot
    loupe = svg.split('<g class="loupe">')[1].split('<g class="etiquettes"')[0]
    assert loupe.count('class="fil"') == 4
    assert loupe.count('class="conducteur"') == 4
    assert loupe.count('class="rallonge"') == 1
    assert loupe.count('data-repere="RACCORD-ETANCHE-0,25"') == 4
    for texte in ("fils « fermée »", "fils « ouverte »", "rallonge"):
        assert f">{texte}</text>" in loupe, texte
    _refuser_les_textes_sur_un_trait(list(_boites_des_textes(loupe)), loupe)


@pytest.mark.parametrize("nom,cote", CAS)
def test_un_fil_et_un_conducteur_se_rejoignent_dans_chaque_raccord(nom, cote):
    """Chaque fil part de son capteur et finit à un bout d’un manchon (26 mm) ;
    un conducteur de la rallonge finit à l’autre bout."""
    x, _ = _image_de(nom, cote, CAPTEURS, 3)
    modele = _modele(nom, cote)
    manchons = [e.point for r, e in x.fixations if r.startswith("RACCORD")]
    assert len(manchons) == len(x.cable.fils) == 4
    for (mx, my, mz), fil in zip(manchons, x.cable.fils):
        bout, conducteur = fil.points[-1], fil.conducteur
        assert bout[1:] == pytest.approx((my, mz)) and conducteur[-1][1:] == pytest.approx((my, mz))
        assert (bout[0] + conducteur[-1][0]) / 2 == pytest.approx(mx)
        assert abs(bout[0] - conducteur[-1][0]) == pytest.approx(26)
        assert conducteur[0] == x.cable.bout
        b = modele.piece(fil.capteur).forme.BoundBox
        b.enlarge(0.1)
        assert b.isInside(*fil.points[0])
    assert sorted(f.capteur for f in x.cable.fils) == (
        ["Capteur reed fermée 1"] * 2 + ["Capteur reed ouverte 1"] * 2)


@pytest.mark.parametrize("nom,cote", CAS)
def test_la_cote_du_support_part_du_bord_du_u_et_arrive_au_bord_du_support(nom, cote):
    """9.1 : la ligne de cote arrive au coin visible du support, une ligne
    d’attache suit le bord visible du U d’où elle part et la rejoint ; d’avant en
    arrière, le support bute contre le couvre-joint, qui cache le bord du U."""
    x, svg = _image_de(nom, cote, "Poser le support du boîtier", 1)
    modele = _modele(nom, cote)
    u = modele.piece("U du haut 1").forme.BoundBox
    s = modele.piece("Support du boîtier 1").forme.BoundBox
    c, = x.cotes
    (depart, arrivee), = c.traits
    (bas, coin), (coin_bis, bout) = c.attaches
    assert bout == depart and coin_bis == coin
    assert bas == pytest.approx((coin[0], u.YMin, u.ZMin))  # tout le bord du U
    assert coin[0] in (u.XMin, u.XMax) and coin[1:] == pytest.approx((u.YMin, u.ZMax))
    assert arrivee[0] in (s.XMin, s.XMax) and arrivee[1:] == pytest.approx((s.YMin, s.ZMin))
    assert svg.count('class="attache-cote"') == 2
    assert "contre le bord avant du couvre-joint" in c.texte
    assert "bord côté mur du U" not in c.texte


# --- L’étape 14 : poser et câbler l’électronique (ticket #32) --------------------

ELECTRONIQUE = "Monter l’électronique et le contact « débrayée »"


@pytest.mark.parametrize("nom,cote", CAS)
def test_chaque_composant_des_cartes_se_pose_dans_les_trous_que_dit_la_notice(nom, cote):
    """Chaque composant d’une carte est posé sur un plan de cette carte, et le
    tableau sous le plan dit ses trous."""
    poses = {}
    for x, svg in _images(nom, cote):
        for p in x.poses:
            assert html.escape(p.objet, quote=False) in svg
            poses.update({n: p.texte for n in p.noms})
    for plaque in PLAQUES:
        for c in plaque.composants:
            assert c.nom in poses
            for _, point in c.broches:
                if len(c.broches) <= 2 and point.trou:
                    assert point.trou in poses[c.nom], (c.nom, point.trou)


@pytest.mark.parametrize("nom,cote", CAS)
def test_les_liaisons_de_toute_la_notice_refont_les_reseaux_du_schema(nom, cote):
    groupes: list[set] = []
    for x in poser(_modele(nom, cote)):
        for l in x.liaisons:
            broches = {(b.reference, b.numero) for b in l.broches}
            touches = [g for g in groupes if g & broches]
            groupes = [g for g in groupes if not g & broches] + [broches.union(*touches)]
    schema = [{(b["reference"], b["numero"]) for b in liste}
              for liste in lire_modules()["reseaux"].values()]
    assert sorted(map(sorted, groupes)) == sorted(map(sorted, schema))


def test_les_numeros_des_fils_du_plan_sont_ceux_du_tableau():
    lignes = _sous_etapes(_notice("350 × 450"))
    plans = 0
    for ligne, (x, svg) in zip(lignes, _images("350 × 450")):
        assert ligne["liaisons"] == [l.texte for l in x.liaisons]
        if x.sous_etape.plan and any(l.points for l in x.liaisons):
            plans += 1
            assert re.findall(r'class="etape fil" data-numero="(\d+)"', svg) == [
                str(n) for n in range(1, len(x.liaisons) + 1)]
    assert plans == 5  # quatre câblages de la carte principale, la carte de la réserve


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_la_reserve_se_charge_avant_le_montage_et_se_branche_en_dernier(nom):
    """Poser, câbler, vérifier, charger, visser ; la réserve chargée ne touche
    la carte qu’au câblage du boîtier, 12 V coupé."""
    etapes = _notice(nom)["etapes"]
    etape = next(e for e in etapes if e["titre"] == ELECTRONIQUE)
    textes = [" ".join(se["consignes"]) for se in etape["sous_etapes"]]
    ordre = [next(i for i, t in enumerate(textes) if mot in t) for mot in
             ("Percer ses quatre trous", "Souder les borniers", "Relier au dos", "courts-circuits",
              "cellules 2 à 6", "Visser quatre entretoises", "Couper la lame du contact « débrayée »")]
    assert ordre == sorted(set(ordre))
    cablage = next(e for e in etapes if e["titre"] == "Câbler le boîtier")
    branche = {(e["numero"], se["numero"]) for e in etapes for se in e["sous_etapes"]
               for l in se["liaisons"] if "J3, borne" in l}
    assert branche == {(cablage["numero"], 2)}
    assert f"{cablage['numero']}.2" in " ".join(textes)
    assert "12 V est coupé" in cablage["sous_etapes"][1]["consignes"][0]


COUVERCLE = "Équiper le couvercle"


def _etape_couvercle(nom, cote="droite"):
    return next(e for e in _notice(nom, cote)["etapes"] if e["titre"] == COUVERCLE)


@pytest.mark.parametrize("cote", ["droite", "gauche"])
@pytest.mark.parametrize("nom", PREREGLAGES)
def test_le_debrayage_se_monte_en_gros_plan_piece_par_piece(nom, cote):
    """Ticket #33 : où va chaque pièce, où s’accroche le ressort, dans quel
    sens on actionne le levier."""
    etape = _etape_couvercle(nom, cote)
    images = {}
    for numero, sous in enumerate(etape["sous_etapes"], 1):
        _, svg = _image_de(nom, cote, COUVERCLE, numero)
        if 'class="gros-plan"' in svg:
            images[numero] = svg
    assert list(images) == [3, 4, 5, 6]
    for mots, svg in zip((("la patte du ressort", "l’écrou du presse-étoupe", "le chapeau du presse-étoupe"),
                          ("la manivelle", "le moyeu de la manivelle", "l’axe du levier", "la bague d’arrêt"),
                          ("le levier", "le moyeu du levier"),
                          ("ressort", "trou de la patte", "trou du levier", "lever", "Au repos", "Levier levé")),
                         images.values()):
        panneaux = "".join(svg.split('class="tableau-cotes"')[0].split('<g class="gros-plan">')[1:])
        for mot in mots:
            assert mot in panneaux, mot
    assert [svg.count('class="geste"') for svg in images.values()] == [0, 0, 0, 1]


@pytest.mark.parametrize("cote", ["droite", "gauche"])
def test_la_fleche_du_levier_monte_du_cote_du_rangement(cote):
    _, svg = _image_de("350 × 450", cote, COUVERCLE, 6)
    geste = svg.split('<g class="geste">')[1].split("</g>")[0]
    points = [tuple(map(float, p.split())) for p in
              re.search(r' d="M([^"]+)"', geste).group(1).split(" L")]
    assert points[-1][1] < points[0][1] - 100  # vers le haut de l’image
    milieu = sum(x for x, _ in points) / len(points)
    ressort = float(re.search(r'<text x="([\d.]+)"[^>]*>trou de la patte<', svg).group(1))
    assert (milieu > ressort) == (cote == "droite")


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_la_notice_dit_comment_les_deux_axes_restent_etanches(nom):
    """Ticket #33 : l’axe du levier par son presse-étoupe, l’arbre par le joint
    à lèvre que presse la mousse du capot."""
    couvercle = " ".join(c for s in _etape_couvercle(nom)["sous_etapes"] for c in s["consignes"])
    assert "presse-étoupe, serré sur l’axe" in couvercle and "boîte étanche" in couvercle
    toutes = " ".join(c for s in _sous_etapes(_notice(nom)) for c in s["consignes"])
    assert "l’eau n’entre pas par le passage de l’arbre" in toutes


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_l_etape_de_la_boite_dit_ce_qui_referme_chaque_trou(nom):
    """Ticket #34 : la boîte reste étanche si chaque perçage reçoit sa pièce."""
    contenu = _notice(nom)
    etape, = [e for e in contenu["etapes"] if e["titre"] == "Préparer la boîte"]
    assert etape["numero"] == 11
    consignes = " ".join(c for s in etape["sous_etapes"] for c in s["consignes"])
    assert "IP56" in consignes
    percages = contenu["avant_le_montage"]["percages_boitier"]
    for p in percages:
        assert f"« {p['nom']} »" in consignes and p["etancheite"] in consignes, p["nom"]


# --- Les corrections des tests humains : 2.2, 6.2, 11.1 et 14.10 (ticket #36) ------


def _sous_etape(nom, cote, numero, sous):
    return _notice(nom, cote)["etapes"][numero - 1]["sous_etapes"][sous - 1]


@pytest.mark.parametrize("nom,cote", CAS)
def test_l_image_des_patins_montre_le_u_ouverture_vers_le_haut(nom, cote):
    """La consigne pose le U à l’envers : l’image dessine le fond du U en bas,
    les patins et les vis en haut, le bord gauche resté à gauche."""
    x = next(x for x in poser(_modele(nom, cote)) if (x.numero, x.sous) == (2, 2))
    assert "ouverture vers le haut" in " ".join(_sous_etape(nom, cote, 2, 2)["consignes"])
    vu = mise_en_scene(x)
    u, = [p.forme.BoundBox for p in vu.deja_posees if p.designation == "U du haut"]
    patins = [p.forme.BoundBox for p in vu.en_valeur]
    assert len(patins) == 2
    for b in patins:
        assert b.ZMax == pytest.approx(u.ZMax, abs=0.01) and b.ZMin > u.Center.z
    for (_, avant), (_, dessine) in zip(x.fixations, vu.fixations):
        assert dessine.point[0] == avant.point[0]
        assert dessine.point[2] == pytest.approx(u.ZMax - 6, abs=0.01)
    assert vu.vue[2] > 0  # vu d’en haut : on voit dans le U
    svg = image(x)
    assert svg != image(replace(x, sous_etape=replace(x.sous_etape, a_l_envers=False)))


@pytest.mark.parametrize("numero,sous,designation", [(2, 2, "Patin"), (6, 2, "couvre-joint"),
                                                     (17, 2, "capot")])
@pytest.mark.parametrize("nom,cote", CAS)
def test_l_espacement_des_fixations_est_celui_des_cotes_de_l_image(nom, cote, numero, sous, designation):
    """Ce que dit la consigne est ce que cote l’image, et la carte de
    l’article n’annonce pas un autre espacement."""
    se = _sous_etape(nom, cote, numero, sous)
    cotes = {m for c in se["cotes"] for m in re.findall(r"tous les ([\d,]+) mm", c)}
    dits = {m for c in se["consignes"] for m in re.findall(r"tous les ([\d,]+) mm", c)}
    assert len(cotes) == 1 and dits == cotes
    articles = [q["designation"] for q in se["quincaillerie"]]
    assert any(designation in a for a in articles)
    assert not any("tous les" in a for a in articles)


@pytest.mark.parametrize("nom,cote", CAS)
def test_les_trous_du_couvercle_sont_cotes_sur_le_couvercle_dessine(nom, cote):
    """11.1 dessine le couvercle à côté de la boîte, percé : chaque trou coté
    est un trou du couvercle dessiné, et rien de la boîte ne le recouvre."""
    modele = _modele(nom, cote)
    x = next(x for x in poser(modele) if (x.numero, x.sous) == (11, 1))
    vu = mise_en_scene(x)
    couvercle, = [p for p in vu.en_valeur if p.designation == "Couvercle"]
    boite, = [p for p in vu.en_valeur if p.designation == "Boîte étanche"]
    b = couvercle.forme.BoundBox
    assert b.XMax < boite.forme.BoundBox.XMin  # à sa gauche
    trous = [p for p in modele.percages_boitier if p.face == "couvercle"]
    assert {p.nom for p in trous} == {"Bouton local", "LED tricolore", "Axe du levier"}
    for trou in trous:
        c, = [c for c in vu.cotes if f"« {trou.nom} »" in c.objet]
        px, py, pz = c.ancre
        assert b.XMin < px < b.XMax and b.ZMin < pz < b.ZMax and py == pytest.approx(b.YMin)
        milieu = FreeCAD.Vector(px, (b.YMin + b.YMax) / 2, pz)
        assert not couvercle.forme.isInside(milieu, 0.01, True), trou.nom  # le trou y est
        for trait in c.traits:
            assert all(b.XMin - 0.01 <= q[0] <= b.XMax + 0.01 for q in trait)
    # Il n’est pas posé pour autant : il l’est à « Équiper le couvercle ».
    assert all(p.designation != "Couvercle" for p in x.nouvelles + x.en_valeur)


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_le_chargeur_dit_a_quoi_sert_son_ecran_et_quels_boutons_presser(nom):
    consignes = _sous_etape(nom, "droite", 14, 10)["consignes"]
    texte = " ".join(consignes)
    for mot in ("limite le courant", "ne servent qu’à le régler", "U/I", "la molette", "2,50 V", "0,50 A",
                "15,70 V", "OPEN ON", "rien sur OUT"):
        assert mot in texte, mot
    # Les gestes avant la première cellule, la sortie automatique après la dernière.
    ordre = [next(i for i, c in enumerate(consignes) if mot in c) for mot in
             ("ne servent qu’à le régler", "2,50 V", "cellules 2 à 6", "15,70 V", "OPEN ON")]
    assert ordre == sorted(ordre)
