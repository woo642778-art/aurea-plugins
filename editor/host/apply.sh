#!/bin/sh
# Apply the host-extension patch to a clean AbsentMotion v5.7.1 checkout.
# Usage: sh host/apply.sh [upstream-dir]
#   upstream-dir defaults to ./upstream; cloned if missing.
set -eu
HERE="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
UPSTREAM="${1:-upstream}"
if [ ! -d "$UPSTREAM/.git" ]; then
    git clone --branch v5.7.1 --depth 1 \
        https://github.com/Comett1225/AbsentMotion.git "$UPSTREAM"
fi
cd "$UPSTREAM"
git apply --check "$HERE/patches/0001-host-extension.patch"
git apply "$HERE/patches/0001-host-extension.patch"
echo "host extension applied to $UPSTREAM"
git diff --stat
