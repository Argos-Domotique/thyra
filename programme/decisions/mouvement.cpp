#include "mouvement.h"

#include "seuils.h"

namespace thyra {

Mouvement::Mouvement(const Entrees& entrees, Rotation rotation, uint8_t allure_pourcent)
    : rotation_(rotation), allure_pourcent_(allure_pourcent), depart_ms_(entrees.temps_ms),
      courant_normal_ms_(entrees.temps_ms), fenetre_ms_(entrees.temps_ms),
      fenetre_codeur_um_(entrees.codeur_um) {}

bool Mouvement::retenu(const Entrees& entrees) {
    const uint64_t t = entrees.temps_ms;
    const bool demarre = duree_ms(entrees) < seuils::DEMARRAGE_MS;
    if (demarre || entrees.courant_ma < seuils::COURANT_OBSTACLE_MA) courant_normal_ms_ = t;
    if (t - courant_normal_ms_ >= seuils::PERSISTANCE_COURANT_MS) return true;

    const uint64_t fenetre_ms = t - fenetre_ms_;
    if (!demarre && fenetre_ms < seuils::FENETRE_VITESSE_MS) return false;
    const int64_t chemin_um = int64_t{entrees.codeur_um} - fenetre_codeur_um_;
    const int64_t avance_um = rotation_ == Rotation::directe ? chemin_um : -chemin_um;
    fenetre_ms_ = t;
    fenetre_codeur_um_ = entrees.codeur_um;
    const int64_t vitesse_min_um_s = int64_t{seuils::VITESSE_OBSTACLE_UM_S} * allure_pourcent_ / 100;
    return !demarre && avance_um * 1000 < vitesse_min_um_s * static_cast<int64_t>(fenetre_ms);
}

}  // namespace thyra
