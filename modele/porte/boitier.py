"""Le boîtier électronique de la porte, sa motorisation, le débrayage et les
capteurs de position.

Même repère que porte/modele.py (mm) : x le long du passage, y du côté protégé
(y < 0) vers le mur, z vers le haut ; dessiné rangé à droite, le miroir est
fait par modele.py.

Le boîtier est une boîte étanche du commerce (série Gewiss 44), posée contre la
face protégée du cadre, au-dessus du passage, à la limite entre le passage et
la zone de rangement. Dedans, sur une platine adaptatrice en aluminium : le
motoréducteur JGY-370 (vis sans fin, codeur à effet Hall), l’électronique
(porte/carte.py : la carte principale, la carte de la réserve et le chargeur)
et le contact « débrayée ». L’arbre traverse le fond de la boîte
par un joint à lèvre, le capot et le U du haut par des lumières, et porte le
pignon qui engrène la crémaillère du vantail. Le levier de débrayage soulève
l’ensemble de DEBATTEMENT_DEBRAYAGE : le pignon sort de la crémaillère. Deux
capteurs reed tiennent sous le U, chacun vissé sur une patte, l’aimant est
collé sur le vantail. Deux presse-étoupes sous la boîte font entrer le câble du
bus (12 V, 0 V, A, B) et le câble des capteurs. Une équerre, le support du boîtier, porte la boîte sur
le dessus du U.

Chaque trou à percer dans la boîte ou son couvercle est un Percage : les plans
(porte/planches.py) les cotent.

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
from porte import carte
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
DEBATTEMENT_DEBRAYAGE = 4
JEU_PIGNON = 3  # entre le pignon (débrayé compris) et le U ou le capot

# Boîte : parois et couvercle de BOITE_EP ; écartée du capot pour loger le
# joint à lèvre.
BOITE_EP = 3
ECART_BOITE = 8
JOINT_DIAMETRE, JOINT_EP = 22, 7
PLATINE_EP = 3
# Le support du boîtier : équerre en tôle d’aluminium pliée, son aile basse
# vissée sur le dessus du U, son aile haute contre le fond de la boîte (vissée
# par les trous de fixation du fond). Il tient au-dessus du passage, à
# SUPPORT_BORD du bord de la boîte, et s’arrête avant le capot.
SUPPORT_EP = 3
SUPPORT_LARGEUR = 80
SUPPORT_HAUTEUR = 60  # de l’aile haute, depuis le dessus du U
SUPPORT_BORD = 10
# L’arbre est au-dessus de la limite entre le passage et le capot : le moteur,
# poussé vers la droite de la boîte, laisse au support toute sa largeur.
DECALAGE_MOTEUR = 40

# Motoréducteur JGY-370, couché le long du passage : codeur, moteur, réducteur ;
# l’arbre de sortie sort du réducteur vers le mur.
CODEUR_DIAMETRE, CODEUR_LONG = 26, 10
MOTEUR_DIAMETRE, MOTEUR_LONG = 24.4, 31
REDUCTEUR = (46, 32, 25)  # x, z, y
ARBRE_DEPUIS_BOUT = 12  # de l’axe de sortie au bout du réducteur
AXE_MOTEUR_Y = 14  # de la platine à l’axe du moteur
CONTACT = (20, 10, 6)  # micro-rupteur « débrayée » : x, z, y

LEVIER = (12, 45, 8)
BOUTON_DIAMETRE, BOUTON_SAILLIE = 16, 10
LED_DIAMETRE, LED_SAILLIE = 8, 6
# L’axe du levier traverse le couvercle en haut du levier. Position à revoir
# avec la cinématique du débrayage (pivot de la platine ou du boîtier).
AXE_LEVIER = 6
# Presse-étoupes M16 sous la boîte : écrou-chapeau dehors, perçage de passage.
PRESSE_ETOUPE = "M16"
PERCAGE_PRESSE_ETOUPE = 16.5
PRESSE_ETOUPE_DIAMETRE, PRESSE_ETOUPE_SAILLIE = 22, 20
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
RIVETS_PATTES = "rivets des pattes des capteurs"
VIS_CAPTEURS, ECROUS_CAPTEURS = "vis des capteurs", "écrous des capteurs"
RONDELLES_CAPTEURS = "rondelles des capteurs"
AIMANT_DEPUIS_BORD = 15  # du bord arrière du vantail au milieu de l’aimant


class BoiteTropPetite(ValueError):
    """Aucune boîte de la série ne loge le besoin."""


@dataclass(frozen=True)
class Boite:
    """Une boîte de la série Gewiss 44, cotes extérieures (mm) relevées chez
    les distributeurs : largeur le long du passage, hauteur, profondeur."""
    reference: str
    largeur: int
    hauteur: int
    profondeur: int

    def interieur(self) -> tuple[float, float, float]:
        return (self.largeur - 2 * BOITE_EP, self.hauteur - 2 * BOITE_EP,
                self.profondeur - 2 * BOITE_EP)


# Boîtes à parois lisses, de la plus petite à la plus grande. Les fiches de
# Gewiss donnent ces cotes pour l’intérieur (dehors, le GW 44 208 fait
# 254 × 200 × 98) : les compter dehors, comme ici, garde une marge de 6 mm par
# axe. Le choix d’une boîte qu’un vendeur propose vraiment est à faire.
BOITES_GEWISS_44 = (
    Boite("GW 44 204", 100, 100, 50),
    Boite("GW 44 205", 120, 80, 50),
    Boite("GW 44 206", 150, 110, 70),
    Boite("GW 44 207", 190, 140, 70),
    Boite("GW 44 208", 240, 190, 90),
    Boite("GW 44 209", 300, 220, 120),
)


@dataclass(frozen=True)
class Percage:
    """Un trou rond à percer dans la boîte (fond ou dessous) ou dans son
    couvercle, dans le repère du modèle : sur le fond et le couvercle, x et z
    de son axe (h = z) ; sur le dessous, x et y (h = y)."""
    nom: str
    face: str  # fond, couvercle ou dessous
    x_mm: float
    h_mm: float
    diametre_mm: float


@dataclass(frozen=True)
class Boitier:
    """Ce que le boîtier rend au modèle : la boîte choisie et ses perçages."""
    boite: Boite
    percages: tuple[Percage, ...]
    fixations: dict[str, list[Emplacement]]  # visserie des capteurs et de leurs pattes
    appuis: dict[str, str]  # chaque capteur, sur sa patte


def choisir_boite(besoin: tuple[float, float, float]) -> Boite:
    """La plus petite boîte dont l’intérieur loge le besoin (largeur, hauteur,
    profondeur intérieures, mm), marges comprises. Tout le contenu est dessiné
    à ses cotes : plus besoin de prendre une taille au-dessus par précaution."""
    for candidate in BOITES_GEWISS_44:
        if all(d >= b for d, b in zip(candidate.interieur(), besoin)):
            return candidate
    raise BoiteTropPetite(
        f"intérieur de {' × '.join(f'{b:g}' for b in besoin)} mm : aucune boîte "
        "de la série Gewiss 44 ne le loge")


# Le contenu de la boîte, en cotes intérieures (u le long de x depuis la paroi
# de gauche, v le long de z depuis le fond) : moteur en bas, contact à sa
# droite, l’électronique au-dessus ; MARGE_BOITIER autour de chacun.
MOTEUR_LONGUEUR = CODEUR_LONG + MOTEUR_LONG + REDUCTEUR[0]
VOLUME_ELECTRONIQUE = carte.volume(MARGE_BOITIER)  # largeur, hauteur, profondeur (mm)
BLOC_LARGEUR = max(DECALAGE_MOTEUR + MOTEUR_LONGUEUR + MARGE_BOITIER + CONTACT[0], VOLUME_ELECTRONIQUE[0])
BLOC_HAUTEUR = REDUCTEUR[1] + MARGE_BOITIER + VOLUME_ELECTRONIQUE[1]
PROFONDEUR_CONTENU = max(AXE_MOTEUR_Y + CODEUR_DIAMETRE / 2, VOLUME_ELECTRONIQUE[2], REDUCTEUR[2])
BESOIN = (BLOC_LARGEUR + 2 * MARGE_BOITIER, BLOC_HAUTEUR + 2 * MARGE_BOITIER,
          PLATINE_EP + PROFONDEUR_CONTENU + MARGE_BOITIER)


def _cylindre_y(x, z, y0, y1, diametre) -> Part.Shape:
    return Part.makeCylinder(diametre / 2, y1 - y0, FreeCAD.Vector(x, y0, z),
                             FreeCAD.Vector(0, 1, 0))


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
    miroir: bool = False  # la porte sera retournée (rangée à gauche) : pas ses cartes


def ajouter(pieces: Collecte, imp: Implantation) -> Boitier:
    """Ajoute boîtier, motorisation, électronique et capteurs ; rend la boîte
    et ses perçages."""
    b = choisir_boite(BESOIN)
    larg_in, haut_in, _ = b.interieur()
    M = MARGE_BOITIER
    # Le bloc du contenu est centré en largeur, posé au fond (marge comprise).
    u0 = (larg_in - BLOC_LARGEUR) / 2
    u_moteur = u0 + DECALAGE_MOTEUR
    u_arbre = u_moteur + MOTEUR_LONGUEUR - ARBRE_DEPUIS_BOUT
    v_arbre = M + REDUCTEUR[1] / 2
    x0 = imp.x_axe - BOITE_EP - u_arbre  # bord gauche de la boîte
    z0 = imp.z_axe - BOITE_EP - v_arbre  # dessous de la boîte
    x1, z1 = x0 + b.largeur, z0 + b.hauteur
    y_fond = imp.y_avant - ECART_BOITE  # face arrière de la boîte
    y_couvercle = y_fond - b.profondeur  # face avant du couvercle
    xi0, zi0 = x0 + BOITE_EP, z0 + BOITE_EP  # coin intérieur
    y_platine = y_fond - BOITE_EP - PLATINE_EP  # face avant de la platine

    def u(v):
        return xi0 + v

    def w(v):
        return zi0 + v

    percages: list[Percage] = [Percage("Passage de l’arbre", "fond", imp.x_axe, imp.z_axe, ARBRE + 1)]
    u_contact = u_moteur + MOTEUR_LONGUEUR + M
    x_levier = u(u_contact + CONTACT[0] / 2)
    z_commandes = z1 - BOITE_EP - 25
    x_milieu = (x0 + x1) / 2
    percages += [
        Percage("Bouton local", "couvercle", x_milieu - 20, z_commandes, BOUTON_DIAMETRE),
        Percage("LED tricolore", "couvercle", x_milieu + 20, z_commandes, LED_DIAMETRE),
        Percage("Axe du levier", "couvercle", x_levier, w(M) + LEVIER[1] - LEVIER[0] / 2, AXE_LEVIER),
    ]
    # Les presse-étoupes, côte à côte en profondeur, au milieu de la place libre
    # à droite du contact, sous l’électronique : au-dessus de la zone de
    # rangement, jamais au-dessus du passage (la boîte n’est qu’à quelques mm
    # au-dessus de lui).
    x_presse = u((u_contact + CONTACT[0] + u0 + BLOC_LARGEUR) / 2)
    y_milieu = (y_couvercle + y_fond) / 2
    ecart_presses = (PRESSE_ETOUPE_DIAMETRE + 6) / 2
    presses = (("câble", y_milieu - ecart_presses), ("capteurs", y_milieu + ecart_presses))
    percages += [Percage(f"Presse-étoupe {lieu}", "dessous", x_presse, y, PERCAGE_PRESSE_ETOUPE)
                 for lieu, y in presses]

    def trous(face, y0, y1) -> list[Part.Shape]:
        return [_cylindre_y(p.x_mm, p.h_mm, y0, y1, p.diametre_mm)
                for p in percages if p.face == face]

    # La boîte, ouverte côté protégé, et son couvercle.
    corps = boite(x0, x1, y_couvercle + BOITE_EP, y_fond, z0, z1).cut(
        boite(xi0, x1 - BOITE_EP, y_couvercle, y_fond - BOITE_EP, zi0, z1 - BOITE_EP))
    for trou in trous("fond", y_fond - BOITE_EP - 1, y_fond + 1):
        corps = corps.cut(trou)
    for p in percages:
        if p.face == "dessous":
            corps = corps.cut(Part.makeCylinder(p.diametre_mm / 2, BOITE_EP + 2,
                                                FreeCAD.Vector(p.x_mm, p.h_mm, z0 - 1)))
    pieces.ajouter("Boîtier", "Boîte étanche", TECHNOPOLYMERE,
                   f"Gewiss {b.reference}, {b.largeur}×{b.hauteur}×{b.profondeur}",
                   b.largeur, corps)
    couvercle = boite(x0, x1, y_couvercle, y_couvercle + BOITE_EP, z0, z1)
    for trou in trous("couvercle", y_couvercle - 1, y_couvercle + BOITE_EP + 1):
        couvercle = couvercle.cut(trou)
    pieces.ajouter("Boîtier", "Couvercle", TECHNOPOLYMERE, f"Couvercle {b.reference}",
                   b.largeur, couvercle)
    # Le support : aile haute contre le fond, aile basse sur le U.
    xs0 = x0 + SUPPORT_BORD
    xs1 = xs0 + SUPPORT_LARGEUR
    support = boite(xs0, xs1, y_fond, y_fond + SUPPORT_EP,
                    imp.z_appui, imp.z_appui + SUPPORT_HAUTEUR).fuse(
        boite(xs0, xs1, y_fond, imp.y_appui, imp.z_appui, imp.z_appui + SUPPORT_EP)
    ).removeSplitter()
    pieces.ajouter("Boîtier", "Support du boîtier", ALU_TOLE,
                   f"Équerre pliée {round(imp.y_appui - y_fond):g}×{SUPPORT_HAUTEUR}, "
                   f"tôle {SUPPORT_EP} mm", SUPPORT_LARGEUR, support)
    pieces.ajouter("Boîtier", "Joint à lèvre", NBR, f"Joint à lèvre {ARBRE}×{JOINT_DIAMETRE}×{JOINT_EP}",
                   JOINT_EP, _cylindre_y(imp.x_axe, imp.z_axe, y_fond, y_fond + JOINT_EP, JOINT_DIAMETRE)
                   .cut(_cylindre_y(imp.x_axe, imp.z_axe, y_fond - 1, y_fond + JOINT_EP + 1, ARBRE)))

    # Commandes sur la face avant du couvercle : levier devant le contact
    # « débrayée », bouton et LED en haut.
    pieces.ajouter("Boîtier", "Levier de débrayage", ALU_TOLE,
                   f"Levier à ressort, débattement {DEBATTEMENT_DEBRAYAGE} mm", LEVIER[1],
                   boite(x_levier - LEVIER[0] / 2, x_levier + LEVIER[0] / 2,
                         y_couvercle - LEVIER[2], y_couvercle, w(M), w(M) + LEVIER[1]))
    pieces.ajouter("Boîtier", "Bouton local", ABS, f"Bouton étanche Ø {BOUTON_DIAMETRE}",
                   BOUTON_SAILLIE, _cylindre_y(x_milieu - 20, z_commandes, y_couvercle - BOUTON_SAILLIE,
                                               y_couvercle, BOUTON_DIAMETRE))
    pieces.ajouter("Boîtier", "LED tricolore", POLYCARBONATE, f"LED tricolore Ø {LED_DIAMETRE}, rouge-vert-bleu",
                   LED_SAILLIE, _cylindre_y(x_milieu + 20, z_commandes, y_couvercle - LED_SAILLIE,
                                            y_couvercle, LED_DIAMETRE))
    for lieu, y in presses:
        pieces.ajouter("Boîtier", "Presse-étoupe", POLYAMIDE, f"Presse-étoupe {PRESSE_ETOUPE}, IP68",
                       PRESSE_ETOUPE_SAILLIE,
                       Part.makeCylinder(PRESSE_ETOUPE_DIAMETRE / 2, PRESSE_ETOUPE_SAILLIE,
                                         FreeCAD.Vector(x_presse, y, z0 - PRESSE_ETOUPE_SAILLIE)),
                       lieu=lieu)

    # Motorisation : platine, motoréducteur, arbre, pignon.
    platine = boite(xi0 + 2, x1 - BOITE_EP - 2, y_platine, y_platine + PLATINE_EP,
                    zi0 + 2, z1 - BOITE_EP - 2).cut(
        _cylindre_y(imp.x_axe, imp.z_axe, y_platine - 1, y_platine + PLATINE_EP + 1, ARBRE + 4))
    pieces.ajouter("Motorisation", "Platine moteur", ALU_TOLE,
                   f"Platine adaptatrice, tôle {PLATINE_EP} mm", larg_in - 4, platine)
    ux = u_moteur
    codeur = Part.makeCylinder(CODEUR_DIAMETRE / 2, CODEUR_LONG,
                               FreeCAD.Vector(u(ux), y_platine - AXE_MOTEUR_Y, imp.z_axe),
                               FreeCAD.Vector(1, 0, 0))
    moteur = Part.makeCylinder(MOTEUR_DIAMETRE / 2, MOTEUR_LONG,
                               FreeCAD.Vector(u(ux + CODEUR_LONG), y_platine - AXE_MOTEUR_Y, imp.z_axe),
                               FreeCAD.Vector(1, 0, 0))
    reducteur = boite(u(ux + CODEUR_LONG + MOTEUR_LONG), u(ux + MOTEUR_LONGUEUR),
                      y_platine - REDUCTEUR[2], y_platine, w(M), w(M) + REDUCTEUR[1])
    pieces.ajouter("Motorisation", "Moteur", ACIER,
                   "Motoréducteur JGY-370 12 V à vis sans fin, 10 tr/min, codeur à effet Hall",
                   MOTEUR_LONGUEUR, codeur.fuse([moteur, reducteur]).removeSplitter())
    y_bout = imp.y_pignon + LARGEUR_PIGNON / 2
    pieces.ajouter("Motorisation", "Arbre", INOX, f"Rond Ø {ARBRE}, accouplé à la sortie du réducteur",
                   y_bout - y_platine, _cylindre_y(imp.x_axe, imp.z_axe, y_platine, y_bout, ARBRE))
    creux = -math.pi / 2 + imp.ecart_dent / RAYON_PRIMITIF
    pieces.ajouter("Motorisation", "Pignon", ACIER, f"Pignon module 1, {DENTS_PIGNON} dents",
                   LARGEUR_PIGNON, _pignon(imp.x_axe, imp.z_axe, imp.y_pignon - LARGEUR_PIGNON / 2, creux))

    appuis: dict[str, str] = {}
    # Électronique : au-dessus du moteur, les deux cartes et le chargeur, sur
    # leurs entretoises ; puis le contact « débrayée ».
    v0 = M + REDUCTEUR[1] + M
    places = carte.blocs(M)
    for plaque in carte.PLAQUES:
        appuis.update({c.nom: plaque.nom for c in plaque.composants})
        du, dv, _, _ = places[plaque.designation]
        formes = carte.formes_plaque(plaque, u(u0 + du), w(v0 + dv), y_platine, imp.miroir)
        pieces.ajouter("Électronique", plaque.designation, EPOXY, plaque.section, plaque.largeur,
                       formes[plaque.nom])
        for c in plaque.composants:
            e = c.emprise
            pieces.ajouter("Électronique", c.designation, c.materiau, c.section,
                           max(e.x1 - e.x0, e.y1 - e.y0, e.h1 - e.h0), formes[c.nom],
                           lieu=c.lieu or c.reference)
    du, dv, long_ch, haut_ch = places["Chargeur"]
    y_dos = y_platine - carte.ENTRETOISE
    chargeur = boite(u(u0 + du), u(u0 + du + long_ch), y_dos - carte.CHARGEUR[2], y_dos,
                     w(v0 + dv), w(v0 + dv + haut_ch))
    pieces.ajouter("Électronique", "Chargeur", carte.CHARGEUR_MATERIAU, carte.CHARGEUR_SECTION,
                   long_ch, chargeur)
    pieces.ajouter("Électronique", "Contact débrayée", ABS, "Micro-rupteur « débrayée »", CONTACT[0],
                   boite(u(u_contact), u(u_contact + CONTACT[0]), y_platine - CONTACT[2], y_platine,
                         w(M), w(M + CONTACT[1])))

    # Capteurs : derrière leur patte, sous le U, face à l’aimant à chaque bout
    # de course ; l’aimant collé sur le vantail, sa bride en bas comme eux.
    fixations: dict[str, list[Emplacement]] = {
        cle: [] for cle in (RIVETS_PATTES, VIS_CAPTEURS, RONDELLES_CAPTEURS, ECROUS_CAPTEURS)}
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
    return Boitier(b, tuple(percages), fixations, appuis)
