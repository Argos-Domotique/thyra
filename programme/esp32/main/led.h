// La LED tricolore du boîtier.
#pragma once

#include "echanges.h"

namespace thyra::carte {

class LedTricolore {
public:
    LedTricolore();
    void montrer(Led couleur);

private:
    Led montree_ = Led::eteinte;
};

}  // namespace thyra::carte
