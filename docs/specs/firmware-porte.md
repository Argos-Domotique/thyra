# Le programme de la porte

Nom : `firmware-porte`
Type : mineure

## Problème

La porte est conçue (plans, cartes, contrat d’API), mais sa carte n’a pas de programme : elle ne peut ni ouvrir, ni fermer, ni dire où elle en est. Un contrôleur n’a rien à commander, et l’essai d’une vraie porte (`essai-porte`) ne peut pas commencer. De plus, la conception laissait des trous : une porte sans contrôleur serait toujours en alarme « contact perdu », rien ne disait comment le programme connaît la course de la porte, ni comment on règle une porte sans la brancher à un contrôleur.

## Solution

Le programme de la carte. **La porte réagit, elle ne décide pas** des règles de son usage : elle obéit au bouton et au contrôleur, et ne garde que des réflexes de sécurité (obstacle, blocage, coupure, perte de contact) et, si on l’a réglée pour, le suivi du soleil.

Cette version livre :

- le **programme** pour l’ESP32-S3, le même pour toutes les tailles de porte et les trois façons d’avoir les cartes ;
- une **porte simulée** à lancer sur un ordinateur, qui se voit, se manipule et répond en Modbus comme la vraie ;
- une page du site pour **installer le programme et régler la porte** par USB, depuis le navigateur ;
- une page **« Utiliser la porte »** : le bouton, la LED, ce que la porte fait seule.

**Aucun matériel n’existe pendant cette version.** Tout est vérifié sur ordinateur ; le premier démarrage sur une vraie carte et sur une vraie porte est l’affaire d’`essai-porte`. Le site et la Release le disent clairement.

### Commander la porte

- **Contrôleur** : Modbus RTU sur RS-485, selon le contrat, et rien d’autre. Le Wi-Fi reste éteint.
- **Sans contrôleur** : la porte marche avec son boîtier seul. Elle obéit au bouton et, si on l’a réglée pour, suit le soleil : c’est une **porte autonome**.
- Les règles du contrat s’appliquent : commandes refusées tant qu’un défaut verrouillé, « débrayée » ou « à apprendre » est actif ; « fermée » vient toujours du capteur.

### Apprentissage

- Une porte neuve ne connaît ni sa longueur de course ni son côté de rangement. Elle **ne bouge jamais d’elle-même** avant de les avoir appris.
- L’apprentissage est lancé **au bouton** : un aller-retour lent, d’un capteur à l’autre, qui donne le sens, la longueur et la durée normale de la course. Ils sont gardés après une coupure et une mise à jour.
- Tant qu’il n’est pas fait, le défaut **« à apprendre »** est actif : la porte est en alarme et refuse d’ouvrir et de fermer.
- L’obstacle est surveillé pendant l’apprentissage. Si un capteur n’est pas trouvé dans la durée maximale de la plus longue course, la porte s’arrête, « bloquée », et reste à apprendre.

### Bouton et LED

- **Appui court** : ouvre une porte fermée, ferme une porte ouverte, arrête une porte en mouvement ; **porte arrêtée au milieu** : repart dans l’autre sens que le dernier mouvement ; **porte à apprendre** : lance l’apprentissage.
- **Appui long** : acquitte les défauts verrouillés.
- **Appui de 10 s** : la porte oublie son apprentissage et son contrôleur ; elle garde ses réglages. À faire après un changement de moteur, ou quand on débranche le contrôleur pour de bon.
- **LED** : vert fixe au repos, vert clignotant en mouvement, rouge en alarme, orange sur réserve, en perte de contact ou quand l’heure est inconnue.

### Force, obstacle, blocage

Inchangé par rapport à la conception : on ne force jamais. Obstacle en fermeture : arrêt, recul jusqu’à « ouverte », nouvel essai 1 min plus tard, 3 fois au plus, puis la porte reste où elle est, défaut verrouillé. Obstacle en ouverture, course de plus de 1,5 fois sa durée normale, ou capteur attendu qui ne voit rien : arrêt, défaut verrouillé. Les seuils (courant, vitesse) sont **provisoires**, calculés d’après les annonces des vendeurs, réunis en un seul endroit et signalés comme à calibrer à `essai-porte`.

### Soleil

Le crépuscule civil et le lever sont calculés **dans la porte, chaque jour**, d’après sa position, la date et son horloge, plus les décalages réglés. Jamais d’heure fixe, jamais d’Internet.

### Perte de contact et porte autonome

- Le défaut « contact perdu » n’existe que si un contrôleur **a déjà parlé** à la porte. Elle s’en souvient après une coupure, donc reste protégée si elle redémarre pendant une panne du contrôleur.
- Les réglages « en perte de contact, fermer » et « … ouvrir au lever » s’appliquent **chaque fois que la porte est sans contact** : après une perte de contact, ou parce qu’elle n’a jamais eu de contrôleur (sans alarme, dans ce cas). Réglage d’usine inchangé : ne rien faire.
- « Au crépuscule », et le contact est perdu **alors qu’il fait déjà nuit** : la porte ferme tout de suite.
- **Le geste humain est respecté** : une porte rouverte au bouton après cette fermeture reste ouverte jusqu’au crépuscule suivant.

### Coupure de courant

- Réglage « en coupure » à trois choix, inchangé. Sur réserve, la carte dort et se réveille au crépuscule, au retour du 12 V ou sur le bouton. Pendant la coupure, seul ce réglage compte, pas ceux de la perte de contact.
- Au retour du courant, une porte fermée reste fermée jusqu’à une commande, **sauf** si toutes ces conditions sont réunies : il fait jour, « ouvrir au lever » est activé, la porte est sans contact, et c’est **elle-même** qui avait fermé. Elle rattrape alors l’ouverture manquée. Une porte fermée par quelqu’un ou par le contrôleur reste fermée. Quand un contrôleur est connu, la porte attend d’abord le délai de perte de contact.

### Heure inconnue

- Si l’horloge a perdu l’heure, le défaut **« heure inconnue »** est actif, seulement quand un réglage utilise le soleil.
- Contrôleur présent : il commande normalement et peut écrire l’heure, ce qui lève le défaut.
- Sans contact ou en coupure, une porte réglée pour fermer au crépuscule ferme **tout de suite** et n’ouvre plus d’elle-même. Le bouton marche toujours.

### Installer et régler par USB

- Une page du site (Chrome ou Edge, sur ordinateur) installe le programme sur la carte branchée en USB, puis le met à jour. Une mise à jour garde les réglages et l’apprentissage. Le fichier est aussi joint à la Release.
- La même page lit l’état, met l’horloge à l’heure et écrit les réglages du contrat. La position va du navigateur à la porte, **n’est envoyée nulle part** et n’est jamais gardée par le site.
- La page avertit : programme **jamais essayé sur une vraie porte**, jusqu’à `essai-porte`.

### Contrat d’API

- **Le transport HTTP est retiré** : contrat, OpenAPI, page du site, outils et textes. Il n’a jamais été servi et n’est pas prévu ; l’historique git le garde. Le contrat garde une source unique, servie en Modbus RTU.
- **Deux défauts ajoutés**, non verrouillés : « à apprendre » (code 6) et « heure inconnue » (code 7).
- Les descriptions qui changent de sens (contact perdu, perte de contact, coupure) sont mises à jour. Aucune adresse Modbus publiée ne bouge. Version du contrat : 1.1.

### Porte simulée

- Un programme lancé sur l’ordinateur ouvre une page locale : on voit le vantail, la LED et les défauts ; on appuie sur le bouton, on met et retire un obstacle, on bloque ou débraye la porte, on coupe le 12 V, on vide la pile de l’horloge, on avance l’heure.
- Elle fait tourner **les mêmes décisions que la carte**, pas une imitation, et répond en Modbus RTU sur un port série virtuel : un contrôleur peut être mis au point sans porte.

## User stories

1. En tant qu’utilisateur, j’ouvre, ferme et arrête la porte avec son bouton, sans contrôleur.
2. En tant qu’utilisateur, je lis l’état de la porte à la couleur de sa LED.
3. En tant qu’utilisateur, je fais repartir dans l’autre sens une porte arrêtée au milieu, d’un appui court.
4. En tant qu’utilisateur, j’acquitte un défaut verrouillé d’un appui long.
5. En tant que propriétaire, je lance l’apprentissage d’une porte neuve d’un appui court, sans saisir aucune cote.
6. En tant que propriétaire, je sais qu’une porte neuve ne bouge pas tant que je ne le lui ai pas demandé.
7. En tant que propriétaire, je fais oublier à la porte son apprentissage et son contrôleur par un appui de 10 s, sans perdre mes réglages.
8. En tant que contrôleur, j’ouvre, ferme, arrête et acquitte la porte en Modbus, et je lis pourquoi une commande est refusée.
9. En tant que contrôleur, je lis l’état principal, les défauts, les mesures et le compteur d’événements, sans rien manquer entre deux interrogations.
10. En tant que contrôleur, je vois qu’une porte est « à apprendre » au lieu de croire que je peux la commander.
11. En tant qu’utilisateur, je suis sûr que la porte s’arrête et recule sur un obstacle, et abandonne après trois essais.
12. En tant qu’utilisateur, je suis prévenu quand la porte est bloquée ou débrayée, d’après ses capteurs.
13. En tant que propriétaire d’une porte sans contrôleur, je n’ai pas d’alarme « contact perdu ».
14. En tant que propriétaire d’une porte sans contrôleur, je la règle pour fermer au crépuscule et ouvrir au lever.
15. En tant que propriétaire, la porte ferme seule la nuit quand son contrôleur est en panne, si je l’ai réglée pour, même si la panne survient en pleine nuit.
16. En tant qu’utilisateur, quand j’ouvre la porte au bouton la nuit, elle ne se referme pas sous ma main.
17. En tant que propriétaire, la porte ferme sur sa réserve pendant une coupure, selon mon réglage.
18. En tant que propriétaire d’une porte autonome, la porte rattrape l’ouverture du matin quand le courant revient en plein jour.
19. En tant que propriétaire, je suis prévenu quand l’horloge a perdu l’heure, et la porte ne reste pas ouverte la nuit pour autant.
20. En tant que propriétaire, j’installe le programme depuis le site, par USB, sans ligne de commande.
21. En tant que propriétaire, je règle la position, l’heure et les comportements de la porte par USB, et ma position ne quitte pas mon ordinateur.
22. En tant que propriétaire, je mets à jour le programme sans perdre réglages ni apprentissage.
23. En tant que propriétaire, je suis averti que le programme n’a jamais été essayé sur une vraie porte.
24. En tant que propriétaire, j’essaie la porte simulée pour comprendre ce que fera la vraie avant de la construire.
25. En tant qu’intégrateur, je mets au point mon contrôleur contre la porte simulée, en Modbus.
26. En tant qu’utilisateur, je trouve sur une page chaque geste du bouton, chaque couleur de la LED et ce que la porte fait seule.
27. En tant que mainteneur, je sais que la CI échoue si le programme ne compile plus, ne démarre plus dans l’émulateur, ou ne suit plus le contrat ou les broches de la carte.

## Décisions d’implémentation

- **ESP-IDF, en C++**, version figée, compilé dans l’image Docker officielle : rien à installer d’autre que Docker.
- **Deux parties séparées.** Les **décisions** (état, mouvement, obstacle, soleil, coupure, contact, bouton, LED, réponses Modbus) ne touchent à aucun composant : elles reçoivent le temps et les entrées, et rendent des ordres. Les **pilotes** (moteur, codeur, capteurs, courant, horloge, RS-485, mémoire, sommeil, USB) ne décident rien.
- Le même code de décision est compilé pour la carte, pour la porte simulée et pour les tests.
- Les adresses, bornes, valeurs d’usine et codes du contrat, et les broches de l’ESP32-S3, sont **générés** depuis leurs sources (contrat d’API, schéma électronique), jamais recopiés ; la CI refuse un écart.
- Les réglages, l’apprentissage et « un contrôleur a déjà parlé » sont gardés en mémoire permanente, à part du programme.
- Le réglage par USB passe par le port série de la carte (UART0, réservé à cet usage au schéma) et applique les mêmes validations que Modbus.
- Le site sert lui-même le programme de la dernière Release : un navigateur ne peut pas le lire depuis les fichiers d’une Release GitHub.
- Chien de garde actif ; moteur à l’arrêt au démarrage, au redémarrage et en cas de panne du programme.

## Tests

- **Un seul point d’essai principal** : les décisions, pilotées par une porte simulée. Un test agit comme le monde extérieur (temps, bouton, trame Modbus, obstacle, coupure) et regarde ce qui se voit : vantail, état, défauts, LED, réponses. Aucun test des rouages internes.
- Ces tests se lancent par pytest, comme ceux du modèle, de l’électronique et du contrat, dans un nouveau dossier de tests ; le temps y est simulé, donc une nuit passe en un instant.
- Éphémérides : comparées à des heures publiées, pour plusieurs latitudes et dates.
- Contrat : tests existants, adaptés au retrait de HTTP et aux deux défauts ajoutés.
- Pilotes : compilés par la CI, programme démarré dans l’émulateur de l’ESP32-S3. Ce que l’émulateur ne couvre pas (moteur, codeur, courant, sommeil réel) est listé pour `essai-porte`.
- Page d’installation : le build du site passe ; son dialogue de réglage est essayé contre la porte simulée.

## Hors périmètre

- Tout essai sur une vraie carte ou une vraie porte, et la calibration des seuils → `essai-porte`.
- Le Wi-Fi et l’HTTP : ni servis, ni prévus.
- La mise à jour à distance : elle se fait par USB, boîtier ouvert.
- Les règles d’un usage (alternance, confinement, calendrier) → le contrôleur.

## Changements apportés aux versions antérieures

| Version | Élément | Avant | Après | À annoter |
| --- | --- | --- | --- | --- |
| `conception-porte` | Transports de l’API | Modbus RTU et HTTP local sur Wi-Fi | Modbus RTU seul | #1, #7 |
| `conception-porte` | Défauts du contrat | Cinq défauts | Sept : « à apprendre » et « heure inconnue » s’ajoutent | #7 |
| `conception-porte` | Contact perdu | Actif dès que le délai passe sans trame | Seulement si un contrôleur a déjà parlé à la porte ; les réglages s’appliquent aussi à une porte sans contrôleur, sans alarme | #7 |
| `conception-porte` | Retour du courant | Une porte fermée reste fermée jusqu’à une commande | Une porte sans contact, réglée pour ouvrir au lever, rattrape l’ouverture si elle avait fermé d’elle-même | #7 |
