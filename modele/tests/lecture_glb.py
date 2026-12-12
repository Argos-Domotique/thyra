"""Lecture minimale des .glb que produit porte.export, pour les tests : en-tête,
chunk JSON, chunk binaire. Ce n’est pas un lecteur glTF général."""

from __future__ import annotations

import json
import struct


def lire(octets: bytes) -> tuple[dict, bytes]:
    """Le document glTF (JSON) et son buffer binaire, après contrôle de la
    structure : en-tête « glTF » version 2, longueur totale exacte, chunk JSON
    puis chunk BIN, chacun aligné sur 4 octets."""
    magie, version, longueur = struct.unpack_from("<4sII", octets, 0)
    assert magie == b"glTF"
    assert version == 2
    assert longueur == len(octets)
    chunks, decalage = [], 12
    while decalage < longueur:
        taille, type_ = struct.unpack_from("<I4s", octets, decalage)
        assert taille % 4 == 0
        chunks.append((type_, octets[decalage + 8:decalage + 8 + taille]))
        decalage += 8 + taille
    assert decalage == longueur
    assert [t for t, _ in chunks] == [b"JSON", b"BIN\x00"]
    document = json.loads(chunks[0][1].decode("utf-8"))
    return document, chunks[1][1]
