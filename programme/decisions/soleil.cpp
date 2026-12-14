// Équations solaires de la NOAA, tirées d’« Astronomical Algorithms » (J. Meeus) :
// https://gml.noaa.gov/grad/solcalc/calcdetails.html
#include "soleil.h"

#include <algorithm>
#include <cmath>

namespace thyra {

using contrat::Reglage;

namespace {

constexpr double RADIANS = 3.14159265358979323846 / 180;
constexpr double JOUR_S = 86400;
constexpr double SECONDES_PAR_DEGRE = 240;  // la Terre tourne de 360° par jour
constexpr double AN_2000_S = 946728000;     // le 1er janvier 2000 à midi, UTC
constexpr double SIECLE_S = 36525 * JOUR_S;

// Hauteur du centre du soleil. Au lever, son bord touche l’horizon, relevé par la réfraction.
constexpr double HAUTEUR_LEVER_DEG = -0.833;
constexpr double HAUTEUR_CREPUSCULE_CIVIL_DEG = -6;

// L’heure d’un événement dépend de la place du soleil à cette heure-là : on s’en approche.
constexpr int PASSES = 5;

struct PlaceDuSoleil {
    double declinaison;        // en radians
    double equation_du_temps_s;  // avance du soleil sur l’heure moyenne
};

PlaceDuSoleil place_du_soleil(double heure_utc_s) {
    const double t = (heure_utc_s - AN_2000_S) / SIECLE_S;
    const double longitude_moyenne = (280.46646 + t * (36000.76983 + t * 0.0003032)) * RADIANS;
    const double anomalie = (357.52911 + t * (35999.05029 - t * 0.0001537)) * RADIANS;
    const double excentricite = 0.016708634 - t * (0.000042037 + t * 0.0000001267);
    const double centre = ((1.914602 - t * (0.004817 + t * 0.000014)) * std::sin(anomalie) +
                           (0.019993 - t * 0.000101) * std::sin(2 * anomalie) +
                           0.000289 * std::sin(3 * anomalie)) * RADIANS;
    const double noeud = (125.04 - t * 1934.136) * RADIANS;
    const double longitude = longitude_moyenne + centre - (0.00569 + 0.00478 * std::sin(noeud)) * RADIANS;
    const double obliquite = (23.439291 - t * 0.0130042 + 0.00256 * std::cos(noeud)) * RADIANS;

    const double tangente = std::tan(obliquite / 2);
    const double y = tangente * tangente;
    const double equation = y * std::sin(2 * longitude_moyenne) - 2 * excentricite * std::sin(anomalie) +
                            4 * excentricite * y * std::sin(anomalie) * std::cos(2 * longitude_moyenne) -
                            y * y / 2 * std::sin(4 * longitude_moyenne) -
                            5 * excentricite * excentricite / 4 * std::sin(2 * anomalie);
    return {std::asin(std::sin(obliquite) * std::sin(longitude)), equation / RADIANS * SECONDES_PAR_DEGRE};
}

enum class Moitie : int8_t { matin = -1, soir = 1 };

// Quand le soleil passe à cette hauteur, le matin ou le soir de ce jour. S’il
// reste au-dessus, quand il est le plus bas ; s’il reste en dessous, quand il
// est le plus haut : l’heure vers laquelle tendent les jours d’avant.
double passage_s(int64_t jour, double hauteur_deg, Moitie moitie, double latitude, double longitude_deg) {
    const double midi_moyen_s = (static_cast<double>(jour) + 0.5) * JOUR_S - longitude_deg * SECONDES_PAR_DEGRE;
    double passage = midi_moyen_s;
    for (int passe = 0; passe < PASSES; ++passe) {
        const PlaceDuSoleil soleil = place_du_soleil(passage);
        const double cosinus = (std::sin(hauteur_deg * RADIANS) - std::sin(latitude) * std::sin(soleil.declinaison)) /
                               (std::cos(latitude) * std::cos(soleil.declinaison));
        const double angle_deg = std::acos(std::clamp(cosinus, -1.0, 1.0)) / RADIANS;
        passage = midi_moyen_s - soleil.equation_du_temps_s +
                  static_cast<double>(moitie) * angle_deg * SECONDES_PAR_DEGRE;
    }
    return passage;
}

double degres(const Reglages& reglages, Reglage coordonnee) {
    return static_cast<double>(reglages.lire(coordonnee)) / 1e6;
}

}  // namespace

// Vide (finie avant de commencer) sous le soleil de minuit, ou si les décalages la dévorent.
Soleil::Nuit Soleil::nuit_du(int64_t jour, const Reglages& reglages) {
    const double latitude = degres(reglages, Reglage::latitude) * RADIANS;
    const double longitude_deg = degres(reglages, Reglage::longitude);
    return {passage_s(jour, HAUTEUR_CREPUSCULE_CIVIL_DEG, Moitie::soir, latitude, longitude_deg) +
                static_cast<double>(reglages.lire(Reglage::decalage_crepuscule)) * 60,
            passage_s(jour + 1, HAUTEUR_LEVER_DEG, Moitie::matin, latitude, longitude_deg) +
                static_cast<double>(reglages.lire(Reglage::decalage_lever)) * 60};
}

// De minuit à minuit au soleil.
int64_t Soleil::jour_du_lieu(uint32_t heure_utc, const Reglages& reglages) {
    const double heure_locale_s = heure_utc + degres(reglages, Reglage::longitude) * SECONDES_PAR_DEGRE;
    return static_cast<int64_t>(std::floor(heure_locale_s / JOUR_S));
}

bool Soleil::fait_nuit(uint32_t heure_utc, const Reglages& reglages) {
    const double heure_s = heure_utc;
    // Seules la nuit qui finit ce jour-là et celle qui y commence peuvent être en cours.
    const int64_t jour = jour_du_lieu(heure_utc, reglages);
    if (jour_ != jour) {
        jour_ = jour;
        precedente_ = nuit_du(jour - 1, reglages);
        prochaine_ = nuit_du(jour, reglages);
    }
    const auto en_cours = [heure_s](const Nuit& nuit) { return nuit.debut_s <= heure_s && heure_s < nuit.fin_s; };
    return en_cours(precedente_) || en_cours(prochaine_);
}

uint32_t Soleil::prochain_crepuscule(uint32_t heure_utc, const Reglages& reglages) {
    const int64_t jour = jour_du_lieu(heure_utc, reglages);
    // Dès la veille : un décalage peut pousser son crépuscule après minuit.
    for (int64_t k = jour - 1; k <= jour + 1; ++k) {
        const Nuit nuit = nuit_du(k, reglages);
        // À la seconde d’après, la nuit est tombée pour fait_nuit aussi.
        if (nuit.debut_s > heure_utc && nuit.debut_s < nuit.fin_s) return static_cast<uint32_t>(std::ceil(nuit.debut_s));
    }
    return heure_utc + static_cast<uint32_t>(JOUR_S);
}

}  // namespace thyra
