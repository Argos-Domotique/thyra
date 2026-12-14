# Composants pour concevoir nos portes

Recherche du 10 décembre 2026, faite pendant le grilling de `choix-portes` d’alektor. Question : avec quels composants du commerce construire nos propres portes, et quel état de l’art suivre ? Les forces et couples marqués « calcul » sont des estimations, pas des données de source. Les prix sont des relevés web non datés au jour près.

## Réponse courte

- **Porte des poules** : latéral, côté intérieur du mur, crémaillère et moteur 12 V à vis sans fin (verrouillé dans les deux sens, hors d’atteinte des prédateurs). En vertical, la fenêtre au-dessus empêche de dégager tout le passage. La force doit être limitée électroniquement.
- **Trappes de parc** : vertical, fermeture par gravité, moteur à vis sans fin et bobine à cordelette, loquet passif contre le soulèvement (le treuil n’empêche pas de soulever le vantail).
- **Coût par porte** : ≈ 135 à 195 € TTC, électronique de commande en plus (≈ 20 à 30 €). Une porte AXT VSF/r complète revient à ≈ 200 à 220 € (moteur 121 € + vantail, glissières, capteurs). Le gain financier est faible ; le vrai gain est le latéral, la mesure du courant, la position réelle et la maîtrise des pièces.

## État de l’art (2025–2026)

- [Hackaday, juin 2025](https://hackaday.com/2025/06/13/how-a-diy-chicken-coop-door-opener-went-from-simple-to-complex) : ESP32-C3 sous ESPHome, contacts magnétiques en fin de course, heures du soleil calculées sur la carte pour continuer sans Home Assistant. Les pannes venaient de l’alimentation.
- [Hackaday, octobre 2025](https://hackaday.com/2025/10/16/chicken-squisher-3000-squish-proof-security) : motoréducteur 12 V sur pilote DRV8231 ; l’anti-écrasement est la **limite de courant matérielle** du pilote. Des commentateurs signalent des portes battantes encrassées en quelques semaines.
- [Hackaday, avril 2026](https://hackaday.com/2026/04/03/chicken-coop-door-performs-in-harsh-environment/) : un vérin lève, **la gravité ferme**, un loquet bloque ; tenu dans la boue, la neige et la glace. Un commentateur rapporte une poule blessée par une porte qui cyclait : délai maximal et verrouillage du défaut indispensables.
- ESPHome : la couverture [`current_based`](https://esphome.io/components/cover/current_based.html) gère des seuils de courant (marche, obstacle), un recul sur obstacle, une durée maximale, un délai avant mesure et la détection de relais soudés ; exemple de [porte à fins de course](https://www.github.com/jbergler/esphome/blob/main/coop.yaml).

## Entraînements

Calcul : lever 2,5 kg demande ≈ 25 N plus 5 à 15 N de frottement, soit ≈ 0,35 à 0,4 N·m sur une bobine de 20 mm. En latéral, un vantail de 2 kg sur PEHD demande ≈ 4 à 6 N propre, 15 à 20 N encrassé.

| Option | Données | Autobloquant | Prix | Verdict |
| --- | --- | --- | --- | --- |
| **Moteur 12 V à vis sans fin JGY-370 + bobine et cordelette** (vertical) | 22,5 kg·cm à 10 tr/min selon les vendeurs (pas de fiche fabricant) ; ≈ 50 s pour 500 mm | Oui, mais la cordelette n’empêche pas de soulever le vantail | 24–48 € ([Fruugo](https://www.fruugo.fr/moteur-a-courant-continu-a-reducteur-a-vis-sans-fin-jgy370-avec-arbre-de-sortie-court-6-mm-autobloquant-10-trmin-12-v-sans-support/p-429186645-901630399), [ManoMano](https://www.manomano.fr/p/jgy-370-worm-gear-reducer-motor-m8-screw-low-speed-motor-self-locking-motor-motor-shaft-length-33mm-can-be-sold-with-1010210153211-dc12v-10rpm-235052501)) | Le meilleur en vertical : force de fermeture = poids du vantail |
| **Même moteur + crémaillère module 1** (latéral ou vertical) | Pignon 20 dents : ≈ 220 N au calage (calcul), bien trop pour une poule : limiter électroniquement | Oui, dans les deux sens | crémaillère et pignon ≈ 15–25 € (estimation) | Le meilleur en latéral, vrai verrou anti-prédateur |
| Courroie GT2 | Rapide, silencieuse | Non | ≈ 15–25 € (estimation) | Non |
| Vis trapézoïdale T8 | Trop lente à 10 tr/min | Seulement en pas fin | ≈ 15–25 € (estimation) | Non |
| Vérin linéaire à longue course | 500 mm, 3 000 N, IP65 : 58–74 € ; corps ≈ course + 250 mm ([fiche FB605P](https://p.globalsources.com/IMAGES/PDT/SPEC/445/K1222466445.pdf)) | Oui | 58–75 € | Trop long en vertical ; force rigide dangereuse ; seulement comme « leveur » à cordelette |
| Motorisation de portail coulissant | 24 V ou 230 V, crémaillère module 4, pour 300–600 kg | Oui | 150–300 € | Surdimensionné, dangereux à cette échelle |

## Pilotes et mesure du courant

| Pilote | Mesure ou limite | Prix |
| --- | --- | --- |
| **DRV8871** (Adafruit) | Limite de courant matérielle par résistance (30 kΩ ≈ 2 A) : plafond de force matériel ; pas de sortie de mesure | ≈ 7,50 $ ([Adafruit](https://www.adafruit.com/products/3190)) |
| VNH5019 (Pololu) | Sortie de mesure, faible à 0,3–1 A (non vérifié) | ≈ 31 € |
| BTS7960 | 43 A, trop gros, mesure peu précise à bas courant (non vérifié) | ≈ 17 € |
| Deux relais inverseurs | Aucune mesure | Bon marché |
| INA219 (I²C) | Mesure côté haut, compatible ESPHome | 11–18 € |
| ACS712-5A | Effet Hall, grossier sous 1 A | ≈ 3,75 € |

Proposition de la recherche : DRV8871 avec limite abaissée (plafond matériel) + INA219 (détection logicielle). Sur un treuil, un **sous-courant** en descente signale une cordelette détendue (vantail coincé) : équivalent électronique de l’interrupteur de mou d’AXT, à calibrer.

## Position et blocage

- Capteurs reed : Littelfuse 59140-010, étanche, IP67, 4,39 € ([Farnell](https://ie.farnell.com/littelfuse/59140-010/proximity-sensor-spst-no-0-5a/dp/4209284)) ; 59145-010 IP67, 9–13,5 mm de détection ([Bürklin](https://www.buerklin.com/en/p/littelfuse/proximity-switches-reed-switches/59145-010/29G300)). Contact d’alarme ABUS MK1010W 13,19 € ([RS](https://befr.rs-online.com/web/p/products/1365753)).
  - *Retenu au ticket #29* : le 59140-010, à 3,74 € TTC chez [Reichelt](https://www.reichelt.com/fr/fr/shop/produit/capteur_reed_serie_59140_1_contact_no_10_w-260413) (relevé du 12 décembre 2026), avec son aimant 57140-000, 2,33 € TTC chez [DigiKey](https://www.digikey.fr/fr/products/detail/littelfuse-inc/57140-000/43978). Fiche « 59140 Series », révision du 20 septembre 2023 ([copie chez un distributeur](https://static.mercateo.com/45/46120173547f4560a0f07fe7c8fbf31a/pdf/59140010en.pdf)) : boîtier 23 × 14 × 6 mm, bride de 3 mm, deux trous 3,2 × 3,81 à 14 mm d’entraxe, vis M3 avec rondelle, inox ou laiton, 1 N·m ; fils de 300 ± 10 mm ; détection garantie à 6,8 mm avec le 57140, relâchement à 19 mm au plus (sensibilité S).
- Aimant **sur le vantail**, capteurs sur le cadre (ouvert, fermé) : on détecte le vantail, pas la bobine.
- Blocage = capteur cible non atteint dans ≈ 1,5 fois la durée normale, ou anomalie de courant. Sur blocage : arrêt, retour à une position connue, défaut verrouillé, alerte ; **jamais de nouvel essai en boucle**.
- Fils longs : résistances de rappel externes 4,7 kΩ, filtrage RC, paires torsadées.

## Anti-écrasement

- Normes des portes et portails motorisés : EN 12453:2017+A1:2021, EN IEC 60335-2-103:2023. Valeurs citées par des sources secondaires ([HSE](https://hse.gov.uk/safetybulletins/revision-standards-powered-doors.htm), [DGUV](https://dguv.de/medien/ifa/en/pub/ada/pdf_en/aifa0031e.pdf)) : ≈ 400 N d’écrasement, 1 400 N d’impact, 150 N statiques. Ce sont des valeurs **humaines**, beaucoup trop hautes pour une poule de 2 kg ; rien n’existe pour les volailles.
- Cible proposée (pas une norme) : force de fermeture proche du poids du vantail, ≈ 20 à 50 N.
- Vertical : force limitée par nature au poids ; risque résiduel d’un vantail coincé qui se libère et tombe de toute la longueur de cordelette détendue.
- Latéral : limite de courant matérielle, seuil d’obstacle avec recul, délai maximal, boudin EPDM sur le bord de fermeture.
- Coupure de courant : une vis sans fin fige le vantail où il est, ouvert la nuit compris. Il faut une batterie qui garantit une fermeture complète, ou une politique explicite de fermeture.

## Boîtier sans impression 3D

- **Boîte retenue (ticket #34)** : Gewiss GW 44 208, IP56, 240 × 190 × 90 mm dedans, 16,10 € le 12 décembre 2026 chez [Blanc Habitat](https://www.blanc-habitat.com/boites-etanches/317999-boite-ip56-paroi-lisse-240x190x90-gewiss-gw44208) ; cotes : [fiche](https://www.gewiss.com/ww/en/products/product.1000002.1000088.GW44208) et [modèle STEP](https://www.gewiss.com/content/dam/gwdam/FILE/ZXF/gw44_lc_240-190-90.stp) du fabricant.
- Gewiss GW44206, IP56, 150 × 110 × 70 mm, ≈ 15 € ([fiche](https://www.elettronew.com/en/external-junction-boxes/gewiss-junction-box-smooth-wall-ip56-150x110x70-mm-gw44206-31771.html)) : le JGY-370 y tient, arbre vers le bas par un joint à lèvre.
- Legrand Plexo 105 × 105 × 55, IP55, 13,85 € ([Legrand](https://www.legrand.fr/pro/catalogue/boite-de-derivation-carree-plexo-dimensions-105x105x55mm-gris-ral7035)) ; suffisant sous toit.
- Presse-étoupes M16/M20 IP68 ≈ 1–3 € (non vérifié). Supports et bobines imprimés en PETG ou ASA possibles, non nécessaires.

## Vantail, glissières, patins

- Tôle aluminium 5754 à la découpe : [John Steel](https://www.john-steel.com/en/aluminium-sheet/20-raw-and-bright-aluminium.html), 4 à 10 mm seulement (pas de 3 mm), « à partir de 45,18 € ». Pour 3 mm : atelier de découpe local.
- Profilés U aluminium : 15 × 15 × 1,5 mm à 6,59 €/m ([Bricodépôt](https://www.bricodepot.fr/p/3232630509753/u-aluminium-brut-15-x-15-x-1-5-mm-1-m-argent)), 15 × 12 × 15 mm à 6,89 €/m ([Castorama](https://www.castorama.fr/u-aluminium-brut-15-x-12-x-15-mm-ep-1-5-mm-1-m/3232630509753_CAFR.prd)) : un vantail de 4 mm avec patins PEHD y tient.
- Patins PEHD/UHMW : pas de prix au mètre trouvé ([CGK](https://cgk-group.com/uploads/files/IBC/PDFs-FR/CGK-GROUP-profiles-standard-extrudes.pdf) vend au rouleau sur devis) ; ruban adhésif UHMW ou chutes, ≈ 5–10 € (estimation).
- En latéral, glissière basse ouverte en dessous (ou doigt dans une fente) pour que litière et fientes tombent au lieu de s’accumuler.

## Prédateurs

- La fouine passe par de très petits jours et soulève les couvercles en bois ([Jardiner Malin](https://www.jardiner-malin.fr/conseil-animal/proteger-poule-predateur.html)) ; des verrous, pas des crochets ([Futura](https://www.futura-sciences.com/planete/questions-reponses/poule-proteger-son-poulailler-renards-5-conseils-proteger-vos-poules-22907/)).
- Treuil vertical : loquet passif que la traction de la cordelette libère d’abord (équivalents du commerce : accessoire Kerbl 70559, barre anti-prédateur AXT).
- Latéral à crémaillère et vis sans fin : verrouillé tant que le vantail est tenu en haut et en bas (U d’au moins 10 mm, aucun jour pour faire levier).

## Incertitudes

- Couples et courants du JGY-370 donnés par les vendeurs seulement : mesurer au banc le courant de calage et la levée.
- Prix non vérifiés : crémaillère et pignon, patins, presse-étoupes, aimants, boudin EPDM, vantail découpé.
- Précision de mesure du VNH5019 et du BTS7960 à bas courant non vérifiée.
- Valeurs EN 12453 et EN 60335-2-103 issues de sources secondaires.
