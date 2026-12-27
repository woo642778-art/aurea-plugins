#!/bin/sh
# Apply the host-extension patches to a clean AbsentMotion v5.7.1 checkout.
# Usage: sh host/apply.sh [upstream-dir]
#   upstream-dir defaults to ./upstream; cloned if missing.
# Patches apply in filename order (0001 host extension, 0002 flare
# elements/textures, ...); each is checked before it is applied.
set -eu
HERE="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
UPSTREAM="${1:-upstream}"
if [ ! -d "$UPSTREAM/.git" ]; then
    git clone --branch v5.7.1 --depth 1 \
        https://github.com/Comett1225/AbsentMotion.git "$UPSTREAM"
fi
cd "$UPSTREAM"
for patch in "$HERE"/patches/*.patch; do
    git apply --check "$patch"
    git apply "$patch"
    echo "applied $(basename "$patch")"
done
echo "host extension applied to $UPSTREAM"
git diff --stat
