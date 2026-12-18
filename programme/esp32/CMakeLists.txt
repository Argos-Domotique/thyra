# Le programme de la carte (ESP32-S3), avec ESP-IDF. Se compile par ./compiler.sh.
cmake_minimum_required(VERSION 3.22)

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
# Rien que ce dont « main » a besoin : ni Wi-Fi ni Bluetooth dans le programme.
idf_build_set_property(MINIMAL_BUILD ON)
project(thyra)
