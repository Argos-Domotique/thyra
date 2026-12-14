#include "moteur.h"

#include "broches.h"
#include "conversions.h"
#include "driver/ledc.h"
#include "esp_attr.h"
#include "esp_check.h"
#include "esp_rom_gpio.h"
#include "hal/gpio_ll.h"
#include "soc/gpio_sig_map.h"

namespace thyra::carte {

namespace {

constexpr uint32_t FREQUENCE_HZ = 20'000;  // au-dessus de ce qu’on entend
constexpr ledc_timer_bit_t RESOLUTION = LEDC_TIMER_11_BIT;
constexpr uint32_t TOUJOURS = 1u << RESOLUTION;
constexpr ledc_channel_t IN1 = LEDC_CHANNEL_0;
constexpr ledc_channel_t IN2 = LEDC_CHANNEL_1;

void ouvrir_voie(ledc_channel_t voie, gpio_num_t broche) {
    ledc_channel_config_t c{};
    c.gpio_num = broche;
    c.speed_mode = LEDC_LOW_SPEED_MODE;
    c.channel = voie;
    c.timer_sel = LEDC_TIMER_0;
    c.duty = 0;
    ESP_ERROR_CHECK(ledc_channel_config(&c));
}

void regler_voie(ledc_channel_t voie, uint32_t part) {
    ESP_ERROR_CHECK(ledc_set_duty(LEDC_LOW_SPEED_MODE, voie, part));
    ESP_ERROR_CHECK(ledc_update_duty(LEDC_LOW_SPEED_MODE, voie));
}

}  // namespace

// En mémoire vive : une panne peut survenir quand la flash ne se lit pas.
void IRAM_ATTR couper_le_moteur() {
    // IN1 = IN2 = 0 : le DRV8871 lâche le moteur et s’endort.
    gpio_ll_set_level(&GPIO, broches::MOTEUR_IN1, 0);
    gpio_ll_set_level(&GPIO, broches::MOTEUR_IN2, 0);
    // Reprend les broches à la MLI, qui continuerait sans le programme.
    esp_rom_gpio_connect_out_signal(broches::MOTEUR_IN1, SIG_GPIO_OUT_IDX, false, false);
    esp_rom_gpio_connect_out_signal(broches::MOTEUR_IN2, SIG_GPIO_OUT_IDX, false, false);
    esp_rom_gpio_pad_select_gpio(broches::MOTEUR_IN1);
    esp_rom_gpio_pad_select_gpio(broches::MOTEUR_IN2);
    gpio_ll_output_enable(&GPIO, broches::MOTEUR_IN1);
    gpio_ll_output_enable(&GPIO, broches::MOTEUR_IN2);
}

Moteur::Moteur() {
    ledc_timer_config_t t{};
    t.speed_mode = LEDC_LOW_SPEED_MODE;
    t.duty_resolution = RESOLUTION;
    t.timer_num = LEDC_TIMER_0;
    t.freq_hz = FREQUENCE_HZ;
    t.clk_cfg = LEDC_AUTO_CLK;
    ESP_ERROR_CHECK(ledc_timer_config(&t));
    ouvrir_voie(IN1, broches::MOTEUR_IN1);
    ouvrir_voie(IN2, broches::MOTEUR_IN2);
}

void Moteur::tourner(Rotation rotation, uint8_t allure_pourcent, uint16_t tension_reserve_mv) {
    const uint16_t rapport =
        rotation == Rotation::arret ? uint16_t{0} : carte::rapport_pourmille(allure_pourcent, tension_reserve_mv);
    if (rotation == rotation_ && rapport == rapport_) return;
    rotation_ = rotation;
    rapport_ = rapport;
    if (rapport == 0) {
        regler_voie(IN1, 0);
        regler_voie(IN2, 0);
        return;
    }
    // Une entrée reste haute, l’autre hache : entre deux impulsions le moteur est
    // en court-circuit, et sa tension moyenne suit le rapport.
    const uint32_t freinage = TOUJOURS * (PLEIN_POURMILLE - rapport) / PLEIN_POURMILLE;
    const bool directe = rotation == Rotation::directe;
    regler_voie(directe ? IN2 : IN1, freinage);
    regler_voie(directe ? IN1 : IN2, TOUJOURS);
}

}  // namespace thyra::carte

// Toute panne (exception, abort, chien de garde) passe ici avant d’être écrite
// sur la console et de redémarrer la carte (-Wl,--wrap=esp_panic_handler).
extern "C" void __real_esp_panic_handler(void* panne);
extern "C" void IRAM_ATTR __wrap_esp_panic_handler(void* panne) {
    thyra::carte::couper_le_moteur();
    __real_esp_panic_handler(panne);
}
