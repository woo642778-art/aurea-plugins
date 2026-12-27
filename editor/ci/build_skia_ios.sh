#!/bin/sh
# Build Skia for iphoneos arm64 for the AbsentMotion-based editor.
# Called from .github/workflows/editor-ios.yml; kept in the repo (not
# inline in the workflow) so fixes can be pushed without the workflows
# permission. Run from the repository root after cloning upstream/.
set -ex
cd upstream
command -v ninja >/dev/null 2>&1 || brew install ninja
command -v cmake >/dev/null 2>&1 || brew install cmake
SKIA=third_party/skia
COMMIT=95ee33d7ec7791ab9c071675710a14fe6408ae4f
if [ ! -d "$SKIA/.git" ]; then
  rm -rf "$SKIA"
  git init -q "$SKIA"
  git -C "$SKIA" remote add origin https://skia.googlesource.com/skia
  git -C "$SKIA" fetch -q --depth 1 origin "$COMMIT"
  git -C "$SKIA" checkout -q FETCH_HEAD
fi
python3 tools/skia_sync.py "$SKIA"
for p in tools/skia-patches/*.patch; do
  if git -C "$SKIA" apply --check "$GITHUB_WORKSPACE/upstream/$p" 2>/dev/null; then
    git -C "$SKIA" apply "$GITHUB_WORKSPACE/upstream/$p"
  elif git -C "$SKIA" apply --reverse --check "$GITHUB_WORKSPACE/upstream/$p" 2>/dev/null; then
    :
  else
    echo "cannot apply skia patch $p" >&2
    exit 1
  fi
done
GN="$(tools/build_gn.sh | tail -n 1)"
test -x "$GN"
mkdir -p "$SKIA/out/ios-arm64"
# Derive args from upstream's pinned tools/skia-args.gn (the Android set
# that is known to configure at this Skia commit), retargeted to iOS
# device per ios/SPIKE.md: target_os=ios, ios_use_simulator=false,
# ios_min_target=17.0, skia_ios_use_signing=false, Metal on, GL/Vulkan
# off, plus -ffile-prefix-map so build paths stay out of the app.
sed -e 's/^target_os = .*/target_os = "ios"/' \
    -e '/^ndk_api =/d' \
    -e 's/^skia_use_vulkan = .*/skia_use_vulkan = false/' \
    -e 's/^skia_use_gl = .*/skia_use_gl = false/' \
    tools/skia-args.gn > "$SKIA/out/ios-arm64/args.gn"
cat >> "$SKIA/out/ios-arm64/args.gn" <<ARGS
ios_use_simulator = false
ios_min_target = "17.0"
skia_ios_use_signing = false
skia_use_metal = true
extra_cflags = [ "-ffile-prefix-map=$PWD/$SKIA=skia" ]
extra_asmflags = [ "-ffile-prefix-map=$PWD/$SKIA=skia" ]
ARGS
cat "$SKIA/out/ios-arm64/args.gn"
"$GN" gen "$SKIA/out/ios-arm64" --root="$SKIA"
ninja -C "$SKIA/out/ios-arm64" -j4 \
  libskia.a libskshaper.a libskparagraph.a libskunicode_icu.a \
  libskunicode_core.a pathops libskcms.a libharfbuzz.a libicu.a \
  libpng.a libjpeg.a libwebp.a libwuffs.a libzlib.a libexpat.a \
  libfreetype2.a
ls -lh "$SKIA/out/ios-arm64/libskia.a"
