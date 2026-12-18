#include "bouton.h"

namespace thyra {

namespace {

constexpr uint32_t REBOND_MS = 30;
constexpr uint32_t APPUI_LONG_MS = 2'000;
constexpr uint32_t APPUI_DE_10_S_MS = 10'000;

}  // namespace

Bouton::Bouton(const Entrees& entrees)
    : lu_(entrees.bouton), lu_depuis_ms_(entrees.temps_ms), enfonce_(entrees.bouton),
      geste_rendu_(entrees.bouton) {}

Geste Bouton::avancer(const Entrees& entrees) {
    const uint64_t t = entrees.temps_ms;
    if (entrees.bouton != lu_) {
        lu_ = entrees.bouton;
        lu_depuis_ms_ = t;
    }
    if (lu_ != enfonce_ && t - lu_depuis_ms_ >= REBOND_MS) {
        enfonce_ = lu_;
        if (enfonce_) {
            enfonce_depuis_ms_ = lu_depuis_ms_;
            geste_rendu_ = false;
        } else if (!geste_rendu_) {
            geste_rendu_ = true;
            return lu_depuis_ms_ - enfonce_depuis_ms_ >= APPUI_LONG_MS ? Geste::appui_long : Geste::appui_court;
        }
    }
    if (geste_rendu_ || !enfonce_ || !lu_ || t - enfonce_depuis_ms_ < APPUI_DE_10_S_MS) return Geste::aucun;
    geste_rendu_ = true;
    return Geste::appui_de_10_s;
}

}  // namespace thyra
