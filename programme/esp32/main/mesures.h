// Le courant du moteur et la tension de la réserve, par l’INA219.
#pragma once

#include <cstdint>
#include <optional>

#include "i2c.h"

namespace thyra::carte {

class Mesures {
public:
    explicit Mesures(i2c_master_bus_handle_t i2c);

    // À appeler à chaque tour. « rapport » : celui du moteur pendant la mesure.
    void mesurer(uint16_t rapport_pourmille);

    // Ne mesure plus, jusqu’au prochain démarrage de la carte.
    void eteindre();

    // Sans réponse de l’INA219, le courant est donné au plus fort : un moteur
    // dont la force ne se mesure pas doit passer pour retenu, donc s’arrêter.
    uint16_t courant_ma() const { return courant_ma_; }
    // 0 sans réponse. Prise sur la réserve même, sans diviseur, juste après le
    // shunt : 0,1 V de moins au plus, moteur en marche.
    uint16_t tension_reserve_mv() const { return tension_reserve_mv_; }

private:
    std::optional<uint16_t> lire(uint8_t registre) const;

    ComposantI2c ina219_;
    bool repond_ = true;
    uint16_t courant_ma_ = 0;
    uint16_t tension_reserve_mv_ = 0;
};

}  // namespace thyra::carte
