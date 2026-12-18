import struct

import pytest

from controleur import REGISTRES, Controleur, Refus, adresse_de, crc, mots_de, sceller
from simulee.porte import PorteSimulee


def _refus(appel, *args) -> int:
    with pytest.raises(Refus) as refus:
        appel(*args)
    return refus.value.code


def test_le_crc_du_controleur_de_test_est_celui_de_la_norme():
    # Exemple courant : lire dix registres de maintien de l’esclave 1.
    assert crc(bytes.fromhex("01030000000A")) == bytes.fromhex("C5CD")


def test_chaque_registre_du_contrat_se_lit(controleur):
    for nom, ligne in REGISTRES.items():
        if ligne["table"] != "bobine":
            controleur.lire(nom)


def test_la_version_et_l_adresse():
    with PorteSimulee(adresse=16) as porte:
        c = Controleur(porte, adresse=16)
        assert c.lire("version_majeure") == int(REGISTRES["version_majeure"]["valeurs"])
        assert c.lire("version_mineure") == int(REGISTRES["version_mineure"]["valeurs"])
        assert c.lire("adresse") == 16


def test_plusieurs_registres_se_lisent_d_un_coup(controleur):
    etat, defauts = controleur.lire_registres(4, adresse_de("etat"), 2)
    assert (etat, defauts) == (1, 0)


def test_une_trame_pour_une_autre_porte_est_ignoree(porte, controleur):
    ouvrir = struct.pack(">HH", adresse_de("ouvrir"), 0xFF00)
    for adresse in (0, 2, 17):
        assert porte.echanger(sceller(bytes([adresse, 5]) + ouvrir)) == b""
    assert controleur.etat == "fermee"


def test_une_trame_fausse_est_ignoree(porte, controleur):
    bonne = sceller(bytes([1, 5]) + struct.pack(">HH", adresse_de("ouvrir"), 0xFF00))
    fausses = [b"", b"\x01", bonne[:-1], bonne[1:], bonne + b"\x5A", b"\x01" * 300]
    fausses += [bonne[:k] + bytes([bonne[k] ^ 0x10]) + bonne[k + 1:] for k in range(len(bonne))]
    for trame in fausses:
        assert porte.echanger(trame) == b""
    assert controleur.etat == "fermee"


@pytest.mark.parametrize("fonction", [1, 2, 7, 15, 23, 0x2B])
def test_une_fonction_hors_contrat_rend_l_exception_01(controleur, fonction):
    assert _refus(controleur.demander, fonction, b"\x00\x00\x00\x01") == 1


def test_un_registre_inconnu_rend_l_exception_02(controleur):
    assert _refus(controleur.lire_registres, 4, 2, 1) == 2
    assert _refus(controleur.lire_registres, 4, adresse_de("defauts"), 2) == 2
    assert _refus(controleur.lire_registres, 3, adresse_de("etat"), 1) == 2
    assert _refus(controleur.lire_registres, 3, 0xFFFF, 2) == 2
    assert _refus(controleur.demander, 5, struct.pack(">HH", 4, 0xFF00)) == 2


@pytest.mark.parametrize("nom", [n for n, l in REGISTRES.items() if l["table"] == "entree"])
def test_un_registre_d_entree_ne_s_ecrit_pas(controleur, nom):
    avant = controleur.lire(nom)
    assert _refus(controleur.ecrire_registres, adresse_de(nom), [0] * mots_de(nom)) == 2
    assert _refus(controleur.ecrire_un, adresse_de(nom), 0) == 2
    assert controleur.lire(nom) == avant


@pytest.mark.parametrize("nombre", [0, 126, 0xFFFF])
def test_un_nombre_de_registres_impossible_rend_l_exception_03(controleur, nombre):
    assert _refus(controleur.demander, 4, struct.pack(">HH", 0, nombre)) == 3


def test_une_demande_de_mauvaise_longueur_rend_l_exception_03(controleur):
    assert _refus(controleur.demander, 4, b"\x00\x00\x00") == 3
    assert _refus(controleur.demander, 5, b"\x00\x00\xFF\x00\x00") == 3
    assert _refus(controleur.demander, 6, b"\x00\x6A\x00") == 3
    # Deux registres annoncés, un seul fourni.
    assert _refus(controleur.demander, 16, b"\x00\x68\x00\x02\x02\x00\x01") == 3
    assert _refus(controleur.demander, 16, b"\x00\x68") == 3


def test_une_bobine_n_accepte_que_0_et_1(controleur):
    assert _refus(controleur.commander, "ouvrir", 0x0001) == 3
    controleur.commander("ouvrir", 0x0000)  # écrire 0 ne lance rien
    assert controleur.etat == "fermee"


def test_acquitter_sans_defaut_est_accepte(controleur):
    controleur.commander("acquitter")
    assert controleur.etat == "fermee"
