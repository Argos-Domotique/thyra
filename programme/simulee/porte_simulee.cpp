// La porte simulée : la mécanique et les composants d’une porte, imités, autour
// des décisions de la carte. Le temps n’avance que sur demande.
//
// Compilée en bibliothèque par construction.py et pilotée par porte.py.

#include <algorithm>
#include <cstddef>
#include <cstdint>

#include "../decisions/modbus.h"
#include "../decisions/porte.h"

namespace {

constexpr uint32_t PAS_MS = 10;
// Un capteur voit l’aimant un peu avant la butée.
constexpr double PORTEE_CAPTEUR_MM = 1;
constexpr uint16_t RESERVE_PLEINE_MV = 15000;

struct Caracteristiques {
    uint8_t adresse;
    bool ouverte;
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
        : c_(c), position_mm_(c.ouverte ? c.course_mm : 0), butee_ouverte_mm_(c.course_mm),
          vitesse_mm_s_(c.vitesse_mm_s), courant_ma_(c.courant_mouvement_ma), debrayee_(c.debrayee),
          horloge_ms_(uint64_t{c.heure_utc} * 1000), porte_(entrees(), course()) {}

    void avancer(uint64_t duree_ms) {
        while (duree_ms > 0) {
            const uint64_t pas = std::min<uint64_t>(duree_ms, PAS_MS);
            duree_ms -= pas;
            horloge_ms_ += pas;
            temps_ms_ += pas;
            deplacer(static_cast<double>(pas) / 1000);
            const thyra::Ordres ordres = porte_.avancer(entrees());
            moteur_ = ordres.moteur;
            if (ordres.regler_horloge) horloge_ms_ = uint64_t{ordres.heure_utc} * 1000;
        }
    }

    size_t echanger(const uint8_t* trame, size_t longueur, uint8_t (&reponse)[thyra::modbus::TRAME_MAX]) {
        return thyra::modbus::repondre(porte_, trame, longueur, reponse);
    }

    void debrayer(bool debrayee) { debrayee_ = debrayee; }
    double position_mm() const { return position_mm_; }

    // L’obstacle retient le vantail du côté où il se trouve.
    void poser_obstacle(double ou_mm) {
        retirer_obstacle();
        (ou_mm < position_mm_ ? butee_fermee_mm_ : butee_ouverte_mm_) = ou_mm;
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
    void deplacer(double duree_s) {
        retenu_ = false;
        if (moteur_ == thyra::Moteur::arret) return;
        const double avance = (moteur_ == thyra::Moteur::ouvrir ? 1 : -1) * vitesse_mm_s_ * duree_s;
        if (debrayee_) {
            codeur_mm_ += avance;  // le pignon tourne à vide
            return;
        }
        const double avant = position_mm_;
        position_mm_ = std::clamp(avant + avance, butee_fermee_mm_, butee_ouverte_mm_);
        codeur_mm_ += position_mm_ - avant;
        retenu_ = position_mm_ != avant + avance;
    }

    uint16_t courant_ma() const {
        if (moteur_ == thyra::Moteur::arret) return 0;
        return retenu_ ? c_.courant_calage_ma : courant_ma_;
    }

    thyra::Course course() const {
        const double entre_capteurs_mm = c_.course_mm - 2 * PORTEE_CAPTEUR_MM;
        return {static_cast<int32_t>(entre_capteurs_mm * 1000),
                static_cast<uint32_t>(entre_capteurs_mm / c_.vitesse_mm_s * 1000)};
    }

    thyra::Entrees entrees() const {
        thyra::Entrees e{};
        e.temps_ms = temps_ms_;
        e.heure_utc = static_cast<uint32_t>(horloge_ms_ / 1000);
        e.capteur_ouverte = !ouverte_muet_ && position_mm_ >= c_.course_mm - PORTEE_CAPTEUR_MM;
        e.capteur_fermee = !fermee_muet_ && position_mm_ <= PORTEE_CAPTEUR_MM;
        e.debrayee = debrayee_;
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
    uint64_t temps_ms_ = 0;
    uint64_t horloge_ms_;
    thyra::Moteur moteur_ = thyra::Moteur::arret;
    thyra::Porte porte_;  // en dernier : elle se construit avec les entrées ci-dessus
};

}  // namespace

extern "C" {

PorteSimulee* porte_creer(const Caracteristiques* c) { return new PorteSimulee(*c); }
void porte_detruire(PorteSimulee* porte) { delete porte; }
void porte_avancer(PorteSimulee* porte, uint64_t duree_ms) { porte->avancer(duree_ms); }
void porte_debrayer(PorteSimulee* porte, bool debrayee) { porte->debrayer(debrayee); }
void porte_poser_obstacle(PorteSimulee* porte, double ou_mm) { porte->poser_obstacle(ou_mm); }
void porte_retirer_obstacle(PorteSimulee* porte) { porte->retirer_obstacle(); }
void porte_changer_allure(PorteSimulee* porte, double vitesse_mm_s, uint16_t courant_ma) {
    porte->changer_allure(vitesse_mm_s, courant_ma);
}
void porte_taire_capteur(PorteSimulee* porte, bool ouverte, bool muet) { porte->taire_capteur(ouverte, muet); }
void porte_pousser(PorteSimulee* porte, double position_mm) { porte->pousser(position_mm); }
double porte_position_mm(const PorteSimulee* porte) { return porte->position_mm(); }

// « reponse » a la place d’une trame entière (256 octets).
size_t porte_echanger(PorteSimulee* porte, const uint8_t* trame, size_t longueur, uint8_t* reponse) {
    uint8_t tampon[thyra::modbus::TRAME_MAX];
    const size_t ecrits = porte->echanger(trame, longueur, tampon);
    std::copy_n(tampon, ecrits, reponse);
    return ecrits;
}

}
