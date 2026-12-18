#include "led.h"

#include "broches.h"
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "esp_check.h"

namespace thyra::carte {

namespace {

constexpr ledc_timer_bit_t RESOLUTION = LEDC_TIMER_10_BIT;
constexpr uint32_t PLEIN = 1u << RESOLUTION;
// Le vert qu’il faut au rouge pour faire de l’orange : à l’œil, à « essai-porte ».
constexpr uint32_t VERT_DE_L_ORANGE = PLEIN * 30 / 100;
// Les voies 0 et 1, et l’horloge 0, sont au moteur.
constexpr ledc_timer_t HORLOGE = LEDC_TIMER_1;
constexpr ledc_channel_t ROUGE = LEDC_CHANNEL_2;
constexpr ledc_channel_t VERTE = LEDC_CHANNEL_3;

void ouvrir_voie(ledc_channel_t voie, gpio_num_t broche) {
    ledc_channel_config_t c{};
    c.gpio_num = broche;
    c.speed_mode = LEDC_LOW_SPEED_MODE;
    c.channel = voie;
    c.timer_sel = HORLOGE;
    c.duty = 0;
    ESP_ERROR_CHECK(ledc_channel_config(&c));
}

void regler_voie(ledc_channel_t voie, uint32_t part) {
    ESP_ERROR_CHECK(ledc_set_duty(LEDC_LOW_SPEED_MODE, voie, part));
    ESP_ERROR_CHECK(ledc_update_duty(LEDC_LOW_SPEED_MODE, voie));
}

}  // namespace

LedTricolore::LedTricolore() {
    ledc_timer_config_t t{};
    t.speed_mode = LEDC_LOW_SPEED_MODE;
    t.duty_resolution = RESOLUTION;
    t.timer_num = HORLOGE;
    t.freq_hz = 1'000;
    t.clk_cfg = LEDC_AUTO_CLK;
    ESP_ERROR_CHECK(ledc_timer_config(&t));
    ouvrir_voie(ROUGE, broches::LED_ROUGE);
    ouvrir_voie(VERTE, broches::LED_VERTE);
    // Le bleu ne sert à aucune couleur du contrat.
    ESP_ERROR_CHECK(gpio_set_level(broches::LED_BLEUE, 0));
    ESP_ERROR_CHECK(gpio_set_direction(broches::LED_BLEUE, GPIO_MODE_OUTPUT));
}

void LedTricolore::montrer(Led couleur) {
    if (couleur == montree_) return;
    montree_ = couleur;
    const bool rouge = couleur == Led::rouge || couleur == Led::orange;
    regler_voie(ROUGE, rouge ? PLEIN : 0);
    regler_voie(VERTE, couleur == Led::verte ? PLEIN : couleur == Led::orange ? VERT_DE_L_ORANGE : 0);
}

}  // namespace thyra::carte
