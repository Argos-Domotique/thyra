// Le bus I²C de la carte, que l’INA219 et l’horloge se partagent.
#pragma once

#include <cstddef>
#include <cstdint>

#include "driver/i2c_master.h"

namespace thyra::carte {

i2c_master_bus_handle_t ouvrir_i2c();

// Un composant du bus et ses registres. Un composant muet rend faux, sans rien dire.
class ComposantI2c {
public:
    ComposantI2c(i2c_master_bus_handle_t i2c, uint16_t adresse);

    bool lire(uint8_t registre, uint8_t* octets, size_t nombre) const;

    // Écrit ces octets dans ce registre et les suivants.
    template <size_t N>
    bool ecrire(uint8_t registre, const uint8_t (&octets)[N]) const {
        uint8_t trame[1 + N] = {registre};
        for (size_t k = 0; k < N; ++k) trame[1 + k] = octets[k];
        return emettre(trame, sizeof trame);
    }

private:
    bool emettre(const uint8_t* trame, size_t longueur) const;

    i2c_master_dev_handle_t composant_ = nullptr;
};

}  // namespace thyra::carte
