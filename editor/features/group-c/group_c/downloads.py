"""Downloader / material manager core (original implementation).

No network access happens here: this is the local queue + verification
logic a host transport plugs into.  The host feeds received byte chunks
via `receive()` (or reports offsets for file-backed transfers); the
queue owns state transitions, resume offsets, SHA-256 verification,
retry/backoff policy, priority scheduling with a concurrency limit,
quota checks and persistence.
"""
from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from urllib.parse import urlparse, unquote


class DownloadState(str, Enum):
    QUEUED = "queued"
    RESOLVING = "resolving"      # host resolving final URL/metadata
    DOWNLOADING = "downloading"
    VERIFYING = "verifying"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


_ACTIVE = {DownloadState.RESOLVING, DownloadState.DOWNLOADING,
           DownloadState.VERIFYING}
_TERMINAL = {DownloadState.COMPLETED, DownloadState.CANCELLED}

# Legal transitions; anything else raises InvalidTransition.
_TRANSITIONS: dict[DownloadState, set[DownloadState]] = {
    DownloadState.QUEUED: {DownloadState.RESOLVING, DownloadState.PAUSED,
                           DownloadState.CANCELLED},
    DownloadState.RESOLVING: {DownloadState.DOWNLOADING,
                              DownloadState.FAILED, DownloadState.PAUSED,
                              DownloadState.CANCELLED},
    DownloadState.DOWNLOADING: {DownloadState.VERIFYING,
                                DownloadState.FAILED, DownloadState.PAUSED,
                                DownloadState.CANCELLED},
    DownloadState.VERIFYING: {DownloadState.COMPLETED,
                              DownloadState.FAILED,
                              DownloadState.CANCELLED},
    DownloadState.PAUSED: {DownloadState.QUEUED, DownloadState.CANCELLED},
    DownloadState.FAILED: {DownloadState.QUEUED, DownloadState.CANCELLED},
    DownloadState.COMPLETED: set(),
    DownloadState.CANCELLED: {DownloadState.QUEUED},
}


class DownloadError(Exception):
    pass


class InvalidTransition(DownloadError):
    pass


_UNSAFE = re.compile(r"[^A-Za-z0-9._\- ]+")


def sanitize_filename(name: str, fallback: str = "download") -> str:
    name = unquote(name).replace("\\", "/").split("/")[-1].strip()
    name = _UNSAFE.sub("_", name).strip(" .")
    if not name or name in (".", ".."):
        return fallback
    if len(name) > 180:
        stem, dot, ext = name.rpartition(".")
        name = (stem[:160] + dot + ext[:16]) if dot else name[:180]
    return name


def validate_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("https", "http"):
        raise DownloadError(f"unsupported URL scheme {parsed.scheme!r}")
    if not parsed.netloc:
        raise DownloadError("URL has no host")
    if parsed.username or parsed.password:
        raise DownloadError("URLs with embedded credentials are refused")
    return url


@dataclass
class DownloadItem:
    id: str
    url: str
    filename: str
    state: DownloadState = DownloadState.QUEUED
    total_bytes: int | None = None
    received_bytes: int = 0
    expected_sha256: str = ""
    actual_sha256: str = ""
    priority: int = 0               # higher runs first
    attempts: int = 0
    max_attempts: int = 3
    error: str = ""
    created_at: float = 0.0
    updated_at: float = 0.0
    dest_dir: str = "downloads"
    tags: list[str] = field(default_factory=list)
    _hasher: object = field(default=None, repr=False, compare=False)

    @property
    def progress(self) -> float | None:
        if not self.total_bytes:
            return None
        return min(1.0, self.received_bytes / self.total_bytes)

    @property
    def resumable(self) -> bool:
        return self.received_bytes > 0 and \
            self.state in (DownloadState.PAUSED, DownloadState.FAILED,
                           DownloadState.QUEUED)

    def backoff_seconds(self) -> float:
        """Exponential backoff for the next retry (capped, deterministic;
        host may add jitter)."""
        return min(60.0, 2.0 ** max(0, self.attempts - 1)) \
            if self.attempts else 0.0


class DownloadQueue:
    def __init__(self, max_concurrent: int = 2,
                 quota_bytes: int | None = None):
        if max_concurrent < 1:
            raise ValueError("max_concurrent must be >= 1")
        self.max_concurrent = max_concurrent
        self.quota_bytes = quota_bytes
        self.items: dict[str, DownloadItem] = {}
        self._counter = 0

    # -- enqueue ---------------------------------------------------------
    def enqueue(self, url: str, filename: str | None = None,
                total_bytes: int | None = None, expected_sha256: str = "",
                priority: int = 0, max_attempts: int = 3,
                dest_dir: str = "downloads",
                tags: list[str] | None = None) -> DownloadItem:
        validate_url(url)
        if expected_sha256 and not re.fullmatch(r"[0-9a-fA-F]{64}",
                                                expected_sha256):
            raise DownloadError("expected_sha256 must be 64 hex chars")
        if total_bytes is not None and total_bytes < 0:
            raise DownloadError("total_bytes must be >= 0")
        if self.quota_bytes is not None and total_bytes is not None:
            committed = sum(i.total_bytes or 0 for i in self.items.values()
                            if i.state not in _TERMINAL)
            if committed + total_bytes > self.quota_bytes:
                raise DownloadError("download quota exceeded")
        if filename is None:
            filename = urlparse(url).path.rsplit("/", 1)[-1] or "download"
        filename = sanitize_filename(filename)
        filename = self._dedupe_filename(filename)
        self._counter += 1
        now = time.time()
        item = DownloadItem(
            id=f"dl-{self._counter}", url=url, filename=filename,
            total_bytes=total_bytes,
            expected_sha256=expected_sha256.lower(), priority=priority,
            max_attempts=max_attempts, created_at=now, updated_at=now,
            dest_dir=dest_dir, tags=tags or [])
        self.items[item.id] = item
        return item

    def _dedupe_filename(self, filename: str) -> str:
        taken = {i.filename for i in self.items.values()
                 if i.state != DownloadState.CANCELLED}
        if filename not in taken:
            return filename
        stem, dot, ext = filename.rpartition(".")
        n = 1
        while True:
            n += 1
            candidate = f"{stem} ({n}).{ext}" if dot else f"{filename} ({n})"
            if candidate not in taken:
                return candidate

    # -- state machine -----------------------------------------------------
    def _transition(self, item: DownloadItem, to: DownloadState) -> None:
        if to not in _TRANSITIONS[item.state]:
            raise InvalidTransition(
                f"{item.id}: {item.state.value} -> {to.value} not allowed")
        item.state = to
        item.updated_at = time.time()

    def get(self, item_id: str) -> DownloadItem:
        if item_id not in self.items:
            raise DownloadError(f"no download {item_id!r}")
        return self.items[item_id]

    def active_count(self) -> int:
        return sum(1 for i in self.items.values() if i.state in _ACTIVE)

    def next_runnable(self) -> list[DownloadItem]:
        """Queued items that may start now, priority then FIFO order."""
        slots = self.max_concurrent - self.active_count()
        if slots <= 0:
            return []
        queued = [i for i in self.items.values()
                  if i.state == DownloadState.QUEUED]
        queued.sort(key=lambda i: (-i.priority, i.created_at))
        return queued[:slots]

    def start_next(self) -> list[DownloadItem]:
        started = self.next_runnable()
        for item in started:
            item.attempts += 1
            item.error = ""
            self._transition(item, DownloadState.RESOLVING)
        return started

    def resolved(self, item_id: str, total_bytes: int | None = None,
                 final_url: str | None = None) -> DownloadItem:
        item = self.get(item_id)
        if final_url:
            validate_url(final_url)
            item.url = final_url
        if total_bytes is not None:
            item.total_bytes = total_bytes
        self._transition(item, DownloadState.DOWNLOADING)
        if item._hasher is None:
            item._hasher = hashlib.sha256()
        return item

    def receive(self, item_id: str, chunk: bytes) -> DownloadItem:
        """Feed a received chunk (hash updated incrementally).  For a
        resumed transfer the host must first call `prime_hash` with the
        already-stored prefix, or verification will mismatch."""
        item = self.get(item_id)
        if item.state != DownloadState.DOWNLOADING:
            raise InvalidTransition(
                f"{item_id}: receive while {item.state.value}")
        if item._hasher is None:
            item._hasher = hashlib.sha256()
        item._hasher.update(chunk)
        item.received_bytes += len(chunk)
        item.updated_at = time.time()
        if item.total_bytes is not None and \
                item.received_bytes > item.total_bytes:
            self.fail(item_id, "received more bytes than declared total")
            raise DownloadError("received more bytes than declared total")
        return item

    def prime_hash(self, item_id: str, prefix: bytes) -> None:
        item = self.get(item_id)
        item._hasher = hashlib.sha256(prefix)
        item.received_bytes = len(prefix)

    def finish(self, item_id: str) -> DownloadItem:
        """All bytes received: verify size + hash, complete or fail."""
        item = self.get(item_id)
        self._transition(item, DownloadState.VERIFYING)
        if item.total_bytes is not None and \
                item.received_bytes != item.total_bytes:
            self._transition(item, DownloadState.FAILED)
            item.error = (f"size mismatch: {item.received_bytes} of "
                          f"{item.total_bytes} bytes")
            return item
        item.actual_sha256 = item._hasher.hexdigest() \
            if item._hasher is not None else hashlib.sha256(b"").hexdigest()
        if item.expected_sha256 and \
                item.actual_sha256 != item.expected_sha256:
            self._transition(item, DownloadState.FAILED)
            item.error = "sha256 mismatch"
            return item
        self._transition(item, DownloadState.COMPLETED)
        return item

    def fail(self, item_id: str, error: str) -> DownloadItem:
        item = self.get(item_id)
        self._transition(item, DownloadState.FAILED)
        item.error = error
        return item

    def pause(self, item_id: str) -> DownloadItem:
        item = self.get(item_id)
        self._transition(item, DownloadState.PAUSED)
        return item

    def resume(self, item_id: str) -> DownloadItem:
        item = self.get(item_id)
        self._transition(item, DownloadState.QUEUED)
        return item

    def cancel(self, item_id: str, discard_partial: bool = False
               ) -> DownloadItem:
        item = self.get(item_id)
        self._transition(item, DownloadState.CANCELLED)
        if discard_partial:
            item.received_bytes = 0
            item._hasher = None
        return item

    def retry(self, item_id: str, reset: bool = False) -> DownloadItem:
        item = self.get(item_id)
        if item.state == DownloadState.FAILED and \
                item.attempts >= item.max_attempts and not reset:
            raise DownloadError(
                f"{item_id}: max attempts ({item.max_attempts}) reached")
        self._transition(item, DownloadState.QUEUED)
        if reset:
            item.received_bytes = 0
            item._hasher = None
            item.attempts = 0
        item.error = ""
        return item

    def remove(self, item_id: str) -> bool:
        item = self.items.get(item_id)
        if item is None:
            return False
        if item.state in _ACTIVE:
            raise DownloadError("cannot remove an active download")
        del self.items[item_id]
        return True

    def summary(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for item in self.items.values():
            counts[item.state.value] = counts.get(item.state.value, 0) + 1
        return counts

    # -- persistence --------------------------------------------------------
    def to_dict(self) -> dict:
        items = []
        for item in self.items.values():
            raw = asdict(item)
            raw.pop("_hasher", None)
            raw["state"] = item.state.value
            items.append(raw)
        return {"version": 1, "max_concurrent": self.max_concurrent,
                "quota_bytes": self.quota_bytes, "counter": self._counter,
                "items": items}

    @classmethod
    def from_dict(cls, data: dict) -> "DownloadQueue":
        if data.get("version") != 1:
            raise DownloadError("unsupported download queue version")
        queue = cls(data.get("max_concurrent", 2), data.get("quota_bytes"))
        queue._counter = data.get("counter", 0)
        for raw in data.get("items", []):
            raw = dict(raw)
            raw["state"] = DownloadState(raw["state"])
            item = DownloadItem(**raw)
            # A transfer active at shutdown restarts as paused (resumable
            # from received_bytes once the host primes the hash).
            if item.state in _ACTIVE:
                item.state = DownloadState.PAUSED
            queue.items[item.id] = item
        return queue
