import json
import re

import pytest

import carte
import generer
import kicad
from exporter import normaliser_pdf, normaliser_svg

ICI = generer.ICI
DEPOT = generer.DEPOT


@pytest.fixture(scope="module")
def schema():
    return kicad.schema()


def test_deux_generations_donnent_le_meme_schema(schema):
    assert kicad.schema() == schema


def test_les_fichiers_commites_sont_a_jour(tmp_path):
    ecrits = generer.ecrire_tout(tmp_path / "kicad", tmp_path / "livrables")
    for chemin in ecrits:
        commite = (ICI if chemin.parent.name == "kicad" else generer.LIVRABLES) / chemin.name
        assert commite.read_text("utf-8") == chemin.read_text("utf-8"), (
            f"{commite.name} n’est plus à jour : lance « python3 electronique/generer.py »")


def test_le_schema_contient_chaque_composant(schema):
    for c in carte.COMPOSANTS:
        assert f'(property "Reference" "{c.reference}"' in schema
        assert f'(property "Value" "{c.valeur}"' in schema


def test_chaque_broche_affectee_de_l_esp32_porte_l_etiquette_de_son_reseau(schema):
    etiquettes = set(re.findall(r'\(label "([^"]+)"', schema))
    for reseau, _usage in carte.AFFECTATION_ESP32.values():
        assert reseau in etiquettes
    # Une étiquette par broche connectée, une croix par broche libre.
    broches = [b for c in carte.COMPOSANTS for b in c.broches]
    assert schema.count("(label \"") == sum(b.reseau is not None for b in broches)
    assert schema.count("(no_connect\n") == sum(b.reseau is None for b in broches)


def test_la_bibliotheque_contient_chaque_symbole_du_schema(schema):
    bibliotheque = kicad.bibliotheque()
    for nom in set(re.findall(r'\(lib_id "thyra:([^"]+)"\)', schema)):
        assert f'(symbol "{nom}"' in bibliotheque
    assert "${KIPRJMOD}/thyra.kicad_sym" in kicad.table_des_bibliotheques()


def test_les_composants_tiennent_dans_le_feuillet_a3_hors_cartouche():
    for p in kicad.placer():
        bas = p.y + p.gabarit.demi_hauteur + 5
        assert 10 < p.x - p.gabarit.demi_largeur and p.x + p.gabarit.demi_largeur < 410, p.composant.reference
        assert bas < kicad.NOTES[1], p.composant.reference


def test_la_liste_des_modules_est_lisible_par_machine():
    donnees = json.loads((generer.LIVRABLES / generer.NOM_MODULES).read_text("utf-8"))
    refs = [m["reference"] for m in donnees["modules"]]
    assert refs == [m.reference for m in carte.MODULES]
    for m in donnees["modules"]:
        assert m["role"]
        assert {"rail", "repos_mA", "mouvement_mA", "veille_mA"} <= set(m["consommation_annoncee"])
    assert [b["signal"] for b in donnees["bornier"]] == ["12 V", "0 V", "A", "B"]
    affectees = {b["broche"]: b["signal"] for b in donnees["broches_esp32"] if b["signal"]}
    assert affectees == {g: r for g, (r, _) in carte.AFFECTATION_ESP32.items()}
    r = donnees["reserve"]
    assert r["energie_utile_J"] >= r["energie_besoin_J"]
    assert donnees["consommation_12V"]["pic"]["puissance_W"] > 0


def test_la_normalisation_retire_les_dates_des_exports():
    pdf = b"<< /Producer (KiCad PDF)\n/CreationDate (D:2026:12:10:23:44:21)\n>>"
    propre = normaliser_pdf(pdf)
    assert len(propre) == len(pdf)
    assert b"2026" not in propre
    assert normaliser_pdf(propre) == propre
    svg = "<title>SVG Image created as thyra.svg date 2026-12-10T23:44:22 </title>"
    assert normaliser_svg(svg) == "<title>SVG Image created as thyra.svg</title>"


def test_les_exports_du_schema_sont_commites():
    for extension in ("pdf", "svg"):
        chemin = generer.LIVRABLES / f"schema-electronique.{extension}"
        assert chemin.is_file()
        assert b"2026-" not in chemin.read_bytes()[:2000]


def test_la_page_montre_le_schema_les_modules_et_le_bornier():
    texte = (DEPOT / "docs" / "porte" / "schema-electronique.mdx").read_text("utf-8")
    assert "title: Schéma électronique" in texte
    assert "(/electronique/schema-electronique.svg)" in texte
    assert "(pathname:///electronique/schema-electronique.pdf)" in texte
    assert "(pathname:///electronique/modules.json)" in texte
    for composant in ("<ListeModules />", "<Bornier />", "<BrochesEsp32 />", "<Reserve />"):
        assert composant in texte
