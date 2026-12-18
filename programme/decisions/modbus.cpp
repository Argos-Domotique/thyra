#include "modbus.h"

#include <iterator>

namespace thyra::modbus {

using contrat::Commande;
using contrat::Lecture;
using contrat::Reglage;
using contrat::Registre;

namespace {

constexpr uint8_t LIRE_MAINTIEN = 0x03;
constexpr uint8_t LIRE_ENTREE = 0x04;
constexpr uint8_t ECRIRE_REGISTRE = 0x06;
constexpr uint8_t ECRIRE_REGISTRES = 0x10;

// Les plus grands nombres de registres que la norme admet par trame.
constexpr uint16_t LUS_MAX = 125;
constexpr uint16_t ECRITS_MAX = 123;

constexpr uint16_t BOBINE_A_1 = 0xFF00;
constexpr uint16_t BOBINE_A_0 = 0x0000;

// Les exceptions Modbus que rend la porte.
enum class Refus : uint8_t {
    aucun = 0,
    fonction = 1,  // une fonction que la porte ne sert pas
    adresse = 2,   // registre inconnu, en lecture seule, ou valeur de 32 bits coupée en deux
    valeur = 3,    // hors bornes, sans les coordonnées exigées, ou demande mal formée
    commande = 4,  // un défaut interdit la commande
};

uint16_t mot(const uint8_t* octets) { return static_cast<uint16_t>(octets[0] << 8 | octets[1]); }

void poser_mot(uint8_t* octets, uint16_t valeur) {
    octets[0] = static_cast<uint8_t>(valeur >> 8);
    octets[1] = static_cast<uint8_t>(valeur);
}

uint16_t crc(const uint8_t* octets, size_t nombre) {
    uint16_t reste = 0xFFFF;
    for (size_t k = 0; k < nombre; ++k) {
        reste ^= octets[k];
        for (int b = 0; b < 8; ++b) {
            const bool sortant = (reste & 1) != 0;
            reste >>= 1;
            if (sortant) reste ^= 0xA001;
        }
    }
    return reste;
}

bool contient(const Registre& registre, uint32_t adresse) {
    return adresse >= registre.adresse && adresse - registre.adresse < registre.mots;
}

// Le mot d’une valeur à cette adresse : poids fort au premier registre.
uint16_t extraire(const Registre& registre, uint32_t valeur, uint32_t adresse) {
    const uint32_t mots_apres = registre.mots - 1u - (adresse - registre.adresse);
    return static_cast<uint16_t>(valeur >> (16 * mots_apres));
}

bool lire_mot(const Porte& porte, uint8_t fonction, uint32_t adresse, uint16_t& resultat) {
    if (fonction == LIRE_ENTREE) {
        for (size_t k = 0; k < std::size(contrat::REGISTRES_LECTURES); ++k) {
            const Registre& registre = contrat::REGISTRES_LECTURES[k];
            if (!contient(registre, adresse)) continue;
            resultat = extraire(registre, porte.lire(static_cast<Lecture>(k)), adresse);
            return true;
        }
        return false;
    }
    for (size_t k = 0; k < std::size(contrat::REGLAGES); ++k) {
        const Registre& registre = contrat::REGLAGES[k].registre;
        if (!contient(registre, adresse)) continue;
        resultat = extraire(registre, static_cast<uint32_t>(porte.lire(static_cast<Reglage>(k))), adresse);
        return true;
    }
    return false;
}

// Ce qui suit l’adresse dans une trame, sans le CRC.
struct Demande {
    uint8_t fonction;
    const uint8_t* donnees;
    size_t longueur;
};

Refus lire(const Porte& porte, const Demande& demande, uint8_t* donnees, size_t& longueur) {
    if (demande.longueur != 4) return Refus::valeur;
    const uint32_t debut = mot(demande.donnees);
    const uint16_t nombre = mot(demande.donnees + 2);
    if (nombre < 1 || nombre > LUS_MAX) return Refus::valeur;
    for (uint32_t k = 0; k < nombre; ++k) {
        uint16_t valeur = 0;
        if (!lire_mot(porte, demande.fonction, debut + k, valeur)) return Refus::adresse;
        poser_mot(donnees + 1 + 2 * k, valeur);
    }
    donnees[0] = static_cast<uint8_t>(2 * nombre);
    longueur = 1 + 2 * size_t{nombre};
    return Refus::aucun;
}

Refus ecrire_bobine(Porte& porte, const Demande& demande) {
    if (demande.longueur != 4) return Refus::valeur;
    const uint16_t valeur = mot(demande.donnees + 2);
    if (valeur != BOBINE_A_1 && valeur != BOBINE_A_0) return Refus::valeur;
    const auto commande = static_cast<Commande>(mot(demande.donnees));
    switch (commande) {
        case Commande::ouvrir:
        case Commande::fermer:
        case Commande::arreter:
        case Commande::acquitter:
            if (valeur == BOBINE_A_0) return Refus::aucun;
            return porte.commander(commande) ? Refus::aucun : Refus::commande;
    }
    return Refus::adresse;
}

// L’indice du réglage qui commence à cette adresse, ou le nombre de réglages.
size_t reglage_a(uint32_t adresse) {
    size_t k = 0;
    while (k < std::size(contrat::REGLAGES) && contrat::REGLAGES[k].registre.adresse != adresse) ++k;
    return k;
}

Refus ecrire_mots(Porte& porte, uint32_t debut, const uint8_t* mots, uint16_t nombre) {
    Ecriture ecritures[contrat::NOMBRE_REGLAGES];
    size_t nombre_ecritures = 0;
    for (uint32_t lus = 0; lus < nombre;) {
        const size_t k = reglage_a(debut + lus);
        if (k == std::size(contrat::REGLAGES)) return Refus::adresse;
        const auto& reglage = contrat::REGLAGES[k];
        const uint8_t largeur = reglage.registre.mots;
        if (lus + largeur > nombre) return Refus::adresse;

        int64_t valeur = 0;
        for (uint32_t m = 0; m < largeur; ++m) valeur = valeur << 16 | mot(mots + 2 * (lus + m));
        const int64_t etendue = int64_t{1} << (16 * largeur);
        if (reglage.signe && valeur >= etendue / 2) valeur -= etendue;
        ecritures[nombre_ecritures++] = {static_cast<Reglage>(k), valeur};
        lus += largeur;
    }
    return porte.regler(ecritures, nombre_ecritures) ? Refus::aucun : Refus::valeur;
}

Refus ecrire_registre(Porte& porte, const Demande& demande) {
    if (demande.longueur != 4) return Refus::valeur;
    return ecrire_mots(porte, mot(demande.donnees), demande.donnees + 2, 1);
}

Refus ecrire_registres(Porte& porte, const Demande& demande) {
    if (demande.longueur < 5) return Refus::valeur;
    const uint16_t nombre = mot(demande.donnees + 2);
    if (nombre < 1 || nombre > ECRITS_MAX) return Refus::valeur;
    const size_t octets = 2 * size_t{nombre};
    if (demande.donnees[4] != octets || demande.longueur != 5 + octets) return Refus::valeur;
    return ecrire_mots(porte, mot(demande.donnees), demande.donnees + 5, nombre);
}

// Écrit les données de la réponse et leur longueur, sauf refus.
Refus traiter(Porte& porte, const Demande& demande, uint8_t* donnees, size_t& longueur) {
    Refus refus = Refus::fonction;
    switch (demande.fonction) {
        case LIRE_MAINTIEN:
        case LIRE_ENTREE: return lire(porte, demande, donnees, longueur);
        case ECRIRE_BOBINE: refus = ecrire_bobine(porte, demande); break;
        case ECRIRE_REGISTRE: refus = ecrire_registre(porte, demande); break;
        case ECRIRE_REGISTRES: refus = ecrire_registres(porte, demande); break;
        default: break;
    }
    if (refus != Refus::aucun) return refus;
    // Une écriture acceptée rend ses quatre premiers octets.
    for (size_t k = 0; k < 4; ++k) donnees[k] = demande.donnees[k];
    longueur = 4;
    return Refus::aucun;
}

size_t refuser(uint8_t fonction, Refus refus, uint8_t* reponse) {
    reponse[0] = fonction | 0x80;
    reponse[1] = static_cast<uint8_t>(refus);
    return 2;
}

}  // namespace

size_t executer(Porte& porte, const uint8_t* demande, size_t longueur, uint8_t* reponse) {
    size_t donnees = 0;
    const Refus refus = traiter(porte, {demande[0], demande + 1, longueur - 1}, reponse + 1, donnees);
    if (refus != Refus::aucun) return refuser(demande[0], refus, reponse);
    reponse[0] = demande[0];
    return 1 + donnees;
}

size_t refuser_la_fonction(uint8_t fonction, uint8_t* reponse) {
    return refuser(fonction, Refus::fonction, reponse);
}

size_t repondre(Porte& porte, const uint8_t* trame, size_t longueur, uint8_t (&reponse)[TRAME_MAX]) {
    if (longueur < 4 || longueur > TRAME_MAX) return 0;
    const size_t corps = longueur - 2;
    const uint16_t attendu = crc(trame, corps);
    // Le CRC part octet de poids faible d’abord.
    if (trame[corps] != (attendu & 0xFF) || trame[corps + 1] != attendu >> 8) return 0;
    if (trame[0] != porte.lire(Lecture::adresse)) return 0;
    porte.entendre_le_controleur();

    reponse[0] = trame[0];
    const size_t ecrits = 1 + executer(porte, trame + 1, corps - 1, reponse + 1);
    const uint16_t sceau = crc(reponse, ecrits);
    reponse[ecrits] = static_cast<uint8_t>(sceau);
    reponse[ecrits + 1] = static_cast<uint8_t>(sceau >> 8);
    return ecrits + 2;
}

}  // namespace thyra::modbus
