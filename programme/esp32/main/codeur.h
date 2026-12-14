// Le codeur à effet Hall du moteur, compté par le PCNT.
#pragma once

#include <cstdint>

#include "driver/pulse_cnt.h"

namespace thyra::carte {

class Codeur {
public:
    Codeur();
    int32_t chemin_um() const;  // depuis la mise sous tension

private:
    pcnt_unit_handle_t compteur_ = nullptr;
};

}  // namespace thyra::carte
