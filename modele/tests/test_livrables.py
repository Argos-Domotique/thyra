from pathlib import Path

from comparer_livrables import comparer_dossiers
from porte.livrables import (ecrire_livrables, nom_apercu_plan, nom_csv, nom_fiche, nom_fichier,
                              nom_notice, nom_notice_pdf, nom_plan)
from porte.notice import ETAPES, ETAPES_COMMANDEE, ETAPES_NUE
from porte.planches import PLANCHES

RACINE = Path(__file__).resolve().parents[2]
COMMITES = RACINE / "docs-site" / "static" / "porte"


LIVRABLES = sorted(["catalogue.glb", "catalogue.json",
                    "cartes-commandees.glb", "cartes-nues.glb", "cartes-comparees.json",
                    "pieces-350x450-commandee.csv", "pieces-400x500-commandee.csv",
                    "pieces-350x450-nue.csv", "pieces-400x500-nue.csv",
                    "pieces-350x450.csv", "pieces-400x500.csv",
                    "porte-350x450.glb", "porte-400x500.glb",
                    "integration-350x450.json", "integration-400x500.json"]
                   + [f"plan-{p}-{planche}.{ext}" for p in ("350x450", "400x500")
                      for planche in PLANCHES
                      for ext in ("pdf", "svg")]
                   + [f"notice-{p}.{ext}" for p in ("350x450", "400x500") for ext in ("json", "pdf")]
                   + [f"notice-{p}-mur.svg" for p in ("350x450", "400x500")]
                   + [f"notice-{p}-{n:02d}-{k}.svg" for p in ("350x450", "400x500")
                      for n, etape in enumerate(ETAPES, 1)
                      for k in range(1, len(etape.sous_etapes) + 1)]
                   + [f"notice-{p}-14-{facon}-{k}.svg" for p in ("350x450", "400x500")
                      for facon, etapes in (("nue", ETAPES_NUE), ("commandee", ETAPES_COMMANDEE))
                      for k in range(1, len(etapes[13].sous_etapes) + 1)])


def test_un_glb_un_csv_chiffre_six_plans_et_leurs_apercus_une_fiche_et_une_notice_par_prereglage_et_le_catalogue(tmp_path):
    ecrits = ecrire_livrables(tmp_path)
    assert sorted(c.name for c in ecrits) == LIVRABLES
    assert sorted(c.name for c in tmp_path.iterdir()) == LIVRABLES
    assert nom_fichier("350 × 450") == "porte-350x450.glb"
    assert nom_csv("350 × 450") == "pieces-350x450.csv"
    assert nom_plan("350 × 450", "1-ensemble") == "plan-350x450-1-ensemble.pdf"
    assert nom_apercu_plan("350 × 450", "1-ensemble") == "plan-350x450-1-ensemble.svg"
    assert nom_fiche("350 × 450") == "integration-350x450.json"
    assert nom_notice("350 × 450") == "notice-350x450.json"
    assert nom_notice_pdf("350 × 450") == "notice-350x450.pdf"
    assert len(PLANCHES) == 6


def test_deux_generations_donnent_les_memes_octets(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    ecrire_livrables(a)
    ecrire_livrables(b)
    for fichier in a.iterdir():
        assert fichier.read_bytes() == (b / fichier.name).read_bytes()


def test_les_livrables_commites_correspondent_au_modele(tmp_path):
    """Le même contrôle que la CI : régénérer puis comparer à
    docs-site/static/porte/."""
    ecrire_livrables(tmp_path)
    assert comparer_dossiers(COMMITES, tmp_path) == []
