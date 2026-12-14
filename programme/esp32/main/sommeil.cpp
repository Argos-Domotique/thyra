#include "sommeil.h"

#include "broches.h"
#include "driver/rtc_io.h"
#include "esp_attr.h"
#include "esp_check.h"
#include "esp_sleep.h"
#include "esp_system.h"

namespace thyra::carte {

namespace {

RTC_NOINIT_ATTR Retenue memoire_du_sommeil;

constexpr gpio_num_t broche(Signal signal) {
    switch (signal) {
        case Signal::secteur: return broches::PRESENCE_12V;
        case Signal::bouton: return broches::BOUTON;
        case Signal::alarme: break;
    }
    return broches::RTC_ALARME;
}

uint64_t masque(uint8_t signaux) {
    uint64_t masque = 0;
    for (const Signal s : {Signal::secteur, Signal::bouton, Signal::alarme}) {
        if ((signaux & bit(s)) != 0) masque |= uint64_t{1} << broche(s);
    }
    return masque;
}

}  // namespace

Retenue& retenue() { return memoire_du_sommeil; }

bool au_reveil() { return esp_reset_reason() == ESP_RST_DEEPSLEEP; }

bool reveillee_par_le_bouton() {
    return (esp_sleep_get_ext1_wakeup_status() & masque(bit(Signal::bouton))) != 0;
}

void dormir(bool bouton_enfonce, bool avec_alarme) {
    const Reveils r = reveils(bouton_enfonce, avec_alarme);
    ESP_ERROR_CHECK(esp_sleep_enable_ext0_wakeup(broche(r.seul), r.seul_haut));
    ESP_ERROR_CHECK(esp_sleep_enable_ext1_wakeup_io(
        masque(r.ensemble), r.ensemble_haut ? ESP_EXT1_WAKEUP_ANY_HIGH : ESP_EXT1_WAKEUP_ANY_LOW));
    if (avec_alarme) {
        // L’alarme n’a de rappel que dans la puce, dont cette partie reste alors allumée.
        ESP_ERROR_CHECK(rtc_gpio_pullup_en(broches::RTC_ALARME));
        ESP_ERROR_CHECK(rtc_gpio_pulldown_dis(broches::RTC_ALARME));
        ESP_ERROR_CHECK(esp_sleep_pd_config(ESP_PD_DOMAIN_RTC_PERIPH, ESP_PD_OPTION_ON));
    }
    esp_deep_sleep_start();
}

}  // namespace thyra::carte
