"""Plugin tools: user-plugin manifest / install / registry logic.

Base + patch 0011 already run bundled panel tools (QuickJS, controls,
layer/project API) and patch 0009 browses the built-in catalog. Missing:
installing a *user* plugin package safely — manifest schema, archive
inspection (path traversal, size caps, no code execution during inspect),
host-version compatibility, permission risk classification, and an
install/enable/disable/uninstall registry with upgrade rules.
Package format (original): .zip containing manifest.json + entry script.
"""
from __future__ import annotations
import hashlib, io, json, re, zipfile

KINDS = ("panel", "effect", "audio", "template", "preset-pack")
PERMISSIONS = ("clipboard", "files", "network", "render-queue", "project-write", "media-read")
MAX_PACKAGE_BYTES = 64 * 1024 * 1024
MAX_FILES = 512
MAX_FILE_BYTES = 32 * 1024 * 1024
_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")
_SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?$")

def parse_semver(s):
    m = _SEMVER.match(str(s))
    if not m: raise ValueError(f"not semver: {s}")
    return tuple(int(m.group(i)) for i in (1, 2, 3)), (m.group(4) or "")

def semver_cmp(a, b):
    (av, ap), (bv, bp) = parse_semver(a), parse_semver(b)
    if av != bv: return -1 if av < bv else 1
    if ap == bp: return 0
    if not ap: return 1   # release > prerelease
    if not bp: return -1
    return -1 if ap < bp else 1

def validate_manifest(m: dict) -> list[str]:
    """Returns list of errors (empty = valid). Never raises on bad input."""
    errs = []
    if not isinstance(m, dict): return ["manifest is not an object"]
    if not _ID.match(str(m.get("id", ""))): errs.append("id: reverse-domain-ish [a-z0-9._-], 3..64 chars")
    if not str(m.get("name", "")).strip(): errs.append("name: required")
    try: parse_semver(m.get("version", ""))
    except ValueError: errs.append("version: semver required")
    if m.get("kind") not in KINDS: errs.append(f"kind: one of {KINDS}")
    entry = m.get("entry", "")
    if not entry or entry.startswith("/") or ".." in entry.split("/"):
        errs.append("entry: relative path inside package required")
    perms = m.get("permissions", [])
    if not isinstance(perms, list) or any(p not in PERMISSIONS for p in perms):
        errs.append(f"permissions: subset of {PERMISSIONS}")
    host = m.get("host", {})
    if host:
        for key in ("minVersion", "maxVersion"):
            if key in host:
                try: parse_semver(host[key])
                except ValueError: errs.append(f"host.{key}: semver required")
    return errs

def check_compat(manifest: dict, host_version: str) -> tuple[bool, str]:
    host = manifest.get("host", {}) or {}
    if "minVersion" in host and semver_cmp(host_version, host["minVersion"]) < 0:
        return False, f"needs host >= {host['minVersion']} (have {host_version})"
    if "maxVersion" in host and semver_cmp(host_version, host["maxVersion"]) > 0:
        return False, f"needs host <= {host['maxVersion']} (have {host_version})"
    return True, "compatible"

def permission_risk(manifest: dict) -> str:
    perms = set(manifest.get("permissions", []))
    if perms & {"network", "files"}: return "high"
    if perms & {"project-write", "render-queue"}: return "medium"
    return "low"

def inspect_package(data: bytes) -> dict:
    """Inspect a .zip plugin package WITHOUT extracting or executing.
    Raises ValueError with a user-facing reason on any violation."""
    if len(data) > MAX_PACKAGE_BYTES: raise ValueError("package too large")
    try: zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile: raise ValueError("not a zip package")
    names = zf.namelist()
    if len(names) > MAX_FILES: raise ValueError("too many files")
    total = 0
    for info in zf.infolist():
        name = info.filename
        if name.startswith("/") or ".." in name.split("/") or "\\" in name:
            raise ValueError(f"unsafe path in package: {name}")
        if info.file_size > MAX_FILE_BYTES: raise ValueError(f"file too large: {name}")
        total += info.file_size
        if total > MAX_PACKAGE_BYTES: raise ValueError("uncompressed size too large")
    if "manifest.json" not in names: raise ValueError("manifest.json missing at package root")
    try: manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
    except (ValueError, UnicodeDecodeError): raise ValueError("manifest.json is not valid JSON")
    errs = validate_manifest(manifest)
    if errs: raise ValueError("invalid manifest: " + "; ".join(errs))
    if manifest["entry"] not in names:
        raise ValueError(f"entry file missing from package: {manifest['entry']}")
    return dict(manifest=manifest, files=names,
                sha256=hashlib.sha256(data).hexdigest(),
                size=len(data), risk=permission_risk(manifest))

class Registry:
    """Installed-plugin state machine. Pure data; host persists to JSON."""
    def __init__(self, host_version="5.7.1"):
        self.host_version = host_version; self.installed: dict[str, dict] = {}
    def install(self, inspected: dict, *, allow_downgrade=False) -> dict:
        m = inspected["manifest"]; pid = m["id"]
        ok, why = check_compat(m, self.host_version)
        if not ok: raise ValueError(why)
        cur = self.installed.get(pid)
        action = "install"
        if cur:
            cmp = semver_cmp(m["version"], cur["version"])
            if cmp == 0 and inspected["sha256"] == cur["sha256"]:
                return dict(action="already-installed", id=pid, version=m["version"])
            if cmp < 0 and not allow_downgrade:
                raise ValueError(f"downgrade {cur['version']} -> {m['version']} blocked")
            action = "upgrade" if cmp > 0 else "reinstall"
        self.installed[pid] = dict(id=pid, name=m["name"], version=m["version"],
                                   kind=m["kind"], permissions=list(m.get("permissions", [])),
                                   sha256=inspected["sha256"], enabled=True)
        return dict(action=action, id=pid, version=m["version"], risk=inspected["risk"])
    def set_enabled(self, pid, enabled: bool):
        if pid not in self.installed: raise KeyError(pid)
        self.installed[pid]["enabled"] = bool(enabled)
    def uninstall(self, pid):
        if pid not in self.installed: raise KeyError(pid)
        del self.installed[pid]
    def list(self, kind=None, enabled_only=False):
        rows = [dict(v) for v in self.installed.values()
                if (kind is None or v["kind"] == kind) and (not enabled_only or v["enabled"])]
        return sorted(rows, key=lambda r: r["id"])
    def to_json(self): return json.dumps(dict(hostVersion=self.host_version, installed=self.installed), indent=1, sort_keys=True)
    @classmethod
    def from_json(cls, text):
        d = json.loads(text); reg = cls(d.get("hostVersion", "5.7.1"))
        reg.installed = d.get("installed", {}); return reg

def make_package(manifest: dict, files: dict[str, bytes]) -> bytes:
    """Build a package (for tests / author tooling)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest))
        for name, content in files.items(): zf.writestr(name, content)
    return buf.getvalue()
