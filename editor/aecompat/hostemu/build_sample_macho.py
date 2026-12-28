#!/usr/bin/env python3
"""Build the sample plug-in into a real Mach-O arm64 dylib (.plugin shape).

Uses clang --target=arm64-apple-macosx13.0 + ld64.lld when available.
No macOS SDK is present in this environment, so minimal shim headers
(original declarations) are generated in the build directory and the
dylib is linked with -undefined dynamic_lookup; the result has genuine
Mach-O structure: __TEXT/__DATA_CONST/__DATA/__LINKEDIT segments,
export trie, chained fixups (or dyld-info binds with chained=False),
__stubs/__got, TLS sections, ObjC sections, and module initialisers.

Sources (all original, in this directory):
  sample_plugin.c     -- Gain+Invert EffectMain (shared with the PE build)
  sample_macho.c      -- TLS/NEON/atomics/PAC/canary/init probes
  sample_macho_objc.m -- minimal ObjC class + dispatch probe

Usage: python3 build_sample_macho.py [out_dir]
Returns the path to libSamplePlugin.dylib, or None (with a printed
reason) when clang/ld64.lld are unavailable -- callers must treat
that as not-run.
"""
import glob
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

SHIM = {
    "stdint.h": """
#ifndef _STDINT_H
#define _STDINT_H
typedef signed char int8_t; typedef unsigned char uint8_t;
typedef short int16_t; typedef unsigned short uint16_t;
typedef int int32_t; typedef unsigned int uint32_t;
typedef long long int64_t; typedef unsigned long long uint64_t;
typedef unsigned long uintptr_t; typedef long intptr_t;
#endif
""",
    "stddef.h": """
#ifndef _STDDEF_H
#define _STDDEF_H
typedef unsigned long size_t;
typedef long ptrdiff_t;
#define NULL ((void*)0)
#endif
""",
    "string.h": """
#ifndef _STRING_H
#define _STRING_H
#include <stddef.h>
void *memcpy(void*, const void*, size_t);
void *memmove(void*, const void*, size_t);
void *memset(void*, int, size_t);
int memcmp(const void*, const void*, size_t);
void *memchr(const void*, int, size_t);
size_t strlen(const char*);
char *strcpy(char*, const char*);
char *strncpy(char*, const char*, size_t);
int strcmp(const char*, const char*);
int strncmp(const char*, const char*, size_t);
char *strcat(char*, const char*);
char *strchr(const char*, int);
char *strstr(const char*, const char*);
char *strdup(const char*);
#endif
""",
    "stdlib.h": """
#ifndef _STDLIB_H
#define _STDLIB_H
#include <stddef.h>
void *malloc(size_t); void *calloc(size_t,size_t);
void *realloc(void*,size_t); void free(void*);
void exit(int); void abort(void);
int atoi(const char*); double atof(const char*);
#endif
""",
    "stdio.h": """
#ifndef _STDIO_H
#define _STDIO_H
#include <stddef.h>
int snprintf(char*, size_t, const char*, ...);
int sprintf(char*, const char*, ...);
int printf(const char*, ...);
int puts(const char*);
#endif
""",
    "math.h": """
#ifndef _MATH_H
#define _MATH_H
float sqrtf(float); double sqrt(double); double sin(double);
double cos(double); double pow(double,double); double fabs(double);
double floor(double); double ceil(double);
#endif
""",
}


def _find_ld64():
    for name in ("ld64.lld", "ld64.lld-23", "ld64.lld-22",
                 "ld64.lld-21", "ld64.lld-20"):
        path = shutil.which(name)
        if path:
            return path
    for pattern in ("/usr/lib/llvm*/bin/ld64.lld",
                    "/usr/local/bin/ld64.lld*"):
        hits = sorted(glob.glob(pattern))
        if hits:
            return hits[-1]
    return None


def _run(cmd, cwd):
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"{' '.join(cmd)} failed:\n{proc.stdout}{proc.stderr}")
    return proc


def build(out_dir, chained=True, arm64e=False):
    """Build libSamplePlugin.dylib in out_dir.

    chained=True (default) uses ld64.lld's default chained fixups;
    chained=False passes -no_fixup_chains for classic dyld-info
    bind/rebase opcodes.  arm64e=True compiles for arm64e (PAC
    instructions in code; ld64.lld does not emit chained fixups for
    arm64e, so that build uses dyld-info binds).
    """
    clang = shutil.which("clang")
    ld64 = _find_ld64()
    if not clang or not ld64:
        print("build_sample_macho: clang/ld64.lld unavailable "
              f"(clang={clang}, ld64.lld={ld64}) -- not-run")
        return None
    os.makedirs(os.path.join(out_dir, "shim"), exist_ok=True)
    for name, body in SHIM.items():
        with open(os.path.join(out_dir, "shim", name), "w") as f:
            f.write(body)
    arch = "arm64e" if arm64e else "arm64"
    target = f"--target={arch}-apple-macosx13.0"
    base_cc = [clang, target, "-O2", "-nostdinc", "-Ishim", f"-I{HERE}"]
    objects = []
    # EffectMain sample: no stack protector (matches PE build flags)
    _run(base_cc + ["-fno-stack-protector", "-c",
                    os.path.join(HERE, "sample_plugin.c"),
                    "-o", "sample_plugin.o"], out_dir)
    objects.append("sample_plugin.o")
    # Probes: stack protector on, to exercise __stack_chk_guard
    _run(base_cc + ["-fstack-protector-strong", "-c",
                    os.path.join(HERE, "sample_macho.c"),
                    "-o", "sample_macho.o"], out_dir)
    objects.append("sample_macho.o")
    if not arm64e:
        # ld64.lld cannot link arm64e ObjC sections (INVALID
        # relocation width); the arm64e variant covers PAC code and
        # dyld-info binds without the ObjC probe.
        _run(base_cc + ["-fno-stack-protector", "-c",
                        os.path.join(HERE, "sample_macho_objc.m"),
                        "-o", "sample_macho_objc.o"], out_dir)
        objects.append("sample_macho_objc.o")
    link = [ld64, "-dylib", "-arch", arch,
            "-platform_version", "macos", "13.0", "13.0",
            "-install_name", "@rpath/libSamplePlugin.dylib",
            "-undefined", "dynamic_lookup"]
    if not chained and not arm64e:
        link.append("-no_fixup_chains")
    out_name = "libSamplePlugin.dylib"
    _run(link + ["-o", out_name] + objects, out_dir)
    return os.path.join(out_dir, out_name)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        HERE, "sample_macho")
    path = build(out)
    print(path if path else "not-run")
    sys.exit(0 if path else 3)
