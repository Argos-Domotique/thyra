# Programme

Le programme de la carte. Il a deux parties ([ADR 0006](../docs/adr/0006-decisions-separees-des-pilotes.md)) : les **décisions**, qui ne touchent à aucun composant, et les **pilotes** de l’ESP32-S3, qui ne décident rien. La **porte simulée** fait tourner les mêmes décisions sur un ordinateur. Rien n’a encore été essayé sur une vraie porte.

| Dossier ou fichier | Rôle |
| --- | --- |
| `decisions/echanges.h` | Ce que la porte échange avec ses pilotes : ce qu’ils lisent (`Entrees`), ce qu’ils doivent faire (`Ordres`, sommeil compris), ce qu’ils gardent après une coupure (`Memoire`). |
| `decisions/porte.*` | La porte : commandes, gestes du bouton, réflexes sans contact et en coupure, sommeil, état principal, défauts, compteur d’événements, LED. |
| `decisions/mouvement.*` | Le moteur tourne : depuis quand, et est-ce que quelque chose retient le vantail. |
| `decisions/apprentissage.*` | L’aller-retour lent qui apprend la course. |
| `decisions/bouton.*` | Le geste fait sur le bouton : court, long ou de 10 s. |
| `decisions/led.*` | La couleur de la LED, d’après l’état principal et les défauts. |
| `decisions/soleil.*` | Fait-il nuit ? Le crépuscule civil et le lever du jour, calculés dans la porte. |
| `decisions/reglages.*` | Les réglages : valeurs d’usine, bornes, choix qui exigent des coordonnées. Les mêmes refus pour tous les chemins. |
| `decisions/memoire.*` | La forme de la mémoire permanente : ce qu’un autre programme, plus ancien ou plus récent, sait y relire. |
| `decisions/modbus.*` | Les réponses Modbus RTU : fonctions 03, 04, 05, 06 et 16, exceptions. |
| `decisions/usb.*` | Le réglage par USB : les mêmes demandes Modbus, une par ligne de texte. |
| `seuils.py` | **Le seul endroit des seuils** d’obstacle et de blocage (courant, vitesse, durées), tirés de `electronique/moteur.py`. **Provisoires** : à calibrer à `essai-porte`. |
| `decisions/seuils.h` | **Généré** depuis `seuils.py` par `generer.py`. Ne pas retoucher ; la CI refuse un écart. |
| `decisions/contrat.h` | **Généré** depuis `api/contrat.yaml` par `generer.py` : adresses, bornes, valeurs d’usine et codes. Ne pas retoucher ; la CI refuse un écart. |
| `esp32/` | Le programme de la carte : pilotes (`main/`), partitions, réglages d’ESP-IDF, compilation et émulateur. Voir [Le programme de la carte](#le-programme-de-la-carte). |
| `simulee/` | La porte simulée : mécanique et composants imités (`porte_simulee.cpp`), compilation (`construction.py`), accès depuis Python (`porte.py`), port série virtuel (`port_serie.py`), page locale (`page.py`, `page.html`), banc d’essai que le port et la page se partagent (`banc.py`), et les calculs des pilotes de la carte rendus essayables depuis Python (`conversions.cpp`, `conversions.py`). |
| `lancer.py` | Lance une porte simulée, sa page locale et son port série virtuel. |

## Lancer la porte simulée

Il faut macOS ou Linux, Python 3.11 ou plus et un compilateur C++17 (`c++`).

```bash
python3 programme/lancer.py
```

La commande affiche deux choses : l’adresse de la **page**, à ouvrir dans un navigateur récent, et le **port série** à ouvrir dans un contrôleur. Les deux agissent sur la même porte, en même temps. Ctrl-C arrête tout ; rien n’est gardé.

| Option | Effet |
| --- | --- |
| `--taille 400x500` | Le passage, parmi les préréglages. Sans elle, `350x450`. |
| `--rangement gauche` | Le côté de rangement. Sans elle, `droite`. |
| `--neuve` | La porte n’a pas encore appris sa course. |
| `--adresse 3` | Son adresse Modbus, de 1 à 16. Sans elle, 1. |
| `--vitesse 10` | Le temps passe dix fois plus vite. |

### La page

Elle montre le vantail, la LED, l’état principal, les défauts, l’heure simulée et l’horloge de la porte. Elle n’est servie qu’à l’ordinateur qui la lance, et refuse ce qu’un autre site ouvert dans le navigateur lui demanderait.

| Geste | À savoir |
| --- | --- |
| Appuyer sur le bouton | Court, long ou 10 s. Le temps de l’appui passe d’un coup. |
| Mettre un obstacle | Sa place se compte depuis la porte fermée. Devant un vantail ouvert, il gêne la fermeture ; derrière un vantail fermé, l’ouverture. |
| Bloquer avant « ouverte » ou « fermée » | Le capteur ne voit plus le vantail : arrivée au bout, la porte se dit « bloquée ». Un vantail retenu en chemin, c’est un obstacle. |
| Débrayer, couper le 12 V | Un second clic rembraye, ou remet le 12 V. |
| Vider la pile de l’horloge | L’horloge repart de l’an 2000, jusqu’à ce qu’on la remette à l’heure. |
| Avancer l’heure | D’une minute à un jour. Un contrôleur branché ne peut pas parler pendant ce saut : au-delà du délai réglé, la porte le croit perdu, jusqu’à sa trame suivante. |
| Régler | Les réglages du contrat, avec les mêmes refus. La page n’est pas un contrôleur : s’en servir ne fait pas connaître de contrôleur à la porte. |
| Changer de porte | Taille, côté de rangement, neuve ou non. Elle part fermée, réglée comme à l’usine, à la même heure et sur le même port. |

### Le port série

Il s’ouvre **sans parité** : un port virtuel ne la transmet pas, la vraie porte parle en 8E1.

L’allure du vantail, le redémarrage de la carte et le vantail poussé à la main ne se manipulent que depuis Python (`simulee/porte.py`).

## Bouton et LED

Pour le propriétaire, la page du site [Utiliser la porte](../docs/porte/utiliser-la-porte.mdx) dit la même chose, et `tests/test_page_utilisation.py` la compare au programme : changer l’un oblige à changer l’autre.

| Geste | Ce que fait la porte |
| --- | --- |
| Court (moins de 2 s) | Fermée, ouvre. Ouverte, ferme, même entre deux essais de fermeture. En mouvement ou en apprentissage, s’arrête. Arrêtée au milieu, repart dans l’autre sens ; elle ouvre si elle vient de redémarrer. À apprendre, lance l’apprentissage. Débrayée ou en défaut verrouillé, rien. |
| Long (2 à 10 s) | Acquitte les défauts verrouillés. |
| 10 s | S’arrête, oublie sa course et son contrôleur ; garde ses réglages et ses défauts verrouillés. |

Court et long agissent quand on relâche, l’appui de 10 s dès qu’il atteint 10 s. Un bouton déjà enfoncé à la mise sous tension est ignoré jusqu’à ce qu’on le relâche.

| LED | Quand |
| --- | --- |
| Rouge | Un défaut, sauf ceux de la ligne orange ; ou la porte est arrêtée entre ses capteurs. L’apprentissage se fait en rouge : « à apprendre » dure jusqu’à sa fin. |
| Orange | Seulement « sur réserve », « contact perdu » ou « heure inconnue ». Endormie sur sa réserve, la porte éteint sa LED. |
| Vert clignotant | En mouvement, sans défaut. |
| Vert | Ouverte ou fermée, sans défaut. |

## Apprentissage

La porte part à demi-allure, dans un sens pris au hasard. Si elle bute sans quitter son capteur, elle tournait à l’envers et repart de l’autre côté. Partie du milieu, elle va d’abord au premier capteur qu’elle trouve. Elle fait ensuite un aller-retour, puis garde le sens qui ouvre, la longueur et la durée la plus lente des deux, ramenée à la pleine allure.

| Ce qui l’arrête | Défaut, en plus de « à apprendre » |
| --- | --- |
| Le vantail est retenu loin d’un capteur | « obstacle ». Un capteur muet en bout de course donne le même défaut : la porte ne sait pas encore où est le bout. |
| Aucun capteur trouvé dans la durée maximale de la plus longue course | « bloquée » |
| Débrayage | « débrayée » |
| Appui court ou « arrêter » | aucun |

Après « obstacle » ou « bloquée », un appui long acquitte, puis un appui court recommence.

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

Les mêmes règles valent sur réserve.

## Sans contact

La porte est sans contact quand aucune trame valide ne lui a été adressée depuis le délai réglé (« contact perdu »), ou quand aucun contrôleur ne lui a jamais parlé (porte autonome, sans alarme). Une trame valide a un CRC juste et son adresse, même si la porte refuse ce qu’elle demande. Après une mise sous tension, un contrôleur connu a tout le délai pour se manifester.

Elle n’agit alors qu’à un changement, et une seule fois : ce qu’on fait ensuite au bouton reste.

| Réglage | Quand la porte agit |
| --- | --- |
| Fermer « au crépuscule » | Quand la nuit tombe ; tout de suite si elle se retrouve sans contact, ou est mise sous tension, la nuit. |
| Fermer « tout de suite » | Quand elle se retrouve sans contact ou est mise sous tension. Ouverte ensuite au bouton ou au lever, elle ne se referme pas seule. |
| « Ouvrir au lever » | Quand le jour se lève alors qu’elle est déjà sans contact. Jamais en plein jour, ni parce qu’on change l’heure ou un réglage. |

Si la porte est débrayée, à apprendre ou en défaut verrouillé à ce moment-là, elle agit dès que possible : elle ferme tant qu’il fait nuit, elle ouvre tant qu’il fait jour. Elle attend aussi la fin d’un appui en cours. Un appui court qui la met en marche annule ce qui restait à faire.

La **nuit** va du crépuscule civil (soleil à 6° sous l’horizon) au lever du lendemain, décalages compris. Près des pôles, le soleil ne descend ou ne monte pas toujours assez :

| Ce jour-là | Ce que prend la porte |
| --- | --- |
| Pas de crépuscule civil | L’instant où le soleil est le plus bas. |
| Pas de lever | L’instant où le soleil est le plus haut. |
| Le soleil ne se couche pas, ou les décalages dévorent la nuit | Pas de nuit : elle reste ouverte. |

**Heure inconnue** : l’horloge dit qu’elle s’est arrêtée. C’est un défaut si un réglage utilise le soleil : fermer au crépuscule, ouvrir au lever, ou « à la tombée de la nuit » en coupure pour une porte qui a ses coordonnées. Sans contact, la porte réglée pour le crépuscule fait comme s’il faisait nuit. Un défaut apparu sans l’heure n’a pas de date.

## Coupure de courant

Pendant la coupure, seul le réglage « en coupure » compte ; ceux de la perte de contact reprennent au retour du 12 V.

| En coupure | Ce que fait la porte |
| --- | --- |
| « À la tombée de la nuit » (usine) | Ferme quand la nuit tombe. Tout de suite si la coupure vient de nuit, sans coordonnées ou l’heure inconnue. |
| « Tout de suite » | Ferme au début de la coupure. |
| « Rester » | Rien. |

Elle agit une seule fois : rouverte au bouton, elle reste ouverte jusqu’au crépuscule suivant, ou jusqu’au bout de la coupure avec « tout de suite ».

**Sommeil** : sur réserve, la porte dort après 10 s sans rien à faire. Les réveils :

| Réveil | Quand |
| --- | --- |
| Crépuscule | Seulement avec « à la tombée de la nuit », l’heure et les coordonnées connues. Sous le soleil de minuit, un jour plus tard au plus, pour recalculer. |
| 12 V revenu | Toujours. |
| Bouton | Quand on l’enfonce ou le relâche. L’appui qui la réveille compte comme les autres. |

Endormie, elle ne répond pas en Modbus et sa LED est éteinte. Elle garde ses défauts et son compteur. Le levier ne la réveille pas : si elle était débrayée au crépuscule, la rembrayer ne suffit pas, il faut un appui court pour fermer.

**Au retour du courant**, une porte fermée le reste, sauf si tout ceci est vrai : c’est elle qui avait décidé de fermer, il fait jour, « ouvrir au lever » est réglé, et elle est sans contact. Elle ouvre alors. Un contrôleur connu a d’abord tout le délai de perte de contact pour se manifester ; s’il parle, la porte lui laisse la décision. La porte s’en souvient même si sa réserve s’est vidée. Une commande « fermer », ou un vantail bougé à la main sous ses yeux, fait qu’elle n’est plus fermée « d’elle-même ».

## Refus Modbus

| Exception | Quand |
| --- | --- |
| 01 | Fonction que la porte ne sert pas. |
| 02 | Registre inconnu ou en lecture seule ; valeur de 32 bits écrite à moitié (elle s’écrit avec la fonction 16). |
| 03 | Valeur hors bornes, choix lié au soleil sans ses deux coordonnées, coordonnée effacée alors qu’un choix l’exige, demande mal formée. |
| 04 | Commande refusée par un défaut. |

Une écriture de plusieurs registres est acceptée ou refusée en entier. Une trame au CRC faux, ou adressée à une autre porte, reste sans réponse ; la diffusion (adresse 0) aussi.

## Réglage par USB

La page du site règle la porte par le port série de sa prise USB (UART0, 115 200 bauds, 8N1), où la carte écrit aussi son journal. Son dialogue est dans `docs-site/src/components/dialogueUsb.mjs`.

- **Modbus ASCII** : `:`, des chiffres hexadécimaux majuscules, une somme LRC, une fin de ligne. Une réponse peut suivre un morceau du journal : la chercher à partir de son `:`.
- **Adresse 248**, quelle que soit celle de la porte sur son bus.
- Fonctions 03, 04, 06 et 16, avec les refus du tableau ci-dessus. **Les commandes sont refusées** (exception 01) : ce chemin règle la porte, il ne la fait pas bouger sur ordre.
- Y parler ne fait pas connaître de contrôleur, et ne remplace pas celui qui se tait.
- Endormie, la porte ne répond pas.

## Le programme de la carte

Il se compile avec **Docker seul**, dans l’image officielle d’ESP-IDF, version figée dans `esp32/idf.sh` :

```bash
programme/esp32/compiler.sh
```

L’image prend environ 13 Go, une fois. Le résultat est dans `programme/esp32/construit/`. `programme/esp32/idf.sh` lance toute autre commande d’ESP-IDF : `programme/esp32/idf.sh idf.py -B construit size`.

| Fichier de `esp32/` | Rôle |
| --- | --- |
| `main/principal.cpp` | La boucle, toutes les 10 ms : lire, décider, obéir. Chien de garde de 2 s. |
| `main/moteur.*` | Le DRV8871 : 12 V moyens, que la réserve soit pleine ou non. Coupe le moteur au démarrage et à toute panne du programme, avant même de l’écrire sur la console. |
| `main/codeur.*`, `main/mesures.*` | Le chemin du vantail ; le courant du moteur et la tension de la réserve (INA219, branché sur la réserve même). |
| `main/capteurs.*`, `main/led.*` | Capteurs, levier, bouton, micro-interrupteurs d’adresse et présence du 12 V ; LED. |
| `main/horloge.*`, `main/ds3231.h` | L’horloge DS3231 : heure, heure perdue, alarme. Ses registres s’essaient sur l’ordinateur. |
| `main/sommeil.*`, `main/reprise.h` | Le sommeil profond et ses réveils ; ce que la carte garde en dormant, que la porte simulée emploie aussi. |
| `main/i2c.*` | Le bus que l’INA219 et l’horloge se partagent. |
| `main/bus.*` | Le RS-485 : 19 200 bauds, 8E1, une trame finit au silence. |
| `main/port_usb.*` | Le port série de la prise USB : le réglage, au milieu du journal. |
| `main/permanente.*` | La mémoire permanente, dans sa partition (`partitions.csv`) : réécrire le programme ne la touche pas. |
| `main/conversions.h` | Les calculs des pilotes, essayés sur l’ordinateur. |
| `main/broches.h`, `main/montage.h` | **Générés**. Ne pas retoucher ; la CI refuse un écart. |
| `emulateur.py` | La carte dans l’émulateur d’Espressif, pour `tests/test_emulateur.py` et `tests/test_installation.py`. |
| `livrer.py` | Prépare les fichiers joints à la Release. Refuse une image qui toucherait à la mémoire permanente. |
| `avertir.py` | L’avertissement « jamais essayé », en tête des notes de chaque Release. |
| `A-VERIFIER.md` | **Ce qui reste à vérifier sur une vraie carte.** |

Ni Wi-Fi ni Bluetooth : ils ne sont pas compilés. Sans réponse de l’INA219, la porte ne peut pas forcer sans le savoir : elle s’arrête dès qu’elle bouge, en « obstacle ».
**L’horloge** compte de 2000 à 2099 : une heure hors de là n’y est pas écrite. Muette, ou arrêtée depuis qu’on l’a réglée, elle rend l’heure inconnue. Une lecture manquée ne compte pas avant une seconde.

**En s’endormant**, la carte met l’alarme, éteint l’INA219, coupe le codeur et le RS-485, puis passe en sommeil profond. Si l’alarme demandée ne peut pas être mise, elle ne dort pas. **Le réveil** est un redémarrage d’environ un quart de seconde (estimation) : la porte, elle, reprend où elle en était, et un appui déjà relâché compte quand même. Après une vraie extinction, il ne reste que la mémoire permanente.

## Livrer et installer

Publier une Release suffit : `.github/workflows/livrer-programme.yml` compile le programme au tag, le joint à la Release, met l’avertissement en tête de ses notes et republie le site. Un échec se rejoue depuis l’onglet Actions, avec le tag.

| Fichier joint | Écrit à |
| --- | --- |
| `thyra-amorce.bin` | `0x0` |
| `thyra-partitions.bin` | `0x8000` |
| `thyra-porte.bin` | `0x20000` |
| `thyra-programme.json` | Nulle part : il dit la version, les adresses et les empreintes des trois autres. |

Entre `0x9000` et `0x19000` se trouve la mémoire permanente : **ne jamais réunir ces fichiers en un seul**, ni effacer toute la carte, la porte oublierait ses réglages et sa course.

Le site sert le programme de la dernière Release qui en a un, hors pré-releases (`docs-site/scripts/recuperer-programme.mjs`, lancé avant chaque build). Sa page « Installer et régler le programme » l’écrit par USB, avec `esptool-js`, l’outil d’Espressif (`docs-site/src/components/ecrireProgramme.mjs`).

## Régénérer

```bash
python3 programme/generer.py
```

Écrit `decisions/contrat.h`, `decisions/seuils.h`, `esp32/main/broches.h` (depuis `electronique/carte.py`, la source du schéma) et `esp32/main/montage.h` (depuis `electronique/moteur.py` et `bilan.py`). Demande PyYAML.

## Tests

Ils agissent de l’extérieur, par des trames Modbus, par la page locale et par le monde autour de la porte, dans un temps simulé. Le dessin de la page, lui, se vérifie à l’œil. Une fois :

```bash
python3 -m venv programme/.venv
programme/.venv/bin/python -m pip install pyyaml pytest 'pymodbus>=3.11,<4' pyserial
```

Puis `/t`, ou `cd programme && .venv/bin/python -m pytest`. La CI (`.github/workflows/programme.yml`) les lance sur chaque PR.

`tests/test_emulateur.py` démarre le programme de la carte dans l’émulateur : Docker, et `programme/esp32/compiler.sh` relancé après chaque changement, sinon ces essais sont sautés. La CI compile, puis les exige.

`tests/test_installation.py` installe le programme dans la puce émulée avec le code même de la page du site. Il lui faut en plus Node et `npm ci` dans `docs-site/`.

`tests/test_dialogue_usb.py` règle la porte simulée avec le code de cette page ; il lui faut Node. `tests/test_page_reglage.py` le refait sur la page elle-même, dans un navigateur, et y cherche la position dans les requêtes et les stockages : `npm ci`, `npm run build` et `npx playwright install chromium` dans `docs-site/`. La CI ne le lance pas.
