# À vérifier sur une vraie carte

Pour `essai-porte`. Le programme est compilé, et démarré dans l’émulateur de l’ESP32-S3 ; ses décisions sont éprouvées face à une porte simulée. Rien de ce qui suit n’a été vu. Le vantail reste **débrayé, ou le moteur débranché**, tant que la première partie n’est pas faite.

## Avant de brancher le moteur

- [ ] **Moteur à l’arrêt** : IN1 et IN2 (GPIO13 et 14) restent à 0 V à la mise sous tension, pendant un redémarrage et pendant l’installation par USB. Entre la remise à zéro de la puce et le programme, seuls les rappels internes du DRV8871 les tiennent.
- [ ] **Panne du programme** : moteur en marche, IN1 et IN2 tombent à 0 V dès la panne. L’émulateur montre que l’arrêt est appelé, pas le niveau des broches.
- [ ] **Chien de garde** : une boucle figée redémarre la carte en 2 s. L’émulateur ne le fait jamais expirer.
- [ ] **Contacts** : les deux capteurs, le levier et le bouton se lisent fermés quand ils le sont, sans rebond ; l’adresse est celle des micro-interrupteurs, plus 1.
- [ ] **3,3 V des périphériques** : présent quand GPIO1 est bas.
- [ ] **LED** : vert, rouge, et un orange qui se distingue des deux (part de vert dans `main/led.cpp`).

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
