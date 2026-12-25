#!/bin/bash
# run.sh [loader|import|slow]
# Host test of the loader logic. Needs clang, libgnustep-base-dev and gobjc.
set -e
cd "$(dirname "$0")"
w="${W:-$(mktemp -d)}"; [ -n "$W" ] || trap 'rm -rf "$w"' EXIT
inc="$(dirname "$(find /usr/lib/gcc -name objc.h | head -1)")/.."
flags="$(gnustep-config --objc-flags | tr ' ' '\n' | grep -E '^-(D|I)' | tr '\n' ' ')"
mkdir -p "$w/bin/BundledPlugins"
clang $SAN $flags -DAB_HOST_TEST -DAB_BATCH=20 -fobjc-runtime=gcc -fexceptions -fobjc-exceptions -fconstant-string-class=NSConstantString \
  -I"$inc" -w host.m ../AureaBundle.m -o "$w/bin/host" $(gnustep-config --base-libs) -L"$(dirname "$inc")" -L"$inc/.." -lobjc -lz -lpthread
python3 - "$w/bin/BundledPlugins" <<'P'
import json,sys
ids=[f"p.{i:02d}" for i in range(26)]+["p.x.bad","p.y.throw"]
for i in ids: open(f"{sys.argv[1]}/{i}.aureaplugin","w").write(i)
json.dump([[i,i+".aureaplugin"] for i in ids],open(sys.argv[1]+"/index.json","w"))
P
run() { echo "== $1"; shift; env APP="$w/bin" HOME="$w/home" GNUSTEP_USER_ROOT="$w/home/GNUstep" "$@" "$w/bin/host" 2>&1 || echo "exit $?"; }
fresh() { rm -rf "$w/home"; mkdir -p "$w/home/tmp"; }
if [ "$1" != import ]; then
fresh; run "later" LATER=1; run "safe mode" SAFE=1
run "first batch of 20, app leaves the screen at the 5th" BACKGROUND=1 WAIT=3
run "second batch: 6 left + 2 failing" A=1
docs="$w/home/Documents/Plugins"; rm -r "$docs/p.03"
run "failing ones get one retry; removed plugin stays removed" A=1
run "nothing left" A=1
fresh; for i in 1 2; do run "crash $i on p.02" CRASH=p.02; done
run "p.02 is now skipped" CRASH=p.02
fi
[ "$1" = loader ] && exit 0

# ---- import: real packages, packs and other formats, converted by convert.js in node ----
cat ../convert/{core,isf,glsl,pixelbender,lut,dctl,main}.js > "$w/convert.js"
export CONVERT_JS="$w/convert.js" NODE_CONVERT="$PWD/convert.mjs" PACKAGE_ID="$PWD/package_id.py" PACKAGES=1 KEEP="${KEEP:-$w/keep}"
mkdir -p "$KEEP" "$w/pick"; echo '[]' > "$w/bin/BundledPlugins/index.json"
python3 import_files.py "$w/pick"
one() { mkdir -p "$w/h/$1/tmp"; env APP="$w/bin" HOME="$w/h/$1" GNUSTEP_USER_ROOT="$w/h/$1/GNUstep" PICK="$w/pick/$1" WAIT=4 "$w/bin/host" > "$w/h/$1.log" 2>&1 || echo "exit $?" >> "$w/h/$1.log"; }
export w; export -f one
ls "$w/pick" | xargs -d '\n' -P 4 -I{} bash -c 'one "$1"' _ {}
for f in "$w"/pick/*; do echo "== pick ${f##*/}"; cat "$w/h/${f##*/}.log"; done
fresh; mkdir -p "$w/home/Documents/PluginInbox"; cp "$w"/pick/* "$w/home/Documents/PluginInbox/"
run "PluginInbox with all of them" WAIT=12; (cd "$w/home/Documents/PluginInbox"; find . -type f | sort; cat Result.txt)
[ "$1" = slow ] && { fresh; run "slow start" SLOW=1; } || true
