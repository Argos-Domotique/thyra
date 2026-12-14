#!/usr/bin/env bash
# Compile le programme de la carte avec Docker seul. Résultat : programme/esp32/construit/.
set -euo pipefail
exec "$(dirname "${BASH_SOURCE[0]}")/idf.sh" idf.py -B construit -D SDKCONFIG=construit/sdkconfig build
