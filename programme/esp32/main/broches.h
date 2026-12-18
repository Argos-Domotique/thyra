// Généré depuis electronique/carte.py, la source du schéma, par « python3 programme/generer.py » :
// ne pas retoucher.
#pragma once

#include "soc/gpio_num.h"

namespace thyra::broches {

inline constexpr gpio_num_t ALIM_PERIPH = GPIO_NUM_1;  // Coupe le 3,3 V du codeur et du RS-485 pendant la veille (actif bas)
inline constexpr gpio_num_t PRESENCE_12V = GPIO_NUM_2;  // Détection de coupure du 12 V (ADC1, réveil au retour du courant)
inline constexpr gpio_num_t CAPTEUR_FERMEE = GPIO_NUM_4;  // Capteur reed « fermée » (rappel et filtre)
inline constexpr gpio_num_t CAPTEUR_OUVERTE = GPIO_NUM_5;  // Capteur reed « ouverte » (rappel et filtre)
inline constexpr gpio_num_t DEBRAYEE = GPIO_NUM_6;  // Contact « débrayée » (rappel et filtre)
inline constexpr gpio_num_t BOUTON = GPIO_NUM_7;  // Bouton local (rappel et filtre, réveil)
inline constexpr gpio_num_t I2C_SDA = GPIO_NUM_8;  // I²C : INA219 (0x40) et DS3231 (0x68)
inline constexpr gpio_num_t I2C_SCL = GPIO_NUM_9;  // I²C : horloge du bus
inline constexpr gpio_num_t RTC_ALARME = GPIO_NUM_10;  // Alarme du DS3231 (SQW, rappel interne, réveil au crépuscule)
inline constexpr gpio_num_t CODEUR_A = GPIO_NUM_11;  // Codeur à effet Hall, voie A (compteur PCNT)
inline constexpr gpio_num_t CODEUR_B = GPIO_NUM_12;  // Codeur à effet Hall, voie B
inline constexpr gpio_num_t MOTEUR_IN1 = GPIO_NUM_13;  // DRV8871 IN1 (MLI)
inline constexpr gpio_num_t MOTEUR_IN2 = GPIO_NUM_14;  // DRV8871 IN2 (MLI)
inline constexpr gpio_num_t LED_ROUGE = GPIO_NUM_15;  // LED tricolore, rouge
inline constexpr gpio_num_t LED_VERTE = GPIO_NUM_16;  // LED tricolore, verte
inline constexpr gpio_num_t LED_BLEUE = GPIO_NUM_21;  // LED tricolore, bleue
inline constexpr gpio_num_t RS485_TX = GPIO_NUM_17;  // UART1 TX vers le TXD du RS-485
inline constexpr gpio_num_t RS485_RX = GPIO_NUM_18;  // UART1 RX depuis le RXD du RS-485
inline constexpr gpio_num_t ADRESSE_0 = GPIO_NUM_39;  // Micro-interrupteur d’adresse 1 (rappel interne)
inline constexpr gpio_num_t ADRESSE_1 = GPIO_NUM_40;  // Micro-interrupteur d’adresse 2 (rappel interne)
inline constexpr gpio_num_t ADRESSE_2 = GPIO_NUM_41;  // Micro-interrupteur d’adresse 3 (rappel interne)
inline constexpr gpio_num_t ADRESSE_3 = GPIO_NUM_42;  // Micro-interrupteur d’adresse 4 (rappel interne)

}  // namespace thyra::broches
