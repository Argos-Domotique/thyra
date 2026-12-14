// Le courant du moteur et la tension de la réserve, par l’INA219.
#pragma once

#include <cstdint>
#include <optional>

#include "driver/i2c_master.h"

namespace thyra::carte {

// Le bus I²C de la carte.
i2c_master_bus_handle_t ouvrir_i2c();

class Mesures {
public:
    explicit Mesures(i2c_master_bus_handle_t i2c);

    // À appeler à chaque tour. « rapport » : celui du moteur pendant la mesure.
    void mesurer(uint16_t rapport_pourmille);

    // Sans réponse de l’INA219, le courant est donné au plus fort : un moteur
    // dont la force ne se mesure pas doit passer pour retenu, donc s’arrêter.
    uint16_t courant_ma() const { return courant_ma_; }
    uint16_t tension_reserve_mv() const { return tension_reserve_mv_; }  // 0 sans réponse

private:
    std::optional<uint16_t> lire(uint8_t registre) const;

    i2c_master_dev_handle_t ina219_ = nullptr;
    bool repond_ = true;
    uint16_t courant_ma_ = 0;
    uint16_t tension_reserve_mv_ = 0;
};

}  // namespace thyra::carte
