"""Où se pose chaque vis, écrou, rivet, rondelle, cheville ou entretoise de la
liste d’achat : un emplacement (un point du modèle et le sens où l’article
entre dans la matière) par article compté par REGLES_QUINCAILLERIE.

Le modèle ne dessine pas la visserie : ses emplacements se déduisent des
pièces qu’elle assemble (leurs boîtes englobantes), selon les règles de l’art
écrites ici, pas une note de calcul. Les équerres coupées dans la cornière ne
sont pas dessinées ; leurs rivets le sont, au coin qu’elles tiennent. Rangée
à gauche, tout suit le miroir des pièces.

L’ordre des emplacements d’une règle est l’ordre du montage : une sous-étape
de la notice qui prend une part d’une règle prend les suivants dans cet ordre
(les équerres du montant côté fermeture avant celles de l’autre montant, le
capteur « fermée » avant le capteur « ouverte »…).

Seules les règles comptées à l’unité (« u ») de visserie ont des
emplacements ; la colle et le mastic (au mètre) et les équerres (de la
cornière au mètre) n’en ont pas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from porte.chiffrage import REGLES_QUINCAILLERIE
from porte.modele import Modele

Point = tuple[float, float, float]


@dataclass(frozen=True)
class Emplacement:
    point: Point  # où l’article se pose, sur la face de la pièce (mm du modèle)
    sens: Point  # vecteur unitaire : le sens où il entre dans la matière
    sur: tuple[str, ...]  # les pièces qu’il assemble (noms)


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

def _guides(p: _Pieces) -> list[str]:
    """Le U, puis les cornières de la fente basse, côté protégé d’abord."""
    cornieres = sorted(p.noms("Cornière de la fente basse"), key=lambda n: p.boite(n).YMin)
    return p.noms("U du haut") + cornieres


def _montants_dans_l_ordre(p: _Pieces) -> list[str]:
    """« Montant 1 » (côté fermeture) puis « Montant 2 » (côté rangement)."""
    return sorted(p.noms("Montant"))


def _rivets_equerres_guidage(p: _Pieces) -> list[Emplacement]:
    """Une équerre au bout de chaque guide, sur chaque montant : deux rivets
    dans le guide, deux dans la face du montant qui le touche."""
    sortie = []
    for montant in _montants_dans_l_ordre(p):
        m = p.boite(montant)
        for guide in _guides(p):
            g = p.boite(guide)
            s = 1 if m.Center.x > g.Center.x else -1  # du guide vers le montant
            face = m.XMin if s > 0 else m.XMax
            for retrait in (10, 22):
                x = face - s * retrait
                if guide.startswith("U"):
                    sortie.append(_e((x, g.YMin, g.Center.z), Y, guide))  # aile avant
                else:
                    sortie.append(_e((x, g.Center.y, g.ZMin), Z, guide))  # aile couchée, dessous
            for dz in (-8, 8):
                sortie.append(_e((face, g.Center.y, g.Center.z + dz), (float(s), 0.0, 0.0),
                                 montant, guide))
    return sortie


# --- Couvre-joint, capot, cloison ------------------------------------------

def _rivets_couvre_joint(p: _Pieces) -> list[Emplacement]:
    sortie = []
    for nom in p.noms("Couvre-joint"):
        b = p.boite(nom)
        n = math.ceil(p.modele.piece(nom).longueur_mm / 200) + 1
        u = p.noms("U du haut")[0]
        sortie += [_e((x, b.Center.y, b.ZMax), _moins(Z), nom, u)
                   for x in _reparties(b.XMin, b.XMax, n)]
    return sortie


def _vis_capot(p: _Pieces) -> list[Emplacement]:
    """Sur le dessus, au-dessus du couvre-joint, tous les 150 mm ; puis deux
    dans la face avant, au bout du capot côté montant de rangement."""
    sortie = []
    rangement = p.boite(_montants_dans_l_ordre(p)[1])
    couvre_joint = p.boite(p.noms("Couvre-joint")[0])
    for nom in p.noms("Capot"):
        b = p.boite(nom)
        n = math.ceil(p.modele.piece(nom).longueur_mm / 150) + 1
        sortie += [_e((x, couvre_joint.Center.y, b.ZMax), _moins(Z), nom, "Couvre-joint 1")
                   for x in _reparties(b.XMin, b.XMax, n)]
        bout = b.XMax - 10 if rangement.Center.x > b.Center.x else b.XMin + 10
        sortie += [_e((bout, b.YMin, z), Y, nom, _montants_dans_l_ordre(p)[1])
                   for z in _reparties(b.ZMin, b.ZMax, 2, retrait=b.ZLength / 3)]
    return sortie


def _rivets_cloison(p: _Pieces) -> list[Emplacement]:
    """Une équerre en haut (sous le U, côté mur) et une en bas (sur la
    cornière côté mur), du côté du rangement de la cloison."""
    sortie = []
    rangement = p.boite(_montants_dans_l_ordre(p)[1])
    u_nom = p.noms("U du haut")[0]
    u = p.boite(u_nom)
    corniere_nom = _guides(p)[-1]
    corniere = p.boite(corniere_nom)
    for nom in p.noms("Cloison arrière"):
        b = p.boite(nom)
        s = 1 if rangement.Center.x > b.Center.x else -1
        face = b.XMax if s > 0 else b.XMin
        y_cloison = (u.YMax + b.YMax) / 2
        # En haut : deux dans la cloison, deux dans l’aile du U côté mur.
        sortie += [_e((face, y_cloison, z), (float(-s), 0.0, 0.0), nom) for z in (u.ZMin - 22, u.ZMin - 8)]
        sortie += [_e((face + s * r, u.YMax, u.Center.z), _moins(Y), u_nom) for r in (10, 22)]
        # En bas : deux dans la cloison, deux dans l’aile couchée de la cornière.
        sortie += [_e((face, y_cloison, z), (float(-s), 0.0, 0.0), nom)
                   for z in (corniere.ZMax + 8, corniere.ZMax + 22)]
        sortie += [_e((face + s * r, corniere.Center.y, corniere.ZMin), Z, corniere_nom)
                   for r in (10, 22)]
    return sortie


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
    return [_e((x, platine.YMax, z), _moins(Y), "Moteur 1", "Platine moteur 1")
            for x in xs for z in (m.ZMin + 5, m.ZMax - 5)]


def _accouplement(p: _Pieces) -> list[Emplacement]:
    a = p.boite("Arbre 1")
    return [_e((a.Center.x, a.YMin, a.Center.z), Y, "Arbre 1", "Moteur 1")]


ENTRETOISE = 10  # mm : la carte au-dessus de la platine


def _entretoises(p: _Pieces) -> list[Emplacement]:
    platine = p.boite("Platine moteur 1")
    carte = p.boite("Carte à pastilles 1")
    return [_e((x, platine.YMin, z), Y, "Platine moteur 1") for x, z in _coins(carte, 4)]


def _vis_entretoises(p: _Pieces) -> list[Emplacement]:
    """Quatre par le dos de la platine, puis quatre par-dessus la carte."""
    platine = p.boite("Platine moteur 1")
    carte = p.boite("Carte à pastilles 1")
    dos = [_e((x, platine.YMax, z), _moins(Y), "Platine moteur 1") for x, z in _coins(carte, 4)]
    dessus = [_e((x, platine.YMin - ENTRETOISE, z), Y, "Carte à pastilles 1")
              for x, z in _coins(carte, 4)]
    return dos + dessus


def _vis_contact(p: _Pieces) -> list[Emplacement]:
    c = p.boite("Contact débrayée 1")
    return [_e((x, c.YMin, c.Center.z), Y, "Contact débrayée 1", "Platine moteur 1")
            for x in _reparties(c.XMin, c.XMax, 2, retrait=4)]


def _ecrous_contact(p: _Pieces) -> list[Emplacement]:
    c = p.boite("Contact débrayée 1")
    platine = p.boite("Platine moteur 1")
    return [_e((x, platine.YMax, c.Center.z), _moins(Y), "Platine moteur 1")
            for x in _reparties(c.XMin, c.XMax, 2, retrait=4)]


# --- Capteurs ----------------------------------------------------------------

def _capteurs(p: _Pieces) -> list[str]:
    """Le capteur « fermée » puis le capteur « ouverte »."""
    return sorted(p.noms("Capteur reed"), key=lambda n: "ouverte" in n)


def _vis_capteurs(p: _Pieces) -> list[Emplacement]:
    """Par le devant du capteur, à travers l’aile avant du U."""
    sortie = []
    for nom in _capteurs(p):
        b = p.boite(nom)
        sortie += [_e((x, b.YMin, b.ZMax - 4), Y, nom, "U du haut 1")
                   for x in _reparties(b.XMin, b.XMax, 2, retrait=5)]
    return sortie


def _ecrous_capteurs(p: _Pieces) -> list[Emplacement]:
    """Côté U, derrière l’aile avant."""
    sortie = []
    u = p.boite(p.noms("U du haut")[0])
    for nom in _capteurs(p):
        b = p.boite(nom)
        sortie += [_e((x, u.YMin + 3, b.ZMax - 4), _moins(Y), "U du haut 1")
                   for x in _reparties(b.XMin, b.XMax, 2, retrait=5)]
    return sortie


PLACEMENTS = {
    "Fixation au mur : un tire-fond par trou des montants": _tire_fonds,
    "Fixation au mur : une rondelle par tire-fond": _tire_fonds,
    "Fixation au mur : une cheville par tire-fond (mur en maçonnerie)": _chevilles,
    "Rivets des équerres du U et des cornières (4 par équerre)": _rivets_equerres_guidage,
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
    "Entretoises de la carte sur la platine (4)": _entretoises,
    "Vis des entretoises de la carte (2 par entretoise)": _vis_entretoises,
    "Contact « débrayée » vissé sur la platine (2 vis M2)": _vis_contact,
    "Écrous du contact « débrayée » (2)": _ecrous_contact,
    "Capteurs reed vissés sous le U (2 vis M3 par capteur)": _vis_capteurs,
    "Écrous des vis des capteurs (2 par capteur)": _ecrous_capteurs,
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

