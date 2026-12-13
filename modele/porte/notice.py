"""La notice de montage d’un préréglage, comme une notice de meuble en kit :
une première étape montre la porte finie sur le mur percé, puis des étapes
numérotées dans l’ordre du montage, chacune découpée en sous-étapes ; chaque
sous-étape a son image dessinée depuis le modèle, les pièces qu’elle pose et
la visserie qu’elle utilise. S’y ajoutent ce qu’il faut préparer avant
(débit, perçages, pliages) et les réglages du premier essai.

ETAPES dit l’ordre du montage ; tout le reste vient du modèle et de la liste
d’achat :

- une sous-étape pose des pièces du modèle, désignées par leur nom
  (« Montant 1 ») ou leur désignation (« Patin PEHD » : toutes celles qui
  restent). Chaque pièce est posée par une seule sous-étape ;
- elle prend une part de règles de quincaillerie (porte/chiffrage.py,
  REGLES_QUINCAILLERIE), désignées par leur désignation. La somme des parts
  d’une règle fait 1 : toute la visserie de la liste d’achat sert, une fois.
  Chaque vis, écrou, rivet, rondelle, cheville ou entretoise a un emplacement
  dans le modèle (porte/fixations.py) : la sous-étape prend les suivants dans
  l’ordre du montage, et son image les dessine à leur place, en vue éclatée,
  avec leur repère et leur nombre (« 4 × VIS-INOX-M3x10 ») ;
- l’étape se monte dans un ensemble (la porte, le vantail, la platine…) :
  l’image montre en gris les pièces déjà posées dans cet ensemble (et, en
  points, la visserie posée aux sous-étapes précédentes de l’étape), en
  couleur celles de la sous-étape. Ce qui
  est déjà monté ailleurs (un ensemble monté à part, ou la porte pendant qu’on
  monte un ensemble à part) est dessiné dans une vignette : chaque image
  reprend tout ce qui est déjà monté, donc l’image précédente.

La porte se pose sur un mur déjà percé : l’ouverture du mur est le passage,
le mur reste plein partout où le cadre s’appuie (ouverture()). La notice en
donne les cotes et un dessin coté (image_mur) ; la première étape montre la
porte finie sur ce mur, puis le mur seul, la porte à assembler d’abord sur
l’établi (en vignette) ; dès l’étape qui pose le cadre sur le mur (au_mur),
les images de la porte dessinent ce mur derrière elle.

L’image est une projection orthogonale, lignes cachées retirées par TechDraw
(porte.dessin.projeter) : la scène entière est projetée, puis chaque trait vu
est classé selon qu’il appartient aux pièces mises en valeur (projetées
seules). La visserie est dessinée par-dessus, en symboles. Sortie SVG
déterministe, au dixième de pixel.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, replace
from fractions import Fraction

import FreeCAD
import Part

from porte.boitier import (
    DEBATTEMENT_DEBRAYAGE,
    DENTS_PIGNON,
    MARGE_ENGRENEMENT,
    MODULE,
    PORTEE_REED,
)
from porte.chiffrage import (
    DECOUPEES_DANS,
    EQUERRE_M,
    FOURNIES_AVEC,
    PIECES,
    REGLES_QUINCAILLERIE,
    Chiffrage,
    RegleQuincaillerie,
)
from porte import debrayage, plan
from porte.carte import (
    CABLAGES,
    CARTE_PRINCIPALE,
    CARTE_RESERVE,
    FILS,
    LEVE_DS3231,
    Liaison,
    Pose,
    liaisons_fils,
    liaisons_module,
    liaisons_plaque,
    poses,
)
from porte.commandee import PRINCIPALE_COMMANDEE, RESERVE_COMMANDEE as PLAQUE_RESERVE_COMMANDEE
from porte.nue import PRINCIPALE_NUE, RESERVE_NUE as PLAQUE_RESERVE_NUE
from porte.cable import (
    BOUCLE,
    LONGUEUR_RACCORD,
    PAS_ATTACHES,
    CheminCable,
    chemin_cable_bus,
    chemin_cable_capteurs,
    rallonge_raccordee,
)
from porte import cotes as C
from porte.cotes import Cote
from porte.dessin import Polyligne, axes, formes, mm, projeter
from porte.fixations import SUR_ENTRETOISES, Emplacement, emplacements
from porte.pdf import largeur_texte
from porte.modele import CORNIERE, CORNIERE_EP, EQUERRE, MONTANT_Y, Modele, construire
from porte.piece import Piece, Point, boite, depuis_forme

FORMAT = 2  # version du format de la notice : change si un champ change de sens (2 : sous-étapes)

# Directions d’où l’on regarde (depuis le modèle), porte rangée à droite ; rangée
# à gauche, x change de signe. Côté protégé : y < 0.
DEVANT = (1, -2, 1.2)  # côté protégé, au-dessus, du côté du rangement
DESSOUS = (1, -2, -1.2)  # côté protégé, par en dessous (l’intérieur du U)
DANS_LE_U = (1, -2, 1.8)  # d’un peu plus haut : dans le U retourné
DERRIERE = (1, 2, 1.2)  # côté du mur, au-dessus (avant la pose : le mur cacherait tout)
DESSUS = (1, -1, 2.5)  # côté protégé, de haut (la porte posée, mur derrière)

PORTE, VANTAIL, PLATINE, BOITIER, COUVERCLE, CARTE, RESERVE = (
    "porte", "vantail", "platine", "boîtier", "couvercle", "carte principale", "carte de la réserve")

# Les cartes dont l’image est un plan : à pastilles, circuits nus, ou commandées toutes faites.
CARTE_NUE, RESERVE_NUE = "circuit nu principal", "circuit nu de la réserve"
CARTE_COMMANDEE, RESERVE_COMMANDEE = "carte principale commandée", "carte de la réserve commandée"
PLANS = {CARTE: CARTE_PRINCIPALE, RESERVE: CARTE_RESERVE,
         CARTE_NUE: PRINCIPALE_NUE, RESERVE_NUE: PLAQUE_RESERVE_NUE,
         CARTE_COMMANDEE: PRINCIPALE_COMMANDEE, RESERVE_COMMANDEE: PLAQUE_RESERVE_COMMANDEE}

# Les trois façons de faire l’électronique : elles ne diffèrent qu’à l’étape ELECTRONIQUE.
ELECTRONIQUE = "Monter l’électronique et le contact « débrayée »"
A_LA_MAIN, NUE, COMMANDEE = "main", "nue", "commandee"
FACONS = {A_LA_MAIN: "Cartes câblées à la main", NUE: "Circuits nus à souder",
          COMMANDEE: "Cartes commandées toutes faites"}

# Les deux images de la première étape, qui ne pose rien.
FINIE = "finie"  # la porte finie sur le mur percé
MUR_SEUL = "mur"  # le mur percé seul ; la porte, à assembler sur l’établi, en vignette

TOUT = Fraction(1)
MOITIE = Fraction(1, 2)
SIXIEME = Fraction(1, 6)
TIERS = Fraction(1, 3)

# Les pièces de tôle pliées : leur débit est un flan, longueur × somme des ailes.
PLIEES = ("Capot", "Support du boîtier", "Patte du ressort")


@dataclass(frozen=True)
class SousEtape:
    consignes: tuple[str, ...]
    pieces: tuple[str, ...] = ()  # noms ou désignations des pièces qu’elle pose
    quincaillerie: tuple[tuple[str, Fraction], ...] = ()  # (désignation de la règle, part)
    reunit: tuple[str, ...] = ()  # ensembles montés à part, apportés ici
    montre: tuple[str, ...] = ()  # pièces déjà posées, mises en valeur
    vue: tuple[float, float, float] | None = None  # celle de l’étape si None
    apercu: str | None = None  # FINIE ou MUR_SEUL : une image de la première étape
    cable: str = ""  # le chemin de câble que l’image dessine (CABLES)
    gros_plan: str = ""  # ce que l’image situe sur la porte, puis montre en gros plan (_image_gros_plan)
    cotes: tuple[str, ...] = ()  # cotes qui ne viennent pas d’une pièce (COTES_EN_PLUS)
    ensemble: str | None = None  # celui de l’étape si None
    plan: str = ""  # l’image est le plan de cette carte (PLANS)
    liaisons: tuple[str, ...] = ()  # ce qu’elle relie : CABLAGES, FILS, « module », « carte de la réserve »
    a_l_envers: bool = False  # l’image retourne tout sur sa longueur, comme on le pose sur l’établi
    a_cote: tuple[str, ...] = ()  # pièces posées plus tard, dessinées à gauche des autres


@dataclass(frozen=True)
class Etape:
    titre: str
    ensemble: str  # où elle se monte ; l’image en montre les pièces déjà posées
    sous_etapes: tuple[SousEtape, ...]
    vue: tuple[float, float, float] = DEVANT
    au_mur: bool = False  # pose l’ensemble sur le mur percé : les images le dessinent dès lors


def _q(designation: str, part: Fraction = TOUT) -> tuple[str, Fraction]:
    return designation, part


def _noms(designation: str, sauf: str = "") -> tuple[str, ...]:
    """Les composants de la carte principale de cette désignation."""
    return tuple(c.nom for c in CARTE_PRINCIPALE.composants
                 if c.designation == designation and c.reference != sauf)


S = SousEtape

# Les règles de quincaillerie, par leur désignation (porte/chiffrage.py).
EQUERRES_GUIDAGE = "Équerres du U et des cornières sur les montants (30 mm de cornière à chaque bout)"
RIVETS_GUIDAGE = "Rivets des équerres du U et des cornières (4 par équerre)"
RIVETS_PATTES = "Pattes des capteurs rivetées sur l’aile avant du U (2 rivets par patte)"
VIS_CAPTEURS = "Capteurs reed vissés sur leur patte (2 vis M3 par capteur)"
RONDELLES_CAPTEURS = "Rondelles des vis des capteurs (2 par capteur)"
ECROUS_CAPTEURS = "Écrous des vis des capteurs (2 par capteur)"
RIVETS_CLOISON = "Rivets des équerres de la cloison arrière (4 par équerre)"
RALLONGE = "Rallonge des capteurs, des raccords à la carte (1 m)"
RACCORDS = "Raccords étanches des fils des capteurs sur la rallonge (2 par capteur)"
RALLONGE_COLLEE = "Rallonge collée sur la face avant du U (points de mastic)"
VIS_PATINS = "Patins PEHD vissés à travers les ailes du U"
RIVETS_COUVRE_JOINT = "Rivets du couvre-joint sur le U"
VIS_CAPOT = "Vis du capot sur le couvre-joint et sur le montant (2)"
VIS_ENTRETOISES = "Vis des entretoises (2 par entretoise)"
VIS_MOYEUX = "Moyeux vissés sur la manivelle et sur le levier (3 vis M3 chacun)"
LEVIER = "levier de débrayage"  # le gros plan du couvercle

VISSERIE_CAPTEUR = tuple(_q(x, MOITIE) for x in (VIS_CAPTEURS, RONDELLES_CAPTEURS,
                                                 ECROUS_CAPTEURS, RIVETS_PATTES))

REGLAGES = "Régler au premier essai"  # le titre de la dernière étape

ETAPES: list[Etape] = [
    Etape("La porte finie, sur le mur percé", PORTE, (
        S(("Voici la porte finie, fixée sur le mur déjà percé, vue du côté protégé : le cadre, "
           "le vantail qui coulisse dans son guidage, le capot sur la zone de rangement et le "
           "boîtier au-dessus.",
           "Chaque image cote ce qu’elle pose, en mm, depuis un bord ou un repère visible : les "
           "numéros renvoient au tableau sous l’image (gauche et droite vus du côté protégé). "
           "Toutes ces cotes sont aussi sur la planche 5/6."), apercu=FINIE, cotes=("passage",)),
        S(("On assemble d’abord la porte sur l’établi (étapes 2 à {avant_fixation}), puis on la "
           "fixe à ce mur, à l’étape {fixation}.",
           "Le boîtier se monte ensuite, morceau par morceau, sur la porte fixée au mur. "
           "Préparer l’ouverture du mur avant de commencer (voir « L’ouverture du mur », en tête "
           "de la notice). Les réglages du premier essai se font à la dernière étape, "
           "l’étape {reglages}."),
          apercu=MUR_SEUL, cotes=("ouverture",)),
    )),
    Etape("Découper le U et y visser les patins", PORTE, (
        S(("Avant de commencer, couper les profilés à la scie à métaux, d’équerre, et les ébavurer "
           "(débit sur la planche 3/6) ; les tôles s’achètent découpées.",
           "Le U du haut est le rail de la porte : il guide et porte le haut du vantail.",
           "Y tracer la lumière, dans l’arête haute et avant, aux cotes de l’image. Le pignon du "
           "moteur et son arbre y passent pour atteindre la crémaillère, dans le U : sans elle, le "
           "moteur ne peut pas entraîner le vantail.",
           "La découper : percer à Ø 5 des trous qui se touchent le long du fond, dans l’âme et "
           "dans l’aile ; scier les deux côtés à la scie à métaux ; casser la languette et ébavurer."),
          pieces=("U du haut",), vue=DEVANT, cotes=("lumière",)),
        S(("Les patins sont deux bandes de plastique (PEHD) : le vantail glisse entre elles sans "
           "toucher l’aluminium du U. Aucune colle ne tient sur ce plastique : ils se vissent.",
           "Retourner le U sur sa longueur et le poser à l’envers sur l’établi, ouverture vers le haut, "
           "comme sur l’image : son bord gauche reste à gauche, son aile avant (celle de la lumière) passe "
           "derrière, et le « bas du U » des cotes est en haut.",
           "Percer chaque aile à Ø 4 aux cotes de l’image : {vis_patins} trous, tous les {pas_patins} mm. "
           "Dans l’aile avant, un trou s’en écarte un peu : il laisse la place à la patte d’un capteur.",
           "Serrer un patin contre chaque aile, au ras du bord. Par chaque trou, percer le patin à "
           "Ø 2 sur 10 mm, pas plus, puis visser de l’extérieur, sans écraser le plastique.",
           "Le vantail doit glisser entre les deux patins sans forcer : vérifier avec une chute de tôle."),
          pieces=("Patin PEHD",),
          quincaillerie=(_q(VIS_PATINS),), vue=DANS_LE_U, a_l_envers=True),
    ), vue=DESSOUS),
    Etape("Équiper le vantail", VANTAIL, (
        S(("Poser le vantail à plat sur l’établi, face protégée vers soi.",
           "Dégraisser son chant haut et son bord de fermeture."),
          pieces=("Vantail",)),
        S(("Coller la crémaillère sur le chant haut à l’époxy, dents vers le haut, bout à bout "
           "avec le vantail. La tenir aux serre-joints le temps de la prise.",),
          pieces=("Crémaillère",),
          quincaillerie=(_q("Crémaillère collée sur le chant haut du vantail"),)),
        S(("Coller le boudin EPDM sur le bord de fermeture, au mastic-colle.",),
          pieces=("Boudin EPDM",),
          quincaillerie=(_q("Boudin EPDM collé sur le bord de fermeture"),)),
        S(("Coller l’aimant sur la face protégée du vantail, à son bord arrière, à l’époxy "
           "(position sur la planche 2/6) : dos plat contre le vantail, bride et trous en bas.",),
          pieces=("Aimant",),
          quincaillerie=(_q("Aimant collé sur le vantail"),)),
    )),
    Etape("Assembler le guidage sur le montant côté fermeture", PORTE, (
        S(("Couper trois équerres de 30 mm dans la cornière 30 × 30 × 3 : une pour le U, à une "
           "aile de 20 mm, et deux pour les cornières de la fente basse (sous-étape suivante).",
           "Présenter le montant côté fermeture debout, contre le bout du U, au ras du haut.",
           "Poser l’équerre du U derrière le bout du U, aile de 20 mm contre le montant, au ras "
           "du haut. Percer à Ø 4,9 en place, à travers l’équerre, puis poser les rivets."),
          pieces=("Montant 1", "Équerre du U 1"), vue=DERRIERE,
          quincaillerie=(_q(EQUERRES_GUIDAGE, MOITIE), _q(RIVETS_GUIDAGE, SIXIEME))),
        S(("Poser les deux cornières de la fente basse, ailes debout face à face, à 2 mm du "
           "vantail de chaque côté.",
           "Riveter de même une équerre sur l’aile couchée de chaque cornière et sur le montant."),
          pieces=("Cornière de la fente basse", "Équerre de la cornière avant 1",
                  "Équerre de la cornière arrière 1"),
          quincaillerie=(_q(RIVETS_GUIDAGE, TIERS),)),
    )),
    Etape("Glisser le vantail et fermer le cadre", PORTE, (
        S(("Glisser le vantail équipé par le bout ouvert du guidage : en haut entre les patins, "
           "en bas dans la fente, crémaillère vers le haut, boudin du côté fermeture.",),
          reunit=(VANTAIL,)),
        S(("Poser le montant côté rangement contre le bout du U et le riveter comme le premier : "
           "l’équerre du U derrière le U, aile de 20 mm contre le montant.",),
          pieces=("Montant 2", "Équerre du U 2"), vue=DERRIERE,
          quincaillerie=(_q(EQUERRES_GUIDAGE, MOITIE), _q(RIVETS_GUIDAGE, SIXIEME))),
        S(("Riveter de même une équerre sur l’aile couchée de chaque cornière et sur le montant.",),
          pieces=("Équerre de la cornière avant 2", "Équerre de la cornière arrière 2"),
          montre=("Cornière de la fente basse",),
          quincaillerie=(_q(RIVETS_GUIDAGE, TIERS),)),
        S(("Faire courir le vantail à la main d’un bout à l’autre : il ne doit ni frotter ni coincer.",),
          montre=("Vantail",)),
    )),
    Etape("Poser le couvre-joint", PORTE, (
        S(("Poser le couvre-joint sur le dessus du U, contre le côté du mur, d’un montant à l’autre.",),
          pieces=("Couvre-joint",)),
        S(("Le riveter sur le U tous les {pas_couvre_joint} mm : percer à Ø 4,9 à travers le plat et le U.",),
          montre=("Couvre-joint",),
          quincaillerie=(_q(RIVETS_COUVRE_JOINT),)),
    )),
    Etape("Poser les capteurs", PORTE, (
        S(("Percer la patte aux cotes de l’image : en haut, deux trous Ø 4,9 pour les rivets ; en "
           "bas, deux trous Ø 3,5 pour le capteur. Ébavurer.",
           "Sur l’établi, poser le dos plat du capteur contre la patte, bride en bas. Passer une "
           "vis M3 dans chaque trou de la patte et de la bride ; côté capteur, une rondelle puis un "
           "écrou frein. Serrer sans écraser la bride (1 N·m au plus).",
           "Vantail fermé, présenter la patte contre la face avant du U : le capteur passe sous le "
           "U, en face de l’aimant, à {ecart_capteurs} mm de lui. Percer l’aile avant du U à Ø 4,9 "
           "à travers les deux trous du haut, puis poser les rivets."),
          pieces=("Patte du capteur fermée 1", "Capteur reed fermée 1"),
          quincaillerie=VISSERIE_CAPTEUR, gros_plan="capteur « fermée »", vue=DEVANT),
        S(("Faire de même avec le capteur « ouverte » : percer sa patte, l’y visser, puis ouvrir "
           "le vantail à fond et riveter la patte au U, le capteur en face de l’aimant.",),
          pieces=("Patte du capteur ouverte 1", "Capteur reed ouverte 1"),
          quincaillerie=VISSERIE_CAPTEUR, gros_plan="capteur « ouverte »", vue=DEVANT),
        S(("Les fils des capteurs (300 mm) n’atteignent pas le boîtier : les prolonger par la "
           "rallonge, 1 m de câble à 4 conducteurs. Deux conducteurs par capteur, dans l’ordre "
           "que l’on veut ; noter la couleur de chaque paire.",
           "Un raccord étanche est un manchon qui soude et isole deux fils quand on le chauffe : "
           "l’anneau d’étain du milieu les soude, la colle des deux bouts empêche l’eau d’entrer. "
           "Il en faut un par fil, quatre en tout.",
           "Mener les fils des deux capteurs jusqu’au milieu, devant le U. Glisser un manchon sur "
           "chaque fil, croiser les brins dénudés sous l’anneau d’étain et chauffer au décapeur "
           "jusqu’à ce que l’étain fonde et que la colle déborde aux deux bouts.",
           "Coller la rallonge contre la face avant du U, entre les rivets des pattes et les vis des patins, "
           "par des points de mastic-colle ; y tenir aussi les fils, loin du vantail. Laisser son "
           "autre bout libre, côté passage, jusqu’au câblage du boîtier."),
          montre=("Capteur reed", "Patte du capteur"), cable="rallonge", vue=DEVANT,
          quincaillerie=(_q(RALLONGE), _q(RACCORDS), _q(RALLONGE_COLLEE))),
    ), vue=DESSOUS),
    Etape("Fermer la zone de rangement", PORTE, (
        S(("Couper deux équerres dans la cornière.",
           "Poser la cloison derrière le vantail, côté mur, à 2 mm du dos du vantail et au-delà "
           "de son boudin quand il est rangé."),
          pieces=("Cloison arrière",),
          quincaillerie=(_q("Équerres de la cloison arrière, en haut et en bas "
                            "(30 mm de cornière chacune)"),)),
        S(("Riveter l’équerre du haut sur la cloison et sur le dos du U (aile de 20 mm contre "
           "la cloison).",),
          pieces=("Équerre de la cloison 1",), montre=("Cloison arrière",),
          quincaillerie=(_q(RIVETS_CLOISON, MOITIE),)),
        S(("Riveter l’équerre du bas sur la cloison et sur l’aile couchée de la cornière côté mur.",
           "Vérifier à la main que le vantail passe sans toucher la cloison."),
          pieces=("Équerre de la cloison 2",), montre=("Cloison arrière",),
          quincaillerie=(_q(RIVETS_CLOISON, MOITIE),)),
    ), vue=DERRIERE),
    Etape("Poser le support du boîtier", PORTE, (
        S(("Plier le support à angle droit sur un bord franc (étau, cornière serrée), ailes "
           "selon la planche 3/6.",
           "Poser l’aile basse du support sur le dessus du U, au-dessus du passage, contre le bord "
           "du couvre-joint, aile haute côté protégé (position sur la planche 3/6)."),
          pieces=("Support du boîtier",)),
        S(("La riveter sur le U (4 rivets).",),
          montre=("Support du boîtier",),
          quincaillerie=(_q("Support du boîtier riveté sur le U (4 rivets)"),)),
    )),
    Etape("Fixer le cadre au mur", PORTE, (
        S(("Partir du mur percé : vérifier l’ouverture, {largeur} × {hauteur} mm d’équerre, et le "
           "mur plein autour (voir « L’ouverture du mur »).",
           "Présenter le cadre contre le mur, côté protégé vers soi, le passage en face de "
           "l’ouverture : le dessus des cornières de la fente basse au ras du bas de l’ouverture, "
           "le dessous du U au ras de son haut, la face intérieure du montant côté fermeture à "
           "{retrait} mm de son bord. Le mettre de niveau."),
          montre=("Montant",), cotes=("pose au mur",)),
        S(("Pointer les trous des montants sur le mur (ou les tracer depuis le coin bas de "
           "l’ouverture, cotes sur le dessin du mur) ; retirer le cadre, percer à Ø 10 et poser "
           "les chevilles.",),
          montre=("Montant",),
          quincaillerie=(_q("Fixation au mur : une cheville par tire-fond (mur en maçonnerie)"),)),
        S(("Remettre le cadre en place ; visser un tire-fond avec sa rondelle dans chaque trou, "
           "sans déformer les montants.",),
          montre=("Montant",),
          quincaillerie=(_q("Fixation au mur : un tire-fond par trou des montants"),
                         _q("Fixation au mur : une rondelle par tire-fond"))),
    ), au_mur=True),
    Etape("Préparer la boîte", BOITIER, (
        S(("Sur l’établi, percer la boîte et son couvercle selon la planche 4/6 (foret étagé), "
           "ébavurer. Le couvercle, livré avec elle, est dessiné à sa gauche.",
           "Le passage de l’arbre est une lumière, car l’arbre monte quand on débraye : percer deux trous "
           "Ø 9, l’un {debrayage} mm au-dessus de l’autre, et limer ce qui reste entre eux.",
           "La boîte est vendue {indice} : elle ne laisse pas entrer l’eau. Pour qu’elle le reste, "
           "chaque trou percé sera refermé par sa pièce. {etancheites}.",
           "Ne percer aucun autre trou, pas même les trous de fixation amorcés dans le fond : ils "
           "restent bouchés."),
          pieces=("Boîte étanche",), cotes=("perçages",), a_cote=("Couvercle",)),
        S(("Visser les deux presse-étoupes dessous, leur joint plat dehors contre la boîte, l’écrou dedans.",),
          pieces=("Presse-étoupe",), vue=DESSOUS),
    )),
    Etape("Fixer la boîte sur son support", PORTE, (
        S(("Adosser le fond de la boîte à l’aile haute du support, le passage de l’arbre en face "
           "de la lumière du U.",
           "Tracer sur l’aile les quatre trous du fond. Retirer la boîte, percer l’aile à Ø 4,5, "
           "ébavurer, remettre la boîte."),
          reunit=(BOITIER,)),
        S(("Visser la boîte sur le support par les trous du fond : vis par l’intérieur, une "
           "rondelle de chaque côté, écrou frein derrière l’aile.",
           "Un cordon de mastic autour de chaque vis, côté intérieur."),
          montre=("Boîte étanche", "Support du boîtier"),
          quincaillerie=(_q("Boîte vissée sur le support par les trous du fond (4 vis M4)"),
                         _q("Écrous des vis du support (4)"),
                         _q("Rondelles des vis du support (2 par vis)"),
                         _q("Étanchéité des vis du support dans le fond de la boîte"))),
    )),
    Etape("Monter le moteur sur la platine", PLATINE, (
        S(("Sur l’établi, découper la platine et sa fenêtre et percer ses trous selon la planche 6/6 "
           "(pivot, guidage, bout de l’axe du levier, contact, vis de la platine). Ses coins sont coupés : "
           "les colonnes des vis du couvercle et les presse-étoupes y passent.",
           "Percer les trous des entretoises en y présentant les cartes."),
          pieces=("Platine moteur",)),
        S(("Découper le berceau selon la planche 6/6. C’est la tôle qui porte le moteur : elle pivote de "
           "quelques degrés pour sortir le pignon des dents.",
           "Graisser son dos et le poser sur la platine. Passer les deux vis par le dos de la platine : "
           "la plus loin de la fenêtre est le pivot, l’autre guide le berceau dans sa lumière.",
           "Une rondelle et un écrou frein sur chacune : serrer, puis desserrer d’un quart de tour. Le "
           "berceau doit tourner à la main, sans ballotter."),
          pieces=("Berceau du moteur",),
          quincaillerie=(_q("Pivot et guidage du berceau sur la platine (2 vis M4)"),
                         _q("Rondelles du pivot et du guidage (2)"),
                         _q("Écrous du pivot et du guidage (2)"))),
        S(("Visser le motoréducteur sur le berceau, par le dos, à travers la fenêtre de la platine, "
           "sortie du réducteur vers l’arrière.",
           "Les têtes de ces vis et l’arbre montent dans la fenêtre avec le berceau : rien ne doit y toucher."),
          pieces=("Moteur",),
          quincaillerie=(_q("Moteur vissé sur le berceau (4 vis M3)"),)),
        S(("L’accouplement prolonge la sortie du moteur par l’arbre : l’emmancher sur la sortie du "
           "réducteur, côté 6 mm, presque contre lui, et y enfoncer l’arbre jusqu’à son milieu.",
           "Serrer ses vis de pression. Il doit tourner et monter avec le berceau sans rien toucher."),
          pieces=("Accouplement", "Arbre"), vue=DERRIERE),
    )),
    Etape(ELECTRONIQUE, PLATINE, (
        S(("Dessiner les repères de l’image au feutre fin sur la carte : lettres le long des deux grands "
           "côtés, numéros le long des deux petits. Au dos, les lettres vont de droite à gauche.",
           "Percer ses quatre trous d’angle à Ø 3,2 mm. Couper les deux supports de l’ESP32 à 22 contacts.",
           "Poser chaque pièce du côté des pastilles repérées, pattes dans les trous du tableau. Retourner "
           "la carte, souder chaque patte, couper ce qui dépasse.",
           "Ces résistances et ces condensateurs n’ont pas de sens. Lire la valeur d’une résistance au "
           "multimètre avant de la souder."),
          pieces=("Carte principale", "Support de l’ESP32", *_noms("Résistance", sauf="R3"),
                  "Condensateur 100 nF"), ensemble=CARTE, plan=CARTE),
        S(("Souder les borniers au bord de la carte, l’entrée des fils vers l’extérieur. Un bornier à "
           "quatre bornes est fait de deux borniers de deux, côte à côte.",
           "Souder les deux diodes, le fusible, le condensateur de 100 µF et les micro-interrupteurs. "
           "Les diodes et ce condensateur ont un sens : l’anneau et la patte + se placent comme le dit "
           "le tableau."),
          pieces=(*_noms("Bornier"), "Fusible réarmable", "Diode Schottky", "Diode anti-retour",
                  "Condensateur 100 µF", "Micro-interrupteurs"), ensemble=CARTE, plan=CARTE),
        S(("Souder d’abord sa barrette sous chaque module, puis le module sur la carte, dans les trous du "
           "tableau. Le transistor se soude sur son adaptateur avant.",
           "Sur le DRV8871, retirer la résistance de limite de courant et souder R3 à sa place : elle "
           "borne la force du moteur. Y monter son bornier du moteur.",
           "La pile CR1220 du DS3231 se loge sous lui : la mettre avant de le souder, puce dessus, et tenir "
           "son circuit à {leve_ds3231} mm de la carte, pour que la pile ne la touche pas.",
           "L’ESP32 attend la sous-étape 14.8."),
          pieces=("Module DRV8871", "Résistance R3 1", "Module INA219", "Module DS3231", "Module RS-485",
                  "Abaisseur 5 V", "Transistor de coupure"), ensemble=CARTE, plan=CARTE,
          liaisons=("module",)),
        S(("Relier au dos de la carte, avec du fil isolé, les trous de chaque ligne du tableau, dans "
           "l’ordre. Les mots disent la pièce, la parenthèse son trou.",
           "Ici, prendre le fil de 0,5 mm² : c’est le courant du moteur et de la réserve.",
           "Ne jamais relier le 0 V du câble (J1, J2 IN−) au 0 V de la carte : le chargeur ne limiterait "
           "plus son courant."),
          montre=("Carte principale",), ensemble=CARTE, plan=CARTE, liaisons=("alimentation",)),
        S(("Faire de même, au fil fin, pour le 0 V de la carte et le 3,3 V : une couleur de fil par ligne.",
           "Le 0 V passe par beaucoup de trous : cocher chaque trou une fois soudé."),
          montre=("Carte principale",), ensemble=CARTE, plan=CARTE, liaisons=("0 V et 3,3 V",)),
        S(("Relier le pilote du moteur, le codeur, l’horloge, la mesure de courant et le bus.",
           "Les broches A et B du module RS-485 sont deux pastilles à son bout droit : y souder un fil "
           "directement."),
          montre=("Carte principale",), ensemble=CARTE, plan=CARTE, liaisons=("moteur, horloge et bus",)),
        S(("Relier les capteurs, le contact « débrayée », le bouton, la LED et les micro-interrupteurs.",),
          montre=("Carte principale",), ensemble=CARTE, plan=CARTE, liaisons=("capteurs et commandes",)),
        S(("Rien n’est branché. Multimètre sur « continuité » : chaque ligne des quatre tableaux "
           "précédents doit sonner d’un bout à l’autre.",
           "Puis chercher les courts-circuits : J3 + et J3 − ne doivent pas sonner, ni J1 12V et J1 0V, "
           "ni le 3,3 V ({trou_3v3}) et le 0 V ({trou_0v}), ni le 5 V ({trou_5v}) et le 0 V. Un bip bref qui s’arrête est un "
           "condensateur qui se charge.",
           "J1 0V et J3 − ne doivent pas sonner non plus.",
           "Tout est bon : retirer la LED d’alimentation de l’ESP32, qui viderait la réserve, puis "
           "l’enficher dans ses deux supports, antenne au bord gauche."),
          pieces=("Module ESP32-S3",), ensemble=CARTE, plan=CARTE),
        S(("Recouper la plaque de 100 × 50 à 90 mm et y tracer les repères de l’image. Percer les quatre "
           "trous d’angle à Ø 3,2 mm et agrandir à Ø 2 mm les trous des supercondensateurs.",
           "Les supercondensateurs sont neufs et vides. Chacun a un sens : la patte − est du côté de la bande "
           "imprimée. Les poser comme le dit le tableau, puis souder.",
           "Au dos, souder les six résistances entre les deux pattes de chaque cellule, puis les fils du "
           "tableau, en fil de 0,5 mm². Ne rien brancher sur J8."),
          pieces=("Carte de la réserve", "Supercondensateur", "Résistance", "Bornier J8 1"),
          ensemble=RESERVE, plan=RESERVE, liaisons=("carte de la réserve",)),
        S(("Attention : une réserve chargée ne pique pas, mais un court-circuit fait fondre un outil. "
           "Retirer bagues et bracelets, garder la carte sur du bois, ne rien poser dessus.",
           "Le chargeur remplit la réserve. Vides, les supercondensateurs prendraient tout le courant que "
           "l’alimentation peut donner : il limite le courant, et cesse de charger à la bonne tension. Son "
           "écran, ses deux boutons et sa molette ne servent qu’à le régler, ici ; ensuite il travaille seul, "
           "couvercle fermé.",
           "Brancher le 12 V sur IN+ et IN−, rien sur OUT. Appuyer sur U/I, le bouton du bas : un chiffre de "
           "la tension clignote. Tourner la molette le change, appuyer sur la molette passe au chiffre "
           "suivant. Régler 2,50 V.",
           "Appuyer encore sur U/I : c’est le tour du courant. Régler 0,50 A de même, puis appuyer une "
           "dernière fois sur U/I pour sortir (il sort seul après 10 s sans geste). SW, le bouton du "
           "haut, ne change que l’affichage.",
           "Hors réglage, appuyer sur la molette allume ou coupe la sortie : le voyant ON le dit. Ne pas la "
           "tourner alors, elle changerait la tension. Couper la sortie.",
           "Relier OUT+ à la patte + de la cellule 1 et OUT− à sa patte −, puis allumer la sortie. "
           "Attendre que le courant tombe presque à zéro (une dizaine de minutes), couper la sortie. "
           "Faire de même pour les cellules 2 à 6, une par une.",
           "Mesurer chaque cellule : 2,5 V, jamais plus de 2,7 V. Toute la réserve fait alors 15 V.",
           "Débrancher la dernière cellule, rien sur OUT. Par les mêmes gestes, régler 15,00 V et 0,50 A.",
           "Puis appuyer longuement sur U/I : l’écran montre OPEN OFF ou OPEN ON. Appuyer longuement sur la "
           "molette jusqu’à lire OPEN ON (la sortie s’allumera dès que le chargeur reçoit du courant), puis "
           "longuement sur U/I pour sortir.",
           "Vérifier : couper puis remettre le 12 V. L’écran doit montrer 15,00 V et le voyant ON s’allumer "
           "seul. Débrancher le chargeur et couvrir la carte de la réserve."),
          pieces=("Chargeur",), montre=("Supercondensateur",), ensemble=RESERVE),
        S(("Visser quatre entretoises par carte et quatre pour le chargeur, au-dessus du moteur, vis par "
           "le dos de la platine.",
           "Relever d’abord la place des trous sur le chargeur lui-même : son fabricant ne la donne pas."),
          montre=("Platine moteur",),
          quincaillerie=(_q("Entretoises des deux cartes et du chargeur sur la platine (4 chacun)"),
                         _q(VIS_ENTRETOISES, MOITIE))),
        S(("Visser la carte principale, le chargeur et la carte de la réserve sur leurs entretoises.",
           "Brancher le chargeur et le moteur selon le tableau, en fil de 0,5 mm² (le codeur en fil fin).",
           "Ne pas relier la réserve : elle est chargée. J8 se branche en dernier, à la sous-étape "
           "{reserve}."),
          reunit=(CARTE, RESERVE), liaisons=("chargeur", "moteur"),
          quincaillerie=(_q(VIS_ENTRETOISES, MOITIE),)),
        S(("Couper la lame du contact « débrayée » à 32 mm de sa charnière, l’ébavurer.",
           "Le visser debout au bout du berceau, la lame de son côté et vers le bas. Une rondelle entre lui et la "
           "platine à chaque vis : la lame passe ainsi devant le berceau sans le toucher. Écrous derrière "
           "la platine.",
           "Relier J6 à ses cosses COM et NO : le contact se ferme quand le pignon est sorti des dents."),
          pieces=("Contact débrayée",), liaisons=("contact",),
          quincaillerie=(_q("Contact « débrayée » vissé sur la platine (2 vis M3)"),
                         _q("Rondelles entre le contact « débrayée » et la platine (2)"),
                         _q("Écrous du contact « débrayée » (2)"))),
    )),
    Etape("Poser la platine dans la boîte", PORTE, (
        S(("Graisser le joint à lèvre (graisse silicone) et le tenir dehors contre le fond de la boîte, "
           "devant la lumière de l’arbre, le côté du petit ressort vers le U.",
           "Passer une vis dans chacun des quatre trous de la platine et visser une entretoise derrière : "
           "elle tient la platine au-dessus des vis du support.",
           "Glisser l’arbre dans la lumière du fond, dans le joint, puis dans la lumière du U ; poser la "
           "platine équipée, ses quatre entretoises sur les plots du fond.",
           "Le joint n’est pas fixé à la boîte : il monte et descend avec l’arbre, et couvre toujours "
           "toute la lumière."),
          pieces=("Joint à lèvre",), reunit=(PLATINE,),
          quincaillerie=(_q("Cales de la platine, une par plot (4 entretoises)"),)),
        S(("Visser les quatre vis dans les plots, à la main : elles taillent leur filet dans le "
           "plastique. Arrêter dès que la platine ne bouge plus.",
           "Les quatre têtes se voient de devant : deux au-dessus des cartes, une de chaque côté."),
          montre=("Platine moteur",),
          quincaillerie=(_q("Platine vissée dans les plots de la boîte (4 vis M3)"),)),
    )),
    Etape("Monter le pignon", PORTE, (
        S(("Enfiler le pignon sur l’arbre dans la lumière du U, centré sur la crémaillère.",),
          pieces=("Pignon",)),
        S(("Serrer sa vis de pression : le pignon entre dans les dents de la crémaillère sur toute "
           "leur hauteur (l’engrènement se vérifie au premier essai, étape {reglages}).",),
          montre=("Pignon", "Crémaillère")),
    ), vue=DESSUS),
    Etape("Poser le capot", PORTE, (
        S(("Plier le capot à angle droit sur un bord franc (étau, cornière serrée), ailes selon "
           "la planche 3/6.",
           "Coller un carré de mousse de 30 mm sur sa face avant, au milieu de la lumière de l’arbre, et "
           "découper la mousse au bord de cette lumière. Une fois le capot en place, elle presse le joint à "
           "lèvre contre la boîte : l’eau n’entre pas par le passage de l’arbre.",
           "Le poser sur la zone de rangement, l’arbre dans sa lumière ; sa face avant couvre le "
           "bord du montant côté rangement."),
          pieces=("Capot", "Mousse du joint")),
        S(("Le visser sur le couvre-joint tous les {pas_capot} mm et, par sa face avant, sur le montant "
           "côté rangement (2 vis).",),
          montre=("Capot",),
          quincaillerie=(_q(VIS_CAPOT),)),
    )),
    Etape("Équiper le couvercle", COUVERCLE, (
        S(("Sur l’établi, monter le bouton local dans son trou du couvercle.",),
          pieces=("Couvercle", "Bouton local")),
        S(("Monter la LED tricolore dans son support, puis dans son trou.",),
          pieces=("LED tricolore",)),
        S(("L’axe du levier traverse le couvercle par un presse-étoupe, serré sur l’axe : c’est lui qui "
           "garde la boîte étanche.",
           "Passer le presse-étoupe par l’intérieur, son chapeau et son joint plat dedans.",
           "Dehors, enfiler la patte du ressort (découpée et pliée selon la planche 6/6), le pli en haut, "
           "puis l’écrou. Serrer, la patte d’équerre avec le couvercle."),
          pieces=("Presse-étoupe du levier", "Patte du ressort"), gros_plan=LEVIER),
        S(("Couper l’axe et découper la manivelle selon la planche 6/6. Limer un petit méplat sur l’axe là "
           "où porte chaque vis de pression.",
           "Visser le moyeu sur la manivelle (3 vis) et y monter le téton : une vis M4, son écrou frein "
           "bien serré. Fixer ce moyeu près du bout de l’axe, à la cote de l’image.",
           "Enfiler la bague d’arrêt. Graisser l’axe et le passer par l’intérieur dans le presse-étoupe ; "
           "serrer la bague contre le chapeau : l’axe ne peut plus sortir.",
           "Serrer le chapeau jusqu’à ce que l’axe tourne encore, mais en freinant un peu."),
          pieces=("Axe du levier", "Moyeu de la manivelle 1", "Manivelle", "Bague d’arrêt"),
          vue=DERRIERE, gros_plan=LEVIER,
          quincaillerie=(_q(VIS_MOYEUX, MOITIE), _q("Téton de la manivelle (une vis M4)"),
                         _q("Écrou du téton"))),
        S(("Découper le levier selon la planche 6/6 et le visser sur le second moyeu (3 vis).",
           "L’enfiler dehors au bout de l’axe, la longue poignée du côté opposé à la patte. Tourner l’axe pour que le téton de "
           "la manivelle soit juste dessous, le levier horizontal, puis serrer les vis de pression."),
          pieces=("Moyeu du levier 1", "Levier de débrayage"), gros_plan=LEVIER,
          quincaillerie=(_q(VIS_MOYEUX, MOITIE),)),
        S(("Accrocher une boucle du ressort dans le trou du pli de la patte, l’autre dans le trou au bout "
           "court du levier.",
           "Essayer : lever la poignée (flèche de l’image) tend le ressort ; lâchée, elle redescend seule."),
          pieces=("Ressort du levier",), gros_plan=LEVIER),
    )),
    Etape("Câbler le boîtier", PORTE, (
        S(("Passer le câble du bus et la rallonge des capteurs par leurs presse-étoupes ; les "
           "brancher selon le tableau. Le câble du bus va au bornier J1 : 12 V, 0 V, A et B, dans cet ordre.",
           "La rallonge sort du capot par son bout ouvert, au-dessus du passage, longe le capot "
           "sous la boîte et fait sa propre boucle d’égouttage avant de monter à son presse-étoupe.",
           "Brancher le bouton et la LED. Laisser le couvercle ouvert : l’adresse Modbus se "
           "règle à l’étape suivante."),
          montre=("Presse-étoupe", "Carte principale"), cable="capteurs", liaisons=("boîtier",)),
        S(("Vérifier que le 12 V est coupé. Couper et dénuder les deux fils de la réserve, en 0,5 mm² : "
           "un rouge, un noir.",
           "Les visser d’abord sur J3 de la carte principale, puis sur J8 de la carte de la réserve : le − "
           "d’abord, le + ensuite. Les deux bouts libres ne doivent jamais se toucher.",
           "Rouge sur + aux deux bouts, noir sur − : inversée, la réserve détruirait la carte."),
          montre=("Carte de la réserve", "Carte principale"), liaisons=("réserve",)),
        S(("Les presse-étoupes sont sous la boîte pour que l’eau ne remonte pas le long des câbles "
           "jusque dans la boîte : elle coule vers le bas et goutte avant de les atteindre.",
           "Dehors, laisser le câble du bus descendre sous son presse-étoupe en une boucle "
           "d’égouttage, son creux {boucle} mm plus bas, puis remonter contre le capot : ce creux "
           "est le point le plus bas du câble, l’eau goutte là.",
           "Le mener le long du capot jusqu’au montant côté rangement, contourner le montant et "
           "le faire suivre le mur, au-delà du cadre, jusqu’au contrôleur. Il reste du côté "
           "protégé, au-dessus de la zone de rangement puis contre le mur : jamais devant le "
           "passage.",
           "Recommandation de pose : une attache tous les {pas_attaches} mm au plus (collier sur "
           "embase adhésive sur le capot, sans le percer ; cheville et collier sur le mur), câble "
           "posé sans tension. S’il arrive d’en bas, le faire descendre le long du mur de même, "
           "au-delà du montant, en gardant la boucle sous le presse-étoupe."),
          montre=("Presse-étoupe câble 1",), cable="bus", cotes=("câble",)),
    )),
    # Les réglages du premier essai, en dernier (ticket #25) : l’adresse,
    # couvercle ouvert, puis la porte fermée et sous tension.
    Etape(REGLAGES, PORTE, (
        S(("Adresse Modbus : régler les {interrupteurs} micro-interrupteurs de la carte ; "
           "l’adresse est leur valeur binaire + 1, de {premiere_adresse} à {derniere_adresse}.",
           "Une adresse différente par porte du bus (voir le contrat d’API)."),
          montre=("Carte principale", "Micro-interrupteurs")),
        S(("Fermer le couvercle : le bout de l’axe entre dans son trou de la platine, qui le guide. Bouger "
           "doucement le levier jusqu’à ce que le téton tombe dans la lumière du berceau, puis visser le "
           "couvercle.",
           "Brancher le 12 V. Après quelques minutes, la réserve doit mesurer 15 V et chaque cellule moins "
           "de 2,7 V (2,8 V sur une carte commandée toute faite)."),
          reunit=(COUVERCLE,)),
        S(("Débrayage : lever la poignée du levier jusqu’en butée et la tenir. Le berceau pivote et lève "
           "le moteur et le pignon de {debrayage} mm, hors des dents.",
           "Levier levé, pousser le vantail à la main d’un bout à l’autre : c’est ainsi qu’on ouvre la porte "
           "sans courant. Le contact « débrayée » se ferme.",
           "Lâcher le levier : le ressort rentre le pignon dans les dents et la porte est de nouveau bloquée. "
           "Si le levier ne redescend pas à fond, deux dents se touchent par la pointe : pousser le vantail de "
           "quelques millimètres."),
          montre=("Levier de débrayage",)),
        S(("Engrènement (pignon et crémaillère sous le capot) : commander une ouverture puis une fermeture. Le pignon (module "
           "{module}, {dents_pignon} dents) entre dans les dents de la crémaillère sur toute leur "
           "hauteur, sans point dur sur la course.",
           "Aux deux bouts de la course, la crémaillère dépasse l’axe du pignon d’au moins "
           "{marge_engrenement} mm."),
          montre=("Pignon", "Crémaillère")),
        S(("Aimants face aux capteurs (sous le U) : porte fermée, le capteur « fermée » bascule ; porte "
           "ouverte, le capteur « ouverte ». Sinon, rapprocher le capteur de l’aimant : "
           "une rondelle M3 de plus sur chaque vis, entre la patte et le capteur.",
           "Écart entre l’aimant et chaque capteur : {ecart_capteurs} mm ; le fabricant donne une "
           "détection à {portee_capteurs} mm garantis."),
          montre=("Aimant", "Capteur reed")),
    )),
]


def _commandees() -> tuple[SousEtape, ...]:
    """Les sous-étapes de l’électronique quand les cartes sont commandées toutes faites :
    les leurs, puis celles de la version à la main qui ne changent pas."""
    main = next(e for e in ETAPES if e.titre == ELECTRONIQUE).sous_etapes
    entretoises, vissage, contact = main[-3:]
    reglage = next(s for s in main if "Chargeur" in s.pieces).consignes
    ecran, tension, courant, sortie = reglage[1:5]
    ouverture_auto = next(c for c in reglage if "OPEN OFF" in c)
    return (
        S(("Ces cartes n’ont encore jamais été essayées. Faire chaque contrôle dans l’ordre ; s’arrêter au premier "
           "qui ne donne pas le résultat écrit.",
           "Comparer la carte reçue à l’image : rien ne manque, rien n’est de travers, aucune goutte de soudure ne "
           "joint deux pattes.",
           "Rien n’est branché. Multimètre sur « continuité ». Ces bornes ne doivent pas sonner entre elles : "
           "J3 + et J3 −, J1 12V et J1 0V, J1 0V et J3 −. Un bip bref qui s’arrête est un condensateur qui se "
           "charge.",
           "Dans la barrette P1 (celle du bas), antenne à gauche, les contacts se comptent de gauche à droite : le 1 "
           "est le 3,3 V, le 21 le 5 V, le 22 le 0 V. Le 22 ne doit sonner ni avec le 1, ni avec le 21."),
          pieces=("Carte principale",), ensemble=CARTE, plan=CARTE_COMMANDEE),
        S((ecran, tension.replace("Régler 2,50 V", "Régler 15,00 V"), courant, sortie, ouverture_auto,
           "Vérifier, rien sur OUT : couper puis remettre le 12 V. L’écran doit montrer 15,00 V et le voyant ON "
           "s’allumer seul. Couper le 12 V."),
          pieces=("Chargeur",), ensemble=RESERVE),
        S(("L’ESP32 n’est pas encore enfiché. 12 V coupé, relier OUT+ du chargeur à J3 + et OUT− à J3 −, rouge sur "
           "+, noir sur −.",
           "Multimètre sur « tension continue ». Remettre le 12 V et mesurer dans la barrette P1 entre le contact 21 "
           "et le contact 22 : entre 4,8 et 5,2 V. Les pointes ne doivent pas se toucher.",
           "Autre valeur, odeur ou puce brûlante : couper aussitôt et ne pas enficher l’ESP32, il serait détruit.",
           "Tout est bon : couper le 12 V et retirer les deux fils de J3. Attendre que la tension entre J3 + et "
           "J3 − tombe sous 1 V."),
          montre=("Carte principale",), ensemble=CARTE, plan=CARTE_COMMANDEE),
        S(("Glisser la pile dans son support, le + vers le haut.",
           "Retirer la LED d’alimentation de l’ESP32, qui viderait la réserve.",
           "L’enficher dans les barrettes P1 et P2, antenne à gauche, au bord de la carte. Vérifier que ses 44 "
           "broches sont entrées, sans décalage."),
          pieces=("Pile CR1220", "Module ESP32-S3"), ensemble=CARTE, plan=CARTE_COMMANDEE),
        S(("La carte de la réserve arrive avec ses six supercondensateurs et son bornier. S’il en manque, suivre la "
           "page « Cartes électroniques » du site avant d’aller plus loin.",
           "Sur chacun, la bande imprimée marque la patte − : elle doit être du côté opposé au « + » de la carte. "
           "Un seul à l’envers : ne pas se servir de la carte.",
           "Multimètre sur « continuité » : J8 + et J8 − ne doivent pas sonner en continu."),
          pieces=("Carte de la réserve",), ensemble=RESERVE, plan=RESERVE_COMMANDEE),
        S(("Attention : une réserve chargée ne pique pas, mais un court-circuit fait fondre un outil. Retirer bagues "
           "et bracelets. Retourner la carte sur du bois, debout sur ses six supercondensateurs, et ne rien poser "
           "dessus.",
           "12 V coupé, relier OUT+ du chargeur à J8 + et OUT− à J8 −. Vérifier le sens deux fois : inversée, la "
           "réserve serait détruite.",
           "Remettre le 12 V. Les six cellules se chargent ensemble, en une dizaine de minutes : la carte les "
           "équilibre seule, rien à charger une par une.",
           "Pendant la charge, mesurer chaque cellule entre ses deux pattes, l’une après l’autre, sans arrêt. Si "
           "l’une dépasse 2,8 V, couper le 12 V aussitôt et ne pas se servir de la carte.",
           "Les résistances sous la carte chauffent quand une cellule se vide : ne pas les toucher.",
           "À la fin, J8 mesure 15 V et chaque cellule entre 2,3 et 2,8 V. Couper le 12 V, retirer les fils de J8 "
           "et couvrir la carte."),
          montre=("Carte de la réserve", "Chargeur"), ensemble=RESERVE),
        entretoises,
        replace(vissage, liaisons=("chargeur", "moteur commandée"), consignes=(
            vissage.consignes[0],
            "Brancher le chargeur et le moteur selon le tableau, en fil de 0,5 mm² (le codeur en fil fin). Les deux "
            "fils du moteur vont au bornier J9.",
            *vissage.consignes[2:])),
        contact,
    )


def _nues() -> tuple[SousEtape, ...]:
    """Les sous-étapes de l’électronique sur les circuits nus : les mêmes pièces
    qu’à la main, sans un seul fil entre elles ; puis, à partir de la charge de
    la réserve, celles de la version à la main."""
    main = next(e for e in ETAPES if e.titre == ELECTRONIQUE).sous_etapes
    basses, hautes, modules = main[:3]
    charge = next(i for i, s in enumerate(main) if "Chargeur" in s.pieces)
    return (
        S(("Ces circuits n’ont encore jamais été essayés. Faire chaque contrôle dans l’ordre ; s’arrêter au premier "
           "qui ne donne pas le résultat écrit.",
           "Rien à percer ni à relier : les pistes de la carte font les liaisons. Le nom et la valeur de chaque pièce "
           "sont imprimés à sa place.",
           "Couper les deux supports de l’ESP32 à 22 contacts. Commencer par les résistances, puis les condensateurs, "
           "puis les supports.",
           "Poser chaque pièce du côté imprimé, retourner la carte, souder chaque patte, couper ce qui dépasse. "
           "Laisser vides les petits trous sans anneau doré : ils relient les deux faces.",
           "Ces résistances et ces condensateurs n’ont pas de sens. Lire la valeur d’une résistance au "
           "multimètre avant de la souder."),
          pieces=basses.pieces, ensemble=CARTE, plan=CARTE_NUE),
        S((hautes.consignes[0],
           "Souder les deux diodes, le fusible, le condensateur de 100 µF et les micro-interrupteurs. Les diodes et "
           "ce condensateur ont un sens : l’anneau va du côté du trait épais imprimé, la patte + (la plus longue) du "
           "côté du « + »."),
          pieces=hautes.pieces, ensemble=CARTE, plan=CARTE_NUE),
        S(("Souder d’abord sa barrette sous chaque module, puis le module sur la carte, à la place qui porte son nom. "
           "Le transistor se soude sur son adaptateur avant.",
           *modules.consignes[1:3],
           "Le module RS-485 a deux pastilles à son bout droit, A+ et B−, au-dessus des deux trous allongés de la "
           "carte. Passer dans chacune un bout de patte coupée et le souder en haut et en bas."),
          pieces=modules.pieces, ensemble=CARTE, plan=CARTE_NUE, liaisons=("module",)),
        S(("Rien n’est branché. Multimètre sur « continuité ». Ces bornes ne doivent pas sonner entre elles : J3 + et "
           "J3 −, J1 12V et J1 0V, J1 0V et J3 −. Un bip bref qui s’arrête est un condensateur qui se charge.",
           "Dans le support du bas, antenne à gauche, les contacts se comptent de gauche à droite : le 1 est le "
           "3,3 V, le 21 le 5 V, le 22 le 0 V. Le 22 ne doit sonner ni avec le 1, ni avec le 21.",
           "Tout est bon : retirer la LED d’alimentation de l’ESP32, qui viderait la réserve, puis "
           "l’enficher dans ses deux supports, antenne au bord gauche."),
          pieces=("Module ESP32-S3",), ensemble=CARTE, plan=CARTE_NUE),
        S(("Retourner le circuit de la réserve. Au dos, souder d’abord les six résistances couchées à plat : étamer "
           "une pastille, y poser une patte, chauffer, puis souder l’autre. Couper ce qui dépasse.",
           "De l’autre côté, souder le bornier J8, l’entrée des fils vers le bord.",
           "Les supercondensateurs sont neufs et vides. Chacun a un sens : la patte − est du côté de la bande "
           "imprimée, la patte + va dans la pastille carrée, près du « + » de la carte. Les poser à fond, puis "
           "souder leurs douze pattes au dos.",
           "Multimètre sur « continuité » : J8 + et J8 − ne doivent pas sonner en continu. Ne rien brancher sur J8."),
          pieces=("Carte de la réserve", "Supercondensateur", "Résistance", "Bornier J8 1"),
          ensemble=RESERVE, plan=RESERVE_NUE),
        *main[charge:],
    )


def _avec(sous_etapes: tuple[SousEtape, ...]) -> list[Etape]:
    return [replace(e, sous_etapes=sous_etapes) if e.titre == ELECTRONIQUE else e for e in ETAPES]


ETAPES_NUE, ETAPES_COMMANDEE = _avec(_nues()), _avec(_commandees())
ETAPES_PAR_FACON = {A_LA_MAIN: ETAPES, NUE: ETAPES_NUE, COMMANDEE: ETAPES_COMMANDEE}


@dataclass(frozen=True)
class Posee:
    """Une sous-étape posée sur un modèle : ses pièces, sa visserie et sa scène."""

    numero: int  # de l’étape
    sous: int  # de la sous-étape dans l’étape, depuis 1
    etape: Etape
    sous_etape: SousEtape
    nouvelles: tuple[Piece, ...]  # les pièces qu’elle pose
    en_valeur: tuple[Piece, ...]  # nouvelles, réunies et montrées
    deja_posees: tuple[Piece, ...]  # le reste de la scène, en gris
    vue: tuple[float, float, float]
    mur: Ouverture | None = None  # le mur percé derrière l’ensemble, une fois posé
    reunies: tuple[Piece, ...] = ()  # apportées d’un ensemble monté à part
    autres: tuple[Piece, ...] = ()  # déjà montées ailleurs : la vignette
    mur_vignette: Ouverture | None = None  # le mur, derrière la porte de la vignette
    fixations: tuple[tuple[str, Emplacement], ...] = ()  # (repère, emplacement) qu’elle pose
    fixations_posees: tuple[Emplacement, ...] = ()  # posée aux sous-étapes précédentes de l’étape
    cable: CheminCable | None = None  # le chemin de câble à dessiner
    cotes: tuple[Cote, ...] = ()  # où se pose ce qu’elle pose (porte/cotes.py)
    poses: tuple[Pose, ...] = ()  # les trous des composants qu’elle pose sur une carte
    liaisons: tuple[Liaison, ...] = ()  # ce qu’elle relie
    a_cote: tuple[Piece, ...] = ()  # posées plus tard, dessinées à gauche des autres (mise_en_scene)
    leve: tuple[Piece, ...] = ()  # les mêmes pièces, levier levé : le second panneau du ressort
    geste: tuple[Point, ...] = ()  # le chemin du bout de la poignée quand on lève le levier

    @property
    def titre(self) -> str:
        return self.etape.titre

    @property
    def apercu(self) -> str | None:
        return self.sous_etape.apercu


def _designe(piece: Piece, cles) -> bool:
    return piece.nom in cles or piece.designation in cles


# --- Les cotes de pose -----------------------------------------------------------

# La pièce contre laquelle chaque pièce se pose, d’où la notice cote sa
# position (par désignation ; les équerres et les capteurs : Modele.appuis). Une pièce dont
# l’appui n’est pas encore là (la première d’un ensemble) se cote par ses
# dimensions.
APPUIS = {
    "Patin PEHD": "U du haut 1",
    "Crémaillère": "Vantail 1",
    "Boudin EPDM": "Vantail 1",
    "Aimant": "Vantail 1",
    "Montant": "U du haut 1",
    "Cornière de la fente basse": "Montant 1",
    "Vantail": "U du haut 1",
    "Couvre-joint": "U du haut 1",
    "Patte du capteur": "U du haut 1",
    "Cloison arrière": "Montant 2",
    "Support du boîtier": "U du haut 1",
    "Presse-étoupe": "Boîte étanche 1",
    "Joint à lèvre": "Boîte étanche 1",
    "Boîte étanche": "Support du boîtier 1",
    "Berceau du moteur": "Platine moteur 1",
    "Moteur": "Berceau du moteur 1",
    "Mousse du joint": "Capot 1",
    "Accouplement": "Moteur 1",
    "Arbre": "Accouplement 1",
    "Carte principale": "Platine moteur 1",
    "Carte de la réserve": "Platine moteur 1",
    "Chargeur": "Platine moteur 1",
    "Contact débrayée": "Platine moteur 1",
    "Platine moteur": "Boîte étanche 1",
    "Pignon": "Crémaillère 1",
    "Capot": "Montant 2",
    "Couvercle": "Boîte étanche 1",
    "Bouton local": "Couvercle 1",
    "LED tricolore": "Couvercle 1",
    "Presse-étoupe du levier": "Couvercle 1",
    "Patte du ressort": "Couvercle 1",
    "Axe du levier": "Couvercle 1",
    "Manivelle": "Axe du levier 1",
    "Moyeu": "Axe du levier 1",
    "Bague d’arrêt": "Axe du levier 1",
    "Levier de débrayage": "Couvercle 1",
    "Ressort du levier": "Patte du ressort 1",
}

# La pièce contre laquelle une autre bute d’avant en arrière, quand elle cache
# le bord de son appui.
BUTEES = {"Support du boîtier": "Couvre-joint 1"}

# Les règles de colle et de mastic : la pièce collée et le nom du cordon.
COLLAGES = {
    "Crémaillère collée sur le chant haut du vantail": ("Crémaillère", "le cordon de colle époxy"),
    "Boudin EPDM collé sur le bord de fermeture": ("Boudin EPDM", "le cordon de mastic-colle"),
    "Aimant collé sur le vantail": ("Aimant", "le cordon de colle époxy"),
}
ETANCHEITE_SUPPORT = "Étanchéité des vis du support dans le fond de la boîte"


def appui(modele: Modele, piece: Piece) -> str | None:
    return modele.appuis.get(piece.nom) or APPUIS.get(piece.designation)


def _cotes_pieces(modele: Modele, nouvelles, reunies, presentes) -> list[Cote]:
    """Les pièces posées ou apportées : leur position contre leur appui, ou
    leurs dimensions si l’appui n’est pas encore là. D’un ensemble apporté,
    seules les pièces dont l’appui est hors de l’ensemble (déjà cotées sinon)."""
    noms_reunies = {p.nom for p in reunies}
    sortie = []
    for piece in list(nouvelles) + list(reunies):
        if piece.designation == "Ressort du levier":
            if piece not in nouvelles:
                continue  # déjà accroché
            m = modele.mecanisme
            repos, leve = (m.longueur_ressort(a) for a in (0, m.levier_leve))
            sortie.append(Cote(C.capitale(C.nom(piece)),
                               "une boucle dans le trou du pli de la patte, l’autre dans le trou au bout court "
                               f"du levier ; {mm(round(repos, 1))} mm d’une boucle à l’autre au repos, "
                               f"{mm(round(leve, 1))} mm levier levé", (), tuple(piece.forme.BoundBox.Center),
                               (round(repos, 1), round(leve, 1)), (piece.nom,)))
            continue
        nom_appui = appui(modele, piece)
        if piece.nom in noms_reunies and nom_appui in noms_reunies:
            continue
        if nom_appui is not None and nom_appui in presentes and nom_appui != piece.nom:
            butee = BUTEES.get(piece.designation)
            sortie.append(C.position(piece, modele.piece(nom_appui),
                                     modele.piece(butee) if butee in presentes else None))
        else:
            sortie.append(C.dimensions(piece))
    return sortie


def _gabarit_ouverture(modele: Modele) -> C.Gabarit:
    p = modele.parametres
    return C.Gabarit("de l’ouverture", ((0, p.largeur), (MONTANT_Y, MONTANT_Y + EPAISSEUR_MUR),
                                        (0, p.hauteur)), depuis_le_coin=True)


def _cotes_fixations(modele: Modele, fixations) -> list[Cote]:
    """Les fixations, par article et par face d’entrée, cotées sur la pièce où
    l’on perce (les chevilles : sur le mur, depuis le coin de l’ouverture)."""
    groupes: dict[tuple, list[Emplacement]] = {}
    for reference, e in fixations:
        # Dans la platine, une cote par carte : ses quatre trous font un rectangle.
        porte = e.sur[1] if len(e.sur) > 1 and e.sur[1] in SUR_ENTRETOISES else ""
        groupes.setdefault((reference, e.sur[0], e.sens, porte), []).append(e)
    sortie = []
    for (reference, sur, _, _), groupe in groupes.items():
        piece = modele.piece(sur)
        if reference.startswith("CHEVILLE"):
            g = _gabarit_ouverture(modele)
            dans = f"dans le mur, en face des trous {C.de(C.nom(piece))}"
        else:
            g = C.gabarit(piece)
            autres = [C.nom(modele.piece(n)) for n in groupe[0].sur[1:]]
            dans = ("devant " if reference.startswith("RACCORD") else "dans ") + C.nom(piece) + "".join(f" et {a}" for a in autres)
        sortie.append(C.fixations(groupe, reference, g, dans))
    return sortie


def _cotes_quincaillerie(modele: Modele, se: SousEtape, nouvelles, fixations) -> list[Cote]:
    """Les cordons de colle et de mastic, les équerres à couper."""
    sortie = []
    for designation, part in se.quincaillerie:
        regle = _regle(designation)
        if regle.mesure != "m":
            continue
        metres = regle.compte(modele.pieces) * float(part)
        if designation in COLLAGES:
            collee, article = COLLAGES[designation]
            pieces = [p for p in nouvelles if p.designation == collee]
            sortie.append(C.cordon(article, pieces, metres * 1000 / len(pieces)))
        elif designation == ETANCHEITE_SUPPORT:
            vis = [e for r, e in fixations if r.startswith("VIS")]
            par_vis = metres * 1000 / len(vis)
            sortie.append(Cote("Cordon de mastic-colle",
                               f"{mm(par_vis)} mm autour de chaque vis, côté intérieur de la boîte, "
                               "aux positions des vis cotées ci-dessus", (), vis[0].point,
                               (round(par_vis, 1),)))
        elif designation == RALLONGE:
            chemin = chemin_cable_capteurs(modele).depuis_le_coin()
            u = modele.piece("U du haut 1").forme.BoundBox
            bout, coin = chemin.bout, chemin.coin
            haut = bout[2] - u.ZMin
            depasse = metres * 1000 - math.dist(bout, coin)
            sortie.append(Cote("Rallonge des capteurs",
                               f"{mm(metres * 1000)} mm ; contre la face avant du U, son axe à "
                               f"{mm(haut)} mm au-dessus du bas du U, sur {mm(math.dist(bout, coin))} mm "
                               f"depuis les raccords ; {mm(depasse)} mm restent libres pour le boîtier",
                               ((coin, bout),), coin, (round(metres * 1000, 1), round(haut, 1))))
        elif designation == RALLONGE_COLLEE:
            points = chemin_cable_capteurs(modele).attaches
            pas = math.dist(points[0], points[1])
            du_coin = math.dist(chemin_cable_capteurs(modele).bout, points[-1])
            sortie.append(Cote("Points de mastic-colle",
                               f"{len(points)} points de {mm(metres * 1000 / len(points))} mm sur la "
                               f"rallonge, le premier à {mm(du_coin)} mm des raccords, puis tous les "
                               f"{mm(pas)} mm", ((points[0], points[1]),), points[0],
                               (round(du_coin, 1), round(pas, 1))))
        elif designation.startswith("Équerres"):
            nombre = round(metres / EQUERRE_M)
            sortie.append(Cote("Équerres à couper",
                               f"{nombre} × {EQUERRE} mm de cornière {CORNIERE} × {CORNIERE} × "
                               f"{mm(CORNIERE_EP)} ; celles posées derrière le U gardent une aile "
                               "de 20 mm", (), None, (EQUERRE,)))
        else:
            raise KeyError(f"aucune cote pour la règle au mètre {designation!r}")
    return sortie


def _cotes_passage(modele: Modele) -> list[Cote]:
    p = modele.parametres
    y = MONTANT_Y
    return [Cote("Passage", f"{p.largeur} mm de large, {p.hauteur} mm de haut, du seuil au "
                            "dessous du U", (((0, y, 0), (p.largeur, y, 0)), ((0, y, 0), (0, y, p.hauteur))),
                 (p.largeur / 2, y, p.hauteur / 2), (p.largeur, p.hauteur))]


def _cotes_lumiere(modele: Modele) -> list[Cote]:
    """La lumière du pignon dans le U, comme sur la planche 3 : sa place depuis
    les deux bouts du U, puis ses dimensions dans l’âme et dans l’aile avant."""
    l, b = modele.lumiere_u, modele.piece("U du haut 1").forme.BoundBox
    y, z = b.YMin, b.ZMax
    gauche, droite = l.x0 - b.XMin, b.XMax - l.x1
    return [
        Cote("Place de la lumière", f"de {mm(gauche)} mm du bord gauche du U à {mm(droite)} mm de "
                                    "son bord droit",
             (((b.XMin, y, z), (l.x0, y, z)), ((b.XMax, y, z), (l.x1, y, z))),
             (l.x0, y, z), (round(gauche, 1), round(droite, 1))),
        Cote("Lumière dans l’âme (le dessus)", f"{mm(l.largeur)} mm de large, {mm(l.profondeur)} mm de "
                                               "profondeur depuis la face avant",
             (((l.x0, y + l.profondeur, z), (l.x1, y + l.profondeur, z)),
              ((l.x1, y, z), (l.x1, y + l.profondeur, z))),
             (l.x1, y + l.profondeur, z), (round(l.largeur, 1), round(l.profondeur, 1))),
        Cote("Lumière dans l’aile avant", f"même largeur, {mm(l.hauteur)} mm de haut depuis le dessus",
             (((l.x0, y, z), (l.x0, y, z - l.hauteur)),), (l.x0, y, z - l.hauteur),
             (round(l.hauteur, 1),)),
    ]


def _cotes_ouverture(modele: Modele) -> list[Cote]:
    o = ouverture(modele)
    y = MONTANT_Y
    return [
        Cote("Ouverture du mur", f"{o.largeur} mm de large, {o.hauteur} mm de haut",
             (((0, y, 0), (o.largeur, y, 0)), ((0, y, 0), (0, y, o.hauteur))),
             (o.largeur / 2, y, o.hauteur / 2), (o.largeur, o.hauteur)),
        Cote("Mur plein autour", f"{o.gauche} mm à gauche, {o.droite} mm à droite, "
                                 f"{o.dessous} mm dessous, {o.dessus} mm dessus",
             (((-o.gauche, y, o.hauteur / 2), (0, y, o.hauteur / 2)),
              ((o.largeur, y, o.hauteur / 2), (o.largeur + o.droite, y, o.hauteur / 2)),
              ((o.largeur / 2, y, -o.dessous), (o.largeur / 2, y, 0)),
              ((o.largeur / 2, y, o.hauteur), (o.largeur / 2, y, o.hauteur + o.dessus))),
             (-o.gauche / 2, y, o.hauteur / 2), (o.gauche, o.droite, o.dessous, o.dessus)),
    ]


def _cotes_pose_au_mur(modele: Modele) -> list[Cote]:
    """Le cadre contre l’ouverture : le montant côté fermeture en retrait du
    bord, les cornières au ras du bas, le U au ras du haut."""
    o = ouverture(modele)
    p = modele.parametres
    m = modele.piece("Montant 1").forme.BoundBox
    gauche = m.XMax <= 0
    face = m.XMax if gauche else m.XMin
    bord = 0 if gauche else p.largeur
    z = p.hauteur / 2
    cornieres = max(x.forme.BoundBox.ZMax for x in modele.pieces
                    if x.designation == "Cornière de la fente basse")
    u = modele.piece("U du haut 1").forme.BoundBox
    cote_bord = "bord gauche" if gauche else "bord droit"
    return [
        Cote("Montant côté fermeture", f"face intérieure à {mm(o.retrait_montant)} mm du {cote_bord} "
                                       "de l’ouverture",
             (((bord, MONTANT_Y, z), (face, MONTANT_Y, z)),), (face, MONTANT_Y, z),
             (o.retrait_montant,), ("Montant 1",)),
        Cote("Cornières", f"dessus {C._distance(abs(cornieres))} du bas de l’ouverture", (),
             (p.largeur / 2, MONTANT_Y, cornieres), (round(abs(cornieres), 1),)),
        Cote("U", f"dessous {C._distance(abs(u.ZMin - p.hauteur))} du haut de l’ouverture", (),
             (p.largeur / 2, MONTANT_Y, u.ZMin), (round(abs(u.ZMin - p.hauteur), 1),)),
    ]


FACES_PERCAGE = {"fond": "le fond", "couvercle": "le couvercle", "dessous": "le dessous"}


def cotes_percages(modele: Modele) -> list[Cote]:
    """Les perçages de la boîte et du couvercle, comme la planche 4 : x depuis
    le bord gauche de la pièce percée, z depuis son bas (fond, couvercle), y
    depuis le bord ouvert de la boîte (dessous)."""
    couvercle_nom = "Couvercle 1"
    corps, couvercle = (modele.piece(n).forme.BoundBox for n in ("Boîte étanche 1", couvercle_nom))
    sortie = []
    for x in modele.percages_boitier:
        x0, h0, du_cote, du_bas = C.origine_percage(modele, x)
        if x.face == "dessous":
            point = (x.x_mm, x.h_mm, corps.ZMin)
            traits = (((x0, x.h_mm, corps.ZMin), point), ((x.x_mm, h0, corps.ZMin), point))
        else:
            y = couvercle.YMin if x.face == "couvercle" else corps.YMax
            point = (x.x_mm, y, x.h_mm)
            traits = (((x0, y, x.h_mm), point), ((x.x_mm, y, h0), point))
        allonge = f", allongé de {mm(x.course_mm)} mm vers le haut" if x.course_mm else ""
        sortie.append(Cote(f"Perçage « {x.nom} », Ø {mm(x.diametre_mm)}{allonge}",
                           f"dans {FACES_PERCAGE[x.face]}, à {mm(x.x_mm - x0)} mm {du_cote} ; "
                           f"à {mm(x.h_mm - h0)} mm {du_bas}", traits, point,
                           (round(x.x_mm - x0, 1), round(x.h_mm - h0, 1)),
                           (couvercle_nom,) if x.face == "couvercle" else ()))
    return sortie


def etancheites(modele: Modele) -> str:
    """Ce qui referme chaque trou de la boîte, en une phrase : les trous que
    ferme la même pièce ensemble."""
    par_piece: dict[str, list[str]] = {}
    for x in modele.percages_boitier:
        par_piece.setdefault(x.etancheite, []).append(f"« {x.nom} »")
    return " ; ".join(f"{', '.join(noms)} : {piece}" for piece, noms in par_piece.items())


def _cotes_cable(modele: Modele) -> list[Cote]:
    """Le chemin du câble du bus : le creux de la boucle sous son
    presse-étoupe, la course contre le capot, les attaches."""
    chemin = chemin_cable_bus(modele)
    capot = modele.piece("Capot 1").forme.BoundBox
    x0, y0, z0 = chemin.presse_etoupe
    course = [a for a in chemin.attaches if abs(a[1] - chemin.attaches[0][1]) < 0.01]
    mur = [a for a in chemin.attaches if a not in course]
    z_course = course[0][2]
    pas_capot = abs(course[1][0] - course[0][0]) if len(course) > 1 else 0
    pas_mur = abs(mur[1][2] - mur[0][2]) if len(mur) > 1 else 0
    return [
        Cote("Boucle d’égouttage", f"creux à {mm(z0 - chemin.creux[2])} mm sous le presse-étoupe du câble",
             (((x0, y0, z0), (x0, y0, chemin.creux[2])),), chemin.creux,
             (round(z0 - chemin.creux[2], 1),)),
        Cote("Câble le long du capot", f"à {mm(z_course - capot.ZMin)} mm au-dessus du bas du capot ; "
                                       f"{len(course)} attaches, tous les {mm(pas_capot)} mm",
             (((course[0][0], course[0][1], capot.ZMin), course[0]), (course[0], course[1])),
             course[0], (round(z_course - capot.ZMin, 1), round(pas_capot, 1))),
        Cote("Câble le long du mur", f"au-delà du montant côté rangement ; {len(mur)} attaches, "
                                     f"la première à {mm(mur[0][2] - z_course)} mm au-dessus de la "
                                     f"course le long du capot, puis tous les {mm(pas_mur)} mm",
             ((mur[0], mur[1]),), mur[0], (round(mur[0][2] - z_course, 1), round(pas_mur, 1))),
    ]


# Les chemins de câble qu’une image dessine (SousEtape.cable) : celui du bus,
# celui de la rallonge des capteurs, et sa seule partie posée avant le boîtier,
# avec les fils des capteurs qu’elle prolonge.
CABLES = {
    "bus": chemin_cable_bus,
    "capteurs": chemin_cable_capteurs,
    "rallonge": rallonge_raccordee,
}

COTES_EN_PLUS = {
    "passage": _cotes_passage,
    "lumière": _cotes_lumiere,
    "ouverture": _cotes_ouverture,
    "pose au mur": _cotes_pose_au_mur,
    "perçages": cotes_percages,
    "câble": _cotes_cable,
}


def _cotes(modele: Modele, se: SousEtape, nouvelles=(), reunies=(), presentes=(),
           fixations=()) -> tuple[Cote, ...]:
    sortie = _cotes_pieces(modele, nouvelles, reunies, set(presentes))
    sortie += [c for cle in se.cotes for c in COTES_EN_PLUS[cle](modele)]
    sortie += _cotes_fixations(modele, fixations)
    sortie += _cotes_quincaillerie(modele, se, nouvelles, fixations)
    return tuple(sortie)


def _modules(modules: dict | None) -> dict:
    if modules is not None:
        return modules
    from porte.fiche import lire_modules
    return lire_modules()


def _liaisons(se: SousEtape, modules: dict) -> tuple[Liaison, ...]:
    """Les liaisons de la sous-étape, lues dans le schéma électronique."""
    sortie: list[Liaison] = []
    for cle in se.liaisons:
        if cle in CABLAGES:
            sortie += liaisons_plaque(CARTE_PRINCIPALE, modules, CABLAGES[cle])
        elif cle in FILS:
            sortie += liaisons_fils(cle, modules)
        elif cle == "moteur commandée":
            sortie += liaisons_fils("moteur", modules, commandee=True)
        elif cle == "module":
            sortie += liaisons_module(modules)
        elif cle == RESERVE:
            sortie += liaisons_plaque(CARTE_RESERVE, modules)
        else:
            raise KeyError(f"aucune liaison {cle!r}")
    return tuple(sortie)


def _levier_leve(modele: Modele, pieces: list[Piece]) -> dict:
    """Les pièces du couvercle levier levé, et le chemin du bout de la poignée."""
    noms = {p.nom for p in pieces}
    leve = construire(modele.parametres, modele.position, debrayage=1.0)
    m, axe = modele.mecanisme, modele.piece("Axe du levier 1").forme.BoundBox
    sens = -1 if modele.parametres.cote_rangement == "gauche" else 1
    rayon = debrayage.LEVIER_POIGNEE + debrayage.LEVIER_LARGEUR / 2 + 8
    geste = [(axe.Center.x + sens * rayon * math.cos(a), axe.YMin, axe.Center.z + rayon * math.sin(a))
             for a in (m.levier_leve * i / 12 for i in range(13))]
    return {"leve": tuple(p for p in leve.pieces if p.nom in noms), "geste": tuple(geste)}


def poser(modele: Modele, etapes: list[Etape] | None = None, modules: dict | None = None) -> list[Posee]:
    """Les sous-étapes sur le modèle, dans l’ordre ; refuse une pièce posée
    deux fois, une désignation qui ne pose rien, une pièce jamais posée et une
    part de visserie qui ne fait pas un nombre entier d’articles."""
    etapes = ETAPES if etapes is None else etapes
    modules = _modules(modules)
    places = emplacements(modele)
    prises: dict[str, int] = {}
    restantes = list(modele.pieces)
    ensembles: dict[str, list[Piece]] = {}
    au_mur: set[str] = set()
    mur = None
    gauche = modele.parametres.cote_rangement == "gauche"
    posees = []
    for numero, etape in enumerate(etapes, 1):
        if etape.au_mur:
            au_mur.add(etape.ensemble)
            mur = ouverture(modele)
        visserie_etape: list[Emplacement] = []  # posée aux sous-étapes précédentes
        for sous, se in enumerate(etape.sous_etapes, 1):
            ensemble = se.ensemble or etape.ensemble
            x, y, z = se.vue or etape.vue
            vue = (-x if gauche else x, y, z)
            if se.apercu == FINIE:
                posees.append(Posee(numero, sous, etape, se, (), tuple(modele.pieces), (), vue,
                                    ouverture(modele), cotes=_cotes(modele, se)))
                continue
            if se.apercu == MUR_SEUL:
                posees.append(Posee(numero, sous, etape, se, (), (), (), vue, ouverture(modele),
                                    autres=tuple(modele.pieces), cotes=_cotes(modele, se)))
                continue
            nouvelles = []
            for cle in se.pieces:
                trouvees = [p for p in restantes if _designe(p, (cle,))]
                if not trouvees:
                    raise ValueError(f"étape {numero}.{sous} « {etape.titre} » : "
                                     f"aucune pièce {cle!r} à poser")
                nouvelles += trouvees
                restantes = [p for p in restantes if not _designe(p, (cle,))]
            reunies = [p for e in se.reunit for p in ensembles.pop(e)]
            scene = ensembles.setdefault(ensemble, [])
            montrees = [p for p in scene if _designe(p, se.montre)]
            deja = [p for p in scene if not _designe(p, se.montre)]
            fixations = []
            for designation, part in se.quincaillerie:
                if designation not in places:
                    continue  # colle, mastic, équerres : au mètre, pas dessinés
                liste = places[designation]
                nombre = len(liste) * part
                if nombre.denominator != 1:
                    raise ValueError(f"étape {numero}.{sous} : {designation!r} × {part} = {nombre}, "
                                     "pas un nombre entier d’articles")
                debut = prises.get(designation, 0)
                prises[designation] = debut + int(nombre)
                reference = _regle(designation).reference
                fixations += [(reference, e) for e in liste[debut:debut + int(nombre)]]
            autres = [p for e, ps in ensembles.items() if e != ensemble for p in ps]
            porte_ailleurs = ensemble != PORTE and bool(ensembles.get(PORTE))
            # Un composant d’une carte se pose dans ses trous : pas de cote de plus.
            sur_plan = {c.nom for c in PLANS[se.plan].composants} if se.plan else set()
            posees.append(Posee(
                numero, sous, etape, se, tuple(nouvelles), tuple(nouvelles + reunies + montrees),
                tuple(deja), vue, mur if ensemble in au_mur else None,
                reunies=tuple(reunies), autres=tuple(autres),
                mur_vignette=mur if porte_ailleurs and PORTE in au_mur else None,
                fixations=tuple(fixations), fixations_posees=tuple(visserie_etape),
                cable=CABLES[se.cable](modele) if se.cable else None,
                a_cote=tuple(p for p in modele.pieces if _designe(p, se.a_cote)),
                cotes=_cotes(modele, se, [p for p in nouvelles if p.nom not in sur_plan], reunies,
                             [p.nom for p in scene + reunies + nouvelles], fixations),
                poses=tuple(poses(PLANS[se.plan], {p.nom for p in nouvelles}, modules)) if se.plan else (),
                liaisons=_liaisons(se, modules),
                **(_levier_leve(modele, scene + nouvelles)
                   if any(p.designation == "Ressort du levier" for p in nouvelles) else {})))
            scene += reunies + nouvelles
            visserie_etape += [e for _, e in fixations]
    if restantes:
        raise ValueError(f"pièces posées par aucune étape : {[p.nom for p in restantes]}")
    return posees


# --- Ce que l’image dessine autrement que le modèle -------------------------------

ECART_A_COTE = 60  # mm entre les pièces de la sous-étape et celles dessinées à côté : rien ne se recouvre


def _deplacee(piece: Piece, deplacer) -> Piece:
    return depuis_forme(piece.nom, piece.groupe, piece.designation, piece.materiau, piece.section,
                        piece.longueur_mm, deplacer(piece.forme))


def _cote_deplacee(cote: Cote, point) -> Cote:
    """La cote, ses points dessinés déplacés ; son texte ne change pas."""
    def segments(traits):
        return tuple((point(a), point(b)) for a, b in traits)

    return replace(cote, traits=segments(cote.traits), attaches=segments(cote.attaches),
                   ancre=None if cote.ancre is None else point(cote.ancre))


def mise_en_scene(posee: Posee) -> Posee:
    """La sous-étape telle que son image la dessine : retournée sur l’établi
    (`a_l_envers`), ou avec des pièces posées à gauche des autres (`a_cote`).
    Seul le dessin change : les cotes gardent leur texte."""
    if posee.a_cote:
        gauche = min(p.forme.BoundBox.XMin for p in posee.en_valeur + posee.deja_posees)
        dx = gauche - ECART_A_COTE - max(p.forme.BoundBox.XMax for p in posee.a_cote)
        noms = {p.nom for p in posee.a_cote}

        def glisser(forme):
            forme.translate(FreeCAD.Vector(dx, 0, 0))
            return forme

        posee = replace(
            posee, en_valeur=posee.en_valeur + tuple(_deplacee(p, glisser) for p in posee.a_cote), a_cote=(),
            cotes=tuple(_cote_deplacee(c, lambda q: (q[0] + dx, q[1], q[2])) if noms & set(c.pieces) else c
                        for c in posee.cotes))
    if posee.sous_etape.a_l_envers:
        # Un demi-tour autour de la longueur (x) : la gauche reste à gauche.
        toutes = [p.forme.BoundBox for p in posee.en_valeur + posee.deja_posees]
        y0, y1 = min(b.YMin for b in toutes), max(b.YMax for b in toutes)
        z0, z1 = min(b.ZMin for b in toutes), max(b.ZMax for b in toutes)

        def tourner(forme):
            forme.rotate(FreeCAD.Vector(0, (y0 + y1) / 2, (z0 + z1) / 2), FreeCAD.Vector(1, 0, 0), 180)
            return forme

        def point(q):
            return q[0], y0 + y1 - q[1], z0 + z1 - q[2]

        def emplacement(e: Emplacement) -> Emplacement:
            return replace(e, point=point(e.point), sens=(e.sens[0], -e.sens[1], -e.sens[2]))

        posee = replace(
            posee, en_valeur=tuple(_deplacee(p, tourner) for p in posee.en_valeur),
            deja_posees=tuple(_deplacee(p, tourner) for p in posee.deja_posees),
            fixations=tuple((r, emplacement(e)) for r, e in posee.fixations),
            fixations_posees=tuple(emplacement(e) for e in posee.fixations_posees),
            cotes=tuple(_cote_deplacee(c, point) for c in posee.cotes))
    return posee


# --- Le mur percé --------------------------------------------------------------

EPAISSEUR_MUR = 60  # mm, pour le dessin seulement : la notice ne dépend pas du mur
MUR_AUTOUR = 60  # mm de mur dessinés au-delà du mur plein


@dataclass(frozen=True)
class Ouverture:
    """L’ouverture à préparer dans le mur, dans le repère du modèle (son coin
    bas à gauche, vu du côté protégé, en x = 0, z = 0) : le passage. Le mur
    reste plein autour, de quoi porter tout ce qui s’appuie contre lui (le
    cadre, le couvre-joint, la cloison arrière)."""

    largeur: int
    hauteur: int
    gauche: int  # mur plein, de chaque côté de l’ouverture (mm)
    droite: int
    dessous: int
    dessus: int
    retrait_montant: int  # du bord de l’ouverture à la face intérieure du montant côté fermeture
    trous: tuple[tuple[float, float], ...]  # (x, z) des trous de fixation


def ouverture(modele: Modele) -> Ouverture:
    p = modele.parametres
    au_mur = [x.forme.BoundBox for x in modele.pieces
              if x.forme.BoundBox.YMax >= MONTANT_Y - 0.01]
    montants = [x.forme.BoundBox for x in modele.pieces if x.designation == "Montant"]
    retrait = min(max(-b.XMax, b.XMin - p.largeur) for b in montants)
    return Ouverture(
        largeur=p.largeur, hauteur=p.hauteur,
        gauche=math.ceil(-min(b.XMin for b in au_mur) - 0.001),
        droite=math.ceil(max(b.XMax for b in au_mur) - p.largeur - 0.001),
        dessous=math.ceil(-min(b.ZMin for b in au_mur) - 0.001),
        dessus=math.ceil(max(b.ZMax for b in au_mur) - p.hauteur - 0.001),
        retrait_montant=round(retrait),
        trous=tuple((t.x_mm, t.z_mm) for t in modele.trous_fixation))


def forme_mur(o: Ouverture) -> Part.Shape:
    """Le mur percé, derrière le cadre : son ouverture, le mur plein autour et
    MUR_AUTOUR de plus."""
    y0, y1 = MONTANT_Y, MONTANT_Y + EPAISSEUR_MUR
    plein = boite(-o.gauche - MUR_AUTOUR, o.largeur + o.droite + MUR_AUTOUR, y0, y1,
                  -o.dessous - MUR_AUTOUR, o.hauteur + o.dessus + MUR_AUTOUR)
    return plein.cut(boite(0, o.largeur, y0 - 1, y1 + 1, 0, o.hauteur))


def bord_ouverture(o: Ouverture) -> list[Part.Edge]:
    """Le bord de l’ouverture sur la face du mur, que le vantail fermé cache :
    l’image le trace en tirets."""
    coins = [(0, 0), (o.largeur, 0), (o.largeur, o.hauteur), (0, o.hauteur), (0, 0)]
    return [Part.LineSegment(FreeCAD.Vector(x0, MONTANT_Y, z0),
                             FreeCAD.Vector(x1, MONTANT_Y, z1)).toShape()
            for (x0, z0), (x1, z1) in zip(coins, coins[1:])]


def nom_image_mur(prereglage: str) -> str:
    """« 350 × 450 » → « notice-350x450-mur.svg »."""
    return f"notice-{prereglage.replace(' × ', 'x')}-mur.svg"


# --- Image -------------------------------------------------------------------

LARGEUR_IMAGE, HAUTEUR_IMAGE, MARGE_IMAGE = 800, 560, 20
GRIS, COULEUR, MUR = "#8a9099", "#d9480f", "#a0785a"
TOLERANCE = 0.2  # mm du modèle : un trait vu est sur un trait de l’étape
CASE = 5.0  # mm : la grille qui range les segments de l’étape


def _segments(traits):
    for trait in traits:
        yield from zip(trait, trait[1:])


def _distance(p, a, b) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    longueur2 = dx * dx + dy * dy
    t = 0.0 if longueur2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / longueur2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


class _Grille:
    """Les segments de l’étape, rangés par case, pour trouver vite si un point
    tombe sur l’un d’eux."""

    def __init__(self, traits):
        self.cases: dict[tuple[int, int], list] = {}
        for a, b in _segments(traits):
            for i in range(math.floor((min(a[0], b[0]) - TOLERANCE) / CASE),
                           math.floor((max(a[0], b[0]) + TOLERANCE) / CASE) + 1):
                for j in range(math.floor((min(a[1], b[1]) - TOLERANCE) / CASE),
                               math.floor((max(a[1], b[1]) + TOLERANCE) / CASE) + 1):
                    self.cases.setdefault((i, j), []).append((a, b))

    def contient(self, p) -> bool:
        case = (math.floor(p[0] / CASE), math.floor(p[1] / CASE))
        return any(_distance(p, a, b) <= TOLERANCE for a, b in self.cases.get(case, ()))


def _temoins(trait: Polyligne) -> list[tuple[float, float]]:
    """Les deux bouts d’un trait et les milieux de son premier, de son dernier
    et de son segment du milieu : un trait est à l’étape si tous tombent sur
    elle (un seul point prendrait une longue arête qui croise une pièce de
    l’étape)."""
    sortie = [trait[0], trait[-1]]
    for i in sorted({0, (len(trait) - 2) // 2, len(trait) - 2}):
        (ax, ay), (bx, by) = trait[i], trait[i + 1]
        sortie.append(((ax + bx) / 2, (ay + by) / 2))
    return sortie


def _n(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}"


def _chemin(traits, place) -> str:
    morceaux = []
    for trait in traits:
        points = [place(*p) for p in trait]
        morceaux.append("M" + " L".join(f"{_n(x)} {_n(y)}" for x, y in points))
    return "".join(morceaux)


def _cadrage(boite_uv, cadre=None):
    """La mise à l’échelle qui centre la boîte (u0, v0, u1, v1) dans le cadre
    (x0, y0, x1, y1, en pixels ; par défaut le dessin du mur percé)."""
    if cadre is None:
        cadre = (MARGE_IMAGE, MARGE_IMAGE, LARGEUR_IMAGE - MARGE_IMAGE, HAUTEUR_IMAGE - MARGE_IMAGE)
    x0, y0, x1, y1 = cadre
    u0, v0, u1, v1 = boite_uv
    echelle = min((x1 - x0) / max(u1 - u0, 1), (y1 - y0) / max(v1 - v0, 1))
    dx = x0 + ((x1 - x0) - (u1 - u0) * echelle) / 2
    dy = y0 + ((y1 - y0) - (v1 - v0) * echelle) / 2

    def place(u, v):
        return dx + (u - u0) * echelle, dy + (v1 - v) * echelle

    return place, echelle


def _entete(titre: str, largeur: int = LARGEUR_IMAGE, hauteur: int = HAUTEUR_IMAGE) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largeur} {hauteur}" '
        f'width="{largeur}" height="{hauteur}">',
        f"<title>{titre}</title>",
        f'<rect width="{largeur}" height="{hauteur}" fill="#ffffff"/>',
    ]


# L’image d’une sous-étape : le dessin au milieu, une colonne de chaque côté
# pour les repères de la visserie, la vignette en bas à droite.
LARGEUR_SOUS, HAUTEUR_SOUS = 1000, 600
COLONNE = 215  # px : la colonne des repères, de chaque côté
VIGNETTE = (LARGEUR_SOUS - COLONNE + 8, HAUTEUR_SOUS - MARGE_IMAGE - 150,
            LARGEUR_SOUS - 8, HAUTEUR_SOUS - MARGE_IMAGE)
VISSERIE, FINIE_TRAIT = "#1864ab", "#343a40"
REPERE_TEXTE = 12  # px
INTERLIGNE_REPERES = 24  # px

# Le symbole de chaque article, par le début de son repère, et de combien de
# pixels il attend hors de la matière (vue éclatée) : la rondelle entre la
# tête et la pièce, la vis plus loin.
GENRES = (("TIRE-FOND", "vis"), ("VIS", "vis"), ("RIVET", "rivet"), ("RONDELLE", "rondelle"),
          ("ECROU", "écrou"), ("CHEVILLE", "cheville"), ("ENTRETOISE", "entretoise"),
          ("ACCOUPLEMENT", "manchon"), ("RACCORD", "raccord"))
RECUL_PX = {"vis": 26, "rivet": 20, "rondelle": 12, "écrou": 14, "cheville": 16,
            "entretoise": 14, "manchon": 0, "raccord": 0}


def genre(reference: str) -> str:
    """Le symbole dessiné pour un article de visserie, par son repère."""
    for debut, nom in GENRES:
        if reference.startswith(debut):
            return nom
    raise KeyError(f"aucun symbole pour le repère {reference!r}")


def _classer(en_valeur, grises, murs, vue):
    """Les traits vus de la scène, classés : ceux des pièces mises en valeur,
    ceux du mur et le reste ; et la boîte de la scène."""
    scene = projeter(formes(grises + en_valeur) + murs, vue)
    etape = projeter(formes(en_valeur), vue) if en_valeur else None
    if etape is not None:
        grille = _Grille(etape.traits)
        a_l_etape = [all(grille.contient(p) for p in _temoins(t)) for t in scene.traits]
    else:
        a_l_etape = [False] * len(scene.traits)
    valeur = [t for t, oui in zip(scene.traits, a_l_etape) if oui]
    reste = [t for t, oui in zip(scene.traits, a_l_etape) if not oui]
    mur = []
    if murs:
        grille_mur = _Grille(projeter(murs, vue).traits)
        au_mur = [all(grille_mur.contient(p) for p in _temoins(t)) for t in reste]
        mur = [t for t, oui in zip(reste, au_mur) if oui]
        reste = [t for t, oui in zip(reste, au_mur) if not oui]
    return valeur, reste, mur, scene


def _projete(vue):
    """Le point du modèle → le point de l’écran (mm), comme projeter."""
    u, v, _ = axes(vue)

    def ecran(p):
        q = FreeCAD.Vector(*p)
        return q.dot(u), q.dot(v)

    return ecran


def _symbole(type_: str, e, t) -> list[str]:
    """Le symbole d’un article en e (pixels), t : le sens où il entre."""
    ex, ey = e
    tx, ty = t

    def bout(k):
        return f"{_n(ex + tx * k)} {_n(ey + ty * k)}"

    centre = f'cx="{_n(ex)}" cy="{_n(ey)}"'
    if type_ == "vis":
        return [f'<path d="M{_n(ex)} {_n(ey)} L{bout(12)}" stroke-width="2"/>',
                f'<circle {centre} r="3.5" fill="{VISSERIE}"/>']
    if type_ == "rivet":
        return [f'<path d="M{_n(ex)} {_n(ey)} L{bout(7)}" stroke-width="1.6"/>',
                f'<circle {centre} r="2.6" fill="{VISSERIE}"/>']
    if type_ == "rondelle":
        return [f'<circle {centre} r="4.2" fill="#ffffff" stroke-width="1.4"/>',
                f'<circle {centre} r="1.5" fill="none" stroke-width="1"/>']
    if type_ == "écrou":
        points = " ".join(f"{_n(ex + 4.6 * math.cos(math.pi / 3 * i))},"
                          f"{_n(ey + 4.6 * math.sin(math.pi / 3 * i))}" for i in range(6))
        return [f'<polygon points="{points}" fill="#ffffff" stroke-width="1.4"/>',
                f'<circle {centre} r="1.6" fill="none" stroke-width="1"/>']
    if type_ == "cheville":
        return [f'<path d="M{_n(ex)} {_n(ey)} L{bout(14)}" stroke-width="4" stroke-linecap="butt"/>']
    if type_ == "entretoise":
        return [f'<path d="M{_n(ex)} {_n(ey)} L{bout(10)}" stroke-width="3.2" stroke-linecap="butt"/>']
    return [f'<path d="M{bout(-5)} L{bout(5)}" stroke-width="6" stroke-linecap="butt"/>']  # manchon


def _visserie(posee: Posee, place, echelle, ecran, nouvelle: bool = True, reculs=RECUL_PX
              ) -> tuple[list[str], dict[str, list]]:
    """Les symboles de la visserie de la sous-étape (si `nouvelle`), en vue
    éclatée (chacun hors de la matière, son axe en tirets jusqu’à son
    emplacement), et la visserie déjà posée, en points gris. Rend aussi, par
    repère, les positions dessinées (pour les renvois des repères)."""
    lignes = []
    if posee.fixations_posees:
        lignes.append(f'<g class="visserie-posee" fill="{GRIS}">')
        for f in posee.fixations_posees:
            x, y = place(*ecran(f.point))
            lignes.append(f'<circle cx="{_n(x)}" cy="{_n(y)}" r="1.5"/>')
        lignes.append("</g>")
    positions: dict[str, list] = {}
    if not posee.fixations or not nouvelle:
        return lignes, positions
    lignes.append(f'<g class="visserie" stroke="{VISSERIE}" fill="none" stroke-linecap="round">')
    for reference, f in posee.fixations:
        type_ = genre(reference)
        p = place(*ecran(f.point))
        dehors = place(*ecran(tuple(c - s for c, s in zip(f.point, f.sens))))
        dx, dy = dehors[0] - p[0], dehors[1] - p[1]
        longueur = math.hypot(dx, dy)
        if longueur > 0.25 * echelle:  # l’axe se voit : l’article attend hors de la matière
            nx, ny = dx / longueur, dy / longueur
        else:  # l’axe file vers l’observateur : l’article est dessiné sur place
            nx, ny = 0.0, 0.0
        recul = reculs[type_] if (nx or ny) else 0
        e = (p[0] + nx * recul, p[1] + ny * recul)
        t = (-nx, -ny) if (nx or ny) else (0.0, 1.0)
        lignes.append(f'<g class="fixation" data-repere="{reference}">')
        if recul:
            lignes.append(f'<path class="axe" d="M{_n(e[0])} {_n(e[1])} L{_n(p[0])} {_n(p[1])}" '
                          'stroke-width="0.7" stroke-dasharray="2 2"/>')
        if type_ == "raccord":  # à l’échelle, le long du U comme les fils qu’il relie
            x, y, z = f.point
            (ax, ay), (bx, by) = (place(*ecran((x + s * LONGUEUR_RACCORD / 2, y, z))) for s in (-1, 1))
            lignes.append(f'<path d="M{_n(ax)} {_n(ay)} L{_n(bx)} {_n(by)}" stroke-width="5" '
                          'stroke-linecap="butt"/>')
        else:
            lignes += _symbole(type_, e, t)
        lignes.append("</g>")
        positions.setdefault(reference, []).append(e)
    lignes.append("</g>")
    return lignes, positions


def _reperes(positions: dict[str, list], vignette: bool) -> list[str]:
    """Le repère et le nombre de chaque article (« 4 × VIS-INOX-M3x10 ») dans
    la colonne de son côté (un repère par côté si l’article est des deux),
    et un renvoi vers chacun de ses symboles."""
    if not positions:
        return []
    cotes: dict[str, list] = {"gauche": [], "droite": []}
    for reference, tous in positions.items():
        for cote in cotes:  # un repère de chaque côté, pour les articles de ce côté
            points = [p for p in tous if (p[0] < LARGEUR_SOUS / 2) == (cote == "gauche")]
            if points:
                cy = sum(p[1] for p in points) / len(points)
                cotes[cote].append((cy, reference, points))
    lignes = [f'<g class="reperes" font-family="sans-serif" font-size="{REPERE_TEXTE}" '
              f'font-weight="600" fill="{VISSERIE}" dominant-baseline="middle">']
    for cote, groupes in cotes.items():
        haut = MARGE_IMAGE + 10
        bas = (VIGNETTE[1] - 14 if vignette and cote == "droite" else HAUTEUR_SOUS - MARGE_IMAGE - 10)
        ys = []
        for cy, _, _ in sorted(groupes):
            y = max(haut, min(bas, cy))
            if ys:
                y = max(y, ys[-1] + INTERLIGNE_REPERES)
            ys.append(y)
        if ys and ys[-1] > bas:  # remonter la pile
            decalage = ys[-1] - bas
            ys = [max(haut, y - decalage) for y in ys]
        for y, (_, reference, points) in zip(ys, sorted(groupes)):
            if cote == "gauche":
                x_texte, ancre, x_renvoi = COLONNE - 10, "end", COLONNE - 6
            else:
                x_texte, ancre, x_renvoi = LARGEUR_SOUS - COLONNE + 10, "start", LARGEUR_SOUS - COLONNE + 6
            renvois = "".join(f"M{_n(x_renvoi)} {_n(y)} L{_n(px)} {_n(py)}" for px, py in points)
            lignes.append(f'<path class="renvoi" d="{renvois}" stroke="{VISSERIE}" '
                          'stroke-width="0.5" stroke-opacity="0.6" fill="none"/>')
            lignes.append(f'<text class="repere" data-repere="{reference}" x="{_n(x_texte)}" '
                          f'y="{_n(y)}" text-anchor="{ancre}">{len(points)} × {reference}</text>')
    lignes.append("</g>")
    return lignes


TITRE_VIGNETTE = {MUR_SEUL: "À assembler d’abord sur l’établi"}


def _vignette(posee: Posee, bas: float = VIGNETTE[3]) -> list[str]:
    """Ce qui est déjà monté hors du dessin principal, en petit et en gris (le
    mur derrière la porte, une fois posée)."""
    if not posee.autres:
        return []
    murs = [forme_mur(posee.mur_vignette)] if posee.mur_vignette is not None else []
    vue = posee.vue if posee.etape.ensemble == PORTE else (
        (math.copysign(DEVANT[0], posee.vue[0]),) + DEVANT[1:])
    _, reste, mur, scene = _classer([], list(posee.autres), murs, vue)
    x0, y0, x1, y1 = VIGNETTE
    y0, y1 = y0 + bas - y1, bas
    place, _ = _cadrage(scene.boite(), (x0 + 6, y0 + 22, x1 - 6, y1 - 6))
    titre = TITRE_VIGNETTE.get(posee.apercu, "Déjà monté")
    lignes = [f'<g class="vignette">',
              f'<rect x="{_n(x0)}" y="{_n(y0)}" width="{_n(x1 - x0)}" height="{_n(y1 - y0)}" '
              f'rx="4" fill="#f8f9fa" stroke="{GRIS}" stroke-width="0.8"/>',
              f'<text x="{_n(x0 + 8)}" y="{_n(y0 + 13)}" font-family="sans-serif" font-size="11" '
              f'fill="#495057">{titre}</text>',
              '<g fill="none" stroke-linecap="round" stroke-linejoin="round">']
    if mur:
        lignes.append(f'<path stroke="{MUR}" stroke-width="0.5" d="{_chemin(mur, place)}"/>')
    if reste:
        lignes.append(f'<path stroke="{FINIE_TRAIT if posee.apercu else GRIS}" stroke-width="0.6" '
                      f'd="{_chemin(reste, place)}"/>')
    lignes += ["</g>", "</g>"]
    return lignes


LOUPE_SEUIL = 90  # px : visserie plus serrée que ça, dessinée dans une loupe
LOUPE_RAYON = 105  # px
LOUPE_FACTEUR = (1.8, 5.0)  # grossissement : moins, pas de loupe ; au plus
FILS_LOUPE = 14  # mm de fil que la loupe montre au-delà de chaque raccord


def _traits(classes, place, garder=None) -> list[str]:
    """Les traits classés (bord de l’ouverture, mur, posés, mis en valeur,
    et les pièces mises en valeur mais cachées, en tirets)."""
    bord, mur, reste, valeur, apercu, cachees = classes

    def chemin(traits):
        if garder is not None:
            traits = [t for t in traits if garder([place(*p) for p in t])]
        return _chemin(traits, place) if traits else ""

    lignes = []
    if bord and (d := chemin(bord)):
        if apercu == MUR_SEUL:  # le mur seul : l’ouverture se voit, en couleur
            trait = f'stroke="{COULEUR}" stroke-width="1.6"'
        else:  # derrière le vantail : en tirets
            trait = f'stroke="{MUR}" stroke-width="1" stroke-dasharray="6 4"'
        lignes.append(f'<path class="ouverture" {trait} d="{d}"/>')
    if mur and (d := chemin(mur)):
        lignes.append(f'<path class="mur" stroke="{MUR}" stroke-width="0.8" d="{d}"/>')
    if reste and (d := chemin(reste)):
        lignes.append(f'<path class="posee" stroke="{GRIS}" stroke-width="0.8" d="{d}"/>')
    if valeur and (d := chemin(valeur)):
        classe, couleur = ("finie", FINIE_TRAIT) if apercu == FINIE else ("etape", COULEUR)
        lignes.append(f'<path class="{classe}" stroke="{couleur}" stroke-width="1.6" d="{d}"/>')
    if cachees and (d := chemin(cachees)):
        lignes.append(f'<path class="etape" stroke="{COULEUR}" stroke-width="1.2" '
                      f'stroke-dasharray="5 3" d="{d}"/>')
    return lignes


COTE_COURTE = 45  # px : une cote dont les lignes sont plus courtes se lit dans la loupe


def _points_cote(cote, place, ecran) -> list[tuple[float, float]]:
    points = [place(*ecran(q)) for t in cote.traits for q in t]
    if cote.ancre is not None:
        points.append(place(*ecran(cote.ancre)))
    return points


def _loupe(posee: Posee, place, ecran):
    """Si la visserie de la sous-étape et ses cotes courtes tiennent dans un
    petit coin du dessin : le centre de ce coin, le grossissement et le centre
    de la loupe (le coin du dessin le plus loin de lui) ; sinon None."""
    courtes = [_points_cote(c, place, ecran) for c in posee.cotes
               if c.traits and not c.hors_loupe and all(math.dist(place(*ecran(a)), place(*ecran(b))) < COTE_COURTE
                                   for a, b in c.traits)]
    points = [place(*ecran(f.point)) for _, f in posee.fixations]
    if not points:
        points = [q for c in courtes for q in c]
    if len(points) < 2:
        return None
    # Les cotes courtes autour de la visserie entrent dans la loupe avec elle.
    milieu = (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))
    points += [q for c in courtes if all(math.dist(q, milieu) < LOUPE_SEUIL / 2 for q in c)
               for q in c]
    recul = max(RECUL_PX.values()) + 12
    if posee.cable is not None and posee.cable.fils:
        # Les raccords ne se comprennent qu’avec les fils qu’ils relient.
        for fil in posee.cable.fils:
            x, y, z = fil.points[-1]
            dehors = math.copysign(FILS_LOUPE, x - posee.cable.bout[0])
            points.append(place(*ecran((x + dehors, y, z))))
        recul = 0  # un raccord se dessine sur place
    if len(points) < 2:
        return None
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    etendue = max(max(xs) - min(xs), max(ys) - min(ys))
    if etendue >= LOUPE_SEUIL:
        return None
    centre = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2)
    # Toute la visserie, symboles compris (leur recul ne grossit pas), tient
    # dans la loupe.
    loin = max(max(math.dist(p, centre) for p in points), 1)
    facteur = min(LOUPE_FACTEUR[1], (LOUPE_RAYON - recul) / loin)
    if facteur < LOUPE_FACTEUR[0]:
        return None
    r = LOUPE_RAYON + 8
    coins = [(x, y) for x in (COLONNE + r, LARGEUR_SOUS - COLONNE - r)
             for y in (MARGE_IMAGE + r, HAUTEUR_SOUS - MARGE_IMAGE - r)]
    position = max(coins, key=lambda c: (round(math.dist(c, centre), 1), c))
    return centre, facteur, position


CABLE = "#2b8a3e"  # le chemin d’un câble


def _cable(posee: Posee, place, ecran) -> list[str]:
    """Le chemin d’un câble par-dessus le dessin : la boucle sous son
    presse-étoupe, ses attaches, une flèche à son bout, et les fils qu’il
    prolonge (ses mots : _mots_cable)."""
    chemin = posee.cable
    if chemin is None:
        return []
    points = [place(*ecran(p)) for p in chemin.points]
    d = "M" + " L".join(f"{_n(x)} {_n(y)}" for x, y in points)
    lignes = [
        f'<g class="cable" fill="{CABLE}">',
        f'<defs><marker id="fleche-cable" viewBox="0 0 10 10" refX="2" refY="5" markerWidth="5" '
        f'markerHeight="5" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="{CABLE}"/></marker></defs>',
        f'<path class="chemin" d="{d}" fill="none" stroke="{CABLE}" stroke-width="3" '
        'stroke-linecap="round" stroke-linejoin="round" marker-end="url(#fleche-cable)"/>',
    ]
    for p in chemin.attaches:
        x, y = place(*ecran(p))
        lignes.append(f'<circle class="attache" cx="{_n(x)}" cy="{_n(y)}" r="4" fill="#ffffff" '
                      f'stroke="{CABLE}" stroke-width="1.5"/>')
    lignes += [_ligne_cable("fil", fil.points, place, ecran, 1) for fil in chemin.fils]
    lignes.append("</g>")
    return lignes


def _ligne_cable(classe: str, points, place, ecran, epaisseur: float) -> str:
    d = "M" + " L".join(f"{_n(x)} {_n(y)}" for x, y in (place(*ecran(p)) for p in points))
    return (f'<path class="{classe}" d="{d}" fill="none" stroke="{CABLE}" '
            f'stroke-width="{_n(epaisseur)}" stroke-linejoin="round"/>')


def _fils_loupe(chemin: CheminCable, place, ecran, echelle) -> list[str]:
    """Dans la loupe, la rallonge à son diamètre, ses conducteurs et les fils
    des capteurs, jusqu’aux raccords."""
    return ([_ligne_cable("rallonge", chemin.points, place, ecran, chemin.diametre * echelle)]
            + [_ligne_cable("conducteur", f.conducteur, place, ecran, 1.6) for f in chemin.fils]
            + [_ligne_cable("fil", f.points, place, ecran, 1.6) for f in chemin.fils])


# --- Les mots sur le dessin --------------------------------------------------------

ECART_MOT = 4  # px : entre un mot et le trait le plus proche
PAS_MOT = 6  # px : entre deux essais de place, en s’éloignant
LOIN_MOT = 420  # px : au plus, de ce qu’un mot nomme
ECART_RALLONGE = 40  # mm : du bout de la rallonge au point que son mot désigne dans la loupe


class _Mots:
    """Les mots posés sur un dessin, chacun au plus près de ce qu’il nomme, où
    il ne recouvre aucun trait, aucun cercle (x, y, rayon) ni un autre mot ; un
    renvoi le relie à ce qu’il nomme."""

    def __init__(self, bornes, traits=(), cercles=(), dans=None, corps: float = REPERE_TEXTE):
        self.bornes = bornes  # (x0, y0, x1, y1)
        self.segments = list(_segments(traits))
        self.cercles = list(cercles)
        self.dans = dans  # le cercle d’où les mots ne sortent pas (la loupe)
        self.corps = corps
        self.lignes: list[str] = []

    def _libre(self, x0, y0, x1, y1) -> bool:
        bx0, by0, bx1, by1 = self.bornes
        if x0 < bx0 or y0 < by0 or x1 > bx1 or y1 > by1:
            return False
        if self.dans is not None:
            cx, cy, r = self.dans
            if any(math.dist((x, y), (cx, cy)) > r for x in (x0, x1) for y in (y0, y1)):
                return False
        for cx, cy, r in self.cercles:
            if math.dist((cx, cy), (min(max(cx, x0), x1), min(max(cy, y0), y1))) < r:
                return False
        return not any(_traverse(a, b, x0, y0, x1, y1) for a, b in self.segments)

    def poser(self, texte: str, vise, couleur: str, renvoi: bool = True, gras: bool = False) -> None:
        """Pose `texte` au plus près du point `vise` (dessus, sans renvoi)."""
        dx = largeur_texte(texte, self.corps, gras) / 2 + ECART_MOT
        dy = self.corps / 2 + ECART_MOT
        for rayon in range(3 * PAS_MOT if renvoi else 0, LOIN_MOT, PAS_MOT):
            centres = [(vise[0] + rayon * math.cos(a * math.pi / 12),
                        vise[1] + rayon * math.sin(a * math.pi / 12)) for a in range(24)]
            libre = next(((x, y) for x, y in centres if self._libre(x - dx, y - dy, x + dx, y + dy)), None)
            if libre is not None:
                break
        else:
            raise ValueError(f"aucune place libre pour « {texte} » sur le dessin")
        x, y = libre
        x0, y0, x1, y1 = x - dx, y - dy, x + dx, y + dy
        if renvoi:
            ax = min(max(vise[0], x0 + ECART_MOT), x1 - ECART_MOT)
            ay = min(max(vise[1], y0 + 2), y1 - 2)
            self.segments.append(((ax, ay), vise))
            self.lignes.append(f'<path class="renvoi" d="M{_n(ax)} {_n(ay)} L{_n(vise[0])} {_n(vise[1])}" '
                               f'stroke="{couleur}" stroke-width="0.8" fill="none"/>')
        graisse = ' font-weight="700"' if gras else ""
        self.lignes.append(f'<text x="{_n(x)}" y="{_n(y + 0.3 * self.corps)}" text-anchor="middle" '
                           f'font-size="{self.corps}"{graisse} fill="{couleur}">{_xml(texte)}</text>')
        coins = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        self.segments += [*zip(coins, coins[1:]), ((x0, y0), (x1, y1))]

    def groupe(self, classe: str = "etiquettes") -> list[str]:
        return [f'<g class="{classe}" font-family="sans-serif">', *self.lignes, "</g>"]


def _traverse(a, b, x0, y0, x1, y1) -> bool:
    """Le segment a → b passe-t-il dans la boîte ?"""
    (ax, ay), (bx, by) = a, b
    if max(ax, bx) < x0 or min(ax, bx) > x1 or max(ay, by) < y0 or min(ay, by) > y1:
        return False
    t0, t1 = 0.0, 1.0
    for p, q in ((ax - bx, ax - x0), (bx - ax, x1 - ax), (ay - by, ay - y0), (by - ay, y1 - ay)):
        if p < 0:
            t0 = max(t0, q / p)
        elif p > 0:
            t1 = min(t1, q / p)
    return t0 <= t1


def _en_pixels(traits, place) -> list:
    return [[place(*p) for p in t] for t in traits]


def _lignes_de_cote(cotes, place, ecran) -> list:
    return [[place(*ecran(a)), place(*ecran(b))] for c in cotes if c is not None for a, b in c.traits]


def _mots_cable(posee: Posee, mots: _Mots, place, ecran) -> None:
    """Ce que sont le bout d’un câble et sa boucle ; et, sur le mur, le passage
    nommé, que le câble n’approche pas."""
    chemin = posee.cable
    if posee.mur is not None:
        o = posee.mur
        mots.poser("passage", place(*ecran((o.largeur / 2, MONTANT_Y, o.hauteur / 2))), "#495057",
                   renvoi=False)
    mots.poser(chemin.vers, place(*ecran(chemin.bout)), CABLE)
    if chemin.creux is not None:
        mots.poser("boucle d’égouttage", place(*ecran(chemin.creux)), CABLE)


def _mots_fils(chemin: CheminCable, mots: _Mots, place, ecran) -> None:
    """Dans la loupe : la rallonge et les fils de chaque capteur."""
    xb, yb, zb = chemin.bout
    for capteur in dict.fromkeys(f.capteur for f in chemin.fils):
        x, y, z = max((f.points[-1] for f in chemin.fils if f.capteur == capteur), key=lambda q: q[2])
        dehors = math.copysign(FILS_LOUPE / 2, x - xb)
        lieu = "fermée" if "fermée" in capteur else "ouverte"
        mots.poser(f"fils « {lieu} »", place(*ecran((x + dehors, y, z))), CABLE)
    sens = math.copysign(1, chemin.coin[0] - xb)
    mots.poser("rallonge", place(*ecran((xb + sens * ECART_RALLONGE, yb, zb))), CABLE)


# --- Les cotes sur l’image -------------------------------------------------------

COTE_TRAIT = "#7048e8"  # les lignes de cote et leurs numéros
NUMERO_RAYON = 8.5  # px
NUMERO_AU_DESSUS = 36  # px : d’une cote hors loupe à son numéro
LIGNE_TABLEAU = 19  # px, par ligne de texte du tableau des cotes
CARACTERES_LIGNE = 145  # au plus, par ligne de texte du tableau
TRAIT_MIN = 7  # px : une ligne de cote plus courte n’est pas dessinée


def _couper(texte: str, n: int = CARACTERES_LIGNE) -> list[str]:
    lignes, courante = [], ""
    for mot in texte.split(" "):
        essai = f"{courante} {mot}".strip()
        if courante and len(essai) > n:
            lignes.append(courante)
            courante = mot
        else:
            courante = essai
    return lignes + [courante]


def _xml(texte: str) -> str:
    return texte.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def hauteur_dessin(svg: str) -> float:
    """La hauteur du dessin d’une image, sans les tableaux dessous."""
    tableau = re.search(r'<g class="tableau-\w+"[^>]*>\s*<path d="M[\d.]+ ([\d.]+) ', svg)
    return float(tableau[1] if tableau else re.search(r'viewBox="0 0 [\d.]+ ([\d.]+)"', svg)[1])


def hauteur_tableau(cotes) -> int:
    """La hauteur d’un tableau sous le dessin (0 sans lignes)."""
    if not cotes:
        return 0
    lignes = sum(len(_couper(f"{c.ligne}")) for c in cotes)
    return 34 + lignes * LIGNE_TABLEAU + 8


def _numero(x, y, n) -> list[str]:
    return [f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{NUMERO_RAYON}" fill="#ffffff" '
            f'stroke="{COTE_TRAIT}" stroke-width="1.3"/>',
            f'<text x="{_n(x)}" y="{_n(y + 0.5)}" text-anchor="middle" dominant-baseline="middle" '
            f'font-size="10.5" font-weight="700" fill="{COTE_TRAIT}">{n}</text>']


class _Places:
    """Les numéros déjà posés : un nouveau numéro s’écarte de ceux-là."""

    def __init__(self, bornes):
        self.prises: list[tuple[float, float]] = []
        self.bornes = bornes

    def libre(self, x, y) -> tuple[float, float]:
        x0, y0, x1, y1 = self.bornes
        ecart = 2 * NUMERO_RAYON + 2
        essais = [(0, 0)] + [(r * math.cos(a * math.pi / 4), r * math.sin(a * math.pi / 4))
                             for r in (ecart, 2 * ecart, 3 * ecart) for a in range(8)]
        for dx, dy in essais:
            cx = min(max(x + dx, x0 + NUMERO_RAYON), x1 - NUMERO_RAYON)
            cy = min(max(y + dy, y0 + NUMERO_RAYON), y1 - NUMERO_RAYON)
            if all(math.dist((cx, cy), p) >= ecart for p in self.prises):
                self.prises.append((cx, cy))
                return cx, cy
        self.prises.append((x, y))
        return x, y


def _cotes_dessin_numerotees(cotes, place, ecran, places: _Places) -> list[str]:
    """Les lignes de cote (flèches aux deux bouts) et le numéro de chaque
    cote : au milieu de sa plus longue ligne, ou sur ce qu’elle place. Une
    cote None (dessinée ailleurs, dans la loupe ou hors d’elle) garde son
    numéro."""
    lignes = []
    for n, cote in enumerate(cotes, 1):
        if cote is None:
            continue
        traits = []
        for a, b in cote.traits:
            pa, pb = place(*ecran(a)), place(*ecran(b))
            if math.dist(pa, pb) >= TRAIT_MIN:
                traits.append((pa, pb))
        lignes.append(f'<g class="cote" data-numero="{n}">')
        for pa, pb in traits:
            lignes.append(f'<path d="M{_n(pa[0])} {_n(pa[1])} L{_n(pb[0])} {_n(pb[1])}" '
                          f'stroke="{COTE_TRAIT}" stroke-width="1" fill="none" '
                          'marker-start="url(#fleche-cote)" marker-end="url(#fleche-cote)"/>')
        for a, b in cote.attaches:
            (ax, ay), (bx, by) = place(*ecran(a)), place(*ecran(b))
            lignes.append(f'<path class="attache-cote" d="M{_n(ax)} {_n(ay)} L{_n(bx)} {_n(by)}" '
                          f'stroke="{COTE_TRAIT}" stroke-width="1.6" fill="none"/>')
        if traits:
            pa, pb = max(traits, key=lambda t: math.dist(*t))
            base = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
        elif cote.ancre is not None:
            base = place(*ecran(cote.ancre))
        else:
            lignes.append("</g>")
            continue
        # Un numéro au milieu d’une ligne aussi courte que lui la cacherait.
        x, y = places.libre(base[0], base[1] - NUMERO_AU_DESSUS if cote.hors_loupe else base[1])
        if math.dist((x, y), base) > NUMERO_RAYON:
            lignes.append(f'<path d="M{_n(base[0])} {_n(base[1])} L{_n(x)} {_n(y)}" '
                          f'stroke="{COTE_TRAIT}" stroke-width="0.6" fill="none"/>')
        lignes += _numero(x, y, n)
        lignes.append("</g>")
    return lignes


def _tableau_cotes(cotes, y0: float) -> list[str]:
    """Le tableau des cotes sous le dessin : numéro, objet et position."""
    if not cotes:
        return []
    lignes = [f'<g class="tableau-cotes" font-family="sans-serif" font-size="12.5" fill="#212529">',
              f'<path d="M{MARGE_IMAGE} {_n(y0)} L{LARGEUR_SOUS - MARGE_IMAGE} {_n(y0)}" '
              f'stroke="{GRIS}" stroke-width="0.8"/>',
              f'<text x="{MARGE_IMAGE}" y="{_n(y0 + 20)}" font-weight="700">Cotes de pose, en mm '
              '<tspan font-weight="400" fill="#495057">(gauche et droite vus du côté protégé ; '
              'chaque cote part d’un bord ou d’un repère visible)</tspan></text>']
    y = y0 + 34
    for n, cote in enumerate(cotes, 1):
        morceaux = _couper(cote.ligne)
        lignes += [f'<g class="ligne-cote" data-numero="{n}">']
        lignes += _numero(MARGE_IMAGE + NUMERO_RAYON, y + LIGNE_TABLEAU / 2 - 1, n)
        for k, morceau in enumerate(morceaux):
            if k == 0:
                objet, _, reste = morceau.partition(" : ")
                contenu = (f'<tspan font-weight="700">{_xml(objet)} :</tspan> {_xml(reste)}'
                           if reste or morceau.endswith(" :") else _xml(morceau))
            else:
                contenu = _xml(morceau)
            lignes.append(f'<text x="{MARGE_IMAGE + 2 * NUMERO_RAYON + 8}" '
                          f'y="{_n(y + LIGNE_TABLEAU / 2 + 3)}">{contenu}</text>')
            y += LIGNE_TABLEAU
        lignes.append("</g>")
    lignes.append("</g>")
    return lignes


def _tableau_lignes(classe: str, titre: str, precision: str, elements, y0: float) -> list[str]:
    """Un tableau de poses ou de liaisons, numéroté, dessiné comme celui des cotes."""
    if not elements:
        return []
    lignes = [f'<g class="tableau-{classe}" font-family="sans-serif" font-size="12.5" fill="#212529">',
              f'<path d="M{MARGE_IMAGE} {_n(y0)} L{LARGEUR_SOUS - MARGE_IMAGE} {_n(y0)}" '
              f'stroke="{GRIS}" stroke-width="0.8"/>',
              f'<text x="{MARGE_IMAGE}" y="{_n(y0 + 20)}" font-weight="700">{titre} '
              f'<tspan font-weight="400" fill="#495057">{precision}</tspan></text>']
    y = y0 + 34
    for n, element in enumerate(elements, 1):
        for k, morceau in enumerate(_couper(element)):
            if k == 0:
                lignes.append(f'<text x="{MARGE_IMAGE + 12}" y="{_n(y + LIGNE_TABLEAU / 2 + 3)}" '
                              f'text-anchor="end" font-weight="700">{n}</text>')
            lignes.append(f'<text x="{MARGE_IMAGE + 25}" y="{_n(y + LIGNE_TABLEAU / 2 + 3)}">'
                          f'{_xml(morceau)}</text>')
            y += LIGNE_TABLEAU
    lignes.append("</g>")
    return lignes


POSES_TITRE = ("À poser", "(trou : colonne en lettres, rangée en chiffres)")
POSES_TITRE_IMPRIMEE = (POSES_TITRE[0], "(les places sont imprimées sur la carte)")
LIAISONS_TITRE = ("À relier", "(une ligne : un même fil, dans cet ordre)")


def _tableaux(posee: Posee, y: float) -> list[str]:
    """Sous le dessin : les cotes, puis ce qui se pose, puis ce qui se relie."""
    poses_, liaisons = [p.ligne for p in posee.poses], [l.texte for l in posee.liaisons]
    lignes = _tableau_cotes(posee.cotes, y)
    y += hauteur_tableau(posee.cotes)
    imprimee = posee.sous_etape.plan and PLANS[posee.sous_etape.plan].imprimee
    titre = POSES_TITRE_IMPRIMEE if imprimee else POSES_TITRE
    lignes += _tableau_lignes("poses", *titre, poses_, y)
    y += _hauteur_lignes(poses_)
    return lignes + _tableau_lignes("liaisons", *LIAISONS_TITRE, liaisons, y)


def _hauteur_lignes(elements) -> int:
    return 34 + sum(len(_couper(e)) for e in elements) * LIGNE_TABLEAU + 8 if elements else 0


def _hauteur_tableaux(posee: Posee) -> int:
    return (hauteur_tableau(posee.cotes) + _hauteur_lignes([p.ligne for p in posee.poses])
            + _hauteur_lignes([l.texte for l in posee.liaisons]))


FLECHE_COTE = (f'<defs><marker id="fleche-cote" viewBox="0 0 10 10" refX="9" refY="5" '
               f'markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
               f'<path d="M0 1 L10 5 L0 9 z" fill="{COTE_TRAIT}"/></marker></defs>')


def image(posee: Posee) -> str:
    """L’image d’une sous-étape en SVG : les pièces déjà posées en gris,
    celles de la sous-étape en couleur, sa visserie à sa place avec son repère
    et son nombre (dans une loupe si elle est serrée), le mur percé (une fois
    l’ensemble posé) en trait fin, lignes cachées retirées ; et, en vignette,
    ce qui est déjà monté ailleurs."""
    if posee.sous_etape.plan:
        return _image_plan(posee)
    if posee.sous_etape.gros_plan:
        return _image_gros_plan(posee)
    posee = mise_en_scene(posee)
    murs = [forme_mur(posee.mur)] if posee.mur is not None else []
    bord = projeter([], posee.vue, bord_ouverture(posee.mur)).coupes if murs else ()
    valeur, reste, mur, scene = _classer(list(posee.en_valeur), list(posee.deja_posees), murs,
                                         posee.vue)
    # Les pièces à montrer que le reste cache toutes (sous le capot, dans la
    # boîte fermée : les réglages du premier essai) se dessinent en tirets.
    cachees = (projeter(formes(list(posee.en_valeur)), posee.vue).traits
               if posee.en_valeur and not valeur else [])
    classes = (bord, mur, reste, valeur, posee.apercu, cachees)
    cadre = (COLONNE, MARGE_IMAGE, LARGEUR_SOUS - COLONNE, HAUTEUR_SOUS - MARGE_IMAGE)
    if posee.sous_etape.a_cote and not posee.fixations:
        cadre = (MARGE_IMAGE, *cadre[1:])  # pas de repères à gauche : la place de ce qu’on dessine à côté
    place, echelle = _cadrage(scene.boite(), cadre)
    ecran = _projete(posee.vue)
    loupe = _loupe(posee, place, ecran)

    hauteur = HAUTEUR_SOUS + _hauteur_tableaux(posee)
    lignes = _entete(f"Étape {posee.numero}.{posee.sous} : {posee.titre}", LARGEUR_SOUS, hauteur)
    if posee.cotes:
        lignes.append(FLECHE_COTE)
    places = _Places(cadre)
    lignes.append('<g fill="none" stroke-linecap="round" stroke-linejoin="round">')
    lignes += _traits(classes, place)
    lignes.append("</g>")
    lignes += _cable(posee, place, ecran)
    visserie, positions = _visserie(posee, place, echelle, ecran, nouvelle=loupe is None)
    lignes += visserie
    dans_loupe: list[Cote] = []
    if loupe is not None:
        (cx, cy), facteur, _ = loupe
        petit = LOUPE_RAYON / facteur
        dans_loupe = [c for c in posee.cotes
                      if not c.hors_loupe and _points_cote(c, place, ecran) and all(
                          math.dist(q, (cx, cy)) <= petit for q in _points_cote(c, place, ecran))]
    hors_loupe = [None if any(c is d for d in dans_loupe) else c for c in posee.cotes]
    lignes.append('<g class="cotes">')
    lignes += _cotes_dessin_numerotees(hors_loupe, place, ecran, places)
    lignes.append("</g>")
    traits = [*bord, *mur, *reste, *valeur, *cachees]
    etiquettes: list[str] = []
    if posee.cable is not None:
        obstacles = _en_pixels(traits, place) + _lignes_de_cote(hors_loupe, place, ecran)
        obstacles.append([place(*ecran(p)) for p in posee.cable.points])
        cercles = [(*p, NUMERO_RAYON + 2) for p in places.prises]
        cercles += [(*place(*ecran(p)), 6) for p in posee.cable.attaches]
        cercles.append((*place(*ecran(posee.cable.bout)), 16))  # la flèche
        if loupe is not None:
            (cx, cy), facteur, (lx, ly) = loupe
            cercles += [(cx, cy, LOUPE_RAYON / facteur + 2), (lx, ly, LOUPE_RAYON + 4)]
            obstacles.append([(cx, cy), (lx, ly)])  # le trait qui les relie
        if posee.autres:
            x0, y0, x1, y1 = VIGNETTE
            obstacles.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)])
        marge = COLONNE if posee.fixations else MARGE_IMAGE  # les colonnes sont aux repères
        mots = _Mots((marge, MARGE_IMAGE, LARGEUR_SOUS - marge, HAUTEUR_SOUS - MARGE_IMAGE),
                     obstacles, cercles)
        _mots_cable(posee, mots, place, ecran)
        etiquettes = mots.groupe()
    if loupe is not None:
        (cx, cy), facteur, (lx, ly) = loupe

        def place_loupe(u, v):
            x, y = place(u, v)
            return lx + (x - cx) * facteur, ly + (y - cy) * facteur

        def dans_la_loupe(points):
            xs, ys = [p[0] for p in points], [p[1] for p in points]
            return (min(xs) <= lx + LOUPE_RAYON and max(xs) >= lx - LOUPE_RAYON
                    and min(ys) <= ly + LOUPE_RAYON and max(ys) >= ly - LOUPE_RAYON)

        petit = LOUPE_RAYON / facteur
        distance = math.dist((cx, cy), (lx, ly))
        ux, uy = (lx - cx) / distance, (ly - cy) / distance
        lignes += [
            f'<g class="loupe">',
            f'<clipPath id="loupe"><circle cx="{_n(lx)}" cy="{_n(ly)}" r="{LOUPE_RAYON}"/></clipPath>',
            f'<circle cx="{_n(cx)}" cy="{_n(cy)}" r="{_n(petit)}" fill="none" stroke="{VISSERIE}" '
            'stroke-width="1"/>',
            f'<path d="M{_n(cx + ux * petit)} {_n(cy + uy * petit)} '
            f'L{_n(lx - ux * LOUPE_RAYON)} {_n(ly - uy * LOUPE_RAYON)}" stroke="{VISSERIE}" '
            'stroke-width="1"/>',
            f'<circle cx="{_n(lx)}" cy="{_n(ly)}" r="{LOUPE_RAYON}" fill="#ffffff"/>',
            '<g clip-path="url(#loupe)">',
            '<g fill="none" stroke-linecap="round" stroke-linejoin="round">',
        ]
        lignes += _traits(classes, place_loupe, dans_la_loupe)
        lignes.append("</g>")
        fils = posee.cable.fils if posee.cable is not None else ()
        if fils:
            lignes += _fils_loupe(posee.cable, place_loupe, ecran, echelle * facteur)
        visserie, positions = _visserie(posee, place_loupe, echelle * facteur, ecran)
        lignes += visserie
        places_loupe = _Places((lx - LOUPE_RAYON, ly - LOUPE_RAYON, lx + LOUPE_RAYON, ly + LOUPE_RAYON))
        lignes += _cotes_dessin_numerotees([c if any(c is d for d in dans_loupe) else None
                                            for c in posee.cotes],
                                           place_loupe, ecran, places_loupe)
        if fils:
            obstacles = _en_pixels(traits, place_loupe)
            obstacles += [[place_loupe(*ecran(p)) for p in points]
                          for points in (posee.cable.points, *(f.points + f.conducteur[::-1] for f in fils))]
            mots = _Mots((lx - LOUPE_RAYON, ly - LOUPE_RAYON, lx + LOUPE_RAYON, ly + LOUPE_RAYON),
                         obstacles, dans=(lx, ly, LOUPE_RAYON - 2))
            _mots_fils(posee.cable, mots, place_loupe, ecran)
            lignes += mots.groupe("etiquettes-loupe")
        lignes += ["</g>",
                   f'<circle cx="{_n(lx)}" cy="{_n(ly)}" r="{LOUPE_RAYON}" fill="none" '
                   f'stroke="{VISSERIE}" stroke-width="1.5"/>',
                   "</g>"]
    lignes += etiquettes
    lignes += _reperes(positions, bool(posee.autres))
    lignes += _vignette(posee)
    lignes += _tableaux(posee, HAUTEUR_SOUS)
    lignes += ["</svg>", ""]
    return "\n".join(lignes)


# --- Le plan d’une carte -----------------------------------------------------------

HAUTEUR_PLAN = HAUTEUR_SOUS  # px


def _image_plan(posee: Posee) -> str:
    """Le plan de la carte que la sous-étape équipe ou câble, vu du côté des
    composants : ceux qu’elle pose en orange, les fils qu’elle soude en
    couleur, et dessous les trous de chacun ; en vignette, la porte."""
    plaque = PLANS[posee.sous_etape.plan]
    face = "supercondensateurs" if posee.sous_etape.plan in (RESERVE_NUE, RESERVE_COMMANDEE) else "composants"
    hauteur = HAUTEUR_PLAN + _hauteur_tableaux(posee)
    lignes = _entete(f"Étape {posee.numero}.{posee.sous} : {posee.titre}", LARGEUR_SOUS, hauteur)
    if posee.cotes:
        lignes.append(FLECHE_COTE)
    droite = VIGNETTE[0] - 8
    nouvelles = {p.nom for p in posee.nouvelles}
    posees = {p.nom for p in posee.en_valeur + posee.deja_posees} - nouvelles
    lignes += plan.dessiner(plaque, posees, nouvelles, list(posee.liaisons),
                            (10, 30, droite, HAUTEUR_PLAN - 10))
    lignes.append(f'<text x="10" y="20" font-family="sans-serif" font-size="13" font-weight="700" '
                  f'fill="#212529">{plaque.designation}, vue du côté des {face}'
                  '<tspan font-weight="400" fill="#495057"> (au dos, gauche et droite s’échangent)'
                  '</tspan></text>')
    x, y = VIGNETTE[0], 60
    legende = [(plan.ETAPE, "à poser ici")] if posee.poses else []
    legende += [(plan.POSEE, "déjà posé")] if posees - {plaque.nom} else []
    legende += [(plan.FILS[0], "fils à souder, numérotés")] if any(l.points for l in posee.liaisons) else []
    for couleur, texte in legende:
        lignes.append(f'<path d="M{x} {y} L{x + 18} {y}" stroke="{couleur}" stroke-width="3"/>')
        lignes.append(f'<text x="{x + 25}" y="{y + 4}" font-family="sans-serif" font-size="12" '
                      f'fill="#212529">{texte}</text>')
        y += 20
    lignes += _vignette(posee)
    lignes += _tableaux(posee, HAUTEUR_PLAN)
    lignes += ["</svg>", ""]
    return "\n".join(lignes)


# --- Le gros plan : de petites pièces, des deux côtés ------------------------------

# Une sous-étape en gros plan dessine la porte entière en haut, aussi grande que
# sur les autres images, où un cercle nommé dit où se posent les pièces ;
# dessous, deux panneaux ne montrent que ces pièces et le bout du U qui les
# porte, en grand, d’un côté puis de l’autre.
RAYON_EMPLACEMENT = 26  # px
CORPS_EMPLACEMENT = 15  # px
EMPLACEMENT = "#d0ebff"  # le fond du cercle
HAUTEUR_PANNEAU = 388  # px
VUES_GROS_PLAN = (("Vu du côté protégé", (0.8, -2, 0.6)),
                  ("Vu du côté du vantail, le U retiré", (0.8, 2, -0.6)))
HAUT_GROS_PLAN = 330  # px : au plus, le dessin du haut quand une vignette l’accompagne
VUES_LEVIER = ((0.9, -2, 1.0), (0.9, 2, 1.0))  # le couvercle de dehors, puis de dedans
AUTOUR_LEVIER = 12  # mm de couvercle dessinés autour des pièces du débrayage
BORD_U = 10  # mm de U dessinés de chaque côté des pièces
RECUL_GROS_PLAN = {**RECUL_PX, "vis": 62, "rivet": 62, "rondelle": 36, "écrou": 70}


def _bout_du_u(u: Piece, pieces) -> Piece:
    """L’aile avant du U, coupée autour des pièces qu’elle porte."""
    b = FreeCAD.BoundBox()
    for p in pieces:
        b.add(p.forme.BoundBox)
    bu = u.forme.BoundBox
    aile = u.forme.common(boite(b.XMin - BORD_U, b.XMax + BORD_U, bu.YMin, b.YMax + 1,
                                bu.ZMin, bu.ZMax))
    # L’aile seule : l’âme, en haut, cacherait les pièces vues de dessus.
    solides = sorted(aile.Solids, key=lambda s: -s.Volume)
    return depuis_forme(u.nom, u.groupe, u.designation, u.materiau, u.section,
                        b.XLength + 2 * BORD_U, solides[0])


def _reperes_panneau(positions: dict[str, list], x: float, y: float) -> list[str]:
    """Le repère et le nombre de chaque article d’un panneau, empilés en haut à
    gauche, avec un renvoi vers chacun de ses symboles."""
    lignes = [f'<g class="reperes" font-family="sans-serif" font-size="{REPERE_TEXTE}" '
              f'font-weight="600" fill="{VISSERIE}" dominant-baseline="middle">']
    for i, (reference, points) in enumerate(positions.items()):
        yi = y + i * INTERLIGNE_REPERES
        largeur = 7.2 * (len(reference) + 4)
        renvois = "".join(f"M{_n(x + largeur)} {_n(yi)} L{_n(px)} {_n(py)}" for px, py in points)
        lignes.append(f'<path class="renvoi" d="{renvois}" stroke="{VISSERIE}" '
                      'stroke-width="0.5" stroke-opacity="0.6" fill="none"/>')
        lignes.append(f'<text class="repere" data-repere="{reference}" x="{_n(x)}" '
                      f'y="{_n(yi)}" text-anchor="start">{len(points)} × {reference}</text>')
    lignes.append("</g>")
    return lignes


@dataclass(frozen=True)
class Panneau:
    """Un panneau du gros plan : ce qu’il montre, et d’où."""

    titre: str
    vue: tuple[float, float, float]
    valeur: tuple[Piece, ...]
    gris: tuple[Piece, ...]
    mots: tuple[tuple[str, Point], ...] = ()  # ce que sont les pièces
    geste: tuple[Point, ...] = ()  # une flèche : le mouvement de la main


def _vers(posee: Posee, vue) -> tuple[float, float, float]:
    return (math.copysign(vue[0], posee.vue[0]), *vue[1:])


def _panneaux_capteur(posee: Posee) -> list[Panneau]:
    """Le capteur et sa patte sur le bout du U, des deux côtés."""
    u = _bout_du_u(next(p for p in posee.deja_posees if p.designation == "U du haut"), posee.nouvelles)
    return [Panneau(titre, _vers(posee, vue), posee.nouvelles, gris)
            for (titre, vue), gris in zip(VUES_GROS_PLAN, ((u,), ()))]


def _bout_visible(piece: Piece, vue) -> Point:
    """Le sommet de la pièce le plus proche de qui la regarde."""
    v = FreeCAD.Vector(*vue)
    return tuple(max((s.Point for s in piece.forme.Vertexes), key=lambda p: round(p.dot(v), 3)))


def _panneaux_levier(posee: Posee) -> list[Panneau]:
    """Les pièces du débrayage que porte le couvercle : de dehors et de
    dedans ; ou, pour le ressort, levier au repos puis levé."""
    ailleurs = ("Couvercle", "Bouton local", "LED tricolore")
    couvercle = next(p for p in posee.deja_posees if p.designation == "Couvercle")
    avant = tuple(p for p in posee.deja_posees if p.designation not in ailleurs)
    b = FreeCAD.BoundBox()
    for p in (*avant, *posee.nouvelles):
        if p.designation in ("Presse-étoupe du levier", "Patte du ressort"):
            b.add(p.forme.BoundBox)
    bc, a = couvercle.forme.BoundBox, AUTOUR_LEVIER
    bout = depuis_forme(couvercle.nom, couvercle.groupe, couvercle.designation, couvercle.materiau,
                        couvercle.section, couvercle.longueur_mm, couvercle.forme.common(
                            boite(b.XMin - a, b.XMax + a, bc.YMin, bc.YMax,
                                  max(b.ZMin - a, bc.ZMin), b.ZMax + a)))
    dehors, dedans = (_vers(posee, v) for v in VUES_LEVIER)

    def cote_dehors(p: Piece) -> bool:
        return p.forme.BoundBox.Center.y < bc.Center.y

    # De dehors, le couvercle cache ce qui est dans la boîte : pas dessiné.
    avant_dehors = tuple(p for p in avant if cote_dehors(p) or p.designation in (
        "Presse-étoupe du levier", "Axe du levier"))
    if posee.leve:
        leve = {p.nom: p for p in posee.leve}
        ressort = posee.nouvelles
        br = ressort[0].forme.BoundBox
        boucles = (("trou de la patte", (br.Center.x, br.Center.y, br.ZMax)),
                   ("trou du levier", (br.Center.x, br.Center.y, br.ZMin)))
        return [
            Panneau("Au repos : le pignon est dans les dents", dehors, ressort, (bout, *avant_dehors),
                    (("ressort", tuple(br.Center)), *boucles, ("lever", posee.geste[6])), posee.geste),
            Panneau("Levier levé : le pignon est sorti", dehors, tuple(leve[p.nom] for p in ressort),
                    (bout, *(leve[p.nom] for p in avant_dehors)))]

    # Le presse-étoupe se voit des deux côtés : son écrou, puis son chapeau.
    presse = [p for p in posee.nouvelles if p.designation == "Presse-étoupe du levier"]
    autres = [p for p in posee.nouvelles if p not in presse]

    def mots(vue, pieces, nom_presse):
        return (tuple((C.nom(p), _bout_visible(p, vue)) for p in pieces)
                + tuple((nom_presse, _bout_visible(p, vue)) for p in presse))

    if any(cote_dehors(p) for p in autres):
        premier = Panneau("Vu de dehors", dehors, posee.nouvelles, (bout, *avant_dehors),
                          mots(dehors, [p for p in autres if cote_dehors(p)], "l’écrou du presse-étoupe"))
        second = Panneau("Vu de dedans", dedans, posee.nouvelles, (bout, *avant),
                         mots(dedans, [p for p in autres if not cote_dehors(p)], "le chapeau du presse-étoupe"))
        return [premier, second]
    derriere = [p for p in autres if p.designation in ("Manivelle", "Axe du levier")]
    devant = [p for p in autres if p not in derriere]
    return [Panneau("Vu du couvercle, le couvercle retiré", dehors, posee.nouvelles, (),
                    mots(dehors, devant, "")),
            Panneau("Vu de dedans", dedans, posee.nouvelles, (bout, *avant), mots(dedans, derriere, ""))]


def _geste(points, place, ecran) -> list[str]:
    """Une flèche épaisse le long des points."""
    pixels = [place(*ecran(p)) for p in points]
    (ax, ay), (bx, by) = pixels[-2:]
    longueur = math.dist((ax, ay), (bx, by))
    ux, uy = (bx - ax) / longueur, (by - ay) / longueur
    tete = [(bx + 14 * ux, by + 14 * uy), (bx - 7 * uy, by + 7 * ux), (bx + 7 * uy, by - 7 * ux)]
    d = "M" + " L".join(f"{_n(x)} {_n(y)}" for x, y in pixels)
    sommets = " ".join(f"{_n(x)},{_n(y)}" for x, y in tete)
    return ['<g class="geste">', f'<path d="{d}" fill="none" stroke="{VISSERIE}" stroke-width="4"/>',
            f'<polygon points="{sommets}" fill="{VISSERIE}"/>', "</g>"]


def _image_gros_plan(posee: Posee) -> str:
    """L’image d’une sous-étape en gros plan (ses panneaux : Panneau). Chaque
    fixation est dans le panneau du côté par lequel elle entre ; chaque cote là
    où elle se lit."""
    sens = {f.point: f.sens[1] for _, f in posee.fixations}
    b = FreeCAD.BoundBox()
    for p in posee.nouvelles:
        b.add(p.forme.BoundBox)
    b.enlarge(1)

    def ou(cote: Cote) -> int:
        """Où se dessine une cote : la porte (0), si elle part d’ailleurs que
        des pièces du gros plan, sinon un panneau (1 ou 2)."""
        if not all(b.isInside(FreeCAD.Vector(*q)) for trait in cote.traits for q in trait):
            return 0
        if cote.fixations:
            return 1 if sens[cote.fixations[0]] > 0 else 2
        return 2

    def cotes(lieu: int) -> list[Cote | None]:
        return [c if ou(c) == lieu else None for c in posee.cotes]

    # La porte entière, et où se posent les pièces.
    valeur, reste, _, scene = _classer(list(posee.en_valeur), list(posee.deja_posees), [], posee.vue)
    _, v0, _, v1 = scene.boite()
    _, echelle = _cadrage(scene.boite(), (COLONNE, MARGE_IMAGE, LARGEUR_SOUS - COLONNE,
                                          HAUTEUR_SOUS - MARGE_IMAGE))
    bas_porte = math.ceil(MARGE_IMAGE + (v1 - v0) * echelle)
    if posee.autres:
        bas_porte = min(bas_porte, HAUT_GROS_PLAN)
    cadre = (COLONNE, MARGE_IMAGE, LARGEUR_SOUS - COLONNE, bas_porte)
    place, _ = _cadrage(scene.boite(), cadre)
    ecran = _projete(posee.vue)
    haut_panneau = bas_porte + 12
    bas = haut_panneau + HAUTEUR_PANNEAU
    hauteur = bas + MARGE_IMAGE // 2
    lignes = _entete(f"Étape {posee.numero}.{posee.sous} : {posee.titre}", LARGEUR_SOUS,
                     hauteur + hauteur_tableau(posee.cotes))
    lignes.append(FLECHE_COTE)
    x, y = place(*ecran((b.Center.x, b.Center.y, b.Center.z)))
    lignes.append(f'<circle class="emplacement" cx="{_n(x)}" cy="{_n(y)}" r="{RAYON_EMPLACEMENT}" '
                  f'fill="{EMPLACEMENT}" stroke="{VISSERIE}" stroke-width="2.5"/>')
    lignes.append('<g fill="none" stroke-linecap="round" stroke-linejoin="round">')
    lignes += _traits(((), [], reste, valeur, None, []), place)
    lignes.append("</g>")
    lignes.append('<g class="cotes">')
    places = _Places(cadre)
    r = RAYON_EMPLACEMENT - NUMERO_RAYON  # un numéro reste hors du cercle : il cacherait les pièces
    places.prises = [(x, y), (x - r, y), (x + r, y), (x, y - r), (x, y + r)]
    lignes += _cotes_dessin_numerotees(cotes(0), place, ecran, places)
    lignes.append("</g>")
    mots = _Mots((MARGE_IMAGE, MARGE_IMAGE / 2, LARGEUR_SOUS - MARGE_IMAGE, bas_porte),
                 _en_pixels([*reste, *valeur], place) + _lignes_de_cote(cotes(0), place, ecran),
                 [(x, y, RAYON_EMPLACEMENT + 2), *((*p, NUMERO_RAYON + 2) for p in places.prises)],
                 corps=CORPS_EMPLACEMENT)
    mots.poser(posee.sous_etape.gros_plan, (x, y - RAYON_EMPLACEMENT), VISSERIE, gras=True)
    lignes += mots.groupe()
    lignes += _vignette(posee, bas_porte)
    # Les deux panneaux.
    panneaux = (_panneaux_levier if posee.sous_etape.gros_plan == LEVIER else _panneaux_capteur)(posee)
    milieu = LARGEUR_SOUS / 2
    for i, panneau in enumerate(panneaux, 1):
        x0, x1 = (10, milieu - 5) if i == 1 else (milieu + 5, LARGEUR_SOUS - 10)
        y0 = haut_panneau
        valeur, reste, _, scene = _classer(list(panneau.valeur), list(panneau.gris), [], panneau.vue)
        ecran = _projete(panneau.vue)
        us, vs = zip(*((u, v) for u, v in (scene.boite()[:2], scene.boite()[2:],
                                           *map(ecran, panneau.geste))))
        place, echelle = _cadrage((min(us), min(vs), max(us), max(vs)),
                                  (x0 + 130, y0 + 50, x1 - 70, bas - 45))
        lignes += ['<g class="gros-plan">',
                   f'<rect x="{_n(x0)}" y="{_n(y0)}" width="{_n(x1 - x0)}" height="{_n(bas - y0)}" '
                   f'rx="4" fill="#ffffff" stroke="{VISSERIE}" stroke-width="1"/>',
                   f'<text x="{_n(x0 + 10)}" y="{_n(y0 + 18)}" font-family="sans-serif" '
                   f'font-size="13" font-weight="700" fill="#495057">{panneau.titre}</text>',
                   '<g fill="none" stroke-linecap="round" stroke-linejoin="round">']
        lignes += _traits(((), [], reste, valeur, None, []), place)
        lignes.append("</g>")
        d_ici = replace(posee, fixations_posees=(),
                        fixations=tuple((q, f) for q, f in posee.fixations if (f.sens[1] > 0) == (i == 1)))
        visserie, positions = _visserie(d_ici, place, echelle, ecran, reculs=RECUL_GROS_PLAN)
        lignes += visserie
        lignes.append('<g class="cotes">')
        places = _Places((x0 + 4, y0 + 26, x1 - 4, bas - 4))
        lignes += _cotes_dessin_numerotees(cotes(i), place, ecran, places)
        lignes.append("</g>")
        lignes += _reperes_panneau(positions, x0 + 10, y0 + 42)
        if panneau.geste:
            lignes += _geste(panneau.geste, place, ecran)
        if panneau.mots:
            obstacles = _en_pixels([*reste, *valeur], place) + _lignes_de_cote(cotes(i), place, ecran)
            obstacles.append([place(*ecran(p)) for p in panneau.geste])
            obstacles += [[(x0 + 10, y0 + 42 + k * INTERLIGNE_REPERES), q]
                          for k, points in enumerate(positions.values()) for q in points]
            cercles = [(*p, NUMERO_RAYON + 2) for p in places.prises]
            cercles += [(*q, 8) for points in positions.values() for q in points]
            mots = _Mots((x0 + 4, y0 + 26, x1 - 4, bas - 4), obstacles, cercles)
            for texte, point in panneau.mots:
                mots.poser(texte, place(*ecran(point)), COULEUR if texte != "lever" else VISSERIE, gras=True)
            lignes += mots.groupe("etiquettes-panneau")
        lignes.append("</g>")
    lignes += _tableau_cotes(posee.cotes, hauteur)
    lignes += ["</svg>", ""]
    return "\n".join(lignes)


COTE_TEXTE = 14  # px


def _cote(lignes, a, b, texte, decale):
    """Une cote entre deux points de l’image (déjà placés) : trait, flèches
    en butée, texte au milieu, décalé de `decale` (px) perpendiculairement."""
    (ax, ay), (bx, by) = a, b
    lignes.append(f'<path class="cote" d="M{_n(ax)} {_n(ay)} L{_n(bx)} {_n(by)}" '
                  f'marker-start="url(#fleche)" marker-end="url(#fleche)"/>')
    mx, my = (ax + bx) / 2 + decale[0], (ay + by) / 2 + decale[1]
    lignes.append(f'<text x="{_n(mx)}" y="{_n(my)}">{texte}</text>')


def image_mur(prereglage: str, o: Ouverture) -> str:
    """Le mur percé vu du côté protégé, en SVG : l’ouverture et ses cotes, le
    mur plein à garder autour et les trous de fixation, cotés en mm."""
    x0, x1 = -o.gauche - MUR_AUTOUR, o.largeur + o.droite + MUR_AUTOUR
    z0, z1 = -o.dessous - MUR_AUTOUR, o.hauteur + o.dessus + MUR_AUTOUR
    place, echelle = _cadrage((x0, z0, x1, z1))

    def rect(classe, u0, v0, u1, v1, extra=""):
        (a, b), (c, d) = place(u0, v1), place(u1, v0)
        return (f'<rect class="{classe}" x="{_n(a)}" y="{_n(b)}" width="{_n(c - a)}" '
                f'height="{_n(d - b)}"{extra}/>')

    lignes = _entete(f"Ouverture du mur : {prereglage}, vue du côté protégé")
    lignes += [
        '<defs><marker id="fleche" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" '
        'markerHeight="6" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" '
        f'fill="{COULEUR}"/></marker></defs>',
        f'<g stroke-linejoin="round" font-family="sans-serif" font-size="{COTE_TEXTE}" '
        'text-anchor="middle" dominant-baseline="middle">',
        rect("mur", x0, z0, x1, z1, f' fill="#f1ebe4" stroke="{MUR}" stroke-width="0.8"'),
        rect("plein", -o.gauche, -o.dessous, o.largeur + o.droite, o.hauteur + o.dessus,
             f' fill="none" stroke="{GRIS}" stroke-width="0.8" stroke-dasharray="6 4"'),
        rect("ouverture", 0, 0, o.largeur, o.hauteur,
             f' fill="#ffffff" stroke="{COULEUR}" stroke-width="1.6"'),
    ]
    rayon = max(2.0, 5 * echelle)  # le trou de la cheville, Ø 10
    for x, z in o.trous:
        u, v = place(x, z)
        lignes.append(f'<circle class="trou" cx="{_n(u)}" cy="{_n(v)}" r="{_n(rayon)}" '
                      f'fill="none" stroke="{GRIS}" stroke-width="1"/>')
    lignes.append(f'<g class="cotes" stroke="{COULEUR}" stroke-width="1" fill="{COULEUR}">')
    milieu_x = o.largeur / 2
    _cote(lignes, place(0, o.hauteur * 0.3), place(o.largeur, o.hauteur * 0.3), o.largeur,
          (0, -COTE_TEXTE))
    _cote(lignes, place(o.largeur * 0.25, 0), place(o.largeur * 0.25, o.hauteur), o.hauteur,
          (COTE_TEXTE * 1.8, 0))
    haut = o.hauteur * 0.8
    _cote(lignes, place(-o.gauche, haut), place(0, haut), o.gauche, (0, -COTE_TEXTE))
    _cote(lignes, place(o.largeur, haut), place(o.largeur + o.droite, haut), o.droite,
          (0, -COTE_TEXTE))
    _cote(lignes, place(milieu_x, -o.dessous), place(milieu_x, 0), o.dessous,
          (COTE_TEXTE * 1.8, 0))
    _cote(lignes, place(milieu_x, o.hauteur), place(milieu_x, o.hauteur + o.dessus), o.dessus,
          (COTE_TEXTE * 1.8, 0))
    lignes += ["</g>", "</g>", "</svg>", ""]
    return "\n".join(lignes)


def nom_image(prereglage: str, numero: int, sous: int, facon: str = A_LA_MAIN) -> str:
    """(« 350 × 450 », 3, 2) → « notice-350x450-03-2.svg » : l’étape 3, sa
    deuxième sous-étape ; « notice-350x450-14-commandee-2.svg » pour celle des
    cartes commandées toutes faites, « -14-nue-2.svg » des circuits nus."""
    variante = "" if facon == A_LA_MAIN else f"{facon}-"
    return f"notice-{prereglage.replace(' × ', 'x')}-{numero:02d}-{variante}{sous}.svg"


def poser_facon(facon: str, modele: Modele, modules: dict | None = None) -> list[Posee]:
    """Les sous-étapes de l’électronique d’une autre façon, sur le modèle qui en
    porte les cartes (``construire(…, plaques=PLAQUES[facon])``). Toute la
    notice est posée : une pièce oubliée est refusée, comme à la main."""
    return [x for x in poser(modele, ETAPES_PAR_FACON[facon], modules) if x.titre == ELECTRONIQUE]


# --- Notice ------------------------------------------------------------------


def _nombre(x: float) -> float | int:
    x = round(x, 3)
    return int(x) if float(x).is_integer() else x


def _regle(designation: str) -> RegleQuincaillerie:
    for regle in REGLES_QUINCAILLERIE:
        if regle.designation == designation:
            return regle
    raise KeyError(f"aucune règle de quincaillerie {designation!r} (porte/chiffrage.py)")


def _articles(chiffrage: Chiffrage) -> dict[str, str]:
    return {l.reference: l.article.article for l in chiffrage.lignes if l.article is not None}


def _pieces(posee: Posee, chiffrage: Chiffrage) -> list[dict]:
    """Les pièces que pose l’étape, identiques réunies, avec leurs références
    dans la liste d’achat (ou la pièce avec laquelle elles sont vendues)."""
    sortie: dict[tuple[str, str], dict] = {}
    for p in posee.nouvelles:
        cle = (p.designation, p.section)
        if cle in sortie:
            sortie[cle]["quantite"] += 1
            continue
        entree = {"designation": p.designation, "section": p.section, "quantite": 1}
        if p.designation in FOURNIES_AVEC:
            entree["fournie_avec"] = FOURNIES_AVEC[p.designation]
        elif p.designation in DECOUPEES_DANS:
            entree["references"] = [DECOUPEES_DANS[p.designation]]
        else:
            entree["references"] = list(dict.fromkeys(
                l.reference for l in chiffrage.lignes
                if l.categorie == PIECES and l.designation == p.designation
                and l.section == p.section and l.reference))
        sortie[cle] = entree
    return list(sortie.values())


def _reprend(numero: int, posees: list[Posee]) -> list[int]:
    """Les étapes dont l’étape apporte les pièces (un ensemble monté à part)."""
    noms = {p.nom for x in posees if x.numero == numero for p in x.reunies}
    return sorted({x.numero for x in posees if x.numero < numero
                   and any(p.nom in noms for p in x.nouvelles)})


def _quincaillerie(posee: Posee, modele: Modele, articles: dict[str, str]) -> list[dict]:
    sortie = []
    for designation, part in posee.sous_etape.quincaillerie:
        regle = _regle(designation)
        besoin = Fraction(regle.compte(modele.pieces)).limit_denominator(1000) * part
        if regle.mesure == "u":
            if besoin.denominator != 1:
                raise ValueError(f"étape {posee.numero}.{posee.sous} : {designation!r} × {part} = {besoin}, "
                                 "pas un nombre entier de pièces")
            quantite = int(besoin)
        else:
            quantite = _nombre(float(besoin))
        sortie.append({"designation": designation, "reference": regle.reference,
                       "article": articles.get(regle.reference, ""),
                       "quantite": quantite, "mesure": regle.mesure})
    return sortie


def _dimensions(piece: Piece, mesure: str) -> list[int]:
    b = piece.locale.BoundBox
    if mesure == "m":
        return [piece.longueur_mm]
    if piece.designation in PLIEES:
        return [round(b.XLength), round(b.ZLength) + round(b.YLength)]
    return sorted((round(b.XLength), round(b.YLength), round(b.ZLength)), reverse=True)[:2]


def _debit(modele: Modele, chiffrage: Chiffrage) -> list[dict]:
    """Ce qu’il faut couper avant de monter : profilés et tôles, puis les
    équerres coupées dans la cornière."""
    sortie = []
    for l in chiffrage.lignes:
        if l.categorie != PIECES or l.mesure not in ("m", "m²"):
            continue
        piece = next(p for p in modele.pieces if p.designation == l.designation
                     and p.section == l.section and p.longueur_mm == l.longueur_mm)
        sortie.append({"designation": l.designation, "section": l.section,
                       "materiau": l.materiau, "quantite": l.quantite,
                       "longueur_mm": l.longueur_mm,
                       "dimensions_mm": _dimensions(piece, l.mesure),
                       "reference": l.reference})
    equerres = [r for r in REGLES_QUINCAILLERIE if r.designation.startswith("Équerres")]
    nombre = round(sum(r.compte(modele.pieces) for r in equerres) / EQUERRE_M)
    if nombre:
        section = "Cornière 30×30×3"
        sortie.append({"designation": "Équerre", "section": section,
                       "materiau": next(l.materiau for l in chiffrage.lignes
                                        if l.reference == equerres[0].reference and l.materiau),
                       "quantite": nombre, "longueur_mm": round(EQUERRE_M * 1000),
                       "dimensions_mm": [round(EQUERRE_M * 1000)],
                       "reference": equerres[0].reference})
    return sortie


def _pliages(modele: Modele) -> list[dict]:
    sortie = []
    for designation in PLIEES:
        piece = next(p for p in modele.pieces if p.designation == designation)
        b = piece.locale.BoundBox
        sortie.append({"piece": designation, "section": piece.section,
                       "longueur_mm": round(b.XLength),
                       "ailes_mm": [round(b.ZLength), round(b.YLength)], "angle_deg": 90})
    return sortie


def _reglages(modele: Modele, modules: dict) -> dict:
    capteur = modele.piece("Capteur reed fermée 1").forme.BoundBox
    aimant = modele.piece("Aimant 1").forme.BoundBox
    interrupteurs = sum(1 for b in modules["broches_esp32"] if (b["signal"] or "").startswith("ADRESSE_"))
    return {
        "engrenement": {"module": int(MODULE), "dents_pignon": DENTS_PIGNON,
                        "marge_mm": MARGE_ENGRENEMENT},
        "debrayage_mm": DEBATTEMENT_DEBRAYAGE,
        "capteurs": {"portee_mm": PORTEE_REED, "ecart_mm": _nombre(aimant.YMin - capteur.YMax)},
        "adresse_modbus": {"interrupteurs": interrupteurs, "premiere": 1,
                           "derniere": 2 ** interrupteurs},
    }


def _pas(modele: Modele, regle: str) -> tuple[int, float]:
    """(nombre, pas en mm) de la rangée régulière de ces fixations le long de la
    porte : celle que cotent les images. Une rangée dont une vis s’écarte d’un
    obstacle ne compte pas."""
    rangees: dict[tuple, list[float]] = {}
    for e in emplacements(modele)[regle]:
        rangees.setdefault((e.sens, e.sur), []).append(e.point[0])
    for xs in rangees.values():
        xs.sort()
        pas = [b - a for a, b in zip(xs, xs[1:])]
        if len(xs) > 2 and max(pas) - min(pas) < 0.15:
            return len(xs), pas[0]
    raise ValueError(f"aucune rangée régulière : {regle!r}")


@dataclass(frozen=True)
class AutreFacon:
    """La même porte, avec les cartes d’une autre façon que la main."""
    modele: Modele
    chiffrage: Chiffrage
    posees: list[Posee]  # celles de poser_facon


def notice(prereglage: str, modele: Modele, chiffrage: Chiffrage, modules: dict | None = None,
           posees: list[Posee] | None = None, autres: dict[str, AutreFacon] | None = None) -> dict:
    """La notice d’un préréglage, porte fermée : avant le montage, les étapes
    et leurs sous-étapes (une image chacune, nommée par nom_image) et les
    réglages du premier essai. ``autres`` (façon → porte) : l’étape de
    l’électronique porte en plus leurs sous-étapes (``sous_etapes_nue``,
    ``sous_etapes_commandee``)."""
    modules = _modules(modules)
    posees = poser(modele, modules=modules) if posees is None else posees
    articles = _articles(chiffrage)
    p = modele.parametres
    trous = modele.trous_fixation
    o = ouverture(modele)
    fixation = next(x.numero for x in posees if x.etape.au_mur)
    cotes = {"largeur": o.largeur, "hauteur": o.hauteur, "retrait": o.retrait_montant,
             "fixation": fixation, "avant_fixation": fixation - 1,
             "boucle": BOUCLE, "pas_attaches": PAS_ATTACHES,
             "reglages": next(x.numero for x in posees if x.titre == REGLAGES),
             "reserve": next(f"{x.numero}.{x.sous}" for x in posees if x.sous_etape.liaisons == ("réserve",))}
    cotes["leve_ds3231"] = mm(LEVE_DS3231)
    for cle, regle in (("patins", VIS_PATINS), ("couvre_joint", RIVETS_COUVRE_JOINT), ("capot", VIS_CAPOT)):
        cotes[f"vis_{cle}"], pas = _pas(modele, regle)
        cotes[f"pas_{cle}"] = mm(pas)
    for cle, numero in (("trou_3v3", "J1-1"), ("trou_5v", "J1-21"), ("trou_0v", "J1-22")):
        cotes[cle] = CARTE_PRINCIPALE.points("U1", numero)[0].trou
    r = _reglages(modele, modules)
    cotes.update(module=r["engrenement"]["module"], dents_pignon=r["engrenement"]["dents_pignon"],
                 marge_engrenement=r["engrenement"]["marge_mm"], debrayage=mm(r["debrayage_mm"]),
                 indice=modele.boite.indice, etancheites=etancheites(modele),
                 ecart_capteurs=mm(r["capteurs"]["ecart_mm"]),
                 portee_capteurs=mm(r["capteurs"]["portee_mm"]),
                 interrupteurs=r["adresse_modbus"]["interrupteurs"],
                 premiere_adresse=r["adresse_modbus"]["premiere"],
                 derniere_adresse=r["adresse_modbus"]["derniere"])
    numeros = list(dict.fromkeys(x.numero for x in posees))

    def sous_etape(x: Posee, modele: Modele, chiffrage: Chiffrage, facon: str) -> dict:
        return {
            "numero": x.sous,
            "image": nom_image(prereglage, x.numero, x.sous, facon),
            "consignes": [c.format(**cotes) for c in x.sous_etape.consignes],
            "pieces": _pieces(x, chiffrage),
            "quincaillerie": _quincaillerie(x, modele, articles),
            "cotes": [c.ligne for c in x.cotes],
            "poses": [p.ligne for p in x.poses],
            "liaisons": [l.texte for l in x.liaisons],
        }

    def variante(titre: str) -> dict:
        if titre != ELECTRONIQUE:
            return {}
        return {f"sous_etapes_{facon}": [sous_etape(x, a.modele, a.chiffrage, facon) for x in a.posees]
                for facon, a in (autres or {}).items()}

    return {
        "format": FORMAT,
        "prereglage": prereglage,
        "passage_mm": {"largeur": p.largeur, "hauteur": p.hauteur},
        "cote_rangement": p.cote_rangement,
        "avant_le_montage": {
            "ouverture": {
                "image": nom_image_mur(prereglage),
                "largeur_mm": o.largeur, "hauteur_mm": o.hauteur,
                "mur_plein_mm": {"gauche": o.gauche, "droite": o.droite,
                                 "dessous": o.dessous, "dessus": o.dessus},
                "retrait_montant_mm": o.retrait_montant,
                "trous_fixation": [{"x_mm": _nombre(x), "z_mm": _nombre(z)} for x, z in o.trous],
            },
            "debit": _debit(modele, chiffrage),
            "trous_fixation": {"nombre": len(trous), "diametre_mm": _nombre(trous[0].diametre_mm)},
            "percages_boitier": [{"nom": x.nom, "face": x.face, "diametre_mm": _nombre(x.diametre_mm),
                                  "course_mm": _nombre(x.course_mm), "etancheite": x.etancheite}
                                 for x in modele.percages_boitier],
            "pliages": _pliages(modele),
        },
        "etapes": [{
            "numero": numero,
            "titre": next(x.titre for x in posees if x.numero == numero),
            "reprend": _reprend(numero, posees),
            "sous_etapes": [sous_etape(x, modele, chiffrage, A_LA_MAIN) for x in posees if x.numero == numero],
            **variante(next(x.titre for x in posees if x.numero == numero)),
        } for numero in numeros],
        "reglages": r,
    }


def json_notice(contenu: dict) -> str:
    return json.dumps(contenu, ensure_ascii=False, indent=2) + "\n"
