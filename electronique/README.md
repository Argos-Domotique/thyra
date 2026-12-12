# Schéma électronique

Le projet KiCad de la carte de la porte, **généré** depuis Python : un seul fichier source, `carte.py`. Ne retouche pas `thyra.kicad_sch` à la main : change `carte.py` et régénère (la CI refuse un projet qui ne correspond plus à sa source).

| Fichier | Rôle |
| --- | --- |
| `carte.py` | **La seule source** : chaque composant (référence, valeur, rôle, forme du symbole, bloc du schéma), chaque broche et son réseau ; le brochage de la DevKitC-1, l’affectation de ses broches (`AFFECTATION_ESP32`) et celles à éviter (`BROCHES_A_EVITER`) ; la consommation annoncée de chaque module ; le bornier. |
| `moteur.py` | Le moteur et sa course : vitesse, course la plus longue et sa durée maximale, données annoncées du JGY-370, force au calage et choix de la résistance de limite du DRV8871 (`resistance_ilim`, série E24). |
| `bilan.py` | La consommation (par mode, sur la réserve et au 12 V) et le dimensionnement de la réserve : une fermeture plus 24 h de veille, marge ×2. |
| `kicad.py` | Écrit le schéma (`.kicad_sch`, A3, une étiquette de réseau par broche), la bibliothèque de symboles (`thyra.kicad_sym`) et sa table (`sym-lib-table`). UUID tirés des références : deux générations donnent le même fichier. |
| `generer.py` | Écrit `thyra.kicad_sch`, `thyra.kicad_pro`, `thyra.kicad_sym`, `sym-lib-table` et `docs-site/static/electronique/modules.json` (la liste des modules, lisible par machine, et les réseaux, `reseaux`, dont la notice tire ses liaisons). |
| `exporter.py` | Exporte le schéma en PDF et en SVG avec `kicad-cli` vers `docs-site/static/electronique/schema-electronique.{pdf,svg}`, date retirée ; `--verifier` lance l’ERC de KiCad et compare aux exports commités. |

## Régénérer

```bash
python3 electronique/generer.py
python3 electronique/exporter.py
```

`exporter.py` prend `kicad-cli` s’il est installé, sinon l’image Docker `kicad/kicad` (`IMAGE_KICAD`, même version que la CI) ; `--docker` force l’image. Commite le projet, `modules.json` et les deux exports. La CI (`.github/workflows/electronique.yml`) relance les tests et les deux scripts, et échoue si un fichier ne correspond plus.

Ouvrir le projet dans KiCad (10 ou plus) pour le lire est possible ; une modification faite là serait écrasée à la régénération.

## Tests

Python 3.11 ou plus, sans FreeCAD. Une fois :

```bash
python3 -m venv electronique/.venv
electronique/.venv/bin/python -m pip install pytest
```

Puis `/t`, ou `cd electronique && .venv/bin/python -m pytest`.
