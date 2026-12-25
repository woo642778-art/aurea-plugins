#!/bin/sh
# Builds AureaBundle.dylib for arm64 iOS with stock LLVM (clang + ld64.lld), no Apple SDK.
set -e
cd "$(dirname "$0")"
out="${1:-AureaBundle.dylib}"
obj="$(mktemp)"
clang -target arm64-apple-ios16.3 -fobjc-runtime=ios-16.3 -fobjc-exceptions -fexceptions \
  -Os -Wall -Werror -ffreestanding -c AureaBundle.m -o "$obj"
LLD="${LLD:-$(command -v ld64.lld || ls /usr/lib/llvm-*/bin/ld64.lld | tail -1)}"
"$LLD" -arch arm64 -platform_version ios 16.3 16.3 -dylib -install_name @executable_path/Frameworks/AureaBundle.dylib \
  -fixup_chains -adhoc_codesign -o "$out" "$obj" stubs/libobjc.tbd stubs/libSystem.tbd stubs/CoreFoundation.tbd stubs/Foundation.tbd stubs/UIKit.tbd stubs/libz.tbd
rm -f "$obj"
echo "built $out"
