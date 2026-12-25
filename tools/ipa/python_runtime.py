"""The Python part of the video downloader, as files for Aurea.app.

  support  BeeWare's CPython 3.14 for iOS (briefcase-support, Python-3.14-iOS-support.bN.tar.gz, unpacked)
  wheels   folder with the yt-dlp, yt-dlp-ejs and certifi wheels from PyPI
  python   a CPython 3.14 on this machine: compiles the modules (same bytecode version)

Library validation on iOS wants every loadable file signed, and sideloading tools
sign what sits in Frameworks: the C modules go there as py_<name>.dylib.
"""
import subprocess
import tempfile
import zipfile
from pathlib import Path

SKIP = {"test", "idlelib", "tkinter", "turtledemo", "ensurepip", "venv", "pydoc_data", "_pyrepl", "curses", "site-packages",
        "unittest", "wsgiref", "turtle.py", "pydoc.py", "doctest.py", "antigravity.py", "this.py", "__hello__.py", "__phello__", "__pycache__"}
COMPILE = """
import py_compile, sys
from concurrent.futures import ProcessPoolExecutor
def one(f):
    py_compile.compile(f, f + 'c', f.split(sys.argv[1])[-1].lstrip('/'), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
if __name__ == '__main__':
    assert sys.version_info[:2] == (3, 14), sys.version
    with ProcessPoolExecutor() as ex: list(ex.map(one, sys.stdin.read().split('\\n'), chunksize=50))
"""


def compiled(folder, python):
    """{relative path: bytes} of a tree, .py turned into .pyc"""
    files = sorted(p for p in Path(folder).rglob("*") if p.is_file())
    with tempfile.NamedTemporaryFile("w", suffix=".py") as t:
        t.write(COMPILE)
        t.flush()
        subprocess.run([python, "-I", t.name, str(folder)], input="\n".join(str(p) for p in files if p.suffix == ".py"), text=True, check=True)
    return {str(p.relative_to(folder)) + ("c" if p.suffix == ".py" else ""): (p.with_name(p.name + "c") if p.suffix == ".py" else p).read_bytes() for p in files}


def zipped(files):
    with tempfile.TemporaryFile() as t:
        with zipfile.ZipFile(t, "w", zipfile.ZIP_STORED) as z:
            for n in sorted(files):
                z.writestr(zipfile.ZipInfo(n, (2024, 1, 1, 0, 0, 0)), files[n])
        t.seek(0)
        return t.read()


def parts(support, wheels, python):
    root, here, out = Path(support) / "Python.xcframework", Path(__file__).resolve().parent, {}
    arm = root / "ios-arm64"
    for n in ("Python", "Info.plist"):
        out[f"Frameworks/Python.framework/{n}"] = ((arm / "Python.framework" / n).read_bytes(), 0o100755 if n == "Python" else 0o100644)
    modules = 0
    for so in sorted((arm / "lib-arm64/python3.14/lib-dynload").glob("*.so")):
        name = so.name.split(".")[0]
        if not name.startswith(("_test", "_xx", "xx", "_ctypes_test", "_remote_debugging", "_lsprof")):
            out[f"Frameworks/py_{name}.dylib"] = (so.read_bytes(), 0o100755)
            modules += 1
    with tempfile.TemporaryDirectory() as t:
        lib, app, eng = Path(t) / "lib", Path(t) / "app", Path(t) / "eng"
        for p in (lib, app, eng):
            p.mkdir()
        std = root / "lib/python3.14"
        sources = [p for p in std.rglob("*.py") if not SKIP & set(p.relative_to(std).parts)] + list((arm / "lib-arm64/python3.14").glob("_sysconfigdata*.py"))
        for p in sources:
            q = lib / (p.relative_to(std) if p.is_relative_to(std) else p.name)
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_bytes(p.read_bytes())
        for n in ("ab_dl.py", "containers.py"):
            (app / n).write_bytes((here / "loader/python" / n).read_bytes())
        ca = None
        for w in sorted(Path(wheels).glob("*.whl")):
            with zipfile.ZipFile(w) as z:
                for n in z.namelist():
                    if ".dist-info/licenses/" in n and not n.endswith("/"):
                        out["PythonApp/licences/" + w.name.split("-")[0] + "-" + n.split("/")[-1]] = (z.read(n), 0o100644)
                if w.name.startswith("certifi"):
                    ca = z.read("certifi/cacert.pem")
                    continue
                for n in z.namelist():
                    if n.split("/")[0] in ("yt_dlp", "yt_dlp_ejs") and not n.endswith("/") and ".." not in n:
                        q = eng / n
                        q.parent.mkdir(parents=True, exist_ok=True)
                        q.write_bytes(z.read(n))
        assert ca and (eng / "yt_dlp_ejs").is_dir() and (eng / "yt_dlp/extractor/lazy_extractors.py").is_file()
        for n, d in compiled(lib, python).items():
            out[f"PythonLib/{n}"] = (d, 0o100644)
        out["PythonApp/ab.zip"] = (zipped(compiled(app, python)), 0o100644)
        out["PythonApp/yt-dlp.zip"] = (zipped(compiled(eng, python)), 0o100644)
        out["PythonApp/cacert.pem"] = (ca, 0o100644)
    out["PythonLib/LICENSE.txt"] = ((root / "lib/python3.14/LICENSE.txt").read_bytes(), 0o100644)
    return out, modules
