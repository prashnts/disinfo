#!/usr/bin/env bash
# dipanel to the limn Pi: copies libs/discore + libs/dipanel to ~/dipanel, then runs install.sh there.
#   libs/dipanel/deploy/deploy.sh [user@host]       # SSH options from $DIPANEL_SSH
set -euo pipefail
HOST=${1:-${DIPANEL_HOST:?usage: deploy.sh pi@<limn-pi> (or set DIPANEL_HOST)}}
SSH=${DIPANEL_SSH:-ssh}
LIBS=$(cd "$(dirname "$0")/../.." && pwd)
for lib in discore dipanel; do
    rsync -rlt --delete --exclude __pycache__ --exclude .venv --exclude '*.egg-info' --exclude .pytest_cache \
        -e "$SSH" "$LIBS/$lib/" "$HOST:dipanel/$lib/"
done
$SSH "$HOST" '~/dipanel/dipanel/deploy/install.sh'
