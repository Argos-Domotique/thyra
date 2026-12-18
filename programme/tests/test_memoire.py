"""Ce que la carte garde en mémoire permanente, et ce qu’en fait un programme plus récent ou plus ancien."""

import struct

import pytest

from controleur import adresse_de
from simulee.porte import PorteSimulee

# Les octets gardés le 14 décembre 2026 par la première version du programme :
# jamais à régénérer. Un programme qui ne sait plus les relire ferait perdre à
# une porte installée ses réglages et sa course.
PREMIERE_MEMOIRE = bytes.fromhex(
    "64008096980000000000"
    "660000d3cefeffffffff"
    "68000f00000000000000"
    "69000000000000000000"
    "6a002a00000000000000"
    "6b000000000000000000"
    "6c000000000000000000"
    "6d000000000000000000"
    "01f00100000000000000"
    "02f070f3050000000000"
    "03f07a91000000000000"
    "04f00000000000000000"
    "05f00000000000000000")


def _champ(cle: int, valeur: int) -> bytes:
    return struct.pack("<Hq", cle, valeur)


def test_une_porte_reprend_la_memoire_d_une_autre_carte(porte):
    porte.regler(latitude=10_000_000, longitude=-20_000_000, perte_contact_fermer=1)
    porte.avancer(0.1)
    with PorteSimulee(neuve=True, memoire=porte.memoire) as autre:
        assert autre.lire("latitude") == 10_000_000
        assert autre.lire("longitude") == -20_000_000
        assert autre.lire("perte_contact_fermer") == 1
        assert autre.lire("etat") == 1  # fermée : elle connaît sa course


def test_la_premiere_memoire_gardee_se_relit_toujours():
    with PorteSimulee(neuve=True, memoire=PREMIERE_MEMOIRE) as porte:
        assert porte.lire("latitude") == 10_000_000
        assert porte.lire("longitude") == -20_000_000
        assert porte.lire("decalage_crepuscule") == 15
        assert porte.lire("delai_perte_contact") == 42
        assert porte.lire("defauts") == 0  # ni « à apprendre »
        porte.appuyer(0.2)
        porte.avancer(60)
        assert porte.lire("etat") == 0  # ouverte : le sens et la longueur sont les bons


@pytest.mark.parametrize("octets", [b"", b"\xff", b"\xff" * 64, b"\x00" * 130], ids=["vide", "un octet", "effacée", "nulle"])
def test_une_memoire_illisible_fait_une_porte_neuve_reglee_comme_a_l_usine(octets):
    with PorteSimulee(memoire=octets) as porte, PorteSimulee(neuve=True) as neuve:
        assert porte.memoire == neuve.memoire
        assert porte.lire("defauts") == 1 << 5  # « à apprendre »


def test_un_champ_inconnu_est_ignore_et_le_reste_garde(porte):
    """Revenir à un programme plus ancien ne perd que ce qu’il ne connaît pas."""
    porte.regler(delai_perte_contact=42)
    porte.avancer(0.1)
    with PorteSimulee(memoire=_champ(0xEEEE, 7) + porte.memoire) as autre:
        assert autre.lire("delai_perte_contact") == 42
        assert autre.lire("defauts") == 0


def test_un_reglage_hors_bornes_revient_a_l_usine_sans_emporter_les_autres(porte):
    usine = porte.lire("delai_perte_contact")
    porte.regler(latitude=10_000_000, longitude=-20_000_000)
    porte.avancer(0.1)
    with PorteSimulee(memoire=porte.memoire + _champ(adresse_de("delai_perte_contact"), -1)) as autre:
        assert autre.lire("delai_perte_contact") == usine
        assert autre.lire("latitude") == 10_000_000
