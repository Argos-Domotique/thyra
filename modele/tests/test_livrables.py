from pathlib import Path

from comparer_livrables import comparer_dossiers
from porte.livrables import ecrire_livrables, nom_csv, nom_fichier

RACINE = Path(__file__).resolve().parents[2]
COMMITES = RACINE / "docs-site" / "static" / "porte"


LIVRABLES = ["pieces-350x450.csv", "pieces-400x500.csv",
             "porte-350x450.glb", "porte-400x500.glb"]


def test_un_glb_et_un_csv_chiffre_par_prereglage(tmp_path):
    ecrits = ecrire_livrables(tmp_path)
    assert sorted(c.name for c in ecrits) == LIVRABLES
    assert sorted(c.name for c in tmp_path.iterdir()) == LIVRABLES
    assert nom_fichier("350 × 450") == "porte-350x450.glb"
    assert nom_csv("350 × 450") == "pieces-350x450.csv"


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
