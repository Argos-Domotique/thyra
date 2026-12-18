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
    if (candidats.exigent_des_coordonnees() && !candidats.situes()) return false;
    *this = candidats;
    return true;
}

bool Reglages::au_soleil() const {
    const auto en_coupure = static_cast<contrat::EnCoupure>(lire(Reglage::en_coupure));
    return exigent_des_coordonnees() ||
           (situes() && en_coupure == contrat::EnCoupure::fermer_a_la_tombee_de_la_nuit);
}

bool Reglages::situes() const {
    return lire(Reglage::latitude) != description(Reglage::latitude).absente &&
           lire(Reglage::longitude) != description(Reglage::longitude).absente;
}

bool Reglages::exigent_des_coordonnees() const {
    for (size_t k = 0; k < valeurs_.size(); ++k) {
        const uint32_t au_soleil = contrat::REGLAGES[k].au_soleil;
        if (au_soleil != 0 && (au_soleil >> valeurs_[k] & 1) != 0) return true;
    }
    return false;
}

}  // namespace thyra
