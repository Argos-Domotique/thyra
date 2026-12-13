"""Les deux cartes commandées toutes faites, à la place des cartes à pastilles.

Elles ont les mêmes bords et les mêmes trous de vis : le reste de la porte ne
change pas. Ce que le fabricant a soudé (``fabrication.json``, écrit par
``electronique/commandee.py``) fait partie de la carte ; il ne reste à poser que
l’ESP32, sa pile, et, sur la carte de la réserve, les six supercondensateurs et
leur bornier.
"""

from __future__ import annotations

from dataclasses import replace

from porte.carte import (BORNES_J9, CARTE_PRINCIPALE, CARTE_RESERVE, COMPOSANT, EPAISSEUR_CARTE, MODULE, PAS,
                         Composant, Cylindre, Pave, Plaque, Point)
from porte.commande import FABRICANT, lire_fabrication

SECTION = "Circuit imprimé {}×{}×1,6, commandé tout fait"
PILE = "Pile CR1220"
PILE_DIAMETRE, PILE_EPAISSEUR, PILE_H = 12.5, 2.0, 1.2  # posée au fond de son support
NOM_MIN = 5.0  # mm : plus petite, une pièce se dessine sans son nom
NOMMEES = ("P1", "P2")
CONTACTS_MESURES = (1, 21, 22)  # de P1 : 3,3 V, 5 V et 0 V, où la notice fait mesurer
# Ce qui est imprimé sur la carte à côté d’une borne, si ce n’est pas son nom entier.
NOMS_COURTS = {"DÉBRAYÉE": "DEBR", "FERMÉE": "FERM", "OUVERTE": "OUV", "BOUTON": "BOUT", **BORNES_J9}


def _teinte(reference: str) -> str:
    if reference.startswith("J"):
        return "bornier vert"
    if reference.startswith("P"):
        return "barrette"
    if reference.startswith("BT"):
        return "métal"
    if reference.startswith("C"):
        return "céramique"
    return "puce"


def _soude(c: dict, bornes: dict) -> Composant:
    reference, (x0, x1, y0, y1) = c["reference"], c["emprise"]
    dessous = c["face"] == "dessous"
    h = PILE_H if reference.startswith("BT") else c["hauteur_mm"]
    pave = Pave(x0, x1, y0, y1, -EPAISSEUR_CARTE - h, -EPAISSEUR_CARTE) if dessous else Pave(x0, x1, y0, y1, 0, h)
    broches = [(b["numero"], Point(b["x"], b["y"], lieu=NOMS_COURTS.get(b["nom"], b["nom"])))
               for b in bornes.get(reference, {"bornes": ()})["bornes"]]
    if reference == "P1":
        milieu, y = (x0 + x1) / 2, (y0 + y1) / 2
        broches = [(str(n), Point(milieu + (n - 11.5) * PAS, y, lieu=str(n))) for n in CONTACTS_MESURES]
    nommee = bool(broches) or reference in NOMMEES or min(x1 - x0, y1 - y0) >= NOM_MIN
    return Composant(
        reference, "Bornier" if reference in bornes else "Soudé par le fabricant", c["valeur"], COMPOSANT, (pave,),
        tuple(broches), "", FABRICANT, etiquette=reference if nommee and not dessous else " ",
        # Les petites pièces du dessous restent hors du volume : la carte garde
        # ainsi les cotes de son circuit.
        details=() if dessous else ((pave, _teinte(reference)),))


# Ce qu’il faut savoir pour poser ce qui reste ; il n’y a plus de trous à chercher.
PRECISIONS = {
    "Module ESP32-S3": "dans les deux barrettes P1 et P2, antenne à gauche, au bord de la carte",
    "Supercondensateur": "patte + dans la pastille carrée, du côté du « + » imprimé",
    "Bornier": "du même côté que les supercondensateurs, entrée des fils vers le bord de la carte",
}


# Le signe que le plan écrit à côté d’une patte : celles d’une cellule vont du
# + au −, celles de J8 de la borne 2 (−) à la borne 1 (+).
SIGNES = {("Supercondensateur", 0): "+", ("Supercondensateur", 1): "−", ("Bornier", 0): "−", ("Bornier", 1): "+"}


def _a_poser(c: Composant) -> Composant:
    """Un composant de la carte à pastilles, sans ses trous repérés."""
    return replace(c, precision=PRECISIONS[c.designation],
                   broches=tuple((n, replace(p, trou="", lieu=SIGNES.get((c.designation, i), "")))
                                 for i, (n, p) in enumerate(c.broches)))


def _carte(plaque: Plaque, garder, en_plus=()) -> Plaque:
    circuit = next(c for c in lire_fabrication()["circuits"] if c["remplace"] == plaque.designation)
    soudes = tuple(_soude(c, circuit["bornes"]) for c in circuit["composants"] if c["article"])
    return replace(
        plaque, section=SECTION.format(circuit["largeur_mm"], circuit["hauteur_mm"]), colonnes=0, rangees=0,
        source=FABRICANT, materiau=MODULE, soudes=soudes,
        composants=tuple(_a_poser(c) for c in plaque.composants if garder(c)) + tuple(en_plus))


def _pile() -> Composant:
    circuit = next(c for c in lire_fabrication()["circuits"] if c["remplace"] == CARTE_PRINCIPALE.designation)
    x0, x1, y0, y1 = next(c["emprise"] for c in circuit["composants"] if c["reference"] == "BT1")
    corps = Cylindre((x0 + x1) / 2, (y0 + y1) / 2, PILE_H, PILE_DIAMETRE, PILE_EPAISSEUR)
    return Composant("BT1", PILE, "Lithium 3 V, Ø 12,5 × 2", MODULE, (corps,), (), "Ø 12,5 × 2", FABRICANT,
                     etiquette="pile", precision="dans son support, le + vers le haut", details=((corps, "pile"),))


PRINCIPALE_COMMANDEE = _carte(CARTE_PRINCIPALE, lambda c: c.designation == "Module ESP32-S3", (_pile(),))
RESERVE_COMMANDEE = _carte(CARTE_RESERVE, lambda c: c.designation in ("Supercondensateur", "Bornier"))
PLAQUES_COMMANDEES = (PRINCIPALE_COMMANDEE, RESERVE_COMMANDEE)
