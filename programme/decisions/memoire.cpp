#include "memoire.h"

#include <limits>

namespace thyra::memoire {

using contrat::Reglage;

namespace {

// Les clés déjà publiées ne changent ni de sens ni de numéro. Les réglages
// prennent leur registre Modbus, bien en dessous.
enum Cle : uint16_t {
    OUVERTURE = 0xF001,  // la rotation qui ouvre
    LONGUEUR_UM = 0xF002,
    DUREE_MS = 0xF003,
    CONTROLEUR_CONNU = 0xF004,
    FERMEE_SEULE = 0xF005,
};
constexpr size_t AUTRES_CHAMPS = 5;

constexpr size_t OCTETS_CLE = 2;
constexpr size_t OCTETS_CHAMP = OCTETS_CLE + 8;
static_assert((contrat::NOMBRE_REGLAGES + AUTRES_CHAMPS) * OCTETS_CHAMP <= TAILLE_MAX);

struct Champ {
    uint16_t cle;
    int64_t valeur;
};

// Octet de poids faible d’abord.
uint64_t lire_octets(const uint8_t* octets, size_t nombre) {
    uint64_t valeur = 0;
    for (size_t k = nombre; k-- > 0;) valeur = valeur << 8 | octets[k];
    return valeur;
}

Champ lire_champ(const uint8_t* octets) {
    return {static_cast<uint16_t>(lire_octets(octets, OCTETS_CLE)),
            static_cast<int64_t>(lire_octets(octets + OCTETS_CLE, OCTETS_CHAMP - OCTETS_CLE))};
}

void ajouter(uint8_t* octets, size_t& longueur, Champ champ) {
    for (size_t k = 0; k < OCTETS_CLE; ++k) octets[longueur++] = static_cast<uint8_t>(champ.cle >> 8 * k);
    const auto valeur = static_cast<uint64_t>(champ.valeur);
    for (size_t k = 0; k < OCTETS_CHAMP - OCTETS_CLE; ++k) {
        octets[longueur++] = static_cast<uint8_t>(valeur >> 8 * k);
    }
}

void relire_reglage(Reglages& reglages, Champ champ) {
    for (size_t k = 0; k < contrat::NOMBRE_REGLAGES; ++k) {
        const auto reglage = static_cast<Reglage>(k);
        if (reglage == Reglage::heure || contrat::REGLAGES[k].registre.adresse != champ.cle) continue;
        const Ecriture ecriture{reglage, champ.valeur};
        reglages.ecrire(&ecriture, 1);  // refusée, le réglage reste ce qu’il était
    }
}

bool tient(int64_t valeur, int64_t max) { return valeur > 0 && valeur <= max; }

}  // namespace

size_t ecrire(const Memoire& memoire, uint8_t (&octets)[TAILLE_MAX]) {
    size_t longueur = 0;
    for (size_t k = 0; k < contrat::NOMBRE_REGLAGES; ++k) {
        const auto reglage = static_cast<Reglage>(k);
        if (reglage == Reglage::heure) continue;  // l’horloge la garde
        ajouter(octets, longueur, {contrat::REGLAGES[k].registre.adresse, memoire.reglages.lire(reglage)});
    }
    if (memoire.course) {
        ajouter(octets, longueur, {OUVERTURE, static_cast<int64_t>(memoire.course->ouverture)});
        ajouter(octets, longueur, {LONGUEUR_UM, memoire.course->longueur_um});
        ajouter(octets, longueur, {DUREE_MS, memoire.course->duree_ms});
    }
    ajouter(octets, longueur, {CONTROLEUR_CONNU, memoire.controleur_connu});
    ajouter(octets, longueur, {FERMEE_SEULE, memoire.fermee_seule});
    return longueur;
}

Memoire relire(const uint8_t* octets, size_t longueur) {
    Memoire memoire;
    int64_t ouverture = 0;
    int64_t longueur_um = 0;
    int64_t duree_ms = 0;
    for (size_t k = 0; k + OCTETS_CHAMP <= longueur; k += OCTETS_CHAMP) {
        const Champ champ = lire_champ(octets + k);
        switch (champ.cle) {
            case OUVERTURE: ouverture = champ.valeur; break;
            case LONGUEUR_UM: longueur_um = champ.valeur; break;
            case DUREE_MS: duree_ms = champ.valeur; break;
            case CONTROLEUR_CONNU: memoire.controleur_connu = champ.valeur != 0; break;
            case FERMEE_SEULE: memoire.fermee_seule = champ.valeur != 0; break;
            // Les coordonnées ont les plus petits registres : elles sont là
            // quand vient un choix qui les exige.
            default: relire_reglage(memoire.reglages, champ); break;
        }
    }
    // Une course à moitié gardée ne vaut rien : la porte est à apprendre.
    if (tient(ouverture, static_cast<int64_t>(Rotation::inverse)) &&
        tient(longueur_um, std::numeric_limits<int32_t>::max()) &&
        tient(duree_ms, std::numeric_limits<uint32_t>::max())) {
        memoire.course = Course{static_cast<Rotation>(ouverture), static_cast<int32_t>(longueur_um),
                                static_cast<uint32_t>(duree_ms)};
    }
    return memoire;
}

}  // namespace thyra::memoire
