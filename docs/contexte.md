# Contexte du projet

**À lire en premier par tout agent qui travaille dans ce dépôt.** C’est la mémoire du projet : pourquoi il existe, ce qui est décidé et pourquoi, ce qui reste ouvert. La feuille de route découpe ces choix en versions.

**Tenir ce fichier à jour.** Toute décision qui change un choix ci-dessous met ce fichier à jour dans le même commit (et un ADR sous `docs/adr/` si la décision est structurante). Une décision remplacée reste citée avec ce qui l’a remplacée.

**Dépôt public.** Ne jamais écrire ici, ni ailleurs dans le dépôt, l’adresse, les coordonnées ou toute donnée qui localise le terrain ou identifie son propriétaire.

## Pourquoi ce projet

- **Thyra** (du grec *θύρα*, « porte ») est la **porte automatique** de l’écosystème ArgOS : une porte coulissante motorisée pour poulailler, conçue comme un **produit à part entière** (mécanique, électronique, boîtier, matériaux, firmware, API, documentation).
- Elle est née du grilling du 10 décembre 2026 de la version `choix-portes` d’[alektor](https://github.com/Argos-Domotique/alektor), le poulailler connecté d’ArgOS. Le comparatif des portes du commerce (voir [recherche](dev/recherches/portes-du-commerce.md)) a montré qu’aucune ne convenait vraiment : une seule se pilote de l’extérieur (AXT VSF/r), aucune n’envoie un état fiable, aucune ne fait 400 × 500. Le propriétaire a choisi de concevoir ses portes : **un plan exact dès maintenant, des coûts maîtrisés, des pièces du commerce remplaçables**.
- Le propriétaire construit lui-même. Il ne fait pas encore de conception 3D ni d’impression 3D, mais peut apprendre.

## L’écosystème ArgOS

- **ArgOS** ([UlyssouLV/ArgOS](https://github.com/UlyssouLV/ArgOS)) : plateforme domotique auto-hébergée.
- Organisation GitHub **Argos-Domotique** : un dépôt par « direction » qui a sa propre technique et son propre rythme de versions. **alektor** (le poulailler) est le premier, **thyra** le deuxième.
- Contrat : un appareil est **autonome** ; d’autres le pilotent par un contrat qu’il publie. **Le contrat de la porte (son API) vit dans ce dépôt.** Alektor le consomme : ses règles (soleil, alternance des parcs, confinement) vivent dans le boîtier du poulailler et commandent les portes par cette API.
- Alektor attend deux versions de Thyra (bloqueurs externes de sa feuille de route) :
  - `thyra/conception-porte` bloque `choix-portes` (dessiner la porte réelle dans les plans du poulailler, la chiffrer) ;
  - `thyra/firmware-porte` bloque `portes-automatiques` (les règles du poulailler qui commandent les portes).
- Quand une de ces versions est livrée, on écrit sa puce sous `## Livré ailleurs` dans la feuille de route d’alektor.
- Méthode : le pack `agents/` (cycle Ouvre → `/implement` → Finalise). Pas de SonarQube ni de suivi d’avancement HTML ; documentation Docusaurus sur GitHub Pages.

## Ce que le poulailler demande (contraintes d’alektor)

Trois portes, deux tailles. Cotes et place mesurées dans le modèle FreeCAD d’alektor (`plans/`), avec ses paramètres par défaut (plancher à 0,80 m, préau 4 × 4 m) :

| Porte | Passage clair | Où | Place disponible |
| --- | --- | --- | --- |
| **Porte des poules** (abri → préau) | 350 × 450 mm, seuil au sol de l’abri (z ≈ 1 130 mm) | Façade de l’abri, sous le préau couvert ; une rampe à 30° y arrive, garde-corps grillagés de 30 cm | **Au-dessus**, côté préau : ≈ 390 mm jusqu’au cadre d’une fenêtre sur la plus grande partie de la largeur (≈ 1,6 m seulement sur les 175 mm de gauche) ; alektor accepte de remonter la fenêtre. **Sur les côtés, côté préau** : impossible (les garde-corps de la rampe touchent le bardage à 25 mm du passage ; coin de l’abri à 32 cm à gauche). **Côté intérieur de l’abri** : ≈ 1,24 m libres vers la droite, ≈ 18 cm à gauche. |
| **Trappes de parc** (préau → Parc A, préau → Parc B) | 400 × 500 mm, seuil à 100 mm du sol | Dans les clôtures latérales du préau (cadre bois 45 × 95, grillage), côté intérieur du préau, au sol, sous toit | **Au-dessus** : 300 mm jusqu’à la lisse médiane dans le plan des lisses ; côté intérieur, ≈ 1,2 m sous l’écharpe. **Vers l’arrière** (vers l’abri) : ≈ 2,1 m. **Vers l’avant** : 39 cm (trop court). |

Autres contraintes :

- **Alimentation 12 V** depuis le coffret technique du poulailler, au-dessus de la cote des plus hautes eaux (zone inondable) ; l’alimentation et le câblage se choisissent dans la version `choix-coffret` d’alektor, d’après les besoins que Thyra publie (consommation, liaison filaire ou sans fil).
- Environnement **extérieur, sous toit, poussiéreux** (litière, plumes, fientes), gel l’hiver ; prédateurs : renard, fouine.
- Une panne d’ArgOS ou du boîtier du poulailler ne doit **jamais laisser une porte ouverte la nuit**.
- La place de **deux antennes RFID**, une de chaque côté de chaque passage, au ras du sol, reste libre (suivi des poules plus tard ; le lecteur doit pouvoir lire à quelques centimètres).
- Deux états de porte par situation : nuit (tout fermé), confinement (abri ouvert, parcs fermés), jour (abri ouvert, un parc ouvert en alternance une semaine sur deux).

## Décisions du 10 décembre 2026 (grilling de `choix-portes` dans alektor)

- **Concevoir plutôt qu’acheter** : vantail, glissières, boîtier et capteurs sont les nôtres ; le moteur et les composants électroniques sont des pièces du commerce, **remplaçables** (autre moteur, autre modèle : le boîtier est prévu plus large).
- **Un boîtier électronique propre à la porte** (et non toute l’électronique dans le coffret du poulailler) : la porte reste utile hors du poulailler.
- **Une API publiée** par la porte, pour faciliter le branchement sur le poulailler (commandes, états, porte bloquée, alertes).
- **Qualité, esthétique, robustesse et sécurité** : bords arrondis, bord de fermeture souple, force limitée (arrêt et recul sur obstacle, délai maximal de course), verrouillage contre renard et fouine.
- **Deux capteurs de position par porte** (ouvert, fermé) : l’état « fermée » vient du capteur du bas, jamais du moteur ; un moteur qui a fini sans que le capteur voie le vantail signale une porte **bloquée**.
- **Matière du vantail** : aluminium, si l’essai confirme qu’il est assez qualitatif et sûr (4 mm pour la porte des poules ≈ 2 kg ; 3 mm pour les trappes ≈ 2 kg).
- **Sens de coulissement** : à trancher dans `conception-porte`. La recherche sur les composants recommande le **latéral côté intérieur** pour la porte des poules (crémaillère et moteur à vis sans fin, verrouillé, hors d’atteinte des prédateurs, mais force à limiter électroniquement) et le **vertical à fermeture par gravité** pour les trappes de parc (force limitée au poids du vantail ≈ 20 N, mais il faut un loquet passif contre le soulèvement). Le propriétaire penchait pour étudier le latéral.
- Les portes complètes du commerce restent la référence et la solution de repli (AXT VSF/r, ≈ 121 € le moteur seul).

## Décisions du 10 décembre 2026 (grilling de `conception-porte`)

Spec : [`specs/conception-porte.md`](specs/conception-porte.md). ADR : [0001](adr/0001-porte-parametrique-horizontale-sur-cadre.md), [0002](adr/0002-contrat-unique-deux-transports.md), [0003](adr/0003-reserve-supercondensateurs-comportements-reglables.md).

- **Produit complet et autonome** : rien dans le dépôt n’est propre au poulailler. Ce qu’on a pensé pour alektor devient des réglages génériques ; alektor est un exemple, sur une page à part (« Exemple : le poulailler alektor »). Ce fichier seul raconte l’origine.
- **Une porte paramétrique à coulissement horizontal** (remplace la question du sens de coulissement ci-dessus) : passage de 250 à 600 × 300 à 700 mm, préréglages « 350 × 450 » et « 400 × 500 », côté de rangement gauche ou droite. Le vertical à gravité (recommandé par la recherche pour les trappes) est écarté de cette version : un seul mécanisme, un seul firmware ; possible plus tard.
- **Ensemble sur cadre** en aluminium, fixé par des trous cotés (interface de montage). Vantail suspendu en haut dans un U sur patins PEHD ; en bas, fente de deux cornières **ouverte en dessous** ; engagement ≥ 10 mm ; capot, angles R ≥ 5 mm, boudin EPDM.
- **Entraînement** : JGY-370 12 V à vis sans fin, 10 tr/min, avec codeur à effet Hall ; pignon module 1 de 20 dents sur crémaillère (≈ 35 à 40 s par course).
- **Boîtier** : boîte étanche du commerce (série Gewiss 44, taille au-dessus du nécessaire), platine moteur adaptatrice ; aucune pièce imprimée obligatoire. **Levier de débrayage** du pignon, côté protégé, avec contact « débrayée ».
- **Électronique** : modules du commerce sur carte à pastilles (ESP32-S3, DRV8871, INA219, RS-485, DS3231, abaisseur, chargeur), LED tricolore et bouton local ; schéma KiCad exporté par la CI. **Réserve** en supercondensateurs (≈ 1 500 J : une fermeture plus 24 h de veille, ×2), recharge ≈ 0,5 A.
- **Force** : on ne force jamais. Plafond matériel ≈ 50 N au calage (à calibrer), détection par courant et vitesse ; obstacle en fermeture : recul, 3 essais espacés d’1 min, puis la porte reste où elle est, défaut verrouillé et alarme.
- **Comportements réglables** : en coupure (fermer à la tombée de la nuit par défaut, fermer tout de suite, rester) ; en perte de contact (fermer jamais, au crépuscule ou tout de suite ; ouvrir au lever, oui ou non ; usine : rien). Heures du soleil facultatives (DS3231 + éphémérides, coordonnées écrites à l’installation, jamais dans le dépôt).
- **API** : un contrat unique `api/contrat.yaml`, servi en **Modbus RTU sur RS-485** (bus, adresses par micro-interrupteurs, interrogation ≤ 5 s) et en **HTTP local** sur Wi-Fi (coupé par défaut, clé, SSE et webhook). État principal à quatre valeurs : ouverte, fermée, en mouvement, alarme ; le détail du défaut est secondaire. Alektor utilisera probablement le câble.
- **Modèle paramétrique** (`modele/`, ticket #2) : un seul fichier de paramètres `modele/parametres.py` (préréglages, plage, côté de rangement, épaisseur du vantail) ; `freecadcmd modele/generer.py` écrit un `.glb` par préréglage sous `docs-site/static/porte/`, vérifié par la CI (`.github/workflows/modele.yml`). Choix de dessin, à revoir à l’essai : le côté de rangement se lit **vu du côté protégé** ; vantail qui dépasse le passage de 20 mm de chaque côté et entre de 20 mm dans le U et dans la fente ; montants en tube 40 × 80 × 2 percés de trous Ø 7 (interface de montage), U 40 × 40 × 3 garni de patins PEHD, cornières 30 × 30 × 3 ; boudin EPDM Ø 12 ; crémaillère module 1 de section 10 × 10 en POM (matière à confirmer au chiffrage) ; longueur du cadre = 2 × largeur + 216 mm (2 × largeur + 184 mm au ticket #2, avant le pignon : voir ci-dessous). Le côté gauche est le miroir exact du droit par le plan médian du passage.
- **Boîtier, motorisation et capteurs dans le modèle** (`modele/porte/boitier.py`, ticket #3). Choix de dessin, à revoir à l’essai :
  - Le pignon est fixe et la crémaillère est longue comme le vantail : pour qu’elle reste sous le pignon sur toute la course (au moins 15 mm de part et d’autre de son axe, `MARGE_ENGRENEMENT`), le vantail est **plus long que sa course de 2 × 15 mm**. Fermé, il dépasse donc le passage de 52 mm côté rangement (20 mm côté fermeture), et le cadre s’allonge de 32 mm. L’axe du pignon est 15 mm au-delà du bord du vantail rangé, à 37 mm du passage.
  - Le pignon (Ø de tête 22 mm) dépasse du U : une lumière est découpée dans l’aile avant et l’âme du U, le capot est rehaussé au-dessus du pignon débrayé et sa face avant a une lumière pour l’arbre.
  - Boîte **Gewiss GW 44 207** (190 × 140 × 70, cotes relevées chez les distributeurs), choisie par le modèle : la taille au-dessus de la plus petite boîte qui loge moteur, carte et contact avec `MARGE_BOITIER` (5 mm, dans `parametres.py`). Elle est adossée au capot à 8 mm (place du joint à lèvre), côté protégé, au-dessus du passage. Levier, bouton et LED sont sur le couvercle.
  - Débrayage : le levier à ressort soulève l’ensemble moteur-pignon de 4 mm (plus qu’une dent). La cinématique exacte (pivot de la platine ou du boîtier) reste à concevoir avec les plans de perçage.
  - Capteurs reed sous l’aile avant du U, aimant collé sur la face protégée du vantail, 10 mm d’écart (portée retenue ≤ 15 mm).
  - Les supercondensateurs de la réserve ne sont pas encore placés : ni dans la boîte, ni ailleurs (à trancher avec le schéma électronique).
- **Liste des pièces chiffrée** (`modele/porte/chiffrage.py`, ticket #4) : un CSV par préréglage, `docs-site/static/porte/pieces-<préréglage>.csv`, au prix de `modele/prix.csv` (lecture et validation copiées d’alektor, `modele/porte/prix.py`). Choix, à revoir au chiffrage réel :
  - Seules les pièces du modèle sont comptées : ni quincaillerie ni outils (contrairement à alektor) ; la visserie, les câbles et les connecteurs viendront avec les plans de perçage et le schéma, les supercondensateurs quand ils seront placés.
  - Une pièce peut réunir plusieurs articles : la carte à pastilles compte la carte et chacun des modules que nomme sa section. Le couvercle est vendu avec la boîte (`FOURNIES_AVEC`), sans ligne.
  - Profilés, patins, boudin et crémaillère au mètre, tôles (vantail, capot, platine) à la surface (moitié de l’aire de la forme, chants compris : ≈ 2 % en plus), le reste à la pièce ; 10 % de chutes au mètre et à la surface ; un article vendu en barre ou en jeu (crémaillère, rond inox) s’achète en unités entières.
  - **Les prix du 11 décembre 2026 sont des estimations** (ordres de grandeur des vendeurs en ligne), pas des relevés : ≈ 239 € pour le 350 × 450, ≈ 245 € pour le 400 × 500, hors visserie et réserve (≈ 242 et ≈ 248 € depuis les presse-étoupes du ticket #5). À remplacer par des relevés pendant `conception-porte`.
- **Plans A3 de fabrication** (`modele/porte/planches.py`, ticket #5) : quatre PDF par préréglage, `docs-site/static/porte/plan-<préréglage>-<n>-<planche>.pdf` (1 ensemble, 2 vantail, 3 cadre, 4 perçages du boîtier), page « Plans » du site. TechDraw calcule les vues, l’écrivain PDF d’alektor (`modele/porte/pdf.py`, `modele/porte/dessin.py`, copiés) les met en page ; la CI les compare octet pour octet. Choix, à revoir à l’essai :
  - Toutes les vues sont prises du côté protégé ; les trous de fixation sont cotés depuis l’angle bas gauche du cadre, les perçages du boîtier depuis les bords de la boîte.
  - **Aucun perçage dans le vantail.** La spec dit la crémaillère « vissée sur le chant haut », mais un chant de 3 ou 4 mm est trop mince pour être taraudé : collage structural ou équerre vissée se choisira à l’essai.
  - Le boîtier gagne ses perçages (`Percage` dans `boitier.py`) : passage de l’arbre Ø 9 dans le fond ; bouton Ø 16, LED Ø 8 et axe du levier Ø 6 dans le couvercle ; **deux presse-étoupes M16** (Ø 16,5) dessous, le câble du bus et les câbles des capteurs, côte à côte dans la bande libre à droite du contenu : au-dessus de la zone de rangement, car la boîte n’est qu’à 15 mm au-dessus du passage. Ils entrent dans le modèle et le chiffrage (≈ 1,50 € pièce, estimation) : ≈ 242 € pour le 350 × 450, ≈ 248 € pour le 400 × 500.
  - L’axe du levier est placé en haut du levier en attendant la cinématique du débrayage ; la fixation de la boîte sur le cadre et de la platine dans la boîte n’est pas encore cotée.
- **Schéma électronique** (`electronique/`, ticket #6) : projet KiCad **généré** depuis un seul fichier Python, `electronique/carte.py` (composants, broches, réseaux, consommations annoncées), comme le modèle FreeCAD ; `python3 electronique/generer.py` écrit le projet et la liste des modules `docs-site/static/electronique/modules.json`, `python3 electronique/exporter.py` le PDF et le SVG par `kicad-cli` (image Docker `kicad/kicad:10.0.8` si KiCad n’est pas installé), date retirée ; la CI (`.github/workflows/electronique.yml`) lance les tests, l’ERC de KiCad et compare octet pour octet. Page « Schéma électronique ». Choix, à revoir à l’essai :
  - **Tout passe par la réserve** : le 12 V (fusible réarmable, diode contre l’inversion) alimente seulement le chargeur, un élévateur à courant et tension constants (15 V, 0,5 A) ; la carte et le moteur tirent sur les supercondensateurs. Le courant pris au 12 V est borné par le chargeur (≈ 0,7 A, ≈ 8,4 W en recharge) et une coupure ne change rien au circuit. Le banc monte à 15 V : le moteur est piloté en MLI à 12 V moyens. Au premier branchement, ≈ 8 min de charge avant le premier mouvement.
  - **Réserve** : 6 × 100 F en série chargés à 2,5 V par cellule (15 V), utiles jusqu’à 7 V : ≈ 1 470 J. Une fermeture (course de 642 mm du passage de 600, 1,5 fois sa durée) et 24 h de veille, ×2 : ≈ 1 300 J, calculé par `electronique/bilan.py` et vérifié par un test. Cela n’est possible que si la carte **dort** sur réserve (≈ 5 mW) : ESP32-S3 en sommeil profond, réveil par l’alarme du DS3231, le retour du 12 V ou le bouton ; un MOSFET (Q1) coupe le 3,3 V du codeur et du RS-485 ; la LED d’alimentation de la DevKitC-1 est retirée.
  - **Limite de force** : R_ILIM du DRV8871 choisie en E24 (220 kΩ, ≈ 0,29 A, ≈ 45 N au calage) d’après des données de vendeur du JGY-370 (à vide 0,08 A, calage 1 A et 20 kg·cm) : à calibrer.
  - Broches de l’ESP32-S3 : ni broches de démarrage, ni USB, ni PSRAM octale, ni LED RGB de la carte, ni UART0 ; réveils sur GPIO0–21, mesure du 12 V sur l’ADC1. Adresse Modbus par 4 micro-interrupteurs : valeur + 1 (1 à 16). Capteurs, contact et bouton : rappel 100 kΩ, filtre 10 kΩ / 100 nF, contact au 0 V.
  - Les supercondensateurs, le chargeur et les composants passifs ne sont toujours ni dans le modèle 3D ni dans le chiffrage.
- **Contrat d’API** (`api/`, ticket #7) : `api/contrat.yaml` est la seule source ; `python3 api/generer.py` écrit sous `docs-site/static/api/` la table des registres Modbus (`registres-modbus.csv`), l’OpenAPI 3.1 (`openapi.json`) et `contrat.json` (lu par la page « Contrat d’API ») ; il échoue si un élément manque sur un transport. La CI (`.github/workflows/contrat.yml`) lance les tests (OpenAPI validée par `openapi-spec-validator`) et compare. Choix, à revoir avec `firmware-porte` :
  - Les **adresses Modbus sont écrites dans le contrat**, pas allouées par le générateur : une adresse publiée ne bouge plus quand on ajoute un élément ; un test refuse deux éléments sur un même registre (32 bits comptés sur deux). Registres d’entrée (04) pour l’état, les défauts (un bit chacun), le suivi, les mesures et l’adresse ; registres de maintien (03, 06, 16) pour les réglages ; bobines (05) pour les commandes. La version du contrat (« majeure.mineure », 1.0) occupe toujours les registres d’entrée 0 et 1. 19 200 bauds, 8E1 ; 32 bits mot fort en premier ; valeur facultative absente : tous les bits à 1, ou la plus petite valeur signée.
  - **Suivi** : compteur d’événements (changement d’état principal, apparition ou disparition d’un défaut, sur 16 bits), dernier défaut et sa date ; servis aussi en HTTP (`GET /etat`).
  - Défauts verrouillés : bloquée et obstacle ; débrayée, sur réserve et contact perdu disparaissent avec leur cause.
  - Valeurs d’usine : coordonnées absentes, décalage du crépuscule 30 min, **décalage du lever 0 min** (la spec n’en donne pas), délai de perte de contact 10 min (1 à 1 440), en perte de contact ne rien faire, en coupure fermer à la tombée de la nuit ; l’heure n’a pas de valeur d’usine.
  - HTTP : clé dans l’en-tête `X-Thyra-Cle` ; webhook signé par `X-Thyra-Signature: sha256=<HMAC-SHA256 du corps>`, 3 essais espacés de 30 s ; commande refusée 409, réglage refusé 422, quatrième client SSE 503. La configuration du webhook (`/webhook`) et le flux SSE sont propres au transport HTTP et ne sont pas des éléments du contrat.
- **Fiche d’intégration** (`modele/porte/fiche.py`, ticket #8) : un JSON par préréglage, `docs-site/static/porte/integration-<préréglage>.json`, écrit par `modele/generer.py` et comparé octet pour octet par la CI du modèle ; page « Intégrer la porte ». Choix, à revoir avec un premier intégrateur :
  - Cotes dans le **repère du modèle** (x depuis le bord gauche du passage vu du côté protégé, y vers le mur, appui au mur en y = 80, z depuis le seuil), préréglages rangés à droite ; rangée à gauche, x devient `largeur − x`. Champ `format` (1) à vérifier par l’intégrateur.
  - Encombrement : boîte exacte des formes (`optimalBoundingBox` sans triangulation, la même sous macOS et Linux), au dixième, arrondie vers l’extérieur ; fermée et ouverte sont égales (le vantail rangé reste sous le capot).
  - Entrée du câble : le presse-étoupe « câble » sous la boîte ; ses conducteurs viennent du bornier de `modules.json`.
  - **Masse majorée** : volume de chaque pièce × masse volumique de son matériau (`DENSITES_G_CM3`) ; le moteur et la carte, dessinés en enveloppes pleines, pèsent trop (≈ 7,95 kg pour le 350 × 450, ≈ 8,39 kg pour le 400 × 500).
  - Consommation lue dans `docs-site/static/electronique/modules.json` (le modèle n’importe pas `electronique/`) : pic, mouvement, recharge au 12 V tels quels ; **veille = repos au 12 V** (porte immobile, réserve pleine, Wi-Fi allumé) ; durée de la première charge. Après une régénération du schéma, régénérer le modèle.
  - Prix : total du chiffrage, date du relevé le plus ancien, nombre de lignes sans prix, et son périmètre (ni visserie, ni câbles, ni réserve).
  - Un dépôt l’épingle par SHA de commit (URL `raw.githubusercontent.com`), jamais par branche.
- **Présentation et exemple alektor** (ticket #9) : la page « Présentation » ouvre la section « La porte » et mène à chaque page ; « Exemple : le poulailler alektor » est la seule page du site qui parle du poulailler (un test refuse « poulailler », « poule », « préau » et « trappe » dans les autres pages de la porte, leurs composants et l’accueil, hors lien vers l’exemple). Ses données sont dans `docs-site/src/data/exemple-alektor.json`, vérifiées contre le contrat par `api/tests/test_exemple_alektor.py` ; titres des réglages et consommation sont lus dans `contrat.json` et les fiches. Choix, à confirmer par alektor :
  - Adresses **1** (porte abri → préau), **2** (trappe du parc A), **3** (trappe du parc B).
  - Côtés des trappes déduits du modèle d’alektor (parc A dans la clôture gauche, parc B dans la droite, vantail rangé vers l’abri) : vu du préau, **parc A rangée à droite, parc B à gauche**.
  - En coupure, les trois portes gardent la valeur d’usine (fermer à la tombée de la nuit) ; délai de perte de contact et décalages à leur valeur d’usine.
- **Zone de rangement fermée et boîtier fixé** (ticket #12, retour des tests humains #10). Choix de dessin, à revoir à l’essai :
  - Porte fermée, un animal passait du côté du mur au côté protégé par les 38 mm libres derrière le vantail, en contournant son bord sous le capot (ouvert du côté du passage). La fermeture est **derrière** le vantail, pas au bout du capot : le boudin (Ø 12, plus épais que le vantail) croise tout plan entre le passage et le vantail rangé, une joue au bout du capot ne pourrait pas garder le jeu de la fente basse. Une **cloison arrière** (tôle d’aluminium 1,5 mm) ferme la zone de rangement à 2 mm (`JEU_FENTE`) au-delà du boudin du vantail rangé et à 2 mm de son dos, du dessous du cadre au dessus du U.
  - Un **couvre-joint** (plat d’aluminium 30 × 3, sur toute la longueur) ferme le dessus de la fente de 20 mm entre le dos du U et le mur : sans lui, le chemin passait par cette fente puis par-dessus le U, dans le capot.
  - Un test du modèle cherche le chemin : le vide autour du vantail fermé, vantail épaissi du jeu de la fente basse, doit former deux poches séparées (côté mur, côté protégé), sur les deux préréglages, rangés à droite et à gauche.
  - Le boîtier tient au cadre par un **support du boîtier** : équerre en tôle d’aluminium 3 mm pliée, aile basse vissée sur le dessus du U (la traverse du cadre), aile haute contre le fond de la boîte, au-dessus du passage (avant le capot). Perçages et vis de ces pièces à coter avec la visserie.
  - Prix estimés : ≈ 249 € pour le 350 × 450, ≈ 255 € pour le 400 × 500 ; masse majorée ≈ 8,28 et ≈ 8,75 kg.
  - Restent ouvertes, hors de la zone de rangement : une fente de 6 mm entre la cornière arrière de la fente basse et le mur, sous tout le cadre, et la fente basse elle-même (2 mm de chaque côté du vantail, ouverte en dessous).
- **Outils** : FreeCAD 26.3 piloté par Python, livrables vérifiés par la CI comme dans alektor ; prix dans `prix.csv` tenu à la main. Livrables par préréglage : `.glb`, plans A3, pièces chiffrées, **fiche d’intégration** JSON (sans zones RFID : alektor les réserve).

## Ouvert à ce jour

- Couples et courants réels du moteur, seuils de force et de courant : à mesurer à `essai-porte` (aucune norme pour les volailles ; les normes de portails motorisés visent l’humain).
- Consommations réelles des modules et fuite des supercondensateurs : `modules.json` ne donne que des annonces de vendeurs ; la marge ×2 ne tient plus si la veille dépasse ≈ 5,7 mW (calcul actuel : ≈ 4,7 mW ; mesure à `essai-porte`).
- Prix réels : `modele/prix.csv` ne contient que des estimations (11 décembre 2026) ; chaque ligne est à relever chez un fournisseur, et les supercondensateurs, la visserie et les câbles sont encore à chiffrer.

## Sources

- [Portes du commerce : comparatif](dev/recherches/portes-du-commerce.md)
- [Composants pour concevoir nos portes](dev/recherches/composants-porte.md)
