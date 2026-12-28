"""Collaboration: 3-way merge + conflict model + realtime relay
(residual slice D, item 3).

Three layers, honestly scoped:

1. ``merge3(base, ours, theirs)`` — a real 3-way merge over the
   scene document (dict form: scene attrs + layers keyed by id,
   each layer a nested dict).  Non-conflicting edits from both
   sides combine; same-field divergent edits, delete-vs-edit and
   add-add with different content become explicit conflicts.
   Nothing is silently dropped: the merged document keeps *ours*
   for conflicted fields and the conflict list carries all three
   values for the UI.

2. ``resolve(merged, conflicts, choices)`` — apply per-conflict
   choices ('ours' | 'theirs' | 'base') from the conflict UI.

3. Realtime relay — a small line-delimited-JSON TCP server/client
   (``RelayServer`` / ``RelayClient``) that a device can host on
   the LAN: rooms, presence, op broadcast with per-client sequence
   numbers and a version vector, late-joiner snapshot request.
   Limits, stated plainly: no accounts/auth (room code only), no
   TLS, no NAT traversal, no server-side persistence or OT/CRDT
   transform — ops are scene-field assignments applied
   last-writer-wins per field with (lamport, clientId) ordering,
   which converges for field edits but not for structural edits
   (layer add/remove races resolve by the same ordering and may
   need the 3-way merge on reconnect).  A hosted, authenticated,
   persistent service is out of scope for a local implementation.
"""
from __future__ import annotations

import copy
import json
import socket
import threading

MISSING = object()


def _merge_value(path, base, ours, theirs, conflicts):
    if ours == theirs:
        return copy.deepcopy(ours)
    if base == ours:
        return copy.deepcopy(theirs)
    if base == theirs:
        return copy.deepcopy(ours)
    if isinstance(base, dict) and isinstance(ours, dict) \
            and isinstance(theirs, dict):
        out = {}
        for key in sorted(set(base) | set(ours) | set(theirs)):
            merged = _merge_value(path + (key,), base.get(key, MISSING),
                                  ours.get(key, MISSING),
                                  theirs.get(key, MISSING), conflicts)
            if merged is not MISSING:
                out[key] = merged
        return out
    conflicts.append({
        "path": list(path), "kind": "value",
        "base": None if base is MISSING else copy.deepcopy(base),
        "ours": None if ours is MISSING else copy.deepcopy(ours),
        "theirs": None if theirs is MISSING else copy.deepcopy(theirs),
    })
    return copy.deepcopy(ours)


def merge3(base, ours, theirs):
    """3-way merge of scene dicts. Returns (merged, conflicts).

    Scene shape: {"attrs": {...}, "layers": [ {id, ...}, ... ]}.
    Layer order: ours' order, with theirs-only layers inserted at
    their relative position; a pure reorder on one side wins, a
    divergent reorder on both sides is a conflict on path
    ["layerOrder"].
    """
    conflicts = []
    merged = {"attrs": _merge_value(("attrs",), base.get("attrs", {}),
                                    ours.get("attrs", {}),
                                    theirs.get("attrs", {}), conflicts)}
    def by_id(scene):
        return {l["id"]: l for l in scene.get("layers", [])}
    b, o, t = by_id(base), by_id(ours), by_id(theirs)
    result = {}
    for lid in sorted(set(b) | set(o) | set(t), key=str):
        bl, ol, tl = b.get(lid), o.get(lid), t.get(lid)
        if ol == tl:
            if ol is not None:
                result[lid] = copy.deepcopy(ol)
        elif bl == ol:            # only theirs changed (or deleted)
            if tl is not None:
                result[lid] = copy.deepcopy(tl)
        elif bl == tl:            # only ours changed (or deleted)
            if ol is not None:
                result[lid] = copy.deepcopy(ol)
        elif bl is None:          # added on both sides, differently
            conflicts.append({"path": ["layers", lid], "kind": "add-add",
                              "base": None, "ours": copy.deepcopy(ol),
                              "theirs": copy.deepcopy(tl)})
            result[lid] = copy.deepcopy(ol)
        elif ol is None or tl is None:   # delete vs edit
            conflicts.append({"path": ["layers", lid],
                              "kind": "delete-edit",
                              "base": copy.deepcopy(bl),
                              "ours": copy.deepcopy(ol),
                              "theirs": copy.deepcopy(tl)})
            # Keep the edited copy: deleting work silently is worse
            # than keeping a layer the UI can ask about.
            result[lid] = copy.deepcopy(ol if ol is not None else tl)
        else:
            result[lid] = _merge_value(("layers", lid), bl, ol, tl,
                                       conflicts)
    order_b = [l["id"] for l in base.get("layers", [])]
    order_o = [l["id"] for l in ours.get("layers", [])]
    order_t = [l["id"] for l in theirs.get("layers", [])]
    keep = set(result)
    def filtered(order):
        return [i for i in order if i in keep]
    if filtered(order_o) == filtered(order_t):
        order = filtered(order_o)
    elif filtered(order_b) == filtered(order_o):
        order = filtered(order_t)
    elif filtered(order_b) == filtered(order_t):
        order = filtered(order_o)
    else:
        conflicts.append({"path": ["layerOrder"], "kind": "value",
                          "base": filtered(order_b),
                          "ours": filtered(order_o),
                          "theirs": filtered(order_t)})
        order = filtered(order_o)
    for lid in result:            # layers neither order listed (new)
        if lid not in order:
            order.append(lid)
    merged["layers"] = [result[lid] for lid in order]
    return merged, conflicts


def resolve(merged, conflicts, choices):
    """Apply conflict choices: {index: 'ours'|'theirs'|'base'}.

    Unchosen conflicts keep the merged (ours / edited-copy) value.
    Returns a new scene dict.
    """
    out = copy.deepcopy(merged)
    for index, conflict in enumerate(conflicts):
        choice = choices.get(index, choices.get(str(index)))
        if choice not in ("ours", "theirs", "base"):
            continue
        value = conflict[choice]
        path = conflict["path"]
        if path == ["layerOrder"]:
            by_id = {l["id"]: l for l in out["layers"]}
            order = [i for i in (value or []) if i in by_id]
            order += [i for i in by_id if i not in order]
            out["layers"] = [by_id[i] for i in order]
        elif len(path) >= 2 and path[0] == "layers":
            lid = path[1]
            if len(path) == 2:
                out["layers"] = [l for l in out["layers"]
                                 if l["id"] != lid]
                if value is not None:
                    out["layers"].append(copy.deepcopy(value))
            else:
                for layer in out["layers"]:
                    if layer["id"] == lid:
                        node = layer
                        for key in path[2:-1]:
                            node = node.setdefault(key, {})
                        if value is None:
                            node.pop(path[-1], None)
                        else:
                            node[path[-1]] = copy.deepcopy(value)
        elif path and path[0] == "attrs":
            node = out.setdefault("attrs", {})
            for key in path[1:-1]:
                node = node.setdefault(key, {})
            if len(path) > 1:
                if value is None:
                    node.pop(path[-1], None)
                else:
                    node[path[-1]] = copy.deepcopy(value)
    return out


# ------------------------------------------------------------ realtime

class OpLog:
    """Field-assignment ops with (lamport, client) LWW convergence."""

    def __init__(self, client_id):
        self.client_id = client_id
        self.lamport = 0
        self.vector = {}          # client -> highest seq applied
        self.fields = {}          # path tuple -> (stamp, value)
        self.seq = 0

    def local_op(self, path, value):
        self.lamport += 1
        self.seq += 1
        op = {"client": self.client_id, "seq": self.seq,
              "lamport": self.lamport, "path": list(path),
              "value": value}
        self.apply(op)
        return op

    def apply(self, op):
        """Apply a (possibly remote) op. True if it changed state."""
        self.lamport = max(self.lamport, int(op.get("lamport", 0)))
        client = op.get("client")
        if client is not None:
            if op.get("seq", 0) <= self.vector.get(client, 0):
                return False      # duplicate / already seen
            self.vector[client] = op["seq"]
        key = tuple(op["path"])
        stamp = (int(op.get("lamport", 0)), str(client))
        current = self.fields.get(key)
        if current is not None and current[0] >= stamp:
            return False          # older writer loses, deterministically
        self.fields[key] = (stamp, copy.deepcopy(op.get("value")))
        return True

    def snapshot(self):
        return {"vector": dict(self.vector),
                "fields": {"/".join(map(str, k)): v[1]
                           for k, v in self.fields.items()}}


class RelayServer:
    """Threaded TCP relay: rooms by code, presence, op broadcast.

    Wire format: one JSON object per line.
      client -> {"type":"join","room":..,"client":..}
                {"type":"op","op":{...}}
                {"type":"snapshot-request"}
      server -> {"type":"joined","peers":[...]}
                {"type":"presence","peers":[...]}
                {"type":"op","op":{...}}        (to other peers)
                {"type":"snapshot-request","from":client}
    """

    def __init__(self, host="127.0.0.1", port=0):
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((host, port))
        self._sock.listen(16)
        self.port = self._sock.getsockname()[1]
        self._rooms = {}          # room -> {client: conn}
        self._lock = threading.Lock()
        self._running = True
        self._thread = threading.Thread(target=self._accept, daemon=True)

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self._running = False
        try:
            self._sock.close()
        except OSError:
            pass
        with self._lock:
            for peers in self._rooms.values():
                for conn in peers.values():
                    try:
                        conn.close()
                    except OSError:
                        pass
            self._rooms.clear()

    def _accept(self):
        while self._running:
            try:
                conn, _ = self._sock.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(conn,),
                             daemon=True).start()

    def _send(self, conn, obj):
        try:
            conn.sendall((json.dumps(obj) + "\n").encode())
        except OSError:
            pass

    def _broadcast(self, room, obj, skip=None):
        with self._lock:
            targets = [c for cid, c in self._rooms.get(room, {}).items()
                       if cid != skip]
        for conn in targets:
            self._send(conn, obj)

    def _serve(self, conn):
        room = client = None
        buf = b""
        try:
            while self._running:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if not line.strip():
                        continue
                    try:
                        msg = json.loads(line)
                    except ValueError:
                        continue
                    if msg.get("type") == "join":
                        room = str(msg.get("room") or "default")
                        client = str(msg.get("client") or "anon")
                        with self._lock:
                            self._rooms.setdefault(room, {})[client] = conn
                            peers = sorted(self._rooms[room])
                        self._send(conn, {"type": "joined", "peers": peers})
                        self._broadcast(room, {"type": "presence",
                                               "peers": peers}, skip=client)
                    elif room and msg.get("type") == "op":
                        self._broadcast(room, {"type": "op",
                                               "op": msg.get("op")},
                                        skip=client)
                    elif room and msg.get("type") == "snapshot-request":
                        self._broadcast(room, {"type": "snapshot-request",
                                               "from": client}, skip=client)
                    elif room and msg.get("type") == "snapshot":
                        self._broadcast(room, {"type": "snapshot",
                                               "from": client,
                                               "snapshot": msg.get("snapshot")},
                                        skip=client)
        except OSError:
            pass
        finally:
            if room and client:
                with self._lock:
                    peers = self._rooms.get(room, {})
                    peers.pop(client, None)
                    remaining = sorted(peers)
                self._broadcast(room, {"type": "presence",
                                       "peers": remaining})
            try:
                conn.close()
            except OSError:
                pass


class RelayClient:
    def __init__(self, host, port, room, client_id, on_op=None,
                 on_presence=None):
        self.client_id = client_id
        self.log = OpLog(client_id)
        self.on_op = on_op
        self.on_presence = on_presence
        self.peers = []
        self._sock = socket.create_connection((host, port), timeout=10)
        self._send({"type": "join", "room": room, "client": client_id})
        self._running = True
        self._thread = threading.Thread(target=self._read, daemon=True)
        self._thread.start()

    def _send(self, obj):
        self._sock.sendall((json.dumps(obj) + "\n").encode())

    def publish(self, path, value):
        op = self.log.local_op(path, value)
        self._send({"type": "op", "op": op})
        return op

    def request_snapshot(self):
        self._send({"type": "snapshot-request"})

    def _read(self):
        buf = b""
        try:
            while self._running:
                chunk = self._sock.recv(65536)
                if not chunk:
                    return
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if not line.strip():
                        continue
                    msg = json.loads(line)
                    if msg.get("type") in ("joined", "presence"):
                        self.peers = msg.get("peers", [])
                        if self.on_presence:
                            self.on_presence(self.peers)
                    elif msg.get("type") == "op" and msg.get("op"):
                        if self.log.apply(msg["op"]) and self.on_op:
                            self.on_op(msg["op"])
                    elif msg.get("type") == "snapshot-request":
                        self._send({"type": "snapshot",
                                    "snapshot": self.log.snapshot()})
        except (OSError, ValueError):
            return

    def close(self):
        self._running = False
        try:
            self._sock.close()
        except OSError:
            pass
