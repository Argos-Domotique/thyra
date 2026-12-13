"""Le devis des cartes électroniques commandées toutes faites.

Le fabricant (JLCPCB) ne donne un prix ferme qu’une fois les fichiers déposés.
Ce module en calcule un d’avance, depuis ses tarifs publiés
(``modele/tarifs-cartes.csv``, tenue à la main comme ``prix.csv``) et ce qu’il a
à poser (``fabrication.json``). Chaque poste dit s’il est **publié** ou
**estimé**. Ce que personne ne publie (le port vers la France, les frais du
transporteur) n’a pas de montant : il est signalé, jamais compté à zéro.

Le fabricant vend cinq circuits nus au moins et en équipe deux au moins : une
porte demande donc deux cartes de chaque, la seconde restant en réserve.
"""

from __future__ import annotations

import csv
import datetime
import io
import json
import math
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from porte.prix import Article

TARIFS = Path(__file__).resolve().parents[1] / "tarifs-cartes.csv"
FABRICATION = (Path(__file__).resolve().parents[2] / "docs-site" / "static" / "electronique"
               / "fabrication" / "fabrication.json")
COLONNES = ["cle", "poste", "montant", "unite", "nature", "date_releve", "source"]
PUBLIE, ESTIME = "publié", "estimé"
UNITES = ("USD", "EUR", "%")
FABRICANT = "JLCPCB"
SITE_FABRICANT = "https://jlcpcb.com/"

CIRCUITS_NUS_MIN = 5
CARTES_EQUIPEES_MIN = 2
COTE_PETIT_CIRCUIT = 100  # mm : au-delà, le circuit nu change de tarif
SEUIL_FORFAIT_DOUANE = 150  # € de marchandise : au-delà, le tarif ordinaire

# Ce qui s’ajoute au devis et que personne ne publie.
PORT = "Port de la commande jusqu’en France"
INCONNUS = (
    (PORT, "affiché au paiement, une fois l’adresse saisie"),
    ("Frais du transporteur pour avancer la TVA et la douane",
     "au moins 15 € chez FedEx, 16,67 € chez DHL et 18,45 € chez UPS, selon JLCPCB ; "
     "demander au paiement s’ils sont déjà compris"),
    ("Droit de douane si la marchandise dépasse 150 €", "le forfait ne s’applique plus"),
)

CIRCUIT_PRINCIPALE, CIRCUIT_RESERVE = "CIRCUIT-PRINCIPALE", "CIRCUIT-RESERVE"
DOUANE, REFERENCE_PORT = "DOUANE-CARTES", "PORT-CARTES"
REFERENCES = {"principale": CIRCUIT_PRINCIPALE, "reserve": CIRCUIT_RESERVE}


@dataclass(frozen=True)
class Tarif:
    cle: str
    poste: str
    montant: float
    unite: str
    nature: str
    date_releve: datetime.date
    source: str


def lire_tarifs(texte: str) -> dict[str, Tarif]:
    lecteur = csv.DictReader(io.StringIO(texte), delimiter=";")
    if lecteur.fieldnames != COLONNES:
        raise ValueError(f"tarifs-cartes.csv : colonnes attendues {';'.join(COLONNES)}")
    table: dict[str, Tarif] = {}
    for n, l in enumerate(lecteur, start=2):
        montant = float(l["montant"].replace(",", "."))
        if (not montant > 0 or l["unite"] not in UNITES or l["nature"] not in (PUBLIE, ESTIME)
                or l["cle"] in table or (l["source"] and not l["source"].startswith("https://"))):
            raise ValueError(f"tarifs-cartes.csv, ligne {n} ({l['cle']}) : ligne invalide")
        table[l["cle"]] = Tarif(l["cle"], l["poste"], montant, l["unite"], l["nature"],
                                datetime.date.fromisoformat(l["date_releve"]), l["source"])
    return table


def tarifs_versionnes() -> dict[str, Tarif]:
    return lire_tarifs(TARIFS.read_text("utf-8"))


def lire_fabrication() -> dict:
    return json.loads(FABRICATION.read_text("utf-8"))


@dataclass(frozen=True)
class Poste:
    """Une ligne du devis, en euros hors taxes."""
    circuit: str
    poste: str
    eur: float
    nature: str


@dataclass(frozen=True)
class Devis:
    portes: int
    cartes: int  # équipées, de chaque circuit
    postes: tuple[Poste, ...]
    tarifs: dict[str, Tarif]

    def _hors_taxes(self, circuit: str) -> float:
        return sum(p.eur for p in self.postes if p.circuit == circuit)

    @property
    def marchandise(self) -> float:
        return round(sum(p.eur for p in self.postes), 2)

    @cached_property
    def _tva(self) -> float:
        return 1 + self.tarifs["tva"].montant / 100

    def ttc(self, circuit: str) -> float:
        return round(self._hors_taxes(circuit) * self._tva, 2)

    @property
    def douane(self) -> float | None:
        """Droit de douane (soumis à la TVA) et frais de traitement, les deux
        cartes comptées comme deux articles ; None au-delà du forfait."""
        if self.marchandise > SEUIL_FORFAIT_DOUANE:
            return None
        n = len(REFERENCES)
        return round(n * (self.tarifs["douane"].montant * self._tva + self.tarifs["traitement"].montant), 2)

    @property
    def date_releve(self) -> datetime.date:
        """Du relevé le plus ancien ; le cours de l’euro porte sa propre date."""
        return min(t.date_releve for cle, t in self.tarifs.items() if cle != "euro")

    def articles(self) -> dict[str, Article]:
        """Les articles que le devis ajoute à la table de prix. Un lot suffit
        aux portes du devis."""
        def article(reference, texte, unite, prix):
            return Article(reference, texte, "u", self.portes, unite, prix, self.date_releve,
                           FABRICANT, SITE_FABRICANT)

        lot = f"lot de {self.cartes} cartes"
        sortie = {
            CIRCUIT_PRINCIPALE: article(
                CIRCUIT_PRINCIPALE, "Carte principale, fabriquée et assemblée (devis calculé, hors port)",
                lot, self.ttc("principale")),
            CIRCUIT_RESERVE: article(
                CIRCUIT_RESERVE, "Carte de la réserve, fabriquée et assemblée (devis calculé, hors port)",
                lot, self.ttc("reserve")),
        }
        if self.douane is not None:
            sortie[DOUANE] = article(DOUANE, "Forfait européen sur les petits colis : 3 € de droit et 2 € de frais "
                                             "par article, deux articles", "commande", self.douane)
        return sortie


def devis(portes: int, tarifs: dict[str, Tarif] | None = None, fabrication: dict | None = None) -> Devis:
    """Le devis d’une seule commande pour ``portes`` portes."""
    tarifs = tarifs_versionnes() if tarifs is None else tarifs
    fabrication = lire_fabrication() if fabrication is None else fabrication
    cartes = max(CARTES_EQUIPEES_MIN, portes)
    lots = math.ceil(cartes / CIRCUITS_NUS_MIN)
    postes: list[Poste] = []
    for c in fabrication["circuits"]:
        nom, soudures = c["nom"], c["soudures"]

        def ajouter(quoi: str, *termes: tuple[str, float]) -> None:
            termes = [(tarifs[cle], n) for cle, n in termes if n]
            if termes:
                usd = sum(t.montant * n for t, n in termes)
                nature = ESTIME if any(t.nature == ESTIME for t, _ in termes) else PUBLIE
                postes.append(Poste(nom, quoi, round(usd / tarifs["euro"].montant, 2), nature))

        grand = max(c["largeur_mm"], c["hauteur_mm"]) > COTE_PETIT_CIRCUIT
        ajouter(f"{lots * CIRCUITS_NUS_MIN} circuits nus", ("circuits-grands" if grand else "circuits-petits", lots))
        ajouter("Mise en route et pochoir", ("mise-en-route", 1), ("pochoir", 1))
        etendus = sum(not a["de_base"] for a in c["articles"])
        ajouter(f"Chargement de {etendus} articles « Extended »", ("article-etendu", etendus))
        ajouter("Soudure", ("soudure-cms", cartes * soudures["surface"]),
                ("main-d-oeuvre", bool(soudures["traversantes"])),
                ("soudure-traversante", cartes * soudures["traversantes"]))
        ajouter(f"Composants de {cartes} cartes", (f"reste-{nom}", cartes),
                *((a["code"], cartes * len(a["references"])) for a in c["articles"] if a["code"] in tarifs))
    return Devis(portes, cartes, tuple(postes), tarifs)
