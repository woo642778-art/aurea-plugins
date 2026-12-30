"""End-to-end encryption for collaboration (residual slice K).

The relay forwards opaque envelopes; it holds no key that can
decrypt them.  Construction, all implemented here in pure Python
(stdlib only) and checked against the RFC test vectors in the
tests:

* Identity: an X25519 key pair (RFC 7748) for key agreement plus
  an Ed25519 key pair (RFC 8032) for signing.  The fingerprint is
  SHA-256 over both public keys.
* Key exchange: a sender distributes its sender (chain) key to
  each peer encrypted under an ephemeral X25519 ECDH with that
  peer's identity key (HKDF-SHA256, RFC 5869, then
  ChaCha20-Poly1305 AEAD, RFC 8439), and signs the distribution
  bundle with its Ed25519 identity key.  The relay can neither
  read nor forge a distribution for an identity a peer has
  already pinned.
* Messages: sender-key ratchet (Megolm-style).  Each message key
  is HMAC-derived from the chain key and the chain advances, so
  compromising the current chain does not expose earlier message
  keys that were not retained.  Out-of-order delivery is handled
  with a bounded skipped-key cache; replays are rejected.  Every
  envelope is additionally Ed25519-signed, so a room member who
  holds the sender chain cannot forge messages as the sender.
* Rekey: ``rotate_sender_key`` starts a fresh chain/epoch; call
  it (and redistribute) when a member leaves.  A member who joins
  later receives only the current chain position, so history
  encrypted before they joined stays unreadable to them.

Honest limits:

* Trust on first use.  The first identity hello a peer sees is
  pinned; a later change is rejected.  But a relay that is
  malicious *from the start* can substitute its own identity on
  first contact — only comparing ``fingerprint`` out of band
  (safety-number style) prevents that.  There is no PKI, no
  key-transparency log, and no post-quantum agreement.
* Pure-Python arithmetic is not constant-time.  This is a
  reference core for the editor, not a side-channel-hardened
  production implementation; the host port should use the
  platform crypto (CryptoKit / BoringSSL) with the same wire
  format.
* Metadata is not hidden: the relay still sees room, client ids,
  message sizes, timing and presence.  Forward secrecy covers
  message contents after chain advance, except keys retained in
  the skipped-key cache for out-of-order messages.
* No post-compromise security until the sender rotates its key
  and redistributes; a stolen current chain decrypts future
  messages of that epoch (but cannot forge signed envelopes
  without the Ed25519 identity key).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import struct

MAX_SKIP = 256


class E2EError(Exception):
    def __init__(self, code, message=""):
        super().__init__(message or code)
        self.code = code


def _b64(data):
    return base64.b64encode(data).decode("ascii")


def _unb64(text, what="value"):
    try:
        return base64.b64decode(text, validate=True)
    except (ValueError, TypeError):
        raise E2EError("malformed", "bad base64 %s" % what)


# ------------------------------------------------------------ X25519

_P25519 = 2 ** 255 - 19


def _clamp(scalar):
    k = bytearray(scalar)
    if len(k) != 32:
        raise ValueError("X25519 scalar must be 32 bytes")
    k[0] &= 248
    k[31] &= 127
    k[31] |= 64
    return int.from_bytes(k, "little")


def x25519(scalar, u_bytes):
    """RFC 7748 X25519.  Raises E2EError on a low-order peer point
    (all-zero shared secret), which would otherwise be a
    contributory-behaviour failure."""
    if len(u_bytes) != 32:
        raise ValueError("X25519 u-coordinate must be 32 bytes")
    k = _clamp(scalar)
    x1 = int.from_bytes(u_bytes, "little") & ((1 << 255) - 1)
    x2, z2, x3, z3, swap = 1, 0, x1, 1, 0
    a24 = 121665
    for t in range(254, -1, -1):
        bit = (k >> t) & 1
        swap ^= bit
        if swap:
            x2, x3 = x3, x2
            z2, z3 = z3, z2
        swap = bit
        a = (x2 + z2) % _P25519
        aa = a * a % _P25519
        b = (x2 - z2) % _P25519
        bb = b * b % _P25519
        e = (aa - bb) % _P25519
        c = (x3 + z3) % _P25519
        d = (x3 - z3) % _P25519
        da = d * a % _P25519
        cb = c * b % _P25519
        x3 = (da + cb) ** 2 % _P25519
        z3 = x1 * (da - cb) ** 2 % _P25519
        x2 = aa * bb % _P25519
        z2 = e * (aa + a24 * e) % _P25519
    if swap:
        x2, x3 = x3, x2
        z2, z3 = z3, z2
    result = x2 * pow(z2, _P25519 - 2, _P25519) % _P25519
    out = result.to_bytes(32, "little")
    if out == b"\x00" * 32:
        raise E2EError("low_order_point",
                       "peer X25519 point gives a zero shared secret")
    return out


_X25519_BASE = (9).to_bytes(32, "little")


def x25519_keypair(seed=None):
    private = seed if seed is not None else secrets.token_bytes(32)
    return private, x25519(private, _X25519_BASE)


# ------------------------------------------------------------ Ed25519

_ED_Q = 2 ** 255 - 19
_ED_L = 2 ** 252 + 27742317777372353535851937790883648493
_ED_D = (-121665 * pow(121666, _ED_Q - 2, _ED_Q)) % _ED_Q
_ED_I = pow(2, (_ED_Q - 1) // 4, _ED_Q)


def _ed_xrecover(y):
    xx = (y * y - 1) * pow(_ED_D * y * y + 1, _ED_Q - 2, _ED_Q) % _ED_Q
    x = pow(xx, (_ED_Q + 3) // 8, _ED_Q)
    if (x * x - xx) % _ED_Q != 0:
        x = x * _ED_I % _ED_Q
    if (x * x - xx) % _ED_Q != 0:
        raise E2EError("bad_point", "point is not on the Ed25519 curve")
    if x & 1:
        x = _ED_Q - x
    return x


_ED_BY = 4 * pow(5, _ED_Q - 2, _ED_Q) % _ED_Q
_ED_BX = _ed_xrecover(_ED_BY)
# Extended coordinates (X, Y, Z, T) with x=X/Z, y=Y/Z, T=XY/Z:
# addition needs no field inversion, unlike affine form.
_ED_B = (_ED_BX, _ED_BY, 1, _ED_BX * _ED_BY % _ED_Q)
_ED_IDENTITY = (0, 1, 1, 0)


def _ed_add(p, q):
    # Hisil et al. extended-coordinate addition for a = -1.
    x1, y1, z1, t1 = p
    x2, y2, z2, t2 = q
    a = (y1 - x1) * (y2 - x2) % _ED_Q
    b = (y1 + x1) * (y2 + x2) % _ED_Q
    c = 2 * _ED_D * t1 * t2 % _ED_Q
    d = 2 * z1 * z2 % _ED_Q
    e, f, g, h = (b - a) % _ED_Q, (d - c) % _ED_Q, \
        (d + c) % _ED_Q, (b + a) % _ED_Q
    return e * f % _ED_Q, g * h % _ED_Q, f * g % _ED_Q, e * h % _ED_Q


def _ed_mul(point, scalar):
    result = _ED_IDENTITY
    addend = point
    while scalar:
        if scalar & 1:
            result = _ed_add(result, addend)
        addend = _ed_add(addend, addend)
        scalar >>= 1
    return result


def _ed_affine(point):
    x, y, z, _t = point
    z_inv = pow(z, _ED_Q - 2, _ED_Q)
    return x * z_inv % _ED_Q, y * z_inv % _ED_Q


def _ed_encode_point(point):
    x, y = _ed_affine(point)
    bits = y | ((x & 1) << 255)
    return bits.to_bytes(32, "little")


def _ed_decode_point(data):
    if len(data) != 32:
        raise E2EError("bad_point", "Ed25519 point must be 32 bytes")
    bits = int.from_bytes(data, "little")
    sign = bits >> 255
    y = bits & ((1 << 255) - 1)
    if y >= _ED_Q:
        raise E2EError("bad_point", "Ed25519 y out of range")
    x = _ed_xrecover(y)
    if (x & 1) != sign:
        x = _ED_Q - x
    if (-x * x + y * y - 1 - _ED_D * x * x * y * y) % _ED_Q != 0:
        raise E2EError("bad_point", "point is not on the Ed25519 curve")
    return x, y, 1, x * y % _ED_Q


def _ed_expand(seed):
    if len(seed) != 32:
        raise ValueError("Ed25519 seed must be 32 bytes")
    digest = hashlib.sha512(seed).digest()
    a = int.from_bytes(digest[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, digest[32:]


def ed25519_keypair(seed=None):
    seed = seed if seed is not None else secrets.token_bytes(32)
    a, _prefix = _ed_expand(seed)
    return seed, _ed_encode_point(_ed_mul(_ED_B, a))


def ed25519_sign(seed, message):
    a, prefix = _ed_expand(seed)
    public = _ed_encode_point(_ed_mul(_ED_B, a))
    r = int.from_bytes(hashlib.sha512(prefix + message).digest(),
                       "little") % _ED_L
    r_enc = _ed_encode_point(_ed_mul(_ED_B, r))
    k = int.from_bytes(
        hashlib.sha512(r_enc + public + message).digest(),
        "little") % _ED_L
    s = (r + k * a) % _ED_L
    return r_enc + s.to_bytes(32, "little")


def ed25519_verify(public, message, signature):
    if len(public) != 32 or len(signature) != 64:
        return False
    try:
        a_point = _ed_decode_point(public)
        r_point = _ed_decode_point(signature[:32])
    except E2EError:
        return False
    s = int.from_bytes(signature[32:], "little")
    if s >= _ED_L:
        return False
    k = int.from_bytes(
        hashlib.sha512(signature[:32] + public + message).digest(),
        "little") % _ED_L
    return _ed_affine(_ed_mul(_ED_B, s)) == _ed_affine(
        _ed_add(r_point, _ed_mul(a_point, k)))


# ------------------------------------------------------------ HKDF

def hkdf_sha256(ikm, salt=None, info=b"", length=32):
    """RFC 5869 HKDF with SHA-256."""
    if salt is None:
        salt = b"\x00" * 32
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out, block, counter = b"", b"", 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([counter]),
                         hashlib.sha256).digest()
        out += block
        counter += 1
    return out[:length]


# ------------------------------------------------- ChaCha20-Poly1305

def _rotl32(v, n):
    return ((v << n) | (v >> (32 - n))) & 0xFFFFFFFF


def _quarter_round(x, a, b, c, d):
    x[a] = (x[a] + x[b]) & 0xFFFFFFFF
    x[d] = _rotl32(x[d] ^ x[a], 16)
    x[c] = (x[c] + x[d]) & 0xFFFFFFFF
    x[b] = _rotl32(x[b] ^ x[c], 12)
    x[a] = (x[a] + x[b]) & 0xFFFFFFFF
    x[d] = _rotl32(x[d] ^ x[a], 8)
    x[c] = (x[c] + x[d]) & 0xFFFFFFFF
    x[b] = _rotl32(x[b] ^ x[c], 7)


def _chacha20_block(key, counter, nonce):
    constants = b"expand 32-byte k"
    state = list(struct.unpack("<4I", constants)
                 + struct.unpack("<8I", key)
                 + (counter,) + struct.unpack("<3I", nonce))
    work = list(state)
    for _ in range(10):
        _quarter_round(work, 0, 4, 8, 12)
        _quarter_round(work, 1, 5, 9, 13)
        _quarter_round(work, 2, 6, 10, 14)
        _quarter_round(work, 3, 7, 11, 15)
        _quarter_round(work, 0, 5, 10, 15)
        _quarter_round(work, 1, 6, 11, 12)
        _quarter_round(work, 2, 7, 8, 13)
        _quarter_round(work, 3, 4, 9, 14)
    return struct.pack("<16I", *[((w + s) & 0xFFFFFFFF)
                                 for w, s in zip(work, state)])


def chacha20_xor(key, nonce, data, counter=1):
    out = bytearray()
    for offset in range(0, len(data), 64):
        block = _chacha20_block(key, counter, nonce)
        chunk = data[offset:offset + 64]
        out += bytes(c ^ k for c, k in zip(chunk, block))
        counter += 1
    return bytes(out)


def poly1305_mac(key, data):
    r = int.from_bytes(key[:16], "little") & 0x0ffffffc0ffffffc0ffffffc0fffffff
    s = int.from_bytes(key[16:], "little")
    prime = (1 << 130) - 5
    acc = 0
    for offset in range(0, len(data), 16):
        chunk = data[offset:offset + 16]
        n = int.from_bytes(chunk, "little") + (1 << (8 * len(chunk)))
        acc = ((acc + n) * r) % prime
    return ((acc + s) % (1 << 128)).to_bytes(16, "little")


def _pad16(data):
    return b"\x00" * (-len(data) % 16)


def chacha20poly1305_encrypt(key, nonce, plaintext, aad=b""):
    """RFC 8439 AEAD.  Returns ciphertext || 16-byte tag."""
    if len(key) != 32 or len(nonce) != 12:
        raise ValueError("ChaCha20-Poly1305 needs a 32-byte key "
                         "and 12-byte nonce")
    poly_key = _chacha20_block(key, 0, nonce)[:32]
    ciphertext = chacha20_xor(key, nonce, plaintext, counter=1)
    mac_data = (aad + _pad16(aad) + ciphertext + _pad16(ciphertext)
                + struct.pack("<QQ", len(aad), len(ciphertext)))
    return ciphertext + poly1305_mac(poly_key, mac_data)


def chacha20poly1305_decrypt(key, nonce, ciphertext_and_tag, aad=b""):
    if len(ciphertext_and_tag) < 16:
        raise E2EError("auth_failed", "ciphertext shorter than tag")
    ciphertext, tag = ciphertext_and_tag[:-16], ciphertext_and_tag[-16:]
    poly_key = _chacha20_block(key, 0, nonce)[:32]
    mac_data = (aad + _pad16(aad) + ciphertext + _pad16(ciphertext)
                + struct.pack("<QQ", len(aad), len(ciphertext)))
    if not hmac.compare_digest(poly1305_mac(poly_key, mac_data), tag):
        raise E2EError("auth_failed", "AEAD tag verification failed")
    return chacha20_xor(key, nonce, ciphertext, counter=1)


# ------------------------------------------------------------ identity

class Identity:
    """Long-term identity: X25519 (agreement) + Ed25519 (signing)."""

    def __init__(self, x_private=None, ed_seed=None):
        self.x_private, self.x_public = x25519_keypair(x_private)
        self.ed_seed, self.ed_public = ed25519_keypair(ed_seed)

    @classmethod
    def from_seeds(cls, x_seed, ed_seed):
        return cls(x_seed, ed_seed)

    @property
    def fingerprint(self):
        return hashlib.sha256(b"aurea-e2e-identity\0" + self.x_public
                              + self.ed_public).hexdigest()

    def fingerprint_groups(self):
        fp = self.fingerprint
        return " ".join(fp[i:i + 4] for i in range(0, len(fp), 4))


def _canonical(obj):
    return json.dumps(obj, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


# ------------------------------------------------------------ session

class _Inbound:
    __slots__ = ("key_id", "chain", "next_counter", "skipped")

    def __init__(self, key_id, chain, counter):
        self.key_id = key_id
        self.chain = chain
        self.next_counter = counter
        self.skipped = {}       # counter -> message key


class E2ESession:
    """One client's E2E state for one room (see module docstring)."""

    def __init__(self, client_id, room, identity=None):
        self.client_id = str(client_id)
        self.room = str(room)
        self.identity = identity or Identity()
        self.pinned = {}        # peer -> (x_public, ed_public, fp)
        self.inbound = {}       # peer -> _Inbound (current epoch)
        self.prev_inbound = {}  # peer -> _Inbound (previous epoch)
        self.distributed_to = set()
        self._new_sender_key()

    def _new_sender_key(self):
        self.sender_chain = secrets.token_bytes(32)
        self.sender_key_id = secrets.token_hex(8)
        self.sender_counter = 0
        self.distributed_to = set()

    def rotate_sender_key(self):
        """Fresh sender epoch; redistribute to remaining peers.
        Call when a member leaves so they cannot read further
        messages (they keep whatever they already decrypted)."""
        self._new_sender_key()

    # -- identity hello / TOFU pinning -------------------------------
    def hello(self):
        body = {"v": 1, "room": self.room, "client": self.client_id,
                "x_pub": _b64(self.identity.x_public),
                "ed_pub": _b64(self.identity.ed_public)}
        body["sig"] = _b64(ed25519_sign(
            self.identity.ed_seed, b"aurea-e2e-hello\0" + _canonical(body)))
        return body

    def accept_hello(self, peer, hello):
        """Verify + pin a peer identity.  Returns (fingerprint,
        is_new).  Raises E2EError on a bad signature, a room/client
        mismatch, or an identity change for a pinned peer."""
        peer = str(peer)
        if not isinstance(hello, dict) \
                or hello.get("room") != self.room \
                or hello.get("client") != peer:
            raise E2EError("hello_mismatch",
                           "hello is not for this room/peer")
        x_pub = _unb64(hello.get("x_pub", ""), "x_pub")
        ed_pub = _unb64(hello.get("ed_pub", ""), "ed_pub")
        if len(x_pub) != 32 or len(ed_pub) != 32:
            raise E2EError("malformed", "identity keys must be 32 bytes")
        body = {k: hello[k] for k in ("v", "room", "client",
                                      "x_pub", "ed_pub")
                if k in hello}
        if not ed25519_verify(ed_pub,
                              b"aurea-e2e-hello\0" + _canonical(body),
                              _unb64(hello.get("sig", ""), "sig")):
            raise E2EError("bad_signature", "hello signature invalid")
        fingerprint = hashlib.sha256(
            b"aurea-e2e-identity\0" + x_pub + ed_pub).hexdigest()
        existing = self.pinned.get(peer)
        if existing is not None:
            if existing[2] != fingerprint:
                raise E2EError(
                    "identity_changed",
                    "pinned identity for %r changed (%s -> %s); "
                    "verify out of band before trusting"
                    % (peer, existing[2], fingerprint))
            return fingerprint, False
        self.pinned[peer] = (x_pub, ed_pub, fingerprint)
        return fingerprint, True

    def peer_fingerprint(self, peer):
        pinned = self.pinned.get(str(peer))
        return pinned[2] if pinned else None

    def forget_peer(self, peer):
        peer = str(peer)
        self.pinned.pop(peer, None)
        self.inbound.pop(peer, None)
        self.prev_inbound.pop(peer, None)
        self.distributed_to.discard(peer)

    # -- sender-key distribution --------------------------------------
    def distribution_for(self, peer):
        """Encrypted+signed sender-key bundle for one pinned peer.
        The relay sees only the ephemeral public key and ciphertext."""
        peer = str(peer)
        pinned = self.pinned.get(peer)
        if pinned is None:
            raise E2EError("unknown_peer",
                           "no pinned identity for %r" % peer)
        eph_private, eph_public = x25519_keypair()
        shared = x25519(eph_private, pinned[0])
        key = hkdf_sha256(
            shared, salt=self.room.encode("utf-8"),
            info=b"aurea-e2e-sender-key\0"
            + self.client_id.encode() + b"\0" + peer.encode())
        nonce = secrets.token_bytes(12)
        plaintext = _canonical({
            "chain": _b64(self.sender_chain),
            "counter": self.sender_counter,
            "key_id": self.sender_key_id})
        aad = b"aurea-e2e-distribution\0" + self.room.encode() \
            + b"\0" + self.client_id.encode() + b"\0" + peer.encode()
        bundle = {"v": 1, "room": self.room, "from": self.client_id,
                  "to": peer, "eph_pub": _b64(eph_public),
                  "nonce": _b64(nonce),
                  "ciphertext": _b64(chacha20poly1305_encrypt(
                      key, nonce, plaintext, aad))}
        bundle["sig"] = _b64(ed25519_sign(
            self.identity.ed_seed,
            b"aurea-e2e-distribution-sig\0" + _canonical(bundle)))
        self.distributed_to.add(peer)
        return bundle

    def accept_distribution(self, peer, bundle):
        """Verify, decrypt and install a peer's sender key.
        Returns True if installed, False for a duplicate of the
        current epoch at an already-consumed position."""
        peer = str(peer)
        pinned = self.pinned.get(peer)
        if pinned is None:
            raise E2EError("unknown_peer",
                           "distribution from unpinned peer %r" % peer)
        if not isinstance(bundle, dict) \
                or bundle.get("room") != self.room \
                or bundle.get("from") != peer \
                or bundle.get("to") != self.client_id:
            raise E2EError("distribution_mismatch")
        body = {k: bundle[k] for k in
                ("v", "room", "from", "to", "eph_pub", "nonce",
                 "ciphertext") if k in bundle}
        if not ed25519_verify(
                pinned[1],
                b"aurea-e2e-distribution-sig\0" + _canonical(body),
                _unb64(bundle.get("sig", ""), "sig")):
            raise E2EError("bad_signature",
                           "distribution signature invalid")
        shared = x25519(self.identity.x_private,
                        _unb64(bundle["eph_pub"], "eph_pub"))
        key = hkdf_sha256(
            shared, salt=self.room.encode("utf-8"),
            info=b"aurea-e2e-sender-key\0" + peer.encode()
            + b"\0" + self.client_id.encode())
        aad = b"aurea-e2e-distribution\0" + self.room.encode() \
            + b"\0" + peer.encode() + b"\0" + self.client_id.encode()
        plaintext = chacha20poly1305_decrypt(
            key, _unb64(bundle["nonce"], "nonce"),
            _unb64(bundle["ciphertext"], "ciphertext"), aad)
        try:
            data = json.loads(plaintext)
            chain = _unb64(data["chain"], "chain")
            counter = int(data["counter"])
            key_id = str(data["key_id"])
        except (ValueError, KeyError, TypeError):
            raise E2EError("malformed", "sender-key payload invalid")
        if len(chain) != 32 or counter < 0:
            raise E2EError("malformed", "sender-key payload invalid")
        current = self.inbound.get(peer)
        if current is not None and current.key_id == key_id:
            # Duplicate redistribution of the installed epoch.
            # Never jump to its counter: the installed chain
            # already derives every later position, and jumping
            # would burn in-flight messages.
            return False
        if current is not None:
            self.prev_inbound[peer] = current   # in-flight grace
        self.inbound[peer] = _Inbound(key_id, chain, counter)
        return True

    def has_inbound(self, peer):
        return str(peer) in self.inbound

    # -- message ratchet -----------------------------------------------
    @staticmethod
    def _message_key(chain):
        return hmac.new(chain, b"\x01", hashlib.sha256).digest()

    @staticmethod
    def _advance(chain):
        return hmac.new(chain, b"\x02", hashlib.sha256).digest()

    def encrypt(self, plaintext):
        """Encrypt bytes for every peer holding the sender key.
        Returns the opaque envelope dict the relay forwards."""
        if isinstance(plaintext, str):
            plaintext = plaintext.encode("utf-8")
        counter = self.sender_counter
        message_key = self._message_key(self.sender_chain)
        self.sender_chain = self._advance(self.sender_chain)
        self.sender_counter += 1
        key = hmac.new(message_key, b"key", hashlib.sha256).digest()
        nonce = hmac.new(message_key, b"nonce",
                         hashlib.sha256).digest()[:12]
        aad = self._aad(self.client_id, self.sender_key_id, counter)
        envelope = {"v": 1, "key_id": self.sender_key_id,
                    "counter": counter,
                    "ciphertext": _b64(chacha20poly1305_encrypt(
                        key, nonce, plaintext, aad))}
        envelope["sig"] = _b64(ed25519_sign(
            self.identity.ed_seed,
            b"aurea-e2e-envelope\0" + _canonical(envelope)))
        return envelope

    def _aad(self, sender, key_id, counter):
        return (b"aurea-e2e-message\0" + self.room.encode() + b"\0"
                + sender.encode() + b"\0" + key_id.encode() + b"\0"
                + struct.pack(">Q", counter))

    def decrypt(self, peer, envelope):
        """Verify + decrypt an envelope from ``peer``.  Raises
        E2EError on forgery, replay, an unknown epoch, or a gap
        larger than the skipped-key bound."""
        peer = str(peer)
        pinned = self.pinned.get(peer)
        if pinned is None:
            raise E2EError("unknown_peer",
                           "envelope from unpinned peer %r" % peer)
        if not isinstance(envelope, dict):
            raise E2EError("malformed", "envelope is not an object")
        body = {k: envelope[k] for k in
                ("v", "key_id", "counter", "ciphertext")
                if k in envelope}
        if not ed25519_verify(
                pinned[1], b"aurea-e2e-envelope\0" + _canonical(body),
                _unb64(envelope.get("sig", ""), "sig")):
            raise E2EError("bad_signature", "envelope signature invalid")
        key_id, counter = str(envelope.get("key_id")), \
            envelope.get("counter")
        if not isinstance(counter, int) or counter < 0:
            raise E2EError("malformed", "bad envelope counter")
        inbound = None
        for candidate in (self.inbound.get(peer),
                          self.prev_inbound.get(peer)):
            if candidate is not None and candidate.key_id == key_id:
                inbound = candidate
                break
        if inbound is None:
            raise E2EError("unknown_epoch",
                           "no sender key for epoch %r" % key_id)
        ciphertext = _unb64(envelope["ciphertext"], "ciphertext")
        aad = self._aad(peer, key_id, counter)

        def open_with(message_key):
            key = hmac.new(message_key, b"key",
                           hashlib.sha256).digest()
            nonce = hmac.new(message_key, b"nonce",
                             hashlib.sha256).digest()[:12]
            return chacha20poly1305_decrypt(key, nonce, ciphertext, aad)

        if counter < inbound.next_counter:
            message_key = inbound.skipped.get(counter)
            if message_key is None:
                raise E2EError("replay",
                               "counter %d already consumed" % counter)
            plaintext = open_with(message_key)   # verify before delete
            del inbound.skipped[counter]
            return plaintext
        gap = counter - inbound.next_counter
        if gap > MAX_SKIP:
            raise E2EError("gap_too_large",
                           "%d messages skipped (bound %d)"
                           % (gap, MAX_SKIP))
        # Derive tentatively; commit only after the tag verifies,
        # so a forged envelope cannot burn chain positions.
        chain, skipped = inbound.chain, {}
        for skipped_counter in range(inbound.next_counter, counter):
            skipped[skipped_counter] = self._message_key(chain)
            chain = self._advance(chain)
        plaintext = open_with(self._message_key(chain))
        inbound.skipped.update(skipped)
        inbound.chain = self._advance(chain)
        inbound.next_counter = counter + 1
        return plaintext
