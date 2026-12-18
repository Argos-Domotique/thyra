#include "usb.h"

namespace thyra::usb {

namespace {

constexpr char CHIFFRES[] = "0123456789ABCDEF";

// La valeur d’un chiffre hexadécimal, ou -1.
int valeur_de(char caractere) {
    if (caractere >= '0' && caractere <= '9') return caractere - '0';
    if (caractere >= 'A' && caractere <= 'F') return caractere - 'A' + 10;
    return -1;
}

// La somme de contrôle de Modbus ASCII : ajoutée aux octets, elle donne zéro.
uint8_t lrc(const uint8_t* octets, size_t nombre) {
    uint8_t somme = 0;
    for (size_t k = 0; k < nombre; ++k) somme = static_cast<uint8_t>(somme + octets[k]);
    return static_cast<uint8_t>(-somme);
}

}  // namespace

bool Demande::ajouter(char caractere) {
    if (caractere == ':') {
        en_cours_ = true;
        chiffres_ = 0;
        return false;
    }
    if (!en_cours_ || caractere == '\r') return false;
    if (caractere == '\n') {
        en_cours_ = false;
        return chiffres_ % 2 == 0;
    }
    const int valeur = valeur_de(caractere);
    if (valeur < 0 || chiffres_ == 2 * OCTETS_MAX) {
        en_cours_ = false;
        return false;
    }
    uint8_t& octet = octets_[chiffres_ / 2];
    octet = static_cast<uint8_t>(octet << 4 | valeur);
    ++chiffres_;
    return false;
}

size_t Demande::repondre(Porte& porte, char (&ligne)[LIGNE_MAX]) const {
    const size_t nombre = chiffres_ / 2;
    if (nombre < 3 || lrc(octets_, nombre) != 0 || octets_[0] != ADRESSE) return 0;

    uint8_t reponse[OCTETS_MAX] = {ADRESSE};
    size_t longueur = 1;
    if (octets_[1] == modbus::ECRIRE_BOBINE) {
        longueur += modbus::refuser_la_fonction(octets_[1], reponse + 1);
    } else {
        longueur += modbus::executer(porte, octets_ + 1, nombre - 2, reponse + 1);
    }
    reponse[longueur] = lrc(reponse, longueur);
    ++longueur;

    size_t ecrits = 0;
    ligne[ecrits++] = ':';
    for (size_t k = 0; k < longueur; ++k) {
        ligne[ecrits++] = CHIFFRES[reponse[k] >> 4];
        ligne[ecrits++] = CHIFFRES[reponse[k] & 0xF];
    }
    ligne[ecrits++] = '\r';
    ligne[ecrits++] = '\n';
    return ecrits;
}

}  // namespace thyra::usb
