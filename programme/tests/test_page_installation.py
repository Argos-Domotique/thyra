"""La page « Installer et régler le programme » du site. Son bouton est essayé face
à la puce émulée (``test_installation.py``)."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

DEPOT = Path(__file__).resolve().parents[2]
PAGE = DEPOT / "docs" / "porte" / "installer-le-programme.mdx"  # docs/porte/ : la section « La porte »
ECRIRE = DEPOT / "docs-site" / "src" / "components" / "ecrireProgramme.mjs"


def test_la_page_previent_avant_de_proposer_l_installation():
    texte = PAGE.read_text("utf-8")
    assert "title: Installer et régler le programme\n" in texte
    avertissement = texte.index("n’a jamais été essayé sur une vraie porte")
    assert texte.index(":::warning") < avertissement < texte.index("<InstallerProgramme />")


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
@pytest.mark.parametrize("navigateur, attendu", [("{serial: {}}", "true"), ("{}", "false"), ("undefined", "false")])
def test_seul_un_navigateur_qui_parle_aux_ports_serie_propose_l_installation(navigateur, attendu):
    script = f"import {{saitInstaller}} from {json.dumps(ECRIRE.as_uri())}; console.log(saitInstaller({navigateur}))"
    sortie = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    assert sortie.stdout.strip() == attendu
