// La forme de la Memoire dans la mémoire permanente de la carte.
//
// Une suite de champs, chacun sa clé et sa valeur. Un réglage a pour clé son
// registre Modbus, qui ne bouge jamais. Un programme plus récent ou plus ancien
// y reprend ce qu’il connaît et laisse le reste à sa valeur de départ : une
// mise à jour ne fait rien oublier.
#pragma once

#include <cstddef>
#include <cstdint>

#include "echanges.h"

namespace thyra::memoire {

inline constexpr size_t TAILLE_MAX = 256;

// Écrit la mémoire et rend sa longueur.
size_t ecrire(const Memoire& memoire, uint8_t (&octets)[TAILLE_MAX]);

// Ce qui manque, est inconnu ou refusé est ignoré ; des octets illisibles
// donnent donc une porte neuve.
Memoire relire(const uint8_t* octets, size_t longueur);

}  // namespace thyra::memoire
