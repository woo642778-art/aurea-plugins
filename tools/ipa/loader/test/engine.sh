#!/bin/bash
# engine.sh REQUEST.json...
# Runs the video downloader (PyCore.c, ab_dl.py, containers.py) on Linux.
# BUNDLE: folder with PythonLib and PythonApp as build_ipa.py writes them, MODULES: the C modules of LIBPYTHON,
# LIBPYTHON: libpython3.14.so, LIBJSC: libjavascriptcoregtk, WORK: an empty folder
set -e
cd "$(dirname "$0")"
bin="$(mktemp)"; trap 'rm -f "$bin"' EXIT
cc -DAB_HOST_TEST engine.c ../PyCore.c -o "$bin" -lpthread -ldl
"$bin" "$@"
