"""Version vectors + tamper-evident change log (Group D, original impl).

No server: collaboration is local package exchange. A version vector
{actor: counter} tells whether one copy dominates another or the two
diverged concurrently (=> a 3-way merge is needed, see merge.py).
The change log is a hash chain: each entry commits to the previous
entry's hash, so edits/reordering are detectable offline.
"""
from __future__ import annotations
import hashlib, json
from dataclasses import dataclass, field

def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")

def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

@dataclass
class VersionVector:
    counters: dict = field(default_factory=dict)

    def increment(self, actor: str) -> "VersionVector":
        self.counters[actor] = self.counters.get(actor, 0) + 1
        return self

    def merged(self, other: "VersionVector") -> "VersionVector":
        keys = set(self.counters) | set(other.counters)
        return VersionVector({k: max(self.counters.get(k, 0),
                                      other.counters.get(k, 0)) for k in keys})

    def compare(self, other: "VersionVector") -> str:
        """'equal' | 'dominates' | 'dominated' | 'concurrent'"""
        keys = set(self.counters) | set(other.counters)
        ge = all(self.counters.get(k, 0) >= other.counters.get(k, 0) for k in keys)
        le = all(self.counters.get(k, 0) <= other.counters.get(k, 0) for k in keys)
        if ge and le: return "equal"
        if ge: return "dominates"
        if le: return "dominated"
        return "concurrent"

    def to_dict(self): return dict(sorted(self.counters.items()))
    @classmethod
    def from_dict(cls, d): return cls({str(k): int(v) for k, v in (d or {}).items()})

GENESIS = "0" * 64

@dataclass
class ChangeLog:
    entries: list = field(default_factory=list)  # each: dict, see append()

    @property
    def head(self) -> str:
        return self.entries[-1]["hash"] if self.entries else GENESIS

    def append(self, actor: str, op: str, path: str, detail=None) -> dict:
        entry = {"seq": len(self.entries), "actor": actor, "op": op,
                 "path": path, "detail": detail, "prev": self.head}
        entry["hash"] = sha256_hex(canonical(entry))
        self.entries.append(entry)
        return entry

    def verify(self) -> bool:
        prev = GENESIS
        for i, e in enumerate(self.entries):
            if e.get("seq") != i or e.get("prev") != prev:
                return False
            body = {k: v for k, v in e.items() if k != "hash"}
            if sha256_hex(canonical(body)) != e.get("hash"):
                return False
            prev = e["hash"]
        return True

    def since(self, head: str) -> list:
        """Entries after the given head hash (all if unknown/genesis)."""
        if head == GENESIS: return list(self.entries)
        for i, e in enumerate(self.entries):
            if e["hash"] == head: return list(self.entries[i + 1:])
        return list(self.entries)

    def to_list(self): return [dict(e) for e in self.entries]
    @classmethod
    def from_list(cls, lst): return cls([dict(e) for e in (lst or [])])
