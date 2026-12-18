"""La carte dans l’émulateur d’Espressif (QEMU), lancé dans l’image d’ESP-IDF.

Il fait tourner le programme compilé par ``compiler.sh``, depuis une mémoire
flash qui dure d’un démarrage à l’autre. Aucun composant n’est branché : toutes
les broches se lisent à 0, donc tous les contacts sont fermés, l’adresse est 16
et le 12 V manque : la carte s’endort au bout de 10 s, et rien ici ne la réveille.
Ni l’INA219 ni l’horloge ne répondent.
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import threading
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
CONSTRUIT = ICI / "construit"
PROGRAMME = CONSTRUIT / "thyra.bin"

ADRESSE = 16
TAILLE_FLASH = 8 * 1024 * 1024
DEBUT_MEMOIRE, TAILLE_MEMOIRE = 0x9000, 0x10000  # partitions.csv

_SOURCES = [*ICI.glob("main/*"), ICI / "CMakeLists.txt", ICI / "sdkconfig.defaults", ICI / "partitions.csv",
            *(ICI.parent / "decisions").iterdir()]

_PORT_BUS, _PORT_USB, _PORT_GDB = 5556, 5557, 1234
_GDB = "/opt/esp/tools/xtensa-esp-elf-gdb/*/xtensa-esp-elf-gdb/bin/xtensa-esp32s3-elf-gdb"


def programme_a_jour() -> bool:
    """Le programme est compilé, et aucune de ses sources n’a changé depuis."""
    return PROGRAMME.exists() and all(s.stat().st_mtime <= PROGRAMME.stat().st_mtime for s in _SOURCES)


def _idf(commande: list[str], options: str = "") -> list[str]:
    # « env » : OPTIONS_DOCKER ne vaut que pour cette commande.
    return ["env", f"OPTIONS_DOCKER={options}", str(ICI / "idf.sh"), *commande]


class Emulateur:
    """Une carte : sa mémoire flash, et son programme quand elle est allumée. À fermer (``with``)."""

    def __init__(self, vierge: bool = False):
        self._nom = f"thyra-emulateur-{os.getpid()}-{time.monotonic_ns()}"
        self._flash = CONSTRUIT / f"{self._nom}.bin"
        self._flash.write_bytes(b"\xff" * TAILLE_FLASH)
        self._console = self._flash.with_suffix(".console")
        self._qemu = None
        self._bus = self._usb = None
        if not vierge:
            self.installer()

    def __enter__(self) -> Emulateur:
        return self

    def __exit__(self, *_) -> None:
        self.eteindre()
        self._flash.unlink(missing_ok=True)
        self._console.unlink(missing_ok=True)

    @property
    def console(self) -> str:
        """Ce que la carte a écrit sur sa console depuis l’allumage."""
        return self._console.read_text("utf-8", "replace")

    def _ecrire(self, debut: int, octets: bytes) -> None:
        with open(self._flash, "r+b") as f:
            f.seek(debut)
            f.write(octets)

    def installer(self) -> None:
        """Écrit le programme, et lui seul, comme une première installation ou une mise à jour."""
        fichiers = json.loads((CONSTRUIT / "flasher_args.json").read_text("utf-8"))["flash_files"]
        for debut, fichier in fichiers.items():
            self._ecrire(int(debut, 16), (CONSTRUIT / fichier).read_bytes())

    def lire(self, debut: int, taille: int) -> bytes:
        """Ce qu’il y a dans la mémoire flash, carte éteinte."""
        return self._flash.read_bytes()[debut:debut + taille]

    def garder(self, memoire: bytes) -> None:
        """Met ces octets en mémoire permanente, comme si la carte les avait gardés."""
        source, image = self._flash.with_suffix(".csv"), self._flash.with_suffix(".nvs.bin")
        source.write_text("key,type,encoding,value\nporte,namespace,,\n"
                          f"memoire,data,hex2bin,{memoire.hex()}\n", "utf-8")
        try:
            subprocess.run(_idf(["python", "-m", "esp_idf_nvs_partition_gen", "generate",
                                 f"construit/{source.name}", f"construit/{image.name}", hex(TAILLE_MEMOIRE)]),
                           check=True, capture_output=True)
            self._ecrire(DEBUT_MEMOIRE, image.read_bytes())
        finally:
            source.unlink(missing_ok=True)
            image.unlink(missing_ok=True)

    def allumer(self) -> None:
        """Démarre la carte et attend que la porte tourne."""
        self._console.write_text("")
        # « wait=on » : la carte ne démarre qu’une fois son port USB écouté, et il le reste :
        # sans personne au bout, QEMU jette ce qu’elle y écrit.
        self._lancer("-serial", f"tcp:0.0.0.0:{_PORT_USB},server=on,wait=on",
                     "-serial", f"tcp:0.0.0.0:{_PORT_BUS},server=on,wait=off",
                     "-gdb", f"tcp:127.0.0.1:{_PORT_GDB}")
        self._usb = _CableUsb(self._ecouter(_PORT_USB), self._console)
        self.attendre("la porte tourne", 90)
        self._bus = socket.create_connection(("127.0.0.1", self._port_publie()), timeout=5)

    @property
    def port_usb(self) -> int:
        """Le port TCP du port série de la prise USB, programme en marche."""
        return self._usb.port

    def _ecouter(self, port_interne: int) -> socket.socket:
        """Une connexion à ce port, dès que QEMU l’a vraiment acceptée : Docker répond avant lui."""
        fin = time.monotonic() + 90
        while True:
            assert self._qemu.poll() is None, "l’émulateur s’est arrêté"
            assert time.monotonic() < fin, "l’émulateur n’écoute pas"
            try:
                prise = socket.create_connection(("127.0.0.1", self._port_publie(port_interne)), timeout=10)
                if prise.recv(1, socket.MSG_PEEK):
                    prise.settimeout(None)
                    return prise
                prise.close()
            except (OSError, ValueError, subprocess.CalledProcessError):
                pass
            time.sleep(0.2)

    def attendre_une_installation(self) -> int:
        """Démarre la puce prête à recevoir un programme, comme le fait le câble USB, et
        rend le port TCP de son port série."""
        # « wait=on » : elle ne démarre qu’une fois écoutée, donc son premier mot n’est pas perdu.
        self._lancer("-global", "driver=esp32s3.gpio,property=strap_mode,value=0x07",
                     "-serial", f"tcp:0.0.0.0:{_PORT_BUS},server=on,wait=on")
        pret, vu, fin = b"wait uart0 download", b"", time.monotonic() + 90
        while pret not in vu:
            assert self._qemu.poll() is None, "l’émulateur s’est arrêté"
            assert time.monotonic() < fin, f"la puce n’attend pas de programme : {vu!r}"
            try:
                with socket.create_connection(("127.0.0.1", self._port_publie()), timeout=5) as serie:
                    while pret not in vu and (morceau := serie.recv(256)):
                        vu += morceau
            except (OSError, ValueError, subprocess.CalledProcessError):
                pass  # Docker ou QEMU n’écoute pas encore
            time.sleep(0.2)
        return self._port_publie()

    def _lancer(self, *options: str) -> None:
        self._qemu = subprocess.Popen(
            _idf(["qemu-system-xtensa", "-nographic", "-monitor", "none", "-machine", "esp32s3",
                  "-drive", f"file=construit/{self._flash.name},if=mtd,format=raw", *options],
                 f"--name {self._nom} --publish 127.0.0.1::{_PORT_BUS} --publish 127.0.0.1::{_PORT_USB}"),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)

    def _port_publie(self, port_interne: int = _PORT_BUS) -> int:
        port = subprocess.run(["docker", "port", self._nom, str(port_interne)],
                              check=True, capture_output=True, text=True).stdout
        return int(port.split(":")[-1])

    def eteindre(self) -> None:
        if self._qemu is None:
            return
        if self._bus:
            self._bus.close()
        if self._usb:
            self._usb.fermer()
        # « stop », pas « kill » : QEMU finit d’écrire la mémoire flash.
        subprocess.run(["docker", "stop", self._nom], capture_output=True)
        self._qemu.wait(30)
        self._qemu = self._bus = self._usb = None

    def attendre(self, motif: str, delai_s: float, fois: int = 1) -> None:
        """Attend que la console ait écrit ce motif, ce nombre de fois depuis l’allumage."""
        fin = time.monotonic() + delai_s
        while len(re.findall(motif, self.console)) < fois:
            assert self._qemu.poll() is None, f"l’émulateur s’est arrêté :\n{self.console}"
            assert time.monotonic() < fin, f"« {motif} » pas vu {fois} fois en {delai_s} s :\n{self.console}"
            time.sleep(0.05)

    def echanger(self, trame: bytes) -> bytes:
        """La réponse de la carte à une trame Modbus RTU, sur son port RS-485 ; vide si elle se tait."""
        self._bus.sendall(trame)
        reponse = b""
        self._bus.settimeout(3)
        try:
            while morceau := self._bus.recv(256):
                reponse += morceau
                self._bus.settimeout(0.3)
        except TimeoutError:
            pass
        return reponse

    def deboguer(self, *commandes: str) -> str:
        """Arrête la carte, lance ces commandes de gdb, la relâche, et rend ce qu’il a dit."""
        options = [f"-ex {_entre_quotes(c)}" for c in
                   ["set pagination off", f"target remote 127.0.0.1:{_PORT_GDB}", *commandes, "delete", "detach"]]
        resultat = subprocess.run(
            ["docker", "exec", self._nom, "bash", "-c", f"{_GDB} -q -batch {' '.join(options)} construit/thyra.elf"],
            capture_output=True, text=True, timeout=90)
        return resultat.stdout + resultat.stderr


class _CableUsb:
    """Le port série de la prise USB : recopie dans un fichier ce que la carte y écrit, et laisse
    un programme à la fois s’y brancher, sur un port TCP."""

    def __init__(self, carte: socket.socket, console: Path):
        self._carte = carte
        self._serveur = socket.create_server(("127.0.0.1", 0))
        self.port = self._serveur.getsockname()[1]
        self._branche: socket.socket | None = None
        threading.Thread(target=self._recopier, args=(console,), daemon=True).start()
        threading.Thread(target=self._servir, daemon=True).start()

    def fermer(self) -> None:
        self._serveur.close()
        self._carte.close()

    def _recopier(self, console: Path) -> None:
        with open(console, "ab", buffering=0) as f:
            try:
                while octets := self._carte.recv(4096):
                    f.write(octets)
                    if branche := self._branche:
                        try:
                            branche.sendall(octets)
                        except OSError:
                            pass  # il vient de se débrancher
            except OSError:
                pass  # la carte s’éteint

    def _servir(self) -> None:
        while True:
            try:
                prise, _ = self._serveur.accept()
            except OSError:
                return  # fermé
            with prise:
                self._branche = prise
                try:
                    while octets := prise.recv(4096):
                        self._carte.sendall(octets)
                except OSError:
                    pass
                self._branche = None


def _entre_quotes(texte: str) -> str:
    return "'" + texte.replace("'", "'\\''") + "'"
