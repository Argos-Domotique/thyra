"""Le dialogue de réglage de la page du site, essayé face à la porte simulée, par Node."""

import json
import shutil
import time

import pytest

from cable_usb import CableUsb, regler
from simulee.porte import DEPOT, PorteSimulee

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node absent")

CONTRAT = json.loads((DEPOT / "docs-site" / "static" / "api" / "contrat.json").read_text("utf-8"))["contrat"]
CONTACT_PERDU = 1 << 4

# Une valeur de chaque réglage, autre que celle d’usine : telle qu’on la saisit, telle que la porte la garde.
SAISIS = {
    "latitude": ("45,123456", 45_123_456),
    "longitude": ("-3.5", -3_500_000),
    "decalage_crepuscule": ("-15", -15),
    "decalage_lever": ("20", 20),
    "delai_perte_contact": ("1440", 1440),
    "perte_contact_fermer": ("1", 1),
    "perte_contact_ouvrir_au_lever": ("1", 1),
    "en_coupure": ("2", 2),
}


@pytest.fixture
def cable(porte):
    with CableUsb(porte) as c:
        yield c


def _rendus(cable, *gestes):
    return regler(cable.port, *gestes)["rendus"]


def test_la_page_lit_l_etat_les_defauts_et_l_heure(cable, porte):
    porte.debrayer()
    porte.avancer(0.1)
    [vu] = _rendus(cable, ["etat"])
    assert vu["etat"] == porte.lire("etat") == 3
    assert vu["defauts"] == 1 << 2
    assert abs(vu["heure"] - porte.heure_utc) <= 1


def test_la_page_ecrit_chacun_des_reglages_du_contrat(cable, porte):
    du_contrat = {r["nom"] for r in CONTRAT["reglages"] if not r.get("lecture_seule")}
    assert du_contrat == {*SAISIS, "heure"}  # l’heure a son bouton
    ecrit, lus = _rendus(cable, ["regler", {nom: texte for nom, (texte, _) in SAISIS.items()}], ["lire"])
    assert ecrit is None
    assert {nom: porte.lire(nom) for nom in SAISIS} == {nom: valeur for nom, (_, valeur) in SAISIS.items()}
    assert lus == {**{nom: texte for nom, (texte, _) in SAISIS.items()}, "longitude": "-3,5"}


def test_une_coordonnee_absente_se_lit_et_s_ecrit_vide(cable, porte):
    porte.regler(latitude=-1, longitude=2)
    lus, _, relus = _rendus(cable, ["lire"], ["regler", {"latitude": "", "longitude": " "}], ["lire"])
    assert (lus["latitude"], lus["longitude"]) == ("-0,000001", "0,000002")
    assert relus["latitude"] == relus["longitude"] == ""
    assert porte.lire("latitude") == -2**31


def test_mettre_a_l_heure_ecrit_l_heure_de_l_ordinateur_en_utc(cable, porte, monkeypatch):
    monkeypatch.setenv("TZ", "Pacific/Auckland")  # l’heure locale n’y change rien
    porte.perdre_l_heure()
    porte.avancer(0.1)
    assert _rendus(cable, ["heure"]) == [None]
    assert abs(porte.lire("heure") - time.time()) <= 3


@pytest.mark.parametrize("saisie, raison", [
    ({"latitude": "91", "longitude": "0"}, "Latitude : la porte accepte de -90 à 90 °."),
    ({"decalage_lever": "181"}, "Décalage du lever : la porte accepte de -180 à 180 min."),
    ({"delai_perte_contact": "0"}, "Délai de perte de contact : la porte accepte de 1 à 1 440 min."),
    ({"perte_contact_fermer": "1"},
     "« En perte de contact, fermer : au crépuscule » dépend du soleil : la porte demande sa latitude et sa longitude."),
    ({"perte_contact_ouvrir_au_lever": "1", "latitude": "45"},
     "« En perte de contact, ouvrir au lever : oui » dépend du soleil : la porte demande sa latitude et sa longitude."),
    # Trop grande pour son registre : coupée, elle deviendrait une valeur permise (30).
    ({"decalage_crepuscule": "65566"}, "Décalage du crépuscule : la porte accepte de -180 à 180 min."),
    ({"decalage_crepuscule": "1,5"}, "Décalage du crépuscule : un nombre entier est attendu."),
    ({"decalage_crepuscule": ""}, "Décalage du crépuscule : un nombre entier est attendu."),
    ({"latitude": "45° N"}, "Latitude : un nombre est attendu."),
])
def test_un_refus_se_dit_en_clair_et_ne_change_rien(cable, porte, saisie, raison):
    avant = porte.memoire
    [rendu] = _rendus(cable, ["regler", saisie])
    assert rendu["refus"].replace(" ", " ").replace("\xa0", " ") == raison
    assert porte.memoire == avant


def test_regler_par_la_page_ne_fait_pas_connaitre_de_controleur(cable, porte):
    _rendus(cable, ["etat"], ["regler", {"delai_perte_contact": "1"}], ["heure"])
    porte.avancer(3600)
    assert not porte.lire("defauts") & CONTACT_PERDU


def test_le_branchement_evite_de_redemarrer_la_carte_et_attend_si_elle_redemarre(porte):
    with CableUsb(porte, sourde=3) as cable:
        vu = regler(cable.port, ["etat"])
    assert vu["rendus"][0]["etat"] == porte.lire("etat")
    assert vu["vitesse"] == 115200
    # RTS seul tiendrait la puce éteinte : il se relâche en premier.
    assert vu["signaux"] == [{"requestToSend": False}, {"dataTerminalReady": False}]


def test_une_porte_endormie_ne_repond_pas_et_la_page_dit_quoi_verifier():
    with PorteSimulee() as porte, CableUsb(porte) as cable:
        porte.couper()
        porte.avancer(60)
        assert porte.endormie
        [rendu] = _rendus(cable, ["etat"])
    assert "Vérifier que son 12 V est là" in rendu["refus"]
