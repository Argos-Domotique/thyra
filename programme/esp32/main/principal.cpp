// Le programme de la carte : lit les pilotes, demande aux décisions, obéit.
//
// Aucun Wi-Fi ni Bluetooth : ils ne sont même pas compilés (CMakeLists.txt).

#include <sys/time.h>

#include <algorithm>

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
#include "horloge.h"
#include "i2c.h"
#include "led.h"
#include "mesures.h"
#include "moteur.h"
#include "permanente.h"
#include "port_usb.h"
#include "porte.h"
#include "sommeil.h"

namespace thyra::carte {

namespace {

constexpr char JOURNAL[] = "thyra";
constexpr uint32_t TOUR_MS = 10;
constexpr UBaseType_t PRIORITE = 10;  // rien de ce que fait la carte ne passe avant la porte
constexpr uint32_t SIGNE_DE_VIE_MS = 10'000;
constexpr uint32_t REESSAI_MEMOIRE_MS = 1'000;

// Le codeur et le RS-485 ont leur 3,3 V quand la broche est basse. En sommeil
// profond elle flotte, et son rappel (R6) le garde coupé.
void alimenter_les_peripheriques(bool allumes) {
    ESP_ERROR_CHECK(gpio_set_level(broches::ALIM_PERIPH, allumes ? 0 : 1));
    ESP_ERROR_CHECK(gpio_set_direction(broches::ALIM_PERIPH, GPIO_MODE_OUTPUT));
}

uint64_t depuis_le_demarrage_ms() { return static_cast<uint64_t>(esp_timer_get_time()) / 1000; }

// L’horloge interne de la puce, imprécise, mais qui compte aussi les sommeils.
uint64_t sommeils_compris_ms() {
    timeval t{};
    gettimeofday(&t, nullptr);
    return static_cast<uint64_t>(t.tv_sec) * 1000 + static_cast<uint64_t>(t.tv_usec) / 1000;
}

class Carte {
public:
    // Les entrées d’abord : la porte se construit avec elles.
    Carte() : i2c_(ouvrir_i2c()), horloge_(i2c_), mesures_(i2c_), porte_(entrees(), permanente_.relire()) {
        if (au_reveil()) reprendre();
    }

    void faire_un_tour() {
        Entrees lues = entrees();
        appui_manque_.rejouer(lues);
        const Ordres ordres = porte_.avancer(lues);
        moteur_.tourner(ordres.rotation, ordres.allure_pourcent, mesures_.tension_reserve_mv());
        led_.montrer(ordres.led);
        if (ordres.regler_horloge) horloge_.regler(ordres.heure_utc);
        a_garder_ = a_garder_ || ordres.memoriser;
        garder_la_memoire();
        // Si la carte ne peut pas dormir, la porte est rappelée comme à un réveil.
        if (ordres.dormir) s_endormir(lues, ordres.reveil_utc);
        bus_.servir(porte_);
        port_usb_.servir(porte_);
    }

private:
    Entrees entrees() {
        mesures_.mesurer(moteur_.rapport_pourmille());
        const std::optional<uint32_t> heure_utc = horloge_.heure_utc();
        Entrees e{};
        e.temps_ms = temps_ms();
        e.heure_connue = heure_utc.has_value();
        e.heure_utc = heure_utc.value_or(0);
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

    void s_endormir(const Entrees& lues, std::optional<uint32_t> reveil_utc) {
        if (!horloge_.armer(reveil_utc)) return;
        ESP_LOGI(JOURNAL, "la carte dort, %s", reveil_utc ? "alarme mise" : "sans alarme");
        retenue().retenir(porte_, {temps_ms(), codeur_.fronts(), lues.bouton, a_garder_});
        mesures_.eteindre();
        alimenter_les_peripheriques(false);
        couper_le_moteur();
        dormir(lues.bouton, reveil_utc.has_value());
    }

    void reprendre() {
        Suite suite{};
        if (!retenue().rendre(porte_, suite)) {
            ESP_LOGE(JOURNAL, "réveil : mémoire du sommeil abîmée, la porte repart de sa mémoire permanente");
            return;
        }
        // Jamais en arrière, même si l’horloge interne a dérivé.
        decalage_ms_ = std::max(suite.temps_ms, sommeils_compris_ms()) - depuis_le_demarrage_ms();
        codeur_.reprendre(suite.codeur_fronts);
        a_garder_ = suite.a_garder;
        if (reveillee_par_le_bouton()) {
            const uint64_t depuis_ms = std::max(suite.temps_ms, temps_ms() - DUREE_REVEIL_MS);
            appui_manque_ = AppuiManque(!suite.bouton, depuis_ms);
        }
        ESP_LOGI(JOURNAL, "réveil : la porte reprend");
    }

    uint64_t temps_ms() const { return decalage_ms_ + depuis_le_demarrage_ms(); }

    uint64_t decalage_ms_ = 0;  // ce qui a précédé ce démarrage, si c’est un réveil
    Moteur moteur_;
    LedTricolore led_;
    Codeur codeur_;
    Capteurs capteurs_;
    i2c_master_bus_handle_t i2c_;
    Horloge horloge_;
    Mesures mesures_;
    Permanente permanente_;
    Porte porte_;
    AppuiManque appui_manque_;
    Bus bus_;  // en dernier, avec le port USB : ils n’écoutent qu’une fois la porte là
    PortUsb port_usb_;
    bool a_garder_ = false;
    uint64_t prochain_essai_ms_ = 0;
};

}  // namespace

}  // namespace thyra::carte

extern "C" void app_main() {
    using namespace thyra::carte;

    couper_le_moteur();
    ESP_LOGI(JOURNAL, "démarrage, cause %d", static_cast<int>(esp_reset_reason()));
    alimenter_les_peripheriques(true);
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
