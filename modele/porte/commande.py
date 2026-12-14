"""Le devis des cartes électroniques à commander : toutes faites, ou nues.

Ce module le calcule d’avance, depuis les tarifs du fabricant, JLCPCB
(``modele/tarifs-cartes.csv``, tenue à la main comme ``prix.csv``) et ce qu’il a
à poser (``fabrication.json``). Chaque poste dit s’il est **publié** (ses pages
d’aide), **relevé** (lu sur son site, nos fichiers déposés) ou **estimé**. Ce
que personne ne donne (les frais du transporteur, la douane au-delà de 150 €)
n’a pas de montant : il est signalé, jamais compté à zéro.

Le fabricant vend cinq circuits nus au moins et en équipe deux au moins : une
porte demande donc deux cartes équipées de chaque, la seconde restant en
réserve. La carte de la réserve a des pièces sur ses deux faces : il impose
alors son assemblage « Standard », plus cher que l’« Economic ».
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
PUBLIE, RELEVE, ESTIME = "publié", "relevé", "estimé"
UNITES = ("USD", "EUR", "%")
FABRICANT = "JLCPCB"
SITE_FABRICANT = "https://jlcpcb.com/"

CIRCUITS_NUS_MIN = 5
CARTES_EQUIPEES_MIN = 2
COTE_PETIT_CIRCUIT = 100  # mm : au-delà, le circuit nu change de tarif
SEUIL_FORFAIT_DOUANE = 150  # € de marchandise : au-delà, le tarif ordinaire

PORT = "Port de la commande jusqu’en France"
# Ce qui peut s’ajouter au devis et que personne ne donne d’avance.
INCONNUS = (
    ("Accord du fabricant pour souder les supercondensateurs", "il les vend, mais ne laisse les choisir "
     "qu’une fois achetés"),
    ("Port d’un colis plus lourd que 1,80 kg", "relevé jusqu’à ce poids seulement, avec DHL Express (DDP) ; "
     "trois portes pèsent sans doute un peu plus"),
    ("Frais du transporteur pour avancer la TVA et la douane",
     "pour deux cartes de chaque, le site ajoutait 8,27 $ à DHL Express (DDP) et rien à FedEx Express (DDP) ; "
     "à relire au paiement"),
    ("Droit de douane si la marchandise dépasse 150 €", "le forfait ne s’applique plus ; pour 196 $ de cartes, "
     "le site n’ajoutait que 4,34 $ de frais européens"),
)

CIRCUIT_PRINCIPALE, CIRCUIT_RESERVE = "CIRCUIT-PRINCIPALE", "CIRCUIT-RESERVE"
DOUANE, REFERENCE_PORT = "DOUANE-CARTES", "PORT-CARTES"
CIRCUIT_NU_PRINCIPALE, CIRCUIT_NU_RESERVE = "CIRCUIT-NU-PRINCIPALE", "CIRCUIT-NU-RESERVE"
# Le circuit du fabricant → son repère dans la liste d’achat, par famille.
EQUIPEES = {"principale": CIRCUIT_PRINCIPALE, "reserve": CIRCUIT_RESERVE}
NUES = {"nue-principale": CIRCUIT_NU_PRINCIPALE, "nue-reserve": CIRCUIT_NU_RESERVE}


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
        if (not montant > 0 or l["unite"] not in UNITES or l["nature"] not in (PUBLIE, RELEVE, ESTIME)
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
    cartes: int  # reçues de chaque circuit : équipées, ou nues
    postes: tuple[Poste, ...]
    tarifs: dict[str, Tarif]
    references: dict[str, str]  # EQUIPEES ou NUES

    @property
    def nues(self) -> bool:
        return self.references is NUES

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
    def port(self) -> float:
        """Toutes taxes comprises : la TVA porte aussi sur lui."""
        return round(self.tarifs["port" if self.nues else "port-lourd"].montant / self.tarifs["euro"].montant * self._tva, 2)

    @property
    def douane(self) -> float | None:
        """Droit de douane (soumis à la TVA) et frais de traitement, les deux
        cartes comptées comme deux articles ; None au-delà du forfait."""
        if self.marchandise > SEUIL_FORFAIT_DOUANE:
            return None
        n = len(self.references)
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

        lot = f"lot de {self.cartes} " + ("circuits" if self.nues else "cartes")
        etat = "circuit nu, sans composants" if self.nues else "fabriquée et assemblée"
        sortie = {
            reference: article(reference, f"{carte}, {etat} (devis calculé, hors port)", lot, self.ttc(circuit))
            for (circuit, reference), carte in zip(self.references.items(), ("Carte principale", "Carte de la réserve"))}
        sortie[REFERENCE_PORT] = article(REFERENCE_PORT, "DHL Express (DDP) vers la France, 2 à 4 jours ouvrés, TVA "
                                         f"comprise (relevé pour un colis de {'0,33' if self.nues else '1,80'} kg au plus)",
                                         "commande", self.port)
        if self.douane is not None:
            sortie[DOUANE] = article(DOUANE, "Forfait européen sur les petits colis : 3 € de droit et 2 € de frais "
                                             "par article, deux articles", "commande", self.douane)
        return sortie


def _deux_faces(circuit: dict) -> bool:
    return len({c["face"] for c in circuit["composants"] if c["article"]}) == 2


def devis(portes: int, nues: bool = False) -> Devis:
    """Le devis d’une seule commande pour ``portes`` portes : cartes toutes
    faites, ou circuits nus à souder soi-même."""
    tarifs, fabrication = tarifs_versionnes(), lire_fabrication()
    lots = math.ceil(max(CARTES_EQUIPEES_MIN, portes) / CIRCUITS_NUS_MIN)
    cartes = lots * CIRCUITS_NUS_MIN if nues else max(CARTES_EQUIPEES_MIN, portes)
    postes: list[Poste] = []
    for c in fabrication["circuits_nus" if nues else "circuits"]:
        nom = c["nom"]

        def ajouter(quoi: str, *termes: tuple[str, float]) -> None:
            termes = [(tarifs[cle], n) for cle, n in termes if n]
            if termes:
                usd = sum(t.montant * n for t, n in termes)
                natures = {t.nature for t, _ in termes}
                nature = next(n for n in (ESTIME, RELEVE, PUBLIE) if n in natures)
                postes.append(Poste(nom, quoi, round(usd / tarifs["euro"].montant, 2), nature))

        grand = max(c["largeur_mm"], c["hauteur_mm"]) > COTE_PETIT_CIRCUIT
        ajouter(f"{lots * CIRCUITS_NUS_MIN} circuits nus", ("circuits-grands" if grand else "circuits-petits", lots))
        if nues:
            continue
        soudures = c["soudures"]
        a_charger = [a for a in c["articles"] if not a["traversant"]]
        if _deux_faces(c):
            ajouter("Mise en route et pochoirs, assemblage « Standard »", ("mise-en-route-standard", 1),
                    ("pochoir-standard", 1))
            ajouter(f"Chargement de {len(a_charger)} articles", ("article-standard", len(a_charger)))
            ajouter("Gabarit, emballage et retrait des bandes de bord", ("gabarit", 1), ("bandes", 1))
        else:
            ajouter("Mise en route et pochoir", ("mise-en-route", 1), ("pochoir", 1))
            etendus = sum(not a["de_base"] for a in a_charger)
            ajouter(f"Chargement de {etendus} articles « Extended »", ("article-etendu", etendus))
            ajouter("Soudure sous azote", ("azote", 1))
        ajouter("Soudure", ("soudure-cms", cartes * soudures["surface"]),
                ("main-d-oeuvre", bool(soudures["traversantes"])),
                ("soudure-traversante", cartes * soudures["traversantes"]))
        ajouter(f"Composants de {cartes} cartes", (f"composants-{nom}", cartes))
        for a in c["articles"]:
            if a["a_acheter_avant"]:
                n = cartes * len(a["references"])
                ajouter(f"{n} supercondensateurs, achetés d’avance", (a["code"], n))
    return Devis(portes, cartes, tuple(postes), tarifs, NUES if nues else EQUIPEES)
