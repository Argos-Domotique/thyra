// Généré depuis programme/seuils.py par « python3 programme/generer.py » : ne pas retoucher.
//
// Seuils PROVISOIRES, tirés d’annonces de vendeurs : à calibrer à « essai-porte ».
#pragma once

#include <cstdint>

namespace thyra::seuils {

inline constexpr uint16_t COURANT_OBSTACLE_MA = 221;
inline constexpr uint32_t PERSISTANCE_COURANT_MS = 200;
inline constexpr int32_t VITESSE_OBSTACLE_UM_S = 5236;
inline constexpr uint32_t FENETRE_VITESSE_MS = 300;
inline constexpr uint32_t DEMARRAGE_MS = 500;
inline constexpr int32_t TOLERANCE_BOUT_DE_COURSE_UM = 5000;
inline constexpr uint8_t ALLURE_APPRENTISSAGE_POURCENT = 50;
inline constexpr uint32_t DUREE_MAX_APPRENTISSAGE_MS = 183919;

// Part de la durée normale d’une course : une règle de la spec, pas un seuil à calibrer.
inline constexpr uint32_t DUREE_MAX_POURCENT = 150;

}  // namespace thyra::seuils
