"""La page locale de la porte simulée, lancée comme le fait le propriétaire.

On y agit par les mêmes requêtes que la page ; la porte visible est celle du port série.
"""

import json
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

import pytest
from pymodbus.client import ModbusSerialClient

from controleur import ETATS, adresse_de

LANCER = Path(__file__).resolve().parents[1] / "lancer.py"


class Page:
    def __init__(self, adresse: str, port_serie: str):
        self.adresse = adresse
        self.port_serie = port_serie

    def demander(self, chemin: str, corps: dict | None = None, **entetes: str) -> tuple[int, bytes]:
        donnees = None if corps is None else json.dumps(corps).encode()
        requete = urllib.request.Request(self.adresse + chemin, donnees, entetes)
        try:
            with urllib.request.urlopen(requete, timeout=10) as reponse:
                return reponse.status, reponse.read()
        except urllib.error.HTTPError as refus:
            return refus.code, refus.read()

    def voir(self) -> dict:
        code, corps = self.demander("etat")
        assert code == 200
        return json.loads(corps)

    def attendre(self, **attendu) -> dict:
        """Ce que montre la page quand elle montre enfin cela."""
        fin = time.monotonic() + 10
        while any((vue := self.voir())[nom] != valeur for nom, valeur in attendu.items()):
            assert time.monotonic() < fin, f"jamais {attendu} : {vue}"
        return vue

    def agir(self, geste: str, **details) -> dict:
        """Ce que montre la page juste après ce geste."""
        code, corps = self.demander("gestes", {"geste": geste, **details})
        assert code == 200, corps.decode()
        return json.loads(corps)

    def refus(self, geste: str, **details) -> str:
        code, corps = self.demander("gestes", {"geste": geste, **details})
        assert code == 400
        return json.loads(corps)["refus"]


@contextmanager
def lancee(*options: str):
    commande = [sys.executable, str(LANCER), *options]
    with subprocess.Popen(commande, stdout=subprocess.PIPE, text=True) as porte:
        try:
            port_serie = re.search(r"/dev/\S+", porte.stdout.readline()).group()
            adresse = re.search(r"http://\S+", porte.stdout.readline()).group()
            yield Page(adresse, port_serie)
        finally:
            porte.terminate()


@pytest.fixture
def page():
    with lancee() as p:
        yield p


def test_une_commande_lance_la_porte_et_sa_page(page):
    code, html = page.demander("")
    assert code == 200
    assert "<title>Porte simulée" in html.decode()
    vue = page.attendre(led="verte")
    assert (vue["etat"], vue["defauts"], vue["position_mm"]) == ("fermee", [], 0)
    assert abs(vue["heure_utc"] - time.time()) < 60  # la première fois, elle se compile


def test_un_client_modbus_commande_la_porte_visible_a_l_ecran():
    with lancee("--adresse", "3", "--vitesse", "20") as page:
        client = ModbusSerialClient(page.port_serie, baudrate=19200, parity="N", timeout=2)
        assert client.connect()
        assert not client.write_coil(adresse_de("ouvrir"), True, device_id=3).isError()
        vue = page.attendre(etat="en_mouvement")
        assert page.voir()["position_mm"] >= vue["position_mm"]
        assert page.attendre(etat="ouverte")["position_mm"] > 350
        reponse = client.read_input_registers(adresse_de("etat"), count=1, device_id=3)
        assert ETATS[reponse.registers[0]] == "ouverte"
        client.close()


# Servie à cet ordinateur seulement


def test_la_page_n_ecoute_que_sur_la_boucle_locale(page):
    port = int(page.adresse.rstrip("/").rsplit(":", 1)[1])
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9))  # n’envoie rien : dit seulement par quelle adresse cet ordinateur sort
        adresse_du_reseau = s.getsockname()[0]
    if adresse_du_reseau.startswith("127."):
        pytest.skip("cet ordinateur n’a pas de réseau")
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection((adresse_du_reseau, port), timeout=2)


def test_un_autre_site_ne_peut_ni_lire_ni_agir(page):
    assert page.demander("etat", Host="site.example")[0] == 403
    geste = {"geste": "bouton", "appui": "court"}
    assert page.demander("gestes", geste, Origin="https://site.example")[0] == 403
    assert page.demander("gestes", geste, Origin="null")[0] == 403
    assert page.voir()["etat"] == "fermee"
    assert page.demander("gestes", geste, Origin=page.adresse.rstrip("/"))[0] == 200


# Les gestes de la page


def test_le_bouton_court_ouvre_long_acquitte_dix_secondes_oublie(page):
    assert page.agir("bouton", appui="court")["etat"] == "en_mouvement"
    assert page.agir("avancer", duree_s=60)["etat"] == "ouverte"

    assert page.agir("bloquer", capteur="fermee", bloque=True)["bloques"] == ["fermee"]
    page.agir("bouton", appui="court")
    assert page.agir("avancer", duree_s=60)["defauts"] == ["bloquee"]
    page.agir("bloquer", capteur="fermee", bloque=False)
    vue = page.agir("bouton", appui="long")
    assert (vue["etat"], vue["defauts"]) == ("fermee", [])

    vue = page.agir("bouton", appui="dix_secondes")
    assert (vue["defauts"], vue["led"]) == (["a_apprendre"], "rouge")


def test_un_obstacle_se_met_et_se_retire(page):
    page.agir("bouton", appui="court")
    page.agir("avancer", duree_s=60)
    assert page.voir()["obstacle"] is None
    vue = page.agir("obstacle", position_mm=150)
    assert vue["obstacle"] == {"position_mm": 150, "retient": "fermeture"}
    page.agir("bouton", appui="court")
    vue = page.agir("avancer", duree_s=600)
    assert (vue["defauts"], round(vue["position_mm"])) == (["obstacle"], 150)

    assert page.agir("obstacle", position_mm=None)["obstacle"] is None
    page.agir("bouton", appui="long")
    page.agir("bouton", appui="court")
    assert page.agir("avancer", duree_s=60)["etat"] == "ouverte"


def test_un_obstacle_derriere_le_vantail_retient_l_ouverture(page):
    assert page.agir("obstacle", position_mm=100)["obstacle"] == {"position_mm": 100, "retient": "ouverture"}
    page.agir("bouton", appui="court")
    vue = page.agir("avancer", duree_s=60)
    assert (vue["defauts"], round(vue["position_mm"])) == (["obstacle"], 100)


def test_un_obstacle_hors_de_la_course_est_refuse(page):
    for position_mm in (0, -5, page.voir()["porte"]["course_mm"]):
        assert "course" in page.refus("obstacle", position_mm=position_mm)


def test_debrayer_et_rembrayer(page):
    vue = page.agir("debrayer", debrayee=True)
    assert vue["debrayee"]
    page.attendre(defauts=["debrayee"], led="rouge")
    assert not page.agir("debrayer", debrayee=False)["debrayee"]
    page.attendre(defauts=[], led="verte")


def test_couper_le_12_v_endort_la_porte_puis_le_retablir_la_reveille(page):
    assert not page.agir("couper", coupe=True)["presence_12v"]
    page.attendre(defauts=["sur_reserve"], led="orange")
    vue = page.agir("avancer", duree_s=60)
    assert (vue["endormie"], vue["led"]) == (True, "eteinte")
    assert "dort" in page.refus("regler", reglages={"en_coupure": 2})
    assert page.agir("couper", coupe=False)["presence_12v"]
    page.attendre(endormie=False, defauts=[], led="verte")


def test_vider_la_pile_perd_l_heure_que_la_page_sait_remettre(page):
    page.agir("regler", reglages={"latitude": 48_850_000, "longitude": 2_350_000})
    page.agir("vider_la_pile")
    vue = page.attendre(defauts=["heure_inconnue"])
    assert vue["horloge_utc"] < 1_000_000_000 < vue["heure_utc"]
    page.agir("mettre_a_l_heure")
    vue = page.attendre(defauts=[])
    assert abs(vue["horloge_utc"] - vue["heure_utc"]) <= 1


def test_regler_la_porte_et_voir_un_refus(page):
    assert page.voir()["reglages"]["delai_perte_contact"] == 10
    assert page.agir("regler", reglages={"delai_perte_contact": 25})["reglages"]["delai_perte_contact"] == 25
    assert "refuse" in page.refus("regler", reglages={"delai_perte_contact": 0})
    assert "refuse" in page.refus("regler", reglages={"perte_contact_fermer": 1}), "sans coordonnées"
    assert "refuse" in page.refus("regler", reglages={"inconnu": 1})
    assert page.voir()["reglages"]["delai_perte_contact"] == 25


def test_avancer_l_heure_jusqu_a_la_nuit_ferme_une_porte_autonome(page):
    page.agir("bouton", appui="court")
    page.agir("avancer", duree_s=60)
    page.agir("regler", reglages={"latitude": 0, "longitude": 0, "perte_contact_fermer": 1})
    page.agir("avancer", duree_s=1)
    avant = page.voir()["heure_utc"]
    vue = page.agir("avancer", duree_s=86400)
    assert vue["heure_utc"] - avant >= 86400
    assert vue["etat"] == "fermee"


@pytest.mark.parametrize("duree_s", [0, -1, 86401])
def test_le_temps_n_avance_que_d_un_jour_a_la_fois(page, duree_s):
    assert "jour" in page.refus("avancer", duree_s=duree_s)


@pytest.mark.parametrize("demande", [
    {"geste": "sauter"}, {"geste": "bouton"}, {"geste": "bouton", "appui": "moyen"},
    {"geste": "avancer", "duree_s": "dix"}, {"geste": "bloquer", "capteur": "x", "bloque": True}, {}])
def test_une_demande_mal_formee_est_refusee_sans_rien_casser(page, demande):
    code, corps = page.demander("gestes", demande)
    assert code == 400 and json.loads(corps)["refus"]
    assert page.voir()["etat"] == "fermee"


# La porte choisie


def test_on_choisit_la_porte_au_lancement():
    with lancee("--taille", "400x500", "--rangement", "gauche", "--neuve") as page:
        vue = page.attendre(defauts=["a_apprendre"], led="rouge")
        assert vue["porte"] == {"taille": "400x500", "largeur_mm": 400, "hauteur_mm": 500, "course_mm": 442,
                                "rangement": "gauche"}
        page.agir("bouton", appui="court")
        vue = page.agir("avancer", duree_s=400)
        assert (vue["etat"], vue["defauts"]) == ("fermee", []), "elle a appris sa course"


def test_on_change_de_porte_depuis_la_page_sans_changer_l_heure_ni_le_port():
    with lancee("--adresse", "2") as page:
        assert page.voir()["porte"]["taille"] == "350x450"
        page.agir("avancer", duree_s=3600)
        page.agir("couper", coupe=True)
        heure = page.voir()["heure_utc"]
        vue = page.agir("changer_de_porte", taille="400x500", rangement="gauche", neuve=True)
        assert (vue["porte"]["course_mm"], vue["porte"]["rangement"], vue["presence_12v"]) == (442, "gauche", True)
        assert 0 <= vue["heure_utc"] - heure < 5
        client = ModbusSerialClient(page.port_serie, baudrate=19200, parity="N", timeout=2)
        assert client.connect()
        assert client.write_coil(adresse_de("ouvrir"), True, device_id=2).exception_code == 4, "à apprendre"
        client.close()
        assert "taille" in page.refus("changer_de_porte", taille="1x1", rangement="gauche", neuve=True)


def test_la_page_connait_le_contrat_et_les_tailles(page):
    code, corps = page.demander("description")
    assert code == 200
    description = json.loads(corps)
    assert description["tailles"] == ["350x450", "400x500"]
    assert [d["nom"] for d in description["contrat"]["defauts"]][:2] == ["bloquee", "obstacle"]
