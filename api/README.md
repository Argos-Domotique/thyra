# Contrat d’API

Le contrat de la porte, **indépendant du transport**, et le générateur de ses deux formes. Un seul fichier source : `contrat.yaml`. Ne retouche pas les fichiers générés sous `docs-site/static/api/` : change le contrat et régénère (la CI refuse des formes qui ne correspondent plus à leur source).

| Fichier | Rôle |
| --- | --- |
| `contrat.yaml` | **La seule source** : état principal, défauts, commandes, mesures, suivi (compteur d’événements, dernier défaut et sa date), réglages et leurs valeurs d’usine, événements, paramètres des transports ; adresse Modbus de chaque élément. |
| `contrat.py` | Lit et valide le contrat : quatre valeurs d’état principal exactement, noms uniques, types connus, valeurs d’usine dans les bornes. |
| `modbus.py` | La table des registres Modbus RTU : registres d’entrée (04), de maintien (03, 06, 16), bobines (05) ; version du contrat aux registres 0 et 1 ; refuse un élément sans registre ou deux éléments sur un même registre. |
| `openapi.py` | L’OpenAPI 3.1 du transport HTTP : clé sur toute requête, routes de l’état, des mesures, des réglages et des commandes, flux SSE `GET /evenements`, webhook signé et `/webhook`. |
| `coherence.py` | Liste les éléments du contrat absents d’un transport. |
| `generer.py` | Écrit `docs-site/static/api/registres-modbus.csv`, `openapi.json` et `contrat.json` (lu par la page « Contrat d’API ») ; échoue si un élément manque sur un transport. |

## Régénérer

```bash
python3 api/generer.py
```

Demande PyYAML. La CI (`.github/workflows/contrat.yml`) lance les tests, régénère et échoue si un fichier ne correspond plus.

Une adresse Modbus publiée ne change plus ; la version du contrat augmente : mineure pour un ajout, majeure pour un changement qui casse un contrôleur.

## Tests

Python 3.11 ou plus. Une fois :

```bash
python3 -m venv api/.venv
api/.venv/bin/python -m pip install pyyaml pytest openapi-spec-validator
```

Puis `/t`, ou `cd api && .venv/bin/python -m pytest`.
