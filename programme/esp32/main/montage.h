// Généré depuis electronique/moteur.py et bilan.py par « python3 programme/generer.py » : ne pas retoucher.
//
// Le codeur est une annonce de vendeur : à mesurer à « essai-porte ».
#pragma once

#include <cstdint>

namespace thyra::montage {

// Le chemin du vantail pour un tour de pignon, et les fronts du codeur pendant ce tour.
inline constexpr int32_t PERIMETRE_PIGNON_UM = 62832;
inline constexpr int32_t FRONTS_CODEUR_PAR_TOUR = 26400;

inline constexpr uint16_t TENSION_MOTEUR_MV = 12000;  // moyenne, à pleine allure
inline constexpr uint16_t TENSION_RESERVE_PLEINE_MV = 15000;

}  // namespace thyra::montage
