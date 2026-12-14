# Les décisions, les mêmes que sur l’ordinateur, et les pilotes de la carte.
file(GLOB decisions "../../decisions/*.cpp")

idf_component_register(
    SRCS ${decisions} "bus.cpp" "capteurs.cpp" "codeur.cpp" "horloge.cpp" "i2c.cpp" "led.cpp" "mesures.cpp"
         "moteur.cpp" "permanente.cpp" "port_usb.cpp" "principal.cpp" "sommeil.cpp"
    INCLUDE_DIRS "." "../../decisions"
    PRIV_REQUIRES esp_driver_gpio esp_driver_i2c esp_driver_ledc esp_driver_pcnt esp_driver_uart
                  esp_hal_gpio esp_hw_support esp_system esp_timer nvs_flash)

target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra)
# Une panne du programme passe d’abord par moteur.cpp, qui arrête le moteur.
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_panic_handler")
