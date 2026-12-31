#!/usr/bin/env python3
"""Build sample_plugin.c into a real PE32+ DLL (.aex shape).

Uses clang --target=x86_64-pc-windows-msvc + ld.lld when available.
No Windows SDK is present in this environment, so minimal shim
headers (original declarations) and stub DLLs are generated in the
build directory purely to produce import libraries; the resulting
sample.aex has genuine PE structure: EffectMain export, ucrtbase /
KERNEL32 imports, base relocations, .text/.rdata/.data sections.

Usage: python3 build_sample_pe.py [out_dir]   (default: ./sample_pe)
Returns the path to sample.aex, or None (with a printed reason) when
clang/ld.lld are unavailable -- callers must treat that as not-run.
"""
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
typedef unsigned long long uintptr_t; typedef long long intptr_t;
#endif
""",
    "stddef.h": """
#ifndef _STDDEF_H
#define _STDDEF_H
typedef unsigned long long size_t;
#define NULL ((void*)0)
#endif
""",
    "string.h": """
#ifndef _STRING_H
#define _STRING_H
#include <stddef.h>
__declspec(dllimport) void *memcpy(void*, const void*, size_t);
__declspec(dllimport) void *memmove(void*, const void*, size_t);
__declspec(dllimport) void *memset(void*, int, size_t);
__declspec(dllimport) int memcmp(const void*, const void*, size_t);
__declspec(dllimport) size_t strlen(const char*);
__declspec(dllimport) char *strcpy(char*, const char*);
__declspec(dllimport) char *strncpy(char*, const char*, size_t);
__declspec(dllimport) int strcmp(const char*, const char*);
__declspec(dllimport) char *strcat(char*, const char*);
#endif
""",
    "stdlib.h": """
#ifndef _STDLIB_H
#define _STDLIB_H
#include <stddef.h>
__declspec(dllimport) void *malloc(size_t);
__declspec(dllimport) void *calloc(size_t, size_t);
__declspec(dllimport) void *realloc(void*, size_t);
__declspec(dllimport) void free(void*);
__declspec(dllimport) void exit(int);
__declspec(dllimport) int atoi(const char*);
__declspec(dllimport) double atof(const char*);
#endif
""",
    "stdio.h": """
#ifndef _STDIO_H
#define _STDIO_H
#include <stddef.h>
__declspec(dllimport) int snprintf(char*, size_t, const char*, ...);
__declspec(dllimport) int sprintf(char*, const char*, ...);
__declspec(dllimport) int printf(const char*, ...);
#endif
""",
    "math.h": """
#ifndef _MATH_H
#define _MATH_H
__declspec(dllimport) float sqrtf(float);
__declspec(dllimport) double sqrt(double);
__declspec(dllimport) double sin(double);
__declspec(dllimport) double cos(double);
__declspec(dllimport) double pow(double, double);
__declspec(dllimport) double fabs(double);
__declspec(dllimport) double floor(double);
__declspec(dllimport) double ceil(double);
#endif
""",
}

UCRT_STUBS = """
__declspec(dllexport) void *malloc(unsigned long long n){(void)n;return 0;}
__declspec(dllexport) void *calloc(unsigned long long a,unsigned long long b){(void)a;(void)b;return 0;}
__declspec(dllexport) void *realloc(void*p,unsigned long long n){(void)p;(void)n;return 0;}
__declspec(dllexport) void free(void*p){(void)p;}
__declspec(dllexport) void *memcpy(void*d,const void*s,unsigned long long n){(void)s;(void)n;return d;}
__declspec(dllexport) void *memmove(void*d,const void*s,unsigned long long n){(void)s;(void)n;return d;}
__declspec(dllexport) void *memset(void*d,int v,unsigned long long n){(void)v;(void)n;return d;}
__declspec(dllexport) int memcmp(const void*a,const void*b,unsigned long long n){(void)a;(void)b;(void)n;return 0;}
__declspec(dllexport) unsigned long long strlen(const char*s){(void)s;return 0;}
__declspec(dllexport) char *strcpy(char*d,const char*s){(void)s;return d;}
__declspec(dllexport) char *strncpy(char*d,const char*s,unsigned long long n){(void)s;(void)n;return d;}
__declspec(dllexport) int strcmp(const char*a,const char*b){(void)a;(void)b;return 0;}
__declspec(dllexport) char *strcat(char*d,const char*s){(void)s;return d;}
__declspec(dllexport) int snprintf(char*d,unsigned long long n,const char*f,...){(void)d;(void)n;(void)f;return 0;}
__declspec(dllexport) int sprintf(char*d,const char*f,...){(void)d;(void)f;return 0;}
__declspec(dllexport) int printf(const char*f,...){(void)f;return 0;}
__declspec(dllexport) float sqrtf(float x){return x;}
__declspec(dllexport) double sqrt(double x){return x;}
__declspec(dllexport) double sin(double x){return x;}
__declspec(dllexport) double cos(double x){return x;}
__declspec(dllexport) double pow(double x,double y){(void)y;return x;}
__declspec(dllexport) double fabs(double x){return x;}
__declspec(dllexport) double floor(double x){return x;}
__declspec(dllexport) double ceil(double x){return x;}
__declspec(dllexport) void exit(int c){(void)c;}
__declspec(dllexport) int atoi(const char*s){(void)s;return 0;}
__declspec(dllexport) double atof(const char*s){(void)s;return 0;}
int _fltused = 0;
int DllMain(void*h,unsigned long r,void*v){(void)h;(void)r;(void)v;return 1;}
"""

KERNEL_STUBS = """
__declspec(dllexport) unsigned long GetTickCount(void){return 0;}
__declspec(dllexport) void Sleep(unsigned long ms){(void)ms;}
__declspec(dllexport) void *GetModuleHandleA(const char*n){(void)n;return 0;}
__declspec(dllexport) void *GetProcAddress(void*m,const char*n){(void)m;(void)n;return 0;}
__declspec(dllexport) void OutputDebugStringA(const char*s){(void)s;}
int DllMain(void*h,unsigned long r,void*v){(void)h;(void)r;(void)v;return 1;}
"""


def _run(cmd, cwd):
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"{' '.join(cmd)} failed:\n{proc.stdout}{proc.stderr}")
    return proc


def build(out_dir):
    clang = shutil.which("clang")
    lld = shutil.which("ld.lld")
    if not clang or not lld:
        print("build_sample_pe: clang/ld.lld unavailable "
              f"(clang={clang}, ld.lld={lld}) -- not-run")
        return None
    os.makedirs(os.path.join(out_dir, "shim"), exist_ok=True)
    for name, body in SHIM.items():
        with open(os.path.join(out_dir, "shim", name), "w") as f:
            f.write(body)
    with open(os.path.join(out_dir, "ucrt_stubs.c"), "w") as f:
        f.write(UCRT_STUBS)
    with open(os.path.join(out_dir, "kernel_stubs.c"), "w") as f:
        f.write(KERNEL_STUBS)
    cc = [clang, "--target=x86_64-pc-windows-msvc", "-O2",
          "-fno-stack-protector"]
    link = [lld, "-flavor", "link", "/dll", "/nodefaultlib",
            "/entry:DllMain"]
    _run(cc + ["-c", "ucrt_stubs.c", "-o", "ucrt_stubs.obj"], out_dir)
    _run(cc + ["-c", "kernel_stubs.c", "-o", "kernel_stubs.obj"], out_dir)
    _run(link + ["/out:ucrtbase.dll", "/implib:ucrtbase.lib",
                 "ucrt_stubs.obj"], out_dir)
    _run(link + ["/out:KERNEL32.dll", "/implib:KERNEL32.lib",
                 "kernel_stubs.obj"], out_dir)
    _run(cc + ["-nostdinc", "-Ishim", "-DAE_SAMPLE_PE_DLL", f"-I{HERE}",
               "-c", os.path.join(HERE, "sample_plugin.c"),
               "-o", "sample.obj"], out_dir)
    _run(link + ["/export:EffectMain", "/out:sample.aex", "sample.obj",
                 "ucrtbase.lib", "KERNEL32.lib"], out_dir)
    return os.path.join(out_dir, "sample.aex")


def build_gpu_sample(out_dir):
    """Build gpu_sample_plugin.c (GPU-capable SmartFX sample for the
    CPU-fallback contract test) into gpu_sample.aex.  Returns the
    path or None when clang/ld.lld are unavailable (not-run)."""
    clang = shutil.which("clang")
    lld = shutil.which("ld.lld")
    if not clang or not lld:
        print("build_gpu_sample: clang/ld.lld unavailable "
              f"(clang={clang}, ld.lld={lld}) -- not-run")
        return None
    os.makedirs(os.path.join(out_dir, "shim"), exist_ok=True)
    for name, body in SHIM.items():
        with open(os.path.join(out_dir, "shim", name), "w") as f:
            f.write(body)
    for name, body in (("ucrt_stubs.c", UCRT_STUBS),
                       ("kernel_stubs.c", KERNEL_STUBS)):
        with open(os.path.join(out_dir, name), "w") as f:
            f.write(body)
    cc = [clang, "--target=x86_64-pc-windows-msvc", "-O2",
          "-fno-stack-protector"]
    link = [lld, "-flavor", "link", "/dll", "/nodefaultlib",
            "/entry:DllMain"]
    _run(cc + ["-c", "ucrt_stubs.c", "-o", "ucrt_stubs.obj"], out_dir)
    _run(cc + ["-c", "kernel_stubs.c", "-o", "kernel_stubs.obj"], out_dir)
    _run(link + ["/out:ucrtbase.dll", "/implib:ucrtbase.lib",
                 "ucrt_stubs.obj"], out_dir)
    _run(link + ["/out:KERNEL32.dll", "/implib:KERNEL32.lib",
                 "kernel_stubs.obj"], out_dir)
    _run(cc + ["-nostdinc", "-Ishim", "-DAE_SAMPLE_PE_DLL", f"-I{HERE}",
               "-c", os.path.join(HERE, "gpu_sample_plugin.c"),
               "-o", "gpu_sample.obj"], out_dir)
    _run(link + ["/export:EffectMain", "/out:gpu_sample.aex",
                 "gpu_sample.obj", "ucrtbase.lib", "KERNEL32.lib"],
         out_dir)
    return os.path.join(out_dir, "gpu_sample.aex")


OPENCL_STUBS = """
__declspec(dllexport) void *clCreateProgramWithSource(void*a,unsigned b,const char**c,const unsigned long long*d,int*e){(void)a;(void)b;(void)c;(void)d;(void)e;return 0;}
__declspec(dllexport) int clBuildProgram(void*a,unsigned b,const void**c,const char*d,void*e,void*f){(void)a;(void)b;(void)c;(void)d;(void)e;(void)f;return 0;}
__declspec(dllexport) void *clCreateKernel(void*a,const char*b,int*c){(void)a;(void)b;(void)c;return 0;}
__declspec(dllexport) int clSetKernelArg(void*a,unsigned b,unsigned long long c,const void*d){(void)a;(void)b;(void)c;(void)d;return 0;}
__declspec(dllexport) int clEnqueueNDRangeKernel(void*a,void*b,unsigned c,const unsigned long long*d,const unsigned long long*e,const unsigned long long*f,unsigned g,const void*h,void*i){(void)a;(void)b;(void)c;(void)d;(void)e;(void)f;(void)g;(void)h;(void)i;return 0;}
__declspec(dllexport) int clFinish(void*a){(void)a;return 0;}
__declspec(dllexport) int clReleaseKernel(void*a){(void)a;return 0;}
__declspec(dllexport) int clReleaseProgram(void*a){(void)a;return 0;}
int DllMain(void*h,unsigned long r,void*v){(void)h;(void)r;(void)v;return 1;}
"""


def build_gpu_kernel_sample(out_dir):
    """Build gpu_kernel_sample_plugin.c (OpenCL kernel dispatch
    sample) into gpu_kernel_sample.aex with an OpenCL.dll import.
    Returns path or None when clang/ld.lld unavailable (not-run)."""
    clang = shutil.which("clang")
    lld = shutil.which("ld.lld")
    if not clang or not lld:
        print("build_gpu_kernel_sample: clang/ld.lld unavailable "
              f"(clang={clang}, ld.lld={lld}) -- not-run")
        return None
    os.makedirs(os.path.join(out_dir, "shim"), exist_ok=True)
    for name, body in SHIM.items():
        with open(os.path.join(out_dir, "shim", name), "w") as f:
            f.write(body)
    for name, body in (("ucrt_stubs.c", UCRT_STUBS),
                       ("kernel_stubs.c", KERNEL_STUBS),
                       ("opencl_stubs.c", OPENCL_STUBS)):
        with open(os.path.join(out_dir, name), "w") as f:
            f.write(body)
    cc = [clang, "--target=x86_64-pc-windows-msvc", "-O2",
          "-fno-stack-protector"]
    link = [lld, "-flavor", "link", "/dll", "/nodefaultlib",
            "/entry:DllMain"]
    for src, dll in (("ucrt_stubs.c", "ucrtbase"),
                     ("kernel_stubs.c", "KERNEL32"),
                     ("opencl_stubs.c", "OpenCL")):
        obj = src.replace(".c", ".obj")
        _run(cc + ["-c", src, "-o", obj], out_dir)
        _run(link + [f"/out:{dll}.dll", f"/implib:{dll}.lib", obj],
             out_dir)
    _run(cc + ["-nostdinc", "-Ishim", "-DAE_SAMPLE_PE_DLL", f"-I{HERE}",
               "-c", os.path.join(HERE, "gpu_kernel_sample_plugin.c"),
               "-o", "gpu_kernel_sample.obj"], out_dir)
    _run(link + ["/export:EffectMain", "/out:gpu_kernel_sample.aex",
                 "gpu_kernel_sample.obj", "ucrtbase.lib",
                 "KERNEL32.lib", "OpenCL.lib"], out_dir)
    return os.path.join(out_dir, "gpu_kernel_sample.aex")


VCRUNTIME_STUBS = """
__declspec(dllexport) int __C_specific_handler(void*a,void*b,void*c,void*d)
{(void)a;(void)b;(void)c;(void)d;return 1;}
__declspec(dllexport) int __CxxFrameHandler3(void*a,void*b,void*c,void*d)
{(void)a;(void)b;(void)c;(void)d;return 1;}
__declspec(dllexport) void _CxxThrowException(void*a,void*b){(void)a;(void)b;}
__declspec(dllexport) void _initterm(void*a,void*b){(void)a;(void)b;}
__declspec(dllexport) int _initterm_e(void*a,void*b){(void)a;(void)b;return 0;}
__declspec(dllexport) int atexit(void*a){(void)a;return 0;}
__declspec(dllexport) void *_onexit(void*a){return a;}
__declspec(dllexport) void _Init_thread_header(int*a){(void)a;}
__declspec(dllexport) void _Init_thread_footer(int*a){(void)a;}
__declspec(dllexport) void _Init_thread_abort(int*a){(void)a;}
__declspec(dllexport) unsigned long _tls_index = 0;
__declspec(dllexport) int _Init_thread_epoch = 0;
__declspec(dllexport) void __std_terminate(void){}
int DllMain(void*h,unsigned long r,void*v){(void)h;(void)r;(void)v;return 1;}
"""

EXCEPTION_KERNEL_STUBS = """
__declspec(dllexport) void RaiseException(unsigned long a,unsigned long b,
    unsigned long c,const unsigned long long*d)
{(void)a;(void)b;(void)c;(void)d;}
int DllMain(void*h,unsigned long r,void*v){(void)h;(void)r;(void)v;return 1;}
"""


def build_exception_sample(out_dir):
    """Build exception_plugin.c/.cpp (SEH, C++ exceptions, CRT static
    initialization, TLS) into exception_sample.aex.  Returns the path
    or None when clang/ld.lld are unavailable (not-run)."""
    clang = shutil.which("clang")
    lld = shutil.which("ld.lld")
    if not clang or not lld:
        print("build_exception_sample: clang/ld.lld unavailable "
              f"(clang={clang}, ld.lld={lld}) -- not-run")
        return None
    os.makedirs(out_dir, exist_ok=True)
    for name, body in (("ucrt_stubs.c", UCRT_STUBS),
                       ("kernel_stubs.c", EXCEPTION_KERNEL_STUBS),
                       ("vcruntime_stubs.c", VCRUNTIME_STUBS)):
        with open(os.path.join(out_dir, name), "w") as f:
            f.write(body)
    cc = [clang, "--target=x86_64-pc-windows-msvc", "-O0",
          "-fno-stack-protector"]
    link = [lld, "-flavor", "link", "/dll", "/nodefaultlib",
            "/entry:DllMain"]
    for src, dll in (("ucrt_stubs.c", "ucrtbase"),
                     ("kernel_stubs.c", "KERNEL32"),
                     ("vcruntime_stubs.c", "vcruntime140")):
        obj = src.replace(".c", ".obj")
        _run(cc + ["-c", src, "-o", obj], out_dir)
        _run(link + [f"/out:{dll}.dll", f"/implib:{dll}.lib", obj],
             out_dir)
    _run(cc + ["-c", os.path.join(HERE, "exception_plugin.c"),
               "-o", "exception_c.obj"], out_dir)
    _run(cc + ["-c", os.path.join(HERE, "exception_plugin.cpp"),
               "-o", "exception_cpp.obj"], out_dir)
    _run([lld, "-flavor", "link", "/dll", "/nodefaultlib",
          "/entry:_DllMainCRTStartup", "/include:_tls_used",
          "/out:exception_sample.aex",
          "exception_c.obj", "exception_cpp.obj",
          "ucrtbase.lib", "KERNEL32.lib", "vcruntime140.lib"], out_dir)
    return os.path.join(out_dir, "exception_sample.aex")


def build_legacy_sample(out_dir):
    """Build legacy_sample_plugin.c (legacy RENDER 8/16/32, Premiere
    BGRA, button USER_CHANGED_PARAM, custom-UI swatch, time-varying
    gain) into legacy_sample.aex.  Returns path or None when
    clang/ld.lld unavailable (not-run)."""
    clang = shutil.which("clang")
    lld = shutil.which("ld.lld")
    if not clang or not lld:
        print("build_legacy_sample: clang/ld.lld unavailable "
              f"(clang={clang}, ld.lld={lld}) -- not-run")
        return None
    os.makedirs(os.path.join(out_dir, "shim"), exist_ok=True)
    for name, body in SHIM.items():
        with open(os.path.join(out_dir, "shim", name), "w") as f:
            f.write(body)
    for name, body in (("ucrt_stubs.c", UCRT_STUBS),
                       ("kernel_stubs.c", KERNEL_STUBS)):
        with open(os.path.join(out_dir, name), "w") as f:
            f.write(body)
    cc = [clang, "--target=x86_64-pc-windows-msvc", "-O2",
          "-fno-stack-protector"]
    link = [lld, "-flavor", "link", "/dll", "/nodefaultlib",
            "/entry:DllMain"]
    _run(cc + ["-c", "ucrt_stubs.c", "-o", "ucrt_stubs.obj"], out_dir)
    _run(cc + ["-c", "kernel_stubs.c", "-o", "kernel_stubs.obj"],
         out_dir)
    _run(link + ["/out:ucrtbase.dll", "/implib:ucrtbase.lib",
                 "ucrt_stubs.obj"], out_dir)
    _run(link + ["/out:KERNEL32.dll", "/implib:KERNEL32.lib",
                 "kernel_stubs.obj"], out_dir)
    _run(cc + ["-nostdinc", "-Ishim", "-DAE_SAMPLE_PE_DLL", f"-I{HERE}",
               "-c", os.path.join(HERE, "legacy_sample_plugin.c"),
               "-o", "legacy_sample.obj"], out_dir)
    _run(link + ["/export:EffectMain", "/out:legacy_sample.aex",
                 "legacy_sample.obj", "ucrtbase.lib", "KERNEL32.lib"],
         out_dir)
    return os.path.join(out_dir, "legacy_sample.aex")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        HERE, "sample_pe")
    path = build(out)
    print(path if path else "not-run")
    sys.exit(0 if path else 3)
