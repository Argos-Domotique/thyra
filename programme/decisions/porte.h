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
#include "soleil.h"

namespace thyra {

class Porte {
public:
    Porte(const Entrees& entrees, const Memoire& memoire);

    // À appeler sans cesse, avec des entrées fraîches.
    Ordres avancer(const Entrees& entrees);

    // Une trame valide, adressée à la porte, vient d’arriver d’un contrôleur.
    void entendre_le_controleur();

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
    enum class Auteur : uint8_t { quelqu_un, la_porte };  // quelqu’un : le bouton ou le contrôleur
    bool demarrer(Moteur sens, Auteur auteur = Auteur::quelqu_un);
    void lancer(Moteur sens);
    void immobiliser();
    void arreter();
    void arreter_en_defaut(contrat::Defaut defaut);
    void situer();
    void surveiller();
    int32_t chemin_um() const;
    bool arrive() const;
    bool au_bout() const;
    bool contact_perdu() const;
    void suivre_l_alimentation();
    void agir_seule();
    void garder_fermee_seule(bool seule);
    bool occupee() const;
    void dormir_ou_veiller();
    void constater();
    contrat::Etat etat_constate() const;
    contrat::Etat etat_au_repos() const;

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

    uint64_t derniere_trame_ms_;  // ou le retour du courant : le contrôleur a le délai pour se manifester

    // Sans contact ou en coupure, la porte n’agit qu’aux changements, et une
    // fois : elle ne défait pas ce qu’une main a fait entre-temps.
    enum class Raison : uint8_t { aucune, nuit, tout_de_suite };
    Soleil soleil_;
    std::optional<bool> nuit_;  // inconnu si la porte n’a pas à le savoir, ou vient d’être réglée
    Raison raison_de_fermer_ = Raison::aucune;
    Moteur a_faire_ = Moteur::arret;  // décidé, mais un défaut ou un appui en cours l’empêche encore
    bool ferme_seule_ = false;  // la fermeture en cours est une décision de la porte

    bool sur_reserve_ = false;
    bool courant_revenu_ = true;  // et la porte n’a pas encore regardé si une ouverture a été manquée
    bool dort_ = false;
    uint64_t derniere_activite_ms_;
    std::optional<uint32_t> crepuscule_utc_;  // celui qui réveillera la porte

    bool horloge_a_regler_ = false;

    contrat::Etat etat_ = contrat::Etat::alarme;
    uint16_t verrouilles_ = 0;  // défauts que seul « acquitter » lève
    uint16_t defauts_ = 0;
    uint16_t compteur_evenements_ = 0;
    contrat::Defaut dernier_defaut_ = contrat::Defaut::aucun;
    uint32_t date_dernier_defaut_ = contrat::HORODATAGE_ABSENT;
};

}  // namespace thyra
