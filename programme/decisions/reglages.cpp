#include "reglages.h"

namespace thyra {

using contrat::Reglage;

namespace {

const contrat::DescriptionReglage& description(Reglage reglage) {
    return contrat::REGLAGES[static_cast<size_t>(reglage)];
}

bool admise(Reglage reglage, int64_t valeur) {
    const auto& d = description(reglage);
    if (d.facultatif && valeur == d.absente) return true;
    return d.min <= valeur && valeur <= d.max;
}

}  // namespace

Reglages::Reglages() {
    for (size_t k = 0; k < valeurs_.size(); ++k) valeurs_[k] = contrat::REGLAGES[k].usine;
}

int64_t Reglages::lire(Reglage reglage) const { return valeurs_[static_cast<size_t>(reglage)]; }

bool Reglages::ecrire(const Ecriture* ecritures, size_t nombre) {
    Reglages candidats = *this;
    for (size_t k = 0; k < nombre; ++k) {
        if (!admise(ecritures[k].reglage, ecritures[k].valeur)) return false;
        candidats.valeurs_[static_cast<size_t>(ecritures[k].reglage)] = ecritures[k].valeur;
    }
    if (!candidats.coherents()) return false;
    *this = candidats;
    return true;
}

bool Reglages::coherents() const {
    const bool situee = lire(Reglage::latitude) != description(Reglage::latitude).absente &&
                        lire(Reglage::longitude) != description(Reglage::longitude).absente;
    if (situee) return true;
    for (size_t k = 0; k < valeurs_.size(); ++k) {
        const uint32_t au_soleil = contrat::REGLAGES[k].au_soleil;
        if (au_soleil != 0 && (au_soleil >> valeurs_[k] & 1) != 0) return false;
    }
    return true;
}

}  // namespace thyra
