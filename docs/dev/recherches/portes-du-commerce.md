# Portes automatiques du commerce pilotables de l’extérieur

Recherche du 10 décembre 2026, faite pour la version `choix-portes` d’alektor. Question : quelles portes de poulailler vendues en France ou en Europe peut-on commander depuis notre propre boîtier ? Le critère éliminatoire est le pilotage de l’extérieur (bornes, moteur 12 V commandable, API). Les prix TTC sont des relevés web non datés au jour près.

## Réponse courte

- **AXT-electronic** (Allemagne, vendu en France via Ducatillon et Truffaut) est le seul fabricant vraiment pilotable. C’est un treuil à cordelette qui lève un vantail qu’on fournit (0,3 à 3 kg).
  - **VSF/r** (121 €) : courant présent = ouvert, courant coupé = fermé, la fermeture se fait sur piles NiMH.
  - **VSD** (125 €) ou l’ancien **VSB** : capteur crépusculaire intégré ; un contact sec sur les bornes 3–4 demande la fermeture.
- **Aucun** produit ne renvoie un état fiable (ouvert, fermé, bloqué). La cordelette détendue fait croire au treuil que la porte est fermée, même vantail coincé.
- **Aucune** porte toute faite ne fait 400 × 500.
- La plupart des fabricants ne publient ni indice IP, ni consommation, ni plage de température. Seul Omlet donne IPX6 et −20 à 65 °C.
- Marques cherchées sans trouver de fiche produit ni de revendeur : Hühner-Klappe Döbler, Gardigo, Ecopoule/Opal, Raptorz, Hendoor, Wotan.

## Comparatif

| Produit | Type | Taille, vantail | Alimentation | Pilotage externe | Prix TTC | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| **AXT VSF/r** | Guillotine, treuil | Vantail fourni 0,3–3 kg ; course ≈ 65 cm (notice VSF) | Bloc 12 V + 4 AA NiMH | **Oui** : courant présent/coupé ; aucun état renvoyé | 121 € | Référence, solution de repli |
| **AXT VSD / VSB** | Guillotine, treuil | 200 g–3 kg, levée 70 cm (VSB 60 cm, 5 kg avec poulie) | 4 AA ou 12 V | Bornes 3–4 = fermeture (notice VSB), 7–8 = bouton bascule ; LED « fermé » 2 h seulement | 125 € | Possible, à confirmer chez AXT |
| AXT VSE | Guillotine, treuil | 0,2–3 kg, kits 22×33, 30×40, 33×50 | 4 AA, 12 V option | Bouton seulement | 156 € ; kit 33×50 197–209 € | Non |
| Kerbl Duo Smart | Guillotine | S 220×330, M 300×400, L 430×400, jusqu’à 2,5 kg | Secteur, solaire option | Wi-Fi + cloud Kerbl, pas d’API ; bouton externe | 134–144 € | Non (cloud, trop bas) |
| Kerbl Hobbyfarming | Guillotine | 40×43 cm, 0,5–2,5 kg | 4 AA ou secteur | Minuterie et lumière seulement | 128–198 € | Non |
| JOSTechnik HK2 / PHB2 | Guillotine en cadre, autobloquante | 230×340, 300×450, 340×550, 420×370, 485×740 | 230 V / 12 V, piles | Bouton et afficheur d’état déporté ; pas de domotique | 144–210 € | Non (pas de 400×500) |
| ChickenGuard Pro | Guillotine, treuil | 2 kg (Extreme 4 kg) ; données contradictoires | 4 AA ou 9–12 V | Fermé (minuterie, lumière) | ≈ 119–169 $ | Non |
| Omlet Smart Autodoor | Guillotine en cadre | **19,5 × 30 cm** | 4 AA ou câble | API cloud avec webhooks | — | Non (trop petit, cloud) |
| Run-Chicken T50 / Giant | Guillotine en cadre | Giant 36 × 50 cm, 111 cm de haut ouvert | Li-ion USB-C | Bluetooth seulement | 130–299 € | Non |

## Notes

- AXT, notice VSB : 6–12 V DC sur les contacts 1/2, fusible 1 A ; « Über Kontakte 3 und 4 kann VSB auch mittels Schalter (Schliesser) geschlossen werden » ; détection du bas quand moins de 200 g pendent ; sur blocage ou charge > 5 kg le moteur se coupe et réessaie après ≈ 3 min. Le VSB n’a plus de page produit (peut-être arrêté).
- AXT, notice VSF : course ≈ 65 cm, ouverture ≈ 40 s sur 12 V, coupure de surcharge ≈ 2 kg sur piles et 4–5 kg sur 12 V, nouvel essai toutes les 10 s ; le gel du vantail est cité ; la notice prévient que la force à la coupure peut blesser.
- À confirmer chez AXT avant achat : le comportement d’un contact sec sur les bornes 3–4 du VSD, l’encombrement du boîtier, la levée maximale du VSF/r.
- Masse des vantaux en aluminium (2,7 g/cm³) : 370 × 500 × 4 mm ≈ 2,0 kg ; 440 × 550 × 3 mm ≈ 2,0 kg, en 4 mm ≈ 2,6 kg.

## Sources

- [AXT VSF/r](https://www.axt-electronic.org/vsf-r-automatische-huehnerklappe-steuerung-durch-externe-steckdosen-zeitschaltuhr-strom-an-aus/07-006), [gamme AXT](https://www.axt-electronic.org/), [notice VSF](https://www.siepmann.net/download/367296/Art.%207296_Anleitung%20VSF%20DE.pdf), [notice VSB](https://www.siepmann.net/download/361924/Art.%205306_VSBb%20mit%20Batterie.pdf), [notice VSD](https://xn--hhnerstall-9db.de/fileadmin/user_upload/PDFs/Anleitung-VSD-DE.pdf), [notice VSE](https://xn--hhnerstall-9db.de/fileadmin/user_upload/PDFs/Anleitung-VSE-DE.pdf), [AXT VSE](https://www.axt-electronic.org/vse-automatische-huehnerklappe-mit-batterien-und-integrierter-zeitschaltuhr-all-in-one-pfoertner/05-005), [kit Ducatillon 33×50 chez Truffaut](https://www.truffaut.com/portier-a-horloge-trappe-oie-33x50cm.html)
- [Kerbl Duo Smart](https://www.kerbl.com/en/product/automatic-chicken-door-duo-smart-1059643), [zooplus.fr](https://www.zooplus.fr/shop/animaux_ferme_cheval_poule/nourriture_accessoire_poule/enclos_clapier/2220919), [La Poste](https://www.laposte.fr/boutique/kerbl-ensemble-de-porte-automatique-de-poulailler-40x43-cm/p/mp-600028270)
- [JOSTechnik](https://www.jostechnik.de/), [comparatif vergleich.org](https://www.vergleich.org/automatische-huehnerklappe/)
- [ChickenGuard Pro](https://www.chickenguard.com/product/pro/), [Pro Door Kit](https://www.chickenguard.com/product/pro-door-kit/), [forum Home Assistant](https://community.home-assistant.io/t/chicken-coop-with-ha-jvr-automatic-door-opener/896471)
- [Omlet France](https://www.omlet.fr/porte-automatique-intelligente-pour-poulailler/), [console développeur Omlet](https://smart.omlet.com/developers)
- [Run-Chicken](https://www.run-chicken.com/shop), [Giant](https://www.run-chicken.com/product/giant-red)
