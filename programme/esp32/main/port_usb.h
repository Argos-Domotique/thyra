// Le port série de la prise USB (UART0) : la carte y écrit son journal, et la
// page du site y règle la porte.
#pragma once

#include <cstddef>

#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "porte.h"
#include "usb.h"

namespace thyra::carte {

class PortUsb {
public:
    PortUsb();

    // À appeler à chaque tour : répond à la demande arrivée, s’il y en a une.
    void servir(Porte& porte);

private:
    struct Ligne {
        char caracteres[usb::LIGNE_MAX];
        size_t longueur;
    };

    // Le port a sa tâche : écouter et écrire attendent, la porte non.
    static void ecouter(void* port);

    QueueHandle_t demandes_ = nullptr;
    QueueHandle_t reponses_ = nullptr;
    usb::Demande recue_;  // à la tâche du port
    Ligne a_ecrire_{};
    usb::Demande traitee_;  // à celle de la porte
    Ligne rendue_{};
};

}  // namespace thyra::carte
