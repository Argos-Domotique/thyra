"""La table de prix, tenue à la main et versionnée (modele/prix.csv). Copiée
d’alektor (plans/alektor/prix.py).

Une ligne par article : sa référence, ce qu’on achète, comment le besoin se
mesure (u : à la pièce, m : au mètre, m² : à la surface), combien de mesures
contient une unité d’achat (100 vis par boîte, 1 m par mètre…), le prix d’une
unité d’achat, la date du relevé, le type de fournisseur et le lien vers
l’article chez un vendeur français en ligne. Aucun prix n’est récupéré
automatiquement : on relève, on corrige la ligne, sa date et son lien, on
régénère. Un article sans lien se lit (le chiffrage le signale).
"""

from __future__ import annotations

import csv
import datetime
import io
from dataclasses import dataclass
from pathlib import Path

PRIX = Path(__file__).resolve().parents[1] / "prix.csv"

COLONNES = [
    "reference", "article", "mesure", "conditionnement", "unite_achat",
    "prix_unitaire_eur", "date_releve", "type_fournisseur", "lien",
]
MESURES = ("u", "m", "m²")


class TablePrixInvalide(ValueError):
    """Une ligne de la table de prix ne peut pas être lue."""


@dataclass(frozen=True)
class Article:
    reference: str
    article: str
    mesure: str  # u, m ou m² : comment le besoin se compte
    conditionnement: float  # mesures par unité d’achat
    unite_achat: str  # ex. « boîte de 100 », « m »
    prix_unitaire: float  # euros TTC par unité d’achat
    date_releve: datetime.date
    type_fournisseur: str
    lien: str = ""  # page de l’article chez le vendeur (https) ; vide : sans lien


def _nombre(texte: str) -> float:
    return float(texte.strip().replace(",", "."))


def _article(n: int, ligne: dict[str, str]) -> Article:
    ref = ligne["reference"].strip()

    def refus(quoi: str) -> TablePrixInvalide:
        return TablePrixInvalide(f"prix.csv, ligne {n} ({ref or 'sans référence'}) : {quoi}")

    if not ref:
        raise refus("référence vide")
    if ligne["mesure"] not in MESURES:
        raise refus(f"mesure « {ligne['mesure']} » inconnue (u, m ou m²)")
    try:
        prix = _nombre(ligne["prix_unitaire_eur"])
    except ValueError:
        prix = 0
    if not prix > 0:
        raise refus(f"prix « {ligne['prix_unitaire_eur']} » invalide (euros, > 0)")
    try:
        conditionnement = _nombre(ligne["conditionnement"])
    except ValueError:
        conditionnement = 0
    if not conditionnement > 0:
        raise refus(f"conditionnement « {ligne['conditionnement']} » invalide (> 0)")
    try:
        date = datetime.date.fromisoformat(ligne["date_releve"].strip())
    except ValueError:
        raise refus(f"date « {ligne['date_releve']} » invalide (AAAA-MM-JJ)") from None
    if not ligne["type_fournisseur"].strip():
        raise refus("type de fournisseur vide")
    lien = (ligne["lien"] or "").strip()
    if lien and (not lien.startswith("https://") or any(c.isspace() for c in lien)):
        raise refus(f"lien « {lien} » invalide (https://…, sans espace)")
    return Article(
        reference=ref, article=ligne["article"].strip(), mesure=ligne["mesure"],
        conditionnement=conditionnement, unite_achat=ligne["unite_achat"].strip(),
        prix_unitaire=prix, date_releve=date,
        type_fournisseur=ligne["type_fournisseur"].strip(), lien=lien,
    )


def lire_prix(texte: str) -> dict[str, Article]:
    """La table de prix, par référence. Refuse une ligne invalide ou une
    référence en double, en disant laquelle."""
    lecteur = csv.DictReader(io.StringIO(texte), delimiter=";")
    if lecteur.fieldnames != COLONNES:
        raise TablePrixInvalide(
            f"prix.csv : colonnes attendues {';'.join(COLONNES)}, "
            f"lues {';'.join(lecteur.fieldnames or [])}"
        )
    table: dict[str, Article] = {}
    for n, ligne in enumerate(lecteur, start=2):
        article = _article(n, ligne)
        if article.reference in table:
            raise TablePrixInvalide(
                f"prix.csv, ligne {n} : référence {article.reference} en double"
            )
        table[article.reference] = article
    return table


def table_versionnee() -> dict[str, Article]:
    return lire_prix(PRIX.read_text("utf-8"))
