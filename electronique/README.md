# Électronique

Les projets KiCad de la porte, **générés** depuis Python, en trois versions :

- **à la main** : deux cartes à pastilles et des modules du commerce. Source : `carte.py` ;
- **circuit nu à souder** : deux circuits imprimés (`nue-principale`, `nue-reserve`) commandés sans composants, où l’on soude les modules et les pièces de la version à la main. Source : `nue.py`, qui reprend les broches et les réseaux de `carte.py` ;
- **commandée toute faite** : deux circuits imprimés (`principale`, `reserve`) que JLCPCB fabrique et assemble. Source : `commandee.py`, qui reprend de `carte.py` les borniers, les broches de l’ESP32 et les petites pièces. Aucune carte n’a été commandée ni essayée.

Ne retouche pas un fichier KiCad à la main : change la source et régénère (la CI refuse un projet qui ne correspond plus à sa source).

## Version à la main

| Fichier | Rôle |
| --- | --- |
| `carte.py` | **La seule source** : chaque composant (référence, valeur, rôle, forme du symbole, bloc du schéma), chaque broche et son réseau ; le brochage de la DevKitC-1, l’affectation de ses broches (`AFFECTATION_ESP32`) et celles à éviter (`BROCHES_A_EVITER`) ; la consommation annoncée de chaque module ; le bornier. |
| `moteur.py` | Le moteur et sa course : vitesse, course la plus longue et sa durée maximale, données annoncées du JGY-370, force au calage et choix de la résistance de limite du DRV8871 (`resistance_ilim`, série E24). |
| `bilan.py` | La consommation (par mode, sur la réserve et au 12 V) et le dimensionnement de la réserve : une fermeture plus 24 h de veille, marge ×2. |
| `kicad.py` | Écrit le schéma (`.kicad_sch`, A3, une étiquette de réseau par broche), la bibliothèque de symboles (`thyra.kicad_sym`) et sa table (`sym-lib-table`). UUID tirés des références : deux générations donnent le même fichier. |
| `generer.py` | Écrit `thyra.kicad_sch`, `thyra.kicad_pro`, `thyra.kicad_sym`, `sym-lib-table` et `docs-site/static/electronique/modules.json` (la liste des modules, lisible par machine, et les réseaux, `reseaux`, dont la notice tire ses liaisons). |
| `exporter.py` | Exporte le schéma en PDF et en SVG avec `kicad-cli` vers `docs-site/static/electronique/schema-electronique.{pdf,svg}`, date retirée ; `--verifier` lance l’ERC de KiCad et compare aux exports commités. |

## Circuits imprimés : nus, ou commandés tout faits

| Fichier | Rôle |
| --- | --- |
| `commandee.py` | **La source** : les puces et leurs pièces, l’empreinte et la place de chacune, les pistes de puissance, l’article de chaque pièce au catalogue du fabricant (stock et date du relevé) et, hors de son catalogue, l’article qu’il doit acheter (les supercondensateurs). |
| `nue.py` | **La source des circuits nus** : les pièces de la version à la main, aux trous des cartes à pastilles, et ce qui s’imprime à leur place (nom, valeur, sens). |
| `empreintes.pretty/` | Les empreintes : celles de la bibliothèque KiCad 10, plus celles dessinées d’après les fiches : borniers, barrette de 22, supercondensateur, et chaque module des circuits nus. |
| `pcb.py` | Écrit les circuits (`.kicad_pcb`) et leur projet, avec les règles que le DRC applique. |
| `router.py` | Trace les autres pistes et les enregistre dans `<famille>/<nom>.pistes.json` (`commandee/` ou `nue/`). Se lance à la main, seulement quand une pièce ou une piste de puissance bouge ; la CI ne route rien. |
| `courants.py` | La largeur des pistes pour leur courant (règle IPC-2221) et les trajets à contrôler. |
| `equilibrage.py` | La charge des six cellules, simulée avec leur purge. |
| `fabrication.py` | Les fichiers du fabricant, dans `docs-site/static/electronique/fabrication/` : Gerbers et perçages (`.zip`) des quatre circuits, composants et positions (`.csv`) des deux à assembler, `fabrication.json`. `--verifier` lance l’ERC et le DRC, puis compare l’archive commitée. |
| `commandee/`, `nue/` | Généré : les deux projets KiCad de chaque famille, plus les pistes du routeur. |

Le sens de pose des puces (`ROTATIONS`) a été lu dans l’aperçu du fabricant avec nos fichiers, le 13 décembre 2026 (une table de la communauté en retournait plusieurs) : à contrôler encore dans cet aperçu avant de payer.

## Régénérer

```bash
modele/.venv/bin/python electronique/router.py   # seulement si une pièce a bougé
python3 electronique/generer.py
python3 electronique/exporter.py
python3 electronique/fabrication.py
```

`exporter.py` et `fabrication.py` prennent `kicad-cli` s’il est installé, sinon l’image Docker `kicad/kicad` (`IMAGE_KICAD`, même version que la CI) ; `--docker` force l’image. Commite tout ce qu’ils écrivent. La CI (`.github/workflows/electronique.yml`) relance les tests et les trois scripts (pas le routeur), et échoue si un fichier ne correspond plus ; elle garde alors les exports et les fichiers du fabricant régénérés dans l’artefact `electronique-regeneree`, à committer quand KiCad ne tourne pas en local.

Ouvrir un projet dans KiCad (10 ou plus) pour le lire est possible (touche B : remplir les plans de masse) ; une modification faite là serait écrasée à la régénération.

## Tests

Python 3.11 ou plus, sans FreeCAD. Une fois :

```bash
python3 -m venv electronique/.venv
electronique/.venv/bin/python -m pip install pytest
```

Puis `/t`, ou `cd electronique && .venv/bin/python -m pytest`.
