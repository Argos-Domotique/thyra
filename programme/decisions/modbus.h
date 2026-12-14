// Les réponses Modbus RTU de la porte (esclave), selon le contrat.
//
// Le pilote du port découpe les trames au silence qui les sépare (3,5
// caractères) et les donne entières.
#pragma once

#include <cstddef>
#include <cstdint>

#include "porte.h"

namespace thyra::modbus {

inline constexpr size_t TRAME_MAX = 256;
// Une demande ou une réponse sans son adresse ni son contrôle : la fonction, puis ses données.
inline constexpr size_t PDU_MAX = 253;

inline constexpr uint8_t ECRIRE_BOBINE = 0x05;  // une commande

// Fait ce que dit une demande d’au moins un octet, écrit la réponse ou le refus
// dans « reponse » (PDU_MAX octets) et rend sa longueur. Ne dit pas à la porte
// qui a parlé.
size_t executer(Porte& porte, const uint8_t* demande, size_t longueur, uint8_t* reponse);

// La réponse à une fonction que ce chemin ne sert pas.
size_t refuser_la_fonction(uint8_t fonction, uint8_t* reponse);

// Écrit la réponse à envoyer et rend sa longueur ; 0 pour se taire, devant une
// trame fausse ou adressée à une autre porte (la diffusion, adresse 0, comprise).
size_t repondre(Porte& porte, const uint8_t* trame, size_t longueur, uint8_t (&reponse)[TRAME_MAX]);

}  // namespace thyra::modbus
