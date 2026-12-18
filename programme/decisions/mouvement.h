// Le moteur tourne : depuis quand, et est-ce que quelque chose retient le vantail ?
#pragma once

#include <cstdint>

#include "echanges.h"

namespace thyra {

class Mouvement {
public:
    Mouvement() = default;  // à l’arrêt
    Mouvement(const Entrees& entrees, Rotation rotation, uint8_t allure_pourcent);

    Rotation rotation() const { return rotation_; }
    uint8_t allure_pourcent() const { return allure_pourcent_; }
    uint64_t duree_ms(const Entrees& entrees) const { return entrees.temps_ms - depart_ms_; }

    // Le moteur force, ou le vantail n’avance presque plus. À appeler sans cesse.
    bool retenu(const Entrees& entrees);

private:
    Rotation rotation_ = Rotation::arret;
    uint8_t allure_pourcent_ = 0;
    uint64_t depart_ms_ = 0;
    uint64_t courant_normal_ms_ = 0;  // la dernière fois qu’il l’était
    uint64_t fenetre_ms_ = 0;
    int32_t fenetre_codeur_um_ = 0;
};

}  // namespace thyra
