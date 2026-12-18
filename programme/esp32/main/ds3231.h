// Les registres de l’horloge DS3231 : des calculs, sans matériel, donc essayés
// sur l’ordinateur (tests/test_horloge.py). Le DS3231M a les mêmes.
#pragma once

#include <cstddef>
#include <cstdint>
#include <optional>

namespace thyra::carte::ds3231 {

inline constexpr uint8_t HEURE = 0x00;   // sept registres, des secondes à l’année
inline constexpr uint8_t ALARME = 0x07;  // quatre, des secondes au jour du mois
inline constexpr uint8_t REGLAGE = 0x0E;
inline constexpr uint8_t ETAT = 0x0F;

// Registre de réglage : l’oscillateur marche, sur pile aussi, et la broche SQW
// sert à l’alarme, pas à une onde carrée.
inline constexpr uint8_t SANS_ALARME = 0b0000'0100;
inline constexpr uint8_t AVEC_ALARME = 0b0000'0101;

// Registre d’état : ces drapeaux s’effacent en y écrivant 0 ; y écrire 1 ne fait rien.
inline constexpr uint8_t ARRETEE = 0b1000'0000;  // l’oscillateur s’est arrêté depuis qu’on a écrit l’heure
inline constexpr uint8_t ALARME_SONNEE = 0b0000'0001;

constexpr bool heure_perdue(uint8_t etat) { return (etat & ARRETEE) != 0; }

namespace detail {

// L’horloge compte deux chiffres d’année : 2000 à 2099, où toute année
// divisible par quatre est bissextile.
inline constexpr uint32_t DEBUT_UTC = 946'684'800;  // le 1er janvier 2000
inline constexpr uint32_t JOUR_S = 86'400;
inline constexpr uint32_t ANNEES = 100;

constexpr uint32_t jours_avant_l_an(uint32_t an) { return an * 365 + (an + 3) / 4; }
constexpr uint32_t jours_du_mois(uint32_t an, uint32_t mois) {
    if (mois == 2) return an % 4 == 0 ? 29 : 28;
    return mois == 4 || mois == 6 || mois == 9 || mois == 11 ? 30 : 31;
}

// Décimal codé binaire : un chiffre par moitié d’octet.
constexpr uint8_t en_bcd(uint32_t valeur) { return static_cast<uint8_t>(valeur / 10 << 4 | valeur % 10); }
constexpr std::optional<uint32_t> de_bcd(uint8_t octet, uint32_t min, uint32_t max) {
    const uint32_t valeur = (octet >> 4) * 10u + (octet & 0x0F);
    if ((octet & 0x0F) > 9 || valeur < min || valeur > max) return std::nullopt;
    return valeur;
}

}  // namespace detail

// Vide si ces registres ne font pas une heure que la porte a pu écrire.
constexpr std::optional<uint32_t> lire_heure(const uint8_t (&registres)[7]) {
    using namespace detail;
    const auto seconde = de_bcd(registres[0], 0, 59);
    const auto minute = de_bcd(registres[1], 0, 59);
    const auto heure = de_bcd(registres[2], 0, 23);
    const auto mois = de_bcd(registres[5], 1, 12);
    const auto an = de_bcd(registres[6], 0, ANNEES - 1);
    if (!seconde || !minute || !heure || !mois || !an) return std::nullopt;
    const auto jour = de_bcd(registres[4], 1, jours_du_mois(*an, *mois));
    if (!jour) return std::nullopt;
    uint32_t jours = jours_avant_l_an(*an) + *jour - 1;
    for (uint32_t m = 1; m < *mois; ++m) jours += jours_du_mois(*an, m);
    return DEBUT_UTC + jours * JOUR_S + *heure * 3'600 + *minute * 60 + *seconde;
}

// Faux si l’horloge ne compte pas cette année-là.
constexpr bool ecrire_heure(uint32_t heure_utc, uint8_t (&registres)[7]) {
    using namespace detail;
    if (heure_utc < DEBUT_UTC || heure_utc - DEBUT_UTC >= jours_avant_l_an(ANNEES) * JOUR_S) return false;
    const uint32_t seconde = (heure_utc - DEBUT_UTC) % JOUR_S;
    uint32_t jour = (heure_utc - DEBUT_UTC) / JOUR_S;
    const uint32_t jour_de_la_semaine = (jour + 5) % 7 + 1;  // lundi : 1 ; le 1er janvier 2000 était un samedi
    uint32_t an = 0;
    while (jours_avant_l_an(an + 1) <= jour) ++an;
    jour -= jours_avant_l_an(an);
    uint32_t mois = 1;
    for (; jour >= jours_du_mois(an, mois); ++mois) jour -= jours_du_mois(an, mois);
    registres[0] = en_bcd(seconde % 60);
    registres[1] = en_bcd(seconde / 60 % 60);
    registres[2] = en_bcd(seconde / 3'600);
    registres[3] = static_cast<uint8_t>(jour_de_la_semaine);
    registres[4] = en_bcd(jour + 1);
    registres[5] = en_bcd(mois);
    registres[6] = en_bcd(an);
    return true;
}

// L’alarme 1, à cette seconde de ce jour du mois. Faux comme ecrire_heure.
constexpr bool ecrire_alarme(uint32_t heure_utc, uint8_t (&registres)[4]) {
    uint8_t heure[7]{};
    if (!ecrire_heure(heure_utc, heure)) return false;
    for (size_t k = 0; k < 3; ++k) registres[k] = heure[k];
    registres[3] = heure[4];
    return true;
}

// Une lecture manquée (un parasite du moteur) ne fait pas oublier l’heure : sans
// elle, la porte croirait la nuit tombée et pourrait fermer en plein jour.
class HeureSuivie {
public:
    static constexpr uint8_t MANQUEES_MAX = 100;  // une seconde, à une lecture par tour

    std::optional<uint32_t> suivre(std::optional<uint32_t> lue) {
        if (lue) {
            derniere_ = lue;
            manquees_ = 0;
        } else if (manquees_ < MANQUEES_MAX) {
            ++manquees_;
        } else {
            derniere_.reset();
        }
        return derniere_;
    }

private:
    std::optional<uint32_t> derniere_;
    uint8_t manquees_ = 0;
};

}  // namespace thyra::carte::ds3231
