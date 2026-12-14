"""Le dialogue de réglage par USB : du Modbus ASCII, une demande par ligne."""

import struct

import pytest

from controleur import Controleur, Refus, adresse_de, en_mots

ADRESSE_USB = 248
CREPUSCULE = 1
CONTACT_PERDU = 1 << 4


def ligne(octets: bytes) -> bytes:
    somme = -sum(octets) & 0xFF
    return b":" + (octets + bytes([somme])).hex().upper().encode() + b"\r\n"


class ParUsb(Controleur):
    """Les demandes du contrôleur de test, dites en Modbus ASCII."""

    def __init__(self, porte):
        super().__init__(porte, ADRESSE_USB)

    def demander(self, fonction: int, donnees: bytes) -> bytes:
        rendu = self.porte.echanger_usb(ligne(bytes([self.adresse, fonction]) + donnees))
        assert rendu.startswith(b":") and rendu.endswith(b"\r\n"), rendu
        octets = bytes.fromhex(rendu[1:-2].decode())
        assert sum(octets) & 0xFF == 0
        assert octets[0] == self.adresse
        if octets[1] == fonction | 0x80:
            raise Refus(octets[2])
        assert octets[1] == fonction
        return octets[2:-1]


@pytest.fixture
def usb(porte):
    return ParUsb(porte)


LIRE_L_ETAT = bytes([ADRESSE_USB, 4]) + struct.pack(">HH", adresse_de("etat"), 1)


def test_l_exemple_de_la_norme_modbus_a_la_bonne_somme():
    # « Modbus over Serial Line », contrôle LRC : 0x02 0x07 donne 0xF7.
    assert ligne(b"\x02\x07") == b":0207F7\r\n"


def test_par_usb_on_lit_l_etat_et_on_ecrit_un_reglage(porte, usb):
    assert usb.etat == "fermee"
    usb.ecrire("delai_perte_contact", 25)
    assert usb.lire("delai_perte_contact") == porte.lire("delai_perte_contact") == 25


def test_par_usb_les_refus_sont_ceux_de_modbus(usb):
    for nom, valeur in [("delai_perte_contact", 0), ("latitude", 90_000_001), ("perte_contact_fermer", CREPUSCULE)]:
        with pytest.raises(Refus) as refus:
            usb.ecrire(nom, valeur)
        assert refus.value.code == 3, nom
    with pytest.raises(Refus) as refus:
        usb.ecrire_registres(99, [1])
    assert refus.value.code == 2


def test_par_usb_on_ne_commande_pas_la_porte(porte, usb):
    with pytest.raises(Refus) as refus:
        usb.commander("ouvrir")
    assert refus.value.code == 1
    porte.avancer(1)
    assert usb.etat == "fermee"


def test_parler_par_usb_ne_fait_pas_connaitre_de_controleur(porte, usb):
    usb.ecrire("delai_perte_contact", 1)
    assert usb.etat == "fermee"
    porte.avancer(3600)
    assert not usb.lire("defauts") & CONTACT_PERDU
    porte.redemarrer()
    porte.avancer(3600)
    assert not usb.lire("defauts") & CONTACT_PERDU


def test_parler_par_usb_ne_remplace_pas_un_controleur_perdu(porte, usb, controleur):
    controleur.ecrire("delai_perte_contact", 1)
    for _ in range(4):
        porte.avancer(20)
        usb.lire("etat")
    assert usb.lire("defauts") & CONTACT_PERDU


def test_l_adresse_usb_ne_repond_pas_sur_le_bus(porte):
    from controleur import sceller
    assert porte.echanger(sceller(LIRE_L_ETAT)) == b""


@pytest.mark.parametrize("octets", [
    ligne(LIRE_L_ETAT)[:-4] + b"00\r\n",  # somme fausse
    ligne(b"\x01" + LIRE_L_ETAT[1:]),  # l’adresse d’une porte sur son bus
    ligne(LIRE_L_ETAT).replace(b"\r\n", b"0\r\n"),  # un chiffre de trop
    ligne(LIRE_L_ETAT)[1:],  # sans début
    b":\r\n", b":F8\r\n", b"\r\n", ligne(bytes([ADRESSE_USB])),
    b":" + b"F8" * 400 + b"\r\n",  # trop longue
    bytes(range(256)) * 3,
])
def test_devant_une_ligne_abimee_la_porte_se_tait_puis_repond_a_la_suivante(porte, usb, octets):
    assert porte.echanger_usb(octets) == b""
    assert usb.etat == "fermee"


def test_une_demande_coupee_en_morceaux_ou_precedee_de_bruit_passe(porte):
    demande = ligne(LIRE_L_ETAT)
    attendu = ligne(bytes([ADRESSE_USB, 4, 2, 0, 1]))
    assert porte.echanger_usb(b"bruit :12" + demande) == attendu
    assert b"".join(porte.echanger_usb(bytes([o])) for o in demande) == attendu


def test_tous_les_reglages_s_ecrivent_ensemble_et_la_porte_endormie_se_tait(porte, usb):
    mots = en_mots("latitude", 45_000_000) + en_mots("longitude", -3_500_000) + [10, 0xFFF6, 20, CREPUSCULE, 1, 2]
    usb.ecrire_registres(adresse_de("latitude"), mots)
    assert usb.lire_registres(3, adresse_de("latitude"), len(mots)) == mots
    porte.couper()
    porte.avancer(60)
    assert porte.endormie
    assert porte.echanger_usb(ligne(LIRE_L_ETAT)) == b""
