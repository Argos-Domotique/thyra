#include "apprentissage.h"

#include <algorithm>
#include <cstdlib>

#include "seuils.h"

namespace thyra {

Apprentissage::Apprentissage(const Entrees& entrees) : origine_(bout_vu(entrees)) {
    codeur_origine_um_ = entrees.codeur_um;
    partir(entrees, Rotation::directe);  // au hasard : rien ne dit encore laquelle ouvre
}

// Deux capteurs qui voient le vantail à la fois se contredisent : on n’en croit aucun.
std::optional<Apprentissage::Bout> Apprentissage::bout_vu(const Entrees& entrees) {
    if (entrees.capteur_ouverte == entrees.capteur_fermee) return std::nullopt;
    return entrees.capteur_ouverte ? Bout::ouverte : Bout::fermee;
}

void Apprentissage::partir(const Entrees& entrees, Rotation rotation) {
    mouvement_ = Mouvement(entrees, rotation, seuils::ALLURE_APPRENTISSAGE_POURCENT);
}

void Apprentissage::rebrousser(const Entrees& entrees) {
    sens_connu_ = true;
    partir(entrees, opposee(mouvement_.rotation()));
}

Apprentissage::Issue Apprentissage::avancer(const Entrees& entrees) {
    const std::optional<Bout> vu = bout_vu(entrees);
    if (vu && vu != origine_) return arriver(entrees, *vu);
    if (vu) codeur_origine_um_ = entrees.codeur_um;  // jusqu’à ce que le vantail quitte le capteur

    if (mouvement_.duree_ms(entrees) > seuils::DUREE_MAX_APPRENTISSAGE_MS) return Issue::capteur_introuvable;
    if (!mouvement_.retenu(entrees)) return Issue::en_cours;
    // Retenu sans avoir quitté son capteur : c’est le bout de la course, on tournait à l’envers.
    if (!vu || sens_connu_) return Issue::obstacle;
    rebrousser(entrees);
    return Issue::en_cours;
}

// Un capteur qu’on ne voyait pas au départ voit le vantail.
Apprentissage::Issue Apprentissage::arriver(const Entrees& entrees, Bout bout) {
    if (origine_) {
        const uint64_t duree_ms = mouvement_.duree_ms(entrees) * seuils::ALLURE_APPRENTISSAGE_POURCENT / 100;
        const bool ouvrait = bout == Bout::ouverte;
        course_.ouverture = ouvrait ? mouvement_.rotation() : opposee(mouvement_.rotation());
        course_.longueur_um = std::abs(entrees.codeur_um - codeur_origine_um_);
        // La plus lente des deux : ouvrir et fermer ne freinent pas forcément autant.
        course_.duree_ms = std::max(course_.duree_ms, static_cast<uint32_t>(duree_ms));
        if (++trajets_ == 2) return Issue::reussi;
    }
    origine_ = bout;
    codeur_origine_um_ = entrees.codeur_um;
    rebrousser(entrees);
    return Issue::en_cours;
}

}  // namespace thyra
