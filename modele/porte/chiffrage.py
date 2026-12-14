"""La liste d’achat chiffrée d’une porte : pièces, quincaillerie et outillage,
au prix de la table tenue à la main (porte/prix.py, modele/prix.csv). Adaptée
du chiffrage d’alektor (plans/alektor/chiffrage.py). Tout s’achète : rien
n’est à imprimer en 3D.

**Pièces** :

- Les pièces identiques du modèle (même groupe, désignation, section, matériau
  et longueur) font une ligne.
- REGLES relie une pièce à ses références : chaque règle dont la désignation
  et la section correspondent donne une ligne ; une pièce peut donc réunir
  plusieurs articles (la LED et son support).
- Le besoin se mesure à la pièce (u), au mètre (m, longueur de découpe) ou à
  la surface (m², tôle : la moitié de l’aire de la forme, faces avant et
  arrière). On achète CHUTES de plus au mètre et à la surface : au centime
  si l’article se vend à la mesure (unité d’achat « m » ou « m² »), en
  unités entières sinon (« barre de 1 m »). Des pièces qui tiennent dans
  une barre s’achètent en barres entières, sans chutes en plus : autant de
  barres qu’il en faut pour les y loger ; deux lignes de la même barre se la
  partagent (la seconde en achète 0).
- FOURNIES_AVEC : une pièce vendue avec une autre (le couvercle de la boîte)
  n’a pas de ligne.
- DECOUPEES_DANS : une pièce coupée dans un article de quincaillerie (les
  équerres, dans la cornière que comptent leurs règles) n’a pas de ligne de
  pièce : l’article s’achète par sa règle de quincaillerie.

**Quincaillerie** (REGLES_QUINCAILLERIE) : vis, écrous, rivets, rondelles,
chevilles, colle et mastic de chaque assemblage, comptés depuis les pièces du
modèle (un trou, une vis : les tire-fonds de la fixation au mur sont les trous
des montants). Ce sont des quantités selon les règles de l’art, écrites ici,
pas une note de calcul. Une ligne par référence : les besoins de tous les
assemblages s’additionnent avant d’arrondir à la boîte ou à la cartouche.

**Outillage** (REGLES_OUTILS) : ce qu’il faut pour fabriquer et poser la porte,
compté une fois, au premier assemblage du modèle qui le demande. Il est chiffré
à part et **n’entre pas dans le total** d’une porte.

Une ligne qu’aucune règle ne relie, ou dont la référence manque à la table,
reste dans la liste **sans prix** : elle n’est jamais comptée à zéro, et le
total se dit partiel. Une ligne dont l’article n’a pas de lien vers un vendeur
est comptée à son prix et signalée **sans lien**. Le total est daté du relevé
le plus ancien parmi les prix qu’il utilise.
"""

from __future__ import annotations

import csv
import datetime
import io
import math
import re
from dataclasses import dataclass, replace
from typing import Callable, Iterable

from porte import commande
from porte.piece import Piece
from porte.prix import Article

CHUTES = 0.10  # achat en plus, au mètre et à la surface, pour les chutes

PIECES = "Pièces"
QUINCAILLERIE = "Quincaillerie"
OUTILLAGE = "Outillage"
CATEGORIES = (PIECES, QUINCAILLERIE, OUTILLAGE)
ACHATS = (PIECES, QUINCAILLERIE)  # ce que compte le total d’une porte


@dataclass(frozen=True)
class Regle:
    """Relie une pièce à une référence de la table de prix : désignation
    exacte et, si elle est donnée, section entière (expression régulière)."""

    reference: str
    mesure: str  # u, m ou m²
    designation: str
    section: str | None = None

    def correspond(self, piece: Piece) -> bool:
        return (piece.designation == self.designation
                and (self.section is None or re.fullmatch(self.section, piece.section) is not None))


R = Regle

REGLES: list[Regle] = [
    # Cadre et guidage : profilés au mètre
    R("ALU-TR-40x80x2", "m", "Montant", r"Tube 40×80×2.*"),
    R("ALU-U-40x40x3", "m", "U du haut", r"U 40×40×3"),
    R("PEHD-PLAQUE-15", "m", "Patin PEHD"),
    R("ALU-CORNIERE-30x30x3", "m", "Cornière de la fente basse", r"Cornière 30×30×3"),
    R("ALU-PLAT-30x3", "m", "Couvre-joint", r"Plat 30×3"),
    # Tôles à la surface
    R("ALU-TOLE-4", "m²", "Vantail", r"Tôle aluminium 4 mm.*"),
    R("ALU-TOLE-3", "m²", "Vantail", r"Tôle aluminium 3 mm.*"),
    R("ALU-TOLE-1,5", "m²", "Capot", r"Tôle aluminium 1,5 mm.*"),
    R("ALU-TOLE-1,5", "m²", "Cloison arrière", r"Tôle aluminium 1,5 mm.*"),
    R("ALU-TOLE-3", "m²", "Platine moteur", r".*tôle 3 mm"),
    R("ALU-TOLE-3", "m²", "Support du boîtier", r".*tôle 3 mm"),
    R("ALU-TOLE-3", "m²", "Berceau du moteur", r".*tôle 3 mm"),
    # Vantail
    R("CREMAILLERE-M1-POM", "m", "Crémaillère", r"Crémaillère module 1, 10×10.*"),
    R("EPDM-BOUDIN-12", "m", "Boudin EPDM", r"Boudin Ø 12"),
    # Boîtier
    R("GEWISS-GW44208", "u", "Boîte étanche", r"Gewiss GW 44 208,.*"),
    R("JOINT-LEVRE-8x22x7", "u", "Joint à lèvre", r"Joint à lèvre 8×22×7"),
    R("MOUSSE-EPDM-30x3", "m", "Mousse du joint", r"Mousse EPDM adhésive 30×3,.*"),
    # Le débrayage : des tôles à découper, un rond, et quatre articles.
    R("PRESSE-ETOUPE-M16", "u", "Presse-étoupe du levier", r"Presse-étoupe M16.*"),
    R("ALU-TOLE-1,5", "m²", "Patte du ressort", r".*tôle aluminium 1,5 mm"),
    R("INOX-ROND-8", "m", "Axe du levier", r"Rond Ø 8"),
    R("BAGUE-ARRET-8", "u", "Bague d’arrêt", r"Bague d’arrêt 8×16×8.*"),
    R("ALU-TOLE-3", "m²", "Manivelle", r"Tôle 3 mm.*"),
    R("ALU-TOLE-3", "m²", "Levier de débrayage", r"Tôle 3 mm.*"),
    R("MOYEU-8", "u", "Moyeu", r"Moyeu Pololu 2693.*"),
    R("RESSORT-LEVIER", "u", "Ressort du levier", r"Ressort de traction Ø 9, fil 0,8,.*"),
    R("BOUTON-ETANCHE-16", "u", "Bouton local"),
    R("LED-RGB-8", "u", "LED tricolore"),
    R("SUPPORT-LED-8", "u", "LED tricolore"),
    R("PRESSE-ETOUPE-M16", "u", "Presse-étoupe", r"Presse-étoupe M16.*"),
    # Motorisation
    R("JGY-370-10", "u", "Moteur", r"Motoréducteur JGY-370 12 V.*10 tr/min.*"),
    R("ACCOUPLEMENT-6x8", "u", "Accouplement", r"Accouplement rigide 6 → 8 mm, Ø 14×25"),
    R("INOX-ROND-8", "m", "Arbre", r"Rond Ø 8.*"),
    R("PIGNON-M1-Z20", "u", "Pignon", r"Pignon module 1, 20 dents"),
    # Électronique : les deux cartes, les fils, chaque module et composant. Les
    # cartes sont à pastilles, des circuits nus à souder (porte/nue.py), ou
    # commandées toutes faites (porte/commandee.py) : ce que ces dernières
    # portent déjà n’est plus une pièce du modèle, donc plus une ligne.
    R("CARTE-PASTILLES-80x120", "u", "Carte principale", r"Plaque à pastilles.*"),
    R(commande.CIRCUIT_PRINCIPALE, "u", "Carte principale", r"Circuit imprimé.*commandé tout fait"),
    R(commande.CIRCUIT_NU_PRINCIPALE, "u", "Carte principale", r"Circuit imprimé.*nu, à souder"),
    R("FILS-CABLAGE", "u", "Carte principale"),
    R("FIL-0,5", "u", "Carte principale"),
    R("CARTE-PASTILLES-9x5", "u", "Carte de la réserve", r"Plaque à pastilles.*"),
    R(commande.CIRCUIT_RESERVE, "u", "Carte de la réserve", r"Circuit imprimé.*commandé tout fait"),
    R(commande.CIRCUIT_NU_RESERVE, "u", "Carte de la réserve", r"Circuit imprimé.*nu, à souder"),
    R("ESP32-S3-DEVKITC-1", "u", "Module ESP32-S3"),
    R("SUPPORT-1x24", "u", "Support de l’ESP32"),
    R("DRV8871", "u", "Module DRV8871"),
    R("INA219", "u", "Module INA219"),
    R("RS485-3V3", "u", "Module RS-485"),
    R("DS3231", "u", "Module DS3231"),
    R("PILE-CR1220", "u", "Module DS3231"),
    R("PILE-CR1220", "u", "Pile CR1220"),
    R("ABAISSEUR-5V", "u", "Abaisseur 5 V"),
    R("MOSFET-P", "u", "Transistor de coupure"),
    R("ADAPTATEUR-SOT23", "u", "Transistor de coupure"),
    R("BORNIER-2", "u", "Bornier"),
    R("SUPERCONDENSATEUR", "u", "Supercondensateur"),
    R("CHARGEUR-ZK4KX", "u", "Chargeur"),
    R("RESISTANCE-330", "u", "Résistance", r".*, 330 Ω"),
    R("RESISTANCE-10K", "u", "Résistance", r".*, 10 kΩ"),
    R("RESISTANCE-33K", "u", "Résistance", r".*, 33 kΩ"),
    R("RESISTANCE-100K", "u", "Résistance", r".*, 100 kΩ"),
    R("RESISTANCE-220K", "u", "Résistance", r".*, 220 kΩ"),
    R("CONDENSATEUR-100N", "u", "Condensateur 100 nF"),
    R("CONDENSATEUR-100U", "u", "Condensateur 100 µF"),
    R("FUSIBLE-PTC", "u", "Fusible réarmable"),
    R("DIODE-1N5822", "u", "Diode Schottky"),
    R("DIODE-1N4007", "u", "Diode anti-retour"),
    R("DIP-4", "u", "Micro-interrupteurs"),
    R("MICRO-RUPTEUR", "u", "Contact débrayée"),
    # Capteurs
    R("ALU-TOLE-1,5", "m²", "Patte du capteur", r".*tôle aluminium 1,5 mm.*"),
    R("REED-ETANCHE", "u", "Capteur reed", r"Littelfuse 59140-010,.*"),
    R("AIMANT-REED", "u", "Aimant", r"Littelfuse 57140-000,.*"),
]

# Pièce dessinée → pièce avec laquelle elle est vendue (pas de ligne).
FOURNIES_AVEC: dict[str, str] = {"Couvercle": "Boîte étanche"}

# Pièce dessinée → référence de la quincaillerie où elle est coupée (pas de
# ligne de pièce : les règles « Équerres… » comptent la cornière).
DECOUPEES_DANS: dict[str, str] = {"Équerre": "ALU-CORNIERE-30x30x3"}


@dataclass(frozen=True)
class Ligne:
    categorie: str  # Pièces, Quincaillerie ou Outillage
    groupe: str  # l’assemblage ; plusieurs, séparés par « , », en quincaillerie
    designation: str  # la pièce, ou à quoi sert la quincaillerie ou l’outil
    section: str
    materiau: str
    longueur_mm: int | None
    quantite: int  # pièces identiques, ou besoin compté (arrondi à l’unité)
    mesure: str  # u, m ou m² ; vide si aucune règle ne relie la pièce
    besoin: float | None  # dans la mesure, avant chutes
    reference: str
    article: Article | None  # None : sans prix
    quantite_achat: float | None  # en unités d’achat

    @property
    def montant(self) -> float | None:
        if self.article is None or self.quantite_achat is None:
            return None
        return round(self.quantite_achat * self.article.prix_unitaire, 2)


@dataclass(frozen=True)
class Chiffrage:
    lignes: tuple[Ligne, ...]

    @property
    def sans_prix(self) -> list[Ligne]:
        return [l for l in self.lignes if l.montant is None]

    @property
    def sans_lien(self) -> list[Ligne]:
        """Les lignes chiffrées dont l’article n’a pas de lien vers un vendeur."""
        return [l for l in self.lignes if l.article is not None and not l.article.lien]

    def _achats(self) -> list[Ligne]:
        return [l for l in self.lignes if l.categorie in ACHATS]

    @property
    def sous_totaux(self) -> dict[str, float]:
        return {c: round(sum(l.montant for l in self.lignes
                             if l.categorie == c and l.montant is not None), 2)
                for c in CATEGORIES}

    @property
    def total(self) -> float:
        """Le prix d’une porte : pièces et quincaillerie qui ont un prix
        (partiel s’il y a des lignes sans prix), sans l’outillage."""
        return round(sum(self.sous_totaux[c] for c in ACHATS), 2)

    @property
    def date_releve(self) -> datetime.date | None:
        """Le relevé le plus ancien parmi les prix que compte le total."""
        dates = [l.article.date_releve for l in self._achats() if l.article is not None]
        return min(dates) if dates else None


def _surface_m2(piece: Piece) -> float:
    """Une tôle : la moitié de l’aire de sa forme (faces avant et arrière ; les
    chants, minces, sont négligés)."""
    return piece.locale.Area / 2 / 1e6


def _besoin(regle: Regle, piece: Piece, quantite: int) -> float:
    if regle.mesure == "u":
        return quantite
    if regle.mesure == "m":
        return piece.longueur_mm * quantite / 1000
    return round(_surface_m2(piece), 4) * quantite


def _achat(article: Article | None, besoin: float) -> float | None:
    if article is None:
        return None
    if article.mesure == "u":
        return math.ceil(round(besoin / article.conditionnement, 6))
    avec_chutes = besoin * (1 + CHUTES)
    if article.unite_achat != article.mesure:  # barre, rouleau : à l’unité
        return math.ceil(round(avec_chutes / article.conditionnement, 6))
    return math.ceil(round(avec_chutes * 100, 6)) / 100  # au mètre : au centime


def _achat_pieces(article: Article | None, besoin: float, longueur_mm: int,
                  quantite: int) -> float | None:
    """Des pièces découpées dans des barres (crémaillère, rond) : autant de
    barres qu’il faut pour y loger les pièces entières, sans chutes en plus ;
    sinon, l’achat ordinaire."""
    if (article is not None and article.mesure == "m" and article.unite_achat != "m"
            and 0 < longueur_mm <= article.conditionnement * 1000):
        par_barre = math.floor(article.conditionnement * 1000 / longueur_mm)
        return math.ceil(quantite / par_barre)
    return _achat(article, besoin)


def _pieces(pieces: list[Piece], prix: dict[str, Article], regles: list[Regle],
            fournies_avec: dict[str, str]) -> list[Ligne]:
    groupes: dict[tuple, list[Piece]] = {}
    for p in pieces:
        if p.designation not in fournies_avec and p.designation not in DECOUPEES_DANS:
            cle = (p.groupe, p.designation, p.section, p.materiau, p.longueur_mm)
            groupes.setdefault(cle, []).append(p)
    lignes = []
    for (groupe, designation, section, materiau, longueur), identiques in groupes.items():
        quantite, modele = len(identiques), identiques[0]
        trouvees = [r for r in regles if r.correspond(modele)]
        if not trouvees:
            lignes.append(Ligne(PIECES, groupe, designation, section, materiau, longueur,
                                quantite, "", None, "", None, None))
        for regle in trouvees:
            article = _article(prix, regle.reference, regle.mesure)
            besoin = _besoin(regle, modele, quantite)
            lignes.append(Ligne(PIECES, groupe, designation, section, materiau, longueur,
                                quantite, regle.mesure, besoin, regle.reference,
                                article, _achat_pieces(article, besoin, longueur, quantite)))
    return _barres_partagees(lignes)


def _barres_partagees(lignes: list[Ligne]) -> list[Ligne]:
    """Deux lignes coupées dans la même référence de barre (l’axe du levier et
    l’arbre, dans un rond de 1 m) : la seconde prend d’abord dans les chutes de
    la première, et n’achète que les barres qui manquent."""
    chutes: dict[str, list[float]] = {}  # ce qui reste de chaque barre achetée (mm)
    sortie = []
    for l in lignes:
        a = l.article
        if a is None or a.mesure != "m" or a.unite_achat == "m" or not (
                0 < l.longueur_mm <= a.conditionnement * 1000):
            sortie.append(l)
            continue
        restes, achetees = chutes.setdefault(l.reference, []), 0
        for _ in range(l.quantite):
            i = next((i for i, reste in enumerate(restes) if reste >= l.longueur_mm), None)
            if i is None:
                restes.append(a.conditionnement * 1000)
                i, achetees = len(restes) - 1, achetees + 1
            restes[i] -= l.longueur_mm
        sortie.append(replace(l, quantite_achat=achetees))
    return sortie


def _article(prix: dict[str, Article], reference: str, mesure: str) -> Article | None:
    article = prix.get(reference)
    if article is not None and article.mesure != mesure:
        raise ValueError(f"{reference} : la table mesure en "
                         f"{article.mesure}, le chiffrage en {mesure}")
    return article


# --- Quincaillerie -----------------------------------------------------------

Compte = Callable[[list[Piece]], float]


def _n(*designations: str) -> Compte:
    """Le nombre de pièces de ces désignations."""
    return lambda pieces: sum(1 for p in pieces if p.designation in designations)


def _fois(k: float, compte: Compte) -> Compte:
    return lambda pieces: k * compte(pieces)


def _somme(*comptes: Compte) -> Compte:
    return lambda pieces: sum(c(pieces) for c in comptes)


def _par(pas_mm: float, *designations: str, plus: int = 0) -> Compte:
    """Une fixation tous les pas_mm le long de chaque pièce, plus « plus »."""
    return lambda pieces: sum(math.ceil(p.longueur_mm / pas_mm) + plus
                              for p in pieces if p.designation in designations)


def _metres(*designations: str) -> Compte:
    """La longueur cumulée de ces pièces (m) : un cordon de colle."""
    return lambda pieces: sum(p.longueur_mm for p in pieces if p.designation in designations) / 1000


def _trous_fixation(pieces: list[Piece]) -> int:
    """Les trous de fixation des montants, lus dans leur section
    (« Tube 40×80×2, 3 trous Ø 7 ») : un tire-fond par trou."""
    return sum(int(m.group(1)) for p in pieces if p.designation == "Montant"
               for m in [re.search(r"(\d+) trous", p.section)] if m)


@dataclass(frozen=True)
class RegleQuincaillerie:
    groupe: str  # l’assemblage
    designation: str  # à quoi elle sert
    reference: str
    mesure: str  # u ou m (cordon de colle)
    compte: Compte


Q = RegleQuincaillerie
SUR_ENTRETOISES = ("Carte principale", "Carte de la réserve", "Chargeur")
GUIDES = ("U du haut", "Cornière de la fente basse")
EQUERRE_M = 0.03  # une équerre : 30 mm coupés dans la cornière 30×30×3
CORDON_VIS_M = 0.05  # mastic d’étanchéité autour d’une vis
RALLONGE_M = 1.0  # la rallonge des capteurs : son chemin (porte/cable.py) et le câblage dans la boîte
POINTS_RALLONGE, POINT_MASTIC_M = 3, 0.02  # points de mastic qui la tiennent sous le capot

REGLES_QUINCAILLERIE: list[RegleQuincaillerie] = [
    # Fixation au mur : un trou, une vis
    Q("Cadre", "Fixation au mur : un tire-fond par trou des montants",
      "TIRE-FOND-INOX-6x120", "u", _trous_fixation),
    Q("Cadre", "Fixation au mur : une rondelle par tire-fond",
      "RONDELLE-INOX-M6", "u", _trous_fixation),
    Q("Cadre", "Fixation au mur : une cheville par tire-fond (mur en maçonnerie)",
      "CHEVILLE-NYLON-10", "u", _trous_fixation),
    # Le U et les cornières tiennent aux montants par des équerres découpées
    # dans la cornière 30×30×3 (30 mm chacune), rivetées.
    Q("Guidage", "Équerres du U et des cornières sur les montants (30 mm de cornière à chaque bout)",
      "ALU-CORNIERE-30x30x3", "m", _fois(2 * EQUERRE_M, _n(*GUIDES))),
    Q("Guidage", "Rivets des équerres du U et des cornières (4 par équerre)",
      "RIVET-ALU-4,8x10", "u", _fois(2 * 4, _n(*GUIDES))),
    Q("Guidage", "Rivets du couvre-joint sur le U",
      "RIVET-ALU-4,8x10", "u", _par(200, "Couvre-joint", plus=1)),
    Q("Guidage", "Patins PEHD vissés à travers les ailes du U",
      "VIS-TOLE-3,5x13", "u", _par(200, "Patin PEHD", plus=1)),
    Q("Vantail", "Crémaillère collée sur le chant haut du vantail",
      "COLLE-EPOXY", "m", _metres("Crémaillère")),
    Q("Vantail", "Boudin EPDM collé sur le bord de fermeture",
      "MASTIC-COLLE-MS", "m", _metres("Boudin EPDM")),
    Q("Capot", "Vis du capot sur le couvre-joint et sur le montant (2)",
      "VIS-AUTOPERCEUSE-4,2x13", "u", _somme(_par(150, "Capot", plus=1), _fois(2, _n("Capot")))),
    Q("Capot", "Équerres de la cloison arrière, en haut et en bas (30 mm de cornière chacune)",
      "ALU-CORNIERE-30x30x3", "m", _fois(2 * EQUERRE_M, _n("Cloison arrière"))),
    Q("Capot", "Rivets des équerres de la cloison arrière (4 par équerre)",
      "RIVET-ALU-4,8x10", "u", _fois(2 * 4, _n("Cloison arrière"))),
    Q("Boîtier", "Support du boîtier riveté sur le U (4 rivets)",
      "RIVET-ALU-4,8x10", "u", _fois(4, _n("Support du boîtier"))),
    Q("Boîtier", "Boîte vissée sur le support par les trous du fond (4 vis M4)",
      "VIS-INOX-M4x16", "u", _fois(4, _n("Support du boîtier"))),
    Q("Boîtier", "Écrous des vis du support (4)",
      "ECROU-FREIN-M4", "u", _fois(4, _n("Support du boîtier"))),
    Q("Boîtier", "Rondelles des vis du support (2 par vis)",
      "RONDELLE-INOX-M4", "u", _fois(8, _n("Support du boîtier"))),
    Q("Boîtier", "Étanchéité des vis du support dans le fond de la boîte",
      "MASTIC-COLLE-MS", "m", _fois(4 * CORDON_VIS_M, _n("Support du boîtier"))),
    Q("Motorisation", "Cales de la platine, une par plot (4 entretoises)",
      "ENTRETOISE-M3-10", "u", _fois(4, _n("Platine moteur"))),
    Q("Motorisation", "Platine vissée dans les plots de la boîte (4 vis M3)",
      "VIS-INOX-M3x20", "u", _fois(4, _n("Platine moteur"))),
    Q("Boîtier", "Moyeux vissés sur la manivelle et sur le levier (3 vis M3 chacun)",
      "VIS-INOX-M3x6", "u", _fois(3, _n("Moyeu"))),
    Q("Boîtier", "Téton de la manivelle (une vis M4)",
      "VIS-INOX-M4x16", "u", _n("Manivelle")),
    Q("Boîtier", "Écrou du téton",
      "ECROU-FREIN-M4", "u", _n("Manivelle")),
    Q("Motorisation", "Pivot et guidage du berceau sur la platine (2 vis M4)",
      "VIS-INOX-M4x16", "u", _fois(2, _n("Berceau du moteur"))),
    Q("Motorisation", "Rondelles du pivot et du guidage (2)",
      "RONDELLE-INOX-M4", "u", _fois(2, _n("Berceau du moteur"))),
    Q("Motorisation", "Écrous du pivot et du guidage (2)",
      "ECROU-FREIN-M4", "u", _fois(2, _n("Berceau du moteur"))),
    Q("Motorisation", "Moteur vissé sur le berceau (4 vis M3)",
      "VIS-INOX-M3x10", "u", _fois(4, _n("Moteur"))),
    Q("Électronique", "Entretoises des deux cartes et du chargeur sur la platine (4 chacun)",
      "ENTRETOISE-M3-10", "u", _fois(4, _n(*SUR_ENTRETOISES))),
    Q("Électronique", "Vis des entretoises (2 par entretoise)",
      "VIS-INOX-M3x6", "u", _fois(8, _n(*SUR_ENTRETOISES))),
    Q("Électronique", "Contact « débrayée » vissé sur la platine (2 vis M3)",
      "VIS-INOX-M3x20", "u", _fois(2, _n("Contact débrayée"))),
    Q("Électronique", "Rondelles entre le contact « débrayée » et la platine (2)",
      "RONDELLE-INOX-M3", "u", _fois(2, _n("Contact débrayée"))),
    Q("Électronique", "Écrous du contact « débrayée » (2)",
      "ECROU-FREIN-M3", "u", _fois(2, _n("Contact débrayée"))),
    Q("Capteurs", "Pattes des capteurs rivetées sur l’aile avant du U (2 rivets par patte)",
      "RIVET-ALU-4,8x10", "u", _fois(2, _n("Patte du capteur"))),
    Q("Capteurs", "Capteurs reed vissés sur leur patte (2 vis M3 par capteur)",
      "VIS-INOX-M3x10", "u", _fois(2, _n("Capteur reed"))),
    Q("Capteurs", "Rondelles des vis des capteurs (2 par capteur)",
      "RONDELLE-INOX-M3", "u", _fois(2, _n("Capteur reed"))),
    Q("Capteurs", "Écrous des vis des capteurs (2 par capteur)",
      "ECROU-FREIN-M3", "u", _fois(2, _n("Capteur reed"))),
    Q("Capteurs", "Rallonge des capteurs, des raccords à la carte (1 m)",
      "CABLE-4x0,22", "m", _fois(RALLONGE_M, _n("Boîte étanche"))),
    Q("Capteurs", "Raccords étanches des fils des capteurs sur la rallonge (2 par capteur)",
      "RACCORD-ETANCHE-0,25", "u", _fois(2, _n("Capteur reed"))),
    Q("Capteurs", "Rallonge collée sur la face avant du U (points de mastic)",
      "MASTIC-COLLE-MS", "m", _fois(POINTS_RALLONGE * POINT_MASTIC_M, _n("Boîte étanche"))),
    Q("Capteurs", "Aimant collé sur le vantail",
      "COLLE-EPOXY", "m", _metres("Aimant")),
]


def _quincaillerie(pieces: list[Piece], prix: dict[str, Article],
                   regles: Iterable[RegleQuincaillerie]) -> list[Ligne]:
    """Une ligne par référence : les besoins de tous les assemblages
    s’additionnent avant d’arrondir à l’unité d’achat."""
    par_reference: dict[str, list[tuple[RegleQuincaillerie, float]]] = {}
    for r in regles:
        besoin = r.compte(pieces)
        if besoin > 0:
            par_reference.setdefault(r.reference, []).append((r, besoin))
    lignes = []
    for reference, comptes in par_reference.items():
        mesure = comptes[0][0].mesure
        groupes = list(dict.fromkeys(r.groupe for r, _ in comptes))
        besoin = round(sum(b for _, b in comptes), 3)
        article = _article(prix, reference, mesure)
        lignes.append(Ligne(QUINCAILLERIE, ", ".join(groupes),
                            " ; ".join(r.designation for r, _ in comptes), "", "", None,
                            math.ceil(besoin), mesure, besoin, reference, article,
                            _achat(article, besoin)))
    return lignes


# --- Outillage ---------------------------------------------------------------

@dataclass(frozen=True)
class RegleOutil:
    groupe: str  # le premier assemblage qui le demande
    designation: str  # à quoi il sert
    reference: str


REGLES_OUTILS: list[RegleOutil] = [
    RegleOutil("Cadre", "Couper les profilés et le rond à longueur, découper la lumière du U", "SCIE-METAUX"),
    RegleOutil("Cadre", "Percer et visser", "PERCEUSE-VISSEUSE"),
    RegleOutil("Cadre", "Percer l’aluminium (rivets, vis)", "FORETS-HSS"),
    RegleOutil("Cadre", "Percer les trous des rivets (Ø 4,9)", "FORET-4,9"),
    RegleOutil("Cadre", "Percer le mur pour les chevilles", "FORET-BETON-10"),
    RegleOutil("Cadre", "Ébavurer les coupes et les trous", "LIME-EBAVUREUR"),
    RegleOutil("Cadre", "Mesurer", "METRE-RUBAN"),
    RegleOutil("Cadre", "Pointer les trous avant de percer", "POINTEAU"),
    RegleOutil("Cadre", "Poser le cadre de niveau", "NIVEAU"),
    RegleOutil("Guidage", "Poser les rivets aveugles", "PINCE-RIVETS"),
    RegleOutil("Vantail", "Poser le mastic-colle", "PISTOLET-MASTIC"),
    RegleOutil("Vantail", "Tenir la crémaillère pendant le collage", "SERRE-JOINTS"),
    RegleOutil("Boîtier", "Percer la boîte (presse-étoupes, levier, bouton, LED, arbre)", "FORET-ETAGE"),
    RegleOutil("Boîtier", "Graisser le joint à lèvre, l’axe du levier et le berceau", "GRAISSE-SILICONE"),
    RegleOutil("Boîtier", "Percer l’aile du cadre pour fixer la boîte (Ø 4,5)", "FORET-4,5"),
    RegleOutil("Boîtier", "Serrer vis et écrous", "CLES-MIXTES"),
    RegleOutil("Boîtier", "Serrer les vis à six pans creux M3 et M4", "CLES-SIX-PANS"),
    RegleOutil("Guidage", "Visser les patins, puis dans la boîte", "TOURNEVIS"),
    RegleOutil("Électronique", "Percer les trous d’angle des cartes (Ø 3,2)", "FORET-3,2"),
    RegleOutil("Électronique", "Souder les composants et les fils", "FER-A-SOUDER"),
    RegleOutil("Électronique", "Soudure", "ETAIN"),
    RegleOutil("Électronique", "Dénuder les fils", "PINCE-DENUDER"),
    RegleOutil("Électronique", "Vérifier le câblage", "MULTIMETRE"),
    RegleOutil("Capteurs", "Percer la patte pour les vis du capteur (Ø 3,5)", "FORET-3,5"),
    RegleOutil("Capteurs", "Rétracter et souder les raccords étanches", "DECAPEUR-THERMIQUE"),
]


def _outillage(pieces: list[Piece], prix: dict[str, Article],
               regles: Iterable[RegleOutil]) -> list[Ligne]:
    """Un outil une fois, au premier assemblage du modèle qui le demande."""
    presents = list(dict.fromkeys(p.groupe for p in pieces))
    lignes, vus = [], set()
    for groupe in presents:
        for r in regles:
            if r.groupe == groupe and r.reference not in vus:
                vus.add(r.reference)
                article = _article(prix, r.reference, "u")
                lignes.append(Ligne(OUTILLAGE, groupe, r.designation, "", "", None, 1, "u", 1,
                                    r.reference, article, _achat(article, 1)))
    return lignes


def chiffrer(pieces: Iterable[Piece], prix: dict[str, Article],
             regles: list[Regle] | None = None,
             fournies_avec: dict[str, str] | None = None,
             quincaillerie: list[RegleQuincaillerie] | None = None,
             outillage: list[RegleOutil] | None = None) -> Chiffrage:
    """La liste d’achat chiffrée : les pièces dans l’ordre du modèle, puis la
    quincaillerie, puis l’outillage."""
    pieces = list(pieces)
    return Chiffrage(tuple(
        _pieces(pieces, prix, REGLES if regles is None else regles,
                FOURNIES_AVEC if fournies_avec is None else fournies_avec)
        + _quincaillerie(pieces, prix,
                         REGLES_QUINCAILLERIE if quincaillerie is None else quincaillerie)
        + _outillage(pieces, prix, REGLES_OUTILS if outillage is None else outillage)
    ))


def chiffrer_circuits(pieces: Iterable[Piece], prix: dict[str, Article], devis: commande.Devis) -> Chiffrage:
    """La liste d’achat d’un modèle à circuits imprimés, nus ou tout faits
    (``pieces`` : celles d’une porte, ou de toutes celles du devis) : leur prix
    vient du devis, et s’y ajoutent la douane (sans prix au-delà du forfait) et
    le port."""
    articles = devis.articles()
    chiffrage = chiffrer(pieces, {**prix, **articles})

    def frais(designation: str, reference: str) -> Ligne:
        article = articles.get(reference)
        return Ligne(PIECES, "Électronique", designation, "", "", None, 1, "u", 1, reference, article,
                     None if article is None else 1)

    lignes = list(chiffrage.lignes)
    fin = max(i for i, l in enumerate(lignes) if l.categorie == PIECES) + 1
    lignes[fin:fin] = [frais("Douane et frais de traitement des cartes", commande.DOUANE),
                       frais(commande.PORT, commande.REFERENCE_PORT)]
    return Chiffrage(tuple(lignes))


# --- CSV -------------------------------------------------------------------

COLONNES = [
    "categorie", "groupe", "designation", "section", "materiau", "longueur_mm", "quantite",
    "mesure", "besoin", "reference", "article", "quantite_achat", "unite_achat",
    "prix_unitaire_eur", "montant_eur", "date_releve", "type_fournisseur", "lien",
    "signalement",
]
SANS_PRIX = "sans prix"
SANS_LIEN = "sans lien"
HORS_TOTAL = f"{OUTILLAGE} (hors total)"


def _nombre(x: float | None, decimales: int) -> str:
    if x is None:
        return ""
    if float(x).is_integer():
        return str(int(round(x)))
    return f"{x:.{decimales}f}".replace(".", ",")


def _euros(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


_SYMBOLES = ("m", "m²")  # unités de mesure : invariables


def unite_accordee(unite: str, quantite: float) -> str:
    """L’unité d’achat accordée à sa quantité : « 2 pièces », « 3 jeux » ; un
    symbole (m, m²) ne s’accorde pas."""
    if quantite <= 1 or unite in _SYMBOLES or not unite:
        return unite
    nom, _, suite = unite.partition(" ")
    if not nom.endswith(("s", "x", "z")):
        nom += "x" if nom.endswith(("au", "eu")) else "s"
    return f"{nom} {suite}" if suite else nom


def _lignes(n: int, quoi: str) -> str:
    return f"{n} ligne{'s' if n > 1 else ''} {quoi}"


def libelle_total(chiffrage: Chiffrage) -> str:
    """« Total », « Total partiel : n lignes sans prix », suivi s’il y en a de
    « m lignes sans lien » (comptées à leur prix)."""
    achats = chiffrage._achats()
    sans_prix = sum(1 for l in achats if l.montant is None)
    sans_lien = sum(1 for l in achats if l in chiffrage.sans_lien)
    libelle = f"Total partiel : {_lignes(sans_prix, SANS_PRIX)}" if sans_prix else "Total"
    if sans_lien:
        libelle += f" ({_lignes(sans_lien, SANS_LIEN)})"
    return libelle


def signalement(ligne: Ligne) -> str:
    if ligne.montant is None:
        return SANS_PRIX
    return "" if ligne.article.lien else SANS_LIEN


def csv_chiffrage(chiffrage: Chiffrage) -> str:
    """La liste d’achat, séparateur « ; », décimales à la virgule : une ligne
    par pièce et référence, par référence de quincaillerie et par outil, puis
    un sous-total par catégorie (l’outillage hors total) et le total, daté du
    relevé le plus ancien. Une ligne sans prix porte « sans prix » au lieu d’un
    montant ; la colonne signalement dit « sans prix » ou « sans lien »."""
    sortie = io.StringIO()
    ecrivain = csv.writer(sortie, delimiter=";", lineterminator="\n")
    ecrivain.writerow(COLONNES)
    for l in chiffrage.lignes:
        a = l.article
        ecrivain.writerow([
            l.categorie, l.groupe, l.designation, l.section, l.materiau,
            "" if l.longueur_mm is None else l.longueur_mm,
            l.quantite, l.mesure, _nombre(l.besoin, 3), l.reference,
            a.article if a else "", _nombre(l.quantite_achat, 2),
            unite_accordee(a.unite_achat, l.quantite_achat) if a else "",
            _euros(a.prix_unitaire) if a else "",
            SANS_PRIX if l.montant is None else _euros(l.montant),
            a.date_releve.isoformat() if a else "", a.type_fournisseur if a else "",
            a.lien if a else "", signalement(l),
        ])
    montant = COLONNES.index("montant_eur")
    for categorie, somme in chiffrage.sous_totaux.items():
        ligne = [""] * len(COLONNES)
        ligne[0] = "Sous-total"
        ligne[2] = HORS_TOTAL if categorie == OUTILLAGE else categorie
        ligne[montant] = _euros(somme)
        ecrivain.writerow(ligne)
    ligne = [""] * len(COLONNES)
    ligne[0], ligne[2] = "Total", libelle_total(chiffrage)
    ligne[montant] = _euros(chiffrage.total)
    date = chiffrage.date_releve
    ligne[COLONNES.index("date_releve")] = date.isoformat() if date else ""
    ecrivain.writerow(ligne)
    return sortie.getvalue()
