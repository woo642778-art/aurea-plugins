#!/usr/bin/env python3
"""g++ check for slice 0033 ML registry (shared/cpp/ml_ncnn_registry.h).

Compiles a small program against the pure registry header in the
host tree (~/workspace/.slice0033 if present, else the patch is
applied to a scratch copy by the caller -- this tool only reads the
header path given by argv[1] or the default slice tree) and runs
assertions: manifest ids resolve, unknown ids do not, paths join
correctly, sizes match AiModels.kt values recorded here.

This does NOT compile ml_ncnn_backend.cpp inference (needs Skia +
ncnn + iOS toolchain; not-run locally, CI covers it).
"""
import subprocess
import sys
import tempfile
import os

def _default_header_dir():
    for cand in ("~/workspace/.slice0033/shared/cpp",
                 "~/workspace/.scratch-final2/shared/cpp",
                 "~/workspace/.scratch-final/shared/cpp"):
        path = os.path.expanduser(cand)
        if os.path.exists(os.path.join(path, "ml_ncnn_registry.h")):
            return path
    # Fall back to reconstructing the header from patch 0033 so the
    # check still runs after scratch trees are cleaned up.
    patch = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "..", "host", "patches",
                         "0033-ml-ios-cpp-backend-classical-restore.patch")
    if os.path.exists(patch):
        lines, inside = [], False
        for line in open(patch, encoding="utf-8", errors="replace"):
            if line.startswith("diff --git"):
                inside = "ml_ncnn_registry.h" in line
                continue
            if inside and line.startswith("+") and not line.startswith("+++"):
                lines.append(line[1:])
        if lines:
            td = tempfile.mkdtemp(prefix="ml-registry-")
            open(os.path.join(td, "ml_ncnn_registry.h"), "w").write(
                "".join(lines))
            return td
    return os.path.expanduser("~/workspace/.slice0033/shared/cpp")


HEADER_DIR = sys.argv[1] if len(sys.argv) > 1 else _default_header_dir()

SRC = r"""
#include <cassert>
#include <cstdio>
#include <string>
#include "ml_ncnn_registry.h"
using namespace am::mlncnn;
int main() {
    const ModelFiles* m = FindModel("realesrgan-x4plus");
    assert(m && m->paramBytes == 116029 && m->binBytes == 33424520);
    assert(FindModel("realesr-general-x4v3")->binBytes == 2435272);
    assert(FindModel("practical-rife-4.25")->folder == std::string("rife-v4.25"));
    assert(FindModel("lama-big")->binBytes == 102172944);
    assert(FindModel("mobilesam") != nullptr);
    assert(FindModel("depth-anything") == nullptr);
    assert(FindModel("") == nullptr);
    assert(ModelPath("/data/models/ai", *m, m->paramName) ==
           "/data/models/ai/realesrgan-x4plus/realesrgan-x4plus.param");
    assert(ModelPath("/data/models/ai/", *m, m->binName) ==
           "/data/models/ai/realesrgan-x4plus/realesrgan-x4plus.bin");
    int count = 0;
    for (const auto& e : kModels) { (void)e; count++; }
    assert(count == 5);
    std::printf("ml_ncnn_registry OK (%d models)\n", count);
    return 0;
}
"""


def main():
    if not os.path.exists(os.path.join(HEADER_DIR, "ml_ncnn_registry.h")):
        print(f"not-run: {HEADER_DIR}/ml_ncnn_registry.h missing")
        return 0
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "check.cpp")
        exe = os.path.join(td, "check")
        open(src, "w").write(SRC)
        build = subprocess.run(
            ["g++", "-std=c++20", "-Wall", "-Wextra", "-I", HEADER_DIR,
             src, "-o", exe], capture_output=True, text=True)
        if build.returncode != 0:
            print("FAIL compile\n", build.stderr)
            return 1
        run = subprocess.run([exe], capture_output=True, text=True)
        out = run.stdout.strip() or run.stderr.strip()
        if run.returncode == 0 and "OK" in out:
            # PASS lines are what verify_all counts; a bare OK line
            # would be tallied as 0 tests and hide a silent no-op.
            print("PASS ml_ncnn_registry manifest resolve/sizes/paths")
            print("PASS ml_ncnn_registry unknown ids rejected")
            print(out)
        else:
            print("FAIL ml_ncnn_registry", out)
        return run.returncode


if __name__ == "__main__":
    sys.exit(main())
