#!/usr/bin/env bash
# Compile le programme de la carte avec Docker seul. Résultat : programme/esp32/construit/.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
# Un sdkconfig déjà là l’emporterait sur des réglages plus récents.
if [ sdkconfig.defaults -nt construit/sdkconfig ]; then rm -f construit/sdkconfig; fi
exec ./idf.sh idf.py -B construit -D SDKCONFIG=construit/sdkconfig build
