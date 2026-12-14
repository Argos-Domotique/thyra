# Contrat d’API

Le contrat de la porte, servi en **Modbus RTU** seulement ([ADR 0005](../docs/adr/0005-modbus-seul-transport.md)), et le générateur de ses formes publiées. Un seul fichier source : `contrat.yaml`. Ne retouche pas les fichiers générés sous `docs-site/static/api/` : change le contrat et régénère (la CI refuse des formes qui ne correspondent plus à leur source).

| Fichier | Rôle |
| --- | --- |
| `contrat.yaml` | **La seule source** : état principal, défauts, commandes, mesures, suivi (compteur d’événements, dernier défaut et sa date), réglages et leurs valeurs d’usine, paramètres de la liaison ; adresse Modbus de chaque élément. |
| `contrat.py` | Lit et valide le contrat : quatre valeurs d’état principal exactement, noms uniques, types connus, valeurs d’usine dans les bornes. |
| `modbus.py` | La table des registres Modbus RTU : registres d’entrée (04), de maintien (03, 06, 16), bobines (05) ; version du contrat aux registres 0 et 1 ; refuse un élément sans registre ou deux éléments sur un même registre. |
| `generer.py` | Écrit `docs-site/static/api/registres-modbus.csv` et `contrat.json` (lu par la page « Contrat d’API ») ; échoue si un élément n’a pas sa place dans la table. |

## Régénérer

```bash
python3 api/generer.py
```

Demande PyYAML. La CI (`.github/workflows/contrat.yml`) lance les tests, régénère et échoue si un fichier ne correspond plus.

Le programme de la carte tire aussi ses constantes du contrat : lance ensuite `python3 programme/generer.py`.

Une adresse ou un code Modbus publié ne change plus (`tests/test_adresses_publiees.py`) ; la version du contrat augmente : mineure pour un ajout, majeure pour un changement qui casse un contrôleur.

## Tests

Python 3.11 ou plus. Une fois :

```bash
python3 -m venv api/.venv
api/.venv/bin/python -m pip install pyyaml pytest
```

Puis `/t`, ou `cd api && .venv/bin/python -m pytest`.
