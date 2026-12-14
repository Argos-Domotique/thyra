#include "mesures.h"

#include "broches.h"
#include "conversions.h"
#include "esp_check.h"
#include "esp_log.h"

namespace thyra::carte {

namespace {

constexpr char JOURNAL[] = "mesures";

constexpr uint16_t ADRESSE_INA219 = 0x40;
// Réglé comme à sa mise sous tension, il mesure sans cesse et jusqu’à 3,2 A :
// rien à y écrire, donc rien à refaire s’il redémarre seul.
constexpr uint8_t SHUNT = 0x01;
constexpr uint8_t BUS = 0x02;
constexpr uint16_t COURANT_MAX_MA = 3'200;

constexpr uint32_t VITESSE_HZ = 400'000;
constexpr int ATTENTE_MS = 3;

}  // namespace

i2c_master_bus_handle_t ouvrir_i2c() {
    i2c_master_bus_config_t c{};
    c.i2c_port = I2C_NUM_0;
    c.sda_io_num = broches::I2C_SDA;
    c.scl_io_num = broches::I2C_SCL;
    c.clk_source = I2C_CLK_SRC_DEFAULT;
    c.glitch_ignore_cnt = 7;
    c.flags.enable_internal_pullup = true;  // en plus de ceux des modules
    i2c_master_bus_handle_t i2c = nullptr;
    ESP_ERROR_CHECK(i2c_new_master_bus(&c, &i2c));
    // Un composant muet se dit une fois (ci-dessous), pas cent fois par seconde.
    esp_log_level_set("i2c.master", ESP_LOG_NONE);
    return i2c;
}

Mesures::Mesures(i2c_master_bus_handle_t i2c) {
    i2c_device_config_t c{};
    c.dev_addr_length = I2C_ADDR_BIT_LEN_7;
    c.device_address = ADRESSE_INA219;
    c.scl_speed_hz = VITESSE_HZ;
    ESP_ERROR_CHECK(i2c_master_bus_add_device(i2c, &c, &ina219_));
}

std::optional<uint16_t> Mesures::lire(uint8_t registre) const {
    uint8_t octets[2];
    if (i2c_master_transmit_receive(ina219_, &registre, 1, octets, sizeof octets, ATTENTE_MS) != ESP_OK) {
        return std::nullopt;
    }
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
