# Les décisions de la porte sont séparées de ses pilotes

Le programme est écrit en C++ avec **ESP-IDF**, l’outil du fabricant de la puce, et coupé en deux : les **décisions** (mouvement, obstacle, soleil, coupure, contact, bouton, réponses Modbus), qui ne touchent à aucun composant, et les **pilotes** (moteur, capteurs, horloge, RS-485, sommeil, USB), qui ne décident rien.

Aucune carte ni aucune porte n’existe pendant `firmware-porte`. Les décisions tournent donc aussi sur un ordinateur, face à une **porte simulée** : les tests y rejouent une nuit, un obstacle ou une coupure en un instant, et un contrôleur s’y met au point en Modbus. C’est le même code que sur la carte, pas une imitation. Les pilotes ne sont que compilés et démarrés dans un émulateur ; leur vérité viendra d’`essai-porte`.

Écartés : Arduino (plus simple, mais moins adapté au sommeil profond dont dépend la réserve) ; ESPHome (pensé pour Home Assistant, peu adapté à notre contrat Modbus et à nos tests) ; attendre une vraie porte pour écrire le programme (les erreurs de logique se trouveraient moteur en marche).

Décidé au grilling de la version `firmware-porte` (14 décembre 2026).
