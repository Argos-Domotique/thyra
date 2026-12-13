from array import array
from dataclasses import replace

import pytest

from lecture_glb import lire
from parametres import PREREGLAGES
from porte import carte
from porte.export import MATERIAUX, TEINTES, glb
from porte.modele import construire


@pytest.fixture(scope="module")
def modele():
    return construire(PREREGLAGES["350 × 450"])


@pytest.fixture(scope="module")
def document(modele):
    return lire(glb(modele, "350 × 450"))[0]


def test_gltf_2_0_avec_un_noeud_par_groupe_et_par_piece(modele, document):
    assert document["asset"]["version"] == "2.0"
    scene = document["scenes"][document["scene"]]
    racines = [document["nodes"][i] for i in scene["nodes"]]
    assert [n["name"] for n in racines] == modele.groupes() == [
        "Cadre", "Guidage", "Vantail", "Capot", "Boîtier", "Motorisation", "Électronique", "Capteurs"]
    for racine in racines:
        enfants = [document["nodes"][i]["name"] for i in racine["children"]]
        assert enfants == [p.nom for p in modele.groupe(racine["name"])]


def test_un_materiau_3d_par_materiau_reel(modele, document):
    noms = [m["name"] for m in document["materials"]]
    assert sorted(noms) == sorted({p.materiau for p in modele.pieces})
    assert set(noms) <= set(MATERIAUX)


def test_un_materiau_sans_rendu_est_refuse(modele):
    piece = replace(modele.pieces[0], materiau="Bois flotté")
    autre = replace(modele, pieces=[piece, *modele.pieces[1:]])
    with pytest.raises(KeyError, match="MATERIAUX"):
        glb(autre, "350 × 450")


def test_en_metres_y_vers_le_haut(modele, document):
    """Le haut du couvercle du boîtier est le point le plus haut, au-dessus du passage."""
    y_max = max(document["accessors"][document["meshes"][n["mesh"]]["primitives"][0]
                                      ["attributes"]["POSITION"]]["max"][1] + n["translation"][1]
                for n in document["nodes"] if "mesh" in n)
    assert y_max == pytest.approx(modele.boite_englobante().ZMax / 1000, abs=0.002)
    assert y_max == pytest.approx(modele.piece("Couvercle 1").forme.BoundBox.ZMax / 1000, abs=0.002)
    assert 0.45 < y_max < 0.70


def test_la_scene_dit_le_prereglage_le_cote_et_les_trous_de_fixation(modele, document):
    extras = document["scenes"][0]["extras"]
    assert extras["prereglage"] == "350 × 450"
    assert extras["passage_mm"] == {"largeur": 350, "hauteur": 450}
    assert extras["cote_rangement"] == "droite"
    assert extras["longueur_cadre_mm"] == 916
    assert extras["course_mm"] == pytest.approx(modele.course) == 392
    assert extras["appui_mur_y_mm"] == 80
    assert extras["trous_fixation"] == [
        {"x_mm": t.x_mm, "z_mm": t.z_mm, "diametre_mm": t.diametre_mm}
        for t in modele.trous_fixation]


def test_chaque_piece_porte_ses_donnees(document):
    vantail = next(n for n in document["nodes"] if n["name"] == "Vantail 1")
    assert vantail["extras"]["designation"] == "Vantail"
    assert vantail["extras"]["section"] == "Tôle aluminium 4 mm, angles R 6"
    assert "Aluminium" in vantail["extras"]["materiau"]


def test_deterministe(modele):
    assert glb(modele, "350 × 450") == glb(construire(PREREGLAGES["350 × 450"]), "350 × 450")


def test_les_pieces_qui_suivent_le_vantail_le_disent(modele, document):
    """L’accueil du site fait glisser, de la course, les nœuds marqués
    `suit_le_vantail` : les pièces mobiles du modèle, et elles seules."""
    marques = {n["name"] for n in document["nodes"]
               if n.get("extras", {}).get("suit_le_vantail")}
    assert marques == set(modele.mobiles) == {"Vantail 1", "Crémaillère 1", "Boudin EPDM 1", "Aimant 1"}


def test_les_modules_ont_les_couleurs_de_leurs_elements(modele, document):
    """Un seul nœud, un seul mesh et une seule primitive par module (la page
    « Monter la porte » montre un mesh par pièce) : ses éléments se
    distinguent par la couleur de leurs sommets."""
    binaire = lire(glb(modele, "350 × 450"))[1]
    vues = {}
    for piece in modele.pieces:
        noeud = next(n for n in document["nodes"] if n["name"] == piece.nom)
        primitive, = document["meshes"][noeud["mesh"]]["primitives"]
        assert ("COLOR_0" in primitive["attributes"]) == bool(piece.teintes), piece.nom
        assert bool(piece.teintes) == (piece.materiau in (carte.MODULE, carte.CHARGEUR_MATERIAU)), piece.nom
        if not piece.teintes:
            continue
        assert document["materials"][primitive["material"]]["pbrMetallicRoughness"][
            "baseColorFactor"] == [1.0, 1.0, 1.0, 1.0]
        position, couleur = (document["accessors"][primitive["attributes"][a]] for a in ("POSITION", "COLOR_0"))
        assert position["count"] == couleur["count"]
        vue = document["bufferViews"][couleur["bufferView"]]
        valeurs = array("f", binaire[vue["byteOffset"]:vue["byteOffset"] + vue["byteLength"]])
        couleurs = {tuple(round(v, 3) for v in valeurs[i:i + 3]) for i in range(0, len(valeurs), 3)}
        assert couleurs == {TEINTES[t] for _, t in piece.teintes}, piece.nom
        vues[piece.designation] = couleurs
    assert len(vues) == 8


@pytest.mark.parametrize("cote", ["droite", "gauche"])
def test_les_elements_colores_sont_a_la_place_de_la_piece(cote):
    """Rangée à gauche, la porte est un miroir : les éléments suivent, et les
    modules, eux, ne sont pas retournés."""
    m = construire(replace(PREREGLAGES["350 × 450"], cote_rangement=cote))
    for piece in m.pieces:
        if not piece.teintes:
            continue
        b = piece.locale.BoundBox
        boites = [f.BoundBox for f, _ in piece.teintes]
        for axe in ("X", "Y", "Z"):
            assert min(getattr(x, axe + "Min") for x in boites) == pytest.approx(getattr(b, axe + "Min"), abs=0.01)
            assert max(getattr(x, axe + "Max") for x in boites) == pytest.approx(getattr(b, axe + "Max"), abs=0.01)
    chargeur = m.piece("Chargeur 1")
    ecran, = [f for f, t in chargeur.teintes if t == "écran"]
    molette, = [f for f, t in chargeur.teintes if t == "métal"]
    assert ecran.BoundBox.Center.x < molette.BoundBox.Center.x  # comme sur le vrai
    assert ecran.BoundBox.YMin < chargeur.locale.BoundBox.Center.y  # face au couvercle
