import re
from pathlib import Path

import pytest

from parametres import PREREGLAGES
from porte.livrables import nom_csv, nom_fiche

DEPOT = Path(__file__).resolve().parents[2]
PAGE = DEPOT / "docs" / "porte" / "liste-des-pieces.mdx"
PORTE = DEPOT / "docs" / "porte"


def test_la_page_montre_la_liste_chiffree_de_chaque_prereglage():
    texte = PAGE.read_text("utf-8")
    assert "title: Liste des pièces chiffrée" in texte
    for nom in PREREGLAGES:
        csv = nom_csv(nom)
        assert f"## {nom}" in texte
        assert f'<TableauPieces src="/porte/{csv}" ' in texte
        assert f"(pathname:///porte/{csv})" in texte
        assert (DEPOT / "docs-site" / "static" / "porte" / csv).is_file()
    assert "relevés à la main" in texte and "Le total est daté" in texte


def test_la_page_dit_que_tout_s_achete_quincaillerie_et_outillage_compris():
    texte = PAGE.read_text("utf-8")
    for sujet in ("liste d’achat complète", "**La quincaillerie**", "**L’outillage**",
                  "n’entre pas dans le prix", "lien vers l’article",
                  "Aucune pièce n’est à imprimer en 3D", "sans lien"):
        assert sujet in texte
    composant = (DEPOT / "docs-site" / "src" / "components" / "TableauPieces.tsx").read_text("utf-8")
    for colonne in ("l.lien", "QUINCAILLERIE", "OUTILLAGE", "signalement"):
        assert colonne in composant


def test_la_page_plans_montre_un_apercu_de_chaque_planche_et_son_pdf():
    """Retour des tests humains (#10, ticket #22) : chaque plan se voit dans la
    page (son aperçu SVG, la même page que le PDF), s’agrandit, et mène à son
    PDF ; plus seulement des liens."""
    from porte.livrables import nom_apercu_plan, nom_plan
    from porte.planches import PLANCHES

    texte = (DEPOT / "docs" / "porte" / "plans.mdx").read_text("utf-8")
    assert "title: Plans" in texte
    assert "import ApercusPlans from '@site/src/components/ApercusPlans';" in texte
    statique = DEPOT / "docs-site" / "static" / "porte"
    for nom in PREREGLAGES:
        suffixe = nom.replace(" × ", "x")
        assert f"## {nom}" in texte
        assert f'<ApercusPlans prereglage="{suffixe}" nom="{nom}" />' in texte
        for cle in PLANCHES:
            for fichier in (nom_plan(nom, cle), nom_apercu_plan(nom, cle)):
                assert fichier.startswith(f"plan-{suffixe}-{cle}.")
                assert (statique / fichier).is_file(), fichier
    composant = (DEPOT / "docs-site" / "src" / "components" / "ApercusPlans.tsx").read_text("utf-8")
    for cle, (titre, reference) in PLANCHES.items():
        assert f"{{cle: '{cle}', reference: '{reference}', titre: '{titre}'}}" in composant
    assert "plan-${prereglage}-${p.cle}.svg" in composant
    assert "plan-${prereglage}-${p.cle}.pdf" in composant
    for libelle in ("Agrandir", "Ouvrir le PDF", "showModal"):
        assert libelle in composant, libelle


# Retour des tests humains (#10, ticket #22) : le site s’adresse au
# propriétaire. Aucune page de « La porte » ne garde de bloc pour le
# développeur (régénérer un livrable, d’où viennent les données, fichiers
# source, CI) ; cette information vit dans les README du dépôt.


def test_aucune_page_de_la_porte_n_a_de_bloc_pour_le_developpeur():
    for page in PORTE.glob("*.mdx"):
        nom = page.stem
        texte = page.read_text("utf-8")
        corps = texte.split("---", 2)[2]
        corps = "\n".join(l for l in corps.splitlines() if not l.startswith("import "))
        for motif in (r"<summary>[^<]*(Régénérer|régénérer|D’où vien|Changer)",
                      r"```(bash|sh)", r"freecadcmd", r"generer\.py", r"\.py\b", r"\.yaml\b",
                      r"(?<![/\w-])(modele|electronique|api|docs-site)/", r"\bCI\b",
                      r"`(essai|firmware|conception)-porte`"):
            assert not re.search(motif, corps), f"{nom}.mdx : « {motif} »"


def test_les_fiches_d_integration_sont_publiees_sans_page_a_elles():
    """Ticket #23 : la fiche d’intégration de chaque préréglage reste publiée
    sous docs-site/static/porte/ pour les dépôts qui l’épinglent, mais aucune
    page du site ne lui est consacrée (« Intégrer la porte » est retirée)."""
    for nom in PREREGLAGES:
        assert (DEPOT / "docs-site" / "static" / "porte" / nom_fiche(nom)).is_file()
    pages = {p.stem for p in PORTE.glob("*.mdx")}
    assert not pages & {"integrer-la-porte", "exemple-alektor"}
    for page in [*PORTE.glob("*.mdx"), DEPOT / "docs-site" / "src" / "pages" / "index.tsx"]:
        texte = page.read_text("utf-8")
        for cible in ("integrer-la-porte", "exemple-alektor"):
            assert cible not in texte, (page.name, cible)



def _position(page: Path) -> int:
    for ligne in page.read_text("utf-8").splitlines():
        if ligne.startswith("sidebar_position:"):
            return int(ligne.split(":")[1])
    raise AssertionError(f"{page.name} n’a pas de sidebar_position")


def test_la_presentation_ouvre_la_section_la_porte():
    pages = sorted(PORTE.glob("*.mdx"), key=_position)
    assert pages[0].name == "presentation.mdx"
    texte = pages[0].read_text("utf-8")
    assert "title: Présentation" in texte
    assert "autonome" in texte
    for autre in pages[1:]:
        assert f"](./{autre.stem})" in texte, f"la présentation ne mène pas à {autre.stem}"
    sidebars = (DEPOT / "docs-site" / "sidebars.ts").read_text("utf-8")
    assert "dirName: 'porte'" in sidebars
    config = (DEPOT / "docs-site" / "docusaurus.config.ts").read_text("utf-8")
    assert "label: 'La porte'" in config


def test_aucune_page_du_site_ne_parle_du_poulailler():
    """Le produit est générique (ticket #23) : aucune page de la porte, aucun
    composant du site ni l’accueil ne nomme le poulailler ni alektor. Les
    composants peuvent citer alektor en commentaire (code copié de lui)."""
    composants = DEPOT / "docs-site" / "src" / "components"
    sources = [*PORTE.glob("*.mdx"), DEPOT / "docs-site" / "src" / "pages" / "index.tsx",
               *composants.glob("*.tsx"), *composants.glob("*.ts"), *composants.glob("*.mjs")]
    for page in sources:
        texte = page.read_text("utf-8").lower()
        if page.suffix != ".mdx":
            # Hors commentaires : ce que le site affiche.
            texte = re.sub(r"/\*.*?\*/", "", texte, flags=re.S)
            texte = re.sub(r"(?m)^\s*//.*$", "", texte)
        for mot in ("poulailler", "poule", "préau", "trappe", "alektor"):
            assert mot not in texte, f"{page.name} parle de « {mot} »"


def test_les_pages_decrivent_la_fermeture_du_rangement_et_le_support_du_boitier():
    """Vue 3D et Plans nomment les pièces qui ferment la zone de rangement
    derrière le vantail et celle qui fixe le boîtier au cadre."""
    for page in ("vue-3d.mdx", "plans.mdx"):
        texte = (PORTE / page).read_text("utf-8")
        for piece in ("cloison arrière", "couvre-joint", "support du boîtier"):
            assert piece in texte.lower(), (page, piece)


def test_la_page_monter_la_porte_donne_la_notice_de_chaque_prereglage():
    from porte.livrables import nom_notice, nom_notice_pdf
    from porte.notice import ETAPES, nom_image

    page = PORTE / "monter-la-porte.mdx"
    texte = page.read_text("utf-8")
    assert "title: Monter la porte" in texte
    for composant in ("<Ouverture />", "<Etapes />", "<TelechargerNotice />"):
        assert composant in texte
    statique = DEPOT / "docs-site" / "static" / "porte"
    composant = (DEPOT / "docs-site" / "src" / "components" / "NoticeMontage.tsx").read_text("utf-8")
    for nom in PREREGLAGES:
        assert f"@site/static/porte/{nom_notice(nom)}" in composant
        assert (statique / nom_notice_pdf(nom)).is_file()
        for numero, etape in enumerate(ETAPES, 1):
            for sous in range(1, len(etape.sous_etapes) + 1):
                assert (statique / nom_image(nom, numero, sous)).is_file()
    assert "/porte/${sous.image}" in composant
    assert "notice-${suffixe(n)}.pdf" in composant  # le PDF de chaque préréglage
    pages = sorted(PORTE.glob("*.mdx"), key=_position)
    assert pages[-1] == page  # la dernière page


def test_la_page_monter_la_porte_n_a_que_l_ouverture_les_etapes_et_le_pdf():
    """Ticket #25 (retour des tests humains #10) : la page garde la cote de
    l’ouverture et son dessin, puis les étapes, puis le téléchargement du
    PDF ; ni introduction, ni débits, perçages, pliages (sur les Plans), ni
    réglages à part (ils sont la dernière étape), ni notice JSON."""
    texte = (PORTE / "monter-la-porte.mdx").read_text("utf-8")
    corps = texte.split("---", 2)[2]
    titres = re.findall(r"(?m)^#+ .*$", corps)
    assert titres == ["# Monter la porte", "## L’ouverture du mur", "## Les étapes",
                      "## Télécharger la notice"]
    assert corps.index("<Ouverture />") < corps.index("<Etapes />") < corps.index("<TelechargerNotice />")
    for absent in ("La notice illustrée", "Découpes et débits", "Perçages", "Pliages", "Réglages",
                   "À trancher", "Engrènement", "<details>", ".json", "<Debit", "<PercagesEtPliages",
                   "<Reglages", "miroir", "vignette"):
        assert absent not in corps, absent
    composant = (DEPOT / "docs-site" / "src" / "components" / "NoticeMontage.tsx").read_text("utf-8")
    for retire in ("export function Debit", "export function PercagesEtPliages",
                   "export function Reglages", "retrait_montant_mm", "trous_fixation"):
        assert retire not in composant, retire


def test_la_page_monter_la_porte_part_d_un_mur_deja_perce():
    """La notice donne la cote de l’ouverture à préparer dans le mur, avec son
    dessin coté, avant les étapes ; la pose part de ce mur."""
    from porte.notice import nom_image_mur

    texte = (PORTE / "monter-la-porte.mdx").read_text("utf-8")
    assert "## L’ouverture du mur" in texte
    assert "<Ouverture />" in texte
    assert "mur déjà percé" in texte
    composant = (DEPOT / "docs-site" / "src" / "components" / "NoticeMontage.tsx").read_text("utf-8")
    assert "export function Ouverture()" in composant
    assert "/porte/${o.image}" in composant
    for cle in ("largeur_mm", "hauteur_mm", "mur_plein_mm"):
        assert cle in composant, cle
    statique = DEPOT / "docs-site" / "static" / "porte"
    for nom in PREREGLAGES:
        assert (statique / nom_image_mur(nom)).is_file()


def test_la_notice_se_suit_une_etape_a_la_fois_avec_des_boutons():
    """Comme le guide de montage d’alektor : une seule sous-étape à l’écran
    par préréglage, et des boutons Précédent / Suivant au-dessus de l’image,
    qui ne bougent pas d’une sous-étape à l’autre et ne font pas défiler la
    page."""
    composant = (DEPOT / "docs-site" / "src" / "components" / "NoticeMontage.tsx").read_text("utf-8")
    assert "n.etapes.map((e) => <EtapeNotice" not in composant  # plus toutes les étapes d’un coup
    assert "<EtapeNotice etape={etape} sous={sous} />" in composant
    assert "sous_etapes" in composant and "sous.image" in composant  # une image par sous-étape
    assert "useState" in composant
    for libelle in ("Précédent", "Suivant", "Étape précédente", "Étape suivante"):
        assert libelle in composant, libelle
    assert "disabled={indice <= 0}" in composant
    assert "disabled={indice >= derniere}" in composant
    assert "aria-live" in composant
    assert "scrollIntoView" not in composant and "scrollTo" not in composant


def test_la_liste_d_achat_montre_le_repere_que_cite_la_notice():
    composant = (DEPOT / "docs-site" / "src" / "components" / "TableauPieces.tsx").read_text("utf-8")
    assert "titre: 'Repère'" in composant and "l.reference" in composant


# Retour des tests humains (#10, ticket #17) : les pages de « La porte » étaient
# trop chargées en texte. Le détail technique (d’où viennent les données,
# régénérer, ce qui reste à trancher) va dans des blocs repliés `<details>` ;
# le texte visible reste court, en phrases et puces brèves.
MOTS_VISIBLES_MAX = 300
MOTS_PAR_BLOC_MAX = 45


def _blocs_visibles(page: Path) -> list[str]:
    """Paragraphes, puces et lignes de tableau visibles sans rien déplier :
    hors en-tête, imports, code, composants et blocs `<details>`."""
    texte = page.read_text("utf-8").split("---", 2)[2]
    blocs, courant, dans_code, dans_details = [], [], False, 0
    for ligne in texte.splitlines():
        brute = ligne.strip()
        if brute.startswith("```"):
            dans_code = not dans_code
            continue
        dans_details += brute.count("<details") - brute.count("</details>")
        if dans_code or dans_details or "</details>" in brute or brute.startswith(("import ", "<", "#", ":::")):
            brute = ""
        if brute.startswith(("- ", "| ")) or not brute:
            if courant:
                blocs.append(" ".join(courant))
            courant = [brute] if brute else []
        else:
            courant.append(brute)
    if courant:
        blocs.append(" ".join(courant))
    return [b for b in blocs if b and not set(b) <= set("|- ")]


def _mots(texte: str) -> int:
    texte = re.sub(r"\]\([^)]*\)", "]", texte)  # l’adresse d’un lien ne se lit pas
    return len(re.findall(r"[\wÀ-ÿ’'-]+", texte))


def test_les_pages_de_la_porte_restent_courtes_a_lire():
    for page in sorted(PORTE.glob("*.mdx")):
        blocs = _blocs_visibles(page)
        total = sum(_mots(b) for b in blocs)
        assert total <= MOTS_VISIBLES_MAX, f"{page.name} : {total} mots visibles"
        for bloc in blocs:
            assert _mots(bloc) <= MOTS_PAR_BLOC_MAX, f"{page.name} : bloc trop long : {bloc[:80]}…"


# Ticket #19 (user story 18) : chaque pièce en 3D, un catalogue de quincaillerie.
CATALOGUE = PORTE / "catalogue-de-quincaillerie.mdx"


def test_la_liste_des_pieces_ouvre_chaque_piece_en_3d():
    """Chaque ligne Pièces a un bouton qui isole sa pièce dans la vue 3D du
    préréglage ; chaque repère de quincaillerie mène à sa fiche."""
    from porte.livrables import nom_fichier

    texte = PAGE.read_text("utf-8")
    for nom in PREREGLAGES:
        assert f'<TableauPieces src="/porte/{nom_csv(nom)}" modele="/porte/{nom_fichier(nom)}" />' in texte
    assert "Voir en 3D" in texte and "](./catalogue-de-quincaillerie)" in texte
    composant = (DEPOT / "docs-site" / "src" / "components" / "TableauPieces.tsx").read_text("utf-8")
    assert "Voir en 3D" in composant and "<Apercu3D" in composant
    for cle in ("designation", "section", "materiau", "longueur_mm"):
        assert f"d.{cle}" in composant, cle
    assert "/docs/porte/catalogue-de-quincaillerie#fiche-" in composant


def test_le_catalogue_de_quincaillerie_donne_une_fiche_par_article():
    texte = CATALOGUE.read_text("utf-8")
    assert "title: Catalogue de quincaillerie" in texte
    assert "<CatalogueQuincaillerie />" in texte
    for sujet in ("cotes", "matière", "norme", "à l’unité"):
        assert sujet in texte.lower(), sujet
    assert "(pathname:///porte/catalogue.json)" in texte
    assert (DEPOT / "docs-site" / "static" / "porte" / "catalogue.json").is_file()
    composant = (DEPOT / "docs-site" / "src" / "components" / "CatalogueQuincaillerie.tsx").read_text("utf-8")
    assert "@site/static/porte/catalogue.json" in composant
    assert "/porte/catalogue.glb" in composant
    for cle in ("f.cotes", "f.matiere", "f.norme", "f.recherche", "f.lien", "`fiche-${f.reference}`"):
        assert cle in composant, cle
    assert "<Apercu3D" in composant
    pages = sorted(PORTE.glob("*.mdx"), key=_position)
    assert pages.index(CATALOGUE) == pages.index(PAGE) + 1  # juste après la liste des pièces


# Ticket #26 (retour des tests humains #10) : sous l’image de chaque sous-étape,
# chaque pièce et chaque article de visserie cités se voient en 3D, d’emblée,
# et leur nom mène à leur page d’achat.
COMPOSANTS = DEPOT / "docs-site" / "src" / "components"
STATIQUE = DEPOT / "docs-site" / "static" / "porte"


def _sous_etapes(nom):
    import json

    from porte.livrables import nom_notice

    notice = json.loads((STATIQUE / nom_notice(nom)).read_text("utf-8"))
    return [s for e in notice["etapes"] for s in e["sous_etapes"]]


def _extras_des_noeuds(fichier):
    from lecture_glb import lire

    document = lire((STATIQUE / fichier).read_bytes())[0]
    return [n["extras"] for n in document["nodes"] if "mesh" in n and "extras" in n]


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_chaque_piece_et_article_cites_par_la_notice_ont_leur_vue_3d_et_leur_achat(nom):
    """Le site trouve la pièce d’une sous-étape dans la vue 3D du préréglage
    par sa désignation et sa section, l’article de visserie dans le catalogue
    3D par son repère ; il trouve leur lien d’achat dans la liste d’achat par
    leur repère (une équerre, découpée dans la cornière : celui de la
    cornière ; le couvercle, fourni avec la boîte : celui de la boîte). Une
    ligne sans lien le signale, son nom reste du texte."""
    import csv

    from porte.livrables import nom_fichier

    pieces_3d = {(d["designation"], d["section"]) for d in _extras_des_noeuds(nom_fichier(nom))}
    articles_3d = {d["reference"] for d in _extras_des_noeuds("catalogue.glb")}
    with (STATIQUE / nom_csv(nom)).open(encoding="utf-8", newline="") as f:
        lignes = list(csv.DictReader(f, delimiter=";"))
    par_reference = {}
    for l in lignes:
        if l["reference"]:
            par_reference.setdefault(l["reference"], []).append(l)
    designations = {l["designation"] for l in lignes}
    citees = 0
    for sous in _sous_etapes(nom):
        for p in sous["pieces"]:
            citees += 1
            assert (p["designation"], p["section"]) in pieces_3d, p["designation"]
            if p.get("fournie_avec"):
                assert p["fournie_avec"] in designations, p["designation"]
            for r in p.get("references", []):
                assert r in par_reference, (p["designation"], r)
                assert all(l["lien"] or l["signalement"] for l in par_reference[r]), r
        for q in sous["quincaillerie"]:
            citees += 1
            assert q["reference"] in articles_3d, q["reference"]
            assert any(l["lien"] for l in par_reference[q["reference"]]), q["reference"]
    assert citees > 40


def test_la_notice_montre_chaque_piece_citee_en_3d_d_emblee_et_lie_son_achat():
    """Les vues sont affichées sans clic (pas de bouton « Voir en 3D »), la
    pièce seule, tournées à la souris ; elles partagent un seul contexte WebGL
    et chaque .glb est lu une fois ; rien ne tourne seul."""
    notice = (COMPOSANTS / "NoticeMontage.tsx").read_text("utf-8")
    assert "<VuePiece" in notice and "Voir en 3D" not in notice
    assert "d.designation === p.designation && d.section === p.section" in notice
    assert "d.reference === q.reference" in notice
    assert "/porte/catalogue.glb" in notice and "/porte/porte-${suffixe(notice)}.glb" in notice
    assert "/porte/pieces-${suffixe(notice)}.csv" in notice and "ligne.lien" in notice
    assert "fournie_avec" in notice
    vue = (COMPOSANTS / "VuePiece.tsx").read_text("utf-8")
    assert vue.count("new THREE.WebGLRenderer") == 1 and "renduPartage" in vue
    assert "drawImage" in vue and "chargerGlbUneFois" in vue
    for anime in ("setAnimationLoop", "autoRotate", "requestAnimationFrame"):
        assert anime not in vue, anime
    assert "enableZoom = false" in vue  # la molette fait défiler la page
    assert "Pas de vue 3D pour cette pièce." in vue


# Tickets #38 et #39 (user stories 15, 16, 20, 21) : câbler ses cartes ou les commander.
CARTES = PORTE / "cartes-electroniques.mdx"


def test_la_page_des_cartes_compare_les_trois_facons_et_mene_a_la_commande():
    texte = CARTES.read_text("utf-8")
    for composant in ("<ComparerCartes />", '<DevisCartes facon="nue" />', '<FichiersCartes facon="nue" />',
                      '<DevisCartes facon="commandee" />', '<FichiersCartes facon="commandee" />'):
        assert composant in texte
    assert "Jamais essayés" in texte
    # Les gestes sont dans le tutoriel (ticket #40, test_tutoriel_commande.py).
    texte += (DEPOT / "docs-site" / "src" / "components" / "commanderCartes.json").read_text("utf-8")
    # Le fabricant ne dit qu’après paiement s’il soude les supercondensateurs : la
    # page dit alors quoi faire.
    assert "refuse les supercondensateurs" in texte and "C2891382" in texte
    for geste in ("Instant Quote", "PCB Assembly", "Economic", "Both Sides", "Standard", "HASL", "My Inventory", "BOM", "CPL", "DDP"):
        assert geste in texte
    assert "](./cartes-electroniques)" in (PORTE / "presentation.mdx").read_text("utf-8")


def test_la_liste_des_pieces_donne_les_trois_facons_par_prereglage():
    texte = (PORTE / "liste-des-pieces.mdx").read_text("utf-8")
    for nom in ("350x450", "400x500"):
        assert f'src="/porte/pieces-{nom}.csv"' in texte
        assert f'src="/porte/pieces-{nom}-nue.csv"' in texte
        assert f'src="/porte/pieces-{nom}-commandee.csv"' in texte
