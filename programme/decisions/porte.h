// Les décisions de la porte (ADR 0006). Rien ici ne touche à un composant : la
// porte reçoit ce que ses pilotes lisent, et rend ce qu’ils doivent faire.
#pragma once

#include <cstddef>
#include <cstdint>

#include "contrat.h"
#include "reglages.h"

namespace thyra {

struct Entrees {
    uint32_t heure_utc;  // l’horloge de la porte, en secondes depuis 1970
    bool capteur_ouverte;
    bool capteur_fermee;
    bool debrayee;  // le contact du levier
    uint16_t courant_ma;
    uint16_t tension_reserve_mv;
    uint8_t adresse;  // les micro-interrupteurs, valeur + 1
};

enum class Moteur : uint8_t { arret, ouvrir, fermer };

struct Ordres {
    Moteur moteur;
    bool regler_horloge;  // écrire heure_utc dans l’horloge
    uint32_t heure_utc;
};

class Porte {
public:
    explicit Porte(const Entrees& entrees);

    // À appeler sans cesse, avec des entrées fraîches.
    Ordres avancer(const Entrees& entrees);

    // Faux si un défaut interdit la commande.
    bool commander(contrat::Commande commande);

    // Faux si l’écriture est refusée ; rien n’a alors changé.
    bool regler(const Ecriture* ecritures, size_t nombre);

    uint32_t lire(contrat::Lecture lecture) const;
    int64_t lire(contrat::Reglage reglage) const;

private:
    bool demarrer(Moteur sens);
    void constater();
    contrat::Etat etat_constate() const;

    Entrees entrees_;
    Reglages reglages_;
    Moteur moteur_ = Moteur::arret;
    bool horloge_a_regler_ = false;

    contrat::Etat etat_ = contrat::Etat::alarme;
    uint16_t verrouilles_ = 0;  // défauts que seul « acquitter » lève
    uint16_t defauts_ = 0;
    uint16_t compteur_evenements_ = 0;
    contrat::Defaut dernier_defaut_ = contrat::Defaut::aucun;
    uint32_t date_dernier_defaut_ = contrat::HORODATAGE_ABSENT;
};

}  // namespace thyra
