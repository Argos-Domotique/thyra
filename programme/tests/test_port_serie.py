"""Un vrai client Modbus (pymodbus) sur le port série virtuel de la porte simulée."""

import re
import subprocess
import sys
import time
from pathlib import Path

import pytest
from pymodbus.client import ModbusSerialClient

from controleur import ETATS, adresse_de

LANCER = Path(__file__).resolve().parents[1] / "lancer.py"


@pytest.fixture
def client():
    commande = [sys.executable, str(LANCER), "--adresse", "3", "--vitesse", "50"]
    with subprocess.Popen(commande, stdout=subprocess.PIPE, text=True) as porte:
        try:
            chemin = re.search(r"/dev/\S+", porte.stdout.readline()).group()
            client = ModbusSerialClient(chemin, baudrate=19200, parity="N", timeout=2)
            assert client.connect()
            yield client
            client.close()
        finally:
            porte.terminate()


def _etat(client) -> str:
    reponse = client.read_input_registers(adresse_de("etat"), count=1, device_id=3)
    assert not reponse.isError()
    return ETATS[reponse.registers[0]]


def _attendre(client, etat: str) -> None:
    fin = time.monotonic() + 15
    while _etat(client) != etat:
        assert time.monotonic() < fin, f"jamais « {etat} »"


def test_un_client_modbus_ouvre_puis_ferme_la_porte(client):
    assert _etat(client) == "fermee"
    assert not client.write_coil(adresse_de("ouvrir"), True, device_id=3).isError()
    assert _etat(client) == "en_mouvement"
    _attendre(client, "ouverte")
    assert not client.write_coil(adresse_de("fermer"), True, device_id=3).isError()
    _attendre(client, "fermee")


def test_un_client_modbus_ecrit_un_reglage_et_voit_un_refus(client):
    registre = adresse_de("delai_perte_contact")
    assert not client.write_registers(registre, [20], device_id=3).isError()
    assert client.read_holding_registers(registre, count=1, device_id=3).registers == [20]
    assert client.write_registers(registre, [0], device_id=3).exception_code == 3
