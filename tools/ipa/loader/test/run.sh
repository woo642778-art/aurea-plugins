#!/bin/bash
# run.sh [loader|import]
# Host test of the loader logic. Needs clang, libgnustep-base-dev, gobjc, libzstd-dev and zstd.
set -e
cd "$(dirname "$0")"
w="${W:-$(mktemp -d)}"; [ -n "$W" ] || trap 'rm -rf "$w"' EXIT
inc="$(dirname "$(find /usr/lib/gcc -name objc.h | head -1)")/.."
flags="$(gnustep-config --objc-flags | tr ' ' '\n' | grep -E '^-(D|I)' | tr '\n' ' ')"
mkdir -p "$w/bin/BundledPlugins"
clang $SAN $flags -DAB_HOST_TEST -fobjc-runtime=gcc -fexceptions -fobjc-exceptions -fconstant-string-class=NSConstantString \
  -I"$inc" -w host.m ../AureaBundle.m ../Unpack.c -o "$w/bin/host" $(gnustep-config --base-libs) -L"$(dirname "$inc")" -L"$inc/.." -lobjc -lz -lzstd -lpthread
mkdir -p "$w/bin/BuiltInPlugins"
b="$w/bin/BuiltInPlugins"
pack() { (cd "$w/raw$1"; find . -type f | sed 's|^\./||' | while read -r f; do printf '%s\t%s\n' "$f" "$(stat -c %s "$f")"; cat "$f"; done) | zstd -q --stream-size="$( (cd "$w/raw$1"; find . -type f | sed 's|^\./||' | while read -r f; do printf '%s\t%s\n' "$f" "$(stat -c %s "$f")"; cat "$f"; done) | wc -c)" -f -o "$b/packs/$1.zst"; }
ship() {  # ship build id:version...; packs of five
  rm -rf "$b"/* "$w"/raw*; mkdir "$b/packs"; printf '%s\n' "$1" > "$b/index.tsv"; shift; local n=0 k
  for p; do k=$((n / 5)); n=$((n + 1)); mkdir -p "$w/raw$k/${p%:*}"; printf '{"id":"%s","version":"%s"}' "${p%:*}" "${p#*:}" > "$w/raw$k/${p%:*}/plugin.json"
    printf '%s\t%s\t4\t100000\t%s\n' "${p%:*}" "${p#*:}" $k >> "$b/index.tsv"; done
  for k in "$w"/raw*; do pack "${k##*raw}"; done; }
run() { echo "== $1"; shift; env APP="$w/bin" HOME="$w/home" GNUSTEP_USER_ROOT="$w/home/GNUstep" "$@" "$w/bin/host" 2>&1 || echo "exit $?"; }
fresh() { rm -rf "$w/home"; mkdir -p "$w/home/tmp"; }
if [ "$1" != import ]; then
docs="$w/home/Documents/Plugins"; lib="$w/home/Library/Application Support/AureaBundle"
show() { (cd "$docs"; for f in *; do [ -L "$f" ] && { [ -f "$f/plugin.json" ] && echo "$f -> ok" || echo "$f -> broken"; } || echo "$f folder $(cat "$f/plugin.json")"; done; ls "$lib" | tr '\n' ' '; echo) 2>&1; }
ten="$(for i in 0 1 2 3 4 5 6 7 8 9; do echo p.$i:1.0.0; done)"
fresh; ship A $ten; run "first start: all there, no question" ; show
rm "$docs/p.3"; run "p.3 removed in AUREA stays removed"; show
mv "$w/bin" "$w/bin2"; run2() { echo "== $1"; shift; env APP="$w/bin2" HOME="$w/home" GNUSTEP_USER_ROOT="$w/home/GNUstep" "$@" "$w/bin2/host" 2>&1 || echo "exit $?"; }
run2 "the app moved to another folder (update)"; show; mv "$w/bin2" "$w/bin"
run "AUREA dies while loading" DIE=1; run "then half of them, with an explanation" ; show
run "turned on again: all of them"; show
ship B $ten p.new:1.0.0; run "another IPA: all again"; show
ship C p.0:1.0.0; run "an IPA without most of them"; show
fresh; mkdir -p "$docs/p.0" "$docs/p.1" "$docs/p.2" "$lib"; for i in 0 1 2; do echo "{\"id\":\"p.$i\",\"version\":\"1.0.$((i * 9))\"}" > "$docs/p.$i/plugin.json"; done
cat > "$lib/state.plist" <<'P'
<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict><key>done</key><dict><key>p.0</key><string>installed</string><key>p.1</key><string>installed</string><key>p.2</key><string>present</string></dict></dict></plist>
P
ship D p.0:1.0.1 p.1:1.0.1 p.2:1.0.1 p.3:1.0.1; run "after the older loader: p.0 replaced, p.1 is newer, p.2 is the user's"; show
fresh; ship S p.0:1.0.0 p.1:1.0.0; echo pic > "$w/bin/pic.png"; mkdir "$w/raw0/p.1/t"; echo own > "$w/raw0/p.1/t/own.txt"; pack 0
printf 'p.1\ttex.png\tpic.png\np.1\tt/a.png\tpic.png\np.1\tu/b.png\tpic.png\n' > "$b/shared.tsv"
run "p.1 uses pictures of the app"; show; (cd "$docs/p.1"; ls; cat tex.png t/own.txt t/a.png u/b.png)
mv "$w/bin" "$w/bin2"; run2 "and after an update"; cat "$docs/p.1/tex.png" "$docs/p.1/plugin.json"; echo; mv "$w/bin2" "$w/bin"
fresh; ship T $ten; run "no time to unpack: AUREA starts anyway" UNPACK_WAIT=0; show; run "the next start has all"; show
fresh; mv "$b/packs/1.zst" "$w/away"; head -c 60 "$w/away" > "$b/packs/1.zst"; run "a pack that cannot be unpacked"; show; mv "$w/away" "$b/packs/1.zst"; run "later it can"; show; ls -A "$lib/packs" "$lib/packs/T"
ship U $ten; run "another IPA: its own files"; show; sleep 1; ls -A "$lib/packs"
fresh; ship E $ten; run "a device with 3 GB" MEMORY=2900000000; run "says it once" MEMORY=2900000000; show
fresh; run "safe mode" SAFE=1
fi
[ "$1" = loader ] && exit 0

# ---- import: real packages, packs and other formats, converted by convert.js in node ----
cat ../convert/{core,isf,glsl,pixelbender,lut,dctl,main}.js > "$w/convert.js"
export CONVERT_JS="$w/convert.js" NODE_CONVERT="$PWD/convert.mjs" PACKAGE_ID="$PWD/package_id.py" PACKAGES=1 KEEP="${KEEP:-$w/keep}"
mkdir -p "$KEEP" "$w/pick"; rm -rf "$w/bin/BuiltInPlugins"
python3 import_files.py "$w/pick"
one() { mkdir -p "$w/h/$1/tmp"; env APP="$w/bin" HOME="$w/h/$1" GNUSTEP_USER_ROOT="$w/h/$1/GNUstep" PICK="$w/pick/$1" WAIT=4 "$w/bin/host" > "$w/h/$1.log" 2>&1 || echo "exit $?" >> "$w/h/$1.log"; }
export w; export -f one
ls "$w/pick" | xargs -d '\n' -P 4 -I{} bash -c 'one "$1"' _ {}
for f in "$w"/pick/*; do echo "== pick ${f##*/}"; cat "$w/h/${f##*/}.log"; done
fresh; mkdir -p "$w/home/Documents/PluginInbox"; cp "$w"/pick/* "$w/home/Documents/PluginInbox/"
run "PluginInbox with all of them" WAIT=12; (cd "$w/home/Documents/PluginInbox"; find . -type f | sort; cat Result.txt)
