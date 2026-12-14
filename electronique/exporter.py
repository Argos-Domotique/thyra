"""Exporte le schéma en PDF et en SVG avec ``kicad-cli``, ou vérifie l’export commité.

    python3 electronique/exporter.py             # écrit les exports
    python3 electronique/exporter.py --verifier  # échoue s’ils ne correspondent plus

Les exports vont dans ``docs-site/static/electronique/`` (``schema-electronique.pdf``
et ``.svg``). ``kicad-cli`` vient du système s’il y est, sinon de l’image
Docker officielle ``kicad/kicad``, à la même version que la CI : deux exports
du même schéma sont alors identiques octet pour octet, une fois retirée la date
que KiCad écrit dans chacun (``normaliser_pdf``, ``normaliser_svg``).
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parent
SCHEMA = ICI / "thyra.kicad_sch"
LIVRABLES = DEPOT / "docs-site" / "static" / "electronique"
NOM = "schema-electronique"
IMAGE_KICAD = "kicad/kicad:10.0.8"

_DATE_PDF = re.compile(rb"/CreationDate \(D:[0-9:+\-Z']*\)")
_DATE_SVG = re.compile(r"(<title>SVG Image created as [^<]*?) date [^<]*</title>")


def normaliser_pdf(contenu: bytes) -> bytes:
    """Remplace la date de création par des zéros, à longueur égale : la table
    des renvois (xref) du PDF reste juste."""
    return _DATE_PDF.sub(lambda m: re.sub(rb"[0-9]", b"0", m.group(0)), contenu)


def normaliser_svg(contenu: str) -> str:
    """Retire la date du titre du SVG."""
    return _DATE_SVG.sub(r"\1</title>", contenu)


def _kicad_cli(sortie: Path, arguments: list[str], docker: bool = False) -> None:
    """Lance kicad-cli. ``{depot}`` et ``{sortie}`` dans les arguments désignent
    le dépôt et le dossier de sortie, montés en /w et /out sous Docker."""
    if shutil.which("kicad-cli") and not docker:
        commande = ["kicad-cli", *[a.format(depot=DEPOT, sortie=sortie) for a in arguments]]
    else:
        commande = ["docker", "run", "--rm", "--platform", "linux/amd64", "--user", "root",
                    "-v", f"{DEPOT}:/w:ro", "-v", f"{sortie}:/out", "-w", "/w", IMAGE_KICAD,
                    "kicad-cli", *[a.format(depot="/w", sortie="/out") for a in arguments]]
    subprocess.run(commande, check=True, stdout=subprocess.DEVNULL)


_SOURCE = "{depot}/" + str(SCHEMA.relative_to(DEPOT))


def exporter(docker: bool = False) -> dict[str, bytes]:
    """Les exports du schéma, normalisés : nom de fichier → contenu."""
    with tempfile.TemporaryDirectory() as tmp:
        sortie = Path(tmp)
        _kicad_cli(sortie, ["sch", "export", "pdf", "-o", f"{{sortie}}/{NOM}.pdf", _SOURCE], docker)
        _kicad_cli(sortie, ["sch", "export", "svg", "-o", "{sortie}", _SOURCE], docker)
        pdf = normaliser_pdf((sortie / f"{NOM}.pdf").read_bytes())
        svg = normaliser_svg((sortie / f"{SCHEMA.stem}.svg").read_text("utf-8"))
    return {f"{NOM}.pdf": pdf, f"{NOM}.svg": svg.encode("utf-8")}


def verifier_erc(docker: bool = False) -> None:
    """Échoue sur la moindre violation des règles électriques de KiCad."""
    with tempfile.TemporaryDirectory() as tmp:
        _kicad_cli(Path(tmp), ["sch", "erc", "--severity-all", "--exit-code-violations",
                               "-o", "{sortie}/erc.rpt", _SOURCE], docker)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verifier", action="store_true",
                        help="compare aux exports commités au lieu de les écrire")
    parser.add_argument("--docker", action="store_true", help="kicad-cli de l’image Docker même s’il est installé")
    args = parser.parse_args(argv)
    exports = exporter(args.docker)
    if not args.verifier:
        LIVRABLES.mkdir(parents=True, exist_ok=True)
        for nom, contenu in exports.items():
            (LIVRABLES / nom).write_bytes(contenu)
            print((LIVRABLES / nom).relative_to(DEPOT))
        return 0
    verifier_erc(args.docker)
    differents = [nom for nom, contenu in exports.items()
                  if not (LIVRABLES / nom).is_file() or (LIVRABLES / nom).read_bytes() != contenu]
    for nom in differents:
        print(f"{nom} ne correspond plus à electronique/thyra.kicad_sch", file=sys.stderr)
    return 1 if differents else 0


if __name__ == "__main__":
    sys.exit(main())
