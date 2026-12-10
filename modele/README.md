# Modèle FreeCAD

Le modèle paramétrique de la porte, en Python, piloté par FreeCAD (sur le modèle de `plans/` d’alektor).

| Fichier | Rôle |
| --- | --- |
| `parametres.py` | **Le seul fichier de paramètres** : les préréglages (« 350 × 450 », « 400 × 500 »), la plage du passage (250–600 × 300–700 mm, cotes hors plage refusées), le côté de rangement (gauche ou droite, vu du côté protégé) l’épaisseur du vantail et la marge libre dans le boîtier (`MARGE_BOITIER`). |
| `generer.py` | Script `freecadcmd` : régénère les livrables. |
| `porte/modele.py` | Construit la porte (cadre, guidage, vantail, capot, puis le boîtier), fermée ou ouverte, rangée à droite ou en miroir à gauche ; ses cotes de dessin et les trous de fixation. |
| `porte/boitier.py` | Le boîtier (boîte Gewiss 44 choisie une taille au-dessus du besoin), la motorisation (platine, JGY-370, arbre, joint à lèvre, pignon), le débrayage, la carte, les capteurs reed et l’aimant ; l’engrenage module 1. |
| `porte/piece.py` | Une pièce : forme FreeCAD et débit ; `Collecte` les range par groupe et les nomme. |
| `porte/export.py` | La vue 3D glTF binaire, un matériau par matériau réel, déterministe. |
| `porte/livrables.py` | Écrit un `.glb` par préréglage dans un dossier. |
| `comparer_livrables.py` | Copié d’alektor : compare les livrables commités à une régénération (les `.glb` par ce qu’ils disent du modèle, à 2 mm près). |

## Régénérer

FreeCAD 26.3 (même version que la CI) :

```bash
freecadcmd modele/generer.py
```

Sous macOS : `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd modele/generer.py`.

Les livrables vont dans `docs-site/static/porte/` : **commite-les**. La CI (`.github/workflows/modele.yml`) relance le script, puis les tests, et échoue s’ils ne correspondent plus au modèle.

## Tests

Les tests tournent avec le Python de FreeCAD. Une fois, créer le venv depuis lui :

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/python -m venv --system-site-packages modele/.venv
modele/.venv/bin/python -m pip install pytest
```

Puis `/t`, ou `cd modele && .venv/bin/python -m pytest`. `tests/conftest.py` rend les modules FreeCAD importables (`FREECAD_LIB` pour un autre emplacement) et relance la suite sous `freecadcmd`, comme la CI (`THYRA_SANS_FREECADCMD=1` garde le venv).
