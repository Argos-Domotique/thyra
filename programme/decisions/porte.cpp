#include "porte.h"

#include "seuils.h"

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

constexpr uint8_t ESSAIS_MAX = 3;
constexpr uint32_t PAUSE_ENTRE_ESSAIS_MS = 60'000;

}  // namespace

Porte::Porte(const Entrees& entrees, const Course& course) : entrees_(entrees), course_(course) {
    situer();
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

    situer();
    if (entrees_.debrayee) {
        arreter();
    } else if (moteur_ != Moteur::arret) {
        surveiller();
    } else if (reprise_ == Reprise::attente &&
               entrees_.temps_ms - attente_depuis_ms_ >= PAUSE_ENTRE_ESSAIS_MS) {
        reprise_ = Reprise::aucune;
        lancer(Moteur::fermer);
    }
    constater();
    return {moteur_, regler_horloge, heure_ecrite};
}

bool Porte::commander(Commande commande) {
    bool acceptee = true;
    switch (commande) {
        case Commande::ouvrir: acceptee = demarrer(Moteur::ouvrir); break;
        case Commande::fermer: acceptee = demarrer(Moteur::fermer); break;
        case Commande::arreter: arreter(); break;
        case Commande::acquitter: verrouilles_ = 0; break;
    }
    constater();
    return acceptee;
}

bool Porte::demarrer(Moteur sens) {
    if ((defauts_ & INTERDISENT_DE_BOUGER) != 0) return false;
    // Répéter « fermer » ne relance ni les essais ni leur minute d’attente.
    const bool ferme_deja = moteur_ == Moteur::fermer || reprise_ != Reprise::aucune;
    if (sens == Moteur::fermer && ferme_deja) return true;
    if (sens == Moteur::ouvrir && moteur_ == Moteur::ouvrir) {
        // Un recul devient une ouverture : plus de nouvel essai.
        reprise_ = Reprise::aucune;
        obstacles_ = 0;
        return true;
    }
    arreter();
    const bool deja_la = sens == Moteur::ouvrir ? entrees_.capteur_ouverte : entrees_.capteur_fermee;
    if (!deja_la) lancer(sens);
    return true;
}

void Porte::lancer(Moteur sens) {
    moteur_ = sens;
    depart_ms_ = courant_normal_ms_ = fenetre_ms_ = entrees_.temps_ms;
    fenetre_codeur_um_ = entrees_.codeur_um;
}

// Arrête la porte pour de bon : elle attend une commande.
void Porte::arreter() {
    moteur_ = Moteur::arret;
    reprise_ = Reprise::aucune;
    obstacles_ = 0;
}

void Porte::arreter_en_defaut(Defaut defaut) {
    arreter();
    verrouilles_ |= bit(defaut);
}

// Recale le codeur sur le capteur qui voit le vantail.
void Porte::situer() {
    if (entrees_.debrayee) {
        codeur_fermee_um_.reset();  // le vantail peut bouger sans le codeur
    } else if (entrees_.capteur_fermee != entrees_.capteur_ouverte) {
        codeur_fermee_um_ = entrees_.codeur_um - (entrees_.capteur_ouverte ? course_.longueur_um : 0);
    }
}

bool Porte::arrive() const {
    return moteur_ == Moteur::ouvrir ? entrees_.capteur_ouverte : entrees_.capteur_fermee;
}

// Le vantail est là où le capteur attendu devrait le voir. Faux si on ne sait pas où il est.
bool Porte::au_bout() const {
    if (!codeur_fermee_um_) return false;
    const int32_t position_um = entrees_.codeur_um - *codeur_fermee_um_;
    const int32_t reste_um = moteur_ == Moteur::ouvrir ? course_.longueur_um - position_um : position_um;
    return reste_um <= seuils::TOLERANCE_BOUT_DE_COURSE_UM;
}

// Le moteur force, ou le vantail n’avance presque plus.
bool Porte::retenu() {
    const uint64_t t = entrees_.temps_ms;
    const bool demarre = t - depart_ms_ < seuils::DEMARRAGE_MS;
    if (demarre || entrees_.courant_ma < seuils::COURANT_OBSTACLE_MA) courant_normal_ms_ = t;
    if (t - courant_normal_ms_ >= seuils::PERSISTANCE_COURANT_MS) return true;

    const uint64_t duree_ms = t - fenetre_ms_;
    if (!demarre && duree_ms < seuils::FENETRE_VITESSE_MS) return false;
    const int64_t chemin_um = int64_t{entrees_.codeur_um} - fenetre_codeur_um_;
    const int64_t avance_um = moteur_ == Moteur::ouvrir ? chemin_um : -chemin_um;
    fenetre_ms_ = t;
    fenetre_codeur_um_ = entrees_.codeur_um;
    return !demarre && avance_um * 1000 < seuils::VITESSE_OBSTACLE_UM_S * static_cast<int64_t>(duree_ms);
}

// Le moteur tourne : arrivé, trop long, retenu, ou rien à signaler.
void Porte::surveiller() {
    if (arrive()) {
        if (reprise_ == Reprise::recul) {
            moteur_ = Moteur::arret;
            reprise_ = Reprise::attente;
            attente_depuis_ms_ = entrees_.temps_ms;
        } else {
            arreter();
        }
        return;
    }
    const uint64_t duree_max_ms = uint64_t{course_.duree_ms} * seuils::DUREE_MAX_POURCENT / 100;
    if (entrees_.temps_ms - depart_ms_ > duree_max_ms) return arreter_en_defaut(Defaut::bloquee);
    if (!retenu()) return;
    if (au_bout()) return arreter_en_defaut(Defaut::bloquee);
    if (moteur_ == Moteur::ouvrir || ++obstacles_ == ESSAIS_MAX) return arreter_en_defaut(Defaut::obstacle);
    reprise_ = Reprise::recul;
    lancer(Moteur::ouvrir);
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
