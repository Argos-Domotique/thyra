"""Régénère les livrables du modèle depuis parametres.py.

    freecadcmd modele/generer.py

Écrit dans docs-site/static/porte/ (publié avec la documentation), par
préréglage, une vue 3D glTF binaire (.glb), la liste des pièces chiffrée
(.csv, au prix de modele/prix.csv), les plans A3 de fabrication (.pdf, et leur
aperçu .svg pour le site), la fiche d’intégration (.json, consommation lue dans
docs-site/static/electronique/modules.json) et la notice de montage (.json et
une image .svg par sous-étape), plus la liste d’achat et les sous-étapes des
circuits nus et des cartes commandées ; et une fois le catalogue de
quincaillerie (catalogue.glb, catalogue.json), la vue 3D de ces circuits
(cartes-nues.glb, cartes-commandees.glb) et la comparaison des trois façons
(cartes-comparees.json). Ces fichiers sont commités ; la CI
relance ce script et échoue s’ils ne correspondent plus au modèle.

freecadcmd importe ce fichier comme un module (pas en __main__) et rend 0 même
sur une exception : on sort donc explicitement avec un code d’erreur.
"""

import os
import sys
import traceback
from pathlib import Path

ICI = Path(__file__).resolve().parent
SORTIE = ICI.parent / "docs-site" / "static" / "porte"

sys.path.insert(0, str(ICI))


def main() -> int:
    try:
        from parametres import PREREGLAGES
    except ValueError as erreur:  # un préréglage hors plage est refusé dès l’import
        sys.stderr.write(f"parametres.py : {erreur}\n")
        return 2
    from porte.livrables import ecrire_livrables

    for chemin in ecrire_livrables(SORTIE, PREREGLAGES):
        sys.stderr.write(f"écrit {chemin.relative_to(ICI.parent)}\n")
    return 0


try:
    code = main()
except Exception:
    traceback.print_exc()
    code = 1
sys.stderr.flush()
sys.stdout.flush()
os._exit(code)
