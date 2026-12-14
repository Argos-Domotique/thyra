// L’apprentissage : un aller-retour lent, d’un capteur à l’autre, qui donne le
// sens, la longueur et la durée normale de la course.
#pragma once

#include <cstdint>
#include <optional>

#include "echanges.h"
#include "mouvement.h"

namespace thyra {

class Apprentissage {
public:
    explicit Apprentissage(const Entrees& entrees);

    enum class Issue : uint8_t { en_cours, reussi, obstacle, capteur_introuvable };

    // À appeler sans cesse ; plus rien à attendre après une autre issue que « en_cours ».
    Issue avancer(const Entrees& entrees);

    const Mouvement& mouvement() const { return mouvement_; }
    const Course& course() const { return course_; }  // complète une fois « reussi »

private:
    enum class Bout : uint8_t { ouverte, fermee };
    static std::optional<Bout> bout_vu(const Entrees& entrees);
    void partir(const Entrees& entrees, Rotation rotation);
    void rebrousser(const Entrees& entrees);
    Issue arriver(const Entrees& entrees, Bout bout);

    Mouvement mouvement_;
    Course course_{};
    uint8_t trajets_ = 0;  // d’un capteur à l’autre

    std::optional<Bout> origine_;  // d’où part le trajet ; inconnue si la porte est partie du milieu
    int32_t codeur_origine_um_ = 0;
    bool sens_connu_ = false;  // faux tant qu’on ne sait pas si l’on tourne vers l’autre capteur
};

}  // namespace thyra
