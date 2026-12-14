// Les décisions de la porte (ADR 0006). Rien ici ne touche à un composant : la
// porte reçoit ce que ses pilotes lisent, et rend ce qu’ils doivent faire.
#pragma once

#include <cstddef>
#include <cstdint>
#include <optional>

#include "apprentissage.h"
#include "bouton.h"
#include "contrat.h"
#include "echanges.h"
#include "mouvement.h"
#include "reglages.h"

namespace thyra {

class Porte {
public:
    Porte(const Entrees& entrees, const Memoire& memoire);

    // À appeler sans cesse, avec des entrées fraîches.
    Ordres avancer(const Entrees& entrees);

    // Faux si un défaut interdit la commande.
    bool commander(contrat::Commande commande);

    // Faux si l’écriture est refusée ; rien n’a alors changé.
    bool regler(const Ecriture* ecritures, size_t nombre);

    uint32_t lire(contrat::Lecture lecture) const;
    int64_t lire(contrat::Reglage reglage) const;

    // À garder quand Ordres::memoriser le demande, et à rendre au redémarrage.
    const Memoire& memoire() const { return memoire_; }

private:
    enum class Moteur : uint8_t { arret, ouvrir, fermer };

    void obeir(Geste geste);
    void obeir_a_l_appui_court();
    void oublier();
    void apprendre();
    bool demarrer(Moteur sens);
    void lancer(Moteur sens);
    void immobiliser();
    void arreter();
    void arreter_en_defaut(contrat::Defaut defaut);
    void situer();
    void surveiller();
    int32_t chemin_um() const;
    bool arrive() const;
    bool au_bout() const;
    void constater();
    contrat::Etat etat_constate() const;

    Entrees entrees_;
    Memoire memoire_;
    bool a_memoriser_ = false;
    Bouton bouton_;

    std::optional<Apprentissage> apprentissage_;  // en cours ; le reste du mouvement est alors à l’arrêt

    Moteur moteur_ = Moteur::arret;
    Mouvement mouvement_;
    Moteur dernier_sens_ = Moteur::fermer;  // inconnu à la mise sous tension : l’appui court ouvrira

    // Une fermeture commandée va jusqu’à « fermée » en plusieurs essais s’il le faut.
    enum class Reprise : uint8_t { aucune, recul, attente };
    Reprise reprise_ = Reprise::aucune;
    uint8_t obstacles_ = 0;  // rencontrés par cette fermeture
    uint64_t attente_depuis_ms_ = 0;

    // chemin_um() quand la porte est fermée ; inconnu tant qu’aucun
    // capteur n’a vu le vantail depuis la mise sous tension ou le débrayage.
    std::optional<int32_t> chemin_ferme_um_;

    bool horloge_a_regler_ = false;

    contrat::Etat etat_ = contrat::Etat::alarme;
    uint16_t verrouilles_ = 0;  // défauts que seul « acquitter » lève
    uint16_t defauts_ = 0;
    uint16_t compteur_evenements_ = 0;
    contrat::Defaut dernier_defaut_ = contrat::Defaut::aucun;
    uint32_t date_dernier_defaut_ = contrat::HORODATAGE_ABSENT;
};

}  // namespace thyra
