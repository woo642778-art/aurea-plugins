#!/bin/sh
# Compile and render every plugin under plugins/ with the offline previewer.
set -e
cd "$(dirname "$0")/.."
for d in plugins/*/*/; do
  python3 tools/preview.py "$d" --frames 2 --out "/tmp/$(basename "$d").png"
done
