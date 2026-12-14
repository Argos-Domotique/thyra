#include "codeur.h"

#include "broches.h"
#include "conversions.h"
#include "esp_check.h"

namespace thyra::carte {

namespace {

// Le compteur a 16 bits ; le pilote ajoute ses tours, à chaque borne atteinte.
constexpr int BORNE = 30'000;
constexpr uint32_t PARASITE_NS = 1'000;  // un front du codeur dure 200 µs au moins

pcnt_channel_handle_t ouvrir_voie(pcnt_unit_handle_t compteur, gpio_num_t front, gpio_num_t niveau) {
    pcnt_chan_config_t c{};
    c.edge_gpio_num = front;
    c.level_gpio_num = niveau;
    pcnt_channel_handle_t voie = nullptr;
    ESP_ERROR_CHECK(pcnt_new_channel(compteur, &c, &voie));
    ESP_ERROR_CHECK(pcnt_channel_set_level_action(voie, PCNT_CHANNEL_LEVEL_ACTION_KEEP,
                                                  PCNT_CHANNEL_LEVEL_ACTION_INVERSE));
    return voie;
}

}  // namespace

Codeur::Codeur() {
    pcnt_unit_config_t c{};
    c.low_limit = -BORNE;
    c.high_limit = BORNE;
    c.flags.accum_count = true;
    ESP_ERROR_CHECK(pcnt_new_unit(&c, &compteur_));
    const pcnt_glitch_filter_config_t filtre{.max_glitch_ns = PARASITE_NS};
    ESP_ERROR_CHECK(pcnt_unit_set_glitch_filter(compteur_, &filtre));

    // Les quatre fronts des deux voies comptent.
    const pcnt_channel_handle_t a = ouvrir_voie(compteur_, broches::CODEUR_A, broches::CODEUR_B);
    ESP_ERROR_CHECK(pcnt_channel_set_edge_action(a, PCNT_CHANNEL_EDGE_ACTION_DECREASE,
                                                 PCNT_CHANNEL_EDGE_ACTION_INCREASE));
    const pcnt_channel_handle_t b = ouvrir_voie(compteur_, broches::CODEUR_B, broches::CODEUR_A);
    ESP_ERROR_CHECK(pcnt_channel_set_edge_action(b, PCNT_CHANNEL_EDGE_ACTION_INCREASE,
                                                 PCNT_CHANNEL_EDGE_ACTION_DECREASE));

    ESP_ERROR_CHECK(pcnt_unit_add_watch_point(compteur_, -BORNE));
    ESP_ERROR_CHECK(pcnt_unit_add_watch_point(compteur_, BORNE));
    ESP_ERROR_CHECK(pcnt_unit_enable(compteur_));
    ESP_ERROR_CHECK(pcnt_unit_clear_count(compteur_));
    ESP_ERROR_CHECK(pcnt_unit_start(compteur_));
}

int32_t Codeur::fronts_comptes() const {
    int fronts = 0;
    ESP_ERROR_CHECK(pcnt_unit_get_count(compteur_, &fronts));
    return fronts;
}

int32_t Codeur::fronts() const { return depart_ + fronts_comptes(); }

int32_t Codeur::chemin_um() const { return carte::chemin_um(fronts()); }

}  // namespace thyra::carte
