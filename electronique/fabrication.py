"""Les fichiers que demande le fabricant des circuits imprimés (JLCPCB), et leur contrôle.

    python3 electronique/fabrication.py             # écrit les Gerbers et les perçages
    python3 electronique/fabrication.py --verifier  # ERC, DRC, puis compare aux fichiers commités

Pour chaque circuit, dans ``docs-site/static/electronique/fabrication/`` :

- ``thyra-<nom>-gerbers.zip`` : les couches et les perçages, tirés du
  ``.kicad_pcb`` par ``kicad-cli`` ; dates retirées, donc reproductible ;
- ``thyra-<nom>-composants.csv`` : la liste des composants, avec la référence de
  chacun au catalogue du fabricant (« BOM ») ;
- ``thyra-<nom>-positions.csv`` : où et dans quel sens les poser (« CPL »).

Un circuit nu (``nue.py``) n’a que ses Gerbers : on le commande sans composants.

Et ``fabrication.json`` : les deux circuits, leurs bornes, la place et la hauteur
de chaque composant, le catalogue relevé, ce qui reste à poser à la main.

Les CSV et le JSON ne demandent pas KiCad : ``generer.py`` les écrit.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path

import carte
import pcb
import nue
from commandee import A_LA_MAIN, ARTICLES, CIRCUITS, DATE_RELEVE, Circuit, Piece
from exporter import DEPOT, LIVRABLES, _kicad_cli

DOSSIER = LIVRABLES / "fabrication"
NOM_JSON = "fabrication.json"
COUCHES = ("F.Cu", "B.Cu", "F.Mask", "B.Mask", "F.Paste", "B.Paste", "F.SilkS", "B.SilkS", "Edge.Cuts")

# Le zéro d’un boîtier n’est pas tourné pareil dans KiCad et chez le fabricant.
# Écarts lus dans son aperçu avec nos fichiers, le 13 décembre 2026 (les valeurs
# publiées par la communauté retournaient C2, Q1 et D4).
ROTATIONS = (("SOT-23", 180), ("SOT-583", 180), ("SOIC-8", 270), ("Texas_HSOP-8", 270), ("SW_DIP", 270))


def nom_fichier(circuit: Circuit, quoi: str) -> str:
    return f"thyra-{circuit.nom}-{quoi}"


def assemblees(circuit: Circuit) -> list[Piece]:
    """Les pièces que le fabricant pose et soude."""
    return [p for p in circuit.sur_carte if p.article]


def _ordre(reference: str) -> tuple[str, int]:
    lettres, chiffres = re.fullmatch(r"([A-Z]+)(\d+)", reference).groups()
    return lettres, int(chiffres)


def _csv(lignes: list[tuple]) -> str:
    sortie = io.StringIO()
    csv.writer(sortie, lineterminator="\n").writerows(lignes)
    return sortie.getvalue()


def _par_article(circuit: Circuit) -> dict[str, list[str]]:
    groupes: dict[str, list[str]] = {}
    for p in assemblees(circuit):
        groupes.setdefault(p.article, []).append(p.reference)
    return {a: sorted(refs, key=_ordre) for a, refs in groupes.items()}


def composants_csv(circuit: Circuit) -> str:
    """La liste des composants, aux noms de colonnes que le fabricant reconnaît."""
    lignes = [("Comment", "Designator", "Footprint", "LCSC Part #")]
    for article, refs in sorted(_par_article(circuit).items(), key=lambda g: _ordre(g[1][0])):
        a = ARTICLES[article]
        boitier = a.boitier.translate(str.maketrans({"×": "x", "Ø": "D"}))  # son site abîme ces signes
        lignes.append((a.modele, ",".join(refs), boitier, a.code))
    return _csv(lignes)


def rotation(p: Piece) -> float:
    ecart = next((e for debut, e in ROTATIONS if p.empreinte.startswith(debut)), 0)
    return (p.angle - ecart + 180) % 360 if p.dessous else (p.angle + ecart) % 360


def positions_csv(circuit: Circuit) -> str:
    """Le centre de chaque composant, en mm depuis le coin bas gauche de la
    carte vue du dessus : l’origine des perçages dans les Gerbers."""
    lignes = [("Designator", "Mid X", "Mid Y", "Layer", "Rotation")]
    for p in sorted(assemblees(circuit), key=lambda p: _ordre(p.reference)):
        x, y = pcb.centre(p)
        lignes.append((p.reference, f"{x:.3f}mm", f"{y:.3f}mm", "Bottom" if p.dessous else "Top", f"{rotation(p):g}"))
    return _csv(lignes)


def soudures(circuit: Circuit) -> dict[str, int]:
    """Ce que le fabricant soude sur une carte, et facture à la soudure."""
    posees = {p.reference for p in assemblees(circuit)}
    pastilles = [q for q in pcb.pastilles_posees(circuit) if q.reference in posees]
    surface = {q.cle for q in pastilles if len(q.faces) == 1}
    # Les petits trous sous la puce U2 évacuent sa chaleur : ils sont de la même pastille.
    return {"surface": len(surface), "traversantes": len({q.cle for q in pastilles} - surface)}


def _bornes(circuit: Circuit) -> dict:
    sortie = {}
    for p in sorted(circuit.sur_carte, key=lambda p: _ordre(p.reference)):
        if p.reference.startswith("J"):
            bornes = []
            for b in p.composant.broches:
                x, y = pcb.broche_en(circuit, p.reference, b.numero)
                bornes.append({"numero": b.numero, "nom": b.nom, "reseau": b.reseau, "x": x, "y": y})
            sortie[p.reference] = {"role": p.composant.role, "bornes": bornes}
    return sortie


def description() -> dict:
    """Ce que dit ``fabrication.json``."""
    circuits = []
    for c in CIRCUITS:
        circuits.append({
            "nom": c.nom, "titre": c.titre, "remplace": c.remplace,
            "largeur_mm": c.largeur, "hauteur_mm": c.hauteur, "epaisseur_mm": pcb.EPAISSEUR, "couches": 2,
            "trous_de_vis": [{"x": x, "y": y, "diametre_mm": 3.2} for x, y in c.vis],
            "bornes": _bornes(c),
            "soudures": soudures(c),
            "composants": [{
                "reference": p.reference, "valeur": p.composant.valeur, "role": p.composant.role,
                "face": "dessous" if p.dessous else "dessus",
                "emprise": [round(v, 2) for v in pcb.emprise(p)], "hauteur_mm": p.hauteur,
                "article": ARTICLES[p.article].code if p.article else None,
                # La patte + d’une cellule (1) et sa patte − : leur sens se contrôle à la réception.
                **({"pattes": {signe: list(pcb.broche_en(c, p.reference, n)) for signe, n in (("+", "1"), ("−", "2"))}}
                   if p.reference.startswith("SC") else {}),
            } for p in sorted(c.sur_carte, key=lambda p: _ordre(p.reference))],
            "articles": [{
                "code": ARTICLES[a].code, "modele": ARTICLES[a].modele, "boitier": ARTICLES[a].boitier,
                "stock": ARTICLES[a].stock, "de_base": ARTICLES[a].base,
                "lien": ARTICLES[a].page, "a_acheter_avant": ARTICLES[a].a_acheter_avant,
                # Les pièces traversantes, posées à la main, ne se chargent pas sur ses machines.
                "traversant": ARTICLES[a].boitier.startswith("traversant"), "references": refs,
            } for a, refs in sorted(_par_article(c).items(), key=lambda g: _ordre(g[1][0]))],
            "a_la_main": list(A_LA_MAIN[c.nom]),
            "fichiers": [nom_fichier(c, q) for q in ("gerbers.zip", "composants.csv", "positions.csv")],
        })
    return {
        "source": "electronique/commandee.py",
        "avertissement": "Cartes jamais commandées ni essayées (version essai-porte).",
        "catalogue": {"fabricant": "JLCPCB", "releve_le": DATE_RELEVE},
        "broches_esp32": {nom: reseau for nom, (reseau, _) in carte.AFFECTATION_ESP32.items()},
        "circuits": circuits,
        # À commander sans composants : le propriétaire y soude ses modules.
        "circuits_nus": [{
            "nom": c.nom, "titre": c.titre, "remplace": c.remplace,
            "largeur_mm": c.largeur, "hauteur_mm": c.hauteur, "epaisseur_mm": pcb.EPAISSEUR, "couches": 2,
            "trous_de_vis": [{"x": x, "y": y, "diametre_mm": 3.2} for x, y in c.vis],
            "bornes": _bornes(c),
            "composants": [{
                "reference": p.reference, "valeur": p.composant.valeur, "face": "dessous" if p.dessous else "dessus",
                "emprise": [round(v, 2) for v in pcb.emprise(p)],
            } for p in sorted(c.sur_carte, key=lambda p: _ordre(p.reference))],
            "fichiers": [nom_fichier(c, "gerbers.zip")],
        } for c in nue.CIRCUITS],
    }


def fichiers_sans_kicad() -> dict[str, str]:
    """Nom de fichier → contenu, pour tout ce qui ne demande pas ``kicad-cli``."""
    sortie = {NOM_JSON: json.dumps(description(), ensure_ascii=False, indent=2) + "\n"}
    for c in CIRCUITS:
        sortie[nom_fichier(c, "composants.csv")] = composants_csv(c)
        sortie[nom_fichier(c, "positions.csv")] = positions_csv(c)
    return sortie


# --- Avec KiCad -------------------------------------------------------------------------

_DATES = (
    (re.compile(r"(CreationDate,)[^*\n]*"), r"\g<1>2026-01-01T00:00:00+00:00"),
    (re.compile(r"(G04 Created by KiCad \(PCBNEW [^)]*\)) date [^*\n]*"), r"\1"),
    (re.compile(r"(; DRILL file \{?KiCad [^}\n]*?\}?) date [^\n]*"), r"\1"),
)


def normaliser(texte: str) -> str:
    """Retire les dates d’un Gerber ou d’un fichier de perçage."""
    for motif, remplacement in _DATES:
        texte = motif.sub(remplacement, texte)
    return texte


def _source(circuit: Circuit, extension: str) -> str:
    return "{depot}/" + str((pcb.dossier(circuit) / f"{circuit.nom}.{extension}").relative_to(DEPOT))


def gerbers(circuit: Circuit, docker: bool = False) -> bytes:
    """L’archive à envoyer au fabricant. KiCad remplit d’abord les plans de masse."""
    with tempfile.TemporaryDirectory() as tmp:
        sortie = Path(tmp)
        _kicad_cli(sortie, ["pcb", "export", "gerbers", "--layers", ",".join(COUCHES), "--check-zones",
                            "--use-drill-file-origin", "-o", "{sortie}/", _source(circuit, "kicad_pcb")], docker)
        _kicad_cli(sortie, ["pcb", "export", "drill", "--format", "excellon", "--drill-origin", "plot",
                            "--excellon-separate-th", "-o", "{sortie}/", _source(circuit, "kicad_pcb")], docker)
        contenus = {f.name: normaliser(f.read_text("utf-8")) for f in sorted(sortie.iterdir())
                    if f.suffix != ".gbrjob"}
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_STORED) as z:
        for nom, texte in contenus.items():
            entree = zipfile.ZipInfo(nom, (2026, 1, 1, 0, 0, 0))
            entree.create_system, entree.external_attr = 3, 0o644 << 16
            z.writestr(entree, texte)
    return archive.getvalue()


def verifier_regles(circuit: Circuit, docker: bool = False) -> None:
    """Échoue sur la moindre violation : règles électriques, règles de dessin,
    liaison manquante, ou écart entre le circuit et son schéma."""
    with tempfile.TemporaryDirectory() as tmp:
        _kicad_cli(Path(tmp), ["sch", "erc", "--severity-all", "--exit-code-violations",
                               "-o", "{sortie}/erc.rpt", _source(circuit, "kicad_sch")], docker)
        _kicad_cli(Path(tmp), ["pcb", "drc", "--severity-all", "--schematic-parity", "--refill-zones",
                               "--exit-code-violations", "-o", "{sortie}/drc.rpt", _source(circuit, "kicad_pcb")],
                   docker)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verifier", action="store_true", help="contrôle et compare au lieu d’écrire")
    parser.add_argument("--docker", action="store_true", help="kicad-cli de l’image Docker même s’il est installé")
    args = parser.parse_args(argv)
    differents = []
    for c in (*CIRCUITS, *nue.CIRCUITS):
        chemin = DOSSIER / nom_fichier(c, "gerbers.zip")
        if args.verifier:
            verifier_regles(c, args.docker)
            print(f"{c.nom} : ERC et DRC sans violation")
            if not chemin.is_file() or chemin.read_bytes() != gerbers(c, args.docker):
                differents.append(chemin.name)
        else:
            DOSSIER.mkdir(parents=True, exist_ok=True)
            chemin.write_bytes(gerbers(c, args.docker))
            print(chemin.relative_to(DEPOT))
    for nom in differents:
        print(f"{nom} ne correspond plus à electronique/commandee/ ou nue/", file=sys.stderr)
    return 1 if differents else 0


if __name__ == "__main__":
    sys.exit(main())
