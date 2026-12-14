"""Lance une porte simulée, commandée en Modbus RTU sur un port série virtuel.

    python3 programme/lancer.py [--adresse 1] [--vitesse 1]
"""

from __future__ import annotations

import argparse
import time

from simulee.port_serie import PortSerie, servir
from simulee.porte import PorteSimulee


def main() -> None:
    options = argparse.ArgumentParser(description="Lance une porte simulée sur un port série virtuel.")
    options.add_argument("--adresse", type=int, default=1, choices=range(1, 17), metavar="1-16",
                         help="adresse Modbus de la porte")
    options.add_argument("--vitesse", type=float, default=1,
                         help="combien de fois plus vite que l’horloge passe le temps")
    choix = options.parse_args()

    with PorteSimulee(adresse=choix.adresse, heure_utc=int(time.time())) as porte, PortSerie() as port:
        print(f"Porte simulée à l’adresse {choix.adresse}, port sans parité (Ctrl-C pour arrêter) : "
              f"{port.chemin}", flush=True)
        try:
            servir(porte, port, choix.vitesse)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
