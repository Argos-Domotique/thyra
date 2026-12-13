"""Les deux circuits imprimés nus, à souder soi-même, à la place des cartes à
pastilles.

Mêmes modules et mêmes pièces, aux mêmes places (``electronique/nue.py`` les
reprend de ``porte/carte.py``) : les fils à souder au dos sont devenus des
pistes. Il n’y a donc plus de trou à chercher ni de liaison à faire ; le nom et
la valeur de chaque pièce sont imprimés à sa place.
"""

from __future__ import annotations

from dataclasses import replace

from porte.carte import (CARTE_PRINCIPALE, CARTE_RESERVE, EPAISSEUR_CARTE, MODULE, Composant, Corps, Cylindre,
                         Plaque, Point)
from porte.commande import FABRICANT, lire_fabrication
from porte.commandee import NOMS_COURTS

SECTION = "Circuit imprimé {}×{}×1,6, nu, à souder"
PRECISIONS = {
    "Support de l’ESP32": "sur les deux longues rangées de 22 trous",
    "Bornier": "entrée des fils vers le bord de la carte",
    "Supercondensateur": "patte + dans la pastille carrée, du côté du « + » imprimé",
    "Diode Schottky": "l’anneau du côté du trait épais imprimé",
    "Diode anti-retour": "l’anneau du côté du trait épais imprimé",
    "Condensateur 100 µF": "patte + (la plus longue) du côté du « + » imprimé",
    "Module RS-485": "barrette à gauche, VCC en haut ; A+ et B− au-dessus des deux trous allongés",
}
RECUL = 0.5  # mm, celui de electronique/nue.py (JEU_SUPPORT)
SOUS_LA_RESERVE = "couchée à plat au dos de la carte, une patte sur chaque pastille"


def _signes(c: Composant, bornes: dict) -> dict[str, str]:
    """Ce qui est imprimé à côté de chaque patte qui a un sens ou un nom."""
    if c.designation == "Bornier":
        return {b["numero"]: NOMS_COURTS.get(b["nom"], b["nom"]) for b in bornes[c.reference]["bornes"]}
    if c.designation == "Supercondensateur":
        return {c.broches[0][0]: "+", c.broches[1][0]: "−"}
    if c.reference == "C2":
        return {"1": "+"}
    return {}


def _descendu(corps: Corps, dy: float) -> Corps:
    if isinstance(corps, Cylindre):
        return replace(corps, y=corps.y + dy)
    return replace(corps, y0=corps.y0 + dy, y1=corps.y1 + dy)


def _sur_le_circuit(c: Composant, circuit: dict) -> Composant:
    """Un composant de la carte à pastilles, sans ses trous repérés."""
    signes, precision, corps = _signes(c, circuit["bornes"]), PRECISIONS.get(c.designation, c.precision), c.corps
    # L’abaisseur et les micro-interrupteurs sont un peu plus bas que sur les
    # pastilles : leurs trous n’ont plus à suivre la grille.
    dy = -RECUL if c.reference in ("U6", "S5") else 0
    corps = tuple(_descendu(x, dy) for x in corps)
    details = tuple((_descendu(x, dy), teinte) for x, teinte in c.details)
    points = {n: replace(p, y=p.y + dy, trou="", lieu=signes.get(n, "")) for n, p in c.broches}
    if circuit["remplace"] == CARTE_RESERVE.designation and c.designation == "Résistance":
        # Ses pattes ne passent plus par les trous des cellules : elle a ses pastilles.
        x0, x1, y0, y1 = next(x["emprise"] for x in circuit["composants"] if x["reference"] == c.reference)
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        precision, corps = SOUS_LA_RESERVE, (Cylindre(x, y, -EPAISSEUR_CARTE - 2.3, 2.3, 6.5, "x"),)
        points = {n: Point(x + dx, y) for (n, _), dx in zip(c.broches, (-5, 5))}
    return replace(c, precision=precision, corps=corps, details=details, broches=tuple((n, points[n]) for n, _ in c.broches))


def _carte(plaque: Plaque) -> Plaque:
    circuit = next(c for c in lire_fabrication()["circuits_nus"] if c["remplace"] == plaque.designation)
    return replace(
        plaque, section=SECTION.format(circuit["largeur_mm"], circuit["hauteur_mm"]), colonnes=0, rangees=0,
        source=FABRICANT, materiau=MODULE, composants=tuple(_sur_le_circuit(c, circuit) for c in plaque.composants))


PRINCIPALE_NUE, RESERVE_NUE = _carte(CARTE_PRINCIPALE), _carte(CARTE_RESERVE)
PLAQUES_NUES = (PRINCIPALE_NUE, RESERVE_NUE)
