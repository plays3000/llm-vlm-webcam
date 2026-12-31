#!/bin/bash
set -eu
cd "$(dirname "$0")"
if ! command -v node >/dev/null && [ -s "$HOME/.nvm/nvm.sh" ]; then
    set +u
    . "$HOME/.nvm/nvm.sh"
    set -u
fi
exec node backend/dist/web.js --ssh
