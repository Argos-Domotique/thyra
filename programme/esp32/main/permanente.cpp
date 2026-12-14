#include "permanente.h"

#include <memory>
#include <new>

#include "esp_log.h"
#include "memoire.h"
#include "nvs_flash.h"

namespace thyra::carte {

namespace {

constexpr char JOURNAL[] = "memoire";
constexpr char PARTITION[] = "memoire";  // partitions.csv
constexpr char ESPACE[] = "porte";
constexpr char CLE[] = "memoire";

}  // namespace

// Une mémoire morte ne redémarre pas la carte en boucle : la porte est alors à
// apprendre, donc immobile, et le dit.
Permanente::Permanente() {
    esp_err_t erreur = nvs_flash_init_partition(PARTITION);
    if (erreur == ESP_ERR_NVS_NO_FREE_PAGES || erreur == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_LOGE(JOURNAL, "illisible (%s) : effacée", esp_err_to_name(erreur));
        nvs_flash_erase_partition(PARTITION);
        erreur = nvs_flash_init_partition(PARTITION);
    }
    if (erreur == ESP_OK) erreur = nvs_open_from_partition(PARTITION, ESPACE, NVS_READWRITE, &nvs_);
    ouverte_ = erreur == ESP_OK;
    if (!ouverte_) ESP_LOGE(JOURNAL, "inaccessible : %s", esp_err_to_name(erreur));
}

Memoire Permanente::relire() const {
    size_t longueur = 0;
    if (!ouverte_ || nvs_get_blob(nvs_, CLE, nullptr, &longueur) != ESP_OK) return {};
    // Gardée par un programme plus récent, elle peut dépasser memoire::TAILLE_MAX.
    const std::unique_ptr<uint8_t[]> octets(new (std::nothrow) uint8_t[longueur]);
    if (!octets || nvs_get_blob(nvs_, CLE, octets.get(), &longueur) != ESP_OK) return {};
    return memoire::relire(octets.get(), longueur);
}

bool Permanente::garder(const Memoire& memoire) {
    uint8_t octets[memoire::TAILLE_MAX];
    const size_t longueur = memoire::ecrire(memoire, octets);
    esp_err_t erreur = ouverte_ ? nvs_set_blob(nvs_, CLE, octets, longueur) : ESP_ERR_NVS_INVALID_HANDLE;
    if (erreur == ESP_OK) erreur = nvs_commit(nvs_);
    if (erreur != ESP_OK) ESP_LOGE(JOURNAL, "pas gardée : %s", esp_err_to_name(erreur));
    return erreur == ESP_OK;
}

}  // namespace thyra::carte
