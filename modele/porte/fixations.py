"""Où se pose chaque vis, écrou, rivet, rondelle, cheville ou entretoise de la
liste d’achat : un emplacement (un point du modèle et le sens où l’article
entre dans la matière) par article compté par REGLES_QUINCAILLERIE.

Le modèle ne dessine pas la visserie. Les rivets des équerres (dessinées dans
le modèle), les vis des patins, les rivets des pattes des capteurs, la visserie qui tient les
capteurs sur elles et les vis du capot sur le montant sont placés par le modèle lui-même
(Modele.fixations) ; les autres se déduisent des pièces qu’ils assemblent
(leurs boîtes englobantes), selon les règles de l’art écrites ici, pas une
note de calcul. Rangée à gauche, tout suit le miroir des pièces.

La première pièce de `sur` est celle où l’on trace et perce : la notice cote
l’emplacement depuis ses bords.

L’ordre des emplacements d’une règle est l’ordre du montage : une sous-étape
de la notice qui prend une part d’une règle prend les suivants dans cet ordre
(les équerres du montant côté fermeture avant celles de l’autre montant, le
capteur « fermée » avant le capteur « ouverte »…).

Seules les règles comptées à l’unité (« u ») de visserie ont des
emplacements ; la colle et le mastic (au mètre) n’en ont pas, ni la cornière
des équerres (au mètre ; les équerres sont des pièces du modèle).
"""

from __future__ import annotations

import math

from porte.boitier import ECROUS_CAPTEURS, RIVETS_PATTES, RONDELLES_CAPTEURS, VIS_CAPTEURS
from porte.cable import raccords_capteurs
from porte.carte import CHARGEUR_VIS, ENTRETOISE, PLAQUES
from porte.chiffrage import REGLES_QUINCAILLERIE
from porte.modele import (RIVETS_EQUERRES_CLOISON, RIVETS_EQUERRES_GUIDAGE, VIS_CAPOT_MONTANT,
                          VIS_PATINS, Modele)
from porte.piece import Emplacement, Point


X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def _moins(v: Point) -> Point:
    return (-v[0], -v[1], -v[2])


class _Pieces:
    def __init__(self, modele: Modele):
        self.modele = modele

    def boite(self, nom: str):
        return self.modele.piece(nom).forme.BoundBox

    def noms(self, designation: str) -> list[str]:
        return [p.nom for p in self.modele.pieces if p.designation == designation]


def _r(x: float) -> float:
    return round(x, 2) + 0.0


def _e(point, sens, *sur) -> Emplacement:
    return Emplacement(tuple(_r(c) for c in point), sens, tuple(sur))


def _reparties(debut: float, fin: float, n: int, retrait: float = 15) -> list[float]:
    """n positions réparties de debut + retrait à fin − retrait."""
    if n == 1:
        return [(debut + fin) / 2]
    a, b = debut + retrait, fin - retrait
    return [a + i * (b - a) / (n - 1) for i in range(n)]


# --- Fixation au mur ---------------------------------------------------------

def _trous(p: _Pieces, y: float) -> list[Emplacement]:
    sortie = []
    for t in p.modele.trous_fixation:
        montant = next(n for n in p.noms("Montant")
                       if p.boite(n).XMin <= t.x_mm <= p.boite(n).XMax)
        sortie.append(_e((t.x_mm, y, t.z_mm), Y, montant))
    return sortie


def _tire_fonds(p: _Pieces) -> list[Emplacement]:
    """Par le devant du montant (côté protégé), vers le mur."""
    return _trous(p, p.boite(p.noms("Montant")[0]).YMin)


def _chevilles(p: _Pieces) -> list[Emplacement]:
    """Dans le mur, en face de chaque trou des montants."""
    return _trous(p, p.boite(p.noms("Montant")[0]).YMax)


# --- Équerres du guidage -----------------------------------------------------

def _rivets_equerres_guidage(p: _Pieces) -> list[Emplacement]:
    """Placés par le modèle : sur chaque montant (côté fermeture d’abord),
    l’équerre du U puis celles des cornières, deux rivets dans le guide et
    deux dans le montant."""
    return list(p.modele.fixations[RIVETS_EQUERRES_GUIDAGE])


# --- Couvre-joint, capot, cloison ------------------------------------------

def _rivets_couvre_joint(p: _Pieces) -> list[Emplacement]:
    """Le long du couvre-joint, au milieu de la bande où il recouvre le dos du
    U (le reste du plat passe au-dessus de la fente côté mur)."""
    sortie = []
    u_nom = p.noms("U du haut")[0]
    u = p.boite(u_nom)
    for nom in p.noms("Couvre-joint"):
        b = p.boite(nom)
        n = math.ceil(p.modele.piece(nom).longueur_mm / 200) + 1
        y = (max(b.YMin, u.YMin) + min(b.YMax, u.YMax)) / 2
        sortie += [_e((x, y, b.ZMax), _moins(Z), nom, u_nom)
                   for x in _reparties(b.XMin, b.XMax, n)]
    return sortie


def _vis_capot(p: _Pieces) -> list[Emplacement]:
    """Sur le dessus, au-dessus du couvre-joint, tous les 150 mm (comptés sur
    la longueur du capot, répartis le long du couvre-joint qu’il recouvre) ;
    puis les deux vis dans la face avant, sur le montant côté rangement,
    placées par le modèle."""
    sortie = []
    nom_cj = p.noms("Couvre-joint")[0]
    couvre_joint = p.boite(nom_cj)
    for nom in p.noms("Capot"):
        b = p.boite(nom)
        n = math.ceil(p.modele.piece(nom).longueur_mm / 150) + 1
        x0, x1 = max(b.XMin, couvre_joint.XMin), min(b.XMax, couvre_joint.XMax)
        sortie += [_e((x, couvre_joint.Center.y, b.ZMax), _moins(Z), nom, nom_cj)
                   for x in _reparties(x0, x1, n)]
    return sortie + list(p.modele.fixations[VIS_CAPOT_MONTANT])


def _rivets_cloison(p: _Pieces) -> list[Emplacement]:
    """Placés par le modèle : l’équerre du haut (sur le dos du U), puis celle
    du bas (sur la cornière côté mur), deux rivets dans la cloison et deux
    dans la pièce qu’elle tient."""
    return list(p.modele.fixations[RIVETS_EQUERRES_CLOISON])


# --- Boîtier -----------------------------------------------------------------

def _support(p: _Pieces):
    return p.boite(p.noms("Support du boîtier")[0])


def _rivets_support(p: _Pieces) -> list[Emplacement]:
    """L’aile basse, sur le dessus du U : deux rangées de deux."""
    s = _support(p)
    u = p.boite(p.noms("U du haut")[0])
    y0, y1 = max(s.YMin, u.YMin), min(s.YMax, u.YMax)
    z = u.ZMax + 3  # l’aile basse, 3 mm, sur l’âme du U
    return [_e((x, y, z), _moins(Z), "Support du boîtier 1", "U du haut 1")
            for x in _reparties(s.XMin, s.XMax, 2) for y in _reparties(y0, y1, 2, retrait=8)]


def _points_support(p: _Pieces) -> list[tuple[float, float]]:
    """(x, z) des quatre trous de l’aile haute, contre le fond de la boîte."""
    s = _support(p)
    return [(x, z) for x in _reparties(s.XMin, s.XMax, 2)
            for z in _reparties(s.ZMin + 6, s.ZMax, 2, retrait=10)]


def _fond_boite(p: _Pieces) -> tuple[float, float]:
    """y de la face intérieure et de la face extérieure du fond de la boîte."""
    b = p.boite(p.noms("Boîte étanche")[0])
    platine = p.boite(p.noms("Platine moteur")[0])
    return platine.YMax, b.YMax


def _vis_support(p: _Pieces) -> list[Emplacement]:
    """Depuis l’intérieur de la boîte, à travers le fond puis l’aile haute."""
    interieur, _ = _fond_boite(p)
    return [_e((x, interieur, z), Y, "Boîte étanche 1", "Support du boîtier 1")
            for x, z in _points_support(p)]


def _ecrous_support(p: _Pieces) -> list[Emplacement]:
    """Derrière l’aile haute du support."""
    _, exterieur = _fond_boite(p)
    dos = exterieur + 3  # l’aile haute, 3 mm, contre le fond
    return [_e((x, dos, z), _moins(Y), "Support du boîtier 1") for x, z in _points_support(p)]


def _rondelles_support(p: _Pieces) -> list[Emplacement]:
    """Une sous la tête de chaque vis, une sous chaque écrou."""
    return _vis_support(p) + _ecrous_support(p)


def _coins(b, retrait: float) -> list[tuple[float, float]]:
    return [(x, z) for x in (b.XMin + retrait, b.XMax - retrait)
            for z in (b.ZMin + retrait, b.ZMax - retrait)]


def _vis_platine(p: _Pieces) -> list[Emplacement]:
    """Aux quatre coins de la platine, dans les plots de la boîte."""
    b = p.boite("Platine moteur 1")
    return [_e((x, b.YMin, z), Y, "Platine moteur 1", "Boîte étanche 1") for x, z in _coins(b, 8)]


def _vis_moteur(p: _Pieces) -> list[Emplacement]:
    """Par le dos de la platine, dans la face du réducteur, autour de sa
    sortie (le bout du moteur côté arbre)."""
    platine = p.boite("Platine moteur 1")
    m = p.boite("Moteur 1")
    arbre = p.boite("Arbre 1")
    s = 1 if arbre.Center.x > m.Center.x else -1
    bout = m.XMax if s > 0 else m.XMin
    xs = (bout - s * 6, bout - s * 34)
    return [_e((x, platine.YMax, z), _moins(Y), "Platine moteur 1", "Moteur 1")
            for x in xs for z in (m.ZMin + 5, m.ZMax - 5)]


def _accouplement(p: _Pieces) -> list[Emplacement]:
    a = p.boite("Arbre 1")
    return [_e((a.Center.x, a.YMin, a.Center.z), Y, "Moteur 1", "Arbre 1")]


# Ce qui se visse sur la platine par quatre entretoises, et à combien de mm de
# ses bords sont ses trous.
SUR_ENTRETOISES = {**{p.nom: p.vis[0][0] for p in PLAQUES}, "Chargeur 1": CHARGEUR_VIS}


def _trous_entretoises(p: _Pieces) -> list[tuple[str, float, float]]:
    return [(nom, x, z) for nom, retrait in SUR_ENTRETOISES.items()
            for x, z in _coins(p.boite(nom), retrait)]


def _entretoises(p: _Pieces) -> list[Emplacement]:
    platine = p.boite("Platine moteur 1")
    return [_e((x, platine.YMin, z), Y, "Platine moteur 1", nom) for nom, x, z in _trous_entretoises(p)]


def _vis_entretoises(p: _Pieces) -> list[Emplacement]:
    """Une par entretoise par le dos de la platine, puis une par-dessus ce
    qu’elle porte."""
    platine = p.boite("Platine moteur 1")
    trous = _trous_entretoises(p)
    dos = [_e((x, platine.YMax, z), _moins(Y), "Platine moteur 1", nom) for nom, x, z in trous]
    dessus = [_e((x, platine.YMin - ENTRETOISE, z), Y, nom) for nom, x, z in trous]
    return dos + dessus


def _vis_contact(p: _Pieces) -> list[Emplacement]:
    c = p.boite("Contact débrayée 1")
    return [_e((x, c.YMin, c.Center.z), Y, "Platine moteur 1", "Contact débrayée 1")
            for x in _reparties(c.XMin, c.XMax, 2, retrait=4)]


def _ecrous_contact(p: _Pieces) -> list[Emplacement]:
    c = p.boite("Contact débrayée 1")
    platine = p.boite("Platine moteur 1")
    return [_e((x, platine.YMax, c.Center.z), _moins(Y), "Platine moteur 1")
            for x in _reparties(c.XMin, c.XMax, 2, retrait=4)]


# --- Capteurs ----------------------------------------------------------------

def _du_modele(cle: str):
    """Des emplacements placés par le modèle : la patte sur l’aile avant du U,
    le capteur sur sa patte, le capteur « fermée » d’abord."""
    return lambda p: list(p.modele.fixations[cle])


def _raccords_capteurs(p: _Pieces) -> list[Emplacement]:
    """Les quatre manchons, au bout de la rallonge, devant la face avant du U."""
    return [_e(q, Y, "U du haut 1") for q in raccords_capteurs(p.modele)]


PLACEMENTS = {
    "Fixation au mur : un tire-fond par trou des montants": _tire_fonds,
    "Fixation au mur : une rondelle par tire-fond": _tire_fonds,
    "Fixation au mur : une cheville par tire-fond (mur en maçonnerie)": _chevilles,
    "Rivets des équerres du U et des cornières (4 par équerre)": _rivets_equerres_guidage,
    "Patins PEHD vissés à travers les ailes du U (tous les 200 mm)": _du_modele(VIS_PATINS),
    "Rivets du couvre-joint sur le U (tous les 200 mm)": _rivets_couvre_joint,
    "Vis du capot sur le couvre-joint (tous les 150 mm) et sur le montant (2)": _vis_capot,
    "Rivets des équerres de la cloison arrière (4 par équerre)": _rivets_cloison,
    "Support du boîtier riveté sur le U (4 rivets)": _rivets_support,
    "Boîte vissée sur le support par les trous du fond (4 vis M4)": _vis_support,
    "Écrous des vis du support (4)": _ecrous_support,
    "Rondelles des vis du support (2 par vis)": _rondelles_support,
    "Platine vissée dans les plots de la boîte (4 vis)": _vis_platine,
    "Moteur vissé sur la platine (4 vis M3)": _vis_moteur,
    "Accouplement de l’arbre sur la sortie du réducteur": _accouplement,
    "Entretoises des deux cartes et du chargeur sur la platine (4 chacun)": _entretoises,
    "Vis des entretoises (2 par entretoise)": _vis_entretoises,
    "Contact « débrayée » vissé sur la platine (2 vis M2)": _vis_contact,
    "Écrous du contact « débrayée » (2)": _ecrous_contact,
    "Pattes des capteurs rivetées sur l’aile avant du U (2 rivets par patte)": _du_modele(RIVETS_PATTES),
    "Capteurs reed vissés sur leur patte (2 vis M3 par capteur)": _du_modele(VIS_CAPTEURS),
    "Rondelles des vis des capteurs (2 par capteur)": _du_modele(RONDELLES_CAPTEURS),
    "Écrous des vis des capteurs (2 par capteur)": _du_modele(ECROUS_CAPTEURS),
    "Raccords étanches des fils des capteurs sur la rallonge (2 par capteur)": _raccords_capteurs,
}


def emplacements(modele: Modele) -> dict[str, list[Emplacement]]:
    """Les emplacements de chaque règle de visserie (désignation de la règle),
    dans l’ordre du montage ; refuse une règle à l’unité sans placement."""
    p = _Pieces(modele)
    sortie = {}
    for regle in REGLES_QUINCAILLERIE:
        if regle.mesure != "u":
            continue
        if regle.designation not in PLACEMENTS:
            raise KeyError(f"aucun emplacement pour {regle.designation!r} (porte/fixations.py)")
        sortie[regle.designation] = PLACEMENTS[regle.designation](p)
    return sortie

