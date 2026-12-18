"""La carte de la porte : **la seule source** du schéma électronique.

Chaque composant, chaque broche et le réseau qui la relie aux autres sont
écrits ici ; ``python electronique/generer.py`` en tire le projet KiCad
(``electronique/thyra.kicad_sch``) et la liste des modules
(``docs-site/static/electronique/modules.json``). Ne retouche pas le ``.kicad_sch`` à
la main : change ce fichier et régénère.

Des modules du commerce sur une carte à pastilles, sans circuit imprimé sur
mesure (docs/specs/conception-porte.md). L’alimentation passe tout entière par
la réserve : le 12 V du bornier charge les supercondensateurs à courant limité
(≈ 0,5 A), et la carte, le moteur compris, tire sur eux. Le pic au 12 V est
donc celui du chargeur, et une coupure ne change rien au circuit : la carte la
voit par le diviseur de détection.

Les consommations sont **annoncées** (fiches des vendeurs, ordres de grandeur),
en mA, à mesurer à la version ``essai-porte``.
"""

from __future__ import annotations

from dataclasses import dataclass

from moteur import kohm, resistance_ilim

# --- Rails -----------------------------------------------------------------
# Où une consommation est tirée (voir bilan.py) :
RAIL_12V = "12 V"            # entrée, avant le chargeur
RAIL_RESERVE = "réserve"     # supercondensateurs, 15 V chargés à 7 V
RAIL_MOTEUR = "moteur"       # moteur, MLI ramenée à 12 V moyens
RAIL_5V = "5 V"              # sortie de l’abaisseur
RAIL_3V3 = "3,3 V"           # régulateur de la DevKitC-1, tiré du 5 V


@dataclass(frozen=True)
class Consommation:
    """Courant annoncé (mA) sur un rail, par mode.

    ``repos`` : 12 V présent, porte immobile ;
    ``mouvement`` : vantail en course ; ``veille`` : sur réserve, la carte
    dort (sommeil profond de l’ESP32-S3) jusqu’à l’alarme de l’horloge.
    """

    rail: str
    repos_mA: float
    mouvement_mA: float
    veille_mA: float
    note: str = ""


@dataclass(frozen=True)
class Broche:
    numero: str
    nom: str
    reseau: str | None  # None : non connectée (croix sur le schéma)
    cote: str = "gauche"  # côté du symbole : gauche ou droite


@dataclass(frozen=True)
class Composant:
    reference: str
    valeur: str
    role: str
    forme: str  # dessin du symbole : module, R, C, CP, D, F, SW, REED, LED_RGB, Q_P
    bloc: str   # bloc du schéma où il est dessiné
    broches: tuple[Broche, ...]
    module: bool = False  # module du commerce (liste des modules)
    consommation: Consommation | None = None
    note: str = ""

    def broche(self, nom: str) -> Broche:
        for b in self.broches:
            if b.nom == nom:
                return b
        raise KeyError(f"{self.reference} n’a pas de broche {nom!r}")


def _broches(*spec: tuple[str, str | None] | tuple[str, str | None, str]) -> tuple[Broche, ...]:
    """Broches numérotées dans l’ordre : (nom, réseau[, côté])."""
    return tuple(Broche(str(i), s[0], s[1], s[2] if len(s) > 2 else "gauche")
                 for i, s in enumerate(spec, start=1))


def _dipole(reference, valeur, role, forme, bloc, a, b, note=""):
    return Composant(reference, valeur, role, forme, bloc,
                     _broches(("1", a, "gauche"), ("2", b, "droite")), note=note)


# --- ESP32-S3 DevKitC-1 ------------------------------------------------------
# Les deux connecteurs de la carte, broche par broche (documentation Espressif,
# ESP32-S3-DevKitC-1 v1.1) : J1 à gauche, J3 à droite, USB en bas.
ESP32_DEVKITC_1: tuple[tuple[str, str], ...] = tuple(
    [(f"J1-{i}", n) for i, n in enumerate(
        ["3V3", "3V3", "RST", "GPIO4", "GPIO5", "GPIO6", "GPIO7", "GPIO15",
         "GPIO16", "GPIO17", "GPIO18", "GPIO8", "GPIO3", "GPIO46", "GPIO9",
         "GPIO10", "GPIO11", "GPIO12", "GPIO13", "GPIO14", "5V", "GND"], start=1)]
    + [(f"J3-{i}", n) for i, n in enumerate(
        ["GND", "GPIO43", "GPIO44", "GPIO1", "GPIO2", "GPIO42", "GPIO41",
         "GPIO40", "GPIO39", "GPIO38", "GPIO37", "GPIO36", "GPIO35", "GPIO0",
         "GPIO45", "GPIO48", "GPIO47", "GPIO21", "GPIO20", "GPIO19", "GND",
         "GND"], start=1)]
)

# Broches qu’on n’affecte pas, et pourquoi.
BROCHES_A_EVITER = {
    "GPIO0": "broche de démarrage (strapping)",
    "GPIO3": "broche de démarrage (strapping)",
    "GPIO45": "broche de démarrage (strapping)",
    "GPIO46": "broche de démarrage (strapping)",
    "GPIO19": "USB natif (D−)",
    "GPIO20": "USB natif (D+)",
    "GPIO35": "PSRAM octale des modules N8R8",
    "GPIO36": "PSRAM octale des modules N8R8",
    "GPIO37": "PSRAM octale des modules N8R8",
    "GPIO38": "LED RGB de la DevKitC-1 v1.1",
    "GPIO48": "LED RGB de la DevKitC-1 v1.0",
    "GPIO43": "UART0 (console et programmation)",
    "GPIO44": "UART0 (console et programmation)",
}

# Affectation des broches : GPIO → (réseau, usage). Les entrées qui réveillent
# la carte endormie (alarme, retour du 12 V, bouton) sont sur GPIO0–21 (RTC),
# les mesures analogiques sur l’ADC1 (l’ADC2 est partagé avec le Wi-Fi, éteint).
AFFECTATION_ESP32: dict[str, tuple[str, str]] = {
    "GPIO1": ("ALIM_PERIPH", "Coupe le 3,3 V du codeur et du RS-485 pendant la veille (actif bas)"),
    "GPIO2": ("PRESENCE_12V", "Détection de coupure du 12 V (ADC1, réveil au retour du courant)"),
    "GPIO4": ("CAPTEUR_FERMEE", "Capteur reed « fermée » (rappel et filtre)"),
    "GPIO5": ("CAPTEUR_OUVERTE", "Capteur reed « ouverte » (rappel et filtre)"),
    "GPIO6": ("DEBRAYEE", "Contact « débrayée » (rappel et filtre)"),
    "GPIO7": ("BOUTON", "Bouton local (rappel et filtre, réveil)"),
    "GPIO8": ("I2C_SDA", "I²C : INA219 (0x40) et DS3231 (0x68)"),
    "GPIO9": ("I2C_SCL", "I²C : horloge du bus"),
    "GPIO10": ("RTC_ALARME", "Alarme du DS3231 (SQW, rappel interne, réveil au crépuscule)"),
    "GPIO11": ("CODEUR_A", "Codeur à effet Hall, voie A (compteur PCNT)"),
    "GPIO12": ("CODEUR_B", "Codeur à effet Hall, voie B"),
    "GPIO13": ("MOTEUR_IN1", "DRV8871 IN1 (MLI)"),
    "GPIO14": ("MOTEUR_IN2", "DRV8871 IN2 (MLI)"),
    "GPIO15": ("LED_ROUGE", "LED tricolore, rouge"),
    "GPIO16": ("LED_VERTE", "LED tricolore, verte"),
    "GPIO21": ("LED_BLEUE", "LED tricolore, bleue"),
    "GPIO17": ("RS485_TX", "UART1 TX vers le TXD du RS-485"),
    "GPIO18": ("RS485_RX", "UART1 RX depuis le RXD du RS-485"),
    "GPIO39": ("ADRESSE_0", "Micro-interrupteur d’adresse 1 (rappel interne)"),
    "GPIO40": ("ADRESSE_1", "Micro-interrupteur d’adresse 2 (rappel interne)"),
    "GPIO41": ("ADRESSE_2", "Micro-interrupteur d’adresse 3 (rappel interne)"),
    "GPIO42": ("ADRESSE_3", "Micro-interrupteur d’adresse 4 (rappel interne)"),
}

_RESEAU_FIXE = {"3V3": "+3V3", "5V": "+5V", "GND": "GND"}


def _esp32() -> Composant:
    broches = []
    for numero, nom in ESP32_DEVKITC_1:
        reseau = _RESEAU_FIXE.get(nom) or AFFECTATION_ESP32.get(nom, (None,))[0]
        cote = "gauche" if numero.startswith("J1") else "droite"
        broches.append(Broche(numero, nom, reseau, cote))
    return Composant(
        "U1", "ESP32-S3 DevKitC-1", "Microcontrôleur : logique de la porte, Modbus",
        "module", "ESP32-S3", tuple(broches), module=True,
        consommation=Consommation(RAIL_5V, 120, 120, 0.25,
                                  "valeur majorée : compte le Wi-Fi allumé, alors qu’il reste éteint ; sommeil profond en veille, "
                                  "LED d’alimentation de la carte retirée"),
        note="retirer la LED d’alimentation, qui tirerait plus que toute la carte endormie")


R_ILIM_KOHM = resistance_ilim()

# --- Composants --------------------------------------------------------------
COMPOSANTS: tuple[Composant, ...] = (
    # Alimentation
    Composant("J1", "Bornier 4 conducteurs", "Bornier : 12 V, 0 V et bus RS-485 (A, B)", "module",
              "Alimentation",
              _broches(("12V", "+12V_BORNIER", "droite"), ("0V", "0V_BORNIER", "droite"),
                       ("A", "RS485_A", "droite"), ("B", "RS485_B", "droite"))),
    _dipole("F1", "Fusible réarmable 1,85 A", "Protège le câble et la carte", "F", "Alimentation",
            "+12V_BORNIER", "+12V_FUSIBLE"),
    _dipole("D1", "Diode Schottky 3 A", "Protège d’une inversion du 12 V", "D", "Alimentation",
            "+12V_FUSIBLE", "+12V"),
    Composant("J2", "Bornier du chargeur", "Bornier : les quatre fils du chargeur U7", "module", "Alimentation",
              _broches(("IN+", "+12V", "droite"), ("IN−", "0V_BORNIER", "droite"),
                       ("OUT+", "V_CHARGE", "droite"), ("OUT−", "GND", "droite"))),
    Composant("U7", "Chargeur ZK-4KX", "Chargeur des supercondensateurs : abaisseur-élévateur à "
              "courant et tension constants, réglé à 15,7 V (15 V à la réserve, après D3), recharge limitée à 0,5 A", "module",
              "Alimentation",
              _broches(("IN+", "+12V"), ("IN−", "0V_BORNIER"), ("OUT+", "V_CHARGE", "droite"),
                       ("OUT−", "GND", "droite")),
              module=True,
              consommation=Consommation(RAIL_12V, 20, 20, 0,
                                        "à vide, estimation (le vendeur ne la donne pas) ; "
                                        "rendement ≈ 88 % ; sans 12 V il ne tire rien"),
              note="ne jamais relier IN− à OUT− ailleurs que dans lui : sa limite de courant ne "
                   "marcherait plus"),
    _dipole("D3", "1N4007", "Empêche la réserve de se vider dans le chargeur", "D", "Alimentation",
            "V_CHARGE", "V_RESERVE"),
    Composant("J3", "Bornier de la réserve", "Bornier : fils de la carte de la réserve", "module",
              "Alimentation", _broches(("+", "V_RESERVE", "droite"), ("−", "GND", "droite"))),
    Composant("J8", "Bornier du banc", "Bornier sur la carte de la réserve : vers J3", "module",
              "Réserve", _broches(("+", "V_RESERVE"), ("−", "GND"))),
    Composant("U8", "Banc de supercondensateurs 6 × 100 F", "Réserve : 6 × 100 F (2,8 V) en série, "
              "chargés à 15 V, équilibrés à 2,5 V un par un puis tenus par R18 à R23", "module", "Réserve",
              _broches(("+", "V_RESERVE"), *((f"N{k}", f"RESERVE_{k}") for k in range(5, 0, -1)),
                       ("−", "GND")), module=True,
              consommation=Consommation(RAIL_RESERVE, 0.1, 0.1, 0.1,
                                        "fuite des cellules et des résistances d’équilibrage"),
              note="aucune cellule au-dessus de 2,7 V à pleine charge : la mesurer, rééquilibrer sinon"),
    *(_dipole(f"R{24 - k}", "100k", f"Équilibrage de la cellule entre {haut} et {bas}", "R", "Réserve",
              haut, bas)
      for k, haut, bas in ((k, "V_RESERVE" if k == 6 else f"RESERVE_{k}",
                            "GND" if k == 1 else f"RESERVE_{k - 1}") for k in range(6, 0, -1))),
    Composant("U6", "Abaisseur D36V6F5", "Abaisseur 12 → 5 V à faible courant de repos : "
              "alimente la DevKitC-1 (sa broche 5V)", "module", "Alimentation",
              _broches(("SHDN", None), ("VIN", "V_RESERVE"), ("GND", "GND"), ("VOUT", "+5V", "droite")),
              module=True,
              consommation=Consommation(RAIL_RESERVE, 0.1, 0.1, 0.1,
                                        "courant de repos ; rendement ≈ 85 %")),
    # Détection de coupure du 12 V : diviseur filtré, 12 V → ≈ 2,8 V : au-dessus
    # des 2,48 V (0,75 × 3,3 V) que l’ESP32-S3 demande pour se réveiller à coup sûr.
    _dipole("R1", "33k", "Détection de coupure du 12 V : diviseur, haut", "R", "Alimentation",
            "+12V", "PRESENCE_12V"),
    _dipole("R2", "10k", "Détection de coupure du 12 V : diviseur, bas", "R", "Alimentation",
            "PRESENCE_12V", "GND"),
    _dipole("C1", "100n", "Détection de coupure du 12 V : filtre", "C", "Alimentation",
            "PRESENCE_12V", "GND"),

    # ESP32-S3
    _esp32(),

    # Moteur
    Composant("U3", "INA219", "Mesure du courant du moteur (shunt 0,1 Ω) et de la tension de la "
              "réserve", "module", "Moteur",
              _broches(("VCC", "+3V3"), ("GND", "GND"), ("SCL", "I2C_SCL"), ("SDA", "I2C_SDA"),
                       ("VIN−", "V_MOTEUR", "droite"), ("VIN+", "V_RESERVE", "droite")),
              module=True,
              consommation=Consommation(RAIL_3V3, 1, 1, 0.015, "mis hors tension (power-down) en veille")),
    Composant("U2", "DRV8871", "Pilote du moteur, courant limité par R3", "module", "Moteur",
              _broches(("IN1", "MOTEUR_IN1"), ("IN2", "MOTEUR_IN2"), ("ILIM", "DRV_ILIM"),
                       ("GND", "GND"), ("VM", "V_MOTEUR", "droite"), ("OUT1", "MOTEUR_OUT1", "droite"),
                       ("OUT2", "MOTEUR_OUT2", "droite")),
              module=True,
              consommation=Consommation(RAIL_RESERVE, 0.01, 5, 0.01, "sommeil quand IN1 = IN2 = 0"),
              note="retirer la résistance de limite soudée sur le module et souder R3 à sa place"),
    _dipole("R3", kohm(R_ILIM_KOHM), "Limite de courant du DRV8871 : plafond de force ≈ 50 N au calage "
            "(à calibrer à l’essai)", "R", "Moteur", "DRV_ILIM", "GND"),
    _dipole("C2", "100µ 25V", "Réserve locale du pilote du moteur", "CP", "Moteur", "V_MOTEUR", "GND"),
    Composant("M1", "JGY-370 12 V 10 tr/min", "Motoréducteur à vis sans fin et son codeur à effet "
              "Hall", "module", "Moteur",
              _broches(("M+", "MOTEUR_OUT1"), ("M−", "MOTEUR_OUT2"), ("VCC", "+3V3_PERIPH", "droite"),
                       ("GND", "GND", "droite"), ("A", "CODEUR_A", "droite"), ("B", "CODEUR_B", "droite")),
              module=True,
              consommation=Consommation(RAIL_MOTEUR, 0, 150, 0,
                                        "en course ; calage ≈ 1 A, borné par R3")),
    Composant("J4", "Bornier du codeur", "Bornier : codeur du moteur (les deux fils du moteur vont au "
              "bornier de U2)", "module", "Moteur",
              _broches(("VCC", "+3V3_PERIPH"), ("GND", "GND"), ("A", "CODEUR_A"), ("B", "CODEUR_B"))),
    _dipole("R4", "10k", "Codeur, voie A : rappel", "R", "Moteur", "+3V3_PERIPH", "CODEUR_A"),
    _dipole("R5", "10k", "Codeur, voie B : rappel", "R", "Moteur", "+3V3_PERIPH", "CODEUR_B"),
    Composant("Q1", "IRLML6402", "Coupe le 3,3 V des périphériques (codeur, RS-485) en veille",
              "Q_P", "Moteur",
              _broches(("G", "ALIM_PERIPH"), ("S", "+3V3", "droite"), ("D", "+3V3_PERIPH", "droite"))),
    _dipole("R6", "100k", "Garde Q1 bloqué tant que GPIO1 flotte", "R", "Moteur", "+3V3", "ALIM_PERIPH"),

    # Bus et horloge
    Composant("U4", "RS-485 3,3 V", "Émetteur-récepteur RS-485 en 3,3 V, sens automatique : Modbus RTU",
              "module", "Bus et horloge",
              _broches(("VCC", "+3V3_PERIPH"), ("TXD", "RS485_TX"), ("RXD", "RS485_RX"), ("GND", "GND"),
                       ("A", "RS485_A", "droite"), ("B", "RS485_B", "droite")),
              module=True,
              consommation=Consommation(RAIL_3V3, 0.5, 0.5, 0, "récepteur à l’écoute ; rail coupé en veille"),
              note="TXD va au TX de la carte et RXD à son RX, sans croiser ; 120 Ω entre A et B sur la dernière porte du bus seulement"),
    Composant("U5", "DS3231", "Horloge DS3231 sur pile CR1220 : heure et alarme du crépuscule",
              "module", "Bus et horloge",
              _broches(("VIN", "+3V3"), ("GND", "GND"), ("SCL", "I2C_SCL"), ("SDA", "I2C_SDA"),
                       ("BAT", None, "droite"), ("32K", None, "droite"), ("SQW", "RTC_ALARME", "droite"),
                       ("RST", None, "droite")),
              module=True,
              consommation=Consommation(RAIL_3V3, 0.12, 0.12, 0.11, ""),
              note="poser la pile CR1220 avant de fermer le boîtier"),

    # Commandes et capteurs : rappel 100 kΩ côté câble, filtre 10 kΩ / 100 nF
    # côté broche (τ ≈ 1 ms), contact au 0 V.
    Composant("J5", "Bornier des capteurs", "Bornier : les quatre fils de la rallonge des capteurs",
              "module", "Commandes et capteurs",
              _broches(("FERMÉE", "REED_FERMEE", "droite"), ("0V", "GND", "droite"),
                       ("OUVERTE", "REED_OUVERTE", "droite"), ("0V", "GND", "droite"))),
    Composant("J6", "Bornier des commandes", "Bornier : contact « débrayée » et bouton local",
              "module", "Commandes et capteurs",
              _broches(("DÉBRAYÉE", "CONTACT_DEBRAYAGE", "droite"), ("0V", "GND", "droite"),
                       ("BOUTON", "BOUTON_CONTACT", "droite"), ("0V", "GND", "droite"))),
    Composant("J7", "Bornier de la LED", "Bornier : les quatre fils de la LED tricolore",
              "module", "Commandes et capteurs",
              _broches(("R", "LED_ROUGE_A", "droite"), ("G", "LED_VERTE_A", "droite"),
                       ("B", "LED_BLEUE_A", "droite"), ("K", "GND", "droite"))),
    _dipole("S1", "Capteur reed « fermée »", "Capteur reed « fermée » : sous le U, face à l’aimant "
            "du vantail fermé", "REED", "Commandes et capteurs", "REED_FERMEE", "GND"),
    _dipole("R7", "100k", "Capteur « fermée » : rappel", "R", "Commandes et capteurs", "+3V3", "REED_FERMEE"),
    _dipole("R8", "10k", "Capteur « fermée » : filtre", "R", "Commandes et capteurs", "REED_FERMEE",
            "CAPTEUR_FERMEE"),
    _dipole("C3", "100n", "Capteur « fermée » : filtre", "C", "Commandes et capteurs", "CAPTEUR_FERMEE", "GND"),
    _dipole("S2", "Capteur reed « ouverte »", "Capteur reed « ouverte » : sous le U, face à l’aimant "
            "du vantail rangé", "REED", "Commandes et capteurs", "REED_OUVERTE", "GND"),
    _dipole("R9", "100k", "Capteur « ouverte » : rappel", "R", "Commandes et capteurs", "+3V3", "REED_OUVERTE"),
    _dipole("R10", "10k", "Capteur « ouverte » : filtre", "R", "Commandes et capteurs", "REED_OUVERTE",
            "CAPTEUR_OUVERTE"),
    _dipole("C4", "100n", "Capteur « ouverte » : filtre", "C", "Commandes et capteurs", "CAPTEUR_OUVERTE", "GND"),
    _dipole("S3", "Contact « débrayée »", "Contact « débrayée » : fermé quand le levier sort le pignon",
            "SW", "Commandes et capteurs", "CONTACT_DEBRAYAGE", "GND"),
    _dipole("R11", "100k", "Contact « débrayée » : rappel", "R", "Commandes et capteurs", "+3V3",
            "CONTACT_DEBRAYAGE"),
    _dipole("R12", "10k", "Contact « débrayée » : filtre", "R", "Commandes et capteurs", "CONTACT_DEBRAYAGE",
            "DEBRAYEE"),
    _dipole("C5", "100n", "Contact « débrayée » : filtre", "C", "Commandes et capteurs", "DEBRAYEE", "GND"),
    _dipole("S4", "Bouton local", "Bouton local étanche : court, ouvre, ferme ou arrête ; long, acquitte",
            "SW", "Commandes et capteurs", "BOUTON_CONTACT", "GND"),
    _dipole("R13", "100k", "Bouton : rappel", "R", "Commandes et capteurs", "+3V3", "BOUTON_CONTACT"),
    _dipole("R14", "10k", "Bouton : filtre", "R", "Commandes et capteurs", "BOUTON_CONTACT", "BOUTON"),
    _dipole("C6", "100n", "Bouton : filtre", "C", "Commandes et capteurs", "BOUTON", "GND"),
    Composant("D2", "LED tricolore", "LED tricolore à cathode commune : vert au repos, rouge en alarme, "
              "orange sur réserve", "LED_RGB", "Commandes et capteurs",
              _broches(("R", "LED_ROUGE_A"), ("G", "LED_VERTE_A"), ("B", "LED_BLEUE_A"),
                       ("K", "GND", "droite"))),
    _dipole("R15", "330", "LED rouge : courant", "R", "Commandes et capteurs", "LED_ROUGE", "LED_ROUGE_A"),
    _dipole("R16", "330", "LED verte : courant", "R", "Commandes et capteurs", "LED_VERTE", "LED_VERTE_A"),
    _dipole("R17", "330", "LED bleue : courant", "R", "Commandes et capteurs", "LED_BLEUE", "LED_BLEUE_A"),
    Composant("S5", "Micro-interrupteurs d’adresse ×4", "Micro-interrupteurs d’adresse Modbus : "
              "adresse = valeur binaire + 1 (1 à 16)", "module", "Commandes et capteurs",
              _broches(("1", "ADRESSE_0"), ("2", "ADRESSE_1"), ("3", "ADRESSE_2"), ("4", "ADRESSE_3"),
                       ("C1", "GND", "droite"), ("C2", "GND", "droite"), ("C3", "GND", "droite"),
                       ("C4", "GND", "droite"))),
)

# Ce que tirent les rappels quand un contact est fermé (porte fermée : le reed
# « fermée ») : 3,3 V / 100 kΩ.
CONSOMMATION_RAPPELS = Consommation(RAIL_3V3, 0.035, 0.035, 0.035,
                                    "rappels de 100 kΩ, un contact fermé")

# Le codeur est dessiné avec le moteur (M1), mais tire sur le 3,3 V coupé.
_CODEUR = Consommation(RAIL_3V3, 10, 10, 0, "codeur à effet Hall ; rail coupé en veille")

MODULES: tuple[Composant, ...] = tuple(c for c in COMPOSANTS if c.module)

# Ce que la carte tire, poste par poste : les modules, le codeur et les rappels.
POSTES: tuple[tuple[str, Consommation], ...] = tuple(
    [(m.reference, m.consommation) for m in MODULES if m.consommation]
    + [("M1 (codeur)", _CODEUR), ("Rappels", CONSOMMATION_RAPPELS)]
)

BORNIER = (
    {"borne": 1, "signal": "12 V", "role": "Alimentation 12 V continu, depuis le coffret"},
    {"borne": 2, "signal": "0 V", "role": "Retour d’alimentation et référence du bus, relié au 0 V de la carte par le chargeur seulement"},
    {"borne": 3, "signal": "A", "role": "Bus RS-485, ligne A (non inversée)"},
    {"borne": 4, "signal": "B", "role": "Bus RS-485, ligne B (inversée)"},
)


def composant(reference: str) -> Composant:
    for c in COMPOSANTS:
        if c.reference == reference:
            return c
    raise KeyError(reference)


def reseaux() -> dict[str, list[tuple[str, str]]]:
    """Chaque réseau et ses broches (référence, numéro), triés."""
    resultat: dict[str, list[tuple[str, str]]] = {}
    for c in COMPOSANTS:
        for b in c.broches:
            if b.reseau is not None:
                resultat.setdefault(b.reseau, []).append((c.reference, b.numero))
    return dict(sorted(resultat.items()))
