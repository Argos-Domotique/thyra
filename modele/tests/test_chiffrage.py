import datetime

import pytest

from parametres import PREREGLAGES
from porte.chiffrage import Regle, chiffrer, csv_chiffrage, SANS_PRIX
from porte.modele import construire
from porte.piece import boite, depuis_forme
from porte.prix import Article, table_versionnee

DATE = datetime.date(2026, 12, 11)


def article(reference, mesure="u", prix=10.0, date=DATE, conditionnement=1, unite="pièce"):
    return Article(reference, f"article {reference}", mesure, conditionnement, unite,
                   prix, date, "fournisseur")


def piece(designation, longueur=1000, section="S", groupe="Cadre", forme=None):
    forme = forme if forme is not None else boite(0, longueur, 0, 10, 0, 10)
    return depuis_forme(f"{designation} 1", groupe, designation, "Aluminium", section,
                        longueur, forme)


def test_une_piece_au_metre_est_achetee_avec_ses_chutes():
    pieces = [piece("Montant", 500), piece("Montant", 500)]
    prix = {"TUBE": article("TUBE", "m", prix=20.0, unite="m")}
    ligne, = chiffrer(pieces, prix, [Regle("TUBE", "m", "Montant")]).lignes
    assert ligne.quantite == 2
    assert ligne.besoin == pytest.approx(1.0)
    assert ligne.quantite_achat == pytest.approx(1.1)  # 10 % de chutes
    assert ligne.montant == pytest.approx(22.0)


def test_une_tole_se_compte_a_sa_surface():
    tole = piece("Vantail", 400, forme=boite(0, 400, 0, 4, 0, 500))
    prix = {"TOLE": article("TOLE", "m²", prix=100.0, unite="m²")}
    ligne, = chiffrer([tole], prix, [Regle("TOLE", "m²", "Vantail")]).lignes
    assert ligne.besoin == pytest.approx(0.2, rel=0.02)  # 400 × 500 mm, chants en plus


def test_une_piece_sans_regle_est_signalee_et_hors_du_total():
    pieces = [piece("Montant"), piece("Inconnue")]
    chiffrage = chiffrer(pieces, {"A": article("A")}, [Regle("A", "u", "Montant")])
    sans_prix, = chiffrage.sans_prix
    assert (sans_prix.designation, sans_prix.reference, sans_prix.montant) == ("Inconnue", "", None)
    assert chiffrage.total == pytest.approx(10.0)


def test_une_reference_absente_de_la_table_est_signalee():
    chiffrage = chiffrer([piece("Montant")], {}, [Regle("ABSENTE", "u", "Montant")])
    ligne, = chiffrage.sans_prix
    assert ligne.reference == "ABSENTE"
    assert chiffrage.total == 0


def test_une_piece_peut_reunir_plusieurs_articles():
    regles = [Regle("CARTE", "u", "Carte"), Regle("ESP32", "u", "Carte")]
    prix = {"CARTE": article("CARTE", prix=3.0), "ESP32": article("ESP32", prix=12.0)}
    chiffrage = chiffrer([piece("Carte")], prix, regles)
    assert [l.reference for l in chiffrage.lignes] == ["CARTE", "ESP32"]
    assert chiffrage.total == pytest.approx(15.0)


def test_une_regle_filtre_sur_la_section():
    regles = [Regle("T4", "u", "Vantail", section=r"Tôle 4 mm.*"),
              Regle("T3", "u", "Vantail", section=r"Tôle 3 mm.*")]
    prix = {"T4": article("T4"), "T3": article("T3")}
    ligne, = chiffrer([piece("Vantail", section="Tôle 3 mm, angles R 6")], prix, regles).lignes
    assert ligne.reference == "T3"


def test_une_piece_fournie_avec_une_autre_n_est_pas_listee():
    chiffrage = chiffrer([piece("Boîte étanche"), piece("Couvercle")],
                         {"B": article("B")}, [Regle("B", "u", "Boîte étanche")],
                         fournies_avec={"Couvercle": "Boîte étanche"})
    assert [l.designation for l in chiffrage.lignes] == ["Boîte étanche"]


def test_une_mesure_qui_ne_correspond_pas_a_la_table_est_refusee():
    with pytest.raises(ValueError, match="mesure"):
        chiffrer([piece("Montant")], {"A": article("A", "m")}, [Regle("A", "u", "Montant")])


def test_le_total_est_date_du_releve_le_plus_ancien():
    prix = {"A": article("A", date=datetime.date(2026, 12, 1)),
            "B": article("B", date=datetime.date(2026, 12, 9))}
    chiffrage = chiffrer([piece("Montant"), piece("Patin")], prix,
                         [Regle("A", "u", "Montant"), Regle("B", "u", "Patin")])
    assert chiffrage.date_releve == datetime.date(2026, 12, 1)


def test_le_csv_signale_les_pieces_sans_prix_et_date_le_total():
    prix = {"A": article("A", prix=12.5, date=datetime.date(2026, 12, 1))}
    texte = csv_chiffrage(chiffrer([piece("Montant"), piece("Inconnue")], prix,
                                   [Regle("A", "u", "Montant")]))
    lignes = texte.splitlines()
    assert lignes[0].startswith("groupe;designation;")
    assert SANS_PRIX in next(l for l in lignes if ";Inconnue;" in l)
    total = lignes[-1].split(";")
    assert total[0] == "Total"
    assert total[1] == "Total partiel : 1 ligne sans prix"
    assert "12,50" in total and "2026-12-01" in total


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_chaque_piece_du_modele_est_reliee_a_une_reference(nom):
    chiffrage = chiffrer(construire(PREREGLAGES[nom]).pieces, table_versionnee())
    assert [l.designation for l in chiffrage.lignes if not l.reference] == []


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_chaque_prereglage_a_un_total_date(nom):
    chiffrage = chiffrer(construire(PREREGLAGES[nom]).pieces, table_versionnee())
    assert chiffrage.total > 0
    assert chiffrage.date_releve is not None


def test_le_vantail_suit_son_epaisseur():
    references = {nom: {l.reference for l in chiffrer(construire(p).pieces, table_versionnee()).lignes
                        if l.designation == "Vantail"}
                  for nom, p in PREREGLAGES.items()}
    assert references == {"350 × 450": {"ALU-TOLE-4"}, "400 × 500": {"ALU-TOLE-3"}}
