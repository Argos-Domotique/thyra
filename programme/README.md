# Programme

Le programme de la carte. Il a deux parties ([ADR 0006](../docs/adr/0006-decisions-separees-des-pilotes.md)) : les **décisions**, qui ne touchent à aucun composant, et les pilotes de l’ESP32-S3, pas encore écrits. La **porte simulée** fait tourner les mêmes décisions sur un ordinateur. Rien n’a encore été essayé sur une vraie porte.

| Dossier ou fichier | Rôle |
| --- | --- |
| `decisions/porte.*` | La porte : reçoit ce que les pilotes lisent (`Entrees`), rend ce qu’ils doivent faire (`Ordres`) ; commandes, état principal, défauts, compteur d’événements. |
| `decisions/reglages.*` | Les réglages : valeurs d’usine, bornes, choix qui exigent des coordonnées. Les mêmes refus pour tous les chemins. |
| `decisions/modbus.*` | Les réponses Modbus RTU : fonctions 03, 04, 05, 06 et 16, exceptions. |
| `seuils.py` | **Le seul endroit des seuils** d’obstacle et de blocage (courant, vitesse, durées), tirés de `electronique/moteur.py`. **Provisoires** : à calibrer à `essai-porte`. |
| `decisions/seuils.h` | **Généré** depuis `seuils.py` par `generer.py`. Ne pas retoucher ; la CI refuse un écart. |
| `decisions/contrat.h` | **Généré** depuis `api/contrat.yaml` par `generer.py` : adresses, bornes, valeurs d’usine et codes. Ne pas retoucher ; la CI refuse un écart. |
| `simulee/` | La porte simulée : mécanique et composants imités (`porte_simulee.cpp`), compilation (`construction.py`), accès depuis Python (`porte.py`), port série virtuel (`port_serie.py`). |
| `lancer.py` | Lance une porte simulée sur un port série virtuel. |

## Lancer la porte simulée

Il faut macOS ou Linux, Python 3.11 ou plus et un compilateur C++17 (`c++`).

```bash
python3 programme/lancer.py --adresse 1
```

La commande affiche le port à ouvrir dans le contrôleur, **sans parité** : un port virtuel ne la transmet pas, la vraie porte parle en 8E1. `--vitesse 10` fait passer le temps dix fois plus vite.

Pas encore simulés : bouton, apprentissage, soleil, perte de contact et coupure de courant. La course est donnée d’avance. Obstacle, allure du vantail, capteur muet et débrayage se manipulent depuis Python (`simulee/porte.py`), pas encore depuis `lancer.py`.

## Obstacle et blocage

La porte se croit retenue quand le courant dépasse son seuil, ou quand le codeur n’avance presque plus.

| Ce qui arrive | Ce que fait la porte |
| --- | --- |
| Retenue en fermeture | Recule jusqu’à « ouverte », réessaie 1 min après y être arrivée. Au troisième essai manqué, s’arrête où elle est : « obstacle ». |
| Retenue en ouverture, recul compris | S’arrête : « obstacle ». |
| Retenue au bout de sa course, sans que le capteur attendu la voie | S’arrête : « bloquée ». |
| Course de plus de 1,5 fois sa durée normale | S’arrête : « bloquée ». |
| Débrayée | S’arrête, abandonne ses essais et refuse « ouvrir » et « fermer ». |

Pendant les essais, « fermer » est accepté sans rien changer ; « ouvrir » et « arrêter » y mettent fin. Aucun défaut n’est signalé avant le troisième essai manqué.

Après une mise sous tension ou un débrayage, la porte ne sait pas où est son vantail tant qu’un capteur ne l’a pas vu. D’ici là, un capteur muet passe pour un obstacle.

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

Écrit `decisions/contrat.h` et `decisions/seuils.h`. Demande PyYAML.

## Tests

Ils agissent de l’extérieur, par des trames Modbus et par le monde autour de la porte, dans un temps simulé. Une fois :

```bash
python3 -m venv programme/.venv
programme/.venv/bin/python -m pip install pyyaml pytest 'pymodbus>=3.11,<4' pyserial
```

Puis `/t`, ou `cd programme && .venv/bin/python -m pytest`. La CI (`.github/workflows/programme.yml`) les lance sur chaque PR.
