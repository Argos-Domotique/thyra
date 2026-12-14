"""La notice de montage à imprimer (ticket #25) : un PDF A4 par préréglage,
la même notice que la page « Monter la porte » (l’ouverture du mur, puis
chaque étape et chaque sous-étape avec son image, ses consignes, ses cotes,
ses pièces et sa visserie, jusqu’aux réglages du premier essai), ses images
SVG retracées en traits PDF, déterministe octet pour octet."""

import json
import re
from pathlib import Path

import pytest

from lecture_pdf import formats, textes, verifier_structure
from parametres import PREREGLAGES
from porte.livrables import nom_notice, nom_notice_pdf
from porte.notice import FACONS, REGLAGES
from porte.notice_pdf import dessiner_svg, facons_de, notice_pdf, rvb
from porte.pdf import A4_PORTRAIT

STATIQUE = Path(__file__).resolve().parents[2] / "docs-site" / "static" / "porte"


def _contenu_et_images(nom):
    contenu = json.loads((STATIQUE / nom_notice(nom)).read_text("utf-8"))
    noms = [contenu["avant_le_montage"]["ouverture"]["image"]]
    noms += [se["image"] for e in contenu["etapes"] for _, sous in facons_de(e) for se in sous]
    return contenu, {n: (STATIQUE / n).read_text("utf-8") for n in noms}


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_le_pdf_publie_est_celui_de_la_notice_et_de_ses_images(nom):
    """Le PDF commité se refait, octet pour octet, depuis la notice JSON et
    les images SVG commitées : c’est la même notice."""
    contenu, images = _contenu_et_images(nom)
    octets = notice_pdf(contenu, images).octets()
    assert octets == (STATIQUE / nom_notice_pdf(nom)).read_bytes()
    assert octets == notice_pdf(contenu, images).octets()
    for cle in (b"/Info", b"/CreationDate", b"/Producer"):
        assert cle not in octets


def _imprime(texte):
    """Ce que la police du PDF écrit à la place des caractères qu’elle n’a pas."""
    return texte.replace("Ω", "ohm").replace("→", "->").replace("−", "-")


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_le_pdf_a4_a_toutes_les_etapes_leurs_images_et_leurs_listes(nom):
    contenu, images = _contenu_et_images(nom)
    octets = (STATIQUE / nom_notice_pdf(nom)).read_bytes()
    verifier_structure(octets)
    # Les trois façons de faire l’électronique : à la main, circuits nus, commandée.
    sous_etapes = [(e, se, facon, len(sous)) for e in contenu["etapes"]
                   for facon, sous in facons_de(e) for se in sous]
    assert {x[2] for x in sous_etapes} == {"", *FACONS.values()}
    pages = formats(octets)
    assert pages == [pytest.approx(A4_PORTRAIT, abs=0.01)] * len(pages)
    assert len(pages) >= len(sous_etapes) + 2  # couverture, ouverture du mur
    # Une image par sous-étape, et le dessin du mur.
    assert len(re.findall(rb" cm 0 0 [\d.]+ [\d.]+ re W n", octets)) == len(sous_etapes) + 1
    texte = re.sub(r"\s+", " ", " ".join(textes(octets)))
    assert "L’ouverture du mur" in texte
    for etape, se, facon, total in sous_etapes:
        assert f"{etape['numero']}.{se['numero']} — sous-étape {se['numero']} sur {total}" \
               + (f" · {facon}" if facon else "") in texte
        assert etape["titre"] in texte
        for consigne in se["consignes"]:
            assert _imprime(consigne) in texte, consigne
        for ligne in se["poses"] + se["liaisons"]:
            assert _imprime(ligne) in texte, ligne
        for ligne in se["cotes"]:
            objet, _, reste = ligne.partition(" : ")
            assert objet in texte and reste in texte, ligne
        for p in se["pieces"]:
            assert _imprime(f"{p['designation']} ({p['section']})") in texte
        for q in se["quincaillerie"]:
            assert q["designation"] in texte and q["reference"] in texte
    assert contenu["etapes"][-1]["titre"] == REGLAGES
    assert f"page {len(pages)} / {len(pages)}" in texte


def test_un_svg_est_retrace_en_traits_pdf():
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50" width="100" height="50">'
           '<title>essai</title>'
           '<defs><marker id="f" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" '
           'markerHeight="5" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9 z" '
           'fill="#7048e8"/></marker></defs>'
           '<g fill="none" stroke-linecap="round" stroke-linejoin="round">'
           '<path d="M0 0 L10 10M20 20 L30 20" stroke="#d9480f" stroke-width="2" '
           'stroke-dasharray="6 4" marker-end="url(#f)"/></g>'
           '<circle cx="5" cy="5" r="2" fill="#ffffff" stroke="#1864ab"/>'
           '<rect x="1" y="1" width="20" height="10" rx="4" fill="#f8f9fa"/>'
           '<polygon points="0,0 1,0 1,1" fill="#000"/>'
           '<clipPath id="c"><circle cx="50" cy="25" r="10"/></clipPath>'
           '<g clip-path="url(#c)"><path d="M0 0 L100 50" stroke="#000"/></g>'
           '<g class="cache"><text x="0" y="0">caché</text></g>'
           '<text x="50" y="10" text-anchor="middle" dominant-baseline="middle" font-size="12">'
           '<tspan font-weight="700">2 ×</tspan> RIVET</text>'
           '</svg>')
    operations, hauteur = dessiner_svg(svg, 10, 200, 100, sauter=("cache",))
    assert hauteur == pytest.approx(50)
    texte = operations.decode("latin-1")
    assert "0.85 0.28 0.06 RG" in texte and "[6 4] 0 d" in texte  # trait orange en tirets
    assert texte.count(" c ") >= 8  # deux cercles en arcs de Bézier
    assert "W n" in texte and "(caché)" not in texte
    assert "/F2 12 Tf" in texte and "(2 \xd7) Tj" in texte and "( RIVET) Tj" in texte
    assert "0.44 0.28 0.91 rg" in texte  # la flèche du marqueur, pleine
    # Ne garder que le haut de l’image.
    assert dessiner_svg(svg, 10, 200, 100, hauteur_px=20)[1] == pytest.approx(20)


@pytest.mark.parametrize("morceau", [
    '<ellipse cx="1" cy="1" rx="1" ry="2"/>',  # un élément inconnu
    '<path d="M0 0 C1 1 2 2 3 3" stroke="#000"/>',  # une courbe
    '<path d="M0 0 L1 1" transform="rotate(4)" stroke="#000"/>',  # un attribut inconnu
])
def test_un_svg_hors_du_sous_ensemble_est_refuse(morceau):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">{morceau}</svg>'
    with pytest.raises(ValueError):
        dessiner_svg(svg, 0, 0, 10)


def test_l_opacite_d_un_trait_se_mele_au_blanc():
    assert rvb("#000000", 0.6) == pytest.approx((0.4, 0.4, 0.4))
    assert rvb("#fff") == (1.0, 1.0, 1.0)


def test_une_sous_etape_trop_longue_continue_sur_la_page_suivante():
    image = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 600" width="1000" '
             'height="600"><rect width="1000" height="600" fill="#ffffff"/></svg>')
    sous = {"numero": 1, "image": "a.svg", "consignes": ["Poser."],
            "cotes": [f"Pièce {i} : à {i} mm du bord gauche du U" for i in range(80)],
            "poses": [], "liaisons": [], "pieces": [], "quincaillerie": []}
    contenu = {"prereglage": "350 × 450", "passage_mm": {"largeur": 350, "hauteur": 450},
               "cote_rangement": "droite",
               "avant_le_montage": {"ouverture": {
                   "image": "a.svg", "largeur_mm": 350, "hauteur_mm": 450,
                   "mur_plein_mm": {"gauche": 1, "droite": 2, "dessous": 3, "dessus": 4}}},
               "etapes": [{"numero": 1, "titre": "Poser", "reprend": [],
                           "sous_etapes": [sous, dict(sous, numero=2)]}]}
    octets = notice_pdf(contenu, {"a.svg": image}).octets()
    texte = textes(octets)
    assert len(formats(octets)) > 4
    assert "Étape 1.1 · Poser (suite)" in texte and "Étape 1.2 · Poser (suite)" in texte
    joint = re.sub(r"\s+", " ", " ".join(texte))
    assert all(f"Pièce {i} : à {i} mm du bord gauche du U" in joint for i in range(80))
