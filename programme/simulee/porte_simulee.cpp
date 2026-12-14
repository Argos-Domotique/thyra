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
};

class PorteSimulee {
public:
    explicit PorteSimulee(const Caracteristiques& c)
        : c_(c), position_mm_(c.ouverte ? c.course_mm : 0), debrayee_(c.debrayee),
          horloge_ms_(uint64_t{c.heure_utc} * 1000), porte_(entrees()) {}

    void avancer(uint64_t duree_ms) {
        while (duree_ms > 0) {
            const uint64_t pas = std::min<uint64_t>(duree_ms, PAS_MS);
            duree_ms -= pas;
            horloge_ms_ += pas;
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

private:
    void deplacer(double duree_s) {
        if (debrayee_ || moteur_ == thyra::Moteur::arret) return;
        const double sens = moteur_ == thyra::Moteur::ouvrir ? 1 : -1;
        position_mm_ = std::clamp(position_mm_ + sens * c_.vitesse_mm_s * duree_s, 0.0, c_.course_mm);
    }

    thyra::Entrees entrees() const {
        thyra::Entrees e{};
        e.heure_utc = static_cast<uint32_t>(horloge_ms_ / 1000);
        e.capteur_ouverte = position_mm_ >= c_.course_mm - PORTEE_CAPTEUR_MM;
        e.capteur_fermee = position_mm_ <= PORTEE_CAPTEUR_MM;
        e.debrayee = debrayee_;
        e.courant_ma = moteur_ == thyra::Moteur::arret ? uint16_t{0} : c_.courant_mouvement_ma;
        e.tension_reserve_mv = RESERVE_PLEINE_MV;
        e.adresse = c_.adresse;
        return e;
    }

    const Caracteristiques c_;
    double position_mm_;
    bool debrayee_;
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
double porte_position_mm(const PorteSimulee* porte) { return porte->position_mm(); }

// « reponse » a la place d’une trame entière (256 octets).
size_t porte_echanger(PorteSimulee* porte, const uint8_t* trame, size_t longueur, uint8_t* reponse) {
    uint8_t tampon[thyra::modbus::TRAME_MAX];
    const size_t ecrits = porte->echanger(trame, longueur, tampon);
    std::copy_n(tampon, ecrits, reponse);
    return ecrits;
}

}
