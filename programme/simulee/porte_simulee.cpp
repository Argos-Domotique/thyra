// La porte simulée : la mécanique et les composants d’une porte, imités, autour
// des décisions de la carte. Le temps n’avance que sur demande.
//
// Compilée en bibliothèque par construction.py et pilotée par porte.py.

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <iterator>
#include <optional>

#include "../decisions/led.h"
#include "../decisions/memoire.h"
#include "../decisions/modbus.h"
#include "../decisions/porte.h"
#include "../decisions/usb.h"
#include "../esp32/main/reprise.h"

namespace {

constexpr uint32_t PAS_MS = 10;
// Un capteur voit l’aimant un peu avant la butée.
constexpr double PORTEE_CAPTEUR_MM = 1;
constexpr uint16_t RESERVE_PLEINE_MV = 15000;
// L’horloge repart de là quand sa pile l’a lâchée : le 1er janvier 2000.
constexpr uint64_t HORLOGE_A_ZERO_MS = uint64_t{946'684'800} * 1000;

struct Caracteristiques {
    uint8_t adresse;
    double position_mm;  // du vantail, à la mise sous tension
    bool rangee_a_droite;
    bool neuve;  // à apprendre
    bool debrayee;
    uint32_t heure_utc;
    double course_mm;
    double vitesse_mm_s;
    uint16_t courant_mouvement_ma;
    uint16_t courant_calage_ma;  // vantail retenu, borné par le pilote du moteur
};

class PorteSimulee {
public:
    explicit PorteSimulee(const Caracteristiques& c)
        : c_(c), position_mm_(c.position_mm), butee_ouverte_mm_(c.course_mm),
          vitesse_mm_s_(c.vitesse_mm_s), courant_ma_(c.courant_mouvement_ma), debrayee_(c.debrayee),
          horloge_ms_(uint64_t{c.heure_utc} * 1000), porte_(entrees(), memoire_de_depart()) {
        garder(porte_.memoire());
    }

    void avancer(uint64_t duree_ms) {
        while (duree_ms > 0) {
            const uint64_t pas = std::min<uint64_t>(duree_ms, PAS_MS);
            duree_ms -= pas;
            horloge_ms_ += pas;
            temps_ms_ += pas;
            deplacer(static_cast<double>(pas) / 1000);
            if (endormie() && !reveiller()) continue;
            thyra::Entrees lues = entrees();
            appui_manque_.rejouer(lues);
            ordres_ = porte_.avancer(lues);
            if (ordres_.regler_horloge) {
                horloge_ms_ = uint64_t{ordres_.heure_utc} * 1000;
                heure_connue_ = true;
            }
            if (ordres_.memoriser) garder(porte_.memoire());
            if (!ordres_.dormir) continue;
            bouton_au_coucher_ = bouton_;
            retenue_.retenir(porte_, {temps_ms_, 0, bouton_, false});
        }
    }

    // La carte redémarre : il ne lui reste que ce qu’elle avait demandé de garder.
    void redemarrer() {
        temps_ms_ = 0;
        codeur_mm_ = 0;
        ordres_ = {};
        eveillee_a_ms_.reset();
        appui_manque_ = {};
        porte_ = thyra::Porte(entrees(), thyra::memoire::relire(memoire_, longueur_memoire_));
    }

    size_t memoire(uint8_t (&octets)[thyra::memoire::TAILLE_MAX]) const {
        std::copy_n(memoire_, longueur_memoire_, octets);
        return longueur_memoire_;
    }
    // La mémoire d’une autre carte, ou d’un autre programme ; la porte redémarre avec.
    void remplacer_memoire(const uint8_t* octets, size_t longueur) {
        longueur_memoire_ = std::min(longueur, std::size(memoire_));
        std::copy_n(octets, longueur_memoire_, memoire_);
        redemarrer();
        garder(porte_.memoire());
    }

    void alimenter(bool presence_12v) { presence_12v_ = presence_12v; }
    bool endormie() const { return ordres_.dormir; }
    std::optional<uint32_t> reveil_utc() const { return ordres_.reveil_utc; }

    // Endormie, la carte a coupé son bus et n’écoute personne.
    size_t echanger(const uint8_t* trame, size_t longueur, uint8_t (&reponse)[thyra::modbus::TRAME_MAX]) {
        if (endormie()) return 0;
        return thyra::modbus::repondre(porte_, trame, longueur, reponse);
    }

    // Un caractère arrive par le câble USB : écrit la ligne que la porte rend, s’il finit une demande.
    size_t recevoir_usb(char caractere, char (&ligne)[thyra::usb::LIGNE_MAX]) {
        if (endormie() || !demande_usb_.ajouter(caractere)) return 0;
        return demande_usb_.repondre(porte_, ligne);
    }

    // Par un autre chemin que Modbus : aucun contrôleur n’a parlé.
    bool regler(const thyra::Ecriture* ecritures, size_t nombre) {
        return !endormie() && porte_.regler(ecritures, nombre);
    }
    uint32_t lire(thyra::contrat::Lecture lecture) const { return porte_.lire(lecture); }
    int64_t lire(thyra::contrat::Reglage reglage) const { return porte_.lire(reglage); }

    void perdre_l_heure() {
        horloge_ms_ = HORLOGE_A_ZERO_MS;
        heure_connue_ = false;
    }
    void debrayer(bool debrayee) { debrayee_ = debrayee; }
    void enfoncer(bool enfonce) { bouton_ = enfonce; }
    thyra::Led led() const { return ordres_.led; }
    double position_mm() const { return position_mm_; }

    // L’obstacle retient le vantail du côté où il se trouve. Vrai s’il gêne la fermeture.
    bool poser_obstacle(double ou_mm) {
        retirer_obstacle();
        const bool fermeture = ou_mm < position_mm_;
        (fermeture ? butee_fermee_mm_ : butee_ouverte_mm_) = ou_mm;
        return fermeture;
    }
    void retirer_obstacle() {
        butee_fermee_mm_ = 0;
        butee_ouverte_mm_ = c_.course_mm;
    }
    void changer_allure(double vitesse_mm_s, uint16_t courant_ma) {
        vitesse_mm_s_ = vitesse_mm_s;
        courant_ma_ = courant_ma;
    }
    void taire_capteur(bool ouverte, bool muet) { (ouverte ? ouverte_muet_ : fermee_muet_) = muet; }
    // Débrayé, le vantail coulisse sans que le codeur le voie.
    void pousser(double position_mm) {
        if (debrayee_) position_mm_ = std::clamp(position_mm, butee_fermee_mm_, butee_ouverte_mm_);
    }

private:
    // Le 12 V, le bouton ou l’alarme de l’horloge ; une horloge arrêtée ne sonne
    // pas. La carte met un moment à redémarrer, avec ce qu’elle a retenu pour
    // seule mémoire. Vrai une fois la porte de retour.
    bool reveiller() {
        if (!eveillee_a_ms_) {
            const bool alarme = heure_connue_ && ordres_.reveil_utc && horloge_ms_ / 1000 >= *ordres_.reveil_utc;
            const bool par_le_bouton = bouton_ != bouton_au_coucher_;
            if (!presence_12v_ && !par_le_bouton && !alarme) return false;
            eveillee_a_ms_ = temps_ms_;
            appui_manque_ = par_le_bouton ? thyra::carte::AppuiManque(bouton_, temps_ms_) : thyra::carte::AppuiManque();
        }
        if (temps_ms_ - *eveillee_a_ms_ < thyra::carte::DUREE_REVEIL_MS) return false;
        eveillee_a_ms_.reset();
        porte_ = thyra::Porte(entrees(), thyra::memoire::relire(memoire_, longueur_memoire_));
        thyra::carte::Suite suite{};
        return retenue_.rendre(porte_, suite);
    }

    void deplacer(double duree_s) {
        retenu_ = false;
        if (ordres_.rotation == thyra::Rotation::arret) return;
        const double vers_ouverte = ordres_.rotation == ouverture() ? 1 : -1;
        const double codeur_par_mm = ouverture() == thyra::Rotation::directe ? 1 : -1;
        const double avance = vers_ouverte * vitesse_mm_s_ * ordres_.allure_pourcent / 100 * duree_s;
        if (debrayee_) {
            codeur_mm_ += codeur_par_mm * avance;  // le pignon tourne à vide
            return;
        }
        const double avant = position_mm_;
        position_mm_ = std::clamp(avant + avance, butee_fermee_mm_, butee_ouverte_mm_);
        codeur_mm_ += codeur_par_mm * (position_mm_ - avant);
        retenu_ = position_mm_ != avant + avance;
    }

    uint16_t courant_ma() const {
        if (ordres_.rotation == thyra::Rotation::arret) return 0;
        return retenu_ ? c_.courant_calage_ma : courant_ma_;
    }

    // Le pignon tourne à l’envers sur une porte rangée de l’autre côté.
    thyra::Rotation ouverture() const {
        return c_.rangee_a_droite ? thyra::Rotation::directe : thyra::Rotation::inverse;
    }

    void garder(const thyra::Memoire& memoire) { longueur_memoire_ = thyra::memoire::ecrire(memoire, memoire_); }

    thyra::Memoire memoire_de_depart() const {
        thyra::Memoire memoire;
        if (!c_.neuve) memoire.course = course();
        return memoire;
    }

    thyra::Course course() const {
        const double entre_capteurs_mm = c_.course_mm - 2 * PORTEE_CAPTEUR_MM;
        return {ouverture(), static_cast<int32_t>(entre_capteurs_mm * 1000),
                static_cast<uint32_t>(entre_capteurs_mm / c_.vitesse_mm_s * 1000)};
    }

    thyra::Entrees entrees() const {
        thyra::Entrees e{};
        e.temps_ms = temps_ms_;
        e.heure_utc = static_cast<uint32_t>(horloge_ms_ / 1000);
        e.heure_connue = heure_connue_;
        e.presence_12v = presence_12v_;
        e.capteur_ouverte = !ouverte_muet_ && position_mm_ >= c_.course_mm - PORTEE_CAPTEUR_MM;
        e.capteur_fermee = !fermee_muet_ && position_mm_ <= PORTEE_CAPTEUR_MM;
        e.debrayee = debrayee_;
        e.bouton = bouton_;
        e.codeur_um = static_cast<int32_t>(codeur_mm_ * 1000);
        e.courant_ma = courant_ma();
        e.tension_reserve_mv = RESERVE_PLEINE_MV;
        e.adresse = c_.adresse;
        return e;
    }

    const Caracteristiques c_;
    double position_mm_;
    double codeur_mm_ = 0;  // depuis la mise sous tension, où que soit alors le vantail
    double butee_fermee_mm_ = 0;
    double butee_ouverte_mm_;
    double vitesse_mm_s_;
    uint16_t courant_ma_;
    bool retenu_ = false;
    bool ouverte_muet_ = false;
    bool fermee_muet_ = false;
    bool debrayee_;
    bool bouton_ = false;
    thyra::carte::Retenue retenue_{};  // pendant son sommeil
    bool bouton_au_coucher_ = false;
    std::optional<uint64_t> eveillee_a_ms_;  // réveillée, elle redémarre
    thyra::carte::AppuiManque appui_manque_;
    bool presence_12v_ = true;
    uint64_t temps_ms_ = 0;
    uint64_t horloge_ms_;
    bool heure_connue_ = true;
    thyra::Ordres ordres_{};
    thyra::usb::Demande demande_usb_;
    uint8_t memoire_[thyra::memoire::TAILLE_MAX]{};  // la mémoire permanente de la carte
    size_t longueur_memoire_ = 0;
    thyra::Porte porte_;  // en dernier : elle se construit avec les entrées ci-dessus
};

}  // namespace

extern "C" {

PorteSimulee* porte_creer(const Caracteristiques* c) { return new PorteSimulee(*c); }
void porte_detruire(PorteSimulee* porte) { delete porte; }
void porte_avancer(PorteSimulee* porte, uint64_t duree_ms) { porte->avancer(duree_ms); }
void porte_debrayer(PorteSimulee* porte, bool debrayee) { porte->debrayer(debrayee); }
void porte_perdre_l_heure(PorteSimulee* porte) { porte->perdre_l_heure(); }
void porte_enfoncer_bouton(PorteSimulee* porte, bool enfonce) { porte->enfoncer(enfonce); }
void porte_redemarrer(PorteSimulee* porte) { porte->redemarrer(); }
// « octets » a la place de toute la mémoire (256 octets). Rend ce qui en est occupé.
size_t porte_memoire(const PorteSimulee* porte, uint8_t* octets) {
    uint8_t tampon[thyra::memoire::TAILLE_MAX];
    const size_t longueur = porte->memoire(tampon);
    std::copy_n(tampon, longueur, octets);
    return longueur;
}
void porte_remplacer_memoire(PorteSimulee* porte, const uint8_t* octets, size_t longueur) {
    porte->remplacer_memoire(octets, longueur);
}
void porte_alimenter(PorteSimulee* porte, bool presence_12v) { porte->alimenter(presence_12v); }
bool porte_endormie(const PorteSimulee* porte) { return porte->endormie(); }
// Faux si la porte n’a demandé aucune heure de réveil.
bool porte_reveil_utc(const PorteSimulee* porte, uint32_t* heure_utc) {
    const std::optional<uint32_t> reveil = porte->reveil_utc();
    if (reveil) *heure_utc = *reveil;
    return reveil.has_value();
}
bool porte_poser_obstacle(PorteSimulee* porte, double ou_mm) { return porte->poser_obstacle(ou_mm); }
void porte_retirer_obstacle(PorteSimulee* porte) { porte->retirer_obstacle(); }
void porte_changer_allure(PorteSimulee* porte, double vitesse_mm_s, uint16_t courant_ma) {
    porte->changer_allure(vitesse_mm_s, courant_ma);
}
void porte_taire_capteur(PorteSimulee* porte, bool ouverte, bool muet) { porte->taire_capteur(ouverte, muet); }
void porte_pousser(PorteSimulee* porte, double position_mm) { porte->pousser(position_mm); }
uint8_t porte_led(const PorteSimulee* porte) { return static_cast<uint8_t>(porte->led()); }
double porte_position_mm(const PorteSimulee* porte) { return porte->position_mm(); }

// Lectures et réglages par leur registre. Faux : registre inconnu, ou écriture refusée.
bool porte_lire(const PorteSimulee* porte, uint16_t registre, int64_t* valeur) {
    for (size_t k = 0; k < std::size(thyra::contrat::REGISTRES_LECTURES); ++k) {
        if (thyra::contrat::REGISTRES_LECTURES[k].adresse != registre) continue;
        *valeur = porte->lire(static_cast<thyra::contrat::Lecture>(k));
        return true;
    }
    for (size_t k = 0; k < std::size(thyra::contrat::REGLAGES); ++k) {
        if (thyra::contrat::REGLAGES[k].registre.adresse != registre) continue;
        *valeur = porte->lire(static_cast<thyra::contrat::Reglage>(k));
        return true;
    }
    return false;
}
bool porte_regler(PorteSimulee* porte, const uint16_t* registres, const int64_t* valeurs, size_t nombre) {
    thyra::Ecriture ecritures[thyra::contrat::NOMBRE_REGLAGES];
    if (nombre > std::size(ecritures)) return false;
    for (size_t n = 0; n < nombre; ++n) {
        size_t k = 0;
        while (k < std::size(thyra::contrat::REGLAGES) &&
               thyra::contrat::REGLAGES[k].registre.adresse != registres[n]) ++k;
        if (k == std::size(thyra::contrat::REGLAGES)) return false;
        ecritures[n] = {static_cast<thyra::contrat::Reglage>(k), valeurs[n]};
    }
    return porte->regler(ecritures, nombre);
}

// Les décisions seules, sans porte autour.
uint8_t led_montree(uint16_t etat, uint16_t defauts, uint64_t temps_ms) {
    return static_cast<uint8_t>(thyra::led_montree(static_cast<thyra::contrat::Etat>(etat), defauts, temps_ms));
}

// « reponse » a la place d’une trame entière (256 octets).
size_t porte_echanger(PorteSimulee* porte, const uint8_t* trame, size_t longueur, uint8_t* reponse) {
    uint8_t tampon[thyra::modbus::TRAME_MAX];
    const size_t ecrits = porte->echanger(trame, longueur, tampon);
    std::copy_n(tampon, ecrits, reponse);
    return ecrits;
}

// « ligne » a la place de la plus longue (513 octets).
size_t porte_recevoir_usb(PorteSimulee* porte, char caractere, char* ligne) {
    char tampon[thyra::usb::LIGNE_MAX];
    const size_t ecrits = porte->recevoir_usb(caractere, tampon);
    std::copy_n(tampon, ecrits, ligne);
    return ecrits;
}

}
