#include "capteurs.h"

#include "broches.h"
#include "driver/gpio.h"
#include "esp_check.h"

namespace thyra::carte {

namespace {

constexpr uint64_t masque(gpio_num_t broche) { return uint64_t{1} << broche; }

constexpr gpio_num_t ADRESSE[] = {broches::ADRESSE_0, broches::ADRESSE_1, broches::ADRESSE_2, broches::ADRESSE_3};

// Tous les contacts ferment au 0 V.
bool ferme(gpio_num_t broche) { return gpio_get_level(broche) == 0; }

void ouvrir_entrees(uint64_t broches, gpio_pullup_t rappel) {
    gpio_config_t c{};
    c.pin_bit_mask = broches;
    c.mode = GPIO_MODE_INPUT;
    c.pull_up_en = rappel;
    ESP_ERROR_CHECK(gpio_config(&c));
}

}  // namespace

Capteurs::Capteurs() {
    // Le rappel et le filtre de ceux-ci sont sur la carte.
    ouvrir_entrees(masque(broches::CAPTEUR_FERMEE) | masque(broches::CAPTEUR_OUVERTE) |
                       masque(broches::DEBRAYEE) | masque(broches::BOUTON) | masque(broches::PRESENCE_12V),
                   GPIO_PULLUP_DISABLE);
    uint64_t adresse = 0;
    for (const gpio_num_t broche : ADRESSE) adresse |= masque(broche);
    ouvrir_entrees(adresse, GPIO_PULLUP_ENABLE);
}

void Capteurs::lire(Entrees& entrees) const {
    entrees.capteur_fermee = ferme(broches::CAPTEUR_FERMEE);
    entrees.capteur_ouverte = ferme(broches::CAPTEUR_OUVERTE);
    entrees.debrayee = ferme(broches::DEBRAYEE);
    entrees.bouton = ferme(broches::BOUTON);
    // Lu comme un niveau, pas mesuré : c’est ce même niveau qui réveille la puce,
    // et les deux ne peuvent donc pas se contredire.
    entrees.presence_12v = gpio_get_level(broches::PRESENCE_12V) != 0;
    uint8_t valeur = 0;
    for (unsigned k = 0; k < 4; ++k) valeur |= static_cast<uint8_t>(ferme(ADRESSE[k]) << k);
    entrees.adresse = valeur + 1;
}

}  // namespace thyra::carte
