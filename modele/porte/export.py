"""La vue 3D de la porte en glTF 2.0 binaire (.glb) : un nœud par groupe, un
nœud enfant par pièce, un matériau 3D par matériau réel.

Copié d’alektor (plans/alektor/export.py) et réduit : ni texture, ni étapes.
La sortie est déterministe (coordonnées arrondies au dixième de millimètre,
normales au millième, ordre fixe) ; la CI régénère et compare avec les
livrables commités (comparer_livrables.py).
"""

from __future__ import annotations

import json
import math
import struct
from array import array
from dataclasses import dataclass

from porte import carte
from porte.boitier import (
    ABS,
    ACIER,
    EPOXY,
    INOX,
    MOUSSE,
    NBR,
    PBT,
    POLYAMIDE,
    POLYCARBONATE,
    TECHNOPOLYMERE,
)
from porte.modele import ALU_PROFILE, ALU_TOLE, EPDM, MONTANT_Y, PEHD, POM, Modele
from porte.piece import Piece

# Écart de corde de la triangulation (mm) : assez fin pour le boudin et les
# trous de fixation.
TOLERANCE_MAILLAGE = 0.2
DECIMALES = 4  # en mètres : au dixième de millimètre, pour les dents de la crémaillère


@dataclass(frozen=True)
class Rendu:
    """L’aspect d’un matériau réel : couleur (RVB linéaire) et brillance."""
    couleur: tuple[float, float, float]
    metal: float
    rugosite: float


# Un rendu par matériau du modèle, sans couleur par défaut : un nouveau
# matériau doit être ajouté ici (l’export le refuse sinon).
MATERIAUX = {
    ALU_PROFILE: Rendu((0.80, 0.81, 0.83), 0.9, 0.35),
    ALU_TOLE: Rendu((0.72, 0.74, 0.77), 0.9, 0.30),
    PEHD: Rendu((0.09, 0.09, 0.10), 0.0, 0.50),
    POM: Rendu((0.95, 0.95, 0.93), 0.0, 0.40),
    EPDM: Rendu((0.03, 0.03, 0.03), 0.0, 0.90),
    TECHNOPOLYMERE: Rendu((0.55, 0.57, 0.58), 0.0, 0.60),
    ACIER: Rendu((0.45, 0.46, 0.48), 0.8, 0.40),
    INOX: Rendu((0.70, 0.70, 0.72), 0.9, 0.25),
    MOUSSE: Rendu((0.04, 0.04, 0.04), 0.0, 0.95),
    NBR: Rendu((0.05, 0.05, 0.05), 0.0, 0.80),
    EPOXY: Rendu((0.10, 0.35, 0.15), 0.0, 0.50),
    carte.MODULE: Rendu((1.0, 1.0, 1.0), 0.0, 0.50),  # la couleur vient de ses éléments (TEINTES)
    carte.PLASTIQUE: Rendu((0.10, 0.45, 0.60), 0.0, 0.55),
    carte.COMPOSANT: Rendu((0.60, 0.42, 0.22), 0.0, 0.50),
    carte.CONDENSATEUR: Rendu((0.12, 0.10, 0.30), 0.2, 0.40),
    carte.CHARGEUR_MATERIAU: Rendu((1.0, 1.0, 1.0), 0.0, 0.50),  # de même
    ABS: Rendu((0.08, 0.08, 0.09), 0.0, 0.50),
    POLYCARBONATE: Rendu((0.90, 0.30, 0.20), 0.0, 0.20),
    PBT: Rendu((0.10, 0.10, 0.11), 0.0, 0.60),
    POLYAMIDE: Rendu((0.12, 0.12, 0.13), 0.0, 0.60),
}

# La couleur (RVB linéaire) de chaque élément visible d’une pièce (Piece.teintes) :
# elle multiplie celle du matériau, blanc, et voyage dans les sommets (COLOR_0).
# Une seule primitive par pièce : le site cherche un mesh par pièce.
TEINTES = {
    "circuit bleu": (0.01, 0.07, 0.28),
    "circuit noir": (0.015, 0.015, 0.02),
    "circuit vert": (0.01, 0.14, 0.04),
    "puce": (0.07, 0.07, 0.08),
    "barrette": (0.03, 0.03, 0.03),
    "métal": (0.32, 0.32, 0.34),
    "pile": (0.45, 0.42, 0.34),
    "bornier vert": (0.05, 0.38, 0.12),
    "connecteur blanc": (0.85, 0.84, 0.78),
    "céramique": (0.40, 0.26, 0.14),
    "gaine": (0.12, 0.10, 0.30),
    "gris": (0.20, 0.20, 0.21),
    "écran": (0.03, 0.06, 0.75),
    "bouton bleu": (0.02, 0.28, 0.75),
    "voyant rouge": (0.75, 0.03, 0.03),
    "voyant vert": (0.05, 0.65, 0.10),
}


def _materiau(nom: str) -> dict:
    if nom not in MATERIAUX:
        raise KeyError(f"matériau sans rendu dans la vue 3D : {nom!r} ; l’ajouter à export.MATERIAUX")
    rendu = MATERIAUX[nom]
    return {"name": nom, "pbrMetallicRoughness": {
        "baseColorFactor": [*rendu.couleur, 1.0],
        "metallicFactor": rendu.metal,
        "roughnessFactor": rendu.rugosite,
    }}


def _sommet(v, decimales: int = DECIMALES) -> tuple[float, float, float]:
    """FreeCAD (mm, z vers le haut) → glTF (m, y vers le haut)."""
    return (round(v.x / 1000, decimales) + 0.0, round(v.z / 1000, decimales) + 0.0,
            round(-v.y / 1000, decimales) + 0.0)


def _triangles(forme, tolerance: float = TOLERANCE_MAILLAGE,
               decimales: int = DECIMALES, angle: float | None = None) -> tuple[array, array]:
    """Positions et normales à plat (un sommet par coin de triangle). Avec un
    `angle` (degrés), la déflexion angulaire borne aussi le nombre de facettes
    d’un petit cylindre (catalogue de quincaillerie, comme alektor)."""
    if angle is None:
        points, faces = forme.tessellate(tolerance)
    else:
        import MeshPart

        points, faces = MeshPart.meshFromShape(
            Shape=forme, LinearDeflection=tolerance,
            AngularDeflection=math.radians(angle), Relative=False).Topology
    sommets = [_sommet(p, decimales) for p in points]
    positions, normales = array("f"), array("f")
    for a, b, c in faces:
        pa, pb, pc = sommets[a], sommets[b], sommets[c]
        u = [pb[i] - pa[i] for i in range(3)]
        w = [pc[i] - pa[i] for i in range(3)]
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        norme = math.sqrt(sum(x * x for x in n))
        if norme < 1e-12:
            continue  # triangle dégénéré après arrondi
        n = tuple(round(x / norme, 3) + 0.0 for x in n)
        for p in (pa, pb, pc):
            positions.extend(p)
            normales.extend(n)
    return positions, normales


def _colorier(piece: Piece) -> tuple[array, array, array]:
    """Positions, normales et couleurs d’une pièce, élément par élément."""
    positions, normales, couleurs = array("f"), array("f"), array("f")
    for forme, teinte in piece.teintes:
        if teinte not in TEINTES:
            raise KeyError(f"teinte inconnue : {teinte!r} ; l’ajouter à export.TEINTES")
        p, n = _triangles(forme)
        positions.extend(p)
        normales.extend(n)
        couleurs.extend(TEINTES[teinte] * (len(p) // 3))
    return positions, normales, couleurs


def _extras(piece: Piece) -> dict:
    return {
        "designation": piece.designation,
        "section": piece.section,
        "materiau": piece.materiau,
        "longueur_mm": piece.longueur_mm,
    }


def _chunk(type_: bytes, contenu: bytes, bourrage: bytes) -> bytes:
    contenu += bourrage * (-len(contenu) % 4)
    return struct.pack("<I4s", len(contenu), type_) + contenu


class Tampon:
    """Les données binaires d’un .glb : chaque liste de sommets, normales ou
    couleurs y prend une vue et un accesseur, puis le fichier s’écrit."""

    def __init__(self) -> None:
        self.donnees = bytearray()
        self.vues: list[dict] = []
        self.accesseurs: list[dict] = []

    def ajouter(self, valeurs: array, avec_bornes: bool = False) -> int:
        """Le numéro de l’accesseur ; glTF veut les bornes des positions."""
        self.donnees.extend(b"\x00" * (-len(self.donnees) % 4))
        octets = valeurs.tobytes()
        self.vues.append({"buffer": 0, "byteOffset": len(self.donnees), "byteLength": len(octets),
                          "target": 34962})
        self.donnees.extend(octets)
        accesseur = {"bufferView": len(self.vues) - 1, "componentType": 5126,
                     "count": len(valeurs) // 3, "type": "VEC3"}
        if avec_bornes:
            accesseur["min"] = [min(valeurs[i::3]) for i in range(3)]
            accesseur["max"] = [max(valeurs[i::3]) for i in range(3)]
        self.accesseurs.append(accesseur)
        return len(self.accesseurs) - 1

    def glb(self, scene: dict, noeuds: list[dict], maillages: list[dict], materiaux: list[dict]) -> bytes:
        document = {
            "asset": {"version": "2.0", "generator": "thyra/modele"},
            "scene": 0,
            "scenes": [scene],
            "nodes": noeuds,
            "meshes": maillages,
            "materials": materiaux,
            "accessors": self.accesseurs,
            "bufferViews": self.vues,
            "buffers": [{"byteLength": len(self.donnees)}],
        }
        texte = json.dumps(document, ensure_ascii=False, separators=(",", ":"))
        chunks = (_chunk(b"JSON", texte.encode("utf-8"), b" ")
                  + _chunk(b"BIN\x00", bytes(self.donnees), b"\x00"))
        return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks


def glb(modele: Modele, prereglage: str) -> bytes:
    """Le modèle en glTF 2.0 binaire : un nœud par groupe, un nœud enfant par
    pièce (ses données dans ses extras ; `suit_le_vantail` pour celles qui
    glissent avec lui), et dans les extras de la scène le préréglage, le
    passage, le côté de rangement, la course du vantail, la longueur du cadre,
    les trous de fixation (l’interface de montage) et le plan d’appui du cadre
    contre le mur (`appui_mur_y_mm`, dans le repère du modèle : le mur est
    au-delà, percé du passage). L’accueil du site en tire son animation."""
    tampon = Tampon()
    maillages, noeuds, racines = [], [], []
    noms = list(dict.fromkeys(p.materiau for g in modele.groupes() for p in modele.groupe(g)))
    materiaux = [_materiau(nom) for nom in noms]

    for groupe in modele.groupes():
        enfants = []
        for piece in modele.groupe(groupe):
            if piece.teintes:
                positions, normales, couleurs = _colorier(piece)
            else:
                (positions, normales), couleurs = _triangles(piece.locale), None
            attributs = {"POSITION": tampon.ajouter(positions, avec_bornes=True), "NORMAL": tampon.ajouter(normales)}
            if couleurs is not None:
                attributs["COLOR_0"] = tampon.ajouter(couleurs)
            maillages.append({"name": piece.designation, "primitives": [{
                "attributes": attributs, "material": noms.index(piece.materiau)}]})
            extras = _extras(piece)
            if piece.nom in modele.mobiles:
                extras["suit_le_vantail"] = True
            noeuds.append({"name": piece.nom, "mesh": len(maillages) - 1,
                           "translation": list(_sommet(piece.position)),
                           "extras": extras})
            enfants.append(len(noeuds) - 1)
        noeuds.append({"name": groupe, "children": enfants})
        racines.append(len(noeuds) - 1)

    p = modele.parametres
    scene = {"name": f"Porte {prereglage}", "nodes": racines, "extras": {
        "prereglage": prereglage,
        "passage_mm": {"largeur": p.largeur, "hauteur": p.hauteur},
        "cote_rangement": p.cote_rangement,
        "course_mm": round(modele.course, 1) + 0.0,
        "longueur_cadre_mm": modele.longueur_cadre,
        "appui_mur_y_mm": MONTANT_Y,
        "trous_fixation": [{"x_mm": t.x_mm, "z_mm": t.z_mm, "diametre_mm": t.diametre_mm}
                           for t in modele.trous_fixation],
    }}
    return tampon.glb(scene, noeuds, maillages, materiaux)
