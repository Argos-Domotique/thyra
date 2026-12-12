import json
import struct

import pytest

from comparer_livrables import TOLERANCE_POSITION_M, comparer_dossiers, comparer_glb


def _glb(document: dict, binaire: bytes) -> bytes:
    contenu = json.dumps(document).encode("utf-8")
    contenu += b" " * (-len(contenu) % 4)
    binaire += b"\0" * (-len(binaire) % 4)
    chunks = (struct.pack("<I4s", len(contenu), b"JSON") + contenu
              + struct.pack("<I4s", len(binaire), b"BIN\x00") + binaire)
    return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks


def _document(triangles: int = 12, decalage: float = 0.0, extras=None,
              image: bytes = b"\x89PNG-maille") -> tuple[dict, bytes]:
    """Un .glb d’une seule pièce : la tessellation (nombre de sommets, octets du
    buffer) varie avec `triangles`, la boîte englobante avec `decalage`."""
    sommets = triangles * 3
    positions = b"\1" * (sommets * 12)
    normales = b"\2" * (sommets * 12)
    binaire = positions + normales + image
    document = {
        "asset": {"version": "2.0", "generator": "thyra/modele"},
        "scene": 0,
        "scenes": [{"name": "Thyra", "nodes": [0]}],
        "nodes": [{"name": "Montant", "mesh": 0,
                   "extras": extras or {"designation": "Montant", "longueur_mm": 580}}],
        "meshes": [{"name": "Montant", "primitives": [
            {"attributes": {"POSITION": 0, "NORMAL": 1}, "material": 0}]}],
        "materials": [{"name": "Aluminium", "pbrMetallicRoughness": {"baseColorFactor": [0.5, 0.5, 0.5, 1]}}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": sommets, "type": "VEC3",
             "min": [0.0 + decalage, 0.0, -0.08], "max": [0.08, 0.58, 0.0]},
            {"bufferView": 1, "componentType": 5126, "count": sommets, "type": "VEC3",
             "min": [-1.0, -triangles / 100, -1.0], "max": [1.0, 1.0, 1.0]},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(positions)},
            {"buffer": 0, "byteOffset": len(positions), "byteLength": len(normales)},
            {"buffer": 0, "byteOffset": len(positions) + len(normales), "byteLength": len(image)},
        ],
        "buffers": [{"byteLength": len(binaire) + (-len(binaire) % 4)}],
        "images": [{"name": "Maille", "mimeType": "image/png", "bufferView": 2}],
    }
    return document, binaire


def _ecarts(a: dict, b: dict) -> list[str]:
    return comparer_glb(_glb(*a), _glb(*b))


def test_une_autre_tessellation_de_la_meme_piece_est_equivalente():
    assert _ecarts(_document(triangles=12), _document(triangles=14, decalage=0.0004)) == []


def test_une_boite_englobante_qui_bouge_au_dela_de_la_tolerance_est_un_ecart():
    ecarts = _ecarts(_document(), _document(decalage=TOLERANCE_POSITION_M * 2))
    assert ecarts and "boîte englobante" in ecarts[0]


def test_une_donnee_de_piece_differente_est_un_ecart():
    ecarts = _ecarts(_document(), _document(extras={"designation": "Montant", "longueur_mm": 600}))
    assert ecarts and "nodes" in ecarts[0]


def test_une_texture_differente_est_un_ecart():
    ecarts = _ecarts(_document(), _document(image=b"\x89PNG-autre!"))
    assert ecarts and "Maille" in ecarts[0]


def test_un_fichier_qui_n_est_pas_un_glb_se_compare_octet_pour_octet(tmp_path):
    commites, regeneres = tmp_path / "commites", tmp_path / "regeneres"
    for dossier in (commites, regeneres):
        dossier.mkdir()
        (dossier / "porte-350x450.glb").write_bytes(_glb(*_document()))
    (commites / "porte-350x450.glb").write_bytes(_glb(*_document(triangles=20)))
    (commites / "liste.csv").write_text("groupe;nom\nCadre;Montant\n", "utf-8")
    (regeneres / "liste.csv").write_text("groupe;nom\nCadre;Montant\n", "utf-8")
    assert comparer_dossiers(commites, regeneres) == []

    (regeneres / "liste.csv").write_text("groupe;nom\nCadre;Traverse\n", "utf-8")
    assert comparer_dossiers(commites, regeneres) == ["liste.csv : contenu différent"]


@pytest.mark.parametrize("manque", ["commites", "regeneres"])
def test_un_fichier_present_d_un_seul_cote_est_un_ecart(tmp_path, manque):
    commites, regeneres = tmp_path / "commites", tmp_path / "regeneres"
    commites.mkdir()
    regeneres.mkdir()
    (tmp_path / ("regeneres" if manque == "commites" else "commites") / "ensemble.pdf").write_bytes(b"%PDF")
    assert len(comparer_dossiers(commites, regeneres)) == 1


def test_deux_pieces_qui_partagent_ou_non_un_mesh_sont_equivalentes():
    """L’export partage un mesh entre pièces aux sommets identiques à l’octet
    près : selon la triangulation, deux montants partagent un mesh ou en ont un
    chacun."""
    partage, binaire = _document()
    partage["nodes"].append({**partage["nodes"][0], "name": "Montant 2"})
    partage["scenes"][0]["nodes"] = [0, 1]
    separe = json.loads(json.dumps(partage))
    separe["meshes"].append(json.loads(json.dumps(separe["meshes"][0])))
    separe["nodes"][1]["mesh"] = 1
    assert comparer_glb(_glb(partage, binaire), _glb(separe, binaire)) == []

    separe["meshes"][1]["primitives"][0]["material"] = 1
    separe["materials"].append({"name": "PEHD"})
    partage["materials"].append({"name": "PEHD"})
    ecarts = comparer_glb(_glb(partage, binaire), _glb(separe, binaire))
    assert ecarts and "nodes" in ecarts[0]
