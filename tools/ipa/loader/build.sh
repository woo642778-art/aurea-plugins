#!/bin/sh
# Builds AureaBundle.dylib for arm64 iOS with stock LLVM (clang + ld64.lld), no Apple SDK.
set -e
cd "$(dirname "$0")"
out="${1:-AureaBundle.dylib}"
rm -f "$out"
obj="$(mktemp -d)"
for f in AureaBundle.m Tools.m PyCore.c; do
  objc="-fobjc-runtime=ios-16.3 -fobjc-exceptions"
  [ "${f##*.}" = m ] || objc=
  clang -target arm64-apple-ios16.3 $objc -fexceptions -fblocks \
    -Os -Wall -Werror -ffreestanding -fno-builtin-printf -c "$f" -o "$obj/$f.o"
done
LLD="${LLD:-$(command -v ld64.lld || ls /usr/lib/llvm-*/bin/ld64.lld | tail -1)}"
"$LLD" -arch arm64 -platform_version ios 16.3 16.3 -dylib -install_name @executable_path/Frameworks/AureaBundle.dylib \
  -rpath @executable_path/Frameworks -fixup_chains -adhoc_codesign -o "$out" "$obj"/*.o stubs/libobjc.tbd stubs/libSystem.tbd stubs/CoreFoundation.tbd stubs/Foundation.tbd stubs/UIKit.tbd stubs/libz.tbd
rm -rf "$obj"
echo "built $out"
