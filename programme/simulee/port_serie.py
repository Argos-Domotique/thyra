"""Le port série virtuel par lequel un contrôleur parle à la porte simulée.

C’est un pseudo-terminal : le contrôleur ouvre ``chemin`` comme un port série.
La vitesse y est sans effet, et la parité ne passe pas : l’ouvrir sans parité.
"""

from __future__ import annotations

import os
import select
import time
import tty

from .porte import TRAME_MAX, PorteSimulee

# Une trame finit au silence. 3,5 caractères (2 ms) ne se mesurent pas sur un
# ordinateur : on attend un peu plus.
SILENCE_S = 0.005
REPOS_S = 0.01


class PortSerie:
    """À fermer (``with``)."""

    def __init__(self):
        self._porte_fd, self._controleur_fd = os.openpty()
        # Octets bruts, et le port reste ouvert quand un contrôleur le quitte.
        tty.setraw(self._controleur_fd)
        self.chemin = os.ttyname(self._controleur_fd)

    def __enter__(self) -> PortSerie:
        return self

    def __exit__(self, *_) -> None:
        os.close(self._porte_fd)
        os.close(self._controleur_fd)

    def recevoir(self) -> bytes:
        """La prochaine trame, ou rien si le port se tait."""
        trame = b""
        attente = REPOS_S
        while select.select([self._porte_fd], [], [], attente)[0]:
            # Au-delà de la plus longue trame, le surplus suffit à la rendre fausse.
            trame = (trame + os.read(self._porte_fd, TRAME_MAX))[:TRAME_MAX + 1]
            attente = SILENCE_S
        return trame

    def envoyer(self, trame: bytes) -> None:
        os.write(self._porte_fd, trame)


def servir(porte: PorteSimulee, port: PortSerie, vitesse: float = 1) -> None:
    """Fait vivre la porte au rythme de l’horloge (``vitesse`` fois), sans fin."""
    avant = time.monotonic()
    while True:
        trame = port.recevoir()
        maintenant = time.monotonic()
        porte.avancer((maintenant - avant) * vitesse)
        avant = maintenant
        if trame:
            reponse = porte.echanger(trame)
            if reponse:
                port.envoyer(reponse)
