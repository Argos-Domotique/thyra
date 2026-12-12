"""Compare les livrables commités à ceux que la CI vient de régénérer.

    python3 modele/comparer_livrables.py <dossier commité> <dossier régénéré>

Les CSV et les PDF se comparent octet pour octet. Les .glb non : OCC ne découpe
pas une même forme en triangles de la même façon sous macOS (où l’on génère) et
sous Linux (la CI), même à version de FreeCAD égale. Un .glb se compare donc par
ce qu’il dit du modèle : les nœuds et les données de chaque pièce, le nom et
les matériaux de son mesh, la scène et ses étapes, les matériaux, les textures
(octet pour octet), et la boîte englobante de chaque pièce à TOLERANCE_POSITION_M
près. Le nombre de sommets, l’agencement du buffer et le partage des meshes
entre pièces, qui ne dépendent que de la tessellation, sont ignorés.

Pur Python, sans FreeCAD : sort 1 et liste les écarts s’il y en a.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

# La tessellation suit une flèche de 1 mm (porte.export.TOLERANCE_MAILLAGE) ; une
# boîte englobante bouge donc d’au plus 1 mm d’un système à l’autre. En mètres.
TOLERANCE_POSITION_M = 0.002


def _lire(octets: bytes) -> tuple[dict, bytes]:
    magie, version, longueur = struct.unpack_from("<4sII", octets, 0)
    if magie != b"glTF" or version != 2 or longueur != len(octets):
        raise ValueError("en-tête glTF invalide")
    taille, type_ = struct.unpack_from("<I4s", octets, 12)
    if type_ != b"JSON":
        raise ValueError("premier chunk autre que JSON")
    document = json.loads(octets[20:20 + taille].decode("utf-8"))
    binaire = b""
    suite = 20 + taille
    if suite < longueur:
        taille_bin, type_bin = struct.unpack_from("<I4s", octets, suite)
        if type_bin != b"BIN\x00":
            raise ValueError("second chunk autre que BIN")
        binaire = octets[suite + 8:suite + 8 + taille_bin]
    return document, binaire


def _vue(document: dict, binaire: bytes, index: int) -> bytes:
    vue = document["bufferViews"][index]
    debut = vue.get("byteOffset", 0)
    return binaire[debut:debut + vue["byteLength"]]


def _boite(document: dict, mesh: dict) -> list[float]:
    """min puis max des sommets de toutes les primitives d’un mesh."""
    bornes = [document["accessors"][p["attributes"]["POSITION"]] for p in mesh["primitives"]]
    return ([min(a["min"][i] for a in bornes) for i in range(3)]
            + [max(a["max"][i] for a in bornes) for i in range(3)])


def _sans_tessellation(document: dict) -> dict:
    """Le document sans ce qui ne dépend que de la tessellation. L’export
    partage un mesh entre pièces aux sommets identiques à l’octet près : ce
    partage change avec la triangulation, donc chaque nœud porte la description
    de son mesh (nom, matériaux, attributs) plutôt que son indice."""
    reste = {k: v for k, v in document.items()
             if k not in ("accessors", "bufferViews", "buffers", "images", "meshes", "nodes")}
    reste["images"] = [{k: v for k, v in i.items() if k != "bufferView"}
                       for i in document.get("images", [])]
    noeuds = []
    for noeud in document.get("nodes", []):
        noeud = dict(noeud)
        if "mesh" in noeud:
            mesh = document["meshes"][noeud.pop("mesh")]
            noeud["mesh"] = {"name": mesh.get("name"), "primitives": [
                {"material": p.get("material"), "mode": p.get("mode", 4),
                 "attributs": sorted(p["attributes"])} for p in mesh["primitives"]]}
        noeuds.append(noeud)
    reste["nodes"] = noeuds
    return reste


def comparer_glb(commite: bytes, regenere: bytes) -> list[str]:
    """Les écarts de modèle entre deux .glb ; vide s’ils disent la même chose."""
    doc_a, bin_a = _lire(commite)
    doc_b, bin_b = _lire(regenere)
    ecarts = []

    sans_a, sans_b = _sans_tessellation(doc_a), _sans_tessellation(doc_b)
    for cle in sorted(set(sans_a) | set(sans_b)):
        if sans_a.get(cle) != sans_b.get(cle):
            ecarts.append(f"{cle} : différent")
    if ecarts:
        return ecarts

    for i, image in enumerate(doc_a.get("images", [])):
        if _vue(doc_a, bin_a, image["bufferView"]) != _vue(doc_b, bin_b, doc_b["images"][i]["bufferView"]):
            ecarts.append(f"texture « {image.get('name', i)} » : contenu différent")

    for noeud_a, noeud_b in zip(doc_a.get("nodes", []), doc_b.get("nodes", [])):
        if "mesh" not in noeud_a:
            continue
        a = _boite(doc_a, doc_a["meshes"][noeud_a["mesh"]])
        b = _boite(doc_b, doc_b["meshes"][noeud_b["mesh"]])
        ecart = max(abs(x - y) for x, y in zip(a, b))
        if ecart > TOLERANCE_POSITION_M:
            ecarts.append(f"pièce « {noeud_a.get('name')} » : boîte englobante "
                          f"décalée de {ecart * 1000:.1f} mm")
    return ecarts


def comparer_dossiers(commites: Path, regeneres: Path) -> list[str]:
    noms_a = {f.name for f in commites.iterdir() if f.is_file()}
    noms_b = {f.name for f in regeneres.iterdir() if f.is_file()}
    ecarts = [f"{n} : absent des livrables régénérés" for n in sorted(noms_a - noms_b)]
    ecarts += [f"{n} : absent des livrables commités" for n in sorted(noms_b - noms_a)]
    for nom in sorted(noms_a & noms_b):
        a, b = (commites / nom).read_bytes(), (regeneres / nom).read_bytes()
        if a == b:
            continue
        if nom.endswith(".glb"):
            ecarts += [f"{nom} : {e}" for e in comparer_glb(a, b)]
        else:
            ecarts.append(f"{nom} : contenu différent")
    return ecarts


def main(arguments: list[str]) -> int:
    if len(arguments) != 2:
        sys.stderr.write(__doc__)
        return 2
    ecarts = comparer_dossiers(Path(arguments[0]), Path(arguments[1]))
    for ecart in ecarts:
        print(ecart)
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
