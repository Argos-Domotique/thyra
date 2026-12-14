# Le câble Modbus est le seul transport de l’API

L’[ADR 0002](0002-contrat-unique-deux-transports.md) prévoyait deux transports : Modbus RTU sur RS-485 et HTTP local sur Wi-Fi. **Le HTTP est retiré** du contrat, de ses formes générées et du site. Il n’a jamais été servi, aucun usage ne le demande (le contrôleur connu sera filaire), et il coûterait cher au programme de la carte : clé, connexion au réseau, flux d’événements, webhook, consommation. Garder au contrat une fonction non prévue tromperait un intégrateur.

Le reste de l’ADR 0002 tient : une source unique, `api/contrat.yaml`, indépendante du transport, dont la table des registres et la page sont générées. Les adresses Modbus ne changent pas. L’ESP32-S3 garde son Wi-Fi, éteint : y revenir reste possible sans changer de carte.

Conséquence : une porte sans contrôleur n’a pas de réseau pour être réglée. Elle se règle par USB, depuis le navigateur.

Écarté : laisser le HTTP au contrat, marqué « non disponible ».

Décidé au grilling de la version `firmware-porte` (14 décembre 2026).
