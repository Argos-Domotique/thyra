# Thyra

**La porte automatique d’ArgOS.**

Thyra est une porte coulissante motorisée conçue de bout en bout comme un objet à part entière : sa mécanique, son boîtier, son électronique, ses matériaux et son programme. Elle s’ouvre et se ferme sur commande, s’arrête devant un objet bloquant, sait si elle est vraiment fermée ou bloquée, et publie une API pour que d’autres la pilotent. Elle est née pour [alektor](https://github.com/Argos-Domotique/alektor), le poulailler connecté d’[ArgOS](https://github.com/UlyssouLV/ArgOS), qui en pose et les commande par cette API.

Le nom vient du grec ancien *θύρα*, « porte ».

<!-- sync:avancement-feuille-de-route -->
<p align="center">
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="docs/img/avancement-feuille-de-route.svg" alt="Feuille de route : 67 % (2 versions livrées sur 3, 1 restantes)" width="760" /></a>
</p>
<p align="center">
  <b>Ouvrable maintenant</b><br />
  Essai de la porte <i>(Prochaine)</i>
</p>
<p align="center">
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="https://img.shields.io/badge/ouvrables-1-1b6b3a?style=for-the-badge" alt="1 versions ouvrables" /></a>
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="https://img.shields.io/badge/bloqu%C3%A9es-0-1e3a5f?style=for-the-badge" alt="0 versions bloquées" /></a>
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="https://img.shields.io/badge/feuille_de_route-%E2%86%92-0f2338?style=for-the-badge" alt="Toute la feuille de route" /></a>
</p>
<!-- /sync:avancement-feuille-de-route -->

## Ce que contient ce dépôt

- **La conception** : le modèle 3D paramétrique de la porte, en deux préréglages (350 × 450 mm et 400 × 500 mm), ses plans A3, sa liste des pièces chiffrée, sa notice de montage, son schéma électronique et les fichiers pour commander ses cartes. Aucune porte n’a encore été construite : des valeurs restent à vérifier à l’essai.
- **L’API** : le contrat qui dit comment commander la porte et lire son état, en Modbus RTU, par câble.
- **Le programme de la carte**, dans [`programme/`](programme/README.md) : la porte apprend sa course, s’ouvre, se ferme et réagit à un obstacle, au bouton ou en Modbus, suit le soleil quand elle est sans contrôleur et se ferme pendant une coupure de courant. Ce qu’on en fait au quotidien : [Utiliser la porte](docs/porte/utiliser-la-porte.mdx). Une [porte simulée](programme/README.md#lancer-la-porte-simulée) l’essaie sur un ordinateur. Le même programme [se compile pour la carte](programme/README.md#le-programme-de-la-carte) et démarre dans un émulateur ; il [s’installe, et la porte se règle, par USB depuis le site](docs/porte/installer-le-programme.mdx), à partir de la v0.1.0. Il n’a encore tourné sur aucune vraie carte.
- **La feuille de route** : ce qui arrive, version par version, dans [`docs/dev/feuille-de-route/feuille-de-route-dev.md`](docs/dev/feuille-de-route/feuille-de-route-dev.md).

## Ce que la porte doit garantir

| Exigence | Ce que ça veut dire |
| --- | --- |
| Sûre pour les poules | Force limitée, bord souple, arrêt et recul sur obstacle |
| Sûre la nuit | Jamais ouverte la nuit, même si celui qui la commande tombe en panne |
| Honnête | « Fermée » vient d’un capteur de position, jamais du moteur ; une porte bloquée est signalée |
| Contre les prédateurs | Verrouillée contre le renard et la fouine |
| Réparable | Pièces du commerce remplaçables (moteur, électronique) |
| Robuste et belle | Extérieur, poussière, gel ; une finition qualitative |

Le détail des choix et leurs raisons : [`docs/contexte.md`](docs/contexte.md).


