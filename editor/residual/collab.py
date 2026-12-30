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

Residual slice H adds, as real computation (stdlib only):

4. Auth — HMAC-SHA256 room tokens (``issue_room_token`` /
   ``verify_room_token``) bound to room + client + scope
   (``edit``/``view``) with expiry; per-room secrets derived from
   a master secret (``derive_room_secret``).  The relay enforces
   the token on join, the scope on every op, and that an op's
   ``client`` matches the authenticated connection (no spoofing
   another peer).  Tokens are bearer credentials: whoever holds
   one is that client until it expires, so they must travel over
   TLS or a trusted LAN.  There are still no user accounts.

5. TLS — ``RelayServer(tls_context=...)`` /
   ``RelayClient(tls_context=..., server_hostname=...)`` wrap the
   socket with stdlib ``ssl`` (TLS >= 1.2), with CA verification,
   optional mutual TLS, and certificate-fingerprint pinning for
   self-signed host certificates.  ``generate_self_signed_cert``
   mints a real EC P-256 X.509 certificate in pure Python (stdlib
   ``ssl`` cannot generate certificates), so a LAN host needs no
   external tooling; the fingerprint must reach joiners out of
   band or pinning proves nothing.  TLS terminates at the relay:
   the relay sees ops in cleartext (no end-to-end encryption).

6. CRDT — ``SceneCRDT``: per-property LWW registers ordered by
   (lamport, client), an observed-remove set for layer existence
   (concurrent re-add beats remove; a concurrent property edit
   does not resurrect a removed layer), an RGA sequence for layer
   order (concurrent inserts/moves converge to one deterministic
   order, each layer emitted once), causal delivery buffering
   keyed on a version vector, state-based snapshot merge (join:
   commutative, idempotent), and ``ops_since`` anti-entropy.
   Structural races therefore converge under any delivery order
   with duplicates, unlike the plain field ``OpLog`` (kept for
   compatibility).  History can be pruned only up to a vector
   every peer has acknowledged (``prune_history``); tombstone GC
   under causal stability is item 8.

7. STUN (RFC 5389) — binding-request encode/decode with
   XOR-MAPPED-ADDRESS, MESSAGE-INTEGRITY (HMAC-SHA1) and
   FINGERPRINT (CRC32), plus a UDP ``stun_binding_request`` that
   discovers the reflexive (public) address.  Limits, stated
   plainly: this function is address discovery only; ICE checks
   and TURN allocation live in ``residual/ice.py`` (item 10).
   Symmetric NATs assign a
   different mapping per destination, so a discovered address
   may be unreachable from a peer; a relay (this module's
   ``RelayServer`` on a reachable host) is still required there.

Residual slice K adds:

8. CRDT tombstone GC under causal stability
   (``SceneCRDT.gc_tombstones`` / ``create_gc_op``).  Collection
   is refused unless every member has acknowledged a version
   vector and this replica has applied everything those acks
   cover; the stable frontier is the componentwise minimum ack.
   Only frontier-dominated tombstones go: dead OR-Set layer
   records (with their dominated property registers), deleted
   LWW registers, and RGA nodes that are tombstoned *and* leaves
   (a non-leaf node stays as a structural placeholder so layer
   order is preserved exactly, and is collected by a later GC
   once its children are gone).  The frontier is recorded and
   carried in snapshots; snapshot merges filter dominated
   entries a stale peer still holds, so collected state does not
   resurrect.  ``create_gc_op`` replicates the collection as a
   CRDT op (its causal deps include everything the acks cover),
   which is the multi-replica-safe path: every replica purges
   the same frontier-dominated set, so a layer re-added after GC
   is a fresh incarnation without its pre-GC properties on all
   replicas alike.  Calling ``gc_tombstones`` locally on only
   some replicas can diverge materialisation after such a
   re-add until the others collect the same frontier.  A member
   that never acks blocks GC; removing a member is an operator
   assertion that it will not return with pre-frontier state
   (it must rejoin from a snapshot at or past the frontier).

9. End-to-end encryption (``residual/e2e.py``, wired into
   ``RelayClient(e2e=True)``): X25519 + Ed25519 identities with
   TOFU pinning, sender-key distribution encrypted per peer,
   ratcheting ChaCha20-Poly1305 envelopes, each Ed25519-signed.
   The relay forwards ``e2e``/``e2e-hello``/``e2e-key`` payloads
   opaquely and stamps the authenticated sender; it holds no
   key that decrypts ops, snapshots or sync payloads.  In E2E
   mode plaintext CRDT ops/snapshot answers are refused
   (downgrade protection).  Limits (see e2e.py): first-contact
   identity substitution by a malicious relay is only detectable
   by out-of-band fingerprint comparison; room/client/presence/
   timing metadata stays visible to the relay; direct ops are
   sender-authenticated, but sync/snapshot payloads are vouched
   for by the sending member (per-op signing not implemented).

10. ICE/TURN (``residual/ice.py``): candidate gathering, pair
    formation/pruning, connectivity checks with nomination and
    consent freshness, and a TURN client including the 401
    long-term-credential allocate flow.  Signalling rides the
    relay's opaque ``signal`` messages.  A real relayed
    allocation needs TURN credentials and a reachable server;
    without them only the challenge path runs (stated in ice.py).

Still out of scope: server-side persistence, user accounts, and
a hosted service.
"""
from __future__ import annotations

import base64
import binascii
import copy
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import socket
import ssl
import struct
import threading
import time

try:
    from . import e2e as _e2e
except ImportError:                     # imported as a top module
    import e2e as _e2e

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




# ------------------------------------------------------------ auth

class AuthError(Exception):
    """Room-token verification failure; ``code`` is machine-readable."""

    def __init__(self, code, message=""):
        super().__init__(message or code)
        self.code = code


def _b64u(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(text):
    if not isinstance(text, str) or not text:
        raise AuthError("malformed", "empty token segment")
    try:
        return base64.urlsafe_b64decode(
            text + "=" * (-len(text) % 4))
    except (ValueError, binascii.Error):
        raise AuthError("malformed", "bad base64url segment")


def _secret_bytes(secret):
    if isinstance(secret, str):
        secret = secret.encode("utf-8")
    if not isinstance(secret, (bytes, bytearray)) or len(secret) < 16:
        raise ValueError("room secret must be at least 16 bytes")
    return bytes(secret)


def derive_room_secret(master_secret, room):
    """Per-room secret from a master secret (room isolation: a token
    minted for one room cannot be re-signed for another, and leaking
    one room secret does not expose the master or other rooms)."""
    return hmac.new(_secret_bytes(master_secret),
                    b"aurea-collab-room\0" + str(room).encode("utf-8"),
                    hashlib.sha256).digest()


def issue_room_token(secret, room, client, ttl_seconds=3600,
                     scope="edit", now=None):
    """Mint a bearer token: ``v1.<b64url payload>.<b64url HMAC>``.

    Payload binds room, client, scope (``edit`` may publish ops,
    ``view`` may only receive) and expiry.  Hand the token, not the
    secret, to the joining device.
    """
    if scope not in ("edit", "view"):
        raise ValueError("scope must be 'edit' or 'view'")
    if ttl_seconds <= 0:
        raise ValueError("ttl_seconds must be positive")
    now = int(time.time() if now is None else now)
    payload = {"v": 1, "room": str(room), "client": str(client),
               "scope": scope, "iat": now, "exp": now + int(ttl_seconds),
               "nonce": secrets.token_hex(8)}
    body = _b64u(json.dumps(payload, sort_keys=True,
                            separators=(",", ":")).encode())
    sig = hmac.new(_secret_bytes(secret),
                   ("v1." + body).encode("ascii"),
                   hashlib.sha256).digest()
    return "v1." + body + "." + _b64u(sig)


def verify_room_token(secret, token, room=None, client=None, now=None,
                      clock_skew=30):
    """Verify a room token; return its payload or raise AuthError.

    The signature is checked (constant-time) before any payload
    field is trusted.
    """
    if not isinstance(token, str):
        raise AuthError("malformed", "token is not a string")
    parts = token.split(".")
    if len(parts) != 3 or parts[0] != "v1":
        raise AuthError("malformed", "expected v1.<payload>.<sig>")
    expected = hmac.new(_secret_bytes(secret),
                        ("v1." + parts[1]).encode("ascii"),
                        hashlib.sha256).digest()
    if not hmac.compare_digest(expected, _b64u_decode(parts[2])):
        raise AuthError("bad_signature")
    try:
        payload = json.loads(_b64u_decode(parts[1]))
    except (ValueError, UnicodeDecodeError):
        raise AuthError("malformed", "payload is not JSON")
    if not isinstance(payload, dict) or payload.get("v") != 1:
        raise AuthError("malformed", "unknown payload version")
    if payload.get("scope") not in ("edit", "view"):
        raise AuthError("bad_scope")
    now = int(time.time() if now is None else now)
    if now > int(payload.get("exp", 0)) + clock_skew:
        raise AuthError("expired")
    if now + clock_skew < int(payload.get("iat", 0)):
        raise AuthError("not_yet_valid")
    if room is not None and payload.get("room") != str(room):
        raise AuthError("room_mismatch")
    if client is not None and payload.get("client") != str(client):
        raise AuthError("client_mismatch")
    return payload


# ------------------------------------------------- TLS certificates
# stdlib ssl wraps sockets but cannot mint certificates, so a LAN
# host with no CA and no openssl binary would have nothing to
# present.  The generator below is a real (if minimal) X.509
# self-signed EC P-256 certificate: RFC 6979 deterministic ECDSA
# over SHA-256, DER-encoded by hand, loadable by ssl/OpenSSL and
# usable both as the server certificate and as the client's trust
# anchor (CA:TRUE) or pinned by fingerprint.

_P256_P = (0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff)
_P256_A = _P256_P - 3
_P256_B = 0x5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b
_P256_G = (0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296,
           0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5)
_P256_N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551


def _ec_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and (y1 + y2) % _P256_P == 0:
        return None
    if p1 == p2:
        slope = (3 * x1 * x1 + _P256_A) * pow(2 * y1, -1, _P256_P)
    else:
        slope = (y2 - y1) * pow(x2 - x1, -1, _P256_P)
    slope %= _P256_P
    x3 = (slope * slope - x1 - x2) % _P256_P
    return x3, (slope * (x1 - x3) - y1) % _P256_P


def _ec_mul(k, point=_P256_G):
    result = None
    addend = point
    while k:
        if k & 1:
            result = _ec_add(result, addend)
        addend = _ec_add(addend, addend)
        k >>= 1
    return result


def _rfc6979_k(private, digest):
    """Deterministic ECDSA nonce (RFC 6979, HMAC-SHA256)."""
    bx = private.to_bytes(32, "big")
    bh = (int.from_bytes(digest, "big") % _P256_N).to_bytes(32, "big")
    v, k = b"\x01" * 32, b"\x00" * 32
    k = hmac.new(k, v + b"\x00" + bx + bh, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()
    k = hmac.new(k, v + b"\x01" + bx + bh, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()
    while True:
        v = hmac.new(k, v, hashlib.sha256).digest()
        candidate = int.from_bytes(v, "big")
        if 1 <= candidate < _P256_N:
            return candidate
        k = hmac.new(k, v + b"\x00", hashlib.sha256).digest()
        v = hmac.new(k, v, hashlib.sha256).digest()


def _ecdsa_sign(private, digest):
    z = int.from_bytes(digest, "big")
    k = _rfc6979_k(private, digest)
    r = _ec_mul(k)[0] % _P256_N
    s = (pow(k, -1, _P256_N) * (z + r * private)) % _P256_N
    if s > _P256_N // 2:            # low-s normal form
        s = _P256_N - s
    return r, s


def _der_len(n):
    if n < 0x80:
        return bytes([n])
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(raw)]) + raw


def _tlv(tag, content):
    return bytes([tag]) + _der_len(len(content)) + content


def _der_seq(*items):
    return _tlv(0x30, b"".join(items))


def _der_set(*items):
    return _tlv(0x31, b"".join(sorted(items)))


def _der_int(value):
    raw = value.to_bytes(max(1, (value.bit_length() + 7) // 8), "big")
    if raw[0] & 0x80:
        raw = b"\x00" + raw
    return _tlv(0x02, raw)


def _der_oid(arcs):
    out = bytes([40 * arcs[0] + arcs[1]])
    for arc in arcs[2:]:
        chunk = [arc & 0x7f]
        arc >>= 7
        while arc:
            chunk.append(0x80 | (arc & 0x7f))
            arc >>= 7
        out += bytes(reversed(chunk))
    return _tlv(0x06, out)


def _der_utf8(text):
    return _tlv(0x0c, text.encode("utf-8"))


def _der_bool(value):
    return _tlv(0x01, b"\xff" if value else b"\x00")


def _der_octet(data):
    return _tlv(0x04, data)


def _der_bitstring(data, unused=0):
    return _tlv(0x03, bytes([unused]) + data)


def _der_time(epoch):
    t = time.gmtime(epoch)
    if 1950 <= t.tm_year < 2050:
        return _tlv(0x17, time.strftime("%y%m%d%H%M%SZ", t).encode())
    return _tlv(0x18, time.strftime("%Y%m%d%H%M%SZ", t).encode())


def _der_explicit(number, content):
    return _tlv(0xa0 + number, content)


def _pem(label, der):
    body = base64.encodebytes(der).decode("ascii")
    return "-----BEGIN %s-----\n%s-----END %s-----\n" % (label, body, label)


def cert_fingerprint(der_bytes):
    """SHA-256 fingerprint (lowercase hex) of a DER certificate."""
    return hashlib.sha256(der_bytes).hexdigest()


def generate_self_signed_cert(common_name="aurea-collab",
                              dns_names=("localhost",),
                              ip_addresses=("127.0.0.1",),
                              validity_days=365, now=None):
    """Mint a self-signed EC P-256 certificate + PKCS#8 key (PEM).

    Returns dict(cert_pem, key_pem, fingerprint, serial, not_after).
    SANs cover ``dns_names``/``ip_addresses`` so hostname checking
    passes for those names; joiners either trust the cert file as
    a CA or pin ``fingerprint`` (delivered out of band).
    """
    now = int(time.time() if now is None else now)
    not_before, not_after = now - 300, now + validity_days * 86400
    private = secrets.randbelow(_P256_N - 1) + 1
    pub_x, pub_y = _ec_mul(private)
    pub_bytes = b"\x04" + pub_x.to_bytes(32, "big") \
        + pub_y.to_bytes(32, "big")
    serial = int.from_bytes(secrets.token_bytes(16), "big") \
        & ((1 << 127) - 1) or 1
    sig_alg = _der_seq(_der_oid([1, 2, 840, 10045, 4, 3, 2]))  # ecdsa-SHA256
    name = _der_seq(_der_set(_der_seq(_der_oid([2, 5, 4, 3]),
                                      _der_utf8(common_name))))
    spki = _der_seq(
        _der_seq(_der_oid([1, 2, 840, 10045, 2, 1]),     # id-ecPublicKey
                 _der_oid([1, 2, 840, 10045, 3, 1, 7])),  # prime256v1
        _der_bitstring(pub_bytes))
    san_entries = [_tlv(0x82, d.encode("ascii")) for d in dns_names]
    san_entries += [_tlv(0x87, ipaddress.ip_address(ip).packed)
                    for ip in ip_addresses]
    extensions = _der_seq(
        # basicConstraints CA:TRUE (usable as its own trust anchor)
        _der_seq(_der_oid([2, 5, 29, 19]), _der_bool(True),
                 _der_octet(_der_seq(_der_bool(True), _der_int(0)))),
        # keyUsage: digitalSignature + keyCertSign + cRLSign
        _der_seq(_der_oid([2, 5, 29, 15]), _der_bool(True),
                 _der_octet(_der_bitstring(b"\x86", unused=1))),
        # extKeyUsage: serverAuth + clientAuth (mTLS capable)
        _der_seq(_der_oid([2, 5, 29, 37]),
                 _der_octet(_der_seq(
                     _der_oid([1, 3, 6, 1, 5, 5, 7, 3, 1]),
                     _der_oid([1, 3, 6, 1, 5, 5, 7, 3, 2])))),
        _der_seq(_der_oid([2, 5, 29, 17]),
                 _der_octet(_der_seq(*san_entries))),
    )
    tbs = _der_seq(
        _der_explicit(0, _der_int(2)),                    # v3
        _der_int(serial), sig_alg, name,
        _der_seq(_der_time(not_before), _der_time(not_after)),
        name, spki, _der_explicit(3, extensions))
    r, s = _ecdsa_sign(private, hashlib.sha256(tbs).digest())
    cert_der = _der_seq(tbs, sig_alg,
                        _der_bitstring(_der_seq(_der_int(r), _der_int(s))))
    sec1 = _der_seq(_der_int(1), _der_octet(private.to_bytes(32, "big")),
                    _tlv(0xa1, _der_bitstring(pub_bytes)))
    pkcs8 = _der_seq(
        _der_int(0),
        _der_seq(_der_oid([1, 2, 840, 10045, 2, 1]),
                 _der_oid([1, 2, 840, 10045, 3, 1, 7])),
        _der_octet(sec1))
    return {"cert_pem": _pem("CERTIFICATE", cert_der),
            "key_pem": _pem("PRIVATE KEY", pkcs8),
            "fingerprint": cert_fingerprint(cert_der),
            "serial": serial, "not_after": not_after}


def write_tls_files(directory, cert=None, **cert_kwargs):
    """Generate (or take) a cert and write cert.pem/key.pem.

    The key file is created 0o600.  Returns (cert_path, key_path,
    cert_dict).
    """
    cert = cert or generate_self_signed_cert(**cert_kwargs)
    os.makedirs(directory, exist_ok=True)
    cert_path = os.path.join(directory, "cert.pem")
    key_path = os.path.join(directory, "key.pem")
    with open(cert_path, "w") as fh:
        fh.write(cert["cert_pem"])
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, cert["key_pem"].encode())
    finally:
        os.close(fd)
    os.chmod(key_path, 0o600)
    return cert_path, key_path, cert


def make_server_tls_context(certfile, keyfile, cafile=None,
                            require_client_cert=False):
    """TLS >= 1.2 server context; ``cafile`` enables client-cert
    verification (mutual TLS when ``require_client_cert``)."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(certfile, keyfile)
    if cafile:
        ctx.load_verify_locations(cafile=cafile)
        ctx.verify_mode = ssl.CERT_REQUIRED if require_client_cert \
            else ssl.CERT_OPTIONAL
    elif require_client_cert:
        raise ValueError("require_client_cert needs cafile")
    return ctx


def make_client_tls_context(cafile=None, certfile=None, keyfile=None,
                            insecure=False):
    """TLS >= 1.2 client context.  ``insecure=True`` disables CA and
    hostname checks and is only safe combined with fingerprint
    pinning (``RelayClient(cert_fingerprint=...)``), which the
    client verifies before sending anything."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    if insecure:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    elif cafile:
        ctx.load_verify_locations(cafile=cafile)
    else:
        ctx.load_default_certs()
    if certfile:
        ctx.load_cert_chain(certfile, keyfile)
    return ctx



# ------------------------------------------------------------ CRDT

HEAD = object()   # add/move position sentinel: before every layer


class SceneCRDT:
    """Convergent scene document (see module docstring, item 6).

    Ops are plain JSON dicts; deliver them in any order, any number
    of times.  ``apply`` returns ``"applied"``, ``"buffered"``
    (causal predecessors missing — it will drain automatically) or
    ``"duplicate"``.
    """

    def __init__(self, client_id, members=None):
        self.client_id = str(client_id)
        self.seq = 0
        self.lamport = 0
        self.vector = {}        # client -> highest contiguous seq
        self.registers = {}     # path -> (stamp, value, deleted, seq)
        self.layers = {}        # str(id) -> {id, adds{tag:stamp},
                                #   removed:set(tag), removes:set(tag)}
        self.nodes = {}         # node id -> RGA node dict
        self.pending = []       # buffered ops awaiting predecessors
        self.history = []       # applied ops, for ops_since()
        # GC membership: every member must ack before tombstones
        # are causally stable (see gc_tombstones).
        self.members = {str(m) for m in (members or ())}
        self.members.add(self.client_id)
        self.acks = {}          # member -> acknowledged vector
        self.gc_frontier = {}   # collected-up-to vector (monotone)
        self.last_gc_report = None

    # -- local op creation -------------------------------------------
    def _new_op(self, kind, **payload):
        self.seq += 1
        self.lamport += 1
        op = {"kind": kind, "client": self.client_id, "seq": self.seq,
              "lamport": self.lamport, "deps": dict(self.vector)}
        op.update(payload)
        result = self.apply(op)
        assert result == "applied", result
        return op

    @staticmethod
    def _path(path):
        return [path] if isinstance(path, str) else list(path)

    def set_attr(self, path, value):
        return self._new_op("set", path=["attrs"] + self._path(path),
                            value=copy.deepcopy(value))

    def set_prop(self, layer_id, path, value):
        return self._new_op(
            "set", path=["layers", layer_id] + self._path(path),
            value=copy.deepcopy(value))

    def delete_prop(self, layer_id, path):
        return self._new_op(
            "delete", path=["layers", layer_id] + self._path(path))

    def _winning_node(self, layer_key):
        live = [n for n in self.nodes.values()
                if n["layer"] == layer_key and not n["tombstone"]]
        if not live:
            return None
        return max(live, key=lambda n: (n["stamp"][0], n["stamp"][1],
                                        n["id"]))

    def _pred_for(self, after):
        if after is HEAD:
            return None
        if after is None:                    # append at the end
            order = self._ordered_layer_keys()
            if not order:
                return None
            node = self._winning_node(order[-1])
            return node["id"] if node else None
        if not self.is_alive(after):
            # Anchoring on a dead layer would reference a node GC
            # may collect; the layer must be re-added first.
            raise KeyError("unknown or removed layer %r" % (after,))
        node = self._winning_node(str(after))
        if node is None:
            raise KeyError("unknown layer %r" % (after,))
        return node["id"]

    def add_layer(self, layer_id, props=None, after=None):
        return self._new_op("add_layer", layer=layer_id,
                            props=copy.deepcopy(props or {}),
                            node="%s:%d" % (self.client_id, self.seq + 1),
                            pred=self._pred_for(after))

    def remove_layer(self, layer_id):
        record = self.layers.get(str(layer_id))
        observed = sorted(record["adds"]) if record else []
        return self._new_op("remove_layer", layer=layer_id,
                            observed=observed)

    def move_layer(self, layer_id, after=None):
        if not self.is_alive(layer_id):
            raise KeyError("unknown or removed layer %r" % (layer_id,))
        supersedes = sorted(
            n["id"] for n in self.nodes.values()
            if n["layer"] == str(layer_id) and not n["tombstone"])
        return self._new_op("move_layer", layer=layer_id,
                            node="%s:%d" % (self.client_id, self.seq + 1),
                            pred=self._pred_for(after),
                            supersedes=supersedes)

    # -- application --------------------------------------------------
    def _ready(self, op):
        if op["seq"] != self.vector.get(op["client"], 0) + 1:
            return False
        for client, seq in (op.get("deps") or {}).items():
            if self.vector.get(client, 0) < seq:
                return False
        pred = op.get("pred")
        if pred is not None and pred not in self.nodes:
            return False
        return True

    def apply(self, op):
        if not isinstance(op, dict) or "client" not in op \
                or "seq" not in op or "kind" not in op:
            raise ValueError("malformed CRDT op")
        op = copy.deepcopy(op)
        op["client"] = str(op["client"])
        op["seq"] = int(op["seq"])
        if op["seq"] <= self.vector.get(op["client"], 0):
            return "duplicate"
        if not self._ready(op):
            if not any(p["client"] == op["client"]
                       and p["seq"] == op["seq"] for p in self.pending):
                self.pending.append(op)
            return "buffered"
        self._apply_now(op)
        # Drain buffered ops whose predecessors just landed.
        progressed = True
        while progressed:
            progressed = False
            for pending in list(self.pending):
                if pending["seq"] <= self.vector.get(
                        pending["client"], 0):
                    self.pending.remove(pending)
                    progressed = True
                elif self._ready(pending):
                    self.pending.remove(pending)
                    self._apply_now(pending)
                    progressed = True
        return "applied"

    def apply_many(self, ops):
        return [self.apply(op) for op in ops]

    def _set_register(self, path, stamp, value, deleted, seq=None):
        key = tuple(path)
        current = self.registers.get(key)
        if current is None or stamp > current[0]:
            self.registers[key] = (stamp, copy.deepcopy(value),
                                   deleted, seq)

    def _apply_now(self, op):
        stamp = (int(op.get("lamport", 0)), op["client"])
        self.lamport = max(self.lamport, stamp[0])
        kind = op["kind"]
        if kind == "set":
            self._set_register(op["path"], stamp, op.get("value"),
                               False, op["seq"])
        elif kind == "delete":
            self._set_register(op["path"], stamp, None, True, op["seq"])
        elif kind == "add_layer":
            key = str(op["layer"])
            record = self.layers.setdefault(
                key, {"id": op["layer"], "adds": {}, "removed": set(),
                      "removes": set()})
            record["adds"]["%s:%d" % (op["client"], op["seq"])] = stamp
            for prop, value in (op.get("props") or {}).items():
                self._set_register(["layers", op["layer"], prop],
                                   stamp, value, False, op["seq"])
            self._insert_node(op)
        elif kind == "remove_layer":
            key = str(op["layer"])
            record = self.layers.setdefault(
                key, {"id": op["layer"], "adds": {}, "removed": set(),
                      "removes": set()})
            record["removed"].update(op.get("observed") or [])
            record.setdefault("removes", set()).add(
                "%s:%d" % (op["client"], op["seq"]))
        elif kind == "move_layer":
            for node_id in op.get("supersedes") or []:
                if node_id in self.nodes:
                    self.nodes[node_id]["tombstone"] = True
                    self.nodes[node_id]["tombstoned_by"] = \
                        "%s:%d" % (op["client"], op["seq"])
            self._insert_node(op)
        elif kind == "gc":
            # Replicated collection: deps guarantee every op the
            # frontier covers was applied before this purge.
            self.last_gc_report = self._purge_tombstones(
                {str(k): int(v) for k, v in
                 (op.get("frontier") or {}).items()})
        else:
            raise ValueError("unknown CRDT op kind %r" % (kind,))
        self.vector[op["client"]] = op["seq"]
        if op["client"] == self.client_id:
            self.seq = max(self.seq, op["seq"])
        self.history.append(op)

    def _insert_node(self, op):
        node_id = op.get("node") or "%s:%d" % (op["client"], op["seq"])
        if node_id not in self.nodes:
            self.nodes[node_id] = {
                "id": node_id, "layer": str(op["layer"]),
                "pred": op.get("pred"),
                "stamp": [int(op.get("lamport", 0)), op["client"]],
                "tombstone": False, "tombstoned_by": None}

    # -- materialisation ----------------------------------------------
    def is_alive(self, layer_id):
        record = self.layers.get(str(layer_id))
        return bool(record) and any(
            tag not in record["removed"] for tag in record["adds"])

    def _ordered_layer_keys(self):
        children = {}
        for node in self.nodes.values():
            children.setdefault(node["pred"], []).append(node)
        for siblings in children.values():
            # RGA: concurrent siblings order by stamp descending,
            # identically on every replica.
            siblings.sort(key=lambda n: (n["stamp"][0], n["stamp"][1],
                                         n["id"]), reverse=True)
        winners = {}
        for key in self.layers:
            node = self._winning_node(key)
            if node is not None:
                winners[node["id"]] = key
        order, visited = [], set()

        def visit(pred):
            for node in children.get(pred, []):
                if node["id"] in visited:
                    continue
                visited.add(node["id"])
                if node["id"] in winners \
                        and self.is_alive(winners[node["id"]]):
                    order.append(winners[node["id"]])
                visit(node["id"])

        visit(None)
        # Nodes whose predecessor never arrived (partial snapshot
        # merge) and alive layers with no node: deterministic tail.
        rest = [key for key in self.layers
                if self.is_alive(key) and key not in order]
        rest.sort(key=lambda k: (self._winning_node(k)["stamp"]
                                 if self._winning_node(k) else [0, ""],
                                 k))
        return order + rest

    @staticmethod
    def _assign(node, path, value):
        for key in path[:-1]:
            node = node.setdefault(key, {})
            if not isinstance(node, dict):
                return
        if path:
            node[path[-1]] = copy.deepcopy(value)

    def materialize(self):
        """Current scene dict: {"attrs": {...}, "layers": [{id, ...}]}"""
        attrs, props = {}, {}
        for path, (_stamp, value, deleted, _seq) \
                in self.registers.items():
            if deleted or not path:
                continue
            if path[0] == "attrs" and len(path) > 1:
                self._assign(attrs, list(path[1:]), value)
            elif path[0] == "layers" and len(path) > 2:
                self._assign(props.setdefault(str(path[1]), {}),
                             list(path[2:]), value)
        layers = []
        for key in self._ordered_layer_keys():
            layer = {"id": self.layers[key]["id"]}
            layer.update(props.get(key, {}))
            layers.append(layer)
        return {"attrs": attrs, "layers": layers}

    # -- sync ----------------------------------------------------------
    def snapshot(self):
        """JSON-able full state (history excluded).  Merging a
        snapshot advances the version vector past ops the receiver
        may not hold individually, so it can then serve snapshots,
        not necessarily those ops via ops_since."""
        return {
            "vector": dict(self.vector), "lamport": self.lamport,
            "registers": {json.dumps(list(path)):
                          [stamp[0], stamp[1], value, deleted, seq]
                          for path, (stamp, value, deleted, seq)
                          in self.registers.items()},
            "layers": {key: {"id": rec["id"],
                             "adds": {tag: list(stamp) for tag, stamp
                                      in rec["adds"].items()},
                             "removed": sorted(rec["removed"]),
                             "removes": sorted(rec.get("removes", ()))}
                       for key, rec in self.layers.items()},
            "nodes": copy.deepcopy(self.nodes),
            "gc_frontier": dict(self.gc_frontier),
            "members": sorted(self.members),
        }

    @classmethod
    def from_snapshot(cls, client_id, snapshot):
        crdt = cls(client_id, members=snapshot.get("members"))
        crdt.merge_snapshot(snapshot)
        return crdt

    @staticmethod
    def _tag_dominated(tag, frontier):
        client, sep, seq = str(tag).rpartition(":")
        if not sep:
            return False
        try:
            return int(seq) <= int(frontier.get(client, 0))
        except ValueError:
            return False

    def merge_snapshot(self, snapshot):
        """State-based join: commutative and idempotent.  Returns
        the number of state entries that changed.

        Entries dominated by this replica's GC frontier that are
        absent locally were collected here; a stale peer's copy of
        them is filtered out instead of resurrecting.  A frontier
        carried by the snapshot is adopted (componentwise max)
        and the same purge runs locally, so joining from a
        pre-GC snapshot plus a frontier converges with replicas
        that collected directly."""
        changed = 0
        local_frontier = dict(self.gc_frontier)
        for raw_path, entry in (snapshot.get("registers")
                                or {}).items():
            lamport, client, value, deleted = entry[:4]
            seq = entry[4] if len(entry) > 4 else None
            path = tuple(json.loads(raw_path))
            if path not in self.registers and seq is not None \
                    and int(seq) <= local_frontier.get(str(client), 0):
                continue        # collected here; do not resurrect
            stamp = (int(lamport), str(client))
            current = self.registers.get(path)
            if current is None or stamp > current[0]:
                self.registers[path] = (stamp, copy.deepcopy(value),
                                        bool(deleted), seq)
                changed += 1
        for key, rec in (snapshot.get("layers") or {}).items():
            mine = self.layers.get(key)
            adds = {tag: stamp for tag, stamp
                    in (rec.get("adds") or {}).items()
                    if mine is not None
                    or not self._tag_dominated(tag, local_frontier)}
            removed = [tag for tag in (rec.get("removed") or [])
                       if mine is not None
                       or not self._tag_dominated(tag, local_frontier)]
            removes = [tag for tag in (rec.get("removes") or [])
                       if mine is not None
                       or not self._tag_dominated(tag, local_frontier)]
            if mine is None and not adds and not removed \
                    and not removes:
                continue        # collected here; do not resurrect
            if mine is None:
                mine = self.layers[key] = {
                    "id": rec.get("id", key), "adds": {},
                    "removed": set(), "removes": set()}
            mine.setdefault("removes", set())
            for tag, stamp in adds.items():
                if tag not in mine["adds"]:
                    mine["adds"][tag] = (int(stamp[0]), str(stamp[1]))
                    changed += 1
            before = len(mine["removed"]) + len(mine["removes"])
            mine["removed"].update(removed)
            mine["removes"].update(removes)
            changed += len(mine["removed"]) + len(mine["removes"]) \
                - before
        for node_id, node in (snapshot.get("nodes") or {}).items():
            if node_id not in self.nodes:
                if self._tag_dominated(node_id, local_frontier):
                    continue    # collected here; do not resurrect
                self.nodes[node_id] = copy.deepcopy(node)
                changed += 1
            elif node.get("tombstone") \
                    and not self.nodes[node_id]["tombstone"]:
                self.nodes[node_id]["tombstone"] = True
                self.nodes[node_id]["tombstoned_by"] = \
                    node.get("tombstoned_by")
                changed += 1
        for client, seq in (snapshot.get("vector") or {}).items():
            if int(seq) > self.vector.get(client, 0):
                self.vector[client] = int(seq)
                changed += 1
        self.lamport = max(self.lamport, int(snapshot.get("lamport", 0)))
        if self.client_id in self.vector:
            self.seq = max(self.seq, self.vector[self.client_id])
        incoming_frontier = {str(k): int(v) for k, v in
                             (snapshot.get("gc_frontier")
                              or {}).items()}
        if any(v > self.gc_frontier.get(k, 0)
               for k, v in incoming_frontier.items()):
            snap_vector = {str(k): int(v) for k, v in
                           (snapshot.get("vector") or {}).items()}
            if all(snap_vector.get(k, 0) >= v
                   for k, v in incoming_frontier.items()):
                # The snapshot is authoritative for frontier-
                # dominated state: a dominated local entry absent
                # from it was collected by the sender (e.g. this
                # replica still holds a layer whose removal the
                # sender has already GC'd).  Reconcile before
                # purging, or the entry would stay alive here.
                snap_layers = snapshot.get("layers") or {}
                for key, record in list(self.layers.items()):
                    if key not in snap_layers and record["adds"] \
                            and all(self._tag_dominated(
                                tag, incoming_frontier)
                                for tag in record["adds"]):
                        del self.layers[key]
                        changed += 1
                snap_registers = snapshot.get("registers") or {}
                for path, (stamp, _v, _d, seq) \
                        in list(self.registers.items()):
                    if seq is not None \
                            and seq <= incoming_frontier.get(
                                stamp[1], 0) \
                            and json.dumps(list(path)) \
                            not in snap_registers:
                        del self.registers[path]
                        changed += 1
                snap_nodes = snapshot.get("nodes") or {}
                marker = None
                if incoming_frontier:
                    client = max(incoming_frontier,
                                 key=lambda k: incoming_frontier[k])
                    marker = "%s:%d" % (client,
                                        incoming_frontier[client])
                for node_id, node in self.nodes.items():
                    if node_id not in snap_nodes \
                            and self._tag_dominated(
                                node_id, incoming_frontier) \
                            and not node["tombstone"]:
                        node["tombstone"] = True
                        node["tombstoned_by"] = marker
                        changed += 1
            self._purge_tombstones(incoming_frontier)
        # A snapshot may unblock buffered ops.
        for pending in list(self.pending):
            if pending["seq"] <= self.vector.get(pending["client"], 0):
                self.pending.remove(pending)
            elif self._ready(pending):
                self.pending.remove(pending)
                self._apply_now(pending)
        return changed

    def ops_since(self, vector):
        """Applied ops a peer at ``vector`` is missing (anti-entropy)."""
        vector = vector or {}
        ops = [op for op in self.history
               if op["seq"] > int(vector.get(op["client"], 0))]
        ops.sort(key=lambda o: (o.get("lamport", 0), o["client"],
                                o["seq"]))
        return copy.deepcopy(ops)

    def can_serve(self, vector):
        """False when history was pruned/snapshot-merged past ops the
        peer needs, i.e. it must take a snapshot instead."""
        vector = vector or {}
        for client, seq in self.vector.items():
            have = sum(1 for op in self.history
                       if op["client"] == client
                       and op["seq"] > int(vector.get(client, 0)))
            if have < seq - int(vector.get(client, 0)):
                return False
        return True

    def prune_history(self, acked_vector):
        """Drop history every peer has acknowledged.  Registers and
        tombstones stay unless gc_tombstones collects them."""
        before = len(self.history)
        self.history = [op for op in self.history
                        if op["seq"] > int((acked_vector or {}).get(
                            op["client"], 0))]
        return before - len(self.history)

    # -- tombstone GC (causal stability) ------------------------------
    def add_member(self, member):
        """A new member blocks GC until it acks; it should join
        from a snapshot at or past the current GC frontier."""
        self.members.add(str(member))

    def remove_member(self, member):
        """Operator assertion: the member will not return with
        pre-frontier state (rejoin is via snapshot).  Without
        that assertion, removing a silent member makes GC unsafe."""
        member = str(member)
        if member == self.client_id:
            raise ValueError("cannot remove self from membership")
        self.members.discard(member)
        self.acks.pop(member, None)

    def note_ack(self, member, vector):
        """Record a member's acknowledged version vector (the
        state it has applied).  Acks only move forward."""
        member = str(member)
        if member not in self.members:
            raise ValueError("ack from non-member %r" % member)
        current = self.acks.setdefault(member, {})
        for client, seq in (vector or {}).items():
            current[str(client)] = max(current.get(str(client), 0),
                                       int(seq))
        return dict(current)

    def _stable_frontier(self, acks=None):
        """(frontier, problems).  Causally stable means: every
        member acked, and this replica has applied everything
        the acks cover — so no member holds an unseen op that
        could reference a tombstone being collected, and every
        future op is created by a member that has seen the
        frontier state."""
        acks = dict(self.acks if acks is None else acks)
        acks[self.client_id] = dict(self.vector)
        problems = []
        missing = sorted(m for m in self.members if m not in acks)
        if missing:
            problems.append("missing_ack:%s" % ",".join(missing))
        for member in sorted(self.members):
            for client, seq in (acks.get(member) or {}).items():
                if self.vector.get(str(client), 0) < int(seq):
                    problems.append(
                        "unreceived_acked_ops:%s>%s:%d"
                        % (member, client, int(seq)))
        if problems:
            return None, problems
        clients = set()
        for member in self.members:
            clients.update(str(c) for c in (acks.get(member) or {}))
        frontier = {client: min(int((acks[m] or {}).get(client, 0))
                                for m in self.members)
                    for client in clients}
        frontier = {c: seq for c, seq in frontier.items() if seq > 0}
        return frontier, []

    def stable_frontier(self, acks=None):
        frontier, _problems = self._stable_frontier(acks)
        return frontier

    def _purge_tombstones(self, frontier):
        """Collect frontier-dominated tombstones.  Caller must
        have established causal stability (gc_tombstones /
        create_gc_op / a gc op's deps / snapshot frontier)."""
        frontier = {str(k): int(v) for k, v in frontier.items()}
        for client, seq in frontier.items():
            if seq > self.gc_frontier.get(client, 0):
                self.gc_frontier[client] = seq
        report = {"frontier": dict(self.gc_frontier), "layers": 0,
                  "nodes": 0, "registers": 0, "history": 0,
                  "skipped_unstable": 0, "skipped_structural": 0,
                  "skipped_legacy": 0}
        pending_preds = {op.get("pred") for op in self.pending}
        # Deleted LWW registers.
        for path, (stamp, _value, deleted, seq) \
                in list(self.registers.items()):
            if not deleted:
                continue
            if seq is None:
                report["skipped_legacy"] += 1
            elif seq <= frontier.get(stamp[1], 0):
                del self.registers[path]
                report["registers"] += 1
            else:
                report["skipped_unstable"] += 1
        # Dead OR-Set layers, with dominated property registers.
        for key, record in list(self.layers.items()):
            if self.is_alive(key):
                continue
            removes = record.get("removes") or set()
            if record["removed"] and not removes:
                report["skipped_legacy"] += 1
                continue
            dominated = all(self._tag_dominated(tag, frontier)
                            for tag in record["adds"]) and \
                all(self._tag_dominated(tag, frontier)
                    for tag in record["removed"]) and \
                all(self._tag_dominated(tag, frontier)
                    for tag in removes)
            if not dominated:
                report["skipped_unstable"] += 1
                continue
            for path, (stamp, _value, _deleted, seq) \
                    in list(self.registers.items()):
                if len(path) > 2 and path[0] == "layers" \
                        and str(path[1]) == key:
                    if seq is not None \
                            and seq <= frontier.get(stamp[1], 0):
                        del self.registers[path]
                        report["registers"] += 1
                    else:
                        report["skipped_unstable"] += 1
            tombstoned_by = max(
                removes,
                key=lambda t: int(t.rpartition(":")[2])) \
                if removes else None
            for node in self.nodes.values():
                if node["layer"] == key and not node["tombstone"]:
                    node["tombstone"] = True
                    node["tombstoned_by"] = tombstoned_by
            del self.layers[key]
            report["layers"] += 1
        # Tombstoned RGA leaf nodes, repeatedly (collecting a
        # leaf can make its parent a leaf).  Non-leaf tombstones
        # stay as structural placeholders: removing one would
        # reparent its children among its siblings and change
        # the deterministic layer order.
        progressed = True
        while progressed:
            progressed = False
            parents = {node["pred"] for node in self.nodes.values()}
            for node_id, node in list(self.nodes.items()):
                if not node["tombstone"]:
                    continue
                if node_id in parents or node_id in pending_preds:
                    continue
                if not self._tag_dominated(node_id, frontier):
                    continue
                by = node.get("tombstoned_by")
                if by is None:
                    continue
                if not self._tag_dominated(by, frontier):
                    continue
                del self.nodes[node_id]
                report["nodes"] += 1
                progressed = True
        parents = {node["pred"] for node in self.nodes.values()}
        report["skipped_structural"] = sum(
            1 for node_id, node in self.nodes.items()
            if node["tombstone"] and node_id in parents)
        report["skipped_legacy"] += sum(
            1 for node_id, node in self.nodes.items()
            if node["tombstone"] and node_id not in parents
            and node.get("tombstoned_by") is None)
        report["history"] = self.prune_history(frontier)
        self.last_gc_report = report
        return report

    def gc_tombstones(self, acks=None):
        """Collect tombstones if causally stable; otherwise
        collect nothing.  Returns the report dict; on refusal it
        carries ``collected: False`` and ``problems``.  Prefer
        create_gc_op for multi-replica rooms (see module
        docstring item 8)."""
        frontier, problems = self._stable_frontier(acks)
        if frontier is None:
            report = {"collected": False, "problems": problems,
                      "frontier": dict(self.gc_frontier),
                      "layers": 0, "nodes": 0, "registers": 0,
                      "history": 0}
            self.last_gc_report = report
            return report
        report = self._purge_tombstones(frontier)
        report["collected"] = True
        report["problems"] = []
        return report

    def create_gc_op(self, acks=None):
        """Replicated GC: returns a ``gc`` op to broadcast, or
        None when not causally stable (see last_gc_report).
        Applying the op purges the same frontier everywhere."""
        frontier, problems = self._stable_frontier(acks)
        if frontier is None:
            self.last_gc_report = {"collected": False,
                                   "problems": problems,
                                   "frontier": dict(self.gc_frontier)}
            return None
        return self._new_op("gc", frontier=frontier)



# ------------------------------------------------------------ STUN
# RFC 5389 binding: reflexive-address discovery only (see module
# docstring item 7 for the NAT limits).  No ICE/TURN/hole punching.

STUN_MAGIC_COOKIE = 0x2112A442
STUN_BINDING_REQUEST = 0x0001
STUN_BINDING_SUCCESS = 0x0101
STUN_BINDING_ERROR = 0x0111
STUN_ATTR_MAPPED_ADDRESS = 0x0001
STUN_ATTR_USERNAME = 0x0006
STUN_ATTR_MESSAGE_INTEGRITY = 0x0008
STUN_ATTR_ERROR_CODE = 0x0009
STUN_ATTR_UNKNOWN_ATTRIBUTES = 0x000A
STUN_ATTR_XOR_MAPPED_ADDRESS = 0x0020
STUN_ATTR_SOFTWARE = 0x8022
STUN_ATTR_FINGERPRINT = 0x8028
_STUN_FINGERPRINT_XOR = 0x5354554E


def _stun_attr(attr_type, value):
    padding = b"\x00" * (-len(value) % 4)
    return struct.pack(">HH", attr_type, len(value)) + value + padding


def _stun_address_value(ip, port, transaction_id=None):
    addr = ipaddress.ip_address(ip)
    if transaction_id is not None:      # XOR-MAPPED-ADDRESS
        port ^= STUN_MAGIC_COOKIE >> 16
        mask = STUN_MAGIC_COOKIE.to_bytes(4, "big")
        if addr.version == 6:
            mask += transaction_id
        raw = bytes(b ^ m for b, m in zip(addr.packed, mask))
    else:
        raw = addr.packed
    family = 0x01 if addr.version == 4 else 0x02
    return struct.pack(">BBH", 0, family, port) + raw


def encode_stun_message(message_type, transaction_id=None, attributes=(),
                        integrity_key=None, fingerprint=True,
                        username=None, software=None):
    """Encode a STUN message.  ``attributes`` is [(type, value_bytes)].

    MESSAGE-INTEGRITY (when ``integrity_key`` given) and FINGERPRINT
    are appended last, in that order, per RFC 5389 sections 15.4/15.5.
    """
    if transaction_id is None:
        transaction_id = secrets.token_bytes(12)
    if len(transaction_id) != 12:
        raise ValueError("transaction_id must be 12 bytes")
    attrs = list(attributes)
    if username is not None:
        attrs.append((STUN_ATTR_USERNAME, username.encode("utf-8")))
    if software is not None:
        attrs.append((STUN_ATTR_SOFTWARE, software.encode("utf-8")))
    body = b"".join(_stun_attr(t, v) for t, v in attrs)
    if integrity_key is not None:
        # The HMAC covers the header with the length adjusted to
        # include the MESSAGE-INTEGRITY attribute itself (24 bytes)
        # but nothing after it.
        header = struct.pack(">HHI", message_type, len(body) + 24,
                             STUN_MAGIC_COOKIE) + transaction_id
        digest = hmac.new(integrity_key, header + body,
                          hashlib.sha1).digest()
        body += _stun_attr(STUN_ATTR_MESSAGE_INTEGRITY, digest)
    if fingerprint:
        header = struct.pack(">HHI", message_type, len(body) + 8,
                             STUN_MAGIC_COOKIE) + transaction_id
        crc = binascii.crc32(header + body) ^ _STUN_FINGERPRINT_XOR
        body += _stun_attr(STUN_ATTR_FINGERPRINT,
                           struct.pack(">I", crc & 0xFFFFFFFF))
    header = struct.pack(">HHI", message_type, len(body),
                         STUN_MAGIC_COOKIE) + transaction_id
    return header + body


def _decode_stun_address(value, transaction_id, xor):
    if len(value) < 4:
        raise ValueError("short address attribute")
    family = value[1]
    port = struct.unpack(">H", value[2:4])[0]
    raw = value[4:]
    if xor:
        port ^= STUN_MAGIC_COOKIE >> 16
        mask = STUN_MAGIC_COOKIE.to_bytes(4, "big")
        if family == 0x02:
            mask += transaction_id
        raw = bytes(b ^ m for b, m in zip(raw, mask))
    if family == 0x01 and len(raw) >= 4:
        return str(ipaddress.IPv4Address(raw[:4])), port
    if family == 0x02 and len(raw) >= 16:
        return str(ipaddress.IPv6Address(raw[:16])), port
    raise ValueError("unknown address family %r" % family)


def decode_stun_message(data, integrity_key=None,
                        verify_fingerprint=True):
    """Decode + verify a STUN message.

    Returns dict(type, transaction_id, attributes=[(type, value)],
    mapped_address, xor_mapped_address, username, software,
    error_code, integrity_verified, fingerprint_verified).
    Raises ValueError on truncation, bad cookie (RFC 3489 classic
    STUN is not accepted), or a failed integrity/fingerprint check
    when verification was requested/possible.
    """
    if len(data) < 20:
        raise ValueError("short STUN message")
    message_type, length, cookie = struct.unpack(">HHI", data[:8])
    if cookie != STUN_MAGIC_COOKIE:
        raise ValueError("bad magic cookie (not RFC 5389 STUN)")
    if length % 4 or 20 + length > len(data):
        raise ValueError("bad STUN length")
    transaction_id = data[8:20]
    out = {"type": message_type, "transaction_id": transaction_id,
           "attributes": [], "mapped_address": None,
           "xor_mapped_address": None, "username": None,
           "software": None, "error_code": None,
           "integrity_verified": None, "fingerprint_verified": None}
    offset, end = 20, 20 + length
    while offset + 4 <= end:
        attr_type, attr_len = struct.unpack(">HH", data[offset:offset + 4])
        value = data[offset + 4:offset + 4 + attr_len]
        if len(value) != attr_len:
            raise ValueError("truncated STUN attribute")
        out["attributes"].append((attr_type, value))
        if attr_type == STUN_ATTR_MAPPED_ADDRESS:
            out["mapped_address"] = _decode_stun_address(
                value, transaction_id, xor=False)
        elif attr_type == STUN_ATTR_XOR_MAPPED_ADDRESS:
            out["xor_mapped_address"] = _decode_stun_address(
                value, transaction_id, xor=True)
        elif attr_type == STUN_ATTR_USERNAME:
            out["username"] = value.decode("utf-8", "replace")
        elif attr_type == STUN_ATTR_SOFTWARE:
            out["software"] = value.decode("utf-8", "replace")
        elif attr_type == STUN_ATTR_ERROR_CODE and len(value) >= 4:
            out["error_code"] = (value[2] & 0x07) * 100 + value[3], \
                value[4:].decode("utf-8", "replace")
        elif attr_type == STUN_ATTR_MESSAGE_INTEGRITY \
                and integrity_key is not None:
            adjusted = struct.pack(
                ">HHI", message_type, offset - 20 + 24,
                STUN_MAGIC_COOKIE) + transaction_id
            expected = hmac.new(integrity_key, adjusted + data[20:offset],
                                hashlib.sha1).digest()
            out["integrity_verified"] = hmac.compare_digest(
                expected, value)
            if not out["integrity_verified"]:
                raise ValueError("MESSAGE-INTEGRITY check failed")
        elif attr_type == STUN_ATTR_FINGERPRINT and verify_fingerprint:
            crc = binascii.crc32(data[:offset]) ^ _STUN_FINGERPRINT_XOR
            out["fingerprint_verified"] = (
                len(value) == 4
                and struct.unpack(">I", value)[0] == crc & 0xFFFFFFFF)
            if not out["fingerprint_verified"]:
                raise ValueError("FINGERPRINT check failed")
        offset += 4 + attr_len + (-attr_len % 4)
    return out


def stun_binding_request(host, port=3478, timeout=3.0, username=None,
                         integrity_key=None, sock=None):
    """Ask a STUN server for this socket's reflexive address.

    Returns dict(mapped_address=(ip, port), transaction_id,
    response=decoded).  Raises TimeoutError when no valid response
    with the request's transaction id arrives in time.  Discovery
    only: under symmetric NAT the mapping is destination-specific
    and a peer may not reach it (no ICE/TURN here).
    """
    transaction_id = secrets.token_bytes(12)
    request = encode_stun_message(
        STUN_BINDING_REQUEST, transaction_id, username=username,
        integrity_key=integrity_key)
    own_sock = sock is None
    if own_sock:
        family = socket.AF_INET6 if ":" in str(host) else socket.AF_INET
        sock = socket.socket(family, socket.SOCK_DGRAM)
    try:
        sock.settimeout(timeout)
        sock.sendto(request, (host, port))
        deadline = time.time() + timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                raise TimeoutError("no STUN response from %s:%s"
                                   % (host, port))
            sock.settimeout(remaining)
            try:
                data, _addr = sock.recvfrom(2048)
            except socket.timeout:
                raise TimeoutError("no STUN response from %s:%s"
                                   % (host, port))
            try:
                response = decode_stun_message(
                    data, integrity_key=integrity_key)
            except ValueError:
                continue          # not our / not a valid response
            if response["transaction_id"] != transaction_id:
                continue
            if response["type"] == STUN_BINDING_ERROR:
                raise ValueError("STUN error %r"
                                 % (response["error_code"],))
            if response["type"] != STUN_BINDING_SUCCESS:
                continue
            mapped = response["xor_mapped_address"] \
                or response["mapped_address"]
            if mapped is None:
                raise ValueError("STUN response has no mapped address")
            return {"mapped_address": mapped,
                    "transaction_id": transaction_id,
                    "response": response}
    finally:
        if own_sock:
            sock.close()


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
    """Threaded TCP relay: rooms, presence, op broadcast.

    Wire format: one JSON object per line.
      client -> {"type":"join","room":..,"client":..,"token":..}
                {"type":"op","op":{...}}            (field OpLog)
                {"type":"crdt-op","op":{...}}       (SceneCRDT)
                {"type":"snapshot-request"}
                {"type":"snapshot","snapshot":{...},"to":client?}
                {"type":"sync-request","vector":{...}}
                {"type":"sync-ops","ops":[...],"to":client}
      server -> {"type":"joined","peers":[...],"scope":..}
                {"type":"presence","peers":[...]}
                {"type":"error","code":..}          (then close on
                                                     join failure)
                {"type":"op"|"crdt-op","op":{...}}  (other peers)
                {"type":"snapshot-request","from":client}
                {"type":"snapshot","from":client,"snapshot":{...}}
                {"type":"sync-request","from":client,"vector":{...}}
                {"type":"sync-ops","from":client,"ops":[...]}

    Auth: pass ``secret`` (one secret for every room),
    ``master_secret`` (per-room secrets derived from it), or
    ``room_secrets`` ({room: secret}); any of them turns auth on
    unless ``require_auth=False``.  With auth on, join needs a
    valid ``issue_room_token`` token for that room+client, ``view``
    scope cannot publish, and an op naming another client is
    rejected.  ``tls_context`` (see ``make_server_tls_context``)
    wraps every accepted socket.  With neither, this is the legacy
    plaintext room-code relay — trusted LAN only.
    """

    def __init__(self, host="127.0.0.1", port=0, secret=None,
                 master_secret=None, room_secrets=None,
                 require_auth=None, tls_context=None,
                 max_clients_per_room=32,
                 max_message_bytes=1 << 20,
                 auth_failure_limit=10, auth_failure_window=60.0):
        self._secret = secret
        self._master_secret = master_secret
        self._room_secrets = dict(room_secrets or {})
        configured = bool(secret or master_secret or self._room_secrets)
        self.require_auth = configured if require_auth is None \
            else bool(require_auth)
        if self.require_auth and not configured:
            raise ValueError("require_auth needs a secret source")
        self._tls_context = tls_context
        self.max_clients_per_room = max_clients_per_room
        self.max_message_bytes = max_message_bytes
        self._auth_failure_limit = auth_failure_limit
        self._auth_failure_window = auth_failure_window
        self._auth_failures = {}  # peer ip -> [timestamps]
        self.stats = {"joins": 0, "auth_rejected": 0, "ops_rejected": 0,
                      "tls_handshake_failed": 0, "e2e_forwarded": 0,
                      "signal_forwarded": 0}
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((host, port))
        self._sock.listen(16)
        self.port = self._sock.getsockname()[1]
        self._rooms = {}          # room -> {client: conn}
        self._lock = threading.Lock()
        self._running = True
        self._thread = threading.Thread(target=self._accept, daemon=True)

    @property
    def tls_enabled(self):
        return self._tls_context is not None

    def _secret_for(self, room):
        if room in self._room_secrets:
            return self._room_secrets[room]
        if self._master_secret is not None:
            return derive_room_secret(self._master_secret, room)
        return self._secret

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
                conn, addr = self._sock.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(conn, addr),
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

    def _send_to(self, room, client, obj):
        with self._lock:
            conn = self._rooms.get(room, {}).get(client)
        if conn is not None:
            self._send(conn, obj)
        return conn is not None

    def _auth_limited(self, peer_ip):
        now = time.time()
        with self._lock:
            stamps = [t for t in self._auth_failures.get(peer_ip, [])
                      if now - t < self._auth_failure_window]
            self._auth_failures[peer_ip] = stamps
            return len(stamps) >= self._auth_failure_limit

    def _record_auth_failure(self, peer_ip):
        with self._lock:
            self._auth_failures.setdefault(peer_ip, []).append(time.time())
            self.stats["auth_rejected"] += 1

    def _serve(self, conn, addr=("?", 0)):
        room = client = scope = None
        token_payload = None
        peer_ip = addr[0] if addr else "?"
        buf = b""
        try:
            if self._tls_context is not None:
                conn.settimeout(10)
                try:
                    conn = self._tls_context.wrap_socket(
                        conn, server_side=True)
                except (ssl.SSLError, OSError):
                    self.stats["tls_handshake_failed"] += 1
                    return
                conn.settimeout(None)
            while self._running:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                buf += chunk
                if len(buf) > self.max_message_bytes and b"\n" not in buf:
                    self._send(conn, {"type": "error",
                                      "code": "message_too_large"})
                    break
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if not line.strip():
                        continue
                    if len(line) > self.max_message_bytes:
                        self._send(conn, {"type": "error",
                                          "code": "message_too_large"})
                        return
                    try:
                        msg = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(msg, dict):
                        continue
                    if msg.get("type") == "join":
                        if room is not None:
                            self._send(conn, {"type": "error",
                                              "code": "already_joined"})
                            continue
                        room = str(msg.get("room") or "default")
                        client = str(msg.get("client") or "anon")
                        scope = "edit"
                        if self.require_auth:
                            if self._auth_limited(peer_ip):
                                self._send(conn, {"type": "error",
                                                  "code": "rate_limited"})
                                return
                            secret = self._secret_for(room)
                            try:
                                if secret is None:
                                    raise AuthError("unknown_room")
                                token_payload = verify_room_token(
                                    secret, msg.get("token"),
                                    room=room, client=client)
                            except AuthError as exc:
                                self._record_auth_failure(peer_ip)
                                self._send(conn, {"type": "error",
                                                  "code": "auth_failed",
                                                  "reason": exc.code})
                                return
                            scope = token_payload["scope"]
                        with self._lock:
                            peers = self._rooms.setdefault(room, {})
                            if client not in peers and len(peers) \
                                    >= self.max_clients_per_room:
                                self._send(conn, {"type": "error",
                                                  "code": "room_full"})
                                return
                            old = peers.get(client)
                            peers[client] = conn
                            peer_list = sorted(peers)
                            self.stats["joins"] += 1
                        if old is not None and old is not conn:
                            try:      # reconnect replaces the stale conn
                                old.close()
                            except OSError:
                                pass
                        self._send(conn, {"type": "joined",
                                          "peers": peer_list,
                                          "client": client,
                                          "scope": scope,
                                          "auth": self.require_auth,
                                          "tls": self.tls_enabled})
                        self._broadcast(room, {"type": "presence",
                                               "peers": peer_list},
                                        skip=client)
                    elif room and msg.get("type") in ("op", "crdt-op"):
                        op = msg.get("op") or {}
                        if scope != "edit":
                            self.stats["ops_rejected"] += 1
                            self._send(conn, {"type": "error",
                                              "code": "view_only"})
                        elif str(op.get("client")) != client:
                            # Authenticated connection may not publish
                            # as another peer (also enforced without
                            # auth: the join name is the identity).
                            self.stats["ops_rejected"] += 1
                            self._send(conn, {"type": "error",
                                              "code": "op_client_mismatch"})
                        elif token_payload is not None and time.time() \
                                > token_payload["exp"] + 30:
                            self._send(conn, {"type": "error",
                                              "code": "auth_expired"})
                            return
                        else:
                            self._broadcast(
                                room, {"type": msg["type"], "op": op},
                                skip=client)
                    elif room and msg.get("type") in (
                            "signal", "e2e", "e2e-hello", "e2e-key"):
                        # Opaque forwarding (ICE signalling / E2E
                        # envelopes): the relay stamps the
                        # authenticated sender and cannot read or
                        # forge the payload.  Publishing (signal,
                        # e2e) needs edit scope; identity hello /
                        # key distribution is allowed for viewers
                        # so they can decrypt what they receive.
                        kind = msg["type"]
                        if kind in ("signal", "e2e") \
                                and scope != "edit":
                            self.stats["ops_rejected"] += 1
                            self._send(conn, {"type": "error",
                                              "code": "view_only"})
                        elif token_payload is not None \
                                and time.time() \
                                > token_payload["exp"] + 30:
                            self._send(conn, {"type": "error",
                                              "code": "auth_expired"})
                            return
                        else:
                            out = {"type": kind, "from": client,
                                   "payload": msg.get("payload")}
                            if kind == "e2e":
                                self.stats["e2e_forwarded"] += 1
                            elif kind == "signal":
                                self.stats["signal_forwarded"] += 1
                            if msg.get("to"):
                                self._send_to(room, str(msg["to"]), out)
                            else:
                                self._broadcast(room, out, skip=client)
                    elif room and msg.get("type") == "snapshot-request":
                        self._broadcast(room, {"type": "snapshot-request",
                                               "from": client}, skip=client)
                    elif room and msg.get("type") == "snapshot":
                        out = {"type": "snapshot", "from": client,
                               "snapshot": msg.get("snapshot"),
                               "oplog": msg.get("oplog")}
                        if msg.get("to"):
                            self._send_to(room, str(msg["to"]), out)
                        else:
                            self._broadcast(room, out, skip=client)
                    elif room and msg.get("type") == "sync-request":
                        self._broadcast(
                            room, {"type": "sync-request", "from": client,
                                   "vector": msg.get("vector") or {}},
                            skip=client)
                    elif room and msg.get("type") == "sync-ops":
                        out = {"type": "sync-ops", "from": client,
                               "ops": msg.get("ops") or []}
                        if msg.get("to"):
                            self._send_to(room, str(msg["to"]), out)
                        else:
                            self._broadcast(room, out, skip=client)
        except OSError:
            pass
        finally:
            if room and client:
                with self._lock:
                    peers = self._rooms.get(room, {})
                    # Only remove our own registration: a reconnect
                    # may already have replaced it.
                    if peers.get(client) is conn:
                        peers.pop(client, None)
                    remaining = sorted(peers)
                self._broadcast(room, {"type": "presence",
                                       "peers": remaining})
            try:
                conn.close()
            except OSError:
                pass


class RelayClient:
    """Relay peer.  Legacy field ops via ``publish`` (OpLog) and
    CRDT ops via ``send_crdt`` / the ``crdt_*`` helpers (applied to
    ``self.crdt`` locally first).  Pass ``token`` (preferred) or a
    ``secret``/``master_secret`` to mint one; pass ``tls_context``
    and/or ``cert_fingerprint`` for TLS.  Fingerprint pinning is
    verified after the handshake and before the join (hence before
    the token) is sent.
    """

    def __init__(self, host, port, room, client_id, on_op=None,
                 on_presence=None, token=None, secret=None,
                 master_secret=None, scope="edit", token_ttl=3600,
                 tls_context=None, server_hostname=None,
                 cert_fingerprint=None, on_crdt_op=None,
                 on_snapshot=None, on_error=None, on_signal=None,
                 e2e=False, e2e_identity=None):
        self.client_id = str(client_id)
        self.room = str(room)
        self.log = OpLog(self.client_id)
        self.crdt = SceneCRDT(self.client_id)
        self.on_op = on_op
        self.on_presence = on_presence
        self.on_crdt_op = on_crdt_op
        self.on_snapshot = on_snapshot
        self.on_error = on_error
        self.on_signal = on_signal
        # E2E mode: ops/snapshots/sync ride encrypted envelopes;
        # plaintext equivalents are refused on receipt.
        self.e2e_session = _e2e.E2ESession(
            self.client_id, self.room, e2e_identity) if e2e else None
        self.e2e_errors = []
        self.e2e_downgrade_rejected = 0
        self._e2e_hello_sent_to = set()
        self.peers = []
        self.scope = None
        self.last_error = None
        self.last_snapshot = None
        self._joined = threading.Event()
        if token is None and (secret is not None
                              or master_secret is not None):
            room_secret = derive_room_secret(master_secret, self.room) \
                if master_secret is not None else secret
            token = issue_room_token(room_secret, self.room,
                                     self.client_id, ttl_seconds=token_ttl,
                                     scope=scope)
        raw = socket.create_connection((host, port), timeout=10)
        if tls_context is not None or cert_fingerprint:
            ctx = tls_context or make_client_tls_context(insecure=True)
            wrapped = None
            try:
                wrapped = ctx.wrap_socket(
                    raw, server_hostname=server_hostname or host)
                self._sock = wrapped
                if cert_fingerprint:
                    der = wrapped.getpeercert(binary_form=True)
                    actual = hashlib.sha256(der).hexdigest() if der \
                        else None
                    if not actual or not hmac.compare_digest(
                            actual, str(cert_fingerprint).lower()
                            .replace(":", "")):
                        raise ssl.SSLError(
                            "certificate fingerprint mismatch: %s"
                            % actual)
            except Exception:
                if wrapped is not None:
                    wrapped.close()
                raw.close()
                raise
        else:
            self._sock = raw
        self._send_lock = threading.Lock()
        join = {"type": "join", "room": self.room,
                "client": self.client_id}
        if token is not None:
            join["token"] = token
        self._send(join)
        if self.e2e_session is not None:
            self._send({"type": "e2e-hello",
                        "payload": self.e2e_session.hello()})
        self._running = True
        self._thread = threading.Thread(target=self._read, daemon=True)
        self._thread.start()

    def wait_joined(self, timeout=5.0):
        """True once the server accepted the join; False on timeout
        or rejection (see ``last_error``)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._joined.is_set():
                return True
            if self.last_error is not None:
                return False
            time.sleep(0.01)
        return self._joined.is_set()

    def _send(self, obj):
        with self._send_lock:
            self._sock.sendall((json.dumps(obj) + "\n").encode())

    def publish(self, path, value):
        op = self.log.local_op(path, value)
        if self.e2e_session is not None:
            self._send_e2e({"kind": "op", "op": op})
        else:
            self._send({"type": "op", "op": op})
        return op

    def send_crdt(self, op):
        """Broadcast a CRDT op already applied to ``self.crdt`` (the
        ``crdt_*`` helpers do both).  Encrypted in E2E mode."""
        if self.e2e_session is not None:
            self._send_e2e({"kind": "crdt-op", "op": op})
        else:
            self._send({"type": "crdt-op", "op": op})
        return op

    # -- signalling + E2E ----------------------------------------------
    def send_signal(self, payload, to=None):
        """Opaque signalling payload (e.g. ICE description) via
        the relay; the server stamps the sender."""
        msg = {"type": "signal", "payload": payload}
        if to:
            msg["to"] = str(to)
        self._send(msg)

    @property
    def e2e_fingerprint(self):
        return self.e2e_session.identity.fingerprint \
            if self.e2e_session else None

    def _send_e2e(self, inner, to=None):
        envelope = self.e2e_session.encrypt(
            json.dumps(inner, sort_keys=True).encode("utf-8"))
        msg = {"type": "e2e", "payload": envelope}
        if to:
            msg["to"] = str(to)
        self._send(msg)

    def wait_e2e_peer(self, peer, timeout=5.0):
        """True once we hold ``peer``'s sender key and have sent
        ours to them (both directions can decrypt)."""
        if self.e2e_session is None:
            return False
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.e2e_session.has_inbound(peer) \
                    and str(peer) in self.e2e_session.distributed_to:
                return True
            time.sleep(0.01)
        return False

    def rotate_e2e_key(self):
        """Fresh sender epoch, redistributed to pinned peers.
        Call when a member leaves."""
        if self.e2e_session is None:
            raise ValueError("E2E mode is not enabled")
        self.e2e_session.rotate_sender_key()
        for peer in list(self.e2e_session.pinned):
            self._send({"type": "e2e-key", "to": peer,
                        "payload": self.e2e_session
                        .distribution_for(peer)})

    def _e2e_send_hello(self, peer):
        self._e2e_hello_sent_to.add(str(peer))
        self._send({"type": "e2e-hello", "to": str(peer),
                    "payload": self.e2e_session.hello()})

    def _handle_e2e_hello(self, peer, payload):
        try:
            self.e2e_session.accept_hello(peer, payload)
        except _e2e.E2EError as exc:
            self.e2e_errors.append({"peer": peer, "code": exc.code})
            return
        if peer not in self._e2e_hello_sent_to:
            self._e2e_send_hello(peer)
        if peer not in self.e2e_session.distributed_to:
            self._send({"type": "e2e-key", "to": peer,
                        "payload": self.e2e_session
                        .distribution_for(peer)})

    def _handle_e2e_inner(self, peer, inner):
        kind = inner.get("kind")
        if kind == "op" and inner.get("op"):
            op = inner["op"]
            if str(op.get("client")) != peer:
                self.e2e_errors.append(
                    {"peer": peer, "code": "op_client_mismatch"})
            elif self.log.apply(op) and self.on_op:
                self.on_op(op)
        elif kind == "crdt-op" and inner.get("op"):
            op = inner["op"]
            if str(op.get("client")) != peer:
                self.e2e_errors.append(
                    {"peer": peer, "code": "op_client_mismatch"})
                return
            try:
                result = self.crdt.apply(op)
            except ValueError:
                return
            if result == "applied" and self.on_crdt_op:
                self.on_crdt_op(op)
        elif kind == "snapshot-request":
            self._send_e2e({"kind": "snapshot",
                            "snapshot": self._snapshot_payload(),
                            "oplog": self.log.snapshot()}, to=peer)
        elif kind == "snapshot":
            snapshot = inner.get("snapshot") or {}
            self.last_snapshot = snapshot
            if "registers" in snapshot:
                self.crdt.merge_snapshot(snapshot)
            if self.on_snapshot:
                self.on_snapshot(snapshot)
        elif kind == "sync-request":
            self._answer_sync(peer, inner.get("vector") or {})
        elif kind == "sync-ops":
            # Sync payloads legitimately carry other peers' ops;
            # the envelope signature makes the sender vouch for
            # them (a malicious member could forge history here —
            # per-op signing is not implemented; direct crdt-op
            # envelopes are sender-checked above).
            for op in inner.get("ops") or []:
                try:
                    result = self.crdt.apply(op)
                except ValueError:
                    continue
                if result == "applied" and self.on_crdt_op:
                    self.on_crdt_op(op)

    def crdt_set_attr(self, path, value):
        return self.send_crdt(self.crdt.set_attr(path, value))

    def crdt_set_prop(self, layer_id, path, value):
        return self.send_crdt(self.crdt.set_prop(layer_id, path, value))

    def crdt_add_layer(self, layer_id, props=None, after=None):
        return self.send_crdt(self.crdt.add_layer(layer_id, props, after))

    def crdt_remove_layer(self, layer_id):
        return self.send_crdt(self.crdt.remove_layer(layer_id))

    def crdt_move_layer(self, layer_id, after=None):
        return self.send_crdt(self.crdt.move_layer(layer_id, after))

    def request_snapshot(self):
        if self.e2e_session is not None:
            self._send_e2e({"kind": "snapshot-request"})
        else:
            self._send({"type": "snapshot-request"})

    def request_sync(self):
        """Ask peers for CRDT ops past our version vector."""
        if self.e2e_session is not None:
            self._send_e2e({"kind": "sync-request",
                            "vector": dict(self.crdt.vector)})
        else:
            self._send({"type": "sync-request",
                        "vector": dict(self.crdt.vector)})

    def _snapshot_payload(self):
        snap = self.crdt.snapshot()
        snap["fields"] = self.log.snapshot()["fields"]  # legacy readers
        return snap

    def _answer_sync(self, requester, vector):
        if self.crdt.can_serve(vector):
            ops = self.crdt.ops_since(vector)
            if not ops:
                return
            if self.e2e_session is not None:
                # Encrypted with our sender key; the requester
                # must already hold it (key exchange precedes
                # sync in E2E mode, else it retries).
                self._send_e2e({"kind": "sync-ops", "ops": ops},
                               to=requester)
            else:
                self._send({"type": "sync-ops", "to": requester,
                            "ops": ops})
        elif self.e2e_session is not None:
            self._send_e2e({"kind": "snapshot",
                            "snapshot": self._snapshot_payload(),
                            "oplog": self.log.snapshot()},
                           to=requester)
        else:
            self._send({"type": "snapshot", "to": requester,
                        "snapshot": self._snapshot_payload(),
                        "oplog": self.log.snapshot()})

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
                    try:
                        msg = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(msg, dict):
                        continue
                    kind = msg.get("type")
                    if kind in ("joined", "presence"):
                        self.peers = msg.get("peers", [])
                        if kind == "joined":
                            self.scope = msg.get("scope")
                            self._joined.set()
                        if self.e2e_session is not None:
                            for peer in self.peers:
                                if peer != self.client_id and peer \
                                        not in self._e2e_hello_sent_to:
                                    self._e2e_send_hello(peer)
                        if self.on_presence:
                            self.on_presence(self.peers)
                    elif kind == "signal":
                        if self.on_signal:
                            self.on_signal(msg.get("from"),
                                           msg.get("payload"))
                    elif kind in ("e2e-hello", "e2e-key", "e2e"):
                        if self.e2e_session is None:
                            continue
                        peer = str(msg.get("from"))
                        try:
                            if kind == "e2e-hello":
                                self._handle_e2e_hello(
                                    peer, msg.get("payload"))
                            elif kind == "e2e-key":
                                self.e2e_session.accept_distribution(
                                    peer, msg.get("payload"))
                            else:
                                plaintext = self.e2e_session.decrypt(
                                    peer, msg.get("payload"))
                                self._handle_e2e_inner(
                                    peer, json.loads(plaintext))
                        except (_e2e.E2EError, ValueError) as exc:
                            self.e2e_errors.append(
                                {"peer": peer,
                                 "code": getattr(exc, "code",
                                                 "malformed")})
                    elif kind == "error":
                        self.last_error = msg
                        if self.on_error:
                            self.on_error(msg)
                    elif kind in ("op", "crdt-op", "snapshot",
                                  "snapshot-request", "sync-request",
                                  "sync-ops") \
                            and self.e2e_session is not None:
                        # Downgrade protection: an E2E room does
                        # not accept or answer plaintext payloads.
                        self.e2e_downgrade_rejected += 1
                    elif kind == "op" and msg.get("op"):
                        if self.log.apply(msg["op"]) and self.on_op:
                            self.on_op(msg["op"])
                    elif kind == "crdt-op" and msg.get("op"):
                        try:
                            result = self.crdt.apply(msg["op"])
                        except ValueError:
                            continue
                        if result == "applied" and self.on_crdt_op:
                            self.on_crdt_op(msg["op"])
                    elif kind == "snapshot-request":
                        self._send({"type": "snapshot",
                                    "snapshot": self._snapshot_payload(),
                                    "oplog": self.log.snapshot()})
                    elif kind == "snapshot":
                        snapshot = msg.get("snapshot") or {}
                        self.last_snapshot = snapshot
                        if "registers" in snapshot:
                            self.crdt.merge_snapshot(snapshot)
                        if self.on_snapshot:
                            self.on_snapshot(snapshot)
                    elif kind == "sync-request" and msg.get("from"):
                        self._answer_sync(str(msg["from"]),
                                          msg.get("vector") or {})
                    elif kind == "sync-ops":
                        for op in msg.get("ops") or []:
                            try:
                                result = self.crdt.apply(op)
                            except ValueError:
                                continue
                            if result == "applied" and self.on_crdt_op:
                                self.on_crdt_op(op)
        except OSError:
            return

    def close(self):
        self._running = False
        try:
            self._sock.close()
        except OSError:
            pass
