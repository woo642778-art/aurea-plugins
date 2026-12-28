#!/usr/bin/env python3
"""Patch 0042 check: scene-resident AE native effects + CEP WKWebView.

Numeric part (real guest execution, not a mock): build the sample
.aex PE binaries with clang/ld.lld, compile the interpreter + PF
host + scene-effect registry from the editor mirror
(aecompat/hostemu/native/, kept identical to the patch sources),
register the guests through the same JNI entry Kotlin calls, and
render through the registry exactly as effects.cpp chain() does.
Parameter values (gain/invert/popup, colour/point/slider/angle/
fixed) are asserted numerically.

Static part: patch 0042 must carry the chain() branch, the iOS
WKWebView scheme/message/navigation handlers, and no matchName
substitution path. Kotlin compilation, iOS build and device
rendering are not-run here (no JVM/Xcode); CI/device own those.
Prints PASS lines; exit 1 on any failure. Missing clang/ld.lld or
g++ is reported as SKIP lines, not a pass.
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NATIVE = os.path.join(ROOT, "aecompat", "hostemu", "native")
HOSTEMU = os.path.join(ROOT, "aecompat", "hostemu")
TEST = os.path.join(ROOT, "tools", "ae_native_test")
failures = 0


def check(ok, label, detail=""):
    global failures
    print(f"{'PASS' if ok else 'FAIL'} {label}"
          + (f": {detail}" if detail and not ok else ""))
    if not ok:
        failures += 1


def run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


# ---- static: patch 0042 contents ----
patch_path = os.path.join(
    ROOT, "host", "patches",
    "0042-ae-native-scene-effect-cep-wkwebview.patch")
patch = ""
if os.path.exists(patch_path):
    patch = open(patch_path, encoding="utf-8", errors="replace").read()
check(bool(patch), "patch-0042-exists")
for token, label in [
    ("IsAeNativeEffectId(e.id)", "chain-native-branch"),
    ("RenderAeNativeEffect", "chain-registry-render"),
    ("WKWebView", "cep-wkwebview"),
    ("WKURLSchemeHandlerProtocol", "cep-scheme-handler"),
    ("WKScriptMessageHandlerProtocol", "cep-message-handler"),
    ("WKNavigationDelegateProtocol", "cep-navigation-policy"),
    ("nonPersistentDataStore", "cep-nonpersistent-store"),
    ("AeNativeEffectStore", "native-effect-store"),
    ("nativeRegisterEffect", "register-jni"),
]:
    check(token in patch, f"patch-{label}")
for token in ("__aeMapEffect", "matchname-map", "resolveMatchName",
              "apply_effect_spec"):
    check(token not in patch, f"no-matchname-substitute-{token}")

# ---- numeric: guest execution through the registry ----
clang, lld = shutil.which("clang"), shutil.which("ld.lld")
cxx = shutil.which("g++") or shutil.which("c++")
if not clang or not lld or not cxx:
    print(f"SKIP guest-execution: clang={clang} ld.lld={lld} cxx={cxx}"
          " (not-run)")
else:
    sys.path.insert(0, HOSTEMU)
    import build_sample_pe
    with tempfile.TemporaryDirectory() as tmp:
        sample = build_sample_pe.build(tmp)
        check(sample is not None and os.path.exists(sample),
              "sample-pe-build")
        # Colour/point/slider/angle/fixed sample, same toolchain.
        cc = [clang, "--target=x86_64-pc-windows-msvc", "-O2",
              "-fno-stack-protector", "-nostdinc", "-Ishim",
              f"-I{HOSTEMU}", "-c",
              os.path.join(TEST, "color_plugin.c"), "-o", "color.obj"]
        proc = run(cc, cwd=tmp)
        check(proc.returncode == 0, "color-pe-compile",
              proc.stderr[-400:])
        proc = run([lld, "-flavor", "link", "/dll", "/nodefaultlib",
                    "/entry:DllMain", "/export:EffectMain",
                    "/out:color.aex", "color.obj", "ucrtbase.lib",
                    "KERNEL32.lib"], cwd=tmp)
        check(proc.returncode == 0, "color-pe-link", proc.stderr[-400:])
        # Mirror is flat; the patch sources include ae_hostemu/*.h.
        shim = os.path.join(tmp, "include")
        os.makedirs(shim)
        os.symlink(NATIVE, os.path.join(shim, "ae_hostemu"))
        harness = os.path.join(tmp, "harness")
        proc = run([
            cxx, "-std=c++20", "-O2", "-fexceptions", "-frtti",
            f"-I{TEST}", f"-I{NATIVE}", f"-I{shim}",
            os.path.join(TEST, "harness.cpp"),
            os.path.join(NATIVE, "ae_native_effect.cpp"),
            os.path.join(NATIVE, "x86_64.cpp"),
            os.path.join(NATIVE, "pe_pf.cpp"),
            os.path.join(NATIVE, "ae_hostemu_jni.cpp"),
            "-o", harness, "-lm",
        ])
        check(proc.returncode == 0, "harness-compile",
              proc.stderr[-600:])
        if proc.returncode == 0 and sample:
            proc = run([harness, sample,
                        os.path.join(tmp, "color.aex")])
            for line in proc.stdout.splitlines():
                print(line)
            check(proc.returncode == 0, "guest-registry-render",
                  proc.stderr[-400:])

print(f"ae_native_cep_check: "
      f"{'FAIL ' + str(failures) if failures else 'all PASS'}")
sys.exit(1 if failures else 0)
