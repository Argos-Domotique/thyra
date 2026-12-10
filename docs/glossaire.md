# Glossary

- **Porte** — le produit Thyra : un vantail coulissant motorisé sur son cadre, avec son boîtier électronique, ses capteurs et son API.
- **Passage** — l’ouverture libre que la porte ferme, en largeur × hauteur. Ses cotes sont les paramètres de la porte (250–600 × 300–700 mm).
- **Préréglage** — un jeu de cotes de passage nommé par ses cotes (« 350 × 450 », « 400 × 500 ») pour lequel les livrables sont générés.
- **Vantail** — la plaque qui coulisse et ferme le passage.
- **Cadre** — l’ensemble en aluminium qui porte glissières, crémaillère, boîtier, capteurs et capot, et se fixe par des trous cotés : l’interface de montage.
- **Côté de rangement** — le côté (gauche ou droite), vu du côté protégé, où le vantail se range quand la porte est ouverte.
- **Côté protégé** — le côté du mécanisme, du levier de débrayage et du bouton : celui qu’un prédateur n’atteint pas.
- **Débrayage** — sortir le pignon de la crémaillère par le levier pour manœuvrer le vantail à la main.
- **État principal** — ce qu’on lit d’abord de la porte : ouverte, fermée, en mouvement ou alarme.
- **Défaut** — le détail d’une alarme : bloquée, obstacle, débrayée, sur réserve, contact perdu. Un défaut verrouillé ne se lève que par « acquitter ».
- **Réserve** — les supercondensateurs de la porte, qui lui permettent de fermer sans courant.
- **Perte de contact** — aucune trame valide adressée à la porte depuis un délai réglable.
- **Contrat** — `api/contrat.yaml`, la description indépendante du transport de ce que la porte expose ; ses formes Modbus et HTTP en sont générées.
- **Fiche d’intégration** — le fichier JSON d’un préréglage qui donne à un intégrateur l’encombrement, les fixations, le câble, la masse, la consommation et le prix.
- **Table de prix** — `modele/prix.csv`, tenue à la main : une ligne par article, avec son prix TTC et la date de son relevé.
- **Liste des pièces chiffrée** — le CSV d’un préréglage qui relie chaque pièce du modèle à ses références et à leur prix ; une pièce sans prix y est signalée, le total est daté du relevé le plus ancien.
- **Plans** — les quatre planches A3 PDF d’un préréglage (ensemble, vantail, cadre, perçages du boîtier), générées par le modèle.
- **Perçage** — un trou rond à faire dans la boîte du boîtier ou son couvercle (passage de l’arbre, bouton, LED, axe du levier, presse-étoupes), coté sur la planche « Perçages du boîtier ».
