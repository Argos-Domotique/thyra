// Les réglages du contrat et leurs refus, les mêmes quel que soit le chemin
// (Modbus, USB).
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>

#include "contrat.h"

namespace thyra {

struct Ecriture {
    contrat::Reglage reglage;
    int64_t valeur;  // telle que Modbus la porte
};

class Reglages {
public:
    Reglages();  // les valeurs d’usine

    int64_t lire(contrat::Reglage reglage) const;

    // Tout ou rien : refuse une valeur hors bornes, ou un ensemble où un choix
    // lié au soleil n’a pas ses deux coordonnées.
    bool ecrire(const Ecriture* ecritures, size_t nombre);

    // Un choix fait dépendre la porte du soleil, donc de l’heure. Sans
    // coordonnées, « à la tombée de la nuit » n’en dépend pas.
    bool au_soleil() const;

    bool situes() const;  // les deux coordonnées sont écrites

private:
    bool exigent_des_coordonnees() const;

    std::array<int64_t, contrat::NOMBRE_REGLAGES> valeurs_;
};

}  // namespace thyra
