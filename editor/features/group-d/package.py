"""Project package export/import (Group D, original impl).

A shareable package is a deterministic ZIP:
  manifest.json   format, project id/name, version vector, change-log
                  head, per-file {path, bytes, sha256}
  project.json    the project document (layers/keyframes/effects/...)
  changelog.json  hash-chained change log (versioning.ChangeLog)
  assets/<path>   binary assets referenced by the project

Import verifies every hash, rejects path traversal / absolute paths /
duplicate entries / unlisted files, and verifies the change-log chain
against the manifest head. No server, no accounts: sharing = sending
the file; concurrent edits are reconciled by merge.three_way_merge.
"""
from __future__ import annotations
import io, json, zipfile
try:
    from .versioning import VersionVector, ChangeLog, canonical, sha256_hex
except ImportError:
    from versioning import VersionVector, ChangeLog, canonical, sha256_hex

FORMAT = "tm-share-package"
FORMAT_VERSION = 1
_FIXED_DATE = (1980, 1, 1, 0, 0, 0)  # deterministic archives

class PackageError(ValueError):
    pass

def _safe_rel(path: str) -> str:
    p = path.replace("\\", "/")
    if p.startswith("/") or ":" in p.split("/")[0] or ".." in p.split("/"):
        raise PackageError(f"unsafe path: {path!r}")
    return p

def export_package(project: dict, assets: dict | None = None,
                   vector: VersionVector | None = None,
                   changelog: ChangeLog | None = None) -> bytes:
    assets = assets or {}
    files = {"project.json": canonical(project),
             "changelog.json": canonical((changelog or ChangeLog()).to_list())}
    for path, data in sorted(assets.items()):
        files["assets/" + _safe_rel(path)] = bytes(data)
    manifest = {
        "format": FORMAT, "formatVersion": FORMAT_VERSION,
        "projectId": project.get("id"), "projectName": project.get("name"),
        "versionVector": (vector or VersionVector()).to_dict(),
        "changeLogHead": (changelog or ChangeLog()).head,
        "files": [{"path": p, "bytes": len(b), "sha256": sha256_hex(b)}
                  for p, b in sorted(files.items())],
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path, data in [("manifest.json", canonical(manifest))] + sorted(files.items()):
            info = zipfile.ZipInfo(path, date_time=_FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    return buf.getvalue()

def import_package(data: bytes) -> dict:
    """Returns {manifest, project, assets, vector, changelog} or raises."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise PackageError(f"not a package: {e}") from e
    names = z.namelist()
    if len(names) != len(set(names)):
        raise PackageError("duplicate entries")
    for n in names:
        _safe_rel(n)
    if "manifest.json" not in names:
        raise PackageError("missing manifest.json")
    manifest = json.loads(z.read("manifest.json"))
    if manifest.get("format") != FORMAT or manifest.get("formatVersion") != FORMAT_VERSION:
        raise PackageError("unsupported package format/version")
    listed = {f["path"]: f for f in manifest.get("files", [])}
    extra = set(names) - set(listed) - {"manifest.json"}
    if extra:
        raise PackageError(f"unlisted files: {sorted(extra)}")
    blobs = {}
    for path, meta in listed.items():
        _safe_rel(path)
        if path not in names:
            raise PackageError(f"missing file: {path}")
        blob = z.read(path)
        if len(blob) != meta["bytes"] or sha256_hex(blob) != meta["sha256"]:
            raise PackageError(f"hash/size mismatch: {path}")
        blobs[path] = blob
    project = json.loads(blobs["project.json"])
    changelog = ChangeLog.from_list(json.loads(blobs.get("changelog.json", b"[]")))
    if not changelog.verify():
        raise PackageError("change log chain broken")
    if changelog.head != manifest.get("changeLogHead"):
        raise PackageError("change log head != manifest")
    assets = {p[len("assets/"):]: b for p, b in blobs.items()
              if p.startswith("assets/")}
    return {"manifest": manifest, "project": project, "assets": assets,
            "vector": VersionVector.from_dict(manifest.get("versionVector")),
            "changelog": changelog}
