// Les contacts de la carte : capteurs du vantail, levier, bouton, micro-interrupteurs.
#pragma once

#include "echanges.h"

namespace thyra::carte {

class Capteurs {
public:
    Capteurs();

    // Écrit ce que lisent les contacts, et rien d’autre.
    void lire(Entrees& entrees) const;
};

}  // namespace thyra::carte
