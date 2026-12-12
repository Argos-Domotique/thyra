import pytest

from porte.pdf import A3_PAYSAGE, Document, largeur_texte
from lecture_pdf import formats, textes, verifier_structure


def _document() -> Document:
    document = Document()
    page = document.page()
    page.trait([(10, 10), (410, 287)], epaisseur=0.5)
    page.trait([(10, 10), (20, 10), (20, 20)], ferme=True, tirets=(3, 1))
    page.texte(30, 30, "Coupe A–A : plancher à l’œil (Ø 76,1 × 3,6) 0,30 m², 8°")
    page.texte(30, 40, "Gras centré", taille=5, ancre="centre", gras=True)
    page.texte(30, 50, "Vertical", rotation=90, ancre="droite")
    document.page().texte(10, 10, "Deuxième page")
    return document


def test_pdf_valide_en_a3_paysage():
    octets = _document().octets()
    verifier_structure(octets)
    assert formats(octets) == [pytest.approx(A3_PAYSAGE, abs=0.01)] * 2
    assert A3_PAYSAGE == pytest.approx((420 * 72 / 25.4, 297 * 72 / 25.4))


def test_les_textes_accentues_se_relisent():
    assert textes(_document().octets()) == [
        "Coupe A–A : plancher à l’œil (Ø 76,1 × 3,6) 0,30 m², 8°",
        "Gras centré",
        "Vertical",
        "Deuxième page",
    ]


def test_un_caractere_hors_winansi_est_remplace_et_pas_perdu():
    document = Document()
    document.page().texte(0, 0, "a ≥ b → c")
    assert textes(document.octets()) == ["a >= b -> c"]


def test_identique_d_une_generation_a_l_autre_et_sans_metadonnees():
    octets = _document().octets()
    assert octets == _document().octets()
    for cle in (b"/Info", b"/CreationDate", b"/Producer", b"/Author", b"/ModDate"):
        assert cle not in octets


def test_la_page_s_ecrit_aussi_en_svg_avec_les_memes_traits_et_textes():
    """L’aperçu d’un plan sur le site : la même page, en points comme le PDF,
    origine en haut, texte en clair (UTF-8, caractères XML échappés)."""
    import xml.etree.ElementTree as ET

    page = Document().page()
    page.trait([(10, 10), (20, 10)], epaisseur=0.5, tirets=(3, 1))
    page.trait([(0, 0), (10, 0), (10, 10)], ferme=True, gris=0.5)
    page.plein([(1, 1), (2, 1), (2, 2)])
    page.texte(30, 30, "Ø 7 ≥ 5 < 6 & ‘ok’", ancre="centre", gras=True)
    page.texte(40, 40, "Vertical", rotation=90)
    svg = page.svg()
    racine = ET.fromstring(svg)
    ns = "{http://www.w3.org/2000/svg}"
    assert racine.get("viewBox") == "0 0 1190.55 841.89"
    assert (racine.get("width"), racine.get("height")) == ("420mm", "297mm")
    traits = racine.findall(f".//{ns}polyline")
    assert traits[0].get("points") == "28.35,813.54 56.69,813.54"  # y depuis le haut
    assert traits[0].get("stroke-dasharray") == "8.5 2.83"
    ferme = racine.findall(f".//{ns}polygon")
    assert ferme[0].get("stroke") == "#808080" and ferme[1].get("fill") == "#000"
    textes_svg = [t.text for t in racine.iter(f"{ns}text")]
    assert textes_svg == ["Ø 7 ≥ 5 < 6 & ‘ok’", "Vertical"]
    gras, vertical = racine.iter(f"{ns}text")
    assert gras.get("font-weight") == "bold"
    assert vertical.get("transform").startswith("rotate(-90 ")


def test_le_svg_est_identique_d_une_generation_a_l_autre():
    assert _document().pages[0].svg() == _document().pages[0].svg()
    assert "<text" in _document().pages[0].svg()


def test_largeur_texte_pour_centrer():
    assert largeur_texte("ii", 10) < largeur_texte("MM", 10)
    assert largeur_texte("0", 10) == pytest.approx(5.56)
    assert largeur_texte("0", 10, gras=True) > largeur_texte("0", 10)
