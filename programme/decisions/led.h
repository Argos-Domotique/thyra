// La LED du boîtier, d’après l’état principal et les défauts actifs.
#pragma once

#include <cstdint>

#include "contrat.h"
#include "echanges.h"

namespace thyra {

Led led_montree(contrat::Etat etat, uint16_t defauts, uint64_t temps_ms);

}  // namespace thyra
