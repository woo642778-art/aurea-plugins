"""ICE / TURN for collaboration (residual slice K).

Locally verifiable scope, implemented for real (stdlib only, on
top of ``collab``'s RFC 5389 STUN codec):

* Candidates (RFC 8445 section 5.1): host / srflx / prflx / relay
  model, SDP ``a=candidate`` format+parse, RFC priority formula
  (type preference / local preference / component), foundations.
* Gathering: host candidates from local addresses with bound UDP
  sockets; server-reflexive candidates via STUN binding over the
  same socket the checks will use (so the mapping is the one a
  peer would reach).
* TURN client (RFC 5766): Allocate with the 401 long-term
  credential challenge (USERNAME/REALM/NONCE/MESSAGE-INTEGRITY,
  key = MD5(username:realm:password)), Refresh, CreatePermission,
  ChannelBind, Send/Data indications and ChannelData framing.
  Without credentials a real TURN server will only issue the 401
  challenge — that challenge path is implemented and tested;
  actually obtaining a relayed allocation requires credentials
  this module does not invent.
* ICE agent (RFC 8445): candidate-pair formation with pair
  priorities and redundant-pair pruning, connectivity checks as
  STUN binding requests carrying USERNAME (remote:local ufrag),
  MESSAGE-INTEGRITY (remote password), PRIORITY, ICE-CONTROLLING
  / ICE-CONTROLLED tie-breakers and USE-CANDIDATE nomination;
  responder verification, role-conflict 487 handling with role
  switch, peer-reflexive candidate learning, regular nomination,
  and consent freshness (RFC 8445 section 11) bookkeeping.
  Signalling (ufrag/password/candidates) serialises as SDP lines
  and can ride the relay's opaque ``signal`` messages.
* The agent is transport-agnostic: ``make_check`` returns the
  datagram plus source/destination, ``handle_datagram`` consumes
  one.  Tests drive two agents against each other in memory
  (including a simulated NAT mapping) and, where the OS permits
  UDP, over real loopback sockets.

Honest limits:

* UDP candidates only: no TCP candidates, no mDNS ``.local``
  candidates, no ICE restart / renomination after failure beyond
  re-running checks, no DTLS/SRTP or data-channel stack on top.
* No real NAT traversal has been measured: symmetric-NAT and
  firewall behaviour, and a real TURN allocation, need a public
  server and credentials (not-run).  What is verified is the
  wire protocol and the agent state machine.
* Passwords/ufrags are short-term ICE credentials exchanged over
  the (authenticated, optionally E2E-encrypted) signalling
  channel; if signalling is plaintext, an on-path attacker can
  hijack checks.  Candidate IPs leak local network topology to
  the peer, as with any ICE implementation.
"""
from __future__ import annotations

import binascii
import hashlib
import hmac
import ipaddress
import secrets
import socket
import struct
import time

try:
    from . import collab
except ImportError:                     # imported as a top module
    import collab

# STUN methods / classes (RFC 5389 + RFC 5766 TURN).
METHOD_BINDING = 0x001
METHOD_ALLOCATE = 0x003
METHOD_REFRESH = 0x004
METHOD_SEND = 0x006
METHOD_DATA = 0x007
METHOD_CREATE_PERMISSION = 0x008
METHOD_CHANNEL_BIND = 0x009
CLASS_REQUEST = 0x000
CLASS_INDICATION = 0x010
CLASS_SUCCESS = 0x100
CLASS_ERROR = 0x110


def stun_type(method, cls):
    return (method & 0xF80) << 2 | (cls & 0x110) | (method & 0x70) << 1 \
        | (method & 0x00F)


ATTR_PRIORITY = 0x0024
ATTR_USE_CANDIDATE = 0x0025
ATTR_ICE_CONTROLLED = 0x8029
ATTR_ICE_CONTROLLING = 0x802A
ATTR_CHANNEL_NUMBER = 0x000C
ATTR_LIFETIME = 0x000D
ATTR_XOR_PEER_ADDRESS = 0x0012
ATTR_DATA = 0x0013
ATTR_REALM = 0x0014
ATTR_NONCE = 0x0015
ATTR_XOR_RELAYED_ADDRESS = 0x0016
ATTR_REQUESTED_TRANSPORT = 0x0019
ATTR_DONT_FRAGMENT = 0x001A
ATTR_RESERVATION_TOKEN = 0x0022

TYPE_PREFERENCE = {"host": 126, "prflx": 110, "srflx": 100, "relay": 0}
_ICE_ALPHABET = ("ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                 "abcdefghijklmnopqrstuvwxyz0123456789+/")


class IceError(Exception):
    def __init__(self, code, message=""):
        super().__init__(message or code)
        self.code = code


def generate_ufrag():
    return "".join(secrets.choice(_ICE_ALPHABET) for _ in range(8))


def generate_password():
    # RFC 8445: password is 22..256 chars of the ICE alphabet.
    return "".join(secrets.choice(_ICE_ALPHABET) for _ in range(24))


def candidate_priority(cand_type, local_preference=65535, component=1):
    """RFC 8445 section 5.1.2.1 priority."""
    if cand_type not in TYPE_PREFERENCE:
        raise IceError("bad_type", "unknown candidate type %r" % cand_type)
    if not 0 <= local_preference <= 65535:
        raise IceError("bad_local_preference")
    if not 1 <= component <= 256:
        raise IceError("bad_component")
    return (TYPE_PREFERENCE[cand_type] << 24) \
        + (local_preference << 8) + (256 - component)


def _foundation(cand_type, base_ip, transport):
    raw = ("%s|%s|%s" % (cand_type, base_ip, transport)).encode()
    return "%x" % (binascii.crc32(raw) & 0xFFFFFFFF)


class Candidate:
    __slots__ = ("foundation", "component", "transport", "priority",
                 "ip", "port", "type", "related_ip", "related_port",
                 "extensions")

    def __init__(self, ip, port, cand_type="host", component=1,
                 transport="udp", priority=None, local_preference=65535,
                 related_ip=None, related_port=None, foundation=None,
                 extensions=None):
        self.ip = str(ipaddress.ip_address(ip))
        self.port = int(port)
        if not 0 < self.port <= 65535:
            raise IceError("bad_port")
        self.type = cand_type
        self.component = int(component)
        self.transport = transport.lower()
        self.priority = int(priority) if priority is not None else \
            candidate_priority(cand_type, local_preference, component)
        self.related_ip = related_ip
        self.related_port = related_port
        self.foundation = foundation or _foundation(
            cand_type, related_ip or ip, self.transport)
        self.extensions = dict(extensions or {})

    @property
    def address(self):
        return self.ip, self.port

    @property
    def base_address(self):
        if self.related_ip is not None:
            return self.related_ip, self.related_port
        return self.address

    def __eq__(self, other):
        return isinstance(other, Candidate) and \
            (self.foundation, self.component, self.transport,
             self.priority, self.ip, self.port, self.type,
             self.related_ip, self.related_port) == \
            (other.foundation, other.component, other.transport,
             other.priority, other.ip, other.port, other.type,
             other.related_ip, other.related_port)

    def __hash__(self):
        return hash((self.ip, self.port, self.type, self.component))

    def __repr__(self):
        return "Candidate(%s %s:%d prio=%d)" % (
            self.type, self.ip, self.port, self.priority)

    def to_sdp(self):
        parts = ["candidate:%s" % self.foundation, str(self.component),
                 self.transport, str(self.priority), self.ip,
                 str(self.port), "typ", self.type]
        if self.related_ip is not None:
            parts += ["raddr", str(self.related_ip),
                      "rport", str(self.related_port)]
        for key, value in sorted(self.extensions.items()):
            parts += [key, str(value)]
        return " ".join(parts)

    @classmethod
    def from_sdp(cls, text):
        text = text.strip()
        if text.startswith("a="):
            text = text[2:]
        if not text.startswith("candidate:"):
            raise IceError("bad_candidate", "not a candidate attribute")
        fields = text[len("candidate:"):].split()
        if len(fields) < 8 or fields[6] != "typ":
            raise IceError("bad_candidate", "malformed candidate")
        foundation, component, transport, priority, ip, port = \
            fields[0], int(fields[1]), fields[2], int(fields[3]), \
            fields[4], int(fields[5])
        cand_type = fields[7]
        rest = fields[8:]
        if len(rest) % 2:
            raise IceError("bad_candidate", "odd extension fields")
        extensions = dict(zip(rest[0::2], rest[1::2]))
        related_ip = extensions.pop("raddr", None)
        related_port = extensions.pop("rport", None)
        return cls(ip, port, cand_type, component, transport,
                   priority=priority, related_ip=related_ip,
                   related_port=int(related_port)
                   if related_port is not None else None,
                   foundation=foundation, extensions=extensions)


def gather_host_candidates(include_loopback=True, component=1):
    """Bind a UDP socket per local address; return
    (candidates, {(ip, port): socket}).  The caller owns the
    sockets — checks must be sent from them so NAT mappings and
    the advertised ports match.  Local preference prefers
    non-loopback IPv4, then IPv6, then loopback."""
    addresses = []
    try:
        infos = socket.getaddrinfo(socket.gethostname(), None,
                                   socket.AF_UNSPEC, socket.SOCK_DGRAM)
    except socket.gaierror:
        infos = []
    for family, _type, _proto, _name, sockaddr in infos:
        ip = sockaddr[0]
        if ip not in addresses:
            addresses.append(ip)
    if include_loopback:
        for ip in ("127.0.0.1", "::1"):
            if ip not in addresses:
                addresses.append(ip)
    candidates, sockets = [], {}
    for ip in addresses:
        addr = ipaddress.ip_address(ip)
        if addr.is_link_local or addr.is_unspecified:
            continue
        if addr.is_loopback and not include_loopback:
            continue
        family = socket.AF_INET6 if addr.version == 6 else socket.AF_INET
        sock = socket.socket(family, socket.SOCK_DGRAM)
        try:
            sock.bind((ip, 0))
        except OSError:
            sock.close()
            continue
        port = sock.getsockname()[1]
        if addr.is_loopback:
            local_pref = 1000
        elif addr.version == 4:
            local_pref = 65535
        else:
            local_pref = 60000
        candidate = Candidate(ip, port, "host", component,
                              local_preference=local_pref)
        candidates.append(candidate)
        sockets[candidate.address] = sock
    candidates.sort(key=lambda c: -c.priority)
    return candidates, sockets


def srflx_candidate(host_candidate, stun_host, stun_port=3478,
                    timeout=3.0, sock=None):
    """Server-reflexive candidate for a host candidate via STUN.
    Returns None when the reflexive address is the host address
    itself (no NAT; the candidate would be redundant)."""
    result = collab.stun_binding_request(stun_host, stun_port,
                                         timeout=timeout, sock=sock)
    ip, port = result["mapped_address"]
    if (ip, port) == host_candidate.address:
        return None
    return Candidate(ip, port, "srflx", host_candidate.component,
                     related_ip=host_candidate.ip,
                     related_port=host_candidate.port)


# ------------------------------------------------------------ TURN

class TurnError(IceError):
    def __init__(self, code, message="", error_code=None, realm=None,
                 nonce=None):
        super().__init__(code, message)
        self.error_code = error_code
        self.realm = realm
        self.nonce = nonce


def turn_long_term_key(username, realm, password):
    return hashlib.md5(("%s:%s:%s" % (username, realm, password))
                       .encode("utf-8")).digest()


def _attr_values(decoded):
    values = {}
    for attr_type, value in decoded["attributes"]:
        values.setdefault(attr_type, []).append(value)
    return values


def _decode_xor_address(value, transaction_id):
    return collab._decode_stun_address(value, transaction_id, xor=True)


class TurnClient:
    """RFC 5766 TURN client over one UDP socket (injectable for
    tests).  ``allocate`` performs the unauthenticated request,
    parses the 401 challenge, and retries with long-term
    credentials when username/password are given; without them it
    raises TurnError(code='auth_required') carrying realm/nonce —
    the most a credential-less client can obtain from a real
    server."""

    def __init__(self, host, port=3478, username=None, password=None,
                 timeout=3.0, sock=None):
        self.host, self.port = host, port
        self.username, self.password = username, password
        self.timeout = timeout
        self.realm = None
        self.nonce = None
        self.relayed_address = None
        self.lifetime = None
        self._own_sock = sock is None
        if sock is None:
            family = socket.AF_INET6 if ":" in str(host) \
                else socket.AF_INET
            sock = socket.socket(family, socket.SOCK_DGRAM)
        self.sock = sock

    def close(self):
        if self._own_sock:
            self.sock.close()

    def _key(self):
        if self.username is None or self.realm is None:
            return None
        return turn_long_term_key(self.username, self.realm,
                                  self.password or "")

    def _request(self, method, attributes=(), authenticated=True):
        transaction_id = secrets.token_bytes(12)
        attrs = list(attributes)
        key = self._key() if authenticated else None
        if key is not None:
            attrs.append((ATTR_REALM, self.realm.encode("utf-8")))
            if self.nonce:
                attrs.append((ATTR_NONCE, self.nonce.encode("utf-8")))
        message = collab.encode_stun_message(
            stun_type(method, CLASS_REQUEST), transaction_id,
            attributes=attrs,
            username=self.username if key is not None else None,
            integrity_key=key)
        self.sock.settimeout(self.timeout)
        self.sock.sendto(message, (self.host, self.port))
        deadline = time.time() + self.timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                raise TurnError("timeout", "no TURN response")
            self.sock.settimeout(remaining)
            try:
                data, _addr = self.sock.recvfrom(65536)
            except socket.timeout:
                raise TurnError("timeout", "no TURN response")
            try:
                decoded = collab.decode_stun_message(
                    data, integrity_key=key)
            except ValueError:
                continue
            if decoded["transaction_id"] != transaction_id:
                continue
            values = _attr_values(decoded)
            if ATTR_REALM in values:
                self.realm = values[ATTR_REALM][0].decode("utf-8",
                                                          "replace")
            if ATTR_NONCE in values:
                self.nonce = values[ATTR_NONCE][0].decode("utf-8",
                                                          "replace")
            if decoded["type"] == stun_type(method, CLASS_ERROR):
                code, reason = decoded["error_code"] or (0, "")
                raise TurnError("turn_error",
                                "TURN error %d %s" % (code, reason),
                                error_code=code, realm=self.realm,
                                nonce=self.nonce)
            if decoded["type"] != stun_type(method, CLASS_SUCCESS):
                continue
            return decoded, values

    def allocate(self, lifetime=600):
        """Allocate a relayed transport address; returns a relay
        Candidate (related address = the local socket address when
        known)."""
        attrs = [(ATTR_REQUESTED_TRANSPORT, struct.pack(">BBBB", 17, 0, 0, 0)),
                 (ATTR_LIFETIME, struct.pack(">I", lifetime))]
        try:
            decoded, values = self._request(METHOD_ALLOCATE, attrs,
                                            authenticated=False)
        except TurnError as exc:
            if exc.error_code != 401:
                raise
            if self.username is None or self.password is None:
                raise TurnError(
                    "auth_required",
                    "TURN server requires long-term credentials "
                    "(realm=%r); none configured" % self.realm,
                    error_code=401, realm=self.realm, nonce=self.nonce)
            decoded, values = self._request(METHOD_ALLOCATE, attrs,
                                            authenticated=True)
        relayed = values.get(ATTR_XOR_RELAYED_ADDRESS)
        if not relayed:
            raise TurnError("malformed",
                            "allocate success without relayed address")
        self.relayed_address = _decode_xor_address(
            relayed[0], decoded["transaction_id"])
        if ATTR_LIFETIME in values:
            self.lifetime = struct.unpack(
                ">I", values[ATTR_LIFETIME][0][:4])[0]
        related_ip = related_port = None
        try:
            local = self.sock.getsockname()
            related_ip, related_port = local[0], local[1]
        except (OSError, AttributeError, IndexError):
            pass
        return Candidate(self.relayed_address[0],
                         self.relayed_address[1], "relay",
                         related_ip=related_ip,
                         related_port=related_port)

    def _with_auth_retry(self, fn):
        """Retry once after a 401/438 (stale nonce) challenge,
        using the realm/nonce the error response carried."""
        try:
            return fn()
        except TurnError as exc:
            if exc.error_code in (401, 438) \
                    and self.username is not None \
                    and self.password is not None:
                return fn()
            raise

    def refresh(self, lifetime=600):
        _decoded, values = self._with_auth_retry(lambda: self._request(
            METHOD_REFRESH,
            [(ATTR_LIFETIME, struct.pack(">I", lifetime))]))
        if ATTR_LIFETIME in values:
            self.lifetime = struct.unpack(
                ">I", values[ATTR_LIFETIME][0][:4])[0]
        return self.lifetime

    def create_permission(self, peer_ip):
        # XOR-PEER-ADDRESS is XORed with the transaction id, which
        # is chosen inside _request; permissions are keyed by IP
        # only, but the wire value must still be encoded correctly,
        # so build the request here instead of via _request attrs.
        transaction_id = secrets.token_bytes(12)
        value = collab._stun_address_value(peer_ip, 0, transaction_id)
        return self._with_auth_retry(lambda: self._request_with_txid(
            METHOD_CREATE_PERMISSION, transaction_id,
            [(ATTR_XOR_PEER_ADDRESS,
              collab._stun_address_value(peer_ip, 0,
                                         transaction_id))]))

    def channel_bind(self, channel, peer_ip, peer_port):
        if not 0x4000 <= channel <= 0x7FFE:
            raise TurnError("bad_channel",
                            "channel must be 0x4000..0x7FFE")
        transaction_id = secrets.token_bytes(12)
        value = collab._stun_address_value(peer_ip, peer_port,
                                           transaction_id)
        return self._with_auth_retry(lambda: self._request_with_txid(
            METHOD_CHANNEL_BIND, transaction_id,
            [(ATTR_CHANNEL_NUMBER, struct.pack(">HH", channel, 0)),
             (ATTR_XOR_PEER_ADDRESS, value)]))

    def _request_with_txid(self, method, transaction_id, attributes):
        attrs = list(attributes)
        key = self._key()
        if key is not None:
            attrs.append((ATTR_REALM, self.realm.encode("utf-8")))
            if self.nonce:
                attrs.append((ATTR_NONCE, self.nonce.encode("utf-8")))
        message = collab.encode_stun_message(
            stun_type(method, CLASS_REQUEST), transaction_id,
            attributes=attrs,
            username=self.username if key is not None else None,
            integrity_key=key)
        self.sock.settimeout(self.timeout)
        self.sock.sendto(message, (self.host, self.port))
        deadline = time.time() + self.timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                raise TurnError("timeout", "no TURN response")
            self.sock.settimeout(remaining)
            try:
                data, _addr = self.sock.recvfrom(65536)
            except socket.timeout:
                raise TurnError("timeout", "no TURN response")
            try:
                decoded = collab.decode_stun_message(
                    data, integrity_key=key)
            except ValueError:
                continue
            if decoded["transaction_id"] != transaction_id:
                continue
            values = _attr_values(decoded)
            if ATTR_REALM in values:
                self.realm = values[ATTR_REALM][0].decode("utf-8",
                                                          "replace")
            if ATTR_NONCE in values:
                self.nonce = values[ATTR_NONCE][0].decode("utf-8",
                                                          "replace")
            if decoded["type"] == stun_type(method, CLASS_ERROR):
                code, reason = decoded["error_code"] or (0, "")
                raise TurnError("turn_error",
                                "TURN error %d %s" % (code, reason),
                                error_code=code, realm=self.realm,
                                nonce=self.nonce)
            if decoded["type"] == stun_type(method, CLASS_SUCCESS):
                return decoded

    def send_indication(self, peer_ip, peer_port, data):
        """Send indication: relay ``data`` to a permitted peer."""
        transaction_id = secrets.token_bytes(12)
        message = collab.encode_stun_message(
            stun_type(METHOD_SEND, CLASS_INDICATION), transaction_id,
            attributes=[
                (ATTR_XOR_PEER_ADDRESS,
                 collab._stun_address_value(peer_ip, peer_port,
                                            transaction_id)),
                (ATTR_DATA, data)],
            fingerprint=True)
        self.sock.sendto(message, (self.host, self.port))
        return message

    @staticmethod
    def channel_data(channel, data, pad=False):
        if not 0x4000 <= channel <= 0x7FFE:
            raise TurnError("bad_channel")
        frame = struct.pack(">HH", channel, len(data)) + data
        if pad:
            frame += b"\x00" * (-len(frame) % 4)
        return frame

    @staticmethod
    def parse_channel_data(frame):
        if len(frame) < 4:
            raise TurnError("malformed", "short ChannelData frame")
        channel, length = struct.unpack(">HH", frame[:4])
        if not 0x4000 <= channel <= 0x7FFF:
            raise TurnError("malformed", "not a ChannelData frame")
        if len(frame) < 4 + length:
            raise TurnError("malformed", "truncated ChannelData")
        return channel, frame[4:4 + length]

    @staticmethod
    def parse_data_indication(data):
        decoded = collab.decode_stun_message(data)
        if decoded["type"] != stun_type(METHOD_DATA, CLASS_INDICATION):
            raise TurnError("malformed", "not a Data indication")
        values = _attr_values(decoded)
        peer = None
        if ATTR_XOR_PEER_ADDRESS in values:
            peer = _decode_xor_address(values[ATTR_XOR_PEER_ADDRESS][0],
                                       decoded["transaction_id"])
        payload = values.get(ATTR_DATA, [b""])[0]
        return peer, payload


# ------------------------------------------------------------ ICE agent

def pair_priority(controlling_priority, controlled_priority,
                  local_is_controlling):
    """RFC 8445 section 6.1.2.3 candidate-pair priority."""
    # g = controlling agent's candidate priority, d = controlled's;
    # the caller passes them in that order regardless of local role.
    g, d = controlling_priority, controlled_priority
    return (1 << 32) * min(g, d) + 2 * max(g, d) + (1 if g > d else 0)


class CandidatePair:
    __slots__ = ("local", "remote", "priority", "state",
                 "nominated", "transaction_id", "mapped_address")

    def __init__(self, local, remote, priority):
        self.local, self.remote = local, remote
        self.priority = priority
        self.state = "waiting"      # waiting|in-progress|succeeded|failed
        self.nominated = False
        self.transaction_id = None
        self.mapped_address = None

    def __repr__(self):
        return "Pair(%r -> %r %s prio=%d)" % (
            self.local, self.remote, self.state, self.priority)


class IceAgent:
    """One ICE agent (one component, UDP).  See module docstring."""

    def __init__(self, role="controlling", ufrag=None, password=None,
                 tie_breaker=None, local_candidates=()):
        if role not in ("controlling", "controlled"):
            raise IceError("bad_role")
        self.role = role
        self.ufrag = ufrag or generate_ufrag()
        self.password = password or generate_password()
        self.tie_breaker = tie_breaker if tie_breaker is not None \
            else secrets.randbits(64)
        self.local_candidates = list(local_candidates)
        self.remote_ufrag = None
        self.remote_password = None
        self.remote_candidates = []
        self.pairs = []
        self.selected_pair = None
        self._outstanding = {}      # txid -> (pair, use_candidate, kind)
        self.last_consent_at = None
        self.consent_failures = 0
        self.role_switches = 0

    # -- signalling -----------------------------------------------------
    def local_description(self):
        lines = ["a=ice-ufrag:%s" % self.ufrag,
                 "a=ice-pwd:%s" % self.password]
        lines += ["a=" + c.to_sdp() for c in self.local_candidates]
        lines.append("a=end-of-candidates")
        return "\n".join(lines)

    def set_remote_description(self, text):
        ufrag = password = None
        candidates = []
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("a=ice-ufrag:"):
                ufrag = line[len("a=ice-ufrag:"):]
            elif line.startswith("a=ice-pwd:"):
                password = line[len("a=ice-pwd:"):]
            elif line.startswith("a=candidate:"):
                candidates.append(Candidate.from_sdp(line))
        if not ufrag or not password:
            raise IceError("bad_description",
                           "remote description lacks ufrag/password")
        self.remote_ufrag, self.remote_password = ufrag, password
        self.remote_candidates = candidates
        self._form_pairs()
        return candidates

    def add_remote_candidate(self, candidate):
        if candidate not in self.remote_candidates:
            self.remote_candidates.append(candidate)
            self._form_pairs()

    def _form_pairs(self):
        pairs = []
        for local in self.local_candidates:
            for remote in self.remote_candidates:
                if local.component != remote.component \
                        or local.transport != remote.transport:
                    continue
                if ipaddress.ip_address(local.ip).version != \
                        ipaddress.ip_address(remote.ip).version:
                    continue
                if self.role == "controlling":
                    priority = pair_priority(local.priority,
                                             remote.priority, True)
                else:
                    priority = pair_priority(remote.priority,
                                             local.priority, False)
                pairs.append(CandidatePair(local, remote, priority))
        pairs.sort(key=lambda p: -p.priority)
        # Prune redundant pairs (RFC 8445 6.1.2.4): same local
        # candidate and same remote foundation as a higher pair.
        pruned, seen = [], set()
        for pair in pairs:
            key = (pair.local.address, pair.remote.foundation)
            if key in seen:
                continue
            seen.add(key)
            # Preserve state of an identical existing pair.
            for old in self.pairs:
                if old.local == pair.local and old.remote == pair.remote:
                    pair.state, pair.nominated = old.state, old.nominated
                    if self.selected_pair is old:
                        self.selected_pair = pair
                    break
            pruned.append(pair)
        self.pairs = pruned[:100]       # RFC checklist cap
        return self.pairs

    @property
    def state(self):
        if self.selected_pair is not None:
            return "completed" if self.selected_pair.nominated \
                else "connected"
        if self.pairs and all(p.state == "failed" for p in self.pairs):
            return "failed"
        if any(p.state == "succeeded" for p in self.pairs):
            return "connected"
        if any(p.state == "in-progress" for p in self.pairs):
            return "checking"
        return "new"

    # -- connectivity checks ---------------------------------------------
    def make_check(self, pair, use_candidate=False, kind="check"):
        """Build a binding-request datagram for ``pair``.
        Returns (datagram, source_address, destination_address);
        the caller sends it from the socket bound to the source."""
        if self.remote_ufrag is None:
            raise IceError("no_remote", "remote description not set")
        if use_candidate and self.role != "controlling":
            raise IceError("bad_role",
                           "only the controlling agent nominates")
        transaction_id = secrets.token_bytes(12)
        attributes = [(ATTR_PRIORITY,
                       struct.pack(">I", pair.local.priority))]
        if self.role == "controlling":
            attributes.append((ATTR_ICE_CONTROLLING,
                               struct.pack(">Q", self.tie_breaker)))
        else:
            attributes.append((ATTR_ICE_CONTROLLED,
                               struct.pack(">Q", self.tie_breaker)))
        if use_candidate:
            attributes.append((ATTR_USE_CANDIDATE, b""))
        datagram = collab.encode_stun_message(
            collab.STUN_BINDING_REQUEST, transaction_id,
            attributes=attributes,
            username="%s:%s" % (self.remote_ufrag, self.ufrag),
            integrity_key=self.remote_password.encode("utf-8"))
        pair.state = "in-progress" if pair.state != "succeeded" \
            else pair.state
        pair.transaction_id = transaction_id
        self._outstanding[transaction_id] = (pair, use_candidate, kind)
        return datagram, pair.local.base_address, pair.remote.address

    def next_check(self):
        """Highest-priority pair still needing a check, or None."""
        for pair in self.pairs:
            if pair.state in ("waiting", "in-progress"):
                return pair
        return None

    def nominate(self, pair=None):
        """Regular nomination: USE-CANDIDATE check on a succeeded
        pair (controlling agent only).  Returns the datagram tuple."""
        if self.role != "controlling":
            raise IceError("bad_role",
                           "only the controlling agent nominates")
        if pair is None:
            succeeded = [p for p in self.pairs if p.state == "succeeded"]
            if not succeeded:
                raise IceError("no_pair", "no succeeded pair to nominate")
            pair = succeeded[0]
        return self.make_check(pair, use_candidate=True, kind="nominate")

    def mark_pair_failed(self, pair):
        pair.state = "failed"
        self._outstanding = {t: v for t, v in self._outstanding.items()
                             if v[0] is not pair}

    def handle_datagram(self, data, source_address, local_candidate):
        """Consume one datagram received on ``local_candidate``'s
        socket from ``source_address``.  Returns an action dict:
        {response: (datagram, destination)|None, pair, nominated,
        prflx_candidate, role_switched, error_code, kind}."""
        action = {"response": None, "pair": None, "nominated": False,
                  "prflx_candidate": None, "role_switched": False,
                  "error_code": None, "kind": None}
        # Integrity key depends on direction: requests are keyed
        # with our password, responses with the remote password.
        # Peek at the type first, then verify.
        if len(data) < 20:
            raise IceError("malformed", "short datagram")
        message_type = struct.unpack(">H", data[:2])[0]
        if message_type == collab.STUN_BINDING_REQUEST:
            return self._handle_request(data, source_address,
                                        local_candidate, action)
        if message_type in (collab.STUN_BINDING_SUCCESS,
                            collab.STUN_BINDING_ERROR):
            return self._handle_response(data, source_address, action)
        raise IceError("malformed",
                       "unexpected STUN type 0x%04x" % message_type)

    def _handle_request(self, data, source_address, local_candidate,
                        action):
        action["kind"] = "request"
        try:
            decoded = collab.decode_stun_message(
                data, integrity_key=self.password.encode("utf-8"))
        except ValueError as exc:
            raise IceError("integrity_failed", str(exc))
        expected_user = "%s:%s" % (self.ufrag, self.remote_ufrag)
        if self.remote_ufrag is None \
                or decoded["username"] != expected_user:
            raise IceError("bad_username",
                           "check username %r != %r"
                           % (decoded["username"], expected_user))
        values = _attr_values(decoded)
        # Role conflict (RFC 8445 7.3.1.1).
        peer_controlling = ATTR_ICE_CONTROLLING in values
        peer_controlled = ATTR_ICE_CONTROLLED in values
        if self.role == "controlling" and peer_controlling:
            peer_tie = struct.unpack(
                ">Q", values[ATTR_ICE_CONTROLLING][0][:8])[0]
            if self.tie_breaker >= peer_tie:
                action["error_code"] = 487
                action["response"] = (
                    self._error_response(decoded, 487, "Role Conflict"),
                    source_address)
                return action
            self.role = "controlled"
            self.role_switches += 1
            action["role_switched"] = True
            self._form_pairs()
        elif self.role == "controlled" and peer_controlled:
            peer_tie = struct.unpack(
                ">Q", values[ATTR_ICE_CONTROLLED][0][:8])[0]
            if self.tie_breaker >= peer_tie:
                self.role = "controlling"
                self.role_switches += 1
                action["role_switched"] = True
                self._form_pairs()
            else:
                action["error_code"] = 487
                action["response"] = (
                    self._error_response(decoded, 487, "Role Conflict"),
                    source_address)
                return action
        # Peer-reflexive learning: unknown source address.
        remote = None
        for candidate in self.remote_candidates:
            if candidate.address == tuple(source_address):
                remote = candidate
                break
        if remote is None:
            priority = struct.unpack(
                ">I", values[ATTR_PRIORITY][0][:4])[0] \
                if ATTR_PRIORITY in values else \
                candidate_priority("prflx")
            remote = Candidate(source_address[0], source_address[1],
                               "prflx", local_candidate.component,
                               priority=priority)
            self.remote_candidates.append(remote)
            action["prflx_candidate"] = remote
            self._form_pairs()
        pair = None
        for candidate_pair in self.pairs:
            if candidate_pair.local == local_candidate \
                    and candidate_pair.remote == remote:
                pair = candidate_pair
                break
        if pair is None:
            pair = CandidatePair(local_candidate, remote, 0)
            self.pairs.append(pair)
        # A valid check proves the pair works in this direction;
        # our own check (triggered check) proves the reverse.
        pair.state = "succeeded"
        action["pair"] = pair
        if ATTR_USE_CANDIDATE in values and self.role == "controlled":
            pair.nominated = True
            self.selected_pair = pair
            self.last_consent_at = time.time()
            action["nominated"] = True
        action["response"] = (
            self._success_response(decoded, source_address),
            source_address)
        return action

    def _success_response(self, request, source_address):
        transaction_id = request["transaction_id"]
        return collab.encode_stun_message(
            collab.STUN_BINDING_SUCCESS, transaction_id,
            attributes=[(collab.STUN_ATTR_XOR_MAPPED_ADDRESS,
                         collab._stun_address_value(
                             source_address[0], source_address[1],
                             transaction_id))],
            integrity_key=self.password.encode("utf-8"))

    def _error_response(self, request, code, reason):
        value = struct.pack(">HBB", 0, code // 100, code % 100) \
            + reason.encode("utf-8")
        return collab.encode_stun_message(
            collab.STUN_BINDING_ERROR, request["transaction_id"],
            attributes=[(collab.STUN_ATTR_ERROR_CODE, value)],
            integrity_key=self.password.encode("utf-8"))

    def _handle_response(self, data, source_address, action):
        action["kind"] = "response"
        key = self.remote_password.encode("utf-8") \
            if self.remote_password else None
        try:
            decoded = collab.decode_stun_message(data, integrity_key=key)
        except ValueError as exc:
            raise IceError("integrity_failed", str(exc))
        outstanding = self._outstanding.pop(
            decoded["transaction_id"], None)
        if outstanding is None:
            raise IceError("unknown_transaction",
                           "response to an unknown check")
        pair, use_candidate, kind = outstanding
        action["pair"] = pair
        if decoded["type"] == collab.STUN_BINDING_ERROR:
            code = decoded["error_code"][0] if decoded["error_code"] \
                else 0
            action["error_code"] = code
            if code == 487 and self.role == "controlling":
                # Peer won the tie-break: switch and recheck.
                self.role = "controlled"
                self.role_switches += 1
                action["role_switched"] = True
                pair.state = "waiting"
                self._form_pairs()
            else:
                pair.state = "failed"
            return action
        pair.state = "succeeded"
        pair.mapped_address = decoded["xor_mapped_address"] \
            or decoded["mapped_address"]
        if kind == "consent":
            self.last_consent_at = time.time()
            self.consent_failures = 0
        if use_candidate:
            pair.nominated = True
            self.selected_pair = pair
            self.last_consent_at = time.time()
            action["nominated"] = True
        return action

    # -- consent freshness (RFC 8445 section 11) -------------------------
    def make_consent_check(self):
        if self.selected_pair is None:
            raise IceError("no_pair", "no selected pair for consent")
        return self.make_check(self.selected_pair, kind="consent")

    def consent_expired(self, now=None, timeout=30.0):
        if self.selected_pair is None or self.last_consent_at is None:
            return True
        now = time.time() if now is None else now
        return now - self.last_consent_at > timeout

    def note_consent_failure(self):
        self.consent_failures += 1
        return self.consent_failures
