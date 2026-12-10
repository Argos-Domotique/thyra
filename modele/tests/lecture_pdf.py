"""Lecture minimale des PDF que produit porte.pdf, pour les tests : pages,
format, textes affichés. Ce n’est pas un lecteur PDF général."""

from __future__ import annotations

import re


def verifier_structure(octets: bytes) -> None:
    """En-tête, table xref dont chaque décalage pointe sur son objet, trailer."""
    assert octets.startswith(b"%PDF-1.4\n")
    assert octets.rstrip().endswith(b"%%EOF")
    debut_xref = int(re.search(rb"startxref\n(\d+)\n%%EOF", octets).group(1))
    assert octets[debut_xref:debut_xref + 4] == b"xref"
    entete = re.match(rb"xref\n0 (\d+)\n", octets[debut_xref:])
    nombre = int(entete.group(1))
    lignes = octets[debut_xref + entete.end():].split(b"\n")[:nombre]
    assert lignes[0].startswith(b"0000000000 65535 f")
    for numero, ligne in enumerate(lignes[1:], start=1):
        decalage = int(ligne[:10])
        assert octets[decalage:].startswith(f"{numero} 0 obj".encode())


def formats(octets: bytes) -> list[tuple[float, float]]:
    """La MediaBox de chaque page, en points."""
    return [
        (float(l), float(h))
        for l, h in re.findall(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", octets)
    ]


def _chaine(brute: bytes) -> str:
    sortie = bytearray()
    i = 0
    while i < len(brute):
        c = brute[i]
        if c == 0x5C:  # \
            i += 1
            sortie.append(brute[i])
        else:
            sortie.append(c)
        i += 1
    return sortie.decode("cp1252")


def textes(octets: bytes) -> list[str]:
    """Les chaînes affichées (opérateur Tj), dans l’ordre du fichier."""
    return [_chaine(m) for m in re.findall(rb"\(((?:[^()\\]|\\.)*)\) Tj", octets)]
