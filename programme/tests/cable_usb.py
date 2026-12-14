"""Le câble USB d’une porte simulée : un port TCP, au bout duquel le code de la page du site lui parle."""

from __future__ import annotations

import json
import socket
import subprocess
import threading
from pathlib import Path

REGLER = Path(__file__).with_name("regler.mjs")


class CableUsb:
    """À fermer (``with``). Comme la carte, la porte écrit aussi son journal sur ce port, au milieu de ses réponses."""

    JOURNAL = "I (10123) thyra: 1000 tours : é\r\n".encode()

    def __init__(self, porte, *, sourde: int = 0):
        self.porte = porte
        self._sourde = sourde  # les premières demandes perdues, comme pendant un redémarrage
        self._serveur = socket.create_server(("127.0.0.1", 0))
        self.port = self._serveur.getsockname()[1]
        self._fil = threading.Thread(target=self._servir, daemon=True)

    def __enter__(self) -> CableUsb:
        self._fil.start()
        return self

    def __exit__(self, *_) -> None:
        self._serveur.close()

    def _servir(self) -> None:
        while True:
            try:
                prise, _ = self._serveur.accept()
            except OSError:
                return
            with prise:
                try:
                    while octets := prise.recv(1024):
                        self._repondre(prise, octets)
                except OSError:
                    pass

    def _repondre(self, prise: socket.socket, octets: bytes) -> None:
        if self._sourde > 0:
            self._sourde -= 1
            return
        rendu = self.porte.echanger_usb(octets)
        self.porte.avancer(0.02)
        if not rendu:
            return
        # Un journal entier, un début de ligne, puis la réponse en deux morceaux, avec le
        # retour chariot que la console ajoute.
        rendu = rendu.replace(b"\r\n", b"\r\r\n")
        prise.sendall(self.JOURNAL + b"I (10) t: " + rendu[:5])
        prise.sendall(rendu[5:] + self.JOURNAL)


def regler(port: int, *gestes: list) -> dict:
    """Fait ces gestes avec le code de la page ; voir ``regler.mjs``."""
    resultat = subprocess.run(["node", str(REGLER), str(port), json.dumps(gestes)], capture_output=True, text=True,
                              timeout=60)
    assert resultat.returncode == 0, resultat.stderr
    return json.loads(resultat.stdout)
