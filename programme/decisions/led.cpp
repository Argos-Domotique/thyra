#include "led.h"

namespace thyra {

using contrat::Defaut;
using contrat::Etat;

namespace {

// Rien à réparer sur la porte : la LED les distingue des autres alarmes.
constexpr uint16_t EN_ORANGE = bit(Defaut::sur_reserve) | bit(Defaut::contact_perdu) | bit(Defaut::heure_inconnue);
constexpr uint32_t CLIGNOTEMENT_MS = 500;  // allumée, puis autant éteinte

}  // namespace

Led led_montree(Etat etat, uint16_t defauts, uint64_t temps_ms) {
    if ((defauts & ~EN_ORANGE) != 0) return Led::rouge;
    if (defauts != 0) return Led::orange;
    if (etat == Etat::alarme) return Led::rouge;  // arrêtée entre les capteurs
    const bool allumee = etat != Etat::en_mouvement || temps_ms / CLIGNOTEMENT_MS % 2 == 0;
    return allumee ? Led::verte : Led::eteinte;
}

}  // namespace thyra
