#include "porte.h"

namespace thyra {

using contrat::Commande;
using contrat::Defaut;
using contrat::Etat;
using contrat::Lecture;
using contrat::Reglage;

namespace {

constexpr uint16_t bit(Defaut defaut) {
    return static_cast<uint16_t>(1u << (static_cast<uint16_t>(defaut) - 1));
}

constexpr uint16_t INTERDISENT_DE_BOUGER = contrat::DEFAUTS_VERROUILLES | bit(Defaut::debrayee);

}  // namespace

Porte::Porte(const Entrees& entrees) : entrees_(entrees) {
    constater();
    // Ce qu’on trouve à la mise sous tension n’est pas un événement.
    compteur_evenements_ = 0;
}

Ordres Porte::avancer(const Entrees& entrees) {
    const uint32_t heure_ecrite = entrees_.heure_utc;
    const bool regler_horloge = horloge_a_regler_;
    horloge_a_regler_ = false;
    entrees_ = entrees;
    // L’horloge n’a pas encore reçu l’heure écrite : celle qu’elle donne est périmée.
    if (regler_horloge) entrees_.heure_utc = heure_ecrite;

    const bool arrivee = (moteur_ == Moteur::ouvrir && entrees_.capteur_ouverte) ||
                         (moteur_ == Moteur::fermer && entrees_.capteur_fermee);
    if (arrivee || entrees_.debrayee) moteur_ = Moteur::arret;
    constater();
    return {moteur_, regler_horloge, heure_ecrite};
}

bool Porte::commander(Commande commande) {
    bool acceptee = true;
    switch (commande) {
        case Commande::ouvrir: acceptee = demarrer(Moteur::ouvrir); break;
        case Commande::fermer: acceptee = demarrer(Moteur::fermer); break;
        case Commande::arreter: moteur_ = Moteur::arret; break;
        case Commande::acquitter: verrouilles_ = 0; break;
    }
    constater();
    return acceptee;
}

bool Porte::demarrer(Moteur sens) {
    if ((defauts_ & INTERDISENT_DE_BOUGER) != 0) return false;
    const bool deja_la = sens == Moteur::ouvrir ? entrees_.capteur_ouverte : entrees_.capteur_fermee;
    moteur_ = deja_la ? Moteur::arret : sens;
    return true;
}

bool Porte::regler(const Ecriture* ecritures, size_t nombre) {
    if (!reglages_.ecrire(ecritures, nombre)) return false;
    for (size_t k = 0; k < nombre; ++k) {
        if (ecritures[k].reglage != Reglage::heure) continue;
        entrees_.heure_utc = static_cast<uint32_t>(ecritures[k].valeur);
        horloge_a_regler_ = true;
    }
    return true;
}

Etat Porte::etat_constate() const {
    if (defauts_ != 0) return Etat::alarme;
    if (moteur_ != Moteur::arret) return Etat::en_mouvement;
    // Deux capteurs qui voient le vantail à la fois se contredisent : on n’en croit aucun.
    if (entrees_.capteur_fermee != entrees_.capteur_ouverte) {
        return entrees_.capteur_fermee ? Etat::fermee : Etat::ouverte;
    }
    return Etat::alarme;
}

// Met à jour les défauts et l’état principal, et compte chaque changement.
void Porte::constater() {
    const uint16_t defauts = verrouilles_ | (entrees_.debrayee ? bit(Defaut::debrayee) : 0);
    for (uint16_t code = 1; code <= 16; ++code) {
        const auto defaut = static_cast<Defaut>(code);
        if (((defauts ^ defauts_) & bit(defaut)) == 0) continue;
        ++compteur_evenements_;
        if ((defauts & bit(defaut)) == 0) continue;
        dernier_defaut_ = defaut;
        date_dernier_defaut_ = entrees_.heure_utc;
    }
    defauts_ = defauts;

    const Etat etat = etat_constate();
    if (etat != etat_) ++compteur_evenements_;
    etat_ = etat;
}

uint32_t Porte::lire(Lecture lecture) const {
    switch (lecture) {
        case Lecture::version_majeure: return contrat::VERSION_MAJEURE;
        case Lecture::version_mineure: return contrat::VERSION_MINEURE;
        case Lecture::etat: return static_cast<uint32_t>(etat_);
        case Lecture::defauts: return defauts_;
        case Lecture::compteur_evenements: return compteur_evenements_;
        case Lecture::dernier_defaut: return static_cast<uint32_t>(dernier_defaut_);
        case Lecture::date_dernier_defaut: return date_dernier_defaut_;
        case Lecture::courant: return entrees_.courant_ma;
        case Lecture::tension_reserve: return entrees_.tension_reserve_mv;
        case Lecture::adresse: return entrees_.adresse;
    }
    return 0;
}

int64_t Porte::lire(Reglage reglage) const {
    return reglage == Reglage::heure ? entrees_.heure_utc : reglages_.lire(reglage);
}

}  // namespace thyra
