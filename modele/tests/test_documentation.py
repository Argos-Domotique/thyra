from pathlib import Path

from parametres import PREREGLAGES
from porte.livrables import nom_csv

DEPOT = Path(__file__).resolve().parents[2]
PAGE = DEPOT / "docs" / "porte" / "liste-des-pieces.mdx"


def test_la_page_montre_la_liste_chiffree_de_chaque_prereglage():
    texte = PAGE.read_text("utf-8")
    assert "title: Liste des pièces chiffrée" in texte
    for nom in PREREGLAGES:
        csv = nom_csv(nom)
        assert f"## {nom}" in texte
        assert f'<TableauPieces src="/porte/{csv}" />' in texte
        assert f"(pathname:///porte/{csv})" in texte
        assert (DEPOT / "docs-site" / "static" / "porte" / csv).is_file()
    assert "modele/prix.csv" in texte


def test_la_page_plans_donne_les_planches_de_chaque_prereglage():
    from porte.livrables import nom_plan
    from porte.planches import PLANCHES

    texte = (DEPOT / "docs" / "porte" / "plans.mdx").read_text("utf-8")
    assert "title: Plans" in texte
    for nom in PREREGLAGES:
        assert f"## {nom}" in texte
        for cle, (titre, reference) in PLANCHES.items():
            pdf = nom_plan(nom, cle)
            assert f"[{reference} {titre} (PDF)](pathname:///porte/{pdf})" in texte
            assert (DEPOT / "docs-site" / "static" / "porte" / pdf).is_file()


def test_la_page_integrer_la_porte_donne_la_fiche_de_chaque_prereglage():
    from porte.livrables import nom_fiche

    texte = (DEPOT / "docs" / "porte" / "integrer-la-porte.mdx").read_text("utf-8")
    assert "title: Intégrer la porte" in texte
    for nom in PREREGLAGES:
        json_ = nom_fiche(nom)
        assert f"(pathname:///porte/{json_})" in texte
        assert (DEPOT / "docs-site" / "static" / "porte" / json_).is_file()
    for sujet in ("## Le montage", "côté protégé", "12 V", "4 conducteurs", "## La consommation",
                  "## Le choix du transport", "SHA"):
        assert sujet in texte
    composant = (DEPOT / "docs-site" / "src" / "components" / "FicheIntegration.tsx").read_text("utf-8")
    for nom in PREREGLAGES:
        assert f"@site/static/porte/{nom_fiche(nom)}" in composant
