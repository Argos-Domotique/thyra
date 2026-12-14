# Concevoir la porte

Nom : `conception-porte`
Type : documentation (pas de Release)

## Problème

Le propriétaire veut une porte automatique coulissante qu’il construit lui-même, avec des pièces du commerce remplaçables, et qu’un contrôleur commande par une API publiée. Aucune porte du commerce ne convient (voir `docs/dev/recherches/portes-du-commerce.md`). Aujourd’hui la porte n’existe que comme intention : pas de cotes, pas de liste de pièces, pas de prix, pas de schéma, pas de contrat. Le poulailler alektor attend cette version (`choix-portes`) pour dessiner ses trois portes et les chiffrer, et sa version `choix-coffret` attend la consommation et la liaison de la porte.

## Solution

Thyra est un **produit complet et autonome** : rien dans le dépôt n’est propre au poulailler. Ce qu’on a pensé pour alektor devient des réglages génériques de la porte ; alektor n’est qu’un usage parmi d’autres, dont le site ne parle pas. Seul `docs/contexte.md` raconte l’origine du produit.

Cette version livre, sans construire de porte ni écrire le programme de la carte :

- un **modèle 3D paramétrique** (FreeCAD piloté par Python) d’une porte coulissante horizontale ;
- pour chaque **préréglage**, une vue 3D, des plans A3, une liste des pièces chiffrée et une fiche d’intégration lisible par machine ;
- le **schéma électronique** de la carte ;
- le **contrat d’API**, indépendant du transport, et ses deux formes, Modbus RTU et HTTP ;
- les **pages du site de documentation** qui présentent tout cela au propriétaire.

### Mécanique

- **Porte paramétrique à coulissement horizontal.** Passage de 250 à 600 mm de large et de 300 à 700 mm de haut ; le modèle refuse des cotes hors plage. Deux préréglages nommés par leurs cotes : « 350 × 450 » et « 400 × 500 ». Le côté de rangement du vantail est un paramètre, gauche ou droite (le modèle se dessine en miroir).
- **Un ensemble sur cadre.** Un cadre en aluminium porte les glissières, la crémaillère, le boîtier, les capteurs et le capot. Il se fixe au mur ou à la clôture par des trous cotés : c’est l’interface de montage publiée.
- **Guidage.**
  - En haut : le vantail est suspendu dans un U en aluminium, sur des patins PEHD.
  - En bas : le chant du vantail glisse dans une fente formée de deux cornières écartées, **ouverte en dessous** (litière et saleté tombent au lieu de s’accumuler), pour toutes les poses.
  - Le vantail est engagé d’au moins 10 mm en haut et en bas : aucun jour ne laisse faire levier.
- **Finitions et sécurité.** Capot en aluminium sur la crémaillère et le vantail rangé ; angles arrondis R ≥ 5 mm ; boudin EPDM sur le bord de fermeture. Vantail en aluminium, 4 mm pour le préréglage 350 × 450 et 3 mm pour le 400 × 500 (sous réserve de l’essai).
- **Entraînement.** Moteur 12 V à vis sans fin JGY-370, 10 tr/min, avec codeur à effet Hall ; pignon module 1 de 20 dents sur une crémaillère vissée sur le chant haut du vantail (≈ 10,5 mm/s, ≈ 35 à 40 s par course). La vis sans fin bloque le vantail dans les deux sens. Couples annoncés par les vendeurs seulement : mesurés à `essai-porte`.
- **Boîtier électronique propre à la porte.** Boîte étanche du commerce, qu’un vendeur en ligne propose vraiment : Gewiss GW 44 208 (IP56, 240 × 190 × 90 mm dedans) ; le moteur se fixe sur une platine adaptatrice, pour accepter un autre moteur ou d’autres modules. L’arbre sort par un joint à lèvre, qui monte et descend avec lui quand on débraye. Les câbles entrent par deux presse-étoupes sous la boîte, pour que l’eau ne remonte pas le long des câbles ; le câble du bus suit un chemin dessiné, en boucle sous la boîte puis le long du cadre et du mur, loin du passage. Le boîtier est fixé au-dessus du cadre, à la limite entre le passage et la zone de rangement. Aucune pièce imprimée en 3D n’est obligatoire.
- **Déblocage manuel.** Un levier à ressort sur le boîtier sort le pignon de la crémaillère ; on pousse alors le vantail à la main. Un contact signale « débrayée » et la carte refuse tout mouvement tant que la porte l’est. Le levier est du côté du mécanisme ; la notice de pose impose de monter ce côté du côté protégé (jamais manœuvrable depuis le côté d’où vient un prédateur).

### Électronique

- **Trois façons d’avoir l’électronique, au choix du propriétaire**, avec les mêmes fonctions, le même programme, les mêmes borniers et la même place dans la boîte : à la main sur cartes à pastilles, sur circuit nu à souder, ou commandée toute faite.
- **À la main : modules du commerce sur deux cartes à pastilles** (la carte principale, 120 × 80 mm, et celle de la réserve, 90 × 50 mm) et un chargeur à part : ESP32-S3 DevKitC-1 (Espressif), pilote DRV8871, mesure du courant INA219, émetteur-récepteur RS-485 en 3,3 V, horloge DS3231 sur pile, abaisseur 12 → 5 V, chargeur des supercondensateurs, détection de coupure du 12 V.
- **Circuit nu à souder : deux circuits imprimés commandés sans composants**, aux mêmes dimensions et aux mêmes trous de fixation, faits pour les mêmes modules du commerce et les mêmes pièces à pattes que la version à la main : tout se soude au fer ordinaire, aucune puce à souder. Les pistes remplacent les fils entre les pièces. Le dépôt publie les fichiers à envoyer au fabricant, vérifiés par la CI ; la notice montre comment souder chaque pièce sur le circuit nu.
- **Commandée toute faite : deux circuits imprimés** aux mêmes dimensions et aux mêmes trous de fixation, fabriqués et assemblés par un service en ligne (JLCPCB ou équivalent). Les modules y sont remplacés par leurs puces, déjà soudées ; l’ESP32-S3 DevKitC-1 reste une carte du commerce, enfichée. Le dépôt publie les fichiers à envoyer au fabricant, vérifiés par la CI. Aucune liaison n’est à souder à la main.
- **Commandes locales** : micro-interrupteurs d’adresse Modbus, une LED tricolore visible et un bouton local (côté protégé). LED : vert fixe au repos, vert clignotant en mouvement, rouge en alarme, orange sur réserve ou en perte de contact. Bouton : un appui court ouvre, ferme ou arrête ; un appui long acquitte. La porte est utilisable sans aucun contrôleur.
- **Capteurs de position** : deux capteurs reed étanches (ouverte, fermée), aimant sur le vantail. L’état « fermée » vient du capteur, jamais du moteur.
- **Réserve d’énergie** : supercondensateurs (≈ 6 × 100 F en série, ≈ 1 500 J utiles), dimensionnés pour une fermeture complète plus 24 h de veille, avec une marge ×2. Recharge limitée à ≈ 0,5 A par porte.
- **Schéma** dessiné dans KiCad ; PDF et SVG exportés par `kicad-cli` et vérifiés par la CI.

### Comportements (contrat que `firmware-porte` implémentera)

- **État principal**, très simple, vu de l’extérieur : une seule valeur parmi **« ouverte »**, **« fermée »**, **« en mouvement »**, **« alarme »**. Une porte arrêtée entre deux capteurs sans mouvement commandé est en « alarme ». Le détail (quel défaut, mesures, réglages) existe mais reste secondaire, à côté de cet état principal.
- **Défauts** (détail de l’alarme) : bloquée, obstacle, débrayée, sur réserve, contact perdu.
- **Force et obstacle.** On ne force jamais.
  - Plafond matériel ≈ 50 N au calage, mesurés au bord du vantail (limite de courant du DRV8871, valeur à calibrer à l’essai).
  - Détection logicielle par le courant (INA219) et la vitesse (codeur).
  - Obstacle en fermeture : arrêt, recul jusqu’à « ouverte », nouvel essai 1 min plus tard, 3 fois au plus. Ensuite la porte reste où elle est, défaut verrouillé et alarme.
  - Obstacle en ouverture, ou course de plus de 1,5 fois la durée normale : arrêt, défaut verrouillé.
  - Un défaut verrouillé ne se lève que par la commande « acquitter » (API ou appui long).
- **Heures du soleil, facultatives.** Si des coordonnées sont écrites dans la porte à l’installation (par l’API, stockées dans la porte, jamais dans le dépôt), la carte calcule les éphémérides avec l’horloge DS3231 : crépuscule civil plus un décalage (30 min par défaut), lever du jour plus un décalage. L’heure est remise à jour par Modbus ou NTP. Pas de capteur de lumière.
- **Coupure de courant**, réglage à trois choix :
  - « fermer à la tombée de la nuit » (par défaut) : la porte reste où elle est le jour et se ferme au crépuscule si le courant n’est pas revenu, ou tout de suite si la coupure survient de nuit ; sans coordonnées, elle ferme tout de suite ;
  - « fermer tout de suite » ;
  - « rester ».
  Au retour du courant, une porte fermée reste fermée jusqu’à une commande.
- **Perte de contact** : aucune trame valide adressée à la porte depuis un délai réglable (10 min par défaut). Deux réglages :
  - « en perte de contact, fermer » : jamais, au crépuscule (plus décalage) ou tout de suite ;
  - « en perte de contact, ouvrir au lever du jour (plus décalage) » : oui ou non.
  Les choix liés au soleil demandent des coordonnées ; sans elles, la porte les refuse. Réglage d’usine : ne rien faire.

### Contrat d’API

- **Une seule source** : `api/contrat.yaml`, versionnée, indépendante du transport. Elle décrit l’état principal, les défauts, les commandes (ouvrir, fermer, arrêter, acquitter), les mesures (courant, tension de la réserve) et les réglages (coordonnées, décalages, délai et réglages de perte de contact, réglage de coupure, heure, adresse en lecture).
- **Générés depuis cette source** : la table des registres Modbus, l’OpenAPI du transport HTTP et la page « Contrat d’API ». La CI vérifie que chaque élément du contrat existe sur les deux transports et que les fichiers générés sont à jour.
- **Modbus RTU sur RS-485.** Bus partagé, adresse par micro-interrupteurs ; câble à 4 conducteurs (12 V, 0 V, A, B). La porte est esclave : le contrat demande d’interroger au plus toutes les 5 s ; un compteur d’événements, le dernier défaut et sa date permettent de voir un changement survenu entre deux interrogations. Toute trame valide adressée à la porte remet à zéro le délai de perte de contact.
- **Wi-Fi, HTTP local en JSON.** Coupé par défaut, activé à l’installation ; porte trouvée par mDNS ; aucun cloud ; clé exigée sur toute requête. Les alarmes et changements d’état sont poussés par un flux SSE (`GET /evenements`, 3 clients au plus) et par un webhook facultatif (adresse configurable, envoi signé avec la clé, nouvel essai si l’envoi échoue).
- La carte sert les deux transports, au choix de l’installation.

### Livrables et documentation

- **Modèle** : FreeCAD 26.3 piloté par Python, paramétrique, sur le modèle d’alektor ; les outils utiles d’alektor (comparaison des livrables, écrivain PDF déterministe) sont copiés, sans bibliothèque partagée. Les livrables sont commités sous `docs-site/static/` et la CI les vérifie contre une régénération : CSV et PDF octet pour octet, `.glb` par ce qu’ils disent du modèle.
- **Pour chaque préréglage** :
  - une vue 3D `.glb` ;
  - des plans A3 (ensemble, vantail avec découpe et perçages, cadre, perçages du boîtier), calculés par TechDraw et mis en page par l’écrivain PDF ;
  - une liste des pièces chiffrée (CSV), qui prend ses prix dans `prix.csv`, tenu à la main et versionné, avec la date de chaque relevé ; le total est daté du relevé le plus ancien ; une pièce sans prix est signalée, jamais comptée à zéro ;
  - cette liste est une **liste d’achat complète** : chaque pièce, toute la quincaillerie (vis, écrous, rivets, rondelles, colle, joints) et l’outillage nécessaire ; chaque ligne porte un lien vers un vendeur français en ligne et son prix relevé à une date ; rien à imprimer en 3D. On commande tout ce qu’il faut pour une porte depuis cette seule liste. Sur le site, chaque pièce se voit en 3D, et un **catalogue de quincaillerie** donne pour chaque article une fiche (cotes, matière, norme) qui permet de le retrouver ailleurs ou de l’acheter à l’unité plutôt qu’en lot ;
  - une **notice de montage PDF**, la même que la page « Monter la porte », à télécharger et imprimer ;
  - une **fiche d’intégration** JSON générique : encombrement fermé et ouvert, trous de fixation, entrée du câble, masse, consommation (pic, mouvement, veille, recharge), prix total. Aucune zone propre à un usage (le RFID d’alektor est réservé par alektor). Un dépôt qui l’utilise l’épingle par SHA de commit (pas de tag : version documentation). Elle est publiée sous `docs-site/static/porte/`, sans page du site à elle.
- **Site de documentation**, écrit pour le propriétaire (aucun bloc pour le développeur : régénérer un livrable, d’où viennent les données) : **Accueil** du projet (une animation du modèle 3D qui ouvre et ferme la porte posée sur un mur réaliste, un titre et une phrase, puis la vue 3D à manipuler, et rien d’autre : la présentation est sur sa page ; ni changelog, ni bugs, ni feuille de route) ; un **menu** réduit à l’accueil, « La porte », le glossaire et le lien GitHub : les pages Features, Changelog, Feuille de route, Bugs et ADR ne sont plus publiées sur le site, leurs fichiers restent dans le dépôt ; un **logo et un favicon propres à Thyra** ; Présentation ; Vue 3D (avec choix du préréglage) ; Plans (un aperçu de chaque plan dans la page, le PDF à télécharger) ; Liste des pièces chiffrée ; Catalogue de quincaillerie ; Schéma électronique ; Contrat d’API (Modbus et HTTP) ; **Monter la porte** (notice illustrée type IKEA : étapes numérotées dessinées depuis le modèle 3D, avec pour chacune les pièces et la visserie qu’elle utilise ; montage de la carte dans le boîtier, chemin du câble du bus, et en dernières étapes les réglages au premier essai ; la notice part d’un **mur déjà percé** : elle donne la cote de l’ouverture à préparer, dessine ce mur dans ses images et y adapte les étapes de pose ; une première étape montre la porte finie sur ce mur et dit qu’on assemble d’abord la porte sur l’établi, puis qu’on la fixe au mur ; chaque étape se découpe en sous-étapes, chaque vis, écrou ou rivet est dessiné à l’endroit où il se pose avec son repère et son nombre ; chaque pièce posée et chaque fixation (rivet, vis, aimant, capteur, support, équerre, colle) est cotée sur l’image, mesurée depuis un bord ou un repère visible, même là où la précision importe peu, pour que la notice soit complète ; et chaque image reprend l’ensemble de l’étape précédente, pour qu’une personne qui n’y connaît rien suive la continuité ; sous l’image de chaque sous-étape, chaque pièce et chaque article de visserie cités se voient en 3D, affichés d’emblée, à côté de leur repère, et leur nom est un lien vers leur page d’achat chez le vendeur ; la page n’a ni texte d’introduction ni blocs de débits, perçages, pliages ou réglages à part : les débits, perçages et pliages sont cotés sur les Plans, les réglages sont des étapes ; un espace de téléchargement donne la notice de chaque préréglage en PDF).
- **Mémoire du projet** : `docs/contexte.md` mis à jour avec ces décisions ; ADR pour la porte paramétrique horizontale sur cadre, pour le contrat à source unique servi sur deux transports, et pour la réserve par supercondensateurs et les comportements réglables.

## User stories

1. En tant que propriétaire, je vois la porte en 3D dans la documentation, pour chacun des deux préréglages, afin de juger son allure et son encombrement avant de la construire.
2. En tant que propriétaire, je télécharge les plans A3 d’un préréglage (ensemble, vantail, cadre, boîtier), afin de découper et percer les pièces moi-même.
3. En tant que propriétaire, je lis la liste des pièces chiffrée de chaque préréglage, avec la date des prix et les pièces sans prix signalées, afin de savoir ce que coûte une porte.
4. En tant que propriétaire, je change la largeur, la hauteur ou le côté de rangement dans le seul fichier de paramètres et je régénère tous les livrables, afin d’adapter la porte à un autre passage.
5. En tant que propriétaire, je suis averti quand je demande des cotes hors de la plage 250–600 × 300–700 mm, afin de ne pas dessiner une porte que le moteur ne porterait pas.
6. En tant que propriétaire, je lis le schéma électronique et la liste des modules, afin de câbler la carte sur une carte à pastilles, si je préfère tout faire à la main.
7. En tant qu’intégrateur (alektor ou autre), je lis la fiche d’intégration JSON d’un préréglage, afin de placer la porte dans mes plans sans redessiner son encombrement ni ses fixations.
8. En tant qu’intégrateur, je lis la consommation de la porte (pic, mouvement, veille, recharge), afin de dimensionner l’alimentation de plusieurs portes.
9. En tant qu’intégrateur, je lis le contrat d’API et sa table de registres Modbus, afin de programmer mon contrôleur sans attendre le firmware.
10. En tant qu’intégrateur, je lis l’OpenAPI du transport HTTP, avec le flux d’événements et le webhook, afin d’être prévenu d’une alarme sans interroger la porte.
11. En tant qu’utilisateur, je lis l’état d’une porte en une seule valeur (ouverte, fermée, en mouvement, alarme), afin de comprendre sa situation d’un coup d’œil ; le détail du défaut reste disponible à côté.
12. En tant qu’utilisateur, je lis dans la documentation ce que fait la porte sur un obstacle, en coupure de courant et en perte de contact, et quels réglages changent ce comportement, afin de la configurer pour mon usage.
13. En tant qu’utilisateur, je lis comment débrayer la porte et la manœuvrer à la main pendant une coupure prolongée, et pourquoi le mécanisme doit être monté du côté protégé.
14. En tant que propriétaire, je vois sur le plan du boîtier et dans la notice par où passe le câble du bus, afin de le poser loin du passage.
15. En tant que propriétaire, je commande tout ce qu’il faut pour une porte depuis la liste d’achat, quincaillerie et outillage compris, par un lien vers chaque article.
16. En tant que propriétaire, je monte la porte étape par étape en suivant la notice « Monter la porte », sans autre document.
17. En tant que propriétaire, je prépare l’ouverture de mon mur à la cote donnée par la notice, puis je pose la porte sur ce mur déjà percé en suivant les étapes.
18. En tant que propriétaire, je vois chaque pièce en 3D et je trouve dans le catalogue de quincaillerie la fiche de chaque article, afin de l’acheter ailleurs ou à l’unité si l’article cité n’est pas disponible.
19. En tant que mainteneur, je sais que la CI échoue si un livrable commité ne correspond plus au modèle, si le schéma exporté ne correspond plus au fichier KiCad, ou si le contrat et ses formes générées divergent.
20. En tant que propriétaire, je commande la carte électronique toute faite avec les fichiers fournis et un mode d’emploi pas à pas, afin de ne pas souder les liaisons ; je compare avant le prix et le travail des trois façons.
21. En tant que propriétaire, je commande seulement les circuits imprimés nus et je soude moi-même les modules et les pièces à pattes en suivant la notice, afin de payer moins cher qu’une carte montée sans câbler chaque liaison au fil.

## Décisions d’implémentation

- Arborescence proposée : `modele/` pour le modèle FreeCAD (un seul fichier de paramètres, préréglages compris ; `generer.py` lancé par `freecadcmd`), `electronique/` pour le projet KiCad, `api/` pour `contrat.yaml` et son générateur ; livrables sous `docs-site/static/porte/` ; pages de documentation dans une section « La porte » du site.
- Copiés d’alektor et adaptés : comparaison des livrables (`.glb` à 2 mm près, CSV et PDF octet pour octet), écrivain PDF déterministe, lecture et validation de `prix.csv`.
- Workflows CI : un pour le modèle (FreeCAD 26.3 en AppImage, régénération, pytest sous `freecadcmd`, comparaison), un pour l’électronique (`kicad-cli` exporte le schéma, comparaison), un pour le contrat (génération, comparaison, cohérence des deux transports).
- La consommation de la fiche d’intégration est calculée depuis les données des modules et du moteur (valeurs vendeurs, signalées comme à mesurer à l’essai).

## Tests

- Modèle : pytest sous `freecadcmd`, comme alektor : bornes de la plage paramétrique, miroir gauche/droite, cotes clés des deux préréglages (passage clair, engagement ≥ 10 mm, encombrement), contenu de la fiche d’intégration, chiffrage (pièce sans prix signalée, total daté), déterminisme des livrables.
- Contrat : tests du générateur (chaque élément a un registre et une route, pas de registre en double, OpenAPI valide, état principal limité aux quatre valeurs).
- Électronique : la CI réexporte le schéma et compare.
- Documentation : le build Docusaurus passe.

## Hors périmètre

- Le programme de la carte → `firmware-porte`.
- La construction et l’essai d’une vraie porte, la mesure des couples et la calibration des seuils → `essai-porte`.
- Le coulissement vertical : hors de cette version, idée « Plus tard » de la feuille de route si le besoin apparaît (ajout par `/afr`).
- Des pièces imprimées en 3D obligatoires, un export STEP, un transport MQTT.
- Ce qui est propre au poulailler (règles soleil et alternance, zones RFID, coffret) → dépôt alektor.

## Changements apportés aux versions antérieures

Aucun.
