"""Les seuils qui trahissent un obstacle ou une porte bloquée : le seul endroit où les régler.

**Provisoires, à calibrer à ``essai-porte``** : ils viennent des annonces de
vendeurs du moteur (``electronique/moteur.py``), pas d’une mesure.

``generer.py`` en écrit ``decisions/seuils.h``, que lit le programme.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "electronique"))

import moteur  # noqa: E402

# Au-dessus de cette force au bord du vantail, quelque chose le retient. Entre le
# courant d’une course (≈ 150 mA, carte.py) et celui du calage, borné par R3 (≈ 290 mA).
FORCE_OBSTACLE_N = 30
COURANT_OBSTACLE_MA = round(moteur.courant_pour_force(FORCE_OBSTACLE_N) * 1000)
# Le courant doit rester au-dessus du seuil tout ce temps.
PERSISTANCE_COURANT_MS = 200

# En dessous de cette part de la vitesse normale, le vantail est retenu. Plus
# bas que la vitesse qui fait dépasser la durée maximale (1 / 1,5) : une porte
# seulement lente finit « bloquée », pas « obstacle ».
PART_VITESSE_OBSTACLE = 0.5
VITESSE_OBSTACLE_UM_S = round(PART_VITESSE_OBSTACLE * moteur.VITESSE_MM_S * 1000)
# La vitesse se mesure au codeur, sur ce temps.
FENETRE_VITESSE_MS = 300

# Au démarrage, le courant monte et le vantail part de l’arrêt : rien à en conclure.
DEMARRAGE_MS = 500

# Retenu à moins de cette distance du capteur attendu, le vantail est au bout de
# sa course : c’est le capteur qui se tait, pas un obstacle.
TOLERANCE_BOUT_DE_COURSE_UM = 5000

# Une course plus longue que ce pourcentage de sa durée normale s’arrête (règle
# de la spec, pas un seuil à calibrer).
DUREE_MAX_POURCENT = round(moteur.FACTEUR_DELAI_MAX * 100)

# L’apprentissage se fait à cette part de la pleine allure : le vantail vient
# buter sans élan sur ce qu’il ne connaît pas. La vitesse est supposée suivre la
# tension du moteur ; la durée normale apprise en dépend.
ALLURE_APPRENTISSAGE_POURCENT = 50
# Un capteur qui n’est pas trouvé en ce temps ne le sera pas : la plus longue
# course de toutes les portes, à cette allure, avec la marge de la spec.
DUREE_MAX_APPRENTISSAGE_MS = round(moteur.DUREE_COURSE_MAX_S * 1000 * 100 / ALLURE_APPRENTISSAGE_POURCENT)
