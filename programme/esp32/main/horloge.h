// L’horloge de la porte, le DS3231 : l’heure, qu’une pile garde, et l’alarme
// qui réveille la carte.
#pragma once

#include <cstdint>
#include <optional>

#include "ds3231.h"
#include "i2c.h"

namespace thyra::carte {

class Horloge {
public:
    explicit Horloge(i2c_master_bus_handle_t i2c);

    // À appeler à chaque tour. Vide si l’heure est inconnue : l’horloge s’est
    // arrêtée depuis qu’on l’a réglée, ou ne répond plus depuis une seconde.
    std::optional<uint32_t> heure_utc();

    void regler(uint32_t heure_utc);

    // Met l’alarme à cette heure, ou l’ôte. Faux si elle ne sonnera pas : l’heure
    // est déjà là, ou l’horloge ne répond pas.
    bool armer(std::optional<uint32_t> reveil_utc);

private:
    std::optional<uint32_t> lire();

    ComposantI2c ds3231_;
    ds3231::HeureSuivie suivie_;
    bool repond_ = true;
};

}  // namespace thyra::carte
