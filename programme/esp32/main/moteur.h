// Le moteur, par son pilote DRV8871.
#pragma once

#include <cstdint>

#include "echanges.h"

namespace thyra::carte {

// Coupe le moteur sans passer par aucun pilote : au démarrage, avant tout le
// reste, et en pleine panne du programme.
void couper_le_moteur();

class Moteur {
public:
    Moteur();

    void tourner(Rotation rotation, uint8_t allure_pourcent, uint16_t tension_reserve_mv);

    // La part du temps où il est relié à la réserve ; 0 à l’arrêt.
    uint16_t rapport_pourmille() const { return rapport_; }

private:
    Rotation rotation_ = Rotation::arret;
    uint16_t rapport_ = 0;
};

}  // namespace thyra::carte
