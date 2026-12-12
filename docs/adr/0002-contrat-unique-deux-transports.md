# Un contrat d’API unique, servi en Modbus RTU et en HTTP local

Le contrat de la porte vit dans `api/contrat.yaml`, **indépendant du transport** : état principal, défauts, commandes, mesures, réglages, et sa propre version. La table des registres Modbus, l’OpenAPI et la page de documentation en sont **générées**, et la CI vérifie que chaque élément existe sur les deux transports.

Deux transports, au choix de l’installation, servis par la même carte :

- **Modbus RTU sur RS-485** (bus partagé, adresse par micro-interrupteurs, câble à 4 conducteurs avec le 12 V) : filaire, sans réglage réseau, parlé par tout contrôleur. La porte est esclave ; le contrat demande une interrogation au plus toutes les 5 s et expose un compteur d’événements pour ne rien manquer entre deux lectures.
- **HTTP local en JSON** sur Wi-Fi (coupé par défaut, mDNS, clé sur toute requête, aucun cloud) : les alarmes et changements d’état sont poussés par un flux SSE et un webhook facultatif.

Vu de l’extérieur, la porte se lit par **un état principal à quatre valeurs** : ouverte, fermée, en mouvement, alarme (un arrêt entre deux capteurs sans mouvement commandé est une alarme). Le détail du défaut, les mesures et les réglages restent secondaires.

Écartés : le Wi-Fi seul (fiabilité en extérieur, réglage), le filaire seul (le propriétaire veut garder le choix), MQTT (il faut un serveur ; ArgOS n’en a pas ; possible plus tard).

Décidé au grilling de la version `conception-porte` (10 décembre 2026).
