// Généré depuis api/contrat.yaml par « python3 programme/generer.py » : ne pas retoucher.
#pragma once

#include <cstdint>

namespace thyra::contrat {

inline constexpr uint16_t VERSION_MAJEURE = 1;
inline constexpr uint16_t VERSION_MINEURE = 1;
inline constexpr uint32_t VITESSE_BAUDS = 19200;

enum class Etat : uint16_t {
    ouverte = 0,
    fermee = 1,
    en_mouvement = 2,
    alarme = 3,
};

enum class Defaut : uint16_t {
    aucun = 0,
    bloquee = 1,
    obstacle = 2,
    debrayee = 3,
    sur_reserve = 4,
    contact_perdu = 5,
    a_apprendre = 6,
    heure_inconnue = 7,
};

// Un bit par défaut (code - 1), comme le registre « defauts ».
inline constexpr uint16_t DEFAUTS_VERROUILLES = 0x0003;

// Le code d’une commande est sa bobine.
enum class Commande : uint16_t {
    ouvrir = 0,
    fermer = 1,
    arreter = 2,
    acquitter = 3,
};

enum class PerteContactFermer : uint16_t {
    jamais = 0,
    crepuscule = 1,
    tout_de_suite = 2,
};

enum class EnCoupure : uint16_t {
    fermer_a_la_tombee_de_la_nuit = 0,
    fermer_tout_de_suite = 1,
    rester = 2,
};

// Ce qui se lit seulement (registres d’entrée), dans l’ordre de REGISTRES_LECTURES.
enum class Lecture : uint16_t {
    version_majeure = 0,
    version_mineure = 1,
    etat = 2,
    defauts = 3,
    compteur_evenements = 4,
    dernier_defaut = 5,
    date_dernier_defaut = 6,
    courant = 7,
    tension_reserve = 8,
    adresse = 9,
};

struct Registre {
    uint16_t adresse;
    uint8_t mots;
};

inline constexpr Registre REGISTRES_LECTURES[] = {
    {0, 1},  // version_majeure
    {1, 1},  // version_mineure
    {10, 1},  // etat
    {11, 1},  // defauts
    {20, 1},  // compteur_evenements
    {21, 1},  // dernier_defaut
    {22, 2},  // date_dernier_defaut
    {30, 1},  // courant
    {31, 1},  // tension_reserve
    {40, 1},  // adresse
};

// Les réglages (registres de maintien), dans l’ordre de REGLAGES.
enum class Reglage : uint16_t {
    latitude = 0,
    longitude = 1,
    decalage_crepuscule = 2,
    decalage_lever = 3,
    delai_perte_contact = 4,
    perte_contact_fermer = 5,
    perte_contact_ouvrir_au_lever = 6,
    en_coupure = 7,
    heure = 8,
};

// Les valeurs sont telles que Modbus les porte (latitude en millionièmes de degré).
struct DescriptionReglage {
    Registre registre;
    bool signe;
    int64_t min;
    int64_t max;
    bool facultatif;
    int64_t absente;  // seulement si « facultatif »
    int64_t usine;    // 0 pour l’heure, qui n’en a pas
    uint32_t au_soleil;  // un bit par valeur qui exige des coordonnées
};

inline constexpr DescriptionReglage REGLAGES[] = {
    {{100, 2}, true, INT64_C(-90000000), INT64_C(90000000), true, INT64_C(-2147483648), INT64_C(-2147483648), 0x0},  // latitude
    {{102, 2}, true, INT64_C(-180000000), INT64_C(180000000), true, INT64_C(-2147483648), INT64_C(-2147483648), 0x0},  // longitude
    {{104, 1}, true, INT64_C(-180), INT64_C(180), false, INT64_C(0), INT64_C(30), 0x0},  // decalage_crepuscule
    {{105, 1}, true, INT64_C(-180), INT64_C(180), false, INT64_C(0), INT64_C(0), 0x0},  // decalage_lever
    {{106, 1}, false, INT64_C(1), INT64_C(1440), false, INT64_C(0), INT64_C(10), 0x0},  // delai_perte_contact
    {{107, 1}, false, INT64_C(0), INT64_C(2), false, INT64_C(0), INT64_C(0), 0x2},  // perte_contact_fermer
    {{108, 1}, false, INT64_C(0), INT64_C(1), false, INT64_C(0), INT64_C(0), 0x2},  // perte_contact_ouvrir_au_lever
    {{109, 1}, false, INT64_C(0), INT64_C(2), false, INT64_C(0), INT64_C(0), 0x0},  // en_coupure
    {{110, 2}, false, INT64_C(0), INT64_C(4294967294), false, INT64_C(0), INT64_C(0), 0x0},  // heure
};

inline constexpr unsigned NOMBRE_REGLAGES = 9;

// Un horodatage facultatif sans valeur.
inline constexpr uint32_t HORODATAGE_ABSENT = 0xffffffff;

}  // namespace thyra::contrat
