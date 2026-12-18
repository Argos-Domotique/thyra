// Le bus RS-485 : découpe les trames Modbus RTU et rend les réponses de la porte.
#pragma once

#include <cstddef>
#include <cstdint>

#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "modbus.h"
#include "porte.h"

namespace thyra::carte {

class Bus {
public:
    Bus();

    // À appeler à chaque tour : répond à la trame arrivée, s’il y en a une.
    void servir(Porte& porte);

private:
    struct Trame {
        uint8_t octets[modbus::TRAME_MAX];
        size_t longueur;
    };

    // Le port a sa tâche : écouter et émettre attendent, la porte non.
    static void ecouter(void* bus);
    bool recevoir(Trame& trame);  // faux si rien n’en est à garder
    void emettre(const Trame& trame);

    QueueHandle_t evenements_ = nullptr;
    QueueHandle_t demandes_ = nullptr;
    QueueHandle_t reponses_ = nullptr;
    Trame recue_{};    // à la tâche du port
    Trame echangee_{};  // à celle de la porte
};

}  // namespace thyra::carte
