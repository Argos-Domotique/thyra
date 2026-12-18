"""Lance une porte simulée : une page locale pour la voir et agir sur elle, un port série pour la commander.

    python3 programme/lancer.py [--taille 350x450] [--rangement droite] [--neuve] [--adresse 1] [--vitesse 1]
"""

from __future__ import annotations

import argparse
import time

from simulee.banc import Banc, tailles
from simulee.page import PageLocale
from simulee.port_serie import PortSerie, servir


def main() -> None:
    options = argparse.ArgumentParser(description="Lance une porte simulée, sa page locale et son port série virtuel.")
    options.add_argument("--taille", default="350x450", choices=tailles(), help="passage, en millimètres")
    options.add_argument("--rangement", default="droite", choices=("gauche", "droite"),
                         help="côté où se range le vantail, vu du côté protégé")
    options.add_argument("--neuve", action="store_true", help="la porte n’a pas encore appris sa course")
    options.add_argument("--adresse", type=int, default=1, choices=range(1, 17), metavar="1-16",
                         help="adresse Modbus de la porte")
    options.add_argument("--vitesse", type=float, default=1,
                         help="combien de fois plus vite que l’horloge passe le temps")
    choix = options.parse_args()

    with (Banc(adresse=choix.adresse, heure_utc=int(time.time()), taille=choix.taille,
               rangement=choix.rangement, neuve=choix.neuve) as banc,
          PortSerie() as port, PageLocale(banc) as page):
        print(f"Porte simulée à l’adresse {choix.adresse}, port sans parité (Ctrl-C pour arrêter) : "
              f"{port.chemin}", flush=True)
        print(f"Page à ouvrir dans un navigateur de cet ordinateur : {page.adresse}", flush=True)
        try:
            servir(banc, port, choix.vitesse)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
