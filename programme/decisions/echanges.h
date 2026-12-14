// Ce que la porte échange avec ses pilotes : ce qu’ils lisent, ce qu’ils doivent
// faire, et ce qu’ils gardent pour elle après une coupure.
#pragma once

#include <cstdint>
#include <optional>

#include "contrat.h"
#include "reglages.h"

namespace thyra {

// La place d’un défaut dans un ensemble de défauts, comme au registre « defauts ».
constexpr uint16_t bit(contrat::Defaut defaut) {
    return static_cast<uint16_t>(1u << (static_cast<uint16_t>(defaut) - 1));
}

// Comment tourne le moteur. « directe » fait croître le codeur, « inverse » le
// fait décroître ; laquelle ouvre dépend du côté de rangement.
enum class Rotation : uint8_t { arret, directe, inverse };

constexpr Rotation opposee(Rotation rotation) {
    if (rotation == Rotation::arret) return rotation;
    return rotation == Rotation::directe ? Rotation::inverse : Rotation::directe;
}

struct Entrees {
    uint64_t temps_ms;   // depuis la mise sous tension, sommeil compris ; ne recule jamais, contrairement à l’heure
    uint32_t heure_utc;  // l’horloge de la porte, en secondes depuis 1970
    bool heure_connue;   // faux si l’horloge s’est arrêtée depuis qu’on l’a réglée
    bool presence_12v;   // faux pendant une coupure : la porte vit sur sa réserve
    bool capteur_ouverte;
    bool capteur_fermee;
    bool debrayee;  // le contact du levier
    bool bouton;    // enfoncé
    int32_t codeur_um;  // chemin du vantail d’après le codeur, origine quelconque, la même après un sommeil
    uint16_t courant_ma;
    uint16_t tension_reserve_mv;
    uint8_t adresse;  // les micro-interrupteurs, valeur + 1
};

// Une course normale, d’un capteur à l’autre, telle que la porte l’a apprise.
struct Course {
    Rotation ouverture;  // la rotation qui ouvre
    int32_t longueur_um;
    uint32_t duree_ms;  // à pleine allure
};

// Ce qui survit à une coupure et à une mise à jour du programme.
struct Memoire {
    Reglages reglages;
    std::optional<Course> course;  // absente tant que la porte est à apprendre
    bool controleur_connu = false;  // un contrôleur a déjà parlé à la porte
    bool fermee_seule = false;  // fermée, et c’est la porte qui l’a décidé
};

// Ce que montre la LED en ce moment ; un clignotement passe par « eteinte ».
enum class Led : uint8_t { eteinte, verte, rouge, orange };

struct Ordres {
    Rotation rotation;
    uint8_t allure_pourcent;  // part de la pleine allure
    Led led;
    bool regler_horloge;      // écrire heure_utc dans l’horloge : l’heure est de nouveau connue
    uint32_t heure_utc;
    bool memoriser;  // garder Porte::memoire(), qui a changé

    // Dormir, bus et périphériques coupés, la Porte gardée telle quelle. Ne la
    // rappeler qu’au réveil : le 12 V revient, le bouton change, ou l’heure arrive.
    bool dormir;
    std::optional<uint32_t> reveil_utc;  // absente : aucune heure ne la réveille
};

}  // namespace thyra
