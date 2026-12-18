// Le bouton du boîtier : quel geste vient d’être fait ?
#pragma once

#include <cstdint>

#include "echanges.h"

namespace thyra {

enum class Geste : uint8_t { aucun, appui_court, appui_long, appui_de_10_s };

class Bouton {
public:
    // Un bouton déjà enfoncé à la mise sous tension (coincé, peut-être) ne dit
    // rien tant qu’il n’a pas été relâché.
    explicit Bouton(const Entrees& entrees);

    // À appeler sans cesse. Court et long se disent au relâchement, l’appui de
    // 10 s dès qu’il les atteint.
    Geste avancer(const Entrees& entrees);

    // Un geste est commencé, et on ne sait pas encore lequel.
    bool geste_en_cours() const { return lu_ != enfonce_ || (enfonce_ && !geste_rendu_); }

private:
    bool lu_;
    uint64_t lu_depuis_ms_;
    bool enfonce_;  // une fois les rebonds passés
    uint64_t enfonce_depuis_ms_ = 0;
    bool geste_rendu_;  // cet appui n’a plus rien à dire
};

}  // namespace thyra
