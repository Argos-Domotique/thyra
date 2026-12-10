# Écarts avec le pack

Modifications faites dans ce dépôt sur des fichiers qui viennent de `workflow-agents-pack` (skills, hooks, scripts, `agents/docs/`, modèles docs-site). Un `/up` (`update-from-pack.sh`) **écrase** ces fichiers : tant qu’une ligne est **à reporter**, le hook `bloque-up-ecarts-pack` refuse `/up`. Reporter d’abord dans le pack (skill **`remonter-au-pack`**, `/rap`), puis passer le statut à **reporté** (ou **abandonné** si la modification ne doit pas survivre).

Ce qui est propre au projet (skill ou hook absent du pack, valeurs de `agents/roles.yml`, `AGENTS.md`) n’a pas sa place ici : `/up` ne l’écrase pas.

| Date | Sujet | Fichiers du dépôt | Où dans le pack | Statut |
| --- | --- | --- | --- | --- |
| 2026-12-10 | Bandeau d’avancement : le nom du projet est lu dans le titre `# <Nom>` du README au lieu de « BBASS AGENTS IA » écrit en dur (porté depuis alektor) | `scripts/avancement-feuille-de-route.mjs`, `scripts/deblocages-feuille-de-route.test.mjs`, copies sous `agents/skills/process/initialise-le-repo/references/scripts/` (et `.claude/`, `.cursor/`) | `skills/process/initialise-le-repo/references/scripts/avancement-feuille-de-route.mjs` | à reporter |
| 2026-12-10 | Bloqueur d’un autre dépôt (`- **<dépôt>/<nom>** — raison`), levé par une section `## Livré ailleurs` (porté depuis alektor) | `scripts/deblocages-feuille-de-route.mjs`, `scripts/deblocages-feuille-de-route.test.mjs`, `docs/dev/feuille-de-route/README.md`, copies sous `agents/skills/process/initialise-le-repo/references/` (et `.claude/`, `.cursor/`) | `skills/process/initialise-le-repo/references/scripts/deblocages-feuille-de-route.mjs`, `references/feuille-de-route/README.md` | à reporter |
| 2026-12-10 | Dépendances `three` et `@types/three` de la vue 3D ajoutées à `docs-site/package.json`, fichier listé dans `docs-site/PACK_OWNED.txt` : `update-from-pack.sh --with-docs` les effacerait. Le pack devrait fusionner les dépendances du projet au lieu d’écraser `package.json` | `docs-site/package.json`, `docs-site/package-lock.json` | `docs-site/package.json`, `scripts/update-from-pack.sh` | à reporter |
