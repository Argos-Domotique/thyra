# Trois façons d’avoir les cartes électroniques

La version devait se passer de circuit imprimé sur mesure : deux cartes à pastilles, câblées à la main. Les tests humains ont montré ce que cela demande à qui ne soude pas : des dizaines de liaisons, une erreur possible à chacune. La porte propose donc **trois façons, au choix** :

- **à la main**, sur cartes à pastilles avec des modules du commerce ;
- **circuits nus** commandés, où l’on soude les mêmes modules, sans fil entre eux ;
- **cartes commandées toutes faites**, équipées de puces à la place des modules, l’ESP32-S3 DevKitC-1 restant enfiché.

La façon à la main reste complète : elle ne dépend d’aucun fabricant, et c’est la moins chère pour une seule porte. Les deux autres gardent les bords, les trous de vis et les borniers des cartes à pastilles ; la boîte, la mécanique et le contrat d’API sont les mêmes, et un seul micrologiciel doit suffire.

Le prix à payer : trois variantes à tenir d’accord. `electronique/carte.py` reste la source commune des liaisons, `nue.py` et `commandee.py` n’en décrivent que la forme ; la liste d’achat et l’étape 14 de la notice se déduisent de chacune, et la CI refuse tout écart. Une valeur changée dans `carte.py` se reporte sur les trois.

Décidé après les tests humains de la version `conception-porte` (13 décembre 2026, tickets #37 à #39). Remplace « sans circuit imprimé sur mesure ». Aucune de ces cartes n’a encore été commandée ni essayée.
