// Fait-il nuit ? Le crépuscule civil et le lever, calculés chaque jour d’après la
// position et l’heure de la porte, plus les décalages réglés.
#pragma once

#include <cstdint>
#include <optional>

#include "reglages.h"

namespace thyra {

class Soleil {
public:
    // La nuit va du crépuscule au lever du lendemain, décalages compris. Les
    // deux coordonnées doivent être écrites. Le calcul d’un jour est gardé :
    // repartir d’un Soleil neuf quand les réglages changent.
    bool fait_nuit(uint32_t heure_utc, const Reglages& reglages);

    // Quand tombe la prochaine nuit ; un jour plus tard si aucune n’est en vue
    // (soleil de minuit), pour reposer la question.
    static uint32_t prochain_crepuscule(uint32_t heure_utc, const Reglages& reglages);

private:
    struct Nuit {
        double debut_s;
        double fin_s;
    };

    static int64_t jour_du_lieu(uint32_t heure_utc, const Reglages& reglages);
    static Nuit nuit_du(int64_t jour, const Reglages& reglages);

    std::optional<int64_t> jour_;  // celui des nuits ci-dessous
    Nuit precedente_{};
    Nuit prochaine_{};
};

}  // namespace thyra
