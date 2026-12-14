#include "i2c.h"

#include "broches.h"
#include "esp_check.h"
#include "esp_log.h"

namespace thyra::carte {

namespace {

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
    // Un composant muet se dit une fois, par son pilote, pas cent fois par seconde.
    esp_log_level_set("i2c.master", ESP_LOG_NONE);
    return i2c;
}

ComposantI2c::ComposantI2c(i2c_master_bus_handle_t i2c, uint16_t adresse) {
    i2c_device_config_t c{};
    c.dev_addr_length = I2C_ADDR_BIT_LEN_7;
    c.device_address = adresse;
    c.scl_speed_hz = VITESSE_HZ;
    ESP_ERROR_CHECK(i2c_master_bus_add_device(i2c, &c, &composant_));
}

bool ComposantI2c::lire(uint8_t registre, uint8_t* octets, size_t nombre) const {
    return i2c_master_transmit_receive(composant_, &registre, 1, octets, nombre, ATTENTE_MS) == ESP_OK;
}

bool ComposantI2c::emettre(const uint8_t* trame, size_t longueur) const {
    return i2c_master_transmit(composant_, trame, longueur, ATTENTE_MS) == ESP_OK;
}

}  // namespace thyra::carte
