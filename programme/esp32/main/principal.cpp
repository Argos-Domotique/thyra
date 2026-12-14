// Le programme de la carte : lit les pilotes, demande aux décisions, obéit.
//
// Aucun Wi-Fi ni Bluetooth : ils ne sont même pas compilés (CMakeLists.txt).

#include "broches.h"
#include "bus.h"
#include "capteurs.h"
#include "codeur.h"
#include "driver/gpio.h"
#include "esp_check.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "led.h"
#include "mesures.h"
#include "moteur.h"
#include "permanente.h"
#include "porte.h"

namespace thyra::carte {

namespace {

constexpr char JOURNAL[] = "thyra";
constexpr uint32_t TOUR_MS = 10;
constexpr UBaseType_t PRIORITE = 10;  // rien de ce que fait la carte ne passe avant la porte
constexpr uint32_t SIGNE_DE_VIE_MS = 10'000;
constexpr uint32_t REESSAI_MEMOIRE_MS = 1'000;

// Le codeur et le RS-485 ont leur 3,3 V quand la broche est basse.
void alimenter_les_peripheriques() {
    ESP_ERROR_CHECK(gpio_set_level(broches::ALIM_PERIPH, 0));
    ESP_ERROR_CHECK(gpio_set_direction(broches::ALIM_PERIPH, GPIO_MODE_OUTPUT));
}

class Carte {
public:
    // Les entrées d’abord : la porte se construit avec elles.
    Carte() : mesures_(ouvrir_i2c()), porte_(entrees(), permanente_.relire()) {}

    void faire_un_tour() {
        const Ordres ordres = porte_.avancer(entrees());
        moteur_.tourner(ordres.rotation, ordres.allure_pourcent, mesures_.tension_reserve_mv());
        led_.montrer(ordres.led);
        a_garder_ = a_garder_ || ordres.memoriser;
        garder_la_memoire();
        bus_.servir(porte_);
    }

private:
    Entrees entrees() {
        mesures_.mesurer(moteur_.rapport_pourmille());
        Entrees e{};
        e.temps_ms = temps_ms();
        // L’horloge et la détection de coupure n’ont pas encore de pilote (#50) :
        // l’heure est inconnue, et le 12 V supposé présent.
        e.heure_connue = false;
        e.presence_12v = true;
        capteurs_.lire(e);
        e.codeur_um = codeur_.chemin_um();
        e.courant_ma = mesures_.courant_ma();
        e.tension_reserve_mv = mesures_.tension_reserve_mv();
        return e;
    }

    void garder_la_memoire() {
        if (!a_garder_ || temps_ms() < prochain_essai_ms_) return;
        a_garder_ = !permanente_.garder(porte_.memoire());
        prochain_essai_ms_ = a_garder_ ? temps_ms() + REESSAI_MEMOIRE_MS : 0;
    }

    static uint64_t temps_ms() { return static_cast<uint64_t>(esp_timer_get_time()) / 1000; }

    Moteur moteur_;
    LedTricolore led_;
    Codeur codeur_;
    Capteurs capteurs_;
    Mesures mesures_;
    Permanente permanente_;
    Porte porte_;
    Bus bus_;  // en dernier : il n’écoute qu’une fois la porte là
    bool a_garder_ = false;
    uint64_t prochain_essai_ms_ = 0;
};

}  // namespace

}  // namespace thyra::carte

extern "C" void app_main() {
    using namespace thyra::carte;

    couper_le_moteur();
    ESP_LOGI(JOURNAL, "démarrage, cause %d", static_cast<int>(esp_reset_reason()));
    alimenter_les_peripheriques();
    static Carte carte;

    vTaskPrioritySet(nullptr, PRIORITE);
    ESP_ERROR_CHECK(esp_task_wdt_add(nullptr));
    ESP_LOGI(JOURNAL, "la porte tourne");

    TickType_t reveil = xTaskGetTickCount();
    for (uint32_t tour = 1;; ++tour) {
        carte.faire_un_tour();
        ESP_ERROR_CHECK(esp_task_wdt_reset());
        if (tour % (SIGNE_DE_VIE_MS / TOUR_MS) == 0) ESP_LOGI(JOURNAL, "%lu tours", static_cast<unsigned long>(tour));
        xTaskDelayUntil(&reveil, pdMS_TO_TICKS(TOUR_MS));
    }
}
