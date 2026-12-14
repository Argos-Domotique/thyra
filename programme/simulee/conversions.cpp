// Les calculs des pilotes de la carte, sans leurs composants, pour les tests.

#include "../esp32/main/conversions.h"

extern "C" {

int32_t conversions_chemin_um(int32_t fronts) { return thyra::carte::chemin_um(fronts); }
uint16_t conversions_rapport_pourmille(uint8_t allure_pourcent, uint16_t tension_mv) {
    return thyra::carte::rapport_pourmille(allure_pourcent, tension_mv);
}
uint16_t conversions_courant_moteur_ma(int16_t brut, uint16_t rapport_pourmille) {
    return thyra::carte::courant_moteur_ma(brut, rapport_pourmille);
}
uint16_t conversions_tension_mv(uint16_t brut) { return thyra::carte::tension_mv(brut); }

}
