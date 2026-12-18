// Les contacts de la carte (capteurs du vantail, levier, bouton, micro-interrupteurs)
// et la présence du 12 V.
#pragma once

#include "echanges.h"

namespace thyra::carte {

class Capteurs {
public:
    Capteurs();

    // Écrit ce que lisent ces broches, et rien d’autre.
    void lire(Entrees& entrees) const;
};

}  // namespace thyra::carte
