// Les décisions de la porte (ADR 0006). Rien ici ne touche à un composant : la
// porte reçoit ce que ses pilotes lisent, et rend ce qu’ils doivent faire.
#pragma once

#include <cstddef>
#include <cstdint>
#include <optional>

#include "contrat.h"
#include "reglages.h"

namespace thyra {

struct Entrees {
    uint64_t temps_ms;   // depuis la mise sous tension ; ne recule jamais, contrairement à l’heure
    uint32_t heure_utc;  // l’horloge de la porte, en secondes depuis 1970
    bool capteur_ouverte;
    bool capteur_fermee;
    bool debrayee;  // le contact du levier
    int32_t codeur_um;  // chemin du vantail d’après le codeur, croissant vers « ouverte », origine quelconque
    uint16_t courant_ma;
    uint16_t tension_reserve_mv;
    uint8_t adresse;  // les micro-interrupteurs, valeur + 1
};

// Une course normale, d’un capteur à l’autre.
struct Course {
    int32_t longueur_um;
    uint32_t duree_ms;
};

enum class Moteur : uint8_t { arret, ouvrir, fermer };

struct Ordres {
    Moteur moteur;
    bool regler_horloge;  // écrire heure_utc dans l’horloge
    uint32_t heure_utc;
};

class Porte {
public:
    Porte(const Entrees& entrees, const Course& course);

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
    void lancer(Moteur sens);
    void arreter();
    void arreter_en_defaut(contrat::Defaut defaut);
    void situer();
    void surveiller();
    bool arrive() const;
    bool au_bout() const;
    bool retenu();
    void constater();
    contrat::Etat etat_constate() const;

    Entrees entrees_;
    const Course course_;
    Reglages reglages_;
    Moteur moteur_ = Moteur::arret;

    // Une fermeture commandée va jusqu’à « fermée » en plusieurs essais s’il le faut.
    enum class Reprise : uint8_t { aucune, recul, attente };
    Reprise reprise_ = Reprise::aucune;
    uint8_t obstacles_ = 0;  // rencontrés par cette fermeture
    uint64_t attente_depuis_ms_ = 0;

    // Le mouvement en cours, pour voir si quelque chose retient le vantail.
    uint64_t depart_ms_ = 0;
    uint64_t courant_normal_ms_ = 0;  // la dernière fois qu’il l’était
    uint64_t fenetre_ms_ = 0;
    int32_t fenetre_codeur_um_ = 0;

    // Ce que dit le codeur quand la porte est fermée ; inconnu tant qu’aucun
    // capteur n’a vu le vantail depuis la mise sous tension ou le débrayage.
    std::optional<int32_t> codeur_fermee_um_;

    bool horloge_a_regler_ = false;

    contrat::Etat etat_ = contrat::Etat::alarme;
    uint16_t verrouilles_ = 0;  // défauts que seul « acquitter » lève
    uint16_t defauts_ = 0;
    uint16_t compteur_evenements_ = 0;
    contrat::Defaut dernier_defaut_ = contrat::Defaut::aucun;
    uint32_t date_dernier_defaut_ = contrat::HORODATAGE_ABSENT;
};

}  // namespace thyra
