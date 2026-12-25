#!/bin/sh
# ZSTD=zstd.c build.sh [out]
# ZSTD is the single file library of zstd 1.5, as in the source package of zstandard:
#   pip download --no-deps --no-binary :all: zstandard==0.23.0
# Builds AureaBundle.dylib for arm64 iOS with stock LLVM (clang + ld64.lld), no Apple SDK.
set -e
cd "$(dirname "$0")"
out="${1:-AureaBundle.dylib}"
rm -f "$out"
obj="$(mktemp -d)"
# One thread, and nothing after the decoder (the dictionary builder).
sed -e "/^#define ZSTD_MULTITHREAD/d" -e "/start inlining dictBuilder\/cover.c/,\$d" "${ZSTD:?set ZSTD to zstd.c}" > "$obj/zstd.c"
clang -target arm64-apple-ios16.3 -ffreestanding -Iios/compat -Os -w -DNDEBUG -DZSTD_DISABLE_ASM -fvisibility=hidden -DZSTDLIB_VISIBLE= -DZSTDERRORLIB_VISIBLE= -c "$obj/zstd.c" -o "$obj/zstd.o"
for f in AureaBundle.m Tools.m PyCore.c Unpack.c; do
  objc="-fobjc-runtime=ios-16.3 -fobjc-exceptions"
  [ "${f##*.}" = m ] || objc=
  clang -target arm64-apple-ios16.3 $objc -fexceptions -fblocks \
    -Os -Wall -Werror -ffreestanding -fno-builtin-printf -c "$f" -o "$obj/$f.o"
done
LLD="${LLD:-$(command -v ld64.lld || ls /usr/lib/llvm-*/bin/ld64.lld | tail -1)}"
"$LLD" -arch arm64 -platform_version ios 16.3 16.3 -dylib -install_name @executable_path/Frameworks/AureaBundle.dylib \
  -rpath @executable_path/Frameworks -dead_strip -fixup_chains -adhoc_codesign -o "$out" "$obj"/*.o stubs/libobjc.tbd stubs/libSystem.tbd stubs/CoreFoundation.tbd stubs/Foundation.tbd stubs/UIKit.tbd stubs/libz.tbd
rm -rf "$obj"
echo "built $out"
