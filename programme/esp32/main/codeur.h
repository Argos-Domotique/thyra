// Le codeur à effet Hall du moteur, compté par le PCNT.
#pragma once

#include <cstdint>

#include "driver/pulse_cnt.h"

namespace thyra::carte {

class Codeur {
public:
    Codeur();
    int32_t chemin_um() const;  // depuis la mise sous tension, sommeils compris

    // À retenir en s’endormant, et à rendre au réveil.
    int32_t fronts() const;
    void reprendre(int32_t fronts) { depart_ = fronts - fronts_comptes(); }

private:
    int32_t fronts_comptes() const;

    pcnt_unit_handle_t compteur_ = nullptr;
    int32_t depart_ = 0;
};

}  // namespace thyra::carte
