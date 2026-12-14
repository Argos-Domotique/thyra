# Réserve par supercondensateurs et comportements réglables

Un moteur à vis sans fin fige le vantail là où il est quand le courant tombe. La porte porte donc sa propre **réserve d’énergie en supercondensateurs** (≈ 1 500 J : une fermeture complète plus 24 h de veille, marge ×2). Ils supportent le gel et ne demandent aucun entretien, contrairement à une batterie NiMH ou LiFePO4 (pas de charge sous 0 °C) ; un onduleur au coffret ne protège pas d’un câble coupé.

Ce que la porte fait seule est **réglable**, parce qu’un usage n’est pas l’autre :

- **en coupure** : fermer à la tombée de la nuit (par défaut ; tout de suite si la coupure survient de nuit ou sans coordonnées), fermer tout de suite, ou rester. Fermer tout de suite en plein jour enfermerait des animaux dehors, loin de l’eau et du grain ;
- **en perte de contact** (aucune trame depuis un délai réglable) : fermer jamais, au crépuscule ou tout de suite ; ouvrir au lever du jour, oui ou non. Réglage d’usine : ne rien faire.

Les heures du soleil sont **facultatives** : calculées par la carte (horloge DS3231, éphémérides) si des coordonnées sont écrites à l’installation, jamais dans le dépôt ; sans elles, les choix liés au soleil sont refusés. Un levier débraye le pignon pour manœuvrer à la main pendant une coupure prolongée ; il doit être du côté protégé.

Décidé au grilling de la version `conception-porte` (10 décembre 2026).
