"""La page locale de la porte simulée : on la voit et on agit sur elle.

Servie à cet ordinateur seulement : elle n’écoute que sur la boucle locale, et
refuse ce qu’un autre site ouvert dans le navigateur lui demanderait.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from .banc import Banc, Refus, description

PAGE = Path(__file__).resolve().parent / "page.html"
BOUCLE_LOCALE = "127.0.0.1"


class PageLocale:
    """À fermer (``with``)."""

    def __init__(self, banc: Banc):
        self._serveur = ThreadingHTTPServer((BOUCLE_LOCALE, 0), _reponses(banc))  # 0 : un port libre
        self.adresse = f"http://{BOUCLE_LOCALE}:{self._serveur.server_port}/"
        Thread(target=self._serveur.serve_forever, daemon=True).start()

    def __enter__(self) -> PageLocale:
        return self

    def __exit__(self, *_) -> None:
        self._serveur.shutdown()
        self._serveur.server_close()


def _reponses(banc: Banc) -> type[BaseHTTPRequestHandler]:
    class Reponses(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if not self._d_ici():
                self._repondre_json(403, {"refus": "page servie à cet ordinateur seulement"})
            elif self.path == "/":
                self._repondre(200, "text/html", PAGE.read_bytes())
            elif self.path == "/etat":
                self._repondre_json(200, banc.voir())
            elif self.path == "/description":
                self._repondre_json(200, description())
            else:
                self._repondre_json(404, {"refus": "page inconnue"})

        def do_POST(self) -> None:
            corps = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if not self._d_ici():
                self._repondre_json(403, {"refus": "page servie à cet ordinateur seulement"})
            elif self.path != "/gestes":
                self._repondre_json(404, {"refus": "page inconnue"})
            else:
                try:
                    self._repondre_json(200, banc.agir(**json.loads(corps)))
                except Refus as refus:
                    self._repondre_json(400, {"refus": str(refus)})
                except (TypeError, ValueError):
                    self._repondre_json(400, {"refus": "demande mal formée"})

        def _d_ici(self) -> bool:
            """Faux si la demande vient d’un autre site, ou par un nom qu’il aurait fait pointer ici."""
            hotes = [f"{nom}:{self.server.server_port}" for nom in (BOUCLE_LOCALE, "localhost")]
            origine = self.headers.get("Origin")
            return self.headers.get("Host") in hotes and (origine is None or origine in [f"http://{h}" for h in hotes])

        def _repondre_json(self, code: int, contenu: dict) -> None:
            self._repondre(code, "application/json", json.dumps(contenu).encode())

        def _repondre(self, code: int, type_mime: str, corps: bytes) -> None:
            self.send_response(code)
            self.send_header("Content-Type", f"{type_mime}; charset=utf-8")
            self.send_header("Content-Length", str(len(corps)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corps)

        def log_message(self, *_) -> None:
            pass  # la page interroge la porte dix fois par seconde

    return Reponses
