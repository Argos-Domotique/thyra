// La mémoire permanente de la porte, dans sa partition à elle (partitions.csv).
#pragma once

#include "echanges.h"
#include "nvs.h"

namespace thyra::carte {

class Permanente {
public:
    Permanente();

    // Une porte neuve si rien n’a été gardé, ou si rien ne se relit.
    Memoire relire() const;

    // Faux si la mémoire n’a pas pu être gardée ; l’ancienne est alors intacte.
    bool garder(const Memoire& memoire);

private:
    nvs_handle_t nvs_ = 0;
    bool ouverte_ = false;
};

}  // namespace thyra::carte
