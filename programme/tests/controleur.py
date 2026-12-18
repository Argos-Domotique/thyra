"""Un contrôleur Modbus RTU de test, écrit sans rien reprendre du programme.

Les adresses viennent de la table publiée (``registres-modbus.csv``), comme pour
un vrai contrôleur.
"""

from __future__ import annotations

import csv
import struct
from pathlib import Path

TABLE = Path(__file__).resolve().parents[2] / "docs-site" / "static" / "api" / "registres-modbus.csv"

with open(TABLE, encoding="utf-8") as f:
    REGISTRES = {l["nom"]: l for l in csv.DictReader(f, delimiter=";")}

ETATS = {0: "ouverte", 1: "fermee", 2: "en_mouvement", 3: "alarme"}


class Refus(Exception):
    def __init__(self, code: int):
        super().__init__(f"exception Modbus {code:02d}")
        self.code = code


def crc(octets: bytes) -> bytes:
    reste = 0xFFFF
    for octet in octets:
        reste ^= octet
        for _ in range(8):
            reste = reste >> 1 ^ 0xA001 if reste & 1 else reste >> 1
    return struct.pack("<H", reste)


def sceller(octets: bytes) -> bytes:
    return octets + crc(octets)


def adresse_de(nom: str) -> int:
    return int(REGISTRES[nom]["adresse"])


def mots_de(nom: str) -> int:
    return int(REGISTRES[nom]["mots"])


def en_mots(nom: str, valeur: int) -> list[int]:
    if mots_de(nom) == 1:
        return [valeur & 0xFFFF]
    return [valeur >> 16 & 0xFFFF, valeur & 0xFFFF]


class Controleur:
    def __init__(self, porte, adresse: int = 1):
        self.porte = porte
        self.adresse = adresse

    def demander(self, fonction: int, donnees: bytes) -> bytes:
        """Les données de la réponse ; ``Refus`` si la porte rend une exception."""
        reponse = self.porte.echanger(sceller(bytes([self.adresse, fonction]) + donnees))
        assert reponse, "la porte n’a pas répondu"
        assert crc(reponse[:-2]) == reponse[-2:]
        assert reponse[0] == self.adresse
        if reponse[1] == fonction | 0x80:
            assert len(reponse) == 5
            raise Refus(reponse[2])
        assert reponse[1] == fonction
        return reponse[2:-2]

    def lire_registres(self, fonction: int, debut: int, nombre: int) -> list[int]:
        donnees = self.demander(fonction, struct.pack(">HH", debut, nombre))
        assert donnees[0] == 2 * nombre == len(donnees) - 1
        return list(struct.unpack(f">{nombre}H", donnees[1:]))

    def lire(self, nom: str) -> int:
        fonction = 3 if REGISTRES[nom]["table"] == "maintien" else 4
        mots = self.lire_registres(fonction, adresse_de(nom), mots_de(nom))
        signe = REGISTRES[nom]["format"].startswith("int")
        return int.from_bytes(struct.pack(f">{len(mots)}H", *mots), "big", signed=signe)

    @property
    def etat(self) -> str:
        return ETATS[self.lire("etat")]

    def commander(self, nom: str, valeur: int = 0xFF00) -> None:
        donnees = struct.pack(">HH", adresse_de(nom), valeur)
        assert self.demander(5, donnees) == donnees

    def ecrire_un(self, registre: int, mot: int) -> None:
        donnees = struct.pack(">HH", registre, mot)
        assert self.demander(6, donnees) == donnees

    def ecrire_registres(self, debut: int, mots: list[int]) -> None:
        entete = struct.pack(">HH", debut, len(mots))
        corps = struct.pack(f">{len(mots)}H", *mots)
        assert self.demander(16, entete + bytes([len(corps)]) + corps) == entete

    def ecrire(self, nom: str, valeur: int) -> None:
        self.ecrire_registres(adresse_de(nom), en_mots(nom, valeur))
