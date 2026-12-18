#include "mesures.h"

#include "conversions.h"
#include "esp_log.h"

namespace thyra::carte {

namespace {

constexpr char JOURNAL[] = "mesures";

constexpr uint16_t ADRESSE_INA219 = 0x40;
constexpr uint8_t REGLAGE = 0x00;
constexpr uint8_t SHUNT = 0x01;
constexpr uint8_t BUS = 0x02;
// Son réglage à la mise sous tension : il mesure sans cesse, jusqu’à 3,2 A et
// 32 V. S’il redémarre seul, il n’y a donc rien à refaire.
constexpr uint8_t MESURER[] = {0x39, 0x9F};
constexpr uint8_t S_ETEINDRE[] = {0x39, 0x98};
constexpr uint16_t COURANT_MAX_MA = 3'200;

}  // namespace

Mesures::Mesures(i2c_master_bus_handle_t i2c) : ina219_(i2c, ADRESSE_INA219) {
    ina219_.ecrire(REGLAGE, MESURER);  // la carte l’a éteint avant de dormir ; muet, mesurer() le dira
}

void Mesures::eteindre() {
    if (!ina219_.ecrire(REGLAGE, S_ETEINDRE)) ESP_LOGE(JOURNAL, "l’INA219 ne s’éteint pas");
}

std::optional<uint16_t> Mesures::lire(uint8_t registre) const {
    uint8_t octets[2];
    if (!ina219_.lire(registre, octets, sizeof octets)) return std::nullopt;
    return static_cast<uint16_t>(octets[0] << 8 | octets[1]);
}

void Mesures::mesurer(uint16_t rapport_pourmille) {
    const std::optional<uint16_t> shunt = lire(SHUNT);
    const std::optional<uint16_t> bus = shunt ? lire(BUS) : std::nullopt;
    const bool repond = shunt && bus;
    if (repond != repond_) {
        if (repond) ESP_LOGI(JOURNAL, "l’INA219 répond de nouveau");
        else ESP_LOGE(JOURNAL, "l’INA219 ne répond pas : la porte ne peut pas bouger");
    }
    repond_ = repond;
    courant_ma_ = repond ? courant_moteur_ma(static_cast<int16_t>(*shunt), rapport_pourmille) : COURANT_MAX_MA;
    tension_reserve_mv_ = repond ? tension_mv(*bus) : uint16_t{0};
}

}  // namespace thyra::carte
