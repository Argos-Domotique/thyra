// S’endormir et reprendre : ce qui réveille la carte, et ce qu’elle garde. Le
// sommeil profond efface la mémoire vive, et le réveil est un redémarrage. Sans
// matériel, donc essayé sur l’ordinateur : la porte simulée dort avec ceci.
#pragma once

#include <cstddef>
#include <cstdint>
#include <cstring>
#include <type_traits>

#include "echanges.h"
#include "porte.h"

namespace thyra::carte {

enum class Signal : uint8_t { secteur, bouton, alarme };

constexpr uint8_t bit(Signal signal) { return static_cast<uint8_t>(1u << static_cast<uint8_t>(signal)); }

// Endormie, la puce surveille une broche seule (EXT0) et un ensemble de broches
// qui la réveillent toutes au même niveau (EXT1).
struct Reveils {
    Signal seul;
    bool seul_haut;
    uint8_t ensemble;  // un bit par Signal
    bool ensemble_haut;
};

// Le 12 V met sa broche à 1 ; le bouton et l’alarme ferment la leur au 0 V. Un
// bouton déjà enfoncé (coincé, peut-être) réveille quand on le relâche.
constexpr Reveils reveils(bool bouton_enfonce, bool avec_alarme) {
    const auto alarme = avec_alarme ? bit(Signal::alarme) : uint8_t{0};
    if (!bouton_enfonce) return {Signal::secteur, true, static_cast<uint8_t>(bit(Signal::bouton) | alarme), false};
    if (avec_alarme) {
        return {Signal::alarme, false, static_cast<uint8_t>(bit(Signal::bouton) | bit(Signal::secteur)), true};
    }
    return {Signal::secteur, true, bit(Signal::bouton), true};
}

// Du réveil au premier tour de la boucle. Estimation, à mesurer à « essai-porte ».
inline constexpr uint32_t DUREE_REVEIL_MS = 250;

// Le bouton qui réveille la carte a pu être relâché pendant qu’elle démarrait :
// elle rejoue le début de l’appui, à son heure, avant de lire la suite.
class AppuiManque {
public:
    AppuiManque() = default;
    AppuiManque(bool bouton, uint64_t depuis_ms) : tours_(2), bouton_(bouton), depuis_ms_(depuis_ms) {}

    // À appeler à chaque tour, sur les entrées fraîches.
    void rejouer(Entrees& entrees) {
        if (tours_ == 0) return;
        entrees.bouton = bouton_;
        if (tours_ == 2) entrees.temps_ms = depuis_ms_;
        --tours_;
    }

private:
    uint8_t tours_ = 0;
    bool bouton_ = false;
    uint64_t depuis_ms_ = 0;
};

// Ce que les pilotes retrouvent au réveil.
struct Suite {
    uint64_t temps_ms;     // Entrees::temps_ms en s’endormant
    int32_t codeur_fronts;
    bool bouton;           // enfoncé
    bool a_garder;         // la mémoire permanente n’a pas pu être écrite
};

// La porte et cette suite, octet pour octet, à laisser dans la mémoire que le
// sommeil n’efface pas. Sans constructeur : le réveil ne doit pas la remettre à zéro.
class Retenue {
public:
    void retenir(const Porte& porte, const Suite& suite) {
        std::memcpy(porte_, &porte, sizeof porte_);
        std::memcpy(suite_, &suite, sizeof suite_);
        somme_ = somme();
    }

    // Faux, sans toucher à rien, si ce qui a été retenu n’est pas intact.
    bool rendre(Porte& porte, Suite& suite) const {
        if (somme_ != somme()) return false;
        std::memcpy(static_cast<void*>(&porte), porte_, sizeof porte_);
        std::memcpy(&suite, suite_, sizeof suite_);
        return true;
    }

private:
    // FNV-1a : une mémoire toute à 0 ou toute à 1 n’a pas la bonne.
    uint32_t somme() const {
        uint32_t s = 2'166'136'261u;
        for (const uint8_t octet : porte_) s = (s ^ octet) * 16'777'619u;
        for (const uint8_t octet : suite_) s = (s ^ octet) * 16'777'619u;
        return s;
    }

    uint8_t porte_[sizeof(Porte)];
    uint8_t suite_[sizeof(Suite)];
    uint32_t somme_;
};

static_assert(std::is_trivially_copyable_v<Porte> && std::is_trivially_copyable_v<Suite>);
static_assert(std::is_trivially_default_constructible_v<Retenue>);

}  // namespace thyra::carte
