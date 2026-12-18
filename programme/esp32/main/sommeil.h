// Le sommeil profond de la puce, pendant une coupure, et ce qui l’en sort. Le
// réveil est un redémarrage : seule une Retenue (reprise.h) le traverse.
#pragma once

#include "reprise.h"

namespace thyra::carte {

// La place de ce que la carte retient en dormant.
Retenue& retenue();

// Ce démarrage est un réveil ; et c’est le bouton qui l’a provoqué.
bool au_reveil();
bool reveillee_par_le_bouton();

// Dort jusqu’au retour du 12 V, à un changement du bouton ou à l’alarme.
[[noreturn]] void dormir(bool bouton_enfonce, bool avec_alarme);

}  // namespace thyra::carte
