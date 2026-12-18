#!/usr/bin/env bash
# Lance une commande d’ESP-IDF dans son image Docker officielle, sans rien installer d’autre.
#   programme/esp32/idf.sh idf.py -B construit size
set -euo pipefail

# Le seul endroit de la version.
IMAGE=espressif/idf:v6.1.1

ici=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
depot=$(cd "$ici/../.." && pwd)

# OPTIONS_DOCKER : des options de plus pour « docker run » (essais dans l’émulateur).
# shellcheck disable=SC2086
exec docker run --rm ${OPTIONS_DOCKER:-} --user "$(id -u):$(id -g)" \
    --env HOME=/tmp --env IDF_GIT_SAFE_DIR='*' \
    --volume "$depot:/depot" --workdir /depot/programme/esp32 "$IMAGE" "$@"
