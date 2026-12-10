---
sidebar_label: "Le programme de la porte"
sidebar_position: 2
---

# Le programme de la porte

> Extrait de la feuille de route.

**État.** Bloquée : il reste [Concevoir la porte](./conception-porte.md).

**Nom.** `firmware-porte`

**Type.** mineure

**N° prévu.** **0.1.0**

**Objectif.** La porte obéit à qui la commande : sa carte ouvre et ferme la porte sur demande par son API, s’arrête et recule sur un obstacle, signale une porte bloquée d’après ses capteurs de position, et se ferme seule la nuit si elle perd le contact avec le poulailler.

**Bloquée par.**

- [Concevoir la porte](./conception-porte.md) — la carte, les capteurs et le contrat d’API ne sont pas encore conçus.

**Hors périmètre.**

- Les règles du poulailler (soleil, alternance des parcs, confinement) → `portes-automatiques` d’alektor.
