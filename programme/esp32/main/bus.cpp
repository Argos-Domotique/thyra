#include "bus.h"

#include <algorithm>

#include "broches.h"
#include "contrat.h"
#include "driver/uart.h"
#include "esp_check.h"
#include "freertos/task.h"

namespace thyra::carte {

namespace {

constexpr uart_port_t PORT = UART_NUM_1;
// Une trame finit au silence de 3,5 caractères ; le port les compte entiers.
constexpr uint8_t SILENCE_CARACTERES = 4;
constexpr int TAMPON = 2 * modbus::TRAME_MAX;
constexpr int EVENEMENTS = 16;
constexpr UBaseType_t PRIORITE = 5;  // sous celle de la porte

}  // namespace

Bus::Bus()
    : demandes_(xQueueCreate(1, sizeof(Trame))), reponses_(xQueueCreate(1, sizeof(Trame))) {
    ESP_ERROR_CHECK(demandes_ && reponses_ ? ESP_OK : ESP_ERR_NO_MEM);
    ESP_ERROR_CHECK(uart_driver_install(PORT, TAMPON, TAMPON, EVENEMENTS, &evenements_, 0));
    uart_config_t c{};
    c.baud_rate = contrat::VITESSE_BAUDS;
    c.data_bits = UART_DATA_8_BITS;
    c.parity = UART_PARITY_EVEN;
    c.stop_bits = UART_STOP_BITS_1;
    c.flow_ctrl = UART_HW_FLOWCTRL_DISABLE;
    c.source_clk = UART_SCLK_DEFAULT;
    ESP_ERROR_CHECK(uart_param_config(PORT, &c));
    // Le module RS-485 change de sens tout seul.
    ESP_ERROR_CHECK(uart_set_pin(PORT, broches::RS485_TX, broches::RS485_RX, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE));
    ESP_ERROR_CHECK(uart_set_rx_timeout(PORT, SILENCE_CARACTERES));
    // Même quand la trame finit juste avec le tampon du port.
    uart_set_always_rx_timeout(PORT, true);
    const BaseType_t creee = xTaskCreate(ecouter, "bus", 4096, this, PRIORITE, nullptr);
    ESP_ERROR_CHECK(creee == pdPASS ? ESP_OK : ESP_ERR_NO_MEM);
}

void Bus::servir(Porte& porte) {
    if (xQueueReceive(demandes_, &echangee_, 0) != pdTRUE) return;
    uint8_t reponse[modbus::TRAME_MAX];
    echangee_.longueur = modbus::repondre(porte, echangee_.octets, echangee_.longueur, reponse);
    std::copy_n(reponse, echangee_.longueur, echangee_.octets);
    xQueueSend(reponses_, &echangee_, 0);  // toujours libre : la tâche du port attend cette réponse
}

void Bus::ecouter(void* bus) {
    Bus& b = *static_cast<Bus*>(bus);
    for (;;) {
        if (!b.recevoir(b.recue_)) continue;
        xQueueSend(b.demandes_, &b.recue_, portMAX_DELAY);
        xQueueReceive(b.reponses_, &b.recue_, portMAX_DELAY);
        if (b.recue_.longueur > 0) b.emettre(b.recue_);
    }
}

// Attend une trame entière, jusqu’au silence qui la finit.
bool Bus::recevoir(Trame& trame) {
    trame.longueur = 0;
    bool entiere = true;
    for (;;) {
        uart_event_t evenement;
        xQueueReceive(evenements_, &evenement, portMAX_DELAY);
        if (evenement.type == UART_FIFO_OVF || evenement.type == UART_BUFFER_FULL) {
            uart_flush_input(PORT);
            xQueueReset(evenements_);
            return false;
        }
        if (evenement.type != UART_DATA) continue;  // une erreur de parité se verra au CRC
        for (size_t reste = evenement.size; reste > 0;) {
            uint8_t perdus[32];
            const size_t place = sizeof trame.octets - trame.longueur;
            entiere = entiere && reste <= place;
            uint8_t* ou = entiere ? trame.octets + trame.longueur : perdus;
            const size_t voulus = entiere ? reste : std::min(reste, sizeof perdus);
            const int lus = uart_read_bytes(PORT, ou, voulus, 0);
            if (lus <= 0) break;
            if (entiere) trame.longueur += static_cast<size_t>(lus);
            reste -= static_cast<size_t>(lus);
        }
        if (evenement.timeout_flag) return entiere && trame.longueur > 0;
    }
}

void Bus::emettre(const Trame& trame) {
    uart_write_bytes(PORT, trame.octets, trame.longueur);
    uart_wait_tx_done(PORT, portMAX_DELAY);
    // Selon le module, la porte peut s’entendre elle-même : une réponse à une
    // écriture est le double de sa demande, et se répondrait sans fin.
    uart_flush_input(PORT);
    xQueueReset(evenements_);
}

}  // namespace thyra::carte
