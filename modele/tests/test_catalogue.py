"""Le catalogue de quincaillerie (ticket #19) et la vue 3D de chaque pièce de
la liste d’achat."""

import csv
import io
import json

import pytest

from lecture_glb import lire
from parametres import PREREGLAGES
from porte import catalogue
from porte.chiffrage import PIECES, QUINCAILLERIE, REGLES_QUINCAILLERIE, chiffrer, csv_chiffrage
from porte.export import glb
from porte.modele import construire
from porte.prix import table_versionnee


@pytest.fixture(scope="module")
def prix():
    return table_versionnee()


@pytest.fixture(scope="module")
def octets(prix):
    return catalogue.glb(prix)


@pytest.fixture(scope="module")
def document(octets):
    return lire(octets)[0]


@pytest.fixture(scope="module")
def fiches(prix):
    return json.loads(catalogue.json_catalogue(prix))


def _noeuds(document):
    scene = document["scenes"][document["scene"]]
    return [document["nodes"][i] for i in scene["nodes"]]


def _etendue_mm(document, noeud):
    accesseur = document["accessors"][
        document["meshes"][noeud["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
    return [round((accesseur["max"][i] - accesseur["min"][i]) * 1000, 1) for i in range(3)]


REFERENCES = sorted({r.reference for r in REGLES_QUINCAILLERIE})


def test_toute_reference_de_quincaillerie_a_sa_fiche():
    for reference in REFERENCES:
        fiche = catalogue.cotes(reference)
        assert fiche.designation
        assert fiche.matiere
        assert fiche.norme
        assert fiche.cotes and all(nom and valeur for nom, valeur in fiche.cotes)


def test_une_reference_sans_fiche_est_refusee():
    with pytest.raises(catalogue.QuincaillerieSansFiche, match="VIS-9x999"):
        catalogue.cotes("VIS-9x999")


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_chaque_ligne_de_quincaillerie_de_la_liste_a_sa_fiche(nom, fiches, prix):
    lignes = csv.DictReader(io.StringIO(csv_chiffrage(chiffrer(construire(PREREGLAGES[nom]).pieces, prix))),
                            delimiter=";")
    quincaillerie = {l["reference"] for l in lignes if l["categorie"] == QUINCAILLERIE}
    assert quincaillerie
    assert quincaillerie <= {f["reference"] for f in fiches}


def test_une_fiche_donne_cotes_matiere_norme_et_de_quoi_l_acheter_ailleurs(fiches, prix):
    assert [f["reference"] for f in fiches] == REFERENCES
    for f in fiches:
        for cle in ("designation", "matiere", "norme", "recherche"):
            assert f[cle], (f["reference"], cle)
        assert f["cotes"] and all(c["cote"] and c["valeur"] for c in f["cotes"])
        article = prix[f["reference"]]
        assert f["article"] == article.article
        assert f["conditionnement"] == article.unite_achat
        assert f["lien"] == article.lien


def test_les_fiches_citent_les_normes_de_la_visserie(fiches):
    normes = {f["reference"]: f["norme"] for f in fiches}
    assert "DIN 571" in normes["TIRE-FOND-INOX-6x120"]
    assert "ISO 4762" in normes["VIS-INOX-M4x16"]
    assert "DIN 985" in normes["ECROU-FREIN-M4"]
    assert "ISO 7089" in normes["RONDELLE-INOX-M4"]
    assert "ISO 7093" in normes["RONDELLE-INOX-M6"]
    assert "DIN 7504" in normes["VIS-AUTOPERCEUSE-4,2x13"]
    assert "ISO 15977" in normes["RIVET-ALU-4,8x10"]


def test_le_catalogue_3d_a_un_modele_par_fiche_a_ses_cotes(document, fiches):
    noeuds = _noeuds(document)
    assert [n["name"] for n in noeuds] == [f["reference"] for f in fiches]
    for noeud in noeuds:
        cotes = catalogue.cotes(noeud["name"])
        assert noeud["extras"]["reference"] == noeud["name"]
        x, y, z = cotes.encombrement_mm  # FreeCAD : z vers le haut ; glTF : y vers le haut
        assert _etendue_mm(document, noeud) == pytest.approx([x, z, y], abs=0.5), noeud["name"]
        positions = document["accessors"][
            document["meshes"][noeud["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
        assert positions["count"] / 3 > 40, noeud["name"]  # plus qu’une boîte


def test_le_catalogue_est_deterministe(prix, octets, fiches):
    assert catalogue.glb(prix) == octets
    assert json.loads(catalogue.json_catalogue(prix)) == fiches


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_chaque_piece_de_la_liste_se_voit_dans_la_vue_3d(nom, prix):
    """Le site isole une ligne Pièces dans la vue 3D par la désignation, la
    section, le matériau et la longueur de ses nœuds : il en trouve autant que
    la quantité de la ligne."""
    modele = construire(PREREGLAGES[nom])
    document = lire(glb(modele, nom))[0]
    pieces = [n["extras"] for n in document["nodes"] if "mesh" in n]
    lignes = [l for l in csv.DictReader(io.StringIO(csv_chiffrage(chiffrer(modele.pieces, prix))),
                                        delimiter=";")
              if l["categorie"] == PIECES]
    assert lignes
    for l in lignes:
        trouvees = [p for p in pieces
                    if (p["designation"], p["section"], p["materiau"], str(p["longueur_mm"]))
                    == (l["designation"], l["section"], l["materiau"], l["longueur_mm"])]
        assert len(trouvees) == int(l["quantite"]), (l["designation"], l["reference"])
