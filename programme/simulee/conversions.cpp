// Les calculs des pilotes de la carte, sans leurs composants, pour les tests.

#include <algorithm>
#include <cstring>

#include "../esp32/main/conversions.h"
#include "../esp32/main/ds3231.h"
#include "../esp32/main/reprise.h"

namespace {

using thyra::carte::Retenue;

bool relue(const Retenue& retenue) {
    const thyra::Entrees entrees{};
    thyra::Porte porte(entrees, {});
    thyra::carte::Suite suite{};
    return retenue.rendre(porte, suite) && suite.temps_ms == 42 && suite.codeur_fronts == -7 && suite.bouton;
}

}  // namespace

extern "C" {

int32_t conversions_chemin_um(int32_t fronts) { return thyra::carte::chemin_um(fronts); }
uint16_t conversions_rapport_pourmille(uint8_t allure_pourcent, uint16_t tension_mv) {
    return thyra::carte::rapport_pourmille(allure_pourcent, tension_mv);
}
uint16_t conversions_courant_moteur_ma(int16_t brut, uint16_t rapport_pourmille) {
    return thyra::carte::courant_moteur_ma(brut, rapport_pourmille);
}
uint16_t conversions_tension_mv(uint16_t brut) { return thyra::carte::tension_mv(brut); }

// Horloge : faux si elle ne sait pas écrire cette heure, ou si ces registres n’en sont pas une.
bool conversions_ds3231_ecrire(uint32_t heure_utc, uint8_t* registres) {
    uint8_t r[7]{};
    if (!thyra::carte::ds3231::ecrire_heure(heure_utc, r)) return false;
    std::copy_n(r, sizeof r, registres);
    return true;
}
bool conversions_ds3231_lire(const uint8_t* registres, uint32_t* heure_utc) {
    uint8_t r[7];
    std::copy_n(registres, sizeof r, r);
    const std::optional<uint32_t> heure = thyra::carte::ds3231::lire_heure(r);
    if (heure) *heure_utc = *heure;
    return heure.has_value();
}
bool conversions_ds3231_alarme(uint32_t heure_utc, uint8_t* registres) {
    uint8_t r[4]{};
    if (!thyra::carte::ds3231::ecrire_alarme(heure_utc, r)) return false;
    std::copy_n(r, sizeof r, registres);
    return true;
}
bool conversions_ds3231_heure_perdue(uint8_t etat) { return thyra::carte::ds3231::heure_perdue(etat); }
// Suit ces lectures (0 : manquée) et rend l’heure après la dernière ; 0 si elle est inconnue.
uint32_t conversions_heure_suivie(const uint32_t* lues, size_t nombre) {
    thyra::carte::ds3231::HeureSuivie suivie;
    std::optional<uint32_t> heure;
    for (size_t k = 0; k < nombre; ++k) heure = suivie.suivre(lues[k] ? std::optional(lues[k]) : std::nullopt);
    return heure.value_or(0);
}

// Dans l’ordre : seul, seul_haut, ensemble, ensemble_haut.
void conversions_reveils(bool bouton_enfonce, bool avec_alarme, uint8_t* r) {
    const thyra::carte::Reveils v = thyra::carte::reveils(bouton_enfonce, avec_alarme);
    r[0] = static_cast<uint8_t>(v.seul);
    r[1] = v.seul_haut;
    r[2] = v.ensemble;
    r[3] = v.ensemble_haut;
}

size_t conversions_retenue_taille() { return sizeof(Retenue); }
// Retient une porte, abîme cet octet (aucun si négatif), et dit si elle se relit.
bool conversions_retenue_relue(int32_t octet_abime) {
    const thyra::Entrees entrees{};
    Retenue retenue;
    retenue.retenir(thyra::Porte(entrees, {}), {42, -7, true, false});
    if (octet_abime >= 0) reinterpret_cast<uint8_t*>(&retenue)[octet_abime] ^= 0x10;
    return relue(retenue);
}
bool conversions_retenue_vierge_relue(uint8_t octet) {
    Retenue retenue;
    std::memset(static_cast<void*>(&retenue), octet, sizeof retenue);
    return relue(retenue);
}

}
