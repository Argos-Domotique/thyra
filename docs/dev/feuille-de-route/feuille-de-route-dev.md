# Feuille de route de dev

La porte automatique Thyra, conçue pour le poulailler [alektor](https://github.com/Argos-Domotique/alektor), qui peut la dessiner dans ses plans depuis `conception-porte` et attend `firmware-porte` pour la commander. Contexte et décisions : [`docs/contexte.md`](../../contexte.md).

## Déjà livré

- **conception-porte** — Concevoir la porte ([#1](https://github.com/Argos-Domotique/thyra/issues/1), [spec](../../specs/conception-porte.md)) : les plans complets de la porte et son prix. Un modèle 3D paramétrique de porte à coulissement horizontal, en deux préréglages (350 × 450 et 400 × 500), avec ses plans A3, sa liste d’achat chiffrée, sa notice de montage illustrée et sa fiche d’intégration ; le schéma électronique et trois façons d’avoir les cartes (à la main, circuits nus à souder, commandées toutes faites) ; le contrat d’API, servi en Modbus RTU et en HTTP local. Aucune porte ni aucune carte n’a encore été construite. Sans Release.

## Prochaine : Le programme de la porte

**État.** Ouvrable.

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
