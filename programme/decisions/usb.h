// Le réglage par USB : les demandes Modbus du contrat, avec les mêmes refus que
// sur le bus, mais une par ligne de texte (Modbus ASCII). Elles se distinguent
// ainsi du journal que la carte écrit sur le même port, et un port USB, qui ne
// garde pas les silences entre les trames, ne les abîme pas.
//
// Ce chemin règle et lit la porte. Il ne la commande pas, et s’en servir ne la
// fait pas passer pour reliée à un contrôleur.
#pragma once

#include <cstddef>
#include <cstdint>

#include "modbus.h"
#include "porte.h"

namespace thyra::usb {

// Il n’y a qu’une porte au bout du câble : la même adresse pour toutes, hors de
// celles d’un bus (1 à 247).
inline constexpr uint8_t ADRESSE = 248;

// L’adresse, la demande, puis la somme de contrôle (LRC).
inline constexpr size_t OCTETS_MAX = 1 + modbus::PDU_MAX + 1;
// « : », deux chiffres hexadécimaux par octet, retour chariot et fin de ligne.
inline constexpr size_t LIGNE_MAX = 1 + 2 * OCTETS_MAX + 2;

// Une demande, reçue caractère par caractère.
class Demande {
public:
    // Vrai si ce caractère finit une ligne à donner à « repondre ».
    bool ajouter(char caractere);

    // Écrit la ligne à envoyer et rend sa longueur ; 0 pour se taire, devant une
    // demande abîmée ou adressée à un autre que la porte.
    size_t repondre(Porte& porte, char (&ligne)[LIGNE_MAX]) const;

private:
    uint8_t octets_[OCTETS_MAX]{};
    size_t chiffres_ = 0;  // hexadécimaux, deux par octet
    bool en_cours_ = false;
};

}  // namespace thyra::usb
