# Feuille de route de dev

La porte automatique Thyra, conçue pour le poulailler [alektor](https://github.com/Argos-Domotique/alektor), qui attend `conception-porte` pour la dessiner dans ses plans et `firmware-porte` pour la commander. Contexte et décisions : [`docs/contexte.md`](../../contexte.md).

## Déjà livré

## Prochaine : Concevoir la porte

**État.** Ouvrable.

**Nom.** `conception-porte`

**Type.** documentation

**N° prévu.** Aucun (pas de Release).

**Objectif.** Le propriétaire a les plans complets de sa porte et sait ce qu’elle coûte : un modèle 3D paramétrique de la porte (vantail, glissières, moteur, boîtier électronique propre à la porte, capteurs de position, bord souple, verrou), en deux tailles (porte des poules 350 × 450, trappe de parc 400 × 500), avec sa liste des pièces chiffrée, son schéma électronique et son contrat d’API publié, consultables sur la documentation. Alektor peut alors dessiner la porte dans ses plans.

**Bloquée par.** Aucune.

**À trancher au grilling.** Le sens de coulissement de chaque taille, l’entraînement et le moteur, la liaison avec le poulailler, le comportement sans poulailler et en coupure de courant, l’outil de conception 3D, la fabrication du boîtier.

**Hors périmètre.**

- Le programme de la carte → `firmware-porte`.
- La construction et l’essai d’une vraie porte → `essai-porte`.

## Ensuite : Le programme de la porte

**État.** Bloquée : il reste **conception-porte**.

**Nom.** `firmware-porte`

**Type.** mineure

**N° prévu.** **0.1.0**

**Objectif.** La porte obéit à qui la commande : sa carte ouvre et ferme la porte sur demande par son API, s’arrête et recule sur un obstacle, signale une porte bloquée d’après ses capteurs de position, et se ferme seule la nuit si elle perd le contact avec le poulailler.

**Bloquée par.**

- **conception-porte** — la carte, les capteurs et le contrat d’API ne sont pas encore conçus.

**Hors périmètre.**

- Les règles du poulailler (soleil, alternance des parcs, confinement) → `portes-automatiques` d’alektor.

## Ensuite : Essai de la porte

**État.** Bloquée : il reste **firmware-porte**.

**Nom.** `essai-porte`

**Type.** analyse

**N° prévu.** Aucun (pas de Release).

**Objectif.** Avant d’en poser trois au poulailler, une porte de chaque taille est construite et éprouvée : force sur un obstacle, gel, poussière, coupure de courant, tentative d’effraction. Le propriétaire construit en confiance, et les plans sont corrigés si l’essai le demande.

**Bloquée par.**

- **firmware-porte** — la porte ne peut pas s’essayer sans son programme.

**Hors périmètre.**

- La pose au poulailler → `choix-portes` puis `mise-en-service` d’alektor.

## Plus tard (pas encore planifié)

### Coulissement vertical

Proposer une variante de la porte qui coulisse de bas en haut, pour les poses où il n’y a pas de place sur les côtés du passage. Écartée de `conception-porte`, qui ne fait que le coulissement horizontal (ADR 0001) ; à reprendre si un cas d’usage le demande.
