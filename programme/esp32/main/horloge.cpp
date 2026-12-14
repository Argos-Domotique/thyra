#include "horloge.h"

#include <algorithm>
#include <iterator>

#include "esp_log.h"

namespace thyra::carte {

namespace {

constexpr char JOURNAL[] = "horloge";
constexpr uint16_t ADRESSE_DS3231 = 0x68;
constexpr int ESSAIS_AU_DEMARRAGE = 5;

}  // namespace

Horloge::Horloge(i2c_master_bus_handle_t i2c) : ds3231_(i2c, ADRESSE_DS3231) {
    // Au démarrage, aucune heure d’avant ne couvre une lecture manquée.
    for (int k = 0; k < ESSAIS_AU_DEMARRAGE && !heure_utc(); ++k) {}
}

std::optional<uint32_t> Horloge::heure_utc() { return suivie_.suivre(lire()); }

std::optional<uint32_t> Horloge::lire() {
    uint8_t registres[ds3231::ETAT + 1];  // d’une traite : l’heure ne change pas en cours de lecture
    const bool repond = ds3231_.lire(ds3231::HEURE, registres, sizeof registres);
    if (repond != repond_) {
        if (repond) ESP_LOGI(JOURNAL, "le DS3231 répond de nouveau");
        else ESP_LOGE(JOURNAL, "le DS3231 ne répond pas : heure inconnue");
    }
    repond_ = repond;
    if (!repond || ds3231::heure_perdue(registres[ds3231::ETAT])) return std::nullopt;
    uint8_t heure[7];
    std::copy_n(registres + ds3231::HEURE, std::size(heure), heure);
    return ds3231::lire_heure(heure);
}

// L’indicateur d’heure perdue s’efface en dernier : une écriture interrompue
// laisse l’heure inconnue, pas fausse.
void Horloge::regler(uint32_t heure_utc) {
    uint8_t heure[7];
    const uint8_t reglage_et_etat[] = {ds3231::SANS_ALARME, 0};
    if (!ds3231::ecrire_heure(heure_utc, heure)) {
        ESP_LOGE(JOURNAL, "heure refusée : l’horloge ne compte que de 2000 à 2099");
    } else if (!ds3231_.ecrire(ds3231::HEURE, heure) || !ds3231_.ecrire(ds3231::REGLAGE, reglage_et_etat)) {
        ESP_LOGE(JOURNAL, "heure pas écrite : le DS3231 ne répond pas");
    }
}

bool Horloge::armer(std::optional<uint32_t> reveil_utc) {
    // Efface l’alarme sonnée, et rien d’autre : surtout pas l’heure perdue.
    const uint8_t etat = static_cast<uint8_t>(~ds3231::ALARME_SONNEE);
    if (!reveil_utc) {
        // Muette, l’horloge n’a pas d’alarme à ôter : la carte peut dormir.
        const uint8_t sans[] = {ds3231::SANS_ALARME, etat};
        ds3231_.ecrire(ds3231::REGLAGE, sans);
        return true;
    }
    uint8_t alarme[4];
    const uint8_t avec[] = {ds3231::AVEC_ALARME, etat};
    if (!ds3231::ecrire_alarme(*reveil_utc, alarme) || !ds3231_.ecrire(ds3231::ALARME, alarme) ||
        !ds3231_.ecrire(ds3231::REGLAGE, avec)) {
        ESP_LOGE(JOURNAL, "alarme pas mise : la carte ne dort pas");
        return false;
    }
    // Passée pendant qu’on l’écrivait, elle ne sonnerait que le mois prochain.
    const std::optional<uint32_t> maintenant = lire();
    return maintenant && *maintenant < *reveil_utc;
}

}  // namespace thyra::carte
