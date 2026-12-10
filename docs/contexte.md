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

## Ouvert à ce jour

- Sens de coulissement de chaque porte, entraînement (treuil, crémaillère), moteur exact (couples annoncés seulement par les vendeurs : à mesurer).
- Liaison avec le poulailler (filaire, Wi-Fi, autre) et forme de l’API.
- Comportement sans le poulailler : se ferme-t-elle seule au crépuscule (capteur de lumière, horloge) ?
- Comportement en coupure de courant : un moteur à vis sans fin fige le vantail là où il est ; batterie dans la porte ou fermeture garantie ?
- Outil de conception 3D (alektor modélise en FreeCAD piloté par Python, paramétrique, avec livrables vérifiés par la CI) et fabrication du boîtier (boîte étanche du commerce ou impression 3D).
- Seuils de force et de courant (aucune norme pour les volailles ; les normes de portails motorisés visent l’humain).

## Sources

- [Portes du commerce : comparatif](dev/recherches/portes-du-commerce.md)
- [Composants pour concevoir nos portes](dev/recherches/composants-porte.md)
