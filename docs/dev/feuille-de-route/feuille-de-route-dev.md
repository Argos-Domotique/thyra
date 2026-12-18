# Feuille de route de dev

La porte automatique Thyra, conçue pour le poulailler [alektor](https://github.com/Argos-Domotique/alektor), qui peut la dessiner dans ses plans depuis `conception-porte` et attend `firmware-porte` pour la commander. Contexte et décisions : [`docs/contexte.md`](../../contexte.md).

## Déjà livré

- **conception-porte** — Concevoir la porte ([#1](https://github.com/Argos-Domotique/thyra/issues/1), [spec](../../specs/conception-porte.md)) : les plans complets de la porte et son prix. Un modèle 3D paramétrique de porte à coulissement horizontal, en deux préréglages (350 × 450 et 400 × 500), avec ses plans A3, sa liste d’achat chiffrée, sa notice de montage illustrée et sa fiche d’intégration ; le schéma électronique et trois façons d’avoir les cartes (à la main, circuits nus à souder, commandées toutes faites) ; le contrat d’API, servi en Modbus RTU et en HTTP local. Aucune porte ni aucune carte n’a encore été construite. Sans Release.
- **0.1.0** — Le programme de la porte (`firmware-porte`, [#41](https://github.com/Argos-Domotique/thyra/issues/41), [spec](../../specs/firmware-porte.md)) : le programme de la carte ESP32-S3. La porte apprend sa course au bouton, obéit au bouton et à un contrôleur en Modbus RTU (le HTTP sur Wi-Fi est retiré du contrat, ADR 0005), s’arrête et recule sur un obstacle, se dit bloquée d’après ses capteurs, ferme sur sa réserve en coupure de courant et, si on l’a réglée pour, suit le soleil sans contact ou sans contrôleur. Une porte simulée la fait voir et manipuler sur un ordinateur ; le site installe le programme et règle la porte par USB, et explique comment l’utiliser. Il n’a encore tourné que dans un émulateur, sur aucune vraie carte.

## Prochaine : Essai de la porte

**État.** Ouvrable.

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
