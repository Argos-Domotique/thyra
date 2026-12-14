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

// Écrit la réponse à envoyer et rend sa longueur ; 0 pour se taire, devant une
// trame fausse ou adressée à une autre porte (la diffusion, adresse 0, comprise).
size_t repondre(Porte& porte, const uint8_t* trame, size_t longueur, uint8_t (&reponse)[TRAME_MAX]);

}  // namespace thyra::modbus
