"""Le débrayage : ce qui sort le pignon de la crémaillère quand on lève le
levier, et ce qui le ramène quand on le lâche.

Le moteur est vissé sur un berceau, une tôle qui pivote sur la platine autour
d’une vis (le pivot). L’axe du levier traverse le couvercle par un
presse-étoupe ; à son bout, dans la boîte, une manivelle porte un téton pris
dans la lumière du berceau. Au repos le téton est juste sous l’axe : la
crémaillère peut pousser le pignon vers le haut, elle ne fait pas tourner la
manivelle (point mort). Lever le levier fait passer le téton à droite et le
monte : le berceau pivote, le pignon monte de COURSE_PIGNON. En fin de course,
la tige du téton pousse la lame du contact « débrayée ». Dehors, un ressort de
traction tendu entre la queue du levier et une patte serrée sous l’écrou du
presse-étoupe ramène tout ; les deux bouts de la lumière du berceau sont les
butées.

Cotes dans la boîte (mm) : u vers la droite depuis la paroi gauche du
couvercle (plus étroit que le corps), v vers le haut depuis sa paroi du bas, d devant la platine, de sa face avant vers le
couvercle. Porte rangée à droite ; à gauche, modele.py en fait le miroir. Les
angles sont en radians, comptés de la droite vers le haut.
"""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass

import FreeCAD
import Part

COURSE_PIGNON = 4  # plus que la hauteur d’une dent (2,25 mm)
HAUTEUR = 50  # ce que le mécanisme prend en hauteur, au-dessus de la marge

# --- Le berceau et son pivot --------------------------------------------------
BERCEAU_EP = 3
PIVOT_AVANT_MOTEUR = 10  # du pivot au codeur du moteur
BERCEAU_BORD = 7.5  # de son bord gauche au pivot
TROU_M4, TROU_M3 = 4.5, 3.5
TROU_ARBRE_BERCEAU = 16  # l’accouplement (Ø 14), sur la sortie du réducteur
BERCEAU_APRES_REDUCTEUR = 10.5  # à droite du réducteur, la place de la vis de guidage
GUIDE = (5.5, -5)  # vis de guidage : à droite du réducteur ; sous la hauteur du pivot
LUMIERE_GUIDE = 5  # largeur
OREILLE = 12  # hauteur de l’oreille qui porte la lumière du téton
OREILLE_BORD = 5  # matière au-delà de la lumière
VIS_MOTEUR_BOUT, VIS_MOTEUR_BORD = (6, 34), 5  # du bout du réducteur ; de ses bords haut et bas

# --- L’axe, la manivelle, le levier ---------------------------------------------
AXE = 8  # le même rond que l’arbre du pignon
AXE_PLACE = (16, 7.5)  # à droite du réducteur ; au-dessus du pivot
TROU_AXE_PLATINE = 8.5  # second palier : il guide aussi le couvercle qu’on ferme
BOUT_AXE = 2.3  # ce qui entre dans la platine
RAYON_MANIVELLE = 18  # de l’axe au téton
TETON = 4  # vis M4×16
MANIVELLE_D, MANIVELLE_EP = 13.5, 3
MANIVELLE_DISQUE, MANIVELLE_BOUT = 14, 6  # rayons, autour de l’axe et du téton
TROU_AXE_TOLE = 8.2
LEVIER_EP, LEVIER_LARGEUR = 3, 10
LEVIER_POIGNEE, LEVIER_QUEUE = 65, 26  # de l’axe au milieu des bouts ronds
LEVIER_DISQUE = 13  # rayon
# Moyeux Pololu 2693 (plan du fabricant) : collerette et fût, alésage 8, six
# trous M3 sur un cercle de 19,05, deux vis de pression M3 fournies.
MOYEU = (25.4, 5.0, 14.0, 4.2)  # Ø et épaisseur de la collerette, puis du fût
MOYEU_CERCLE = 19.05
MOYEU_VIS = (90, 210, 330)  # degrés : trois vis M3 dans les six trous
MOYEU_TARAUDAGE = 2.5
JEU_MOYEU = 1  # entre le moyeu du levier et l’écrou du presse-étoupe
# Bague d’arrêt DIN 705 pour axe de 8 (Ø 16, largeur 8) contre le chapeau du
# presse-étoupe : on ne peut pas tirer l’axe dehors.
BAGUE = (16, 8)
JEU_BAGUE = 0.5

# --- Le passage étanche de l’axe dans le couvercle -------------------------------
# Presse-étoupe Hammond 1427NCGM16LB (serre 5 à 10 mm, IP68), le chapeau dans
# la boîte, l’écrou dehors : corps et chapeau 25 mm, filetage 8 mm (page du
# revendeur). Son écrou et ses surplats ne sont pas donnés : cotes usuelles
# d’un écrou plastique M16, à relever sur l’article.
PRESSE_LEVIER = (22, 25)
FILETAGE = (16, 8)
ECROU_PRESSE = (22, 5)
PERCAGE_LEVIER = 16.5

# --- Le ressort et sa patte ---------------------------------------------------
# HPC ET4138 : inox 1.4310, Ø extérieur 9, fil 0,8 ; 25,4 mm à vide entre ses
# deux boucles (intérieur), 0,40 N/mm, 16 N au plus ; « Fo = charge maxi × 0,08 ».
RESSORT_FIL, RESSORT_DIAMETRE, RESSORT_VIDE = 0.8, 9.0, 25.4
RESSORT_RAIDEUR, RESSORT_CHARGE_MAX = 0.40, 16.0
RESSORT_PRECHARGE = 0.08 * RESSORT_CHARGE_MAX
SPIRES = 12
ASSISE = 0.35  # une boucle ronde porte sur les deux arêtes d’une tôle, pas sur son milieu
TROU_RESSORT = 3.5
PATTE_EP = 1.5
PATTE_HAUT = 30  # de l’axe au dessous du pli
PATTE_BORD, PATTE_AUTOUR = 8, 14  # au-delà du trou du ressort ; à droite et au-dessous de l’axe

# --- Le contact « débrayée » : micro-rupteur MS12L --------------------------------
# Plan du fabricant : corps 27,8 × 15,9 × 10,3, deux trous Ø 3,1 à 22,2 et
# 10,3 l’un de l’autre ; la lame agit à 2,1 mm du corps et s’en écarte de
# 7,6 mm à son bout (54,1 mm) quand rien ne la pousse. Longueur des cosses
# estimée.
CONTACT_CORPS = (15.9, 27.8, 10.3)  # u, v, d : debout, la lame du côté de l’axe
CONTACT_TROU = 3.1
CONTACT_TROUS = ((13.1, 2.8), (2.8, 25.0))  # depuis le bord gauche et le bas du corps
CONTACT_COSSE = 8
CONTACT_D = 0.5  # une rondelle sous le corps à chaque vis : la lame passe devant le berceau
CONTACT_V = 26  # du bas de la boîte au bas du corps : l’oreille levée passe dessous
CHARNIERE = 17  # du bas du corps à la charnière de la lame
LAME_EP, LAME_LARGEUR = 0.6, 4.3
LAME_COUPEE = 32  # de la charnière au bout, une fois coupée (54,1 d’origine)
LAME_AGIT = 2.1  # du corps à la face extérieure de la lame quand le contact agit
LAME_LIBRE = math.asin(7.6 / 54.1)
POUSSOIR = 12  # de la charnière au poussoir
CONTACT_COURSE = 3  # le contact agit quand le pignon est monté d’autant


# --- La cinématique -------------------------------------------------------------

@dataclass(frozen=True)
class Pose:
    """Le mécanisme à un moment : `levier` est l’angle dont on a levé le
    levier, `berceau` celui dont le berceau a pivoté, `lame` l’écart de la lame
    du contact à sa position d’action (0 ou moins : le contact est actionné)."""
    levier: float
    berceau: float
    lame: float

    @property
    def contact_actionne(self) -> bool:
        return self.lame <= 1e-6


@dataclass(frozen=True)
class Mecanisme:
    """Les points du mécanisme dans la boîte (u, v), placés depuis le moteur."""
    u_moteur: float  # bord gauche du codeur
    u_bout: float  # bout droit du réducteur
    u_arbre: float  # axe de sortie
    v_arbre: float
    demi_reducteur: float  # demi-hauteur du réducteur

    @property
    def pivot(self) -> tuple[float, float]:
        return self.u_moteur - PIVOT_AVANT_MOTEUR, self.v_arbre

    @property
    def axe(self) -> tuple[float, float]:
        return self.u_bout + AXE_PLACE[0], self.v_arbre + AXE_PLACE[1]

    @property
    def guide(self) -> tuple[float, float]:
        return self.u_bout + GUIDE[0], self.v_arbre + GUIDE[1]

    @property
    def vis_moteur(self) -> list[tuple[float, float]]:
        """Les quatre vis M3, dans la face du réducteur."""
        return [(self.u_bout - bout, self.v_arbre + s * (self.demi_reducteur - VIS_MOTEUR_BORD))
                for bout in VIS_MOTEUR_BOUT for s in (-1, 1)]

    def teton(self, levier: float) -> tuple[float, float]:
        """Le milieu du téton : sous l’axe au repos, vers la droite et vers le
        haut quand on lève le levier."""
        return (self.axe[0] + RAYON_MANIVELLE * math.sin(levier),
                self.axe[1] - RAYON_MANIVELLE * math.cos(levier))

    @property
    def _bas_lumiere(self) -> float:
        """Du pivot à la lumière du téton (droite, horizontale au repos)."""
        return AXE_PLACE[1] - RAYON_MANIVELLE

    def berceau(self, levier: float) -> float:
        """L’angle du berceau : sa lumière passe par le téton."""
        x, z = (t - p for t, p in zip(self.teton(levier), self.pivot))
        return math.atan2(z, x) - math.asin(self._bas_lumiere / math.hypot(x, z))

    def montee(self, levier: float) -> float:
        """Ce dont le pignon est monté."""
        return (self.u_arbre - self.pivot[0]) * math.sin(self.berceau(levier))

    def _levier_pour(self, montee: float) -> float:
        bas, haut = 0.0, math.pi / 2
        for _ in range(60):
            milieu = (bas + haut) / 2
            bas, haut = (milieu, haut) if self.montee(milieu) < montee else (bas, milieu)
        return haut

    @functools.cached_property
    def levier_leve(self) -> float:
        """L’angle du levier en butée, pignon sorti."""
        return self._levier_pour(COURSE_PIGNON)

    @functools.cached_property
    def berceau_leve(self) -> float:
        return self.berceau(self.levier_leve)

    @functools.cached_property
    def lumiere(self) -> tuple[tuple[float, float], tuple[float, float]]:
        """Les milieux des deux bouts de la lumière du berceau, au repos."""
        def bout(levier):
            return math.sqrt(math.dist(self.pivot, self.teton(levier)) ** 2 - self._bas_lumiere ** 2)
        v = self.pivot[1] + self._bas_lumiere
        return (self.pivot[0] + bout(0), v), (self.pivot[0] + bout(self.levier_leve), v)

    @property
    def lumiere_guide(self) -> tuple[tuple[float, float], tuple[float, float]]:
        """Les milieux des deux bouts de la lumière de la vis de guidage."""
        u, v = self.guide
        return (u, v - (u - self.pivot[0]) * math.sin(self.berceau_leve)), (u, v)

    @functools.cached_property
    def contact(self) -> tuple[float, float]:
        """Le coin bas gauche du corps du contact."""
        u, _ = self.teton(self._levier_pour(CONTACT_COURSE))
        return round(u + TETON / 2 + LAME_AGIT), CONTACT_V

    @property
    def trous_contact(self) -> list[tuple[float, float]]:
        u, v = self.contact
        return [(u + a, v + b) for a, b in CONTACT_TROUS]

    @property
    def charniere(self) -> tuple[float, float]:
        u, v = self.contact
        return u - LAME_AGIT, v + CHARNIERE

    @property
    def droite(self) -> float:
        """Le bord droit du mécanisme, cosses du contact comprises."""
        return self.contact[0] + CONTACT_CORPS[0] + CONTACT_COSSE

    def _lame(self, levier: float) -> float:
        (hu, hv), (tu, tv) = self.charniere, self.teton(levier)

        def jeu(a):  # du téton à la face de la lame
            return -(tu - hu) * math.cos(a) + (tv - hv) * math.sin(a) - TETON / 2

        if jeu(LAME_LIBRE) >= 0:
            return LAME_LIBRE
        bas, haut = -0.2, LAME_LIBRE
        for _ in range(60):
            milieu = (bas + haut) / 2
            bas, haut = (milieu, haut) if jeu(milieu) >= 0 else (bas, milieu)
        return bas

    def pose(self, debrayage: float) -> Pose:
        """Le mécanisme, du repos (0, embrayé) à la butée (1, débrayé)."""
        levier = debrayage * self.levier_leve
        return Pose(levier, self.berceau(levier), self._lame(levier))

    # Les contours que les plans cotent.

    @property
    def contour_berceau(self) -> dict[str, float]:
        """Les bords du berceau au repos : le coude est au-dessus de l’oreille."""
        bas = self.v_arbre - self.demi_reducteur
        return {"gauche": self.pivot[0] - BERCEAU_BORD, "coude": self.u_bout + BERCEAU_APRES_REDUCTEUR,
                "droite": math.ceil(self.lumiere[1][0] + TETON / 2 + OREILLE_BORD),
                "bas": bas, "oreille": bas + OREILLE, "haut": self.v_arbre + self.demi_reducteur}

    @property
    def fenetre(self) -> tuple[float, float, float, float]:
        """(u0, u1, v0, v1) de la fenêtre de la platine, derrière le
        réducteur : l’arbre et les têtes des vis du moteur (Ø 5,5) y montent,
        1 mm autour."""
        us, vs = zip(*self.vis_moteur)
        monte = (max(us) - self.pivot[0]) * math.sin(self.berceau_leve)
        return (math.floor(min(us) - 3.75), math.ceil(max(us) + 3.75),
                math.floor(min(vs) - 3.75), math.ceil(max(vs) + 3.75 + monte))

    @property
    def contour_patte(self) -> tuple[float, float, float, float]:
        u, v = self.axe
        return (u - LEVIER_QUEUE - PATTE_BORD, u + PATTE_AUTOUR,
                v - PATTE_AUTOUR, v + PATTE_HAUT + PATTE_EP)

    def accroches(self, levier: float) -> tuple[tuple[float, float], tuple[float, float]]:
        """Où tirent les deux boucles : le bord du trou du levier, le dessus
        du pli de la patte, à ASSISE près."""
        centre = _polaire(self.axe, LEVIER_QUEUE, math.pi + levier)
        haut = self.axe[0] - LEVIER_QUEUE, self.axe[1] + PATTE_HAUT + PATTE_EP + ASSISE
        angle = math.atan2(haut[1] - centre[1], haut[0] - centre[0])
        return _polaire(centre, TROU_RESSORT / 2 - ASSISE, angle), haut

    def longueur_ressort(self, levier: float) -> float:
        """D’une boucle à l’autre, par l’intérieur."""
        return math.dist(*self.accroches(levier))


def force_ressort(longueur: float) -> float:
    """En newtons."""
    return RESSORT_PRECHARGE + RESSORT_RAIDEUR * (longueur - RESSORT_VIDE)


def _polaire(centre, rayon, angle) -> tuple[float, float]:
    return centre[0] + rayon * math.cos(angle), centre[1] + rayon * math.sin(angle)


# --- Les formes -----------------------------------------------------------------

V = FreeCAD.Vector


@dataclass(frozen=True)
class Repere:
    """Les cotes de la boîte (u, v, d) dans le modèle (x, y, z)."""
    x: float  # la paroi de gauche
    z: float  # la paroi du bas
    y: float  # la face avant de la platine

    def point(self, u, v, d=0.0) -> FreeCAD.Vector:
        return V(self.x + u, self.y - d, self.z + v)

    def cylindre(self, centre, d0, d1, diametre) -> Part.Shape:
        return Part.makeCylinder(diametre / 2, d1 - d0, self.point(*centre, d1), V(0, 1, 0))

    def pave(self, u0, u1, v0, v1, d0, d1) -> Part.Shape:
        return Part.makeBox(u1 - u0, d1 - d0, v1 - v0, self.point(u0, v0, d1))

    def oblong(self, a, b, d0, d1, largeur) -> Part.Shape:
        """Une barre (ou un trou) à bouts ronds, de a à b."""
        demi = largeur / 2
        barre = self.pave(a[0], a[0] + math.dist(a, b), a[1] - demi, a[1] + demi, d0, d1)
        barre = self.tourner(barre, a, math.atan2(b[1] - a[1], b[0] - a[0]))
        return barre.fuse([self.cylindre(a, d0, d1, largeur),
                           self.cylindre(b, d0, d1, largeur)]).removeSplitter()

    def tourner(self, forme, centre, angle) -> Part.Shape:
        """Autour de l’axe qui passe en (u, v), de la droite vers le haut."""
        forme = forme.copy()
        if angle:
            forme.rotate(self.point(*centre), V(0, -1, 0), math.degrees(angle))
        return forme


def percer_platine(r: Repere, m: Mecanisme, platine: Part.Shape, epaisseur: float) -> Part.Shape:
    """La fenêtre, le pivot, la vis de guidage, le bout de l’axe et les deux
    vis du contact."""
    d = (-epaisseur - 1, 1)
    trous = [(m.pivot, TROU_M4), (m.guide, TROU_M4), (m.axe, TROU_AXE_PLATINE),
             *((p, TROU_M3) for p in m.trous_contact)]
    return platine.cut([r.pave(*m.fenetre, *d), *(r.cylindre(p, *d, diametre) for p, diametre in trous)])


def berceau(r: Repere, m: Mecanisme, pose: Pose) -> Part.Shape:
    c, d = m.contour_berceau, (0, BERCEAU_EP)
    forme = r.pave(c["gauche"], c["coude"], c["bas"], c["haut"], *d).fuse(
        r.pave(c["gauche"], c["droite"], c["bas"], c["oreille"], *d)).removeSplitter()
    d = (-1, BERCEAU_EP + 1)
    forme = forme.cut([r.cylindre(m.pivot, *d, TROU_M4),
                       r.cylindre((m.u_arbre, m.v_arbre), *d, TROU_ARBRE_BERCEAU),
                       *(r.cylindre(p, *d, TROU_M3) for p in m.vis_moteur),
                       r.oblong(*m.lumiere_guide, *d, LUMIERE_GUIDE),
                       r.oblong(*m.lumiere, *d, TETON + 0.2)])
    return r.tourner(forme, m.pivot, pose.berceau)


def _trous_moyeu(r: Repere, m: Mecanisme, d0, d1, diametre=TROU_M3) -> list[Part.Shape]:
    return [r.cylindre(p, d0, d1, diametre) for p in points_moyeu(m, 0)]


def points_moyeu(m: Mecanisme, levier: float) -> list[tuple[float, float]]:
    """Les trois vis M3 qui tiennent une tôle sur son moyeu."""
    return [_polaire(m.axe, MOYEU_CERCLE / 2, math.radians(a) + levier) for a in MOYEU_VIS]


def manivelle(r: Repere, m: Mecanisme, pose: Pose) -> Part.Shape:
    """Un disque autour de l’axe, un bras vers le téton."""
    d = (MANIVELLE_D, MANIVELLE_D + MANIVELLE_EP)
    forme = r.cylindre(m.axe, *d, 2 * MANIVELLE_DISQUE).fuse(
        r.oblong(m.axe, m.teton(0), *d, 2 * MANIVELLE_BOUT)).removeSplitter()
    d = (d[0] - 1, d[1] + 1)
    forme = forme.cut([r.cylindre(m.axe, *d, TROU_AXE_TOLE), r.cylindre(m.teton(0), *d, TROU_M4),
                       *_trous_moyeu(r, m, *d)])
    return r.tourner(forme, m.axe, pose.levier)


def moyeu(r: Repere, m: Mecanisme, pose: Pose, d: float, sens: int) -> Part.Shape:
    """Le moyeu, la face de sa collerette en d ; son fût vers le couvercle
    (sens 1) ou vers la platine (−1)."""
    grand, ep, petit, fut = MOYEU

    def vers(a, b):
        return sorted((d + sens * a, d + sens * b))

    forme = r.cylindre(m.axe, *vers(0, ep), grand).fuse(
        r.cylindre(m.axe, *vers(0, ep + fut), petit)).removeSplitter()
    forme = forme.cut([r.cylindre(m.axe, *vers(-1, ep + fut + 1), AXE),
                       *_trous_moyeu(r, m, *vers(-1, ep + 1), MOYEU_TARAUDAGE)])
    return r.tourner(forme, m.axe, pose.levier)


def levier(r: Repere, m: Mecanisme, pose: Pose, d: float) -> Part.Shape:
    """Une barre à bouts ronds, horizontale au repos : la poignée à droite, la
    queue et le trou du ressort à gauche, un disque vissé sur le moyeu."""
    u, v = m.axe
    queue, dd = (u - LEVIER_QUEUE, v), (d, d + LEVIER_EP)
    forme = r.oblong(queue, (u + LEVIER_POIGNEE, v), *dd, LEVIER_LARGEUR).fuse(
        r.cylindre(m.axe, *dd, 2 * LEVIER_DISQUE)).removeSplitter()
    dd = (d - 1, d + LEVIER_EP + 1)
    forme = forme.cut([r.cylindre(m.axe, *dd, TROU_AXE_TOLE), r.cylindre(queue, *dd, TROU_RESSORT),
                       *_trous_moyeu(r, m, *dd)])
    return r.tourner(forme, m.axe, pose.levier)


def bague(r: Repere, m: Mecanisme, d_chapeau: float) -> Part.Shape:
    """Juste sous le chapeau du presse-étoupe, dans la boîte."""
    diametre, largeur = BAGUE
    d1 = d_chapeau - JEU_BAGUE
    return r.cylindre(m.axe, d1 - largeur, d1, diametre).cut(
        r.cylindre(m.axe, d1 - largeur - 1, d1 + 1, AXE))


def presse_etoupe(r: Repere, m: Mecanisme, d_dedans: float, paroi: float) -> Part.Shape:
    """Chapeau et corps dans la boîte, filetage à travers le couvercle et la
    patte, écrou dehors."""
    diametre, saillie = PRESSE_LEVIER
    d_ecrou = d_dedans + paroi + PATTE_EP
    bouts = (d_dedans - saillie, d_ecrou + ECROU_PRESSE[1])
    forme = r.cylindre(m.axe, bouts[0], d_dedans, diametre).fuse([
        r.cylindre(m.axe, d_dedans, d_dedans + FILETAGE[1], FILETAGE[0]),
        r.cylindre(m.axe, d_ecrou, bouts[1], ECROU_PRESSE[0])]).removeSplitter()
    return forme.cut(r.cylindre(m.axe, bouts[0] - 1, bouts[1] + 1, AXE))


_BOUCLE = (RESSORT_DIAMETRE - RESSORT_FIL) / 2  # rayon moyen d’une boucle
_CREUX = _BOUCLE - RESSORT_FIL / 2  # son rayon intérieur
# Dans le pli de la patte, la matière que la boucle entoure va de PLI_AVANT
# devant le milieu du ressort à PLI_AVANT derrière, où commence le trou.
PLI_AVANT = 1.6
TROU_PLI = PLI_AVANT + TROU_RESSORT / 2


def patte(r: Repere, m: Mecanisme, d: float, d_ressort: float) -> Part.Shape:
    """Une tôle à plat sur le couvercle, pliée vers l’avant en haut : le
    ressort s’accroche dans le trou du pli, au-dessus de la queue du levier."""
    u0, u1, v0, v1 = m.contour_patte
    forme = r.pave(u0, u1, v0, v1, d, d + PATTE_EP).fuse(
        r.pave(u0, u1, v1 - PATTE_EP, v1, d, d_ressort + PLI_AVANT)).removeSplitter()
    trou = Part.makeCylinder(TROU_RESSORT / 2, PATTE_EP + 2,
                             r.point(m.axe[0] - LEVIER_QUEUE, v1 - PATTE_EP - 1, d_ressort - TROU_PLI),
                             V(0, 0, 1))
    return forme.cut([r.cylindre(m.axe, d - 1, d + PATTE_EP + 1, PERCAGE_LEVIER), trou])


def ressort(r: Repere, m: Mecanisme, pose: Pose, d: float) -> Part.Shape:
    """Le ressort de traction tendu entre ses deux accroches : ses spires (un
    anneau par tour) et une boucle à chaque bout."""
    bas, haut = m.accroches(pose.levier)
    longueur = math.dist(bas, haut)
    axe = V((haut[0] - bas[0]) / longueur, 0, (haut[1] - bas[1]) / longueur)
    origine, travers, fil = r.point(*bas, d), V(axe.z, 0, -axe.x), RESSORT_FIL / 2
    boucles = [Part.makeTorus(_BOUCLE, fil, origine + axe * s, travers)
               for s in (_CREUX, longueur - _CREUX)]
    debut = 2 * _CREUX + 2 * RESSORT_FIL
    pas = (longueur - 2 * debut) / (SPIRES - 1)
    return Part.makeCompound([*boucles, *(Part.makeTorus(_BOUCLE, fil, origine + axe * (debut + i * pas), axe)
                                          for i in range(SPIRES))])


def contact(r: Repere, m: Mecanisme, pose: Pose) -> Part.Shape:
    """Le micro-rupteur debout à droite de l’axe, sa lame coupée du côté du
    téton, ses trois cosses à droite."""
    (u, v), (large, haut, ep) = m.contact, CONTACT_CORPS
    d = (CONTACT_D, CONTACT_D + ep)
    milieu = sum(d) / 2
    hu, hv = m.charniere
    largeur = (milieu - LAME_LARGEUR / 2, milieu + LAME_LARGEUR / 2)
    cosses = [r.pave(u + large, u + large + CONTACT_COSSE, v + h, v + h + 0.8, milieu - 2.4, milieu + 2.4)
              for h in (4, 14, 23)]
    charniere = r.pave(hu, u, hv, hv + 1.5, *largeur)
    corps = r.pave(u, u + large, v, v + haut, *d).fuse([*cosses, charniere]).removeSplitter().cut(
        [r.cylindre(p, d[0] - 1, d[1] + 1, CONTACT_TROU) for p in m.trous_contact])
    # La lame pend de sa charnière ; libre, son bout s’écarte du corps.
    lame = r.tourner(r.pave(hu, hu + LAME_EP, hv - LAME_COUPEE, hv, *largeur), (hu, hv), -pose.lame)
    return Part.makeCompound([corps, lame])
