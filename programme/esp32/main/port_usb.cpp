#include "port_usb.h"

#include <cstdio>
#include <unistd.h>

#include "driver/uart.h"
#include "esp_check.h"
#include "freertos/task.h"

namespace thyra::carte {

namespace {

// Celui de la console, à la vitesse qu’elle lui donne (115 200 bauds, 8N1).
constexpr uart_port_t PORT = UART_NUM_0;
constexpr int TAMPON = 2 * usb::LIGNE_MAX;
constexpr UBaseType_t PRIORITE = 4;  // sous celles de la porte et de son bus

}  // namespace

PortUsb::PortUsb()
    : demandes_(xQueueCreate(1, sizeof(usb::Demande))), reponses_(xQueueCreate(1, sizeof(Ligne))) {
    ESP_ERROR_CHECK(demandes_ && reponses_ ? ESP_OK : ESP_ERR_NO_MEM);
    // Pour lire seulement : la console garde sa façon d’écrire, qui marche encore pendant une panne.
    ESP_ERROR_CHECK(uart_driver_install(PORT, TAMPON, 0, 0, nullptr, 0));
    const BaseType_t creee = xTaskCreate(ecouter, "usb", 4096, this, PRIORITE, nullptr);
    ESP_ERROR_CHECK(creee == pdPASS ? ESP_OK : ESP_ERR_NO_MEM);
}

void PortUsb::servir(Porte& porte) {
    if (xQueueReceive(demandes_, &traitee_, 0) != pdTRUE) return;
    rendue_.longueur = traitee_.repondre(porte, rendue_.caracteres);
    xQueueSend(reponses_, &rendue_, 0);  // toujours libre : la tâche du port attend cette réponse
}

void PortUsb::ecouter(void* port) {
    PortUsb& p = *static_cast<PortUsb*>(port);
    for (;;) {
        char caractere;
        if (uart_read_bytes(PORT, &caractere, 1, portMAX_DELAY) != 1) continue;
        if (!p.recue_.ajouter(caractere)) continue;
        xQueueSend(p.demandes_, &p.recue_, portMAX_DELAY);
        xQueueReceive(p.reponses_, &p.a_ecrire_, portMAX_DELAY);
        // D’un seul « write » vers la console : aucune ligne du journal ne s’y glisse.
        // La console ajoute elle-même le retour chariot devant la fin de ligne.
        if (p.a_ecrire_.longueur > 0) write(fileno(stdout), p.a_ecrire_.caracteres, p.a_ecrire_.longueur);
    }
}

}  // namespace thyra::carte
