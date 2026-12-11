"""La liste des pièces chiffrée d’une porte, au prix de la table tenue à la main
(porte/prix.py, modele/prix.csv). Adaptée du chiffrage d’alektor
(plans/alektor/chiffrage.py), sans quincaillerie ni outils.

- Les pièces identiques du modèle (même groupe, désignation, section, matériau
  et longueur) font une ligne.
- REGLES relie une pièce à ses références : chaque règle dont la désignation
  et la section correspondent donne une ligne ; une pièce peut donc réunir
  plusieurs articles (la carte et ses modules).
- Le besoin se mesure à la pièce (u), au mètre (m, longueur de découpe) ou à
  la surface (m², tôle : la moitié de l’aire de la forme, faces avant et
  arrière). On achète CHUTES de plus au mètre et à la surface : au centime
  si l’article se vend à la mesure (unité d’achat « m » ou « m² »), en
  unités entières sinon (« barre de 1 m »).
- FOURNIES_AVEC : une pièce vendue avec une autre (le couvercle de la boîte)
  n’a pas de ligne.

Une pièce qu’aucune règle ne relie, ou dont la référence manque à la table,
reste dans la liste **sans prix** : elle n’est jamais comptée à zéro, et le
total se dit partiel. Le total est daté du relevé le plus ancien parmi les
prix qu’il utilise.
"""

from __future__ import annotations

import csv
import datetime
import io
import math
import re
from dataclasses import dataclass
from typing import Iterable

from porte.piece import Piece
from porte.prix import Article

CHUTES = 0.10  # achat en plus, au mètre et à la surface, pour les chutes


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
    R("PEHD-PLAT-15", "m", "Patin PEHD"),
    R("ALU-CORNIERE-30x30x3", "m", "Cornière de la fente basse", r"Cornière 30×30×3"),
    R("ALU-PLAT-30x3", "m", "Couvre-joint", r"Plat 30×3"),
    # Tôles à la surface
    R("ALU-TOLE-4", "m²", "Vantail", r"Tôle aluminium 4 mm.*"),
    R("ALU-TOLE-3", "m²", "Vantail", r"Tôle aluminium 3 mm.*"),
    R("ALU-TOLE-1,5", "m²", "Capot", r"Tôle aluminium 1,5 mm.*"),
    R("ALU-TOLE-1,5", "m²", "Cloison arrière", r"Tôle aluminium 1,5 mm.*"),
    R("ALU-TOLE-3", "m²", "Platine moteur", r".*tôle 3 mm"),
    R("ALU-TOLE-3", "m²", "Support du boîtier", r".*tôle 3 mm"),
    # Vantail
    R("CREMAILLERE-M1-POM", "m", "Crémaillère", r"Crémaillère module 1, 10×10.*"),
    R("EPDM-BOUDIN-12", "m", "Boudin EPDM", r"Boudin Ø 12"),
    # Boîtier
    R("GEWISS-GW44207", "u", "Boîte étanche", r"Gewiss GW 44 207,.*"),
    R("JOINT-LEVRE-8x22x7", "u", "Joint à lèvre", r"Joint à lèvre 8×22×7"),
    R("RESSORT-LEVIER", "u", "Levier de débrayage"),
    R("BOUTON-ETANCHE-16", "u", "Bouton local"),
    R("LED-RGB-8", "u", "LED tricolore"),
    R("PRESSE-ETOUPE-M16", "u", "Presse-étoupe", r"Presse-étoupe M16.*"),
    # Motorisation
    R("JGY-370-10", "u", "Moteur", r"Motoréducteur JGY-370 12 V.*10 tr/min.*"),
    R("INOX-ROND-8", "m", "Arbre", r"Rond Ø 8.*"),
    R("PIGNON-M1-Z20", "u", "Pignon", r"Pignon module 1, 20 dents"),
    # Électronique : la carte et chacun des modules que nomme sa section
    R("CARTE-PASTILLES-9x5", "u", "Carte à pastilles"),
    R("ESP32-S3-DEVKITC-1", "u", "Carte à pastilles", r".*ESP32-S3.*"),
    R("DRV8871", "u", "Carte à pastilles", r".*DRV8871.*"),
    R("INA219", "u", "Carte à pastilles", r".*INA219.*"),
    R("RS485-3V3", "u", "Carte à pastilles", r".*RS-485.*"),
    R("DS3231", "u", "Carte à pastilles", r".*DS3231.*"),
    R("ABAISSEUR-12-5", "u", "Carte à pastilles", r".*abaisseur.*"),
    R("MICRO-RUPTEUR", "u", "Contact débrayée"),
    # Capteurs
    R("REED-ETANCHE", "u", "Capteur reed"),
    R("AIMANT-NEODYME", "u", "Aimant"),
]

# Pièce dessinée → pièce avec laquelle elle est vendue (pas de ligne).
FOURNIES_AVEC: dict[str, str] = {"Couvercle": "Boîte étanche"}


@dataclass(frozen=True)
class Ligne:
    groupe: str
    designation: str
    section: str
    materiau: str
    longueur_mm: int
    quantite: int  # pièces identiques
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
    def total(self) -> float:
        """La somme des lignes qui ont un prix (partiel s’il y a des lignes
        sans prix)."""
        return round(sum(l.montant for l in self.lignes if l.montant is not None), 2)

    @property
    def date_releve(self) -> datetime.date | None:
        """Le relevé le plus ancien parmi les prix comptés."""
        dates = [l.article.date_releve for l in self.lignes if l.article is not None]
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


def chiffrer(pieces: Iterable[Piece], prix: dict[str, Article],
             regles: list[Regle] | None = None,
             fournies_avec: dict[str, str] | None = None) -> Chiffrage:
    """La liste des pièces chiffrée, dans l’ordre du modèle."""
    regles = REGLES if regles is None else regles
    fournies_avec = FOURNIES_AVEC if fournies_avec is None else fournies_avec
    groupes: dict[tuple, list[Piece]] = {}
    for p in pieces:
        if p.designation not in fournies_avec:
            cle = (p.groupe, p.designation, p.section, p.materiau, p.longueur_mm)
            groupes.setdefault(cle, []).append(p)
    lignes = []
    for (groupe, designation, section, materiau, longueur), identiques in groupes.items():
        quantite, modele = len(identiques), identiques[0]
        trouvees = [r for r in regles if r.correspond(modele)]
        if not trouvees:
            lignes.append(Ligne(groupe, designation, section, materiau, longueur,
                                quantite, "", None, "", None, None))
        for regle in trouvees:
            article = prix.get(regle.reference)
            if article is not None and article.mesure != regle.mesure:
                raise ValueError(f"{regle.reference} : la table mesure en "
                                 f"{article.mesure}, le chiffrage en {regle.mesure}")
            besoin = _besoin(regle, modele, quantite)
            lignes.append(Ligne(groupe, designation, section, materiau, longueur,
                                quantite, regle.mesure, besoin, regle.reference,
                                article, _achat(article, besoin)))
    return Chiffrage(tuple(lignes))


# --- CSV -------------------------------------------------------------------

COLONNES = [
    "groupe", "designation", "section", "materiau", "longueur_mm", "quantite",
    "mesure", "besoin", "reference", "article", "quantite_achat", "unite_achat",
    "prix_unitaire_eur", "montant_eur", "date_releve", "type_fournisseur",
]
SANS_PRIX = "sans prix"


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


def libelle_total(chiffrage: Chiffrage) -> str:
    """« Total », ou « Total partiel : n lignes sans prix »."""
    manquants = len(chiffrage.sans_prix)
    if not manquants:
        return "Total"
    return f"Total partiel : {manquants} ligne{'s' if manquants > 1 else ''} {SANS_PRIX}"


def csv_chiffrage(chiffrage: Chiffrage) -> str:
    """La liste chiffrée, séparateur « ; », décimales à la virgule : une ligne
    par pièce et référence, puis le total, daté du relevé le plus ancien. Une
    ligne sans prix porte « sans prix » au lieu d’un montant."""
    sortie = io.StringIO()
    ecrivain = csv.writer(sortie, delimiter=";", lineterminator="\n")
    ecrivain.writerow(COLONNES)
    for l in chiffrage.lignes:
        a = l.article
        ecrivain.writerow([
            l.groupe, l.designation, l.section, l.materiau, l.longueur_mm,
            l.quantite, l.mesure, _nombre(l.besoin, 3), l.reference,
            a.article if a else "", _nombre(l.quantite_achat, 2),
            unite_accordee(a.unite_achat, l.quantite_achat) if a else "",
            _euros(a.prix_unitaire) if a else "",
            SANS_PRIX if l.montant is None else _euros(l.montant),
            a.date_releve.isoformat() if a else "", a.type_fournisseur if a else "",
        ])
    ligne = [""] * len(COLONNES)
    ligne[0], ligne[1] = "Total", libelle_total(chiffrage)
    ligne[COLONNES.index("montant_eur")] = _euros(chiffrage.total)
    date = chiffrage.date_releve
    ligne[COLONNES.index("date_releve")] = date.isoformat() if date else ""
    ecrivain.writerow(ligne)
    return sortie.getvalue()
