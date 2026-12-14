"""Ce que la Release et le site servent : le programme compilé, découpé pour que
l’écrire ne touche pas à la mémoire permanente de la porte."""

import hashlib
import json
import subprocess
import sys

import pytest

from esp32 import avertir, emulateur, livrer

AMORCE, TABLE, PORTE = b"\x01" * 0x5000, b"\x02" * 0xC00, b"\x03" * 0x9010


@pytest.fixture
def construit(tmp_path):
    """Un dossier construit/ comme l’écrit ESP-IDF, en plus petit."""
    dossier = tmp_path / "construit"
    _construire(dossier, {"0x0": AMORCE, "0x8000": TABLE, "0x20000": PORTE})
    return dossier


def _construire(dossier, images):
    dossier.mkdir(exist_ok=True)
    noms = {debut: f"image-{debut}.bin" for debut in images}
    for debut, octets in images.items():
        (dossier / noms[debut]).write_bytes(octets)
    (dossier / "flasher_args.json").write_text(json.dumps(
        {"flash_files": noms, "extra_esptool_args": {"chip": "esp32s3"}}), "utf-8")


def test_la_livraison_dit_quoi_ecrire_et_ou(construit, tmp_path):
    livrer.livrer(construit, tmp_path / "livraison", "v0.1.0")
    manifeste = json.loads((tmp_path / "livraison" / "thyra-programme.json").read_text("utf-8"))
    assert manifeste["version"] == "v0.1.0"
    assert manifeste["puce"] == "ESP32-S3"
    assert [(f["nom"], f["adresse"]) for f in manifeste["fichiers"]] == [
        ("thyra-amorce.bin", 0), ("thyra-partitions.bin", 0x8000), ("thyra-porte.bin", 0x20000)]
    for fichier, octets in zip(manifeste["fichiers"], (AMORCE, TABLE, PORTE)):
        assert (tmp_path / "livraison" / fichier["nom"]).read_bytes() == octets
        assert fichier["taille"] == len(octets)
        assert fichier["md5"] == hashlib.md5(octets, usedforsecurity=False).hexdigest()


@pytest.mark.parametrize("images", [
    {"0x0": b"\0" * 0x9001, "0x8000": TABLE, "0x20000": PORTE},  # l’amorce déborde
    {"0x0": AMORCE, "0x8000": b"\0" * 0x1001, "0x20000": PORTE},  # la table aussi, d’un octet
    {"0x0": AMORCE, "0x8000": TABLE, "0x18FFC": PORTE},
    {"0x0": b"\xff" * 0x30000},  # une seule image, qui comblerait la zone
])
def test_une_image_qui_toucherait_a_la_memoire_permanente_n_est_pas_livree(tmp_path, images):
    _construire(tmp_path / "construit", images)
    with pytest.raises(livrer.Refus, match="memoire"):
        livrer.livrer(tmp_path / "construit", tmp_path / "livraison", "v0.1.0")
    assert not (tmp_path / "livraison").exists()


def test_la_memoire_permanente_reste_ou_les_cartes_installees_l_ont():
    """Recopié à la main : la déplacer ferait tout oublier aux portes déjà installées."""
    assert livrer.partitions()["memoire"] == (0x9000, 0x10000)
    assert (emulateur.DEBUT_MEMOIRE, emulateur.TAILLE_MEMOIRE) == (0x9000, 0x10000)


NOTES = "## Pourquoi\n\nLa carte n’a pas de programme.\n\n## Ce qu’on peut faire maintenant\n\n- L’installer.\n"


def test_les_notes_de_release_s_ouvrent_sur_l_avertissement():
    avertie = avertir.avertir(NOTES)
    assert "jamais été essayé sur une vraie porte" in avertie.splitlines()[0]
    assert avertie.endswith("\n\n" + NOTES)  # une ligne vide avant « ## Pourquoi »
    assert avertir.avertir(avertie) == avertie


def test_l_avertissement_se_met_en_ligne_de_commande():
    sortie = subprocess.run([sys.executable, avertir.__file__], input=NOTES, capture_output=True,
                            text=True, encoding="utf-8", check=True).stdout
    assert sortie == avertir.avertir(NOTES)
