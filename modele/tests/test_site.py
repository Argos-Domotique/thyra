"""Ticket #35 : le site du propriétaire se réduit à l’accueil, « La porte » et
le glossaire, sous un logo propre à Thyra."""

import re
from pathlib import Path

import pytest

from parametres import PREREGLAGES

DEPOT = Path(__file__).resolve().parents[2]
SITE = DEPOT / "docs-site"
CONFIG = SITE / "docusaurus.config.ts"
COMPOSANTS = SITE / "src" / "components"
# Retirées du site, gardées dans le dépôt : les outils du projet s’en servent.
RETIREES = ("features", "changelog", "feuille-de-route", "bugs", "adr")


def _pages_publiees() -> list[Path]:
    return [DEPOT / "docs" / "glossaire.md", *sorted((DEPOT / "docs" / "porte").glob("*.mdx"))]


def test_le_menu_se_reduit_a_l_accueil_la_porte_le_glossaire_et_github():
    config = CONFIG.read_text("utf-8")
    menu = config[config.index("navbar: {"):config.index("footer: {")]
    assert re.findall(r"label: '([^']+)'", menu) == ["Accueil", "La porte", "Glossaire", "GitHub"]
    sidebars = (SITE / "sidebars.ts").read_text("utf-8")
    assert re.findall(r"(\w+Sidebar):", sidebars) == ["porteSidebar"]


def test_seuls_la_porte_et_le_glossaire_sont_publies():
    """Une liste de ce qui est publié, pas de ce qui ne l’est pas : une page
    ajoutée sous docs/ (par le pack, par un générateur) n’arrive pas sur le
    site sans qu’on le décide."""
    config = CONFIG.read_text("utf-8")
    inclus = re.search(r"\binclude: \[([^\]]*)\]", config)
    assert inclus and re.findall(r"'([^']+)'", inclus[1]) == ["porte/**/*.{md,mdx}", "glossaire.md"]


def test_les_fichiers_des_pages_retirees_restent_dans_le_depot():
    for dossier in RETIREES:
        pages = [p for p in (DEPOT / "docs" / dossier).iterdir() if p.suffix in (".md", ".mdx")]
        assert pages, dossier


def test_aucune_page_publiee_ne_mene_a_une_page_retiree():
    """Et le build échoue sur tout lien interne mort (onBrokenLinks)."""
    cible = re.compile(rf"(?:\]\(|(?:to|href)=[\"'{{`]+)[^)\"'`\s]*(?:{'|'.join(RETIREES)}|contexte)\b")
    for page in [*_pages_publiees(), SITE / "src" / "pages" / "index.tsx"]:
        trouve = cible.search(page.read_text("utf-8"))
        assert not trouve, (page.name, trouve and trouve[0])
    assert "onBrokenLinks: 'throw'" in CONFIG.read_text("utf-8")


def test_le_site_a_le_logo_et_le_favicon_de_thyra():
    config = CONFIG.read_text("utf-8")
    assert "favicon: 'img/thyra.svg'" in config
    assert re.search(r"logo: \{\s*alt: 'Thyra',\s*src: 'img/thyra\.svg',\s*\}", config)
    logo = (SITE / "static" / "img" / "thyra.svg").read_text("utf-8")
    assert logo.startswith("<svg") and ">Thyra</title>" in logo


def test_les_couleurs_du_theme_portent_le_nom_du_projet():
    sources = [f for f in (SITE / "src").rglob("*") if f.suffix in (".css", ".ts", ".tsx", ".mjs", ".cjs", ".json")]
    sources += [CONFIG, SITE / "sidebars.ts", *(SITE / "scripts").glob("*.mjs")]
    assert [f.name for f in sources if "bbass" in f.read_text("utf-8").lower()] == []
    definies = set(re.findall(r"(?m)^\s*(--thyra-[\w-]+):", (SITE / "src" / "css" / "custom.css").read_text("utf-8")))
    utilisees = {v for f in sources if f.suffix == ".css"
                 for v in re.findall(r"var\((--thyra-[\w-]+)", f.read_text("utf-8"))}
    assert utilisees and utilisees <= definies


def test_voir_en_3d_ne_montre_qu_un_exemplaire():
    """Les deux capteurs à leur écart réel se voyaient minuscules : la fenêtre
    copie un seul nœud et cadre sur lui."""
    apercu = (COMPOSANTS / "Apercu3D.tsx").read_text("utf-8")
    assert "cadrer(vue, copie," in apercu
    assert "gardes" not in apercu and "new THREE.Group()" not in apercu


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_la_planche_des_positions_de_pose_cote_les_vis_que_plans_disait_sans_cote(nom):
    from porte.livrables import nom_apercu_plan

    plans = (DEPOT / "docs" / "porte" / "plans.mdx").read_text("utf-8")
    assert "pas encore coté" not in plans
    planche = (SITE / "static" / "porte" / nom_apercu_plan(nom, "5-pose")).read_text("utf-8")
    textes = " ".join(re.findall(r"<text[^>]*>([^<]*)", planche)).lower()
    for fixations in ("dans le support du boîtier et le u,", "et la cloison,",
                      "dans le couvre-joint et le u,", "dans la platine et la boîte,"):
        assert fixations in textes, fixations
