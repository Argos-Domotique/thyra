"""Le site et le README n’annoncent que le transport servi : Modbus (ADR 0005)."""

import re
from pathlib import Path

import pytest

DEPOT = Path(__file__).resolve().parents[2]
PAGES = [DEPOT / "README.md", *sorted((DEPOT / "docs" / "porte").glob("*.md*")),
         *sorted((DEPOT / "docs-site" / "src").rglob("*.tsx"))]
ANNONCES = [*sorted((DEPOT / "docs-site" / "static").rglob("*.json")),
            *sorted((DEPOT / "docs-site" / "static" / "electronique").glob("*.svg"))]


@pytest.mark.parametrize("chemin", PAGES + ANNONCES, ids=lambda p: str(p.relative_to(DEPOT)))
def test_aucune_page_n_annonce_le_http(chemin):
    trouves = re.findall(r"\bHTTP\b|OpenAPI|openapi|[Ww]ebhook", chemin.read_text("utf-8"))
    assert trouves == []
