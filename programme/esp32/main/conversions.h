// Ce que les pilotes tirent de leurs composants : des calculs, sans matériel,
// donc essayés sur l’ordinateur (tests/test_conversions.py).
#pragma once

#include <algorithm>
#include <cstdint>

#include "montage.h"

namespace thyra::carte {

inline constexpr uint16_t PLEIN_POURMILLE = 1000;

constexpr int32_t chemin_um(int32_t fronts) {
    return static_cast<int32_t>(int64_t{fronts} * montage::PERIMETRE_PIGNON_UM / montage::FRONTS_CODEUR_PAR_TOUR);
}

// La part du temps où le moteur est relié à la réserve, pour qu’il reçoive en
// moyenne la même tension, que la réserve soit pleine ou presque vide. Une
// tension pas mesurée (0) est supposée pleine : le moteur n’a jamais trop.
constexpr uint16_t rapport_pourmille(uint8_t allure_pourcent, uint16_t tension_reserve_mv) {
    const uint32_t tension = tension_reserve_mv == 0 ? montage::TENSION_RESERVE_PLEINE_MV : tension_reserve_mv;
    const uint32_t rapport = uint32_t{montage::TENSION_MOTEUR_MV} * allure_pourcent * 10 / tension;
    return static_cast<uint16_t>(std::min<uint32_t>(rapport, PLEIN_POURMILLE));
}

// INA219, registre « shunt » : 10 µV par pas, sur 0,1 Ω. Il voit le courant pris
// à la réserve ; le moteur, lui, le garde aussi pendant le reste du temps.
constexpr uint16_t courant_moteur_ma(int16_t brut, uint16_t rapport_pourmille) {
    const uint32_t dixiemes_ma = static_cast<uint32_t>(std::max<int32_t>(brut, 0));
    const uint32_t rapport = rapport_pourmille == 0 ? PLEIN_POURMILLE : rapport_pourmille;
    return static_cast<uint16_t>(std::min<uint32_t>(dixiemes_ma * PLEIN_POURMILLE / 10 / rapport, UINT16_MAX));
}

// INA219, registre « bus » : 4 mV par pas, à partir du bit 3.
constexpr uint16_t tension_mv(uint16_t brut) { return static_cast<uint16_t>((brut >> 3) * 4); }

}  // namespace thyra::carte
