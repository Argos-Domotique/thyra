"""Le boîtier électronique de la porte, sa motorisation, le débrayage et les
capteurs de position.

Même repère que porte/modele.py (mm) : x le long du passage, y du côté protégé
(y < 0) vers le mur, z vers le haut ; dessiné rangé à droite, le miroir est
fait par modele.py.

Le boîtier est une boîte étanche du commerce (Gewiss GW 44 208), posée contre la
face protégée du cadre, au-dessus du passage, à la limite entre le passage et
la zone de rangement. Dedans, sur une platine adaptatrice en aluminium
vissée dans les plots du fond par des cales : le motoréducteur JGY-370 (vis sans fin, codeur à effet Hall) sur son berceau,
l’électronique (porte/carte.py : la carte principale, la carte de la réserve et
le chargeur) et le contact « débrayée ». L’arbre traverse le fond de la boîte,
le capot et le U du haut par des lumières, et porte le pignon qui engrène la
crémaillère du vantail. Le levier de débrayage soulève le moteur, l’arbre et le
pignon de DEBATTEMENT_DEBRAYAGE (porte/debrayage.py) : le pignon sort de la
crémaillère. Le joint à lèvre, enfilé sur l’arbre contre le dehors du fond,
monte avec lui et couvre toujours la lumière du fond ; une mousse collée sur le
capot l’y presse. Deux
capteurs reed tiennent sous le U, chacun vissé sur une patte, l’aimant est
collé sur le vantail. Deux presse-étoupes sous la boîte font entrer le câble du
bus (12 V, 0 V, A, B) et le câble des capteurs. Une équerre, le support du boîtier, porte la boîte sur
le dessus du U.

Chaque trou à percer dans la boîte ou son couvercle est un Percage, qui dit
aussi ce qui le garde étanche : les plans (porte/planches.py) les cotent.

Les cotes du moteur sont approximatives (fiches des vendeurs) : à relever à
l’essai (version essai-porte). Celles de l’électronique ont leur source dans
porte/carte.py.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import FreeCAD
import Part

from parametres import MARGE_BOITIER
from porte import carte, debrayage
from porte.debrayage import Mecanisme, Pose, Repere
from porte.piece import Collecte, Emplacement, boite, emplacement

GROUPES = ("Boîtier", "Motorisation", "Électronique", "Capteurs")

TECHNOPOLYMERE = "Technopolymère gris (boîte Gewiss)"
ACIER = "Acier"
INOX = "Acier inoxydable"
NBR = "NBR"
EPOXY = carte.EPOXY
ABS = "ABS"
PBT = "PBT chargé de verre, noir"
POLYCARBONATE = "Polycarbonate translucide"
ALU_TOLE = "Aluminium 5754, tôle"
POLYAMIDE = "Polyamide (presse-étoupe)"
MOUSSE = "Mousse EPDM adhésive"

# L’engrenage : crémaillère et pignon de module 1, flancs à 20°.
MODULE = 1.0
ANGLE_PRESSION = math.radians(20)
DENTS_PIGNON = 20
RAYON_PRIMITIF = MODULE * DENTS_PIGNON / 2
RAYON_TETE = RAYON_PRIMITIF + MODULE
RAYON_PIED = RAYON_PRIMITIF - 1.25 * MODULE
LARGEUR_PIGNON = 8
ARBRE = 8  # diamètre de l’arbre du pignon
# La crémaillère dépasse l’axe du pignon d’au moins cette longueur aux deux
# bouts de la course : le rayon de tête du pignon (11 mm) et plus d’une dent.
MARGE_ENGRENEMENT = 15
# Le levier soulève le pignon de plus que la hauteur d’une dent (2,25 mm).
DEBATTEMENT_DEBRAYAGE = debrayage.COURSE_PIGNON
JEU_PIGNON = 3  # entre le pignon (débrayé compris) et le U ou le capot

# La boîte : Gewiss GW 44 208, IP56. Cotes (mm) de la fiche du fabricant
# (« Product Data Sheet GW44208 » : 254 × 200 × 98 dehors, 240 × 190 × 90
# dedans, couvercle de 28) et, pour le reste, de son modèle 3D :
# https://www.gewiss.com/ww/en/products/product.1000002.1000088.GW44208
# https://www.gewiss.com/content/dam/gwdam/FILE/ZXF/gw44_lc_240-190-90.stp
# Dessinée à parois droites : dehors à leur plus large, dedans à leur plus
# étroit (elles ont 1 à 2 mm de dépouille). Les cotes en (x, z) partent du
# milieu de la boîte, la profondeur du dehors de son fond, pieds non compris.
BOITE_EP = 3  # parois du corps, dépouille comprise
CORPS = (250, 196, 70)  # sans la collerette du couvercle
COUVERCLE = (254, 200, 28)  # sa collerette, qui couvre le bord du corps
COLLERETTE, RECOUVREMENT = 7.4, 2  # sa hauteur ; ce qu’elle couvre du corps
COUVERCLE_HAUT, COUVERCLE_DEDANS = (244.3, 190.1), (238.6, 184.4)  # au-dessus de la collerette
FOND_EP, COUVERCLE_EP, PIEDS = 2.4, 2.5, 2
# Une colonne par coin reçoit une vis du couvercle : elles commencent là.
COLONNES_CORPS, COLONNES_COUVERCLE = (102.8, 75.8), (100, 73)
# Au fond, dedans : quatre nervures, douze plots à avant-trou (Ø 2,6 en haut,
# 2,1 au fond) et, dehors, huit pieds.
NERVURES, NERVURE_LARGEUR, NERVURE_HAUTEUR = (30, 27.5), 6, 7.8  # en x = ±, en z = ±
PLOT_HAUTEUR, PLOT_DIAMETRE, PLOT_TROU = 10.8, 6.6, 2.3


def _quatre(*places) -> tuple[tuple[float, float], ...]:
    """Chaque place et ses symétriques, de part et d’autre du milieu."""
    return tuple((sx * x, sz * z) for x, z in places for sx in (-1, 1) for sz in (-1, 1))


PLOTS = _quatre((50, 78.5), (30, 78.5), (108.5, 27.5))
PIED_DIAMETRE, PLACES_PIEDS = 7, _quatre((30, 89), (116, 27.5))
# Du coin bas gauche du corps à l’origine des cotes (u, v) : le coin intérieur
# du couvercle, plus étroit que le corps.
COIN = tuple((c - d) / 2 for c, d in zip(CORPS, COUVERCLE_DEDANS))
# Elle est écartée du capot pour loger le joint à lèvre et la mousse qui le
# presse contre le fond ; ses pieds sont dans cet écart.
JOINT_DIAMETRE, JOINT_EP = 22, 7
MOUSSE_EP, MOUSSE_SERREE = 3, 2  # achetée ; une fois la boîte posée
MOUSSE_COTE = 30  # carré, sous tout le chemin du joint
ECART_BOITE = JOINT_EP + MOUSSE_SERREE
JEU_ARBRE = 0.5  # autour de l’arbre, dans la lumière du fond
# La platine : une cale (entretoise M3 × 10) entre elle et chacun des quatre
# plots où elle se visse (M3 × 20, qui taraude l’avant-trou). Elle passe ainsi
# au-dessus des têtes de vis du support, et laisse la place de l’accouplement
# entre le réducteur et le fond. Ces quatre plots sont les seuls que ni le
# berceau ni les cartes ne couvrent : la platine équipée se visse par devant.
PLATINE_EP = 3
CALE_PLATINE = 10
PLOTS_PLATINE = ((-50, 78.5), (50, 78.5), (-108.5, -27.5), (108.5, -27.5))
PLATINE_DEMI, PLATINE_BAS, PLATINE_HAUT = 113, -88, 84  # du milieu de la boîte à ses bords
JEU_COLONNE = 2.5  # ses coins sont coupés autour des colonnes
# Son coin bas droit l’est plus : les écrous des presse-étoupes y sont.
ENCOCHE_PRESSES = (74.5, -66)
# Le support du boîtier : équerre en tôle d’aluminium pliée, son aile basse
# vissée sur le dessus du U, son aile haute contre le fond de la boîte (vissée
# par les trous de fixation du fond). Il tient au-dessus du passage, à
# SUPPORT_BORD du bord de la boîte, et s’arrête avant le capot.
SUPPORT_EP = 3
SUPPORT_LARGEUR = 80
SUPPORT_HAUTEUR = 60  # de l’aile haute, depuis le dessus du U
SUPPORT_BORD = 14  # au-delà des pieds de la boîte
# Ses quatre vis dans le fond : de ses côtés ; du dessus du U. Elles tombent
# entre les nervures.
VIS_SUPPORT_BORD, VIS_SUPPORT_Z = 15, (16, 52)
PERCAGE_M4 = 4.5
# L’arbre est au-dessus de la limite entre le passage et le capot : le moteur,
# poussé vers la droite de la boîte, laisse au support toute sa largeur.
DECALAGE_MOTEUR = 40
# Tout le contenu est décalé d’autant vers la droite : les deux plots de côté
# restent à découvert, entre les cartes et les parois.
DECALAGE_CONTENU = 3.5

# Motoréducteur JGY-370, couché le long du passage : codeur, moteur, réducteur ;
# l’arbre de sortie sort du réducteur vers le mur.
CODEUR_DIAMETRE, CODEUR_LONG = 26, 10
MOTEUR_DIAMETRE, MOTEUR_LONG = 24.4, 31
REDUCTEUR = (46, 32, 25)  # x, z, y
ARBRE_DEPUIS_BOUT = 12  # de l’axe de sortie au bout du réducteur
AXE_MOTEUR_Y = 14  # de la face du réducteur à l’axe du moteur
# L’accouplement rigide, de la sortie du réducteur à l’arbre : diamètre et
# longueur (page du vendeur).
ACCOUPLEMENT, SORTIE_MOTEUR, JEU_ACCOUPLEMENT = (14, 25), 6, 0.5

BOUTON_DIAMETRE, BOUTON_SAILLIE = 16, 10
LED_DIAMETRE, LED_SAILLIE = 8, 6
COMMANDES_HAUT = 14  # du bouton et de la LED au haut de la boîte : au-dessus des cartes
# Presse-étoupes M16 sous la boîte : écrou-chapeau dehors, perçage de passage.
PRESSE_ETOUPE = "M16"
PERCAGE_PRESSE_ETOUPE = 16.5
PRESSE_ETOUPE_DIAMETRE, PRESSE_ETOUPE_SAILLIE = 22, 20
PRESSE_AVANT_COLONNE = 14  # de leur axe à la colonne du coin : la place de l’écrou, dedans
FACES = ("fond", "couvercle", "dessous")

# Capteurs de position : Littelfuse 59140-010 (reed à contact travail, étanche
# IP67, câble de 300 mm) et son aimant, le Littelfuse 57140-000, dans le même
# boîtier à bride. Cotes de la fiche du fabricant, « 59140 Series, Miniature
# Flange Mount Sensor », révision du 20 septembre 2023 (± 0,25 mm) :
# https://static.mercateo.com/45/46120173547f4560a0f07fe7c8fbf31a/pdf/59140010en.pdf
CAPTEUR = (23, 6, 14)  # x, y (épaisseur), z
CORPS_CAPTEUR = 7.5  # hauteur du corps ; en dessous, la bride
BRIDE_EP = 3
TROU_BRIDE = (3.81, 3.2)  # trou oblong : le long de x, de haut en bas (vis M3)
ENTRAXE_BRIDE, AXE_BRIDE = 14, 11  # entre les deux trous ; du haut du corps à leur axe
# Distance de détection avec le 57140 : la fiche garantit 6,8 mm (moyenne
# 10,4 mm dans la révision de 2019) et un relâchement à 19 mm au plus, pour la
# sensibilité S à contact travail. Le 59140-010 est un ancien numéro : les
# distributeurs lui donnent 10,4 mm, celle de la sensibilité S.
PORTEE_REED = 6.8
# Les fils du capteur (fiche : 300 ± 10 mm).
FILS_CAPTEUR = 290
# Les deux boîtiers, corps en haut, sont à CAPTEUR_SOUS_U sous le U (l’aimant
# passe sous les patins). Le capteur est derrière une patte en tôle (PATTE_EP)
# rivetée contre la face avant de l’aile avant du U : il affleure cette face et
# s’approche de l’aimant. Deux rivets aveugles par patte, à RIVET_PATTE_X du
# milieu et RIVET_PATTE_HAUT au-dessus du bas du U (leur bulbe tient au-dessus
# des patins ; des écrous dans le U seraient hors d’atteinte, vantail en place)
# et deux vis M3 par capteur, dans sa bride, rondelle et écrou frein du côté du
# vantail.
CAPTEUR_SOUS_U = 2
PATTE_EP = 1.5
PATTE_LARGEUR, PATTE_DEPASSE = 28, (1, 26)  # sous le capteur ; au-dessus du bas du U
PERCAGE_M3 = 3.5
PERCAGE_RIVET = 4.9
RIVET_PATTE_X, RIVET_PATTE_HAUT = 9, 20
VIS_PLATINE, CALES_PLATINE = "vis de la platine", "cales de la platine"
VIS_BERCEAU, RONDELLES_BERCEAU = "vis du berceau", "rondelles du berceau"
ECROUS_BERCEAU, VIS_MOTEUR = "écrous du berceau", "vis du moteur"
VIS_MOYEUX, VIS_TETON, ECROU_TETON = "vis des moyeux", "téton", "écrou du téton"
VIS_CONTACT, RONDELLES_CONTACT = "vis du contact", "rondelles du contact"
ECROUS_CONTACT = "écrous du contact"
RIVETS_PATTES = "rivets des pattes des capteurs"
VIS_CAPTEURS, ECROUS_CAPTEURS = "vis des capteurs", "écrous des capteurs"
RONDELLES_CAPTEURS = "rondelles des capteurs"
AIMANT_DEPUIS_BORD = 15  # du bord arrière du vantail au milieu de l’aimant


class BoiteTropPetite(ValueError):
    """La boîte ne loge pas le besoin."""


@dataclass(frozen=True)
class Boite:
    """La boîte du commerce, cotes hors tout (mm), pieds et couvercle compris :
    largeur le long du passage, hauteur, profondeur."""
    reference: str
    largeur: int
    hauteur: int
    profondeur: int
    indice: str  # d’étanchéité, annoncé
    source: str

    def interieur(self) -> tuple[float, float, float]:
        """Au plus étroit (dans le couvercle), du fond au couvercle ; les quatre
        colonnes des coins en plus."""
        return (*COUVERCLE_DEDANS, self.profondeur - PIEDS - FOND_EP - COUVERCLE_EP)

    def verifier(self, besoin: tuple[float, float, float]) -> None:
        """Refuse un besoin (largeur, hauteur, profondeur intérieures, marges
        comprises) que la boîte ne loge pas."""
        if any(d < b for d, b in zip(self.interieur(), besoin)):
            raise BoiteTropPetite(
                f"intérieur de {' × '.join(f'{b:g}' for b in besoin)} mm : la boîte "
                f"{self.reference} ne le loge pas")


# La taille au-dessous, le GW 44 207 (190 × 140 × 70 dedans), est trop petite.
BOITE = Boite("GW 44 208", *COUVERCLE[:2], 98, "IP56",
              "https://www.gewiss.com/ww/en/products/product.1000002.1000088.GW44208")


@dataclass(frozen=True)
class Percage:
    """Un trou à percer dans la boîte (fond ou dessous) ou dans son
    couvercle, dans le repère du modèle : sur le fond et le couvercle, x et z
    de son axe (h = z) ; sur le dessous, x et y (h = y). Rond, ou allongé vers
    le haut de `course_mm` (la lumière de l’arbre, qui monte)."""
    nom: str
    face: str  # fond, couvercle ou dessous
    x_mm: float
    h_mm: float
    diametre_mm: float
    etancheite: str  # la pièce ou le joint qui ferme ce trou à l’eau
    course_mm: float = 0


@dataclass(frozen=True)
class Boitier:
    """Ce que le boîtier rend au modèle : la boîte et ses perçages."""
    boite: Boite
    percages: tuple[Percage, ...]
    fixations: dict[str, list[Emplacement]]  # visserie de la platine, des capteurs et du débrayage
    appuis: dict[str, str]  # chaque capteur, sur sa patte
    mecanisme: Mecanisme


# Le contenu de la boîte, en cotes intérieures (u le long de x depuis la paroi
# gauche du couvercle, v le long de z depuis sa paroi du bas) : moteur et débrayage en bas,
# l’électronique au-dessus ; MARGE_BOITIER autour de chacun.
MOTEUR_LONGUEUR = CODEUR_LONG + MOTEUR_LONG + REDUCTEUR[0]
VOLUME_ELECTRONIQUE = carte.volume(MARGE_BOITIER)  # largeur, hauteur, profondeur (mm)


def _mecanisme(u0: float) -> Mecanisme:
    """Le débrayage, le contenu commençant en u0."""
    u_moteur = u0 + DECALAGE_MOTEUR
    u_bout = u_moteur + MOTEUR_LONGUEUR
    return Mecanisme(u_moteur, u_bout, u_bout - ARBRE_DEPUIS_BOUT, MARGE_BOITIER + REDUCTEUR[1] / 2,
                     REDUCTEUR[1] / 2)


BLOC_LARGEUR = max(_mecanisme(0).droite, VOLUME_ELECTRONIQUE[0])
BLOC_HAUTEUR = debrayage.HAUTEUR + MARGE_BOITIER + VOLUME_ELECTRONIQUE[1]
PROFONDEUR_CONTENU = max(debrayage.BERCEAU_EP + AXE_MOTEUR_Y + CODEUR_DIAMETRE / 2,
                         debrayage.BERCEAU_EP + REDUCTEUR[2], VOLUME_ELECTRONIQUE[2])
BESOIN = (BLOC_LARGEUR + 2 * MARGE_BOITIER, BLOC_HAUTEUR + 2 * MARGE_BOITIER,
          PLOT_HAUTEUR + CALE_PLATINE + PLATINE_EP + PROFONDEUR_CONTENU + MARGE_BOITIER)


def _cylindre_y(x, z, y0, y1, diametre) -> Part.Shape:
    return Part.makeCylinder(diametre / 2, y1 - y0, FreeCAD.Vector(x, y0, z),
                             FreeCAD.Vector(0, 1, 0))


def _autour(xc, zc, cotes, y0, y1) -> Part.Shape:
    """Un pavé de (largeur, hauteur) autour du milieu de la boîte."""
    return boite(xc - cotes[0] / 2, xc + cotes[0] / 2, y0, y1, zc - cotes[1] / 2, zc + cotes[1] / 2)


def _colonnes(xc, zc, depuis, dehors, y0, y1) -> list[Part.Shape]:
    """Les quatre colonnes des coins, de `depuis` au dehors de la paroi."""
    (x0, z0), (x1, z1) = depuis, (c / 2 for c in dehors[:2])
    return [boite(*sorted((xc + sx * x0, xc + sx * x1)), y0, y1, *sorted((zc + sz * z0, zc + sz * z1)))
            for sx in (-1, 1) for sz in (-1, 1)]


def _corps(xc, zc, y_fond) -> Part.Shape:
    """Le corps de la boîte, ouvert côté protégé, avant les perçages."""
    y_bord, y_dedans = y_fond - CORPS[2], y_fond - FOND_EP
    dedans = tuple(c - 2 * BOITE_EP for c in CORPS[:2])
    (nx, nz), demi, y_nervure = NERVURES, NERVURE_LARGEUR / 2, y_dedans - NERVURE_HAUTEUR
    corps = _autour(xc, zc, CORPS, y_bord, y_fond).cut(_autour(xc, zc, dedans, y_bord - 1, y_dedans))
    return corps.fuse([
        *_colonnes(xc, zc, COLONNES_CORPS, CORPS, y_bord, y_fond),
        *(_autour(xc + s * nx, zc, (2 * demi, 180), y_nervure, y_fond) for s in (-1, 1)),
        *(_autour(xc, zc + s * nz, (234, 2 * demi), y_nervure, y_fond) for s in (-1, 1)),
        *(_cylindre_y(xc + x, zc + z, y_dedans - PLOT_HAUTEUR, y_fond, PLOT_DIAMETRE) for x, z in PLOTS),
        *(_cylindre_y(xc + x, zc + z, y_fond - 1, y_fond + PIEDS, PIED_DIAMETRE) for x, z in PLACES_PIEDS),
    ]).removeSplitter().cut(
        [_cylindre_y(xc + x, zc + z, y_dedans - PLOT_HAUTEUR - 1, y_dedans, PLOT_TROU) for x, z in PLOTS])


def _couvercle(xc, zc, y_fond) -> Part.Shape:
    """Le couvercle, avant les perçages : sa collerette couvre le bord du corps."""
    y_corps = y_fond - CORPS[2]
    y_bas = y_corps + RECOUVREMENT
    y_face, y_collerette = y_bas - COUVERCLE[2], y_bas - COLLERETTE
    forme = _autour(xc, zc, COUVERCLE, y_collerette, y_bas).fuse(
        _autour(xc, zc, COUVERCLE_HAUT, y_face, y_collerette)).cut(
        _autour(xc, zc, COUVERCLE_DEDANS, y_face + COUVERCLE_EP, y_bas + 1))
    return forme.fuse(_colonnes(xc, zc, COLONNES_COUVERCLE, COUVERCLE_HAUT, y_face, y_bas)
                      ).removeSplitter().cut(_autour(xc, zc, CORPS, y_corps, y_bas + 1))


def _platine(xc, zc, y0) -> Part.Shape:
    """La platine : ses coins coupés autour des colonnes et des presse-étoupes,
    ses quatre trous de vis."""
    y1 = y0 + PLATINE_EP
    forme = boite(xc - PLATINE_DEMI, xc + PLATINE_DEMI, y0, y1, zc + PLATINE_BAS, zc + PLATINE_HAUT)
    cx, cz = (c - JEU_COLONNE for c in COLONNES_CORPS)
    ex, ez = ENCOCHE_PRESSES
    coins = [(-200, -cx, -200, -cz), (-200, -cx, cz, 200), (cx, 200, cz, 200), (ex, 200, -200, ez)]
    return forme.cut([
        *(boite(xc + a, xc + b, y0 - 1, y1 + 1, zc + c, zc + d) for a, b, c, d in coins),
        *(_cylindre_y(xc + x, zc + z, y0 - 1, y1 + 1, PERCAGE_M3) for x, z in PLOTS_PLATINE)])


def _boitier_a_bride(x, y_dos, z_haut, sens) -> Part.Shape:
    """Le boîtier du 59140 (et du 57140), corps en haut, bride en bas : milieu
    en x, dos plat contre le plan y_dos, l’épaisseur vers sens × y."""
    longueur, epaisseur, hauteur = CAPTEUR

    def pave(ep, z0, z1):
        return boite(x - longueur / 2, x + longueur / 2, *sorted((y_dos, y_dos + sens * ep)), z0, z1)

    forme = pave(epaisseur, z_haut - CORPS_CAPTEUR, z_haut).fuse(
        pave(BRIDE_EP, z_haut - hauteur, z_haut - CORPS_CAPTEUR)).removeSplitter()
    large, haut = TROU_BRIDE
    droit = (large - haut) / 2
    z, y0, y1 = z_haut - AXE_BRIDE, y_dos - epaisseur - 1, y_dos + epaisseur + 1
    for xt in (x - ENTRAXE_BRIDE / 2, x + ENTRAXE_BRIDE / 2):
        trou = boite(xt - droit, xt + droit, y0, y1, z - haut / 2, z + haut / 2).fuse(
            [_cylindre_y(xt - droit, z, y0, y1, haut), _cylindre_y(xt + droit, z, y0, y1, haut)])
        forme = forme.cut(trou.removeSplitter())
    return forme


def _pignon(x, z, y0, angle_creux) -> Part.Shape:
    """Pignon droit de DENTS_PIGNON dents, axe selon y : dents trapézoïdales
    (épaisseur π m / 2 au primitif, flancs à 20°) ; un creux est tourné vers
    angle_creux (radians, dans le plan x-z, 0 vers +x)."""
    demi = math.pi * MODULE / 4
    a_tete = (demi - MODULE * math.tan(ANGLE_PRESSION)) / RAYON_TETE
    a_pied = (demi + 1.25 * MODULE * math.tan(ANGLE_PRESSION)) / RAYON_PIED
    pas = 2 * math.pi / DENTS_PIGNON
    points = []
    for k in range(DENTS_PIGNON):
        t = angle_creux + pas / 2 + k * pas
        for a, r in ((-a_pied, RAYON_PIED), (-a_tete, RAYON_TETE),
                     (a_tete, RAYON_TETE), (a_pied, RAYON_PIED)):
            points.append(FreeCAD.Vector(x + r * math.cos(t + a), 0, z + r * math.sin(t + a)))
    points.append(points[0])
    forme = Part.Face(Part.makePolygon(points)).extrude(FreeCAD.Vector(0, LARGEUR_PIGNON, 0))
    forme.translate(FreeCAD.Vector(0, y0, 0))
    return forme.cut(_cylindre_y(x, z, y0 - 1, y0 + LARGEUR_PIGNON + 1, ARBRE))


@dataclass(frozen=True)
class Implantation:
    """Ce que le reste de la porte demande au boîtier (rangé à droite)."""
    largeur: float  # passage
    hauteur: float
    y_avant: float  # face côté protégé du capot : la boîte s’y adosse
    x_axe: float  # axe du pignon
    z_axe: float
    y_pignon: float  # plan médian du pignon (celui du vantail)
    ecart_dent: float  # de l’axe du pignon au milieu de la dent de crémaillère la plus proche
    y_vantail_avant: float  # face côté protégé du vantail
    x_aimant: float  # milieu de l’aimant, à la position dessinée
    x_aimant_ferme: float
    course: float
    z_appui: float  # dessus du U : l’aile basse du support s’y pose
    y_appui: float  # où s’arrête l’aile basse, du côté du mur (couvre-joint)
    y_u_avant: float  # face avant de l’aile avant du U : les pattes des capteurs s’y appuient
    pose: float = 0.0  # le débrayage, de 0 (embrayé) à 1 (levier levé, pignon sorti)
    miroir: bool = False  # la porte sera retournée (rangée à gauche) : pas ses cartes
    plaques: tuple[carte.Plaque, ...] = carte.PLAQUES  # câblées à la main, ou commandées toutes faites


def _tourne(centre, point, angle) -> tuple[float, float]:
    """Un point (u, v) tourné autour d’un autre, de la droite vers le haut."""
    du, dv = point[0] - centre[0], point[1] - centre[1]
    return (centre[0] + du * math.cos(angle) - dv * math.sin(angle),
            centre[1] + du * math.sin(angle) + dv * math.cos(angle))


def _visserie_debrayage(rep: Repere, meca: Mecanisme, pose: Pose, berceau, manivelle, levier,
                        moyeux, d_levier) -> dict[str, list[Emplacement]]:
    """Les vis, rondelles et écrous du berceau, du moteur, des moyeux, du téton
    et du contact."""
    D, platine = debrayage, "Platine moteur 1"
    vers_avant, vers_fond = (0, -1, 0), (0, 1, 0)

    def poser(points, d, sens, *sur):
        return [emplacement(tuple(rep.point(*p, d)), sens, *sur) for p in points]

    pivots = [meca.pivot, meca.guide]
    vis_moteur = [_tourne(meca.pivot, p, pose.berceau) for p in meca.vis_moteur]
    autour = debrayage.points_moyeu(meca, pose.levier)
    teton = [meca.teton(pose.levier)]
    d_manivelle = D.MANIVELLE_D + D.MANIVELLE_EP
    contact = "Contact débrayée 1"
    return {
        VIS_BERCEAU: poser(pivots, -PLATINE_EP, vers_avant, platine, berceau),
        RONDELLES_BERCEAU: poser(pivots, D.BERCEAU_EP, vers_fond, berceau, platine),
        ECROUS_BERCEAU: poser(pivots, D.BERCEAU_EP + 0.8, vers_fond, berceau, platine),
        VIS_MOTEUR: poser(vis_moteur, 0, vers_avant, berceau, "Moteur 1"),
        VIS_MOYEUX: poser(autour, D.MANIVELLE_D, vers_avant, manivelle, moyeux[0])
        + poser(autour, d_levier + D.LEVIER_EP, vers_fond, levier, moyeux[1]),
        VIS_TETON: poser(teton, d_manivelle, vers_fond, manivelle),
        ECROU_TETON: poser(teton, D.MANIVELLE_D, vers_avant, manivelle),
        VIS_CONTACT: poser(meca.trous_contact, D.CONTACT_D + D.CONTACT_CORPS[2], vers_fond, contact, platine),
        RONDELLES_CONTACT: poser(meca.trous_contact, 0, vers_fond, platine, contact),
        ECROUS_CONTACT: poser(meca.trous_contact, -PLATINE_EP, vers_avant, platine),
    }


def ajouter(pieces: Collecte, imp: Implantation) -> Boitier:
    """Ajoute boîtier, motorisation, électronique et capteurs ; rend la boîte
    et ses perçages."""
    b = BOITE
    b.verifier(BESOIN)
    larg_in, haut_in, prof_in = b.interieur()
    M = MARGE_BOITIER
    # Le bloc du contenu, en bas (marge comprise), un peu à droite du milieu.
    u0 = (larg_in - BLOC_LARGEUR) / 2 + DECALAGE_CONTENU
    meca = _mecanisme(u0)
    pose = meca.pose(imp.pose)
    xi0, zi0 = imp.x_axe - meca.u_arbre, imp.z_axe - meca.v_arbre  # coin intérieur du couvercle
    xc, zc = xi0 + larg_in / 2, zi0 + haut_in / 2  # milieu de la boîte
    x0, z0 = xc - CORPS[0] / 2, zc - CORPS[1] / 2  # bord gauche et dessous du corps
    y_fond = imp.y_avant - ECART_BOITE  # dehors du fond, sans les pieds
    y_dedans = y_fond - FOND_EP
    y_couvercle = y_dedans - prof_in - COUVERCLE_EP  # face avant du couvercle
    y_platine = y_dedans - PLOT_HAUTEUR - CALE_PLATINE - PLATINE_EP  # face avant de la platine
    rep = Repere(xi0, zi0, y_platine)
    d_couvercle = y_platine - (y_couvercle + COUVERCLE_EP)  # de la platine au dedans du couvercle

    def u(v):
        return xi0 + v

    def w(v):
        return zi0 + v

    percages: list[Percage] = [Percage(
        "Passage de l’arbre", "fond", imp.x_axe, imp.z_axe, ARBRE + 2 * JEU_ARBRE,
        "joint à lèvre et mousse", DEBATTEMENT_DEBRAYAGE)]
    # Le support : son aile haute contre le fond, vissée par quatre trous.
    xs0 = x0 + SUPPORT_BORD
    xs1 = xs0 + SUPPORT_LARGEUR
    vis_support = [(x, imp.z_appui + z) for x in (xs0 + VIS_SUPPORT_BORD, xs1 - VIS_SUPPORT_BORD)
                   for z in VIS_SUPPORT_Z]
    percages += [Percage(f"Vis du support {i}", "fond", x, z, PERCAGE_M4, "cordon de mastic")
                 for i, (x, z) in enumerate(vis_support, 1)]
    z_commandes = zi0 + haut_in - COMMANDES_HAUT
    percages += [
        Percage("Bouton local", "couvercle", xc - 20, z_commandes, BOUTON_DIAMETRE, "joint du bouton, IP67"),
        Percage("LED tricolore", "couvercle", xc + 20, z_commandes, LED_DIAMETRE, "support étanche, IP67"),
        Percage("Axe du levier", "couvercle", u(meca.axe[0]), w(meca.axe[1]), debrayage.PERCAGE_LEVIER,
                "presse-étoupe, IP68"),
    ]
    # Les presse-étoupes, côte à côte entre le fond et le bord du couvercle,
    # contre la colonne du coin droit, sous l’électronique : au-dessus de la
    # zone de rangement, jamais au-dessus du passage (la boîte n’est qu’à
    # quelques mm au-dessus de lui).
    x_presse = xc + COLONNES_CORPS[0] - PRESSE_AVANT_COLONNE
    y_milieu = (y_dedans + y_couvercle + COUVERCLE[2]) / 2
    ecart_presses = (PRESSE_ETOUPE_DIAMETRE + 6) / 2
    presses = (("câble", y_milieu - ecart_presses), ("capteurs", y_milieu + ecart_presses))
    percages += [Percage(f"Presse-étoupe {lieu}", "dessous", x_presse, y, PERCAGE_PRESSE_ETOUPE,
                         "presse-étoupe, IP68") for lieu, y in presses]

    def trous(face, y0, y1) -> list[Part.Shape]:
        sortie = []
        for p in percages:
            if p.face == face:
                trou = _cylindre_y(p.x_mm, p.h_mm, y0, y1, p.diametre_mm)
                if p.course_mm:
                    r, haut = p.diametre_mm / 2, p.h_mm + p.course_mm
                    trou = trou.fuse([_cylindre_y(p.x_mm, haut, y0, y1, p.diametre_mm),
                                      boite(p.x_mm - r, p.x_mm + r, y0, y1, p.h_mm, haut)]
                                     ).removeSplitter()
                sortie.append(trou)
        return sortie

    # La boîte, ouverte côté protégé, et son couvercle.
    corps = _corps(xc, zc, y_fond).cut([
        *trous("fond", y_dedans - 1, y_fond + 1),
        *(Part.makeCylinder(p.diametre_mm / 2, BOITE_EP + 2, FreeCAD.Vector(p.x_mm, p.h_mm, z0 - 1))
          for p in percages if p.face == "dessous")])
    pieces.ajouter("Boîtier", "Boîte étanche", TECHNOPOLYMERE,
                   f"Gewiss {b.reference}, {b.largeur}×{b.hauteur}×{b.profondeur}, {b.indice}",
                   b.largeur, corps)
    couvercle = _couvercle(xc, zc, y_fond).cut(
        trous("couvercle", y_couvercle - 1, y_couvercle + COUVERCLE_EP + 1))
    pieces.ajouter("Boîtier", "Couvercle", TECHNOPOLYMERE, f"Couvercle {b.reference}",
                   b.largeur, couvercle)
    support = boite(xs0, xs1, y_fond, y_fond + SUPPORT_EP,
                    imp.z_appui, imp.z_appui + SUPPORT_HAUTEUR).fuse(
        boite(xs0, xs1, y_fond, imp.y_appui, imp.z_appui, imp.z_appui + SUPPORT_EP)
    ).removeSplitter().cut([_cylindre_y(x, z, y_fond - 1, y_fond + SUPPORT_EP + 1, PERCAGE_M4)
                            for x, z in vis_support])
    pieces.ajouter("Boîtier", "Support du boîtier", ALU_TOLE,
                   f"Équerre pliée {round(imp.y_appui - y_fond):g}×{SUPPORT_HAUTEUR}, "
                   f"tôle {SUPPORT_EP} mm", SUPPORT_LARGEUR, support)
    # L’arbre, le pignon et le joint montent avec le berceau.
    u_mobile, v_mobile = _tourne(meca.pivot, (meca.u_arbre, meca.v_arbre), pose.berceau)
    x_mobile, z_mobile = u(u_mobile), w(v_mobile)
    pieces.ajouter("Boîtier", "Joint à lèvre", NBR, f"Joint à lèvre {ARBRE}×{JOINT_DIAMETRE}×{JOINT_EP}",
                   JOINT_EP, _cylindre_y(x_mobile, z_mobile, y_fond, y_fond + JOINT_EP, JOINT_DIAMETRE)
                   .cut(_cylindre_y(x_mobile, z_mobile, y_fond - 1, y_fond + JOINT_EP + 1, ARBRE)))
    # La mousse, collée sur le capot autour de sa lumière.
    demi, z_mousse = MOUSSE_COTE / 2, imp.z_axe + DEBATTEMENT_DEBRAYAGE / 2
    r_lumiere = ARBRE / 2 + 1
    mousse = boite(imp.x_axe - demi, imp.x_axe + demi, imp.y_avant - MOUSSE_SERREE, imp.y_avant,
                   z_mousse - demi, z_mousse + demi).cut(
        boite(imp.x_axe - r_lumiere, imp.x_axe + r_lumiere, imp.y_avant - MOUSSE_SERREE - 1,
              imp.y_avant + 1, imp.z_axe - r_lumiere, imp.z_axe + r_lumiere + DEBATTEMENT_DEBRAYAGE))
    pieces.ajouter("Boîtier", "Mousse du joint", MOUSSE,
                   f"Mousse EPDM adhésive {MOUSSE_COTE}×{MOUSSE_EP}, serrée à {MOUSSE_SERREE} mm, "
                   f"lumière {2 * r_lumiere:g}×{2 * r_lumiere + DEBATTEMENT_DEBRAYAGE:g}",
                   MOUSSE_COTE, mousse)

    # Le levier de débrayage, sur la face avant du couvercle : son axe passe
    # par un presse-étoupe, dont l’écrou serre la patte du ressort.
    D = debrayage
    d_dehors = d_couvercle + COUVERCLE_EP
    d_moyeu = d_dehors + D.PATTE_EP + D.ECROU_PRESSE[1] + D.JEU_MOYEU + D.MOYEU[1] + D.MOYEU[3]
    d_bout = d_moyeu + D.LEVIER_EP
    d_ressort = d_moyeu + D.LEVIER_EP / 2
    pieces.ajouter("Boîtier", "Presse-étoupe du levier", POLYAMIDE,
                   f"Presse-étoupe {PRESSE_ETOUPE}, IP68, serre 5 à 10 mm",
                   D.PRESSE_LEVIER[1] + D.FILETAGE[1], D.presse_etoupe(rep, meca, d_couvercle, COUVERCLE_EP))
    u0_patte, u1_patte, v0_patte, v1_patte = meca.contour_patte
    pli = d_ressort + D.PLI_AVANT - d_dehors
    pieces.ajouter("Boîtier", "Patte du ressort", ALU_TOLE,
                   f"Patte {u1_patte - u0_patte:g}×{v1_patte - v0_patte:g} pliée à {pli:g}, "
                   f"tôle aluminium {D.PATTE_EP:g} mm".replace(".", ","),
                   v1_patte - v0_patte + pli, D.patte(rep, meca, d_dehors, d_ressort))
    pieces.ajouter("Boîtier", "Axe du levier", INOX, f"Rond Ø {D.AXE}", d_bout + D.BOUT_AXE,
                   rep.cylindre(meca.axe, -D.BOUT_AXE, d_bout, D.AXE))
    pieces.ajouter("Boîtier", "Bague d’arrêt", INOX,
                   f"Bague d’arrêt {D.AXE}×{D.BAGUE[0]}×{D.BAGUE[1]}, DIN 705", D.BAGUE[1],
                   D.bague(rep, meca, d_couvercle - D.PRESSE_LEVIER[1]))
    manivelle = pieces.ajouter(
        "Boîtier", "Manivelle", ALU_TOLE,
        f"Tôle {D.MANIVELLE_EP} mm, téton à {D.RAYON_MANIVELLE} mm de l’axe",
        D.MANIVELLE_DISQUE + D.RAYON_MANIVELLE + D.MANIVELLE_BOUT, D.manivelle(rep, meca, pose)).nom
    levier = pieces.ajouter(
        "Boîtier", "Levier de débrayage", ALU_TOLE, f"Tôle {D.LEVIER_EP} mm, bouts ronds",
        D.LEVIER_QUEUE + D.LEVIER_POIGNEE + D.LEVIER_LARGEUR, D.levier(rep, meca, pose, d_moyeu)).nom
    d_manivelle = D.MANIVELLE_D + D.MANIVELLE_EP
    moyeux = [pieces.ajouter("Boîtier", "Moyeu", ALU_TOLE, "Moyeu Pololu 2693, alésage 8, Ø 25,4",
                             D.MOYEU[1] + D.MOYEU[3], D.moyeu(rep, meca, pose, d, sens), lieu=lieu).nom
              for lieu, d, sens in (("de la manivelle", d_manivelle, 1), ("du levier", d_moyeu, -1))]
    pieces.ajouter("Boîtier", "Ressort du levier", INOX,
                   f"Ressort de traction Ø {D.RESSORT_DIAMETRE:g}, fil {D.RESSORT_FIL:g}, "
                   f"{D.RESSORT_VIDE:g} à vide".replace(".", ","), D.RESSORT_VIDE,
                   D.ressort(rep, meca, pose, d_ressort))
    pieces.ajouter("Boîtier", "Bouton local", ABS, f"Bouton étanche Ø {BOUTON_DIAMETRE}",
                   BOUTON_SAILLIE, _cylindre_y(xc - 20, z_commandes, y_couvercle - BOUTON_SAILLIE,
                                               y_couvercle, BOUTON_DIAMETRE))
    pieces.ajouter("Boîtier", "LED tricolore", POLYCARBONATE, f"LED tricolore Ø {LED_DIAMETRE}, rouge-vert-bleu",
                   LED_SAILLIE, _cylindre_y(xc + 20, z_commandes, y_couvercle - LED_SAILLIE,
                                            y_couvercle, LED_DIAMETRE))
    for lieu, y in presses:
        pieces.ajouter("Boîtier", "Presse-étoupe", POLYAMIDE, f"Presse-étoupe {PRESSE_ETOUPE}, IP68",
                       PRESSE_ETOUPE_SAILLIE,
                       Part.makeCylinder(PRESSE_ETOUPE_DIAMETRE / 2, PRESSE_ETOUPE_SAILLIE,
                                         FreeCAD.Vector(x_presse, y, z0 - PRESSE_ETOUPE_SAILLIE)),
                       lieu=lieu)

    # Motorisation : platine, berceau, motoréducteur, accouplement, arbre, pignon.
    platine = debrayage.percer_platine(rep, meca, _platine(xc, zc, y_platine), PLATINE_EP)
    pieces.ajouter("Motorisation", "Platine moteur", ALU_TOLE,
                   f"Platine adaptatrice, tôle {PLATINE_EP} mm", 2 * PLATINE_DEMI, platine)
    bords = meca.contour_berceau
    berceau = pieces.ajouter("Motorisation", "Berceau du moteur", ALU_TOLE,
                             f"Berceau, tôle {D.BERCEAU_EP} mm", bords["droite"] - bords["gauche"],
                             D.berceau(rep, meca, pose)).nom
    uc, vc, dr = meca.u_moteur, meca.v_arbre, D.BERCEAU_EP

    def cylindre_x(debut, longueur, diametre):
        return Part.makeCylinder(diametre / 2, longueur, rep.point(debut, vc, dr + AXE_MOTEUR_Y),
                                 FreeCAD.Vector(1, 0, 0))

    moteur = cylindre_x(uc, CODEUR_LONG, CODEUR_DIAMETRE).fuse([
        cylindre_x(uc + CODEUR_LONG, MOTEUR_LONG, MOTEUR_DIAMETRE),
        rep.pave(meca.u_bout - REDUCTEUR[0], meca.u_bout, vc - REDUCTEUR[1] / 2, vc + REDUCTEUR[1] / 2,
                 dr, dr + REDUCTEUR[2])]).removeSplitter()
    pieces.ajouter("Motorisation", "Moteur", ACIER,
                   "Motoréducteur JGY-370 12 V à vis sans fin, 10 tr/min, codeur à effet Hall",
                   MOTEUR_LONGUEUR, rep.tourner(moteur, meca.pivot, pose.berceau))
    diametre, longueur = ACCOUPLEMENT
    y_acc = y_platine - dr + JEU_ACCOUPLEMENT
    y_bout, y_sortie = imp.y_pignon + LARGEUR_PIGNON / 2, y_acc + longueur / 2
    pieces.ajouter("Motorisation", "Accouplement", ALU_TOLE,
                   f"Accouplement rigide {SORTIE_MOTEUR} → {ARBRE} mm, Ø {diametre}×{longueur}", longueur,
                   _cylindre_y(x_mobile, z_mobile, y_acc, y_acc + longueur, diametre).cut([
                       _cylindre_y(x_mobile, z_mobile, y_acc - 1, y_sortie, SORTIE_MOTEUR),
                       _cylindre_y(x_mobile, z_mobile, y_sortie, y_acc + longueur + 1, ARBRE)]))
    pieces.ajouter("Motorisation", "Arbre", INOX, f"Rond Ø {ARBRE}, coupé dans la même barre que l’axe du levier",
                   y_bout - y_sortie, _cylindre_y(x_mobile, z_mobile, y_sortie, y_bout, ARBRE))
    creux = -math.pi / 2 + imp.ecart_dent / RAYON_PRIMITIF + pose.berceau
    pieces.ajouter("Motorisation", "Pignon", ACIER, f"Pignon module 1, {DENTS_PIGNON} dents",
                   LARGEUR_PIGNON, _pignon(x_mobile, z_mobile, imp.y_pignon - LARGEUR_PIGNON / 2, creux))

    appuis: dict[str, str] = {}
    # Électronique : au-dessus du moteur, les deux cartes et le chargeur, sur
    # leurs entretoises ; puis le contact « débrayée ».
    v0 = M + D.HAUTEUR + M
    places = carte.blocs(M)
    for plaque in imp.plaques:
        appuis.update({c.nom: plaque.nom for c in plaque.composants})
        du, dv, _, _ = places[plaque.designation]
        formes = carte.formes_plaque(plaque, u(u0 + du), w(v0 + dv), y_platine, imp.miroir)
        pieces.ajouter("Électronique", plaque.designation, plaque.materiau, plaque.section, plaque.largeur,
                       formes[plaque.nom][0], teintes=formes[plaque.nom][1])
        for c in plaque.composants:
            e = c.emprise
            pieces.ajouter("Électronique", c.designation, c.materiau, c.section,
                           max(e.x1 - e.x0, e.y1 - e.y0, e.h1 - e.h0), formes[c.nom][0],
                           lieu=c.lieu or c.reference, teintes=formes[c.nom][1])
    du, dv, long_ch, _ = places["Chargeur"]
    y_dos = y_platine - carte.ENTRETOISE
    elements = carte.formes_details(carte.CHARGEUR_DETAILS, long_ch, u(u0 + du), y_dos, w(v0 + dv), imp.miroir)
    pieces.ajouter("Électronique", "Chargeur", carte.CHARGEUR_MATERIAU, carte.CHARGEUR_SECTION,
                   long_ch, carte.reunir([f for f, _ in elements]), teintes=elements)
    pieces.ajouter("Électronique", "Contact débrayée", ABS, "Micro-rupteur MS12L « débrayée », lame coupée",
                   D.CONTACT_CORPS[1], D.contact(rep, meca, pose))

    # Capteurs : derrière leur patte, sous le U, face à l’aimant à chaque bout
    # de course ; l’aimant collé sur le vantail, sa bride en bas comme eux.
    fixations: dict[str, list[Emplacement]] = {
        cle: [] for cle in (RIVETS_PATTES, VIS_CAPTEURS, RONDELLES_CAPTEURS, ECROUS_CAPTEURS)}
    fixations.update(_visserie_debrayage(rep, meca, pose, berceau, manivelle, levier, moyeux, d_moyeu))
    for cle, y in ((VIS_PLATINE, y_platine), (CALES_PLATINE, y_platine + PLATINE_EP)):
        fixations[cle] = [emplacement((xc + x, y, zc + z), (0, 1, 0), "Platine moteur 1", "Boîte étanche 1")
                          for x, z in PLOTS_PLATINE]
    z_haut = imp.hauteur - CAPTEUR_SOUS_U
    z_trous, z_rivets = z_haut - AXE_BRIDE, imp.hauteur + RIVET_PATTE_HAUT
    z_bas_patte = z_haut - CAPTEUR[2] - PATTE_DEPASSE[0]
    z_haut_patte = imp.hauteur + PATTE_DEPASSE[1]
    y_patte = imp.y_u_avant - PATTE_EP
    for lieu, x in (("fermée", imp.x_aimant_ferme), ("ouverte", imp.x_aimant_ferme + imp.course)):
        x_trous = [x - ENTRAXE_BRIDE / 2, x + ENTRAXE_BRIDE / 2]
        x_rivets = [x - RIVET_PATTE_X, x + RIVET_PATTE_X]
        patte = boite(x - PATTE_LARGEUR / 2, x + PATTE_LARGEUR / 2, y_patte, imp.y_u_avant,
                      z_bas_patte, z_haut_patte).cut(
            [_cylindre_y(xt, z, y_patte - 1, imp.y_u_avant + 1, d)
             for xs, z, d in ((x_trous, z_trous, PERCAGE_M3), (x_rivets, z_rivets, PERCAGE_RIVET))
             for xt in xs])
        nom_patte = pieces.ajouter(
            "Capteurs", "Patte du capteur", ALU_TOLE,
            f"Patte {PATTE_LARGEUR}×{z_haut_patte - z_bas_patte:g}, tôle aluminium {PATTE_EP:g} mm, "
            f"2 trous Ø {PERCAGE_M3:g} et 2 trous Ø {PERCAGE_RIVET:g}".replace(".", ","),
            z_haut_patte - z_bas_patte, patte, lieu=lieu).nom
        nom = pieces.ajouter("Capteurs", "Capteur reed", PBT,
                             "Littelfuse 59140-010, reed étanche IP67 à bride, 23×14×6", CAPTEUR[0],
                             _boitier_a_bride(x, imp.y_u_avant, z_haut, 1), lieu=lieu).nom
        appuis[nom] = nom_patte
        y_ecrou = imp.y_u_avant + BRIDE_EP
        for xv in x_rivets:
            fixations[RIVETS_PATTES].append(
                emplacement((xv, y_patte, z_rivets), (0, 1, 0), nom_patte, "U du haut 1"))
        for xv in x_trous:
            fixations[VIS_CAPTEURS].append(
                emplacement((xv, y_patte, z_trous), (0, 1, 0), nom_patte, nom))
            for cle in (RONDELLES_CAPTEURS, ECROUS_CAPTEURS):
                fixations[cle].append(emplacement((xv, y_ecrou, z_trous), (0, -1, 0), nom, nom_patte))
    pieces.ajouter("Capteurs", "Aimant", PBT, "Littelfuse 57140-000, aimant du 59140, 23×14×6",
                   CAPTEUR[0], _boitier_a_bride(imp.x_aimant, imp.y_vantail_avant, z_haut, -1))
    return Boitier(b, tuple(percages), fixations, appuis, meca)
