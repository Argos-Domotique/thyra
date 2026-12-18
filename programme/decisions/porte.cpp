#include "porte.h"

#include "led.h"
#include "seuils.h"

namespace thyra {

using contrat::Commande;
using contrat::Defaut;
using contrat::EnCoupure;
using contrat::Etat;
using contrat::Lecture;
using contrat::PerteContactFermer;
using contrat::Reglage;

namespace {

constexpr uint16_t INTERDISENT_D_APPRENDRE = contrat::DEFAUTS_VERROUILLES | bit(Defaut::debrayee);
constexpr uint16_t INTERDISENT_DE_BOUGER = INTERDISENT_D_APPRENDRE | bit(Defaut::a_apprendre);

constexpr uint8_t PLEINE_ALLURE_POURCENT = 100;

constexpr uint8_t ESSAIS_MAX = 3;
constexpr uint32_t PAUSE_ENTRE_ESSAIS_MS = 60'000;

// Sur réserve, le temps de voir la LED, et pour un contrôleur de lire l’état (il
// interroge au moins toutes les 5 s), avant que la porte ne dorme.
constexpr uint32_t VEILLE_MS = 10'000;

}  // namespace

Porte::Porte(const Entrees& entrees, const Memoire& memoire)
    : entrees_(entrees), memoire_(memoire), bouton_(entrees), derniere_trame_ms_(entrees.temps_ms),
      derniere_activite_ms_(entrees.temps_ms) {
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
    if (regler_horloge) {
        entrees_.heure_utc = heure_ecrite;
        entrees_.heure_connue = true;
    }

    situer();
    obeir(bouton_.avancer(entrees_));
    if (entrees_.debrayee) {
        arreter();
    } else if (apprentissage_) {
        apprendre();
    } else if (moteur_ != Moteur::arret) {
        surveiller();
    } else if (reprise_ == Reprise::attente &&
               entrees_.temps_ms - attente_depuis_ms_ >= PAUSE_ENTRE_ESSAIS_MS) {
        reprise_ = Reprise::aucune;
        lancer(Moteur::fermer);
    }
    suivre_l_alimentation();
    agir_seule();
    constater();
    dormir_ou_veiller();
    const Mouvement& mouvement = apprentissage_ ? apprentissage_->mouvement() : mouvement_;
    const bool memoriser = a_memoriser_;
    a_memoriser_ = false;
    const Led led = dort_ ? Led::eteinte : led_montree(etat_, defauts_, entrees_.temps_ms);
    return {mouvement.rotation(), mouvement.allure_pourcent(), led, regler_horloge, heure_ecrite, memoriser,
            dort_, dort_ ? crepuscule_utc_ : std::nullopt};
}

void Porte::obeir(Geste geste) {
    switch (geste) {
        case Geste::aucun: break;
        case Geste::appui_court: obeir_a_l_appui_court(); break;
        case Geste::appui_long: verrouilles_ = 0; break;
        case Geste::appui_de_10_s: oublier(); break;
    }
}

void Porte::obeir_a_l_appui_court() {
    if (apprentissage_ || moteur_ != Moteur::arret) return arreter();
    if (!memoire_.course) {
        if ((defauts_ & INTERDISENT_D_APPRENDRE) != 0) return;
        apprentissage_.emplace(entrees_);
        a_faire_ = Moteur::arret;
        return;
    }
    // Entre deux essais de fermeture, quelqu’un est là : la porte ferme sans attendre la minute.
    arreter();
    switch (etat_au_repos()) {  // pas l’état principal : « contact perdu » en fait une alarme
        case Etat::ouverte: demarrer(Moteur::fermer); break;
        case Etat::fermee: demarrer(Moteur::ouvrir); break;
        default: demarrer(dernier_sens_ == Moteur::ouvrir ? Moteur::fermer : Moteur::ouvrir); break;
    }
}

// Les réglages restent.
void Porte::oublier() {
    arreter();
    memoire_.course.reset();
    memoire_.controleur_connu = false;
    chemin_ferme_um_.reset();
    a_memoriser_ = true;
}

void Porte::apprendre() {
    switch (apprentissage_->avancer(entrees_)) {
        case Apprentissage::Issue::en_cours: break;
        case Apprentissage::Issue::obstacle: arreter_en_defaut(Defaut::obstacle); break;
        case Apprentissage::Issue::capteur_introuvable: arreter_en_defaut(Defaut::bloquee); break;
        case Apprentissage::Issue::reussi:
            memoire_.course = apprentissage_->course();
            a_memoriser_ = true;
            arreter();
            break;
    }
}

void Porte::entendre_le_controleur() {
    derniere_trame_ms_ = entrees_.temps_ms;
    courant_revenu_ = false;  // une ouverture manquée est désormais son affaire
    if (!memoire_.controleur_connu) {
        memoire_.controleur_connu = true;
        a_memoriser_ = true;
    }
    constater();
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

bool Porte::demarrer(Moteur sens, Auteur auteur) {
    if ((defauts_ & INTERDISENT_DE_BOUGER) != 0) return false;
    // Les défauts datent du tour précédent : un oubli ou un débrayage de ce tour-ci interdit déjà de bouger.
    if (!memoire_.course || entrees_.debrayee) return false;
    a_faire_ = Moteur::arret;
    // Une commande « fermer » fait sienne une fermeture décidée par la porte ; jamais l’inverse.
    if (auteur == Auteur::quelqu_un) {
        ferme_seule_ = false;
        garder_fermee_seule(false);
    }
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
    if (!deja_la) {
        ferme_seule_ = auteur == Auteur::la_porte;
        lancer(sens);
    }
    return true;
}

void Porte::lancer(Moteur sens) {
    const Rotation ouverture = memoire_.course->ouverture;
    moteur_ = dernier_sens_ = sens;
    mouvement_ = Mouvement(entrees_, sens == Moteur::ouvrir ? ouverture : opposee(ouverture),
                           PLEINE_ALLURE_POURCENT);
}

void Porte::immobiliser() {
    moteur_ = Moteur::arret;
    mouvement_ = Mouvement();
}

// Arrête la porte pour de bon : elle attend une commande.
void Porte::arreter() {
    apprentissage_.reset();
    immobiliser();
    reprise_ = Reprise::aucune;
    obstacles_ = 0;
}

void Porte::arreter_en_defaut(Defaut defaut) {
    arreter();
    verrouilles_ |= bit(defaut);
}

// Recale le codeur sur le capteur qui voit le vantail.
void Porte::situer() {
    if (!entrees_.capteur_fermee) garder_fermee_seule(false);  // rouverte, au besoin à la main
    if (entrees_.debrayee) {
        chemin_ferme_um_.reset();  // le vantail peut bouger sans le codeur
    } else if (memoire_.course && entrees_.capteur_fermee != entrees_.capteur_ouverte) {
        chemin_ferme_um_ = chemin_um() - (entrees_.capteur_ouverte ? memoire_.course->longueur_um : 0);
    }
}

// Le codeur, compté croissant vers « ouverte ».
int32_t Porte::chemin_um() const {
    return memoire_.course->ouverture == Rotation::directe ? entrees_.codeur_um : -entrees_.codeur_um;
}

bool Porte::arrive() const {
    return moteur_ == Moteur::ouvrir ? entrees_.capteur_ouverte : entrees_.capteur_fermee;
}

// Le vantail est là où le capteur attendu devrait le voir. Faux si on ne sait pas où il est.
bool Porte::au_bout() const {
    if (!chemin_ferme_um_) return false;
    const int32_t position_um = chemin_um() - *chemin_ferme_um_;
    const int32_t reste_um =
        moteur_ == Moteur::ouvrir ? memoire_.course->longueur_um - position_um : position_um;
    return reste_um <= seuils::TOLERANCE_BOUT_DE_COURSE_UM;
}

// Le moteur tourne : arrivé, trop long, retenu, ou rien à signaler.
void Porte::surveiller() {
    if (arrive()) {
        if (reprise_ == Reprise::recul) {
            immobiliser();
            reprise_ = Reprise::attente;
            attente_depuis_ms_ = entrees_.temps_ms;
        } else {
            if (moteur_ == Moteur::fermer) garder_fermee_seule(ferme_seule_);
            arreter();
        }
        return;
    }
    const uint64_t duree_max_ms = uint64_t{memoire_.course->duree_ms} * seuils::DUREE_MAX_POURCENT / 100;
    if (mouvement_.duree_ms(entrees_) > duree_max_ms) return arreter_en_defaut(Defaut::bloquee);
    if (!mouvement_.retenu(entrees_)) return;
    if (au_bout()) return arreter_en_defaut(Defaut::bloquee);
    if (moteur_ == Moteur::ouvrir || ++obstacles_ == ESSAIS_MAX) return arreter_en_defaut(Defaut::obstacle);
    reprise_ = Reprise::recul;
    lancer(Moteur::ouvrir);
}

bool Porte::contact_perdu() const {
    if (!entrees_.presence_12v) return false;  // endormie, la porte n’entend personne
    const auto delai_ms = static_cast<uint64_t>(memoire_.reglages.lire(Reglage::delai_perte_contact)) * 60'000;
    return memoire_.controleur_connu && entrees_.temps_ms - derniere_trame_ms_ >= delai_ms;
}

void Porte::suivre_l_alimentation() {
    if (sur_reserve_ != entrees_.presence_12v) return;
    sur_reserve_ = !entrees_.presence_12v;
    derniere_activite_ms_ = entrees_.temps_ms;
    nuit_.reset();  // un jour levé pendant la coupure n’est pas un lever
    if (sur_reserve_) {
        raison_de_fermer_ = Raison::aucune;  // la coupure en est une neuve
    } else {
        derniere_trame_ms_ = entrees_.temps_ms;
        courant_revenu_ = true;
    }
}

// En coupure, contact perdu ou porte autonome : la porte ferme et ouvre seule si on l’a réglée pour.
void Porte::agir_seule() {
    const Reglages& reglages = memoire_.reglages;
    const bool sans_contact = !sur_reserve_ && (!memoire_.controleur_connu || contact_perdu());
    const auto fermer = static_cast<PerteContactFermer>(reglages.lire(Reglage::perte_contact_fermer));
    const auto en_coupure = static_cast<EnCoupure>(reglages.lire(Reglage::en_coupure));

    const bool tout_de_suite = (sans_contact && fermer == PerteContactFermer::tout_de_suite) ||
                               (sur_reserve_ && en_coupure == EnCoupure::fermer_tout_de_suite);
    const bool a_la_nuit = (sans_contact && fermer == PerteContactFermer::crepuscule) ||
                           (sur_reserve_ && en_coupure == EnCoupure::fermer_a_la_tombee_de_la_nuit);
    const bool au_lever = sans_contact && reglages.lire(Reglage::perte_contact_ouvrir_au_lever) != 0;

    const bool etait_nuit = nuit_.value_or(false);
    nuit_.reset();
    if ((a_la_nuit || au_lever) && entrees_.heure_connue && reglages.situes()) {
        nuit_ = soleil_.fait_nuit(entrees_.heure_utc, reglages);
    }

    Raison avant = raison_de_fermer_;
    // La porte a pu dormir d’une nuit à l’autre : ce crépuscule est un changement.
    if (crepuscule_utc_ && entrees_.heure_utc >= *crepuscule_utc_) avant = Raison::aucune;
    crepuscule_utc_.reset();

    // Sans l’heure ou sans coordonnées, la porte fait comme s’il faisait nuit.
    raison_de_fermer_ = Raison::aucune;
    if (a_la_nuit && nuit_.value_or(true)) raison_de_fermer_ = Raison::nuit;
    if (tout_de_suite) raison_de_fermer_ = Raison::tout_de_suite;
    const bool jour = au_lever && !nuit_.value_or(true);

    if (raison_de_fermer_ != Raison::aucune && raison_de_fermer_ != avant) a_faire_ = Moteur::fermer;
    if (jour && etait_nuit) a_faire_ = Moteur::ouvrir;
    if (sans_contact && courant_revenu_) {
        courant_revenu_ = false;
        if (jour && memoire_.fermee_seule) a_faire_ = Moteur::ouvrir;  // l’ouverture manquée
    }

    // Ce qui a été empêché reste à faire tant que sa raison dure.
    if (a_faire_ == Moteur::fermer && raison_de_fermer_ == Raison::aucune) a_faire_ = Moteur::arret;
    if (a_faire_ == Moteur::ouvrir && !jour) a_faire_ = Moteur::arret;
    // L’appui en cours dira peut-être autre chose, et ne doit pas arrêter ce qu’il a réveillé.
    if (a_faire_ != Moteur::arret && !bouton_.geste_en_cours()) demarrer(a_faire_, Auteur::la_porte);
}

bool Porte::occupee() const {
    return moteur_ != Moteur::arret || apprentissage_ || reprise_ != Reprise::aucune || bouton_.geste_en_cours();
}

// Sur réserve, la porte dort dès qu’elle n’a plus rien à faire.
void Porte::dormir_ou_veiller() {
    // Rappelée après un ordre de dormir, elle vient d’être réveillée.
    if (dort_ || occupee()) derniere_activite_ms_ = entrees_.temps_ms;
    dort_ = sur_reserve_ && entrees_.temps_ms - derniere_activite_ms_ >= VEILLE_MS;
    const Reglages& reglages = memoire_.reglages;
    const bool a_la_nuit = static_cast<EnCoupure>(reglages.lire(Reglage::en_coupure)) ==
                           EnCoupure::fermer_a_la_tombee_de_la_nuit;
    if (dort_ && a_la_nuit && entrees_.heure_connue && reglages.situes()) {
        crepuscule_utc_ = Soleil::prochain_crepuscule(entrees_.heure_utc, reglages);
    }
}

void Porte::garder_fermee_seule(bool seule) {
    if (memoire_.fermee_seule == seule) return;
    memoire_.fermee_seule = seule;
    a_memoriser_ = true;
}

bool Porte::regler(const Ecriture* ecritures, size_t nombre) {
    if (!memoire_.reglages.ecrire(ecritures, nombre)) return false;
    a_memoriser_ = true;
    for (size_t k = 0; k < nombre; ++k) {
        if (ecritures[k].reglage != Reglage::heure) continue;
        entrees_.heure_utc = static_cast<uint32_t>(ecritures[k].valeur);
        entrees_.heure_connue = true;
        horloge_a_regler_ = true;
    }
    // Passer de la nuit au jour en réglant la porte n’est pas un lever.
    soleil_ = Soleil();
    nuit_.reset();
    constater();
    return true;
}

Etat Porte::etat_constate() const {
    if (defauts_ != 0) return Etat::alarme;
    if (moteur_ != Moteur::arret) return Etat::en_mouvement;
    return etat_au_repos();
}

Etat Porte::etat_au_repos() const {
    // Deux capteurs qui voient le vantail à la fois se contredisent : on n’en croit aucun.
    if (entrees_.capteur_fermee != entrees_.capteur_ouverte) {
        return entrees_.capteur_fermee ? Etat::fermee : Etat::ouverte;
    }
    return Etat::alarme;
}

// Met à jour les défauts et l’état principal, et compte chaque changement.
void Porte::constater() {
    uint16_t defauts = verrouilles_;
    if (entrees_.debrayee) defauts |= bit(Defaut::debrayee);
    if (!entrees_.presence_12v) defauts |= bit(Defaut::sur_reserve);
    if (contact_perdu()) defauts |= bit(Defaut::contact_perdu);
    if (!memoire_.course) defauts |= bit(Defaut::a_apprendre);
    if (!entrees_.heure_connue && memoire_.reglages.au_soleil()) defauts |= bit(Defaut::heure_inconnue);
    for (uint16_t code = 1; code <= 16; ++code) {
        const auto defaut = static_cast<Defaut>(code);
        if (((defauts ^ defauts_) & bit(defaut)) == 0) continue;
        ++compteur_evenements_;
        if ((defauts & bit(defaut)) == 0) continue;
        dernier_defaut_ = defaut;
        date_dernier_defaut_ = entrees_.heure_connue ? entrees_.heure_utc : contrat::HORODATAGE_ABSENT;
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
    return reglage == Reglage::heure ? entrees_.heure_utc : memoire_.reglages.lire(reglage);
}

}  // namespace thyra
