# Programme

Le programme de la carte. Il a deux parties ([ADR 0006](../docs/adr/0006-decisions-separees-des-pilotes.md)) : les **décisions**, qui ne touchent à aucun composant, et les pilotes de l’ESP32-S3, pas encore écrits. La **porte simulée** fait tourner les mêmes décisions sur un ordinateur. Rien n’a encore été essayé sur une vraie porte.

| Dossier ou fichier | Rôle |
| --- | --- |
| `decisions/porte.*` | La porte : reçoit ce que les pilotes lisent (`Entrees`), rend ce qu’ils doivent faire (`Ordres`) ; commandes, état principal, défauts, compteur d’événements. |
| `decisions/reglages.*` | Les réglages : valeurs d’usine, bornes, choix qui exigent des coordonnées. Les mêmes refus pour tous les chemins. |
| `decisions/modbus.*` | Les réponses Modbus RTU : fonctions 03, 04, 05, 06 et 16, exceptions. |
| `decisions/contrat.h` | **Généré** depuis `api/contrat.yaml` par `generer.py` : adresses, bornes, valeurs d’usine et codes. Ne pas retoucher ; la CI refuse un écart. |
| `simulee/` | La porte simulée : mécanique et composants imités (`porte_simulee.cpp`), compilation (`construction.py`), accès depuis Python (`porte.py`), port série virtuel (`port_serie.py`). |
| `lancer.py` | Lance une porte simulée sur un port série virtuel. |

## Lancer la porte simulée

Il faut macOS ou Linux, Python 3.11 ou plus et un compilateur C++17 (`c++`).

```bash
python3 programme/lancer.py --adresse 1
```

La commande affiche le port à ouvrir dans le contrôleur, **sans parité** : un port virtuel ne la transmet pas, la vraie porte parle en 8E1. `--vitesse 10` fait passer le temps dix fois plus vite.

Pas encore simulés : obstacle, blocage, bouton, apprentissage, soleil, perte de contact et coupure de courant. La course est donnée d’avance, et rien n’arrête encore un moteur dont le capteur ne voit jamais le vantail.

## Refus Modbus

| Exception | Quand |
| --- | --- |
| 01 | Fonction que la porte ne sert pas. |
| 02 | Registre inconnu ou en lecture seule ; valeur de 32 bits écrite à moitié (elle s’écrit avec la fonction 16). |
| 03 | Valeur hors bornes, choix lié au soleil sans ses deux coordonnées, coordonnée effacée alors qu’un choix l’exige, demande mal formée. |
| 04 | Commande refusée par un défaut. |

Une écriture de plusieurs registres est acceptée ou refusée en entier. Une trame au CRC faux, ou adressée à une autre porte, reste sans réponse ; la diffusion (adresse 0) aussi.

## Régénérer

```bash
python3 programme/generer.py
```

Demande PyYAML.

## Tests

Ils agissent de l’extérieur, par des trames Modbus et par le monde autour de la porte, dans un temps simulé. Une fois :

```bash
python3 -m venv programme/.venv
programme/.venv/bin/python -m pip install pyyaml pytest 'pymodbus>=3.11,<4' pyserial
```

Puis `/t`, ou `cd programme && .venv/bin/python -m pytest`. La CI (`.github/workflows/programme.yml`) les lance sur chaque PR.
