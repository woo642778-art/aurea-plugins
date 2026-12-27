"""Asset library: index, search, tags, collections (original code).

Host-neutral reference model.  Assets are records (path + metadata);
the library never reads file contents except through caller-supplied
hashes, so it is safe to run over any directory listing.
"""
from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass, field, asdict
from pathlib import PurePosixPath

_KIND_BY_EXT = {
    **{e: "image" for e in "png jpg jpeg webp gif bmp tif tiff heic svg"
       .split()},
    **{e: "video" for e in "mp4 mov webm mkv avi m4v".split()},
    **{e: "audio" for e in "mp3 wav m4a aac ogg flac".split()},
    **{e: "font" for e in "ttf otf woff woff2".split()},
    **{e: "project" for e in "aep json lottie".split()},
    **{e: "model3d" for e in "obj gltf glb fbx usdz".split()},
    **{e: "lut" for e in "cube 3dl".split()},
}
_TOKEN = re.compile(r"[0-9a-z가-힣]+")


def kind_for_path(path: str) -> str:
    ext = PurePosixPath(path).suffix.lower().lstrip(".")
    return _KIND_BY_EXT.get(ext, "other")


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


@dataclass
class AssetRecord:
    id: str
    path: str
    name: str = ""
    kind: str = ""
    size_bytes: int = 0
    sha256: str = ""
    tags: list[str] = field(default_factory=list)
    favorite: bool = False
    added_at: float = 0.0
    last_used_at: float = 0.0
    use_count: int = 0
    width: int = 0
    height: int = 0
    duration: float = 0.0
    source: str = "local"          # local|download|template|community

    def __post_init__(self):
        if not self.name:
            self.name = PurePosixPath(self.path).stem
        if not self.kind:
            self.kind = kind_for_path(self.path)
        self.tags = sorted({t.strip().lower() for t in self.tags if t.strip()})


class AssetLibrary:
    def __init__(self):
        self.assets: dict[str, AssetRecord] = {}
        self.collections: dict[str, list[str]] = {}

    # -- mutation ------------------------------------------------------
    def add(self, record: AssetRecord) -> AssetRecord:
        if record.id in self.assets:
            raise ValueError(f"duplicate asset id {record.id!r}")
        if not record.added_at:
            record.added_at = time.time()
        self.assets[record.id] = record
        return record

    def add_path(self, path: str, size_bytes: int = 0, sha256: str = "",
                 tags: list[str] | None = None, **kw) -> AssetRecord:
        asset_id = sha256[:16] if sha256 else hashlib.sha1(
            path.encode()).hexdigest()[:16]
        if asset_id in self.assets:
            asset_id = f"{asset_id}-{len(self.assets)}"
        return self.add(AssetRecord(asset_id, path, size_bytes=size_bytes,
                                    sha256=sha256, tags=tags or [], **kw))

    def remove(self, asset_id: str) -> bool:
        if self.assets.pop(asset_id, None) is None:
            return False
        for members in self.collections.values():
            if asset_id in members:
                members.remove(asset_id)
        return True

    def tag(self, asset_id: str, *tags: str) -> None:
        rec = self.assets[asset_id]
        rec.tags = sorted(set(rec.tags) | {t.lower() for t in tags})

    def untag(self, asset_id: str, *tags: str) -> None:
        rec = self.assets[asset_id]
        rec.tags = [t for t in rec.tags if t not in {x.lower() for x in tags}]

    def set_favorite(self, asset_id: str, favorite: bool = True) -> None:
        self.assets[asset_id].favorite = favorite

    def mark_used(self, asset_id: str, when: float | None = None) -> None:
        rec = self.assets[asset_id]
        rec.use_count += 1
        rec.last_used_at = when if when is not None else time.time()

    # -- collections ----------------------------------------------------
    def create_collection(self, name: str) -> None:
        self.collections.setdefault(name, [])

    def add_to_collection(self, name: str, asset_id: str) -> None:
        if asset_id not in self.assets:
            raise KeyError(asset_id)
        members = self.collections.setdefault(name, [])
        if asset_id not in members:
            members.append(asset_id)

    def collection_assets(self, name: str) -> list[AssetRecord]:
        return [self.assets[i] for i in self.collections.get(name, [])
                if i in self.assets]

    # -- queries ---------------------------------------------------------
    def search(self, query: str = "", kind: str | None = None,
               tags: list[str] | None = None, favorites_only: bool = False,
               min_size: int | None = None, max_size: int | None = None,
               sort: str = "relevance") -> list[AssetRecord]:
        """Token search over name/path/tags; every query token must match
        (prefix match counts).  Relevance: name hits > tag hits > path."""
        wanted = tokens(query)
        wanted_tags = {t.lower() for t in (tags or [])}
        scored: list[tuple[int, AssetRecord]] = []
        for rec in self.assets.values():
            if kind and rec.kind != kind:
                continue
            if favorites_only and not rec.favorite:
                continue
            if wanted_tags and not wanted_tags <= set(rec.tags):
                continue
            if min_size is not None and rec.size_bytes < min_size:
                continue
            if max_size is not None and rec.size_bytes > max_size:
                continue
            name_toks = tokens(rec.name)
            tag_toks = [t for tag in rec.tags for t in tokens(tag)]
            path_toks = tokens(rec.path)
            score = 0
            for tok in wanted:
                if any(t.startswith(tok) for t in name_toks):
                    score += 3
                elif any(t.startswith(tok) for t in tag_toks):
                    score += 2
                elif any(t.startswith(tok) for t in path_toks):
                    score += 1
                else:
                    break
            else:
                scored.append((score, rec))
        if sort == "relevance":
            scored.sort(key=lambda s: (-s[0], -s[1].use_count,
                                       s[1].name.lower()))
        elif sort == "recent":
            scored.sort(key=lambda s: -s[1].last_used_at)
        elif sort == "newest":
            scored.sort(key=lambda s: -s[1].added_at)
        elif sort == "name":
            scored.sort(key=lambda s: s[1].name.lower())
        elif sort == "size":
            scored.sort(key=lambda s: -s[1].size_bytes)
        else:
            raise ValueError(f"unknown sort {sort!r}")
        return [rec for _, rec in scored]

    def all_tags(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for rec in self.assets.values():
            for tag in rec.tags:
                counts[tag] = counts.get(tag, 0) + 1
        return dict(sorted(counts.items(), key=lambda kv: -kv[1]))

    def duplicates(self) -> dict[str, list[AssetRecord]]:
        """Groups sharing a sha256 (empty hashes ignored)."""
        by_hash: dict[str, list[AssetRecord]] = {}
        for rec in self.assets.values():
            if rec.sha256:
                by_hash.setdefault(rec.sha256, []).append(rec)
        return {h: rs for h, rs in by_hash.items() if len(rs) > 1}

    def total_bytes(self, kind: str | None = None) -> int:
        return sum(r.size_bytes for r in self.assets.values()
                   if kind is None or r.kind == kind)

    def prune_missing(self, existing_paths: set[str]) -> list[str]:
        """Drop records whose path no longer exists; returns removed ids."""
        removed = [i for i, r in self.assets.items()
                   if r.path not in existing_paths]
        for asset_id in removed:
            self.remove(asset_id)
        return removed

    # -- import planning --------------------------------------------------
    def plan_import(self, incoming: list[dict], dest_dir: str) -> list[dict]:
        """Decide destination names without touching the filesystem.
        Collisions (against library or within the batch) get ' (n)'
        suffixes; exact-hash duplicates are flagged as skip."""
        existing_names = {PurePosixPath(r.path).name
                          for r in self.assets.values()}
        existing_hashes = {r.sha256 for r in self.assets.values() if r.sha256}
        plan = []
        for item in incoming:
            name = PurePosixPath(item["path"]).name
            sha = item.get("sha256", "")
            if sha and sha in existing_hashes:
                plan.append({"source": item["path"], "action": "skip",
                             "reason": "duplicate hash", "dest": None})
                continue
            stem, suffix = PurePosixPath(name).stem, \
                PurePosixPath(name).suffix
            candidate, n = name, 1
            while candidate in existing_names:
                n += 1
                candidate = f"{stem} ({n}){suffix}"
            existing_names.add(candidate)
            plan.append({"source": item["path"], "action": "copy",
                         "reason": "", "dest": f"{dest_dir}/{candidate}"})
        return plan

    # -- persistence -------------------------------------------------------
    def to_dict(self) -> dict:
        return {"version": 1,
                "assets": [asdict(r) for r in self.assets.values()],
                "collections": self.collections}

    @classmethod
    def from_dict(cls, data: dict) -> "AssetLibrary":
        if data.get("version") != 1:
            raise ValueError("unsupported asset library version")
        lib = cls()
        for raw in data.get("assets", []):
            lib.add(AssetRecord(**raw))
        lib.collections = {k: [i for i in v if i in lib.assets]
                           for k, v in data.get("collections", {}).items()}
        return lib
