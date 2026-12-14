# À vérifier sur une vraie carte

Pour `essai-porte`. Le programme est compilé, et démarré dans l’émulateur de l’ESP32-S3 ; ses décisions sont éprouvées face à une porte simulée. Rien de ce qui suit n’a été vu. Le vantail reste **débrayé, ou le moteur débranché**, tant que la première partie n’est pas faite.

## Avant de brancher le moteur

- [ ] **Moteur à l’arrêt** : IN1 et IN2 (GPIO13 et 14) restent à 0 V à la mise sous tension, pendant un redémarrage et pendant l’installation par USB. Entre la remise à zéro de la puce et le programme, seuls les rappels internes du DRV8871 les tiennent.
- [ ] **Panne du programme** : moteur en marche, IN1 et IN2 tombent à 0 V dès la panne. L’émulateur montre que l’arrêt est appelé, pas le niveau des broches.
- [ ] **Chien de garde** : une boucle figée redémarre la carte en 2 s. L’émulateur ne le fait jamais expirer.
- [ ] **Contacts** : les deux capteurs, le levier et le bouton se lisent fermés quand ils le sont, sans rebond ; l’adresse est celle des micro-interrupteurs, plus 1.
- [ ] **3,3 V des périphériques** : présent quand GPIO1 est bas.
- [ ] **LED** : vert, rouge, et un orange qui se distingue des deux (part de vert dans `main/led.cpp`).

## Installation par USB

La page du site a écrit le programme dans la puce émulée, sans toucher à la mémoire permanente. Ni le câble, ni la puce USB de la carte, ni ses boutons n’ont été vus.

- [ ] **Depuis la page**, ESP32 seul sur la table, prise « UART » : Chrome et Edge, sous Windows, macOS et Linux. Le port apparaît, l’écriture va au bout, la carte redémarre seule.
- [ ] **Sans appuyer sur BOOT** : le câble met seul la carte en attente. Sinon le dire sur la page dès le début.
- [ ] **Câble arraché** en pleine écriture : recommencer suffit, réglages et apprentissage sont toujours là.
- [ ] **ESP32 enfiché**, 12 V coupé mais réserve chargée : le 5 V de la carte et celui de l’USB se rencontrent. Tant que ce n’est pas vérifié, la page demande de sortir l’ESP32 de ses supports pour l’installer.

## Réglage par USB

Essayé avec le code de la page face à la porte simulée, et à la carte émulée sans horloge. Se fait ESP32 enfiché, 12 V présent.

- [ ] **Avant de brancher l’USB** : la diode D1 de la DevKitC-1 (prise UART vers la broche 5V) est là. Elle est sur le schéma d’Espressif (v1.1) ; une copie peut ne pas l’avoir, et le 5 V de la porte remonterait dans l’ordinateur.
- [ ] **12 V présent**, câble branché : aucun courant ne va de la carte vers l’ordinateur, ni de l’USB vers la réserve. Espressif dit ses façons d’alimenter la carte exclusives l’une de l’autre.
- [ ] **12 V coupé, USB branché** : mesurer ce qui remonte par l’abaisseur vers la réserve. Tant que ce n’est pas vérifié, la page demande de retirer l’USB avant de couper le 12 V.
- [ ] **Brancher, « Lire la porte », « Terminer »**, sous Windows, macOS et Linux : la carte ne redémarre pas, ou la page attend son retour.
- [ ] **« Mettre à l’heure »** : l’horloge garde l’heure, et la page la dit à l’heure.
- [ ] **Câble arraché** pendant une écriture : réglages d’avant ou nouveaux, jamais un mélange.

## Moteur et codeur

- [ ] **Sens** : en rotation « directe », le codeur croît. Sinon la porte se dit retenue dès le départ, dans les deux sens : échanger les voies A et B, ou les deux fils du moteur.
- [ ] **Codeur** : 26 400 fronts par tour de pignon. Le chemin mesuré au réglet est celui qu’elle compte ; sinon corriger `electronique/moteur.py` (réducteur annoncé de 1:576 à 1:600).
- [ ] **Aucun front perdu** sur un aller-retour : la course se retrouve à 1 mm près.
- [ ] **12 V moyens** au moteur, réserve pleine (15 V) comme presque vide, et hachage à 20 kHz inaudible.
- [ ] **Demi-allure** : la vitesse est bien la moitié, vantail chargé. La durée normale apprise en dépend.

## Courant et réserve

- [ ] **INA219** : il répond, et le courant affiché est celui d’un ampèremètre en série **avec le moteur**, à pleine allure et à demi-allure. Le programme le déduit de celui de la réserve.
- [ ] **INA219 débranché** : la porte s’arrête en moins d’une seconde, en « obstacle ».
- [ ] **Tension de la réserve** : celle d’un voltmètre.
- [ ] **Seuils d’obstacle** (`programme/seuils.py`), tous provisoires : force au bord du vantail, faux obstacles par temps froid ou rail sale.

## Horloge

- [ ] **L’heure tient** carte éteinte, sur la pile, et se relit juste après 24 h.
- [ ] **Pile ôtée**, carte éteinte : « heure inconnue » au démarrage, jusqu’à ce qu’on écrive l’heure.
- [ ] **Moteur en marche**, l’heure ne devient jamais inconnue.

## Coupure, sommeil et réveils

L’émulateur montre que la carte demande à dormir et surveille les bonnes broches. Il ne dort pas, et ne réveille rien.

- [ ] **12 V** : 2,8 V sur GPIO2 quand il est là, 0 V quand il manque. Moteur en marche et réserve en charge, la porte ne se dit jamais « sur réserve ».
- [ ] **Réveils**, un par un : le 12 V revient ; le bouton s’enfonce ; le bouton se relâche, s’il était enfoncé en s’endormant ; l’alarme sonne, à l’heure dite.
- [ ] **Rien d’autre ne la réveille** pendant une nuit entière.
- [ ] **Au réveil** : mêmes défauts, même dernier défaut et sa date, même compteur ; le vantail retrouve sa position à 1 mm près.
- [ ] **Appui bref** (0,1 s) sur la porte endormie : il compte. Appui de 2,5 s : il acquitte, sans bouger.
- [ ] **Durée du réveil**, du bouton au premier tour : 250 ms supposées (`main/reprise.h`).
- [ ] **Consommation endormie** : ≈ 5 mW supposés (`electronique/bilan.py`), INA219 éteint, codeur et RS-485 sans 3,3 V, LED d’alimentation de la DevKitC-1 retirée. Mesurer aussi sa LED RGB, éteinte mais alimentée.
- [ ] **Moteur** : IN1 et IN2 restent à 0 V pendant tout le sommeil, par les seuls rappels du DRV8871.
- [ ] **24 h de coupure** puis une fermeture, sur une réserve pleine.

## Bus RS-485

- [ ] Un contrôleur lit et commande la porte à 19 200 bauds, **parité paire**, au bout d’un câble de la longueur prévue.
- [ ] Le module change de sens à temps : première et dernière lettre de chaque réponse intactes.
- [ ] La porte ne se répond pas à elle-même si le module lui renvoie ce qu’elle émet.
- [ ] Trois portes sur le même bus, trois adresses.

## Mémoire permanente

- [ ] Réglages et apprentissage survivent à une coupure complète, à une mise à jour par USB, et à une coupure au moment même où ils s’écrivent.
- [ ] Écrire en mémoire pendant une course ne saccade ni le moteur ni la détection d’obstacle.

## Radio

- [ ] Aucun réseau Wi-Fi ni Bluetooth émis par la carte. Ils ne sont pas compilés.
