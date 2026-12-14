# Modèle FreeCAD

Le modèle paramétrique de la porte, en Python, piloté par FreeCAD (sur le modèle de `plans/` d’alektor).

| Fichier | Rôle |
| --- | --- |
| `parametres.py` | **Le seul fichier de paramètres** : les préréglages (« 350 × 450 », « 400 × 500 »), la plage du passage (250–600 × 300–700 mm, cotes hors plage refusées), le côté de rangement (gauche ou droite, vu du côté protégé) l’épaisseur du vantail et la marge libre dans le boîtier (`MARGE_BOITIER`). |
| `generer.py` | Script `freecadcmd` : régénère les livrables. |
| `porte/modele.py` | Construit la porte (cadre, guidage, vantail, capot, puis le boîtier), fermée ou ouverte, rangée à droite ou en miroir à gauche ; ses cotes de dessin et les trous de fixation. |
| `porte/boitier.py` | Le boîtier (la boîte Gewiss GW 44 208 aux cotes du fabricant, presse-étoupes, perçages `Percage` et ce qui les referme), la motorisation (platine, JGY-370, accouplement, arbre, joint à lèvre, pignon), l’électronique (placée par `porte/carte.py`), les capteurs reed (Littelfuse 59140, cotes de la fiche du fabricant), leur patte et leur aimant (57140) ; l’engrenage module 1. |
| `porte/carte.py` | L’implantation de l’électronique : les deux cartes à pastilles, chaque module et composant à ses cotes (source notée), ce qu’on voit d’un module (`details`), ses broches dans les trous, le volume nécessaire (`volume`) ; les liaisons à souder, lues dans `modules.json` (rubrique `reseaux`), jamais réécrites ici. |
| `porte/plan.py` | Le plan SVG d’une carte pour la notice : trous repérés, composants, fils numérotés. |
| `porte/piece.py` | Une pièce : forme FreeCAD et débit ; `Collecte` les range par groupe et les nomme. |
| `porte/export.py` | La vue 3D glTF binaire, un matériau par matériau réel, déterministe ; un module a en plus une couleur par élément (`TEINTES`, dans les sommets). |
| `prix.csv` | La table de prix, **tenue à la main** : référence, article, mesure du besoin (u, m, m²), conditionnement, unité d’achat, prix TTC, date du relevé, vendeur et lien vers l’article chez un vendeur français en ligne (vide : la ligne est signalée « sans lien »). |
| `porte/prix.py` | Copié d’alektor : lit et valide `prix.csv` (colonnes, mesure, prix, conditionnement, date, référence en double refusée). |
| `porte/chiffrage.py` | La liste d’achat chiffrée : les pièces du modèle reliées à leurs références (`REGLES`), la quincaillerie de chaque assemblage comptée depuis les pièces (`REGLES_QUINCAILLERIE` : un trou, une vis) et l’outillage, à part et hors du total (`REGLES_OUTILS`) ; une ligne sans prix ou sans lien est signalée, jamais comptée à zéro ; le total est daté du relevé le plus ancien. |
| `tarifs-cartes.csv` | Les tarifs du fabricant des cartes commandées, **tenus à la main** : montant, unité, « publié », « relevé » ou « estimé », date, source ; et le cours de l’euro. |
| `porte/commandee.py` | Les deux cartes commandées toutes faites, lues dans `fabrication.json` : ce que le fabricant soude (`Plaque.soudes`) et ce qui reste à poser. `construire(…, plaques=PLAQUES_COMMANDEES)` donne la porte qui les porte. |
| `porte/nue.py` | De même, les deux circuits nus à souder (`PLAQUES_NUES`) : les pièces des cartes à pastilles, sans trous à chercher. |
| `porte/commande.py` | Le devis calculé de ces cartes (`devis(portes)`), leurs articles pour la liste d’achat, et ce qui n’est pas connu (`INCONNUS`). |
| `porte/comparaison.py` | Les trois façons côte à côte, pour une et trois portes : `cartes-comparees.json`. |
| `porte/pdf.py` | Copié d’alektor : écrivain PDF vectoriel minimal, A3 paysage (A4 portrait pour la notice), déterministe octet pour octet (aucune date, aucune métadonnée). Chaque page s’écrit aussi en SVG (`Page.svg`), mêmes traits et mêmes nombres en points : l’aperçu du plan que montre la page « Plans ». |
| `porte/dessin.py` | Copié d’alektor (sans les repères de niveau) : vues calculées par TechDraw (`projectEx`, lignes cachées retirées), coupes, mise en page sur une planche A3 (échelle normalisée, cotes, cartouche, tableaux). `epurer` écrit la même encre d’une seule façon, sous macOS comme sous Linux (points inutiles, arêtes coupées en deux, traits dessinés deux fois). |
| `porte/planches.py` | Les six plans A3 d’un préréglage (`dessiner_planches` : chacune en PDF et en aperçu SVG) : ensemble, vantail (découpe), cadre (profilés, trous de fixation, lumières du U et du capot), perçages du boîtier (`Percage` de `porte/boitier.py`) et chemin du câble du bus, positions de pose (les cotes de la notice, mot pour mot). |
| `porte/debrayage.py` | Le débrayage : levier, axe, manivelle, berceau du moteur, ressort et contact ; leurs cotes, leurs formes et leur pose entre embrayé et débrayé (`construire(…, debrayage=0…1)`). |
| `porte/cotes.py` | Les cotes de pose de la notice : chaque pièce posée depuis un bord de la pièce qui la porte, chaque fixation (`Modele.fixations`, `fixations.py`) depuis les bords de la pièce où l’on perce, les cordons de colle ; textes partagés par les images de la notice et la planche 5/6. |
| `porte/cable.py` | Le chemin recommandé du câble du bus, depuis les pièces du modèle : boucle d’égouttage sous son presse-étoupe, attaches le long du capot et du montant côté rangement, puis le mur au-delà du cadre ; jamais devant le passage. Dessiné sur le plan du boîtier et dans la notice ; ni pièce du modèle ni ligne d’achat. Et le chemin de la rallonge des capteurs, du raccord de leurs fils (300 mm, trop courts) au presse-étoupe « capteurs » : elle, est dans la liste d’achat. Les fils des capteurs et les conducteurs de la rallonge, jusqu’aux quatre raccords étanches (`rallonge_raccordee`), dessinés à l’étape 7.3. |
| `porte/fiche.py` | La fiche d’intégration d’un préréglage (JSON) : encombrement fermé et ouvert, trous de fixation, entrée du câble et masse depuis le modèle (densité par matériau dans `DENSITES_G_CM3`), consommation depuis la liste des modules du schéma (`docs-site/static/electronique/modules.json`), prix total et date depuis le chiffrage. Aucun champ propre à un usage. |
| `porte/notice.py` | La notice de montage d’un préréglage : l’ordre des étapes et de leurs sous-étapes (`ETAPES` : pièces posées, part de chaque règle de quincaillerie, vue), la porte finie sur le mur percé en première étape, l’ouverture à préparer dans le mur déjà percé (`ouverture`, et son dessin coté `notice-<préréglage>-mur.svg`), une image SVG par sous-étape (pour de petites pièces, `SousEtape.gros_plan` : la porte entière, leur emplacement cerclé et nommé, puis deux gros plans ; sinon pièces déjà posées en gris, celles de la sous-étape en couleur, sa visserie dessinée à sa place avec son repère et son nombre, ce qui est monté ailleurs en vignette, le mur dès la pose du cadre, lignes cachées par TechDraw), le débit, les perçages et les pliages (dans le JSON), et les réglages au premier essai, dernière étape. |
| `porte/notice_pdf.py` | La notice à imprimer d’un préréglage (`notice-<préréglage>.pdf`, A4 portrait) : couverture (couleurs, sommaire), ouverture du mur, puis une page par sous-étape (image, consignes, cotes de pose, pièces, visserie). Les images SVG de la notice y sont retracées en opérateurs PDF (`dessiner_svg`, sous-ensemble SVG connu, le reste refusé) ; déterministe octet pour octet. |
| `porte/fixations.py` | Où se pose chaque vis, écrou, rivet, rondelle, cheville ou entretoise de la liste d’achat : un emplacement (point, sens d’entrée, pièces assemblées) par article compté, déduit des pièces du modèle, dans l’ordre du montage. Une règle de visserie sans emplacement est refusée. |
| `porte/catalogue.py` | Le catalogue de quincaillerie : une fiche par référence de `REGLES_QUINCAILLERIE` (cotes, matière, norme, mots pour la chercher ailleurs) et son modèle 3D dessiné depuis les cotes ; `catalogue.json` et `catalogue.glb`, communs aux préréglages. Une référence sans fiche est refusée. |
| `porte/livrables.py` | Écrit `catalogue.json` et `catalogue.glb`, `cartes-nues.glb`, `cartes-commandees.glb` et `cartes-comparees.json`, puis, par préréglage, les listes `pieces-<préréglage>-nue.csv` et `pieces-<préréglage>-commandee.csv`, les images `notice-<préréglage>-14-nue-<k>.svg` et `notice-<préréglage>-14-commandee-<k>.svg`, un `.glb`, la liste chiffrée `pieces-<préréglage>.csv`, les plans `plan-<préréglage>-<n>-<planche>.pdf` et leurs aperçus `plan-<préréglage>-<n>-<planche>.svg`, la fiche `integration-<préréglage>.json` et la notice `notice-<préréglage>.json` avec ses images `notice-<préréglage>-<nn>-<k>.svg` (étape nn, sous-étape k) et `notice-<préréglage>-mur.svg`, et la notice à imprimer `notice-<préréglage>.pdf` dans un dossier. |
| `comparer_livrables.py` | Copié d’alektor : compare les livrables commités à une régénération (CSV, PDF, JSON et SVG octet pour octet, les `.glb` par ce qu’ils disent du modèle, à 2 mm près). |

## Le site

Les pages de « La porte » (`docs/porte/`) s’adressent au propriétaire : elles ne disent ni d’où viennent les données ni comment les régénérer. Cette information vit ici et dans `electronique/README.md` et `api/README.md`.

- **Prix** : `prix.csv`, tenue à la main, rien n’est récupéré automatiquement (voir « Changer un prix »).
- **Catalogue** : les fiches sont dans `porte/catalogue.py` ; cotes de la norme quand l’article en suit une, sinon de la page du vendeur cité (relevée le 11 décembre 2026), pas des mesures ; filet figuré par des nervures au pas réel, pas par une hélice.
- **Plans** : la page montre l’aperçu SVG de chaque PDF (`docs-site/src/components/ApercusPlans.tsx`).
- **Cotes** : `parametres.py` (passage, côté de rangement, épaisseur du vantail, `MARGE_BOITIER`), puis régénérer.
- **Fiche d’intégration** : publiée sous `docs-site/static/porte/integration-<préréglage>.json`, sans page du site à elle (page retirée au ticket #23). Cotes en millimètres dans le repère du modèle, vu du côté protégé : x le long du passage depuis son bord gauche, y vers le mur (appui en y = 80), z depuis le seuil ; rangée à gauche, x devient `largeur − x`. Un dépôt qui l’utilise l’épingle par le SHA d’un commit de `main` (`https://raw.githubusercontent.com/Argos-Domotique/thyra/<SHA>/docs-site/static/porte/integration-350x450.json`), jamais par une branche, et relit ses champs quand `format` change.

## Changer un prix

Corrige la ligne de `prix.csv`, sa date de relevé et son lien, puis régénère (la liste chiffrée et la fiche d’intégration changent). Une nouvelle pièce du modèle demande une règle dans `porte/chiffrage.py`, sa quincaillerie une règle dans `REGLES_QUINCAILLERIE` (et une fiche dans `porte/catalogue.py` pour une nouvelle référence, ses emplacements dans `porte/fixations.py` si elle se compte à l’unité), et l’une et l’autre une étape dans `porte/notice.py` (`ETAPES`) (les tests refusent une pièce qu’aucune règle ne relie à une référence, un assemblage sans quincaillerie, une ligne d’achat sans lien ou sans prix, et une pièce ou une règle qu’aucune étape de la notice n’utilise).

Le prix des circuits nus et des cartes commandées se change dans `tarifs-cartes.csv` (montant et date), puis en régénérant.

## Régénérer

FreeCAD 26.3 (même version que la CI) :

```bash
freecadcmd modele/generer.py
```

Sous macOS : `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd modele/generer.py`.

Les livrables vont dans `docs-site/static/porte/` : **commite-les**. La fiche d’intégration lit la consommation dans `docs-site/static/electronique/modules.json` : après `python3 electronique/generer.py`, régénère aussi le modèle. La CI (`.github/workflows/modele.yml`) relance le script, puis les tests, et échoue s’ils ne correspondent plus au modèle.

## Tests

Les tests tournent avec le Python de FreeCAD. Une fois, créer le venv depuis lui :

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/python -m venv --system-site-packages modele/.venv
modele/.venv/bin/python -m pip install pytest
```

Puis `/t`, ou `cd modele && .venv/bin/python -m pytest`. `tests/conftest.py` rend les modules FreeCAD importables (`FREECAD_LIB` pour un autre emplacement) et relance la suite sous `freecadcmd`, comme la CI (`THYRA_SANS_FREECADCMD=1` garde le venv).
