"""Residual slice H: collab auth / TLS / CRDT / STUN.

Real computation only: HMAC tokens, a pure-Python EC P-256
self-signed certificate handshaken through stdlib ssl, CRDT
convergence under shuffled+duplicated delivery, and RFC 5389
STUN encode/decode checked against hand-built wire bytes.
No external network: STUN runs against a local UDP fake.
"""
import binascii
import hashlib
import hmac as hmac_mod
import json
import os
import random
import socket
import ssl
import struct
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))

from residual import collab  # noqa: E402

SECRET = b"slice-h-test-secret-0123456789"


def wait_until(predicate, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


class TokenTest(unittest.TestCase):
    def test_issue_verify_roundtrip(self):
        token = collab.issue_room_token(SECRET, "room1", "alice",
                                        ttl_seconds=600, scope="view",
                                        now=1000)
        payload = collab.verify_room_token(SECRET, token, room="room1",
                                           client="alice", now=1200)
        self.assertEqual(payload["scope"], "view")
        self.assertEqual(payload["exp"], 1600)

    def test_tamper_wrong_secret_room_client_expiry(self):
        token = collab.issue_room_token(SECRET, "room1", "alice",
                                        ttl_seconds=60, now=1000)
        head, body, sig = token.split(".")
        forged = head + "." + body + "." + ("A" * len(sig))
        for bad, code in [
                (forged, "bad_signature"),
                ("not-a-token", "malformed"),
                (None, "malformed")]:
            with self.assertRaises(collab.AuthError) as cm:
                collab.verify_room_token(SECRET, bad, now=1000)
            self.assertEqual(cm.exception.code, code)
        with self.assertRaises(collab.AuthError) as cm:
            collab.verify_room_token(b"x" * 32, token, now=1000)
        self.assertEqual(cm.exception.code, "bad_signature")
        with self.assertRaises(collab.AuthError) as cm:
            collab.verify_room_token(SECRET, token, room="other",
                                     now=1000)
        self.assertEqual(cm.exception.code, "room_mismatch")
        with self.assertRaises(collab.AuthError) as cm:
            collab.verify_room_token(SECRET, token, client="bob",
                                     now=1000)
        self.assertEqual(cm.exception.code, "client_mismatch")
        with self.assertRaises(collab.AuthError) as cm:
            collab.verify_room_token(SECRET, token, now=1000 + 60 + 31)
        self.assertEqual(cm.exception.code, "expired")

    def test_room_secret_isolation_and_short_secret(self):
        master = b"master-secret-0123456789abcdef"
        room_a = collab.derive_room_secret(master, "a")
        room_b = collab.derive_room_secret(master, "b")
        self.assertNotEqual(room_a, room_b)
        token = collab.issue_room_token(room_a, "a", "alice", now=1000)
        collab.verify_room_token(room_a, token, room="a", now=1000)
        with self.assertRaises(collab.AuthError):
            collab.verify_room_token(room_b, token, room="a", now=1000)
        with self.assertRaises(ValueError):
            collab.issue_room_token(b"short", "a", "alice")


class RelayAuthTest(unittest.TestCase):
    def setUp(self):
        self.server = collab.RelayServer(master_secret=SECRET).start()
        self.clients = []

    def tearDown(self):
        for client in self.clients:
            client.close()
        self.server.stop()

    def client(self, room, cid, **kw):
        client = collab.RelayClient("127.0.0.1", self.server.port,
                                    room, cid, **kw)
        self.clients.append(client)
        return client

    def test_token_join_and_op_flow(self):
        received = []
        a = self.client("room1", "a", master_secret=SECRET)
        b = self.client("room1", "b", master_secret=SECRET,
                        on_crdt_op=received.append)
        self.assertTrue(a.wait_joined())
        self.assertTrue(b.wait_joined())
        self.assertEqual(a.scope, "edit")
        a.crdt_add_layer(1, {"label": "one"})
        self.assertTrue(wait_until(lambda: len(received) == 1))
        self.assertEqual(b.crdt.materialize()["layers"][0]["label"],
                         "one")

    def test_no_token_and_wrong_room_token_rejected(self):
        anon = self.client("room1", "mallory")
        self.assertFalse(anon.wait_joined(2))
        self.assertEqual(anon.last_error["code"], "auth_failed")
        # Token minted for room2 presented in room1.
        token = collab.issue_room_token(
            collab.derive_room_secret(SECRET, "room2"), "room2", "eve")
        eve = self.client("room1", "eve", token=token)
        self.assertFalse(eve.wait_joined(2))
        self.assertEqual(eve.last_error["code"], "auth_failed")
        self.assertGreaterEqual(self.server.stats["auth_rejected"], 2)

    def test_view_scope_cannot_publish(self):
        received = []
        editor = self.client("room1", "ed", master_secret=SECRET,
                             on_crdt_op=received.append)
        viewer = self.client("room1", "vi", master_secret=SECRET,
                             scope="view")
        self.assertTrue(editor.wait_joined() and viewer.wait_joined())
        self.assertEqual(viewer.scope, "view")
        viewer.crdt_add_layer(9, {"label": "sneaky"})
        self.assertTrue(wait_until(
            lambda: viewer.last_error is not None))
        self.assertEqual(viewer.last_error["code"], "view_only")
        time.sleep(0.2)
        self.assertEqual(received, [])

    def test_op_client_spoof_rejected(self):
        received = []
        b = self.client("room1", "b", master_secret=SECRET,
                        on_op=received.append)
        self.assertTrue(b.wait_joined())
        token = collab.issue_room_token(
            collab.derive_room_secret(SECRET, "room1"), "room1", "a")
        raw = socket.create_connection(("127.0.0.1", self.server.port),
                                       timeout=5)
        try:
            raw.sendall((json.dumps(
                {"type": "join", "room": "room1", "client": "a",
                 "token": token}) + "\n").encode())
            self.assertIn(b"joined", raw.recv(4096))
            forged = {"client": "b", "seq": 1, "lamport": 1,
                      "path": ["attrs", "title"], "value": "forged"}
            raw.sendall((json.dumps({"type": "op", "op": forged})
                         + "\n").encode())
            self.assertIn(b"op_client_mismatch", raw.recv(4096))
        finally:
            raw.close()
        time.sleep(0.2)
        self.assertEqual(received, [])


class TlsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cert_path, self.key_path, self.cert = \
            collab.write_tls_files(self.tmp.name)
        self.server = None
        self.clients = []

    def tearDown(self):
        for client in self.clients:
            client.close()
        if self.server:
            self.server.stop()
        self.tmp.cleanup()

    def test_cert_is_real_x509_and_key_is_private(self):
        der = ssl.PEM_cert_to_DER_cert(self.cert["cert_pem"])
        self.assertEqual(collab.cert_fingerprint(der),
                         self.cert["fingerprint"])
        self.assertEqual(os.stat(self.key_path).st_mode & 0o777, 0o600)
        # OpenSSL accepts the pair and the cert as its own trust anchor.
        ctx = collab.make_server_tls_context(self.cert_path,
                                             self.key_path)
        self.assertIsNotNone(ctx)
        client_ctx = collab.make_client_tls_context(
            cafile=self.cert_path)
        self.assertEqual(client_ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(client_ctx.check_hostname)

    def test_tls_auth_relay_pinning_and_ca(self):
        self.server = collab.RelayServer(
            secret=SECRET,
            tls_context=collab.make_server_tls_context(
                self.cert_path, self.key_path)).start()
        received = []
        pinned = collab.RelayClient(
            "127.0.0.1", self.server.port, "room1", "a",
            secret=SECRET, cert_fingerprint=self.cert["fingerprint"])
        ca_client = collab.RelayClient(
            "127.0.0.1", self.server.port, "room1", "b",
            secret=SECRET,
            tls_context=collab.make_client_tls_context(
                cafile=self.cert_path),
            server_hostname="localhost", on_crdt_op=received.append)
        self.clients += [pinned, ca_client]
        self.assertTrue(pinned.wait_joined())
        self.assertTrue(ca_client.wait_joined())
        self.assertIn(ca_client._sock.version(), ("TLSv1.2", "TLSv1.3"))
        pinned.crdt_add_layer(1, {"label": "tls"})
        self.assertTrue(wait_until(lambda: len(received) == 1))
        self.assertEqual(ca_client.crdt.materialize()["layers"][0]
                         ["label"], "tls")

    def test_wrong_pin_and_plaintext_rejected(self):
        self.server = collab.RelayServer(
            secret=SECRET,
            tls_context=collab.make_server_tls_context(
                self.cert_path, self.key_path)).start()
        with self.assertRaises(ssl.SSLError):
            collab.RelayClient("127.0.0.1", self.server.port, "room1",
                               "x", secret=SECRET,
                               cert_fingerprint="00" * 32)
        plain = collab.RelayClient("127.0.0.1", self.server.port,
                                   "room1", "plain", secret=SECRET)
        self.clients.append(plain)
        self.assertFalse(plain.wait_joined(2))
        self.assertTrue(wait_until(
            lambda: self.server.stats["tls_handshake_failed"] >= 1))

    def test_mutual_tls(self):
        self.server = collab.RelayServer(
            secret=SECRET,
            tls_context=collab.make_server_tls_context(
                self.cert_path, self.key_path, cafile=self.cert_path,
                require_client_cert=True)).start()
        with_cert = collab.RelayClient(
            "127.0.0.1", self.server.port, "room1", "a", secret=SECRET,
            tls_context=collab.make_client_tls_context(
                cafile=self.cert_path, certfile=self.cert_path,
                keyfile=self.key_path),
            server_hostname="localhost")
        self.clients.append(with_cert)
        self.assertTrue(with_cert.wait_joined())
        without = collab.RelayClient(
            "127.0.0.1", self.server.port, "room1", "b", secret=SECRET,
            tls_context=collab.make_client_tls_context(
                cafile=self.cert_path),
            server_hostname="localhost")
        self.clients.append(without)
        self.assertFalse(without.wait_joined(2))


class CrdtTest(unittest.TestCase):
    def test_causal_buffering_and_duplicates(self):
        a, b = collab.SceneCRDT("a"), collab.SceneCRDT("b")
        op1 = a.add_layer(1, {"label": "one"})
        op2 = a.set_prop(1, "opacity", 0.5)
        self.assertEqual(b.apply(op2), "buffered")
        self.assertEqual(b.materialize()["layers"], [])
        self.assertEqual(b.apply(op1), "applied")   # drains op2
        self.assertEqual(b.pending, [])
        self.assertEqual(b.materialize()["layers"][0]["opacity"], 0.5)
        self.assertEqual(b.apply(op1), "duplicate")
        self.assertEqual(b.apply(op2), "duplicate")

    def test_concurrent_remove_vs_edit_and_readd(self):
        a, b = collab.SceneCRDT("a"), collab.SceneCRDT("b")
        base = a.add_layer(1, {"label": "one", "opacity": 1.0})
        b.apply(base)
        remove = a.remove_layer(1)
        edit = b.set_prop(1, "opacity", 0.25)       # concurrent
        a.apply(edit)
        b.apply(remove)
        for replica in (a, b):
            self.assertEqual(replica.materialize()["layers"], [])
        readd = b.add_layer(1)                       # add-wins revival
        a.apply(readd)
        for replica in (a, b):
            layers = replica.materialize()["layers"]
            self.assertEqual(len(layers), 1)
            # The concurrent edit survived in the register.
            self.assertEqual(layers[0]["opacity"], 0.25)

    def test_concurrent_inserts_and_moves_converge(self):
        a, b = collab.SceneCRDT("a"), collab.SceneCRDT("b")
        ops = [a.add_layer(1, {"label": "base"})]
        b.apply(ops[0])
        ops.append(a.add_layer(2, {"label": "a2"}, after=1))
        ops.append(b.add_layer(3, {"label": "b3"}, after=1))
        ops.append(a.move_layer(1, after=2))
        ops.append(b.move_layer(1, after=collab.HEAD))
        for replica in (a, b):
            replica.apply_many(ops)
        order_a = [l["id"] for l in a.materialize()["layers"]]
        order_b = [l["id"] for l in b.materialize()["layers"]]
        self.assertEqual(order_a, order_b)
        self.assertEqual(sorted(order_a), [1, 2, 3])  # each exactly once

    def test_random_convergence_shuffled_duplicated(self):
        rng = random.Random(20261229)
        replicas = [collab.SceneCRDT(c) for c in "abc"]
        base_ops = [replicas[0].add_layer(1, {"label": "base",
                                              "opacity": 1.0}),
                    replicas[0].add_layer(2, {"label": "two"})]
        for replica in replicas[1:]:
            replica.apply_many(base_ops)
        all_ops = list(base_ops)
        for i, replica in enumerate(replicas):
            for j in range(12):
                kind = rng.randrange(5)
                if kind == 0:
                    op = replica.add_layer(
                        100 + i * 100 + j, {"label": "L%d-%d" % (i, j),
                                            "opacity": rng.random()})
                elif kind == 1:
                    op = replica.set_prop(1, "opacity", rng.random())
                elif kind == 2:
                    op = replica.set_attr("title",
                                          "%s-%d" % (replica.client_id, j))
                elif kind == 3:
                    op = replica.move_layer(
                        2, after=rng.choice([1, collab.HEAD, None]))
                else:
                    op = replica.set_prop(
                        2, ["transform", "x"], rng.randrange(1920))
                all_ops.append(op)
        all_ops.append(replicas[0].remove_layer(2))
        all_ops.append(replicas[1].set_prop(2, "opacity", 0.1))
        expected = None
        for trial in range(6):
            fresh = collab.SceneCRDT("fresh%d" % trial)
            delivery = all_ops * 2                  # duplicates
            rng.shuffle(delivery)
            fresh.apply_many(delivery)
            self.assertEqual(fresh.pending, [])
            scene = fresh.materialize()
            if expected is None:
                expected = scene
            self.assertEqual(scene, expected)
        for replica in replicas:                    # originators too
            delivery = list(all_ops)
            rng.shuffle(delivery)
            replica.apply_many(delivery)
            self.assertEqual(replica.materialize(), expected)

    def test_snapshot_merge_join_and_ops_since(self):
        a, b = collab.SceneCRDT("a"), collab.SceneCRDT("b")
        a.add_layer(1, {"label": "one"})
        a.set_attr("title", "from-a")
        b.add_layer(2, {"label": "two"})
        b.set_prop(2, "opacity", 0.5)
        snap_a, snap_b = a.snapshot(), b.snapshot()
        json.dumps(snap_a)                          # JSON-able
        left = collab.SceneCRDT.from_snapshot("x", snap_a)
        changed = left.merge_snapshot(snap_b)
        right = collab.SceneCRDT.from_snapshot("y", snap_b)
        right.merge_snapshot(snap_a)
        self.assertGreater(changed, 0)
        self.assertEqual(left.materialize(), right.materialize())
        self.assertEqual(left.merge_snapshot(snap_b), 0)  # idempotent
        # Both layers were concurrent root inserts: RGA sibling order
        # is deterministic (stamp descending), same on both merges.
        self.assertEqual([l["id"] for l in
                          left.materialize()["layers"]], [2, 1])
        self.assertEqual([l["id"] for l in
                          right.materialize()["layers"]], [2, 1])
        # Anti-entropy: b catches up from a's history alone.
        missing = a.ops_since(b.vector)
        self.assertEqual(len(missing), 2)
        b.apply_many(missing)
        self.assertEqual(b.vector.get("a"), 2)
        # Pruned history can no longer serve a stale peer.
        self.assertTrue(a.can_serve({}))
        a.prune_history(a.vector)
        self.assertFalse(a.can_serve({}))

    def test_delete_prop_lww(self):
        a, b = collab.SceneCRDT("a"), collab.SceneCRDT("b")
        base = a.add_layer(1, {"label": "one", "opacity": 1.0})
        b.apply(base)
        delete = a.delete_prop(1, "opacity")
        set_op = b.set_prop(1, "opacity", 0.7)      # same lamport
        a.apply(set_op)
        b.apply(delete)
        # (lamport, client) tie-break: "b" wins on both replicas.
        for replica in (a, b):
            self.assertEqual(
                replica.materialize()["layers"][0]["opacity"], 0.7)


class RelayLimitTest(unittest.TestCase):
    def test_auth_failure_rate_limit(self):
        server = collab.RelayServer(secret=SECRET,
                                    auth_failure_limit=3).start()
        clients = []
        try:
            for i in range(3):
                bad = collab.RelayClient("127.0.0.1", server.port,
                                         "room1", "bad%d" % i)
                clients.append(bad)
                self.assertFalse(bad.wait_joined(2))
                self.assertEqual(bad.last_error["code"], "auth_failed")
            # Even a valid token is refused inside the window.
            good = collab.RelayClient("127.0.0.1", server.port, "room1",
                                      "good", secret=SECRET)
            clients.append(good)
            self.assertFalse(good.wait_joined(2))
            self.assertEqual(good.last_error["code"], "rate_limited")
        finally:
            for client in clients:
                client.close()
            server.stop()


class RelaySyncTest(unittest.TestCase):
    def test_late_joiner_syncs_crdt_ops(self):
        server = collab.RelayServer(secret=SECRET).start()
        clients = []
        try:
            a = collab.RelayClient("127.0.0.1", server.port, "room1",
                                   "a", secret=SECRET)
            clients.append(a)
            self.assertTrue(a.wait_joined())
            a.crdt_add_layer(1, {"label": "one"})
            a.crdt_add_layer(2, {"label": "two"})
            a.crdt_set_prop(1, "opacity", 0.5)
            b = collab.RelayClient("127.0.0.1", server.port, "room1",
                                   "b", secret=SECRET)
            clients.append(b)
            self.assertTrue(b.wait_joined())
            self.assertEqual(b.crdt.materialize()["layers"], [])
            b.request_sync()
            self.assertTrue(wait_until(
                lambda: b.crdt.materialize() == a.crdt.materialize()))
        finally:
            for client in clients:
                client.close()
            server.stop()

    def test_late_joiner_snapshot_fallback_after_prune(self):
        server = collab.RelayServer(secret=SECRET).start()
        clients = []
        try:
            a = collab.RelayClient("127.0.0.1", server.port, "room1",
                                   "a", secret=SECRET)
            clients.append(a)
            self.assertTrue(a.wait_joined())
            a.crdt_add_layer(1, {"label": "one"})
            a.crdt_set_attr("title", "pruned-history")
            # History gone: ops_since can no longer serve a stale
            # peer, so sync must fall back to a state snapshot.
            a.crdt.prune_history(a.crdt.vector)
            self.assertFalse(a.crdt.can_serve({}))
            b = collab.RelayClient("127.0.0.1", server.port, "room1",
                                   "b", secret=SECRET)
            clients.append(b)
            self.assertTrue(b.wait_joined())
            b.request_sync()
            self.assertTrue(wait_until(
                lambda: b.crdt.materialize() == a.crdt.materialize()))
            self.assertIsNotNone(b.last_snapshot)
        finally:
            for client in clients:
                client.close()
            server.stop()


class StunTest(unittest.TestCase):
    def test_encode_decode_integrity_fingerprint(self):
        key = b"stun-key-0123456789"
        msg = collab.encode_stun_message(
            collab.STUN_BINDING_REQUEST, b"\x01" * 12,
            username="alice", software="aurea", integrity_key=key)
        out = collab.decode_stun_message(msg, integrity_key=key)
        self.assertEqual(out["username"], "alice")
        self.assertEqual(out["software"], "aurea")
        self.assertTrue(out["integrity_verified"])
        self.assertTrue(out["fingerprint_verified"])
        tampered = bytearray(msg)
        tampered[24] ^= 0xFF                        # inside USERNAME
        with self.assertRaises(ValueError):
            collab.decode_stun_message(bytes(tampered),
                                       integrity_key=key)
        with self.assertRaises(ValueError):
            collab.decode_stun_message(msg, integrity_key=b"wrong-key")
        with self.assertRaises(ValueError):
            collab.decode_stun_message(b"\x00" * 20)  # bad cookie

    def test_xor_mapped_handbuilt_wire_bytes(self):
        # Hand-built RFC 5389 success response, independent of the
        # encoder: reflexive 203.0.113.7:54321, txid 0x02*12.
        txid = b"\x02" * 12
        xport = 54321 ^ 0x2112
        xaddr = bytes(b ^ m for b, m in zip(
            socket.inet_aton("203.0.113.7"),
            struct.pack(">I", collab.STUN_MAGIC_COOKIE)))
        attr = struct.pack(">HHBBH", 0x0020, 8, 0, 0x01, xport) + xaddr
        msg = struct.pack(">HHI", 0x0101, len(attr),
                          collab.STUN_MAGIC_COOKIE) + txid + attr
        out = collab.decode_stun_message(msg)
        self.assertEqual(out["xor_mapped_address"],
                         ("203.0.113.7", 54321))
        # IPv6 XOR uses cookie+txid as the mask.
        ip6 = "2001:db8::1"
        raw = socket.inet_pton(socket.AF_INET6, ip6)
        mask = struct.pack(">I", collab.STUN_MAGIC_COOKIE) + txid
        xaddr6 = bytes(b ^ m for b, m in zip(raw, mask))
        attr6 = struct.pack(">HHBBH", 0x0020, 20, 0, 0x02,
                            3478 ^ 0x2112) + xaddr6
        msg6 = struct.pack(">HHI", 0x0101, len(attr6),
                           collab.STUN_MAGIC_COOKIE) + txid + attr6
        out6 = collab.decode_stun_message(msg6)
        self.assertEqual(out6["xor_mapped_address"], (ip6, 3478))

    def test_binding_request_logic_with_fake_socket(self):
        # UDP sendto is EPERM in this sandbox (measured), so drive
        # the request/response logic through an injected socket
        # that hand-builds the wire response; the real-UDP variant
        # below runs wherever the OS permits it.
        class FakeUdp:
            def __init__(self):
                self.sent = None
                self.queue = []

            def settimeout(self, _t):
                pass

            def sendto(self, data, addr):
                self.sent = (data, addr)
                request = collab.decode_stun_message(data)
                assert request["type"] == collab.STUN_BINDING_REQUEST
                txid = request["transaction_id"]
                # A stray response with the wrong txid comes first
                # and must be ignored.
                self.queue.append(self._response(b"\x09" * 12,
                                                 "198.51.100.9", 1111))
                self.queue.append(self._response(txid, "203.0.113.7",
                                                 54321))
                return len(data)

            @staticmethod
            def _response(txid, ip, port):
                xport = port ^ 0x2112
                xaddr = bytes(b ^ m for b, m in zip(
                    socket.inet_aton(ip),
                    struct.pack(">I", collab.STUN_MAGIC_COOKIE)))
                attr = struct.pack(">HHBBH", 0x0020, 8, 0, 0x01,
                                   xport) + xaddr
                header = struct.pack(">HHI", 0x0101, len(attr) + 8,
                                     collab.STUN_MAGIC_COOKIE) + txid
                crc = binascii.crc32(header + attr) ^ 0x5354554E
                return header + attr + struct.pack(
                    ">HHI", 0x8028, 4, crc & 0xFFFFFFFF)

            def recvfrom(self, _n):
                return self.queue.pop(0), ("127.0.0.1", 3478)

            def close(self):
                pass

        fake = FakeUdp()
        result = collab.stun_binding_request("127.0.0.1", 3478,
                                             timeout=3.0, sock=fake)
        self.assertEqual(result["mapped_address"],
                         ("203.0.113.7", 54321))
        self.assertEqual(fake.sent[1], ("127.0.0.1", 3478))

    def test_binding_request_real_udp_loopback(self):
        server_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        server_sock.bind(("127.0.0.1", 0))
        port = server_sock.getsockname()[1]

        def fake_stun():
            try:
                data, addr = server_sock.recvfrom(2048)
            except OSError:
                return
            request = collab.decode_stun_message(data)
            txid = request["transaction_id"]
            xport = addr[1] ^ 0x2112
            xaddr = bytes(b ^ m for b, m in zip(
                socket.inet_aton(addr[0]),
                struct.pack(">I", collab.STUN_MAGIC_COOKIE)))
            attr = struct.pack(">HHBBH", 0x0020, 8, 0, 0x01,
                               xport) + xaddr
            header = struct.pack(">HHI", 0x0101, len(attr) + 8,
                                 collab.STUN_MAGIC_COOKIE) + txid
            crc = binascii.crc32(header + attr) ^ 0x5354554E
            server_sock.sendto(header + attr + struct.pack(
                ">HHI", 0x8028, 4, crc & 0xFFFFFFFF), addr)

        threading.Thread(target=fake_stun, daemon=True).start()
        try:
            result = collab.stun_binding_request("127.0.0.1", port,
                                                 timeout=3.0)
        except PermissionError:
            self.skipTest("UDP sendto not permitted in this sandbox")
        finally:
            server_sock.close()
        ip, mapped_port = result["mapped_address"]
        self.assertEqual(ip, "127.0.0.1")
        self.assertGreater(mapped_port, 0)

    def test_binding_request_timeout(self):
        class SilentUdp:
            def settimeout(self, _t):
                pass

            def sendto(self, data, addr):
                return len(data)

            def recvfrom(self, _n):
                raise socket.timeout()

            def close(self):
                pass

        with self.assertRaises(TimeoutError):
            collab.stun_binding_request("127.0.0.1", 3478, timeout=0.3,
                                        sock=SilentUdp())

    def test_error_code_decode(self):
        value = struct.pack(">HBB", 0, 4, 1) + b"Unauthorized"
        msg = collab.encode_stun_message(
            collab.STUN_BINDING_ERROR, b"\x03" * 12,
            attributes=[(collab.STUN_ATTR_ERROR_CODE, value)])
        out = collab.decode_stun_message(msg)
        self.assertEqual(out["error_code"], (401, "Unauthorized"))
        # Integrity key derivation sanity: HMAC-SHA1 is really used.
        key = b"k" * 16
        signed = collab.encode_stun_message(
            collab.STUN_BINDING_REQUEST, b"\x04" * 12,
            integrity_key=key, fingerprint=False)
        digest = hmac_mod.new(
            key, signed[:2] + struct.pack(">H", 24) + signed[4:20],
            hashlib.sha1).digest()
        self.assertIn(digest, signed)


if __name__ == "__main__":
    unittest.main()
