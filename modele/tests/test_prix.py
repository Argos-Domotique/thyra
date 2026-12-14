import datetime

import pytest

from porte.prix import PRIX, Article, TablePrixInvalide, lire_prix

ENTETE = ("reference;article;mesure;conditionnement;unite_achat;"
          "prix_unitaire_eur;date_releve;type_fournisseur;lien\n")
LIEN = "https://www.exemple.fr/article-1"


def test_lit_une_ligne_de_la_table():
    table = lire_prix(ENTETE + f"ALU-U-40x40x3;U 40×40×3;m;1;m;9,50;2026-12-11;métallerie;{LIEN}\n")
    assert table == {"ALU-U-40x40x3": Article(
        reference="ALU-U-40x40x3", article="U 40×40×3", mesure="m",
        conditionnement=1, unite_achat="m", prix_unitaire=9.50,
        date_releve=datetime.date(2026, 12, 11), type_fournisseur="métallerie", lien=LIEN,
    )}


def test_un_article_sans_lien_se_lit_et_se_signale_plus_loin():
    table = lire_prix(ENTETE + "A;a;u;1;u;1,00;2026-12-10;GSB;\n")
    assert table["A"].lien == ""


@pytest.mark.parametrize("ligne, message", [
    ("A;a;kg;1;kg;1,00;2026-12-10;GSB;", "mesure"),
    ("A;a;u;1;u;0;2026-12-10;GSB;", "prix"),
    ("A;a;u;1;u;abc;2026-12-10;GSB;", "prix"),
    ("A;a;u;0;u;1,00;2026-12-10;GSB;", "conditionnement"),
    ("A;a;u;1;u;1,00;10/12/2026;GSB;", "date"),
    ("A;a;u;1;u;1,00;2026-12-10;;", "fournisseur"),
    (";a;u;1;u;1,00;2026-12-10;GSB;", "référence vide"),
    ("A;a;u;1;u;1,00;2026-12-10;GSB;http://www.exemple.fr/a", "lien"),
    ("A;a;u;1;u;1,00;2026-12-10;GSB;www.exemple.fr/a", "lien"),
    ("A;a;u;1;u;1,00;2026-12-10;GSB;https://www.exemple.fr/a b", "lien"),
])
def test_refuse_une_ligne_invalide_en_disant_pourquoi(ligne, message):
    with pytest.raises(TablePrixInvalide, match=message):
        lire_prix(ENTETE + ligne + "\n")


def test_refuse_une_reference_en_double():
    ligne = "A;a;u;1;u;1,00;2026-12-10;GSB;\n"
    with pytest.raises(TablePrixInvalide, match="double"):
        lire_prix(ENTETE + ligne + ligne)


def test_refuse_des_colonnes_inattendues():
    with pytest.raises(TablePrixInvalide, match="colonnes"):
        lire_prix("reference;prix\nA;1\n")


def test_la_table_versionnee_se_lit():
    table = lire_prix(PRIX.read_text("utf-8"))
    assert table
    assert all(a.date_releve <= datetime.date.today() for a in table.values())
