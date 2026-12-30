"""Residual slice K: CRDT tombstone GC, E2E encryption, ICE/TURN.

GC is checked for refusal without causal stability, exact order
preservation, gc-op convergence under shuffled delivery, and
non-resurrection from stale snapshots.  E2E primitives are
checked against RFC 7748/8032/8439/5869 vectors and through the
real relay with a wire observer.  ICE/TURN run against in-memory
datagram exchange and a fake TURN server (real UDP sendto is
EPERM in this sandbox, measured in slice H; the real-UDP test
skips there and runs where the OS permits).
"""
import copy
import hashlib
import json
import os
import random
import socket
import struct
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))

from residual import collab, e2e, ice  # noqa: E402

SECRET = b"slice-k-test-secret-0123456789"


def wait_until(predicate, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


# ------------------------------------------------------------ GC

class TombstoneGcTest(unittest.TestCase):
    def pair(self):
        a = collab.SceneCRDT("a", members=["a", "b"])
        b = collab.SceneCRDT("b", members=["a", "b"])
        return a, b

    def test_refused_without_ack_and_with_unreceived_acked_ops(self):
        a, b = self.pair()
        ops = [a.add_layer(1, {"label": "one"}), a.remove_layer(1)]
        b.apply_many(ops)
        report = a.gc_tombstones()               # b never acked
        self.assertFalse(report["collected"])
        self.assertIn("missing_ack:b", report["problems"])
        self.assertIn("1", a.layers)             # nothing collected
        # b acks ops a has not received: also unsafe.
        a.note_ack("b", {"a": 2, "b": 7})
        report = a.gc_tombstones()
        self.assertFalse(report["collected"])
        self.assertTrue(any(p.startswith("unreceived_acked_ops")
                            for p in report["problems"]))
        self.assertIn("1", a.layers)
        # A silent new member blocks; removing it (operator
        # assertion) unblocks.
        a2, b2 = self.pair()
        ops = [a2.add_layer(1, {}), a2.remove_layer(1)]
        b2.apply_many(ops)
        a2.note_ack("b", b2.vector)
        a2.add_member("c")
        self.assertFalse(a2.gc_tombstones()["collected"])
        a2.remove_member("c")
        self.assertTrue(a2.gc_tombstones()["collected"])

    def test_collects_dead_layer_props_and_deleted_register(self):
        a, b = self.pair()
        ops = [a.add_layer(1, {"label": "one", "opacity": 1.0}),
               a.add_layer(2, {"label": "two"}),
               a.set_attr("title", "keep"),
               a.set_attr("subtitle", "drop"),
               a.delete_prop(2, "label")]
        # delete an attr register too
        ops.append(a._new_op("delete", path=["attrs", "subtitle"]))
        ops.append(a.remove_layer(1))
        b.apply_many(ops)
        a.note_ack("b", b.vector)
        report = a.gc_tombstones()
        self.assertTrue(report["collected"], report)
        self.assertEqual(report["layers"], 1)
        self.assertGreaterEqual(report["registers"], 3)
        self.assertEqual(a.materialize(),
                         {"attrs": {"title": "keep"},
                          "layers": [{"id": 2}]})
        self.assertNotIn("1", a.layers)
        # Layer 2's node anchors on layer 1's node: structural
        # tombstone retained, order unchanged.
        self.assertEqual(report["skipped_structural"], 1)
        self.assertIn("a:1", a.nodes)
        self.assertTrue(a.nodes["a:1"]["tombstone"])

    def test_leaf_chain_collected_after_move(self):
        a, b = self.pair()
        ops = [a.add_layer(1, {"label": "one"}),
               a.add_layer(2, {"label": "two"}),
               a.move_layer(2, after=collab.HEAD),
               a.remove_layer(1)]
        b.apply_many(ops)
        a.note_ack("b", b.vector)
        report = a.gc_tombstones()
        # a:2 superseded leaf and a:1 dead leaf both go in one GC.
        self.assertEqual(report["nodes"], 2, report)
        self.assertEqual(list(a.nodes), ["a:3"])
        self.assertEqual([l["id"] for l in a.materialize()["layers"]],
                         [2])

    def test_gc_op_converges_and_readd_is_fresh_incarnation(self):
        a, b = self.pair()
        ops = [a.add_layer(1, {"label": "one", "opacity": 0.5}),
               a.add_layer(2, {"label": "two"})]
        b.apply_many(ops)
        ops.append(b.set_prop(1, "opacity", 0.25))
        a.apply(ops[-1])
        ops.append(a.remove_layer(1))
        b.apply(ops[-1])
        a.note_ack("b", b.vector)
        gc_op = a.create_gc_op()
        self.assertIsNotNone(gc_op)
        ops.append(gc_op)
        self.assertEqual(b.apply(gc_op), "applied")
        readd = b.add_layer(1, {"label": "new"})
        ops.append(readd)
        a.apply(readd)
        for replica in (a, b):
            layers = replica.materialize()["layers"]
            self.assertEqual([l["id"] for l in layers], [2, 1])
            # Pre-GC opacity does not resurrect on either replica.
            self.assertEqual(layers[1], {"id": 1, "label": "new"})
        self.assertEqual(a.materialize(), b.materialize())
        # Shuffled + duplicated delivery of the whole history,
        # gc op included, converges to the same scene.
        rng = random.Random(7)
        for trial in range(4):
            fresh = collab.SceneCRDT("fresh%d" % trial)
            delivery = ops * 2
            rng.shuffle(delivery)
            fresh.apply_many(delivery)
            self.assertEqual(fresh.pending, [])
            self.assertEqual(fresh.materialize(), a.materialize())

    def test_stale_snapshot_does_not_resurrect(self):
        a, b = self.pair()
        ops = [a.add_layer(1, {"label": "one"}),
               a.set_attr("title", "x")]
        b.apply_many(ops)
        stale = b.snapshot()                     # layer 1 alive here
        remove = a.remove_layer(1)
        b.apply(remove)
        a.note_ack("b", b.vector)
        gc_op = a.create_gc_op()
        b.apply(gc_op)
        # Stale snapshot into a collected replica: filtered.
        a.merge_snapshot(copy.deepcopy(stale))
        self.assertEqual(a.materialize()["layers"], [])
        self.assertNotIn("1", a.layers)
        # Stale replica reconciled by a frontier snapshot.
        c = collab.SceneCRDT.from_snapshot("c", copy.deepcopy(stale))
        self.assertEqual(len(c.materialize()["layers"]), 1)
        own = c.add_layer(9, {"label": "mine"})  # concurrent, kept
        c.merge_snapshot(a.snapshot())
        self.assertEqual([l["id"] for l in c.materialize()["layers"]],
                         [9])
        self.assertEqual(c.gc_frontier, a.gc_frontier)

    def test_pending_pred_and_legacy_entries_are_kept(self):
        a, b = self.pair()
        ops = [a.add_layer(1, {"label": "one"}), a.remove_layer(1)]
        b.apply_many(ops)
        # A buffered op anchoring on the dead layer's node.
        pending = {"kind": "add_layer", "client": "c", "seq": 5,
                   "lamport": 9, "deps": {}, "layer": 9,
                   "props": {}, "node": "c:5", "pred": "a:1"}
        self.assertEqual(a.apply(pending), "buffered")
        a.note_ack("b", b.vector)
        report = a.gc_tombstones()
        self.assertEqual(report["layers"], 1)
        self.assertIn("a:1", a.nodes)            # pending pred kept
        # Legacy snapshot (no removes/seq/tombstoned_by): the
        # tombstone is reported legacy and retained.
        legacy = b.snapshot()
        for rec in legacy["layers"].values():
            rec.pop("removes", None)
        legacy["registers"] = {k: v[:4] for k, v in
                               legacy["registers"].items()}
        for node in legacy["nodes"].values():
            node["tombstoned_by"] = None
        fresh = collab.SceneCRDT.from_snapshot("a", legacy)
        fresh.members = {"a", "b"}
        fresh.note_ack("b", {"a": 2})
        report = fresh.gc_tombstones()
        self.assertTrue(report["collected"])
        self.assertGreaterEqual(report["skipped_legacy"], 1)
        self.assertIn("1", fresh.layers)

    def test_anchor_on_dead_layer_rejected(self):
        a, _b = self.pair()
        a.add_layer(1, {})
        a.remove_layer(1)
        with self.assertRaises(KeyError):
            a.add_layer(2, {}, after=1)
        with self.assertRaises(KeyError):
            a.move_layer(1)


# ------------------------------------------------------------ E2E

class E2ECryptoVectorTest(unittest.TestCase):
    def test_x25519_rfc7748(self):
        h = bytes.fromhex
        self.assertEqual(
            e2e.x25519(
                h("a546e36bf0527c9d3b16154b82465edd62144c0ac1fc5a18506a"
                  "2244ba449ac4"),
                h("e6db6867583030db3594c1a424b15f7c726624ec26b3353b10a"
                  "903a6d0ab1c4c")).hex(),
            "c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b40755"
            "77a28552")
        alice_priv = h("77076d0a7318a57d3c16c17251b26645df4c2f87ebc099"
                       "2ab177fba51db92c2a")
        _priv, alice_pub = e2e.x25519_keypair(alice_priv)
        self.assertEqual(
            alice_pub.hex(),
            "8520f0098930a754748b7ddcb43ef75a0dbf3a0d26381af4eba4a98"
            "eaa9b4e6a")
        with self.assertRaises(e2e.E2EError) as cm:
            e2e.x25519(alice_priv, b"\x00" * 32)   # low-order point
        self.assertEqual(cm.exception.code, "low_order_point")

    def test_ed25519_rfc8032(self):
        h = bytes.fromhex
        seed = h("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703"
                 "bac031cae7f60")
        _seed, public = e2e.ed25519_keypair(seed)
        self.assertEqual(
            public.hex(),
            "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68"
            "f707511a")
        signature = e2e.ed25519_sign(seed, b"")
        self.assertEqual(
            signature.hex(),
            "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065"
            "224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24"
            "655141438e7a100b")
        self.assertTrue(e2e.ed25519_verify(public, b"", signature))
        self.assertFalse(e2e.ed25519_verify(public, b"x", signature))

    def test_chacha20poly1305_and_hkdf_vectors(self):
        h = bytes.fromhex
        key = bytes(range(0x80, 0xA0))
        nonce = h("070000004041424344454647")
        aad = h("50515253c0c1c2c3c4c5c6c7")
        plaintext = (b"Ladies and Gentlemen of the class of '99: If I "
                     b"could offer you only one tip for the future, "
                     b"sunscreen would be it.")
        sealed = e2e.chacha20poly1305_encrypt(key, nonce, plaintext, aad)
        self.assertTrue(sealed.hex().startswith("d31a8d34648e60db"))
        self.assertTrue(sealed.hex().endswith(
            "1ae10b594f09e26a7e902ecbd0600691"))
        self.assertEqual(
            e2e.chacha20poly1305_decrypt(key, nonce, sealed, aad),
            plaintext)
        tampered = bytearray(sealed)
        tampered[0] ^= 1
        with self.assertRaises(e2e.E2EError):
            e2e.chacha20poly1305_decrypt(key, nonce, bytes(tampered),
                                         aad)
        self.assertEqual(
            e2e.hkdf_sha256(b"\x0b" * 22, salt=bytes(range(13)),
                            info=bytes(range(0xF0, 0xFA)),
                            length=42).hex(),
            "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56"
            "ecc4c5bf34007208d5b887185865")


def linked_sessions(*names, room="room"):
    sessions = {n: e2e.E2ESession(n, room) for n in names}
    for name, session in sessions.items():
        for peer, other in sessions.items():
            if peer != name:
                session.accept_hello(peer, other.hello())
    for name, session in sessions.items():
        for peer, other in sessions.items():
            if peer != name:
                other.accept_distribution(name,
                                          session.distribution_for(peer))
    return sessions


class E2ESessionTest(unittest.TestCase):
    def test_ratchet_out_of_order_replay_and_forgery(self):
        s = linked_sessions("a", "b", "c")
        envelopes = [s["a"].encrypt(b"msg-%d" % i) for i in range(4)]
        self.assertNotIn(b"msg-0", json.dumps(envelopes[0]).encode())
        # Out of order, then the skipped ones, then replay fails.
        self.assertEqual(s["b"].decrypt("a", envelopes[2]), b"msg-2")
        self.assertEqual(s["b"].decrypt("a", envelopes[0]), b"msg-0")
        self.assertEqual(s["b"].decrypt("a", envelopes[1]), b"msg-1")
        with self.assertRaises(e2e.E2EError) as cm:
            s["b"].decrypt("a", envelopes[1])
        self.assertEqual(cm.exception.code, "replay")
        # A member holding a's chain still cannot forge as a:
        # b's envelope presented as a's fails signature checks.
        forged = s["b"].encrypt(b"forged")
        with self.assertRaises(e2e.E2EError) as cm:
            s["c"].decrypt("a", forged)
        self.assertEqual(cm.exception.code, "bad_signature")
        # Tampered ciphertext fails (signature covers it).
        tampered = dict(envelopes[3])
        raw = bytearray(__import__("base64").b64decode(
            tampered["ciphertext"]))
        raw[0] ^= 1
        tampered["ciphertext"] = __import__("base64").b64encode(
            bytes(raw)).decode()
        with self.assertRaises(e2e.E2EError):
            s["b"].decrypt("a", tampered)
        # Chain was not burned by failures.
        self.assertEqual(s["b"].decrypt("a", envelopes[3]), b"msg-3")

    def test_tofu_identity_change_and_bad_hello(self):
        a = e2e.E2ESession("a", "room")
        b = e2e.E2ESession("b", "room")
        fingerprint, is_new = b.accept_hello("a", a.hello())
        self.assertTrue(is_new)
        self.assertEqual(fingerprint, a.identity.fingerprint)
        _fp, is_new = b.accept_hello("a", a.hello())
        self.assertFalse(is_new)
        impostor = e2e.E2ESession("a", "room")   # same name, new keys
        with self.assertRaises(e2e.E2EError) as cm:
            b.accept_hello("a", impostor.hello())
        self.assertEqual(cm.exception.code, "identity_changed")
        bad = a.hello()
        bad["x_pub"] = impostor.hello()["x_pub"]  # sig no longer valid
        fresh = e2e.E2ESession("c", "room")
        with self.assertRaises(e2e.E2EError) as cm:
            fresh.accept_hello("a", bad)
        self.assertEqual(cm.exception.code, "bad_signature")

    def test_distribution_opaque_and_late_joiner_and_rotate(self):
        s = linked_sessions("a", "b")
        bundle = s["a"].distribution_for("b")
        self.assertNotIn("chain", json.dumps(bundle))
        early = [s["a"].encrypt(b"early-%d" % i) for i in range(3)]
        # Late joiner gets the current counter: history unreadable.
        late = e2e.E2ESession("late", "room")
        s["a"].accept_hello("late", late.hello())
        late.accept_hello("a", s["a"].hello())
        late.accept_distribution("a", s["a"].distribution_for("late"))
        with self.assertRaises(e2e.E2EError):
            late.decrypt("a", early[0])
        current = s["a"].encrypt(b"current")
        self.assertEqual(late.decrypt("a", current), b"current")
        # Rotate: b (not redistributed) cannot read the new epoch.
        s["a"].rotate_sender_key()
        s["a"].accept_hello("late", late.hello())
        late.accept_distribution("a", s["a"].distribution_for("late"))
        after = s["a"].encrypt(b"after-rotate")
        with self.assertRaises(e2e.E2EError) as cm:
            s["b"].decrypt("a", after)
        self.assertEqual(cm.exception.code, "unknown_epoch")
        self.assertEqual(late.decrypt("a", after), b"after-rotate")

    def test_gap_bound_does_not_burn_chain(self):
        s = linked_sessions("a", "b")
        envelopes = [s["a"].encrypt(b"m%d" % i)
                     for i in range(e2e.MAX_SKIP + 2)]
        with self.assertRaises(e2e.E2EError) as cm:
            s["b"].decrypt("a", envelopes[-1])
        self.assertEqual(cm.exception.code, "gap_too_large")
        self.assertEqual(s["b"].decrypt("a", envelopes[0]), b"m0")


class E2ERelayTest(unittest.TestCase):
    def setUp(self):
        self.server = collab.RelayServer(secret=SECRET).start()
        self.clients = []

    def tearDown(self):
        for client in self.clients:
            client.close()
        self.server.stop()

    def client(self, cid, **kw):
        client = collab.RelayClient("127.0.0.1", self.server.port,
                                    "room1", cid, secret=SECRET, **kw)
        self.clients.append(client)
        return client

    def test_e2e_ops_wire_opaque_and_downgrade_refused(self):
        # Raw observer captures everything the relay forwards.
        token = collab.issue_room_token(SECRET, "room1", "observer")
        raw = socket.create_connection(("127.0.0.1", self.server.port),
                                       timeout=5)
        raw.sendall((json.dumps(
            {"type": "join", "room": "room1", "client": "observer",
             "token": token}) + "\n").encode())
        raw.recv(4096)
        received = []
        a = self.client("a", e2e=True)
        b = self.client("b", e2e=True, on_crdt_op=received.append)
        self.assertTrue(a.wait_joined() and b.wait_joined())
        self.assertTrue(a.wait_e2e_peer("b"))
        self.assertTrue(b.wait_e2e_peer("a"))
        self.assertEqual(b.e2e_session.peer_fingerprint("a"),
                         a.e2e_fingerprint)
        a.crdt_add_layer(1, {"label": "TOPSECRET-LABEL"})
        self.assertTrue(wait_until(lambda: len(received) == 1))
        self.assertEqual(b.crdt.materialize()["layers"][0]["label"],
                         "TOPSECRET-LABEL")
        # Plaintext op from a non-E2E client is refused by b.
        plain = self.client("plain")
        self.assertTrue(plain.wait_joined())
        plain.crdt_add_layer(2, {"label": "plaintext"})
        self.assertTrue(wait_until(
            lambda: b.e2e_downgrade_rejected >= 1))
        self.assertEqual([l["id"] for l in b.crdt.materialize()
                          ["layers"]], [1])
        raw.settimeout(1.0)
        wire = b""
        try:
            while True:
                chunk = raw.recv(65536)
                if not chunk:
                    break
                wire += chunk
        except socket.timeout:
            pass
        raw.close()
        self.assertNotIn(b"TOPSECRET-LABEL", wire)
        self.assertGreaterEqual(self.server.stats["e2e_forwarded"], 1)

    def test_e2e_late_joiner_sync_and_signal(self):
        a = self.client("a", e2e=True)
        self.assertTrue(a.wait_joined())
        a.crdt_add_layer(1, {"label": "one"})
        signals = []
        b = self.client("b", e2e=True,
                        on_signal=lambda f, p: signals.append((f, p)))
        self.assertTrue(b.wait_joined())
        self.assertTrue(b.wait_e2e_peer("a"))
        self.assertTrue(a.wait_e2e_peer("b"))
        b.request_sync()
        self.assertTrue(wait_until(
            lambda: b.crdt.materialize() == a.crdt.materialize()))
        agent = ice.IceAgent("controlling", local_candidates=[
            ice.Candidate("10.0.0.1", 5000)])
        a.send_signal({"sdp": agent.local_description()}, to="b")
        self.assertTrue(wait_until(lambda: len(signals) == 1))
        self.assertEqual(signals[0][0], "a")
        remote = ice.IceAgent("controlled", local_candidates=[
            ice.Candidate("10.0.0.2", 6000)])
        candidates = remote.set_remote_description(signals[0][1]["sdp"])
        self.assertEqual(len(candidates), 1)
        self.assertEqual(remote.remote_ufrag, agent.ufrag)


# ------------------------------------------------------------ ICE

class CandidateTest(unittest.TestCase):
    def test_priority_formula_and_sdp_roundtrip(self):
        self.assertEqual(ice.candidate_priority("host", 65535, 1),
                         2130706431)
        self.assertEqual(ice.candidate_priority("srflx", 65535, 1),
                         (100 << 24) + (65535 << 8) + 255)
        self.assertEqual(ice.candidate_priority("relay", 0, 2),
                         254)
        srflx = ice.Candidate("203.0.113.7", 54321, "srflx",
                              related_ip="192.168.1.2",
                              related_port=5000)
        parsed = ice.Candidate.from_sdp("a=" + srflx.to_sdp())
        self.assertEqual(parsed, srflx)
        self.assertEqual(parsed.base_address, ("192.168.1.2", 5000))
        with self.assertRaises(ice.IceError):
            ice.Candidate.from_sdp("a=candidate:broken")
        with self.assertRaises(ice.IceError):
            ice.candidate_priority("bogus")

    def test_pair_priority_and_pruning(self):
        # RFC 8445 6.1.2.3 worked form.
        self.assertEqual(ice.pair_priority(100, 50, True),
                         (1 << 32) * 50 + 200 + 1)
        self.assertEqual(ice.pair_priority(50, 100, False),
                         (1 << 32) * 50 + 200)
        agent = ice.IceAgent("controlling", local_candidates=[
            ice.Candidate("10.0.0.1", 5000)])
        remote_desc = "\n".join([
            "a=ice-ufrag:remoteuf", "a=ice-pwd:remotepassword123456",
            "a=" + ice.Candidate("10.0.0.2", 6000,
                                 foundation="same").to_sdp(),
            "a=" + ice.Candidate("10.0.0.2", 6001,
                                 foundation="same").to_sdp(),
            "a=" + ice.Candidate("10.0.0.3", 6000,
                                 foundation="other").to_sdp()])
        agent.set_remote_description(remote_desc)
        self.assertEqual(len(agent.pairs), 2)    # redundant pruned

    def test_gather_host_candidates(self):
        candidates, sockets = ice.gather_host_candidates()
        try:
            self.assertTrue(candidates)
            for candidate in candidates:
                self.assertEqual(candidate.type, "host")
                self.assertIn(candidate.address, sockets)
                self.assertEqual(
                    sockets[candidate.address].getsockname()[1],
                    candidate.port)
        finally:
            for sock in sockets.values():
                sock.close()

    def test_srflx_via_fake_stun(self):
        class FakeUdp:
            def settimeout(self, _t):
                pass

            def sendto(self, data, addr):
                request = collab.decode_stun_message(data)
                txid = request["transaction_id"]
                xport = 40000 ^ 0x2112
                xaddr = bytes(b ^ m for b, m in zip(
                    socket.inet_aton("203.0.113.9"),
                    struct.pack(">I", collab.STUN_MAGIC_COOKIE)))
                attr = struct.pack(">HHBBH", 0x0020, 8, 0, 0x01,
                                   xport) + xaddr
                header = struct.pack(">HHI", 0x0101, len(attr),
                                     collab.STUN_MAGIC_COOKIE) + txid
                self.queue = [header + attr]
                return len(data)

            def recvfrom(self, _n):
                return self.queue.pop(0), ("127.0.0.1", 3478)

        host = ice.Candidate("192.168.1.2", 5000)
        srflx = ice.srflx_candidate(host, "127.0.0.1", sock=FakeUdp())
        self.assertEqual(srflx.address, ("203.0.113.9", 40000))
        self.assertEqual(srflx.related_ip, "192.168.1.2")
        self.assertEqual(srflx.type, "srflx")


def linked_agents(a_role="controlling", b_role="controlled",
                  a_tie=100, b_tie=200):
    a = ice.IceAgent(a_role, tie_breaker=a_tie, local_candidates=[
        ice.Candidate("10.0.0.1", 5000)])
    b = ice.IceAgent(b_role, tie_breaker=b_tie, local_candidates=[
        ice.Candidate("10.0.0.2", 6000)])
    a.set_remote_description(b.local_description())
    b.set_remote_description(a.local_description())
    return a, b


def exchange(sender, receiver, datagram_tuple, seen_source=None):
    datagram, source, dest = datagram_tuple
    action = receiver.handle_datagram(
        datagram, seen_source or source, receiver.local_candidates[0])
    if action["response"]:
        response, _dest = action["response"]
        return action, sender.handle_datagram(
            response, dest, sender.local_candidates[0])
    return action, None


class IceAgentTest(unittest.TestCase):
    def test_checks_nomination_and_consent(self):
        a, b = linked_agents()
        action, back = exchange(a, b, a.make_check(a.pairs[0]))
        self.assertEqual(b.pairs[0].state, "succeeded")
        self.assertEqual(a.pairs[0].state, "succeeded")
        self.assertEqual(a.pairs[0].mapped_address, ("10.0.0.1", 5000))
        action, back = exchange(a, b, a.nominate())
        self.assertTrue(action["nominated"])
        self.assertTrue(back["nominated"])
        self.assertEqual(a.state, "completed")
        self.assertEqual(b.state, "completed")
        self.assertFalse(a.consent_expired())
        self.assertTrue(a.consent_expired(
            now=a.last_consent_at + 31))
        action, back = exchange(a, b, a.make_consent_check())
        self.assertEqual(a.consent_failures, 0)
        with self.assertRaises(ice.IceError):
            b.nominate()                          # controlled cannot

    def test_prflx_learning_behind_nat(self):
        a, b = linked_agents()
        # b only knows a's host candidate; the check arrives from
        # a's NAT mapping instead.
        datagram, _src, _dst = a.make_check(a.pairs[0])
        action = b.handle_datagram(datagram, ("203.0.113.1", 40000),
                                   b.local_candidates[0])
        prflx = action["prflx_candidate"]
        self.assertIsNotNone(prflx)
        self.assertEqual(prflx.type, "prflx")
        self.assertEqual(prflx.address, ("203.0.113.1", 40000))
        self.assertEqual(prflx.priority, a.local_candidates[0].priority)
        self.assertEqual(action["pair"].state, "succeeded")
        # Response goes to the mapped address.
        self.assertEqual(action["response"][1], ("203.0.113.1", 40000))

    def test_role_conflict_both_paths(self):
        # Lower tie-breaker controlling agent switches on receipt.
        a, b = linked_agents("controlling", "controlling",
                             a_tie=100, b_tie=200)
        datagram, source, _dst = b.make_check(b.pairs[0])
        action = a.handle_datagram(datagram, source,
                                   a.local_candidates[0])
        self.assertTrue(action["role_switched"])
        self.assertEqual(a.role, "controlled")
        # Higher tie-breaker answers 487; the loser switches when
        # it processes the error.
        a, b = linked_agents("controlling", "controlling",
                             a_tie=100, b_tie=200)
        datagram, source, dest = a.make_check(a.pairs[0])
        action = b.handle_datagram(datagram, source,
                                   b.local_candidates[0])
        self.assertEqual(action["error_code"], 487)
        back = a.handle_datagram(action["response"][0], dest,
                                 a.local_candidates[0])
        self.assertTrue(back["role_switched"])
        self.assertEqual(a.role, "controlled")
        self.assertEqual(b.role, "controlling")

    def test_check_integrity_and_username_enforced(self):
        a, b = linked_agents()
        datagram, source, _dst = a.make_check(a.pairs[0])
        tampered = bytearray(datagram)
        tampered[24] ^= 0xFF
        with self.assertRaises(ice.IceError):
            b.handle_datagram(bytes(tampered), source,
                              b.local_candidates[0])
        stranger = ice.IceAgent("controlling", local_candidates=[
            ice.Candidate("10.0.0.9", 9000)])
        stranger.set_remote_description(b.local_description())
        datagram, source, _dst = stranger.make_check(stranger.pairs[0])
        with self.assertRaises(ice.IceError) as cm:
            b.handle_datagram(datagram, source, b.local_candidates[0])
        self.assertEqual(cm.exception.code, "bad_username")

    def test_real_udp_loopback_check(self):
        sock_a = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock_b = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock_a.bind(("127.0.0.1", 0))
        sock_b.bind(("127.0.0.1", 0))
        try:
            a = ice.IceAgent("controlling", local_candidates=[
                ice.Candidate("127.0.0.1", sock_a.getsockname()[1])])
            b = ice.IceAgent("controlled", local_candidates=[
                ice.Candidate("127.0.0.1", sock_b.getsockname()[1])])
            a.set_remote_description(b.local_description())
            b.set_remote_description(a.local_description())
            datagram, _src, dest = a.make_check(a.pairs[0])
            try:
                sock_a.sendto(datagram, dest)
            except PermissionError:
                self.skipTest("UDP sendto not permitted in sandbox")
            sock_b.settimeout(3)
            data, source = sock_b.recvfrom(2048)
            action = b.handle_datagram(data, source,
                                       b.local_candidates[0])
            response, dest = action["response"]
            sock_b.sendto(response, dest)
            sock_a.settimeout(3)
            data, source = sock_a.recvfrom(2048)
            a.handle_datagram(data, source, a.local_candidates[0])
            self.assertEqual(a.pairs[0].state, "succeeded")
        finally:
            sock_a.close()
            sock_b.close()


# ------------------------------------------------------------ TURN

class FakeTurnServer:
    """In-memory RFC 5766 server: 401 challenge, long-term
    credential verification, allocate/refresh/permission/channel."""

    REALM = "aurea.test"
    NONCE = "nonce-123"

    def __init__(self, username="user", password="pass"):
        self.username, self.password = username, password
        self.queue = []
        self.permissions = []
        self.channels = {}
        self.indications = []

    def settimeout(self, _t):
        pass

    def getsockname(self):
        return ("192.168.1.2", 5000)

    def close(self):
        pass

    def recvfrom(self, _n):
        if not self.queue:
            raise socket.timeout()
        return self.queue.pop(0), ("127.0.0.1", 3478)

    def _error(self, txid, method, code, reason, key=None):
        attrs = [(collab.STUN_ATTR_ERROR_CODE,
                  struct.pack(">HBB", 0, code // 100, code % 100)
                  + reason.encode()),
                 (ice.ATTR_REALM, self.REALM.encode()),
                 (ice.ATTR_NONCE, self.NONCE.encode())]
        return collab.encode_stun_message(
            ice.stun_type(method, ice.CLASS_ERROR), txid,
            attributes=attrs, integrity_key=key)

    def sendto(self, data, addr):
        decoded = collab.decode_stun_message(data)
        txid = decoded["transaction_id"]
        method = decoded["type"] & 0x3EEF
        # Recover method from the type bits used by ice.stun_type.
        for candidate in (ice.METHOD_ALLOCATE, ice.METHOD_REFRESH,
                          ice.METHOD_CREATE_PERMISSION,
                          ice.METHOD_CHANNEL_BIND, ice.METHOD_SEND):
            if decoded["type"] in (
                    ice.stun_type(candidate, ice.CLASS_REQUEST),
                    ice.stun_type(candidate, ice.CLASS_INDICATION)):
                method = candidate
                break
        values = {}
        for attr_type, value in decoded["attributes"]:
            values.setdefault(attr_type, []).append(value)
        if method == ice.METHOD_SEND:
            peer = collab._decode_stun_address(
                values[ice.ATTR_XOR_PEER_ADDRESS][0], txid, xor=True)
            self.indications.append((peer, values[ice.ATTR_DATA][0]))
            return len(data)
        key = ice.turn_long_term_key(self.username, self.REALM,
                                     self.password)
        authenticated = decoded["username"] == self.username
        if authenticated:
            try:
                collab.decode_stun_message(data, integrity_key=key)
            except ValueError:
                authenticated = False
        if not authenticated:
            self.queue.append(self._error(txid, method, 401,
                                          "Unauthorized", key=key))
            return len(data)
        attrs = []
        if method == ice.METHOD_ALLOCATE:
            if values[ice.ATTR_REQUESTED_TRANSPORT][0][0] != 17:
                raise AssertionError("transport must be UDP (17)")
            attrs.append((ice.ATTR_XOR_RELAYED_ADDRESS,
                          collab._stun_address_value(
                              "203.0.113.50", 49152, txid)))
            attrs.append((ice.ATTR_LIFETIME, struct.pack(">I", 600)))
            attrs.append((collab.STUN_ATTR_XOR_MAPPED_ADDRESS,
                          collab._stun_address_value(
                              "192.168.1.2", 5000, txid)))
        elif method == ice.METHOD_REFRESH:
            attrs.append((ice.ATTR_LIFETIME, struct.pack(">I", 600)))
        elif method == ice.METHOD_CREATE_PERMISSION:
            self.permissions.append(collab._decode_stun_address(
                values[ice.ATTR_XOR_PEER_ADDRESS][0], txid, xor=True))
        elif method == ice.METHOD_CHANNEL_BIND:
            channel = struct.unpack(
                ">H", values[ice.ATTR_CHANNEL_NUMBER][0][:2])[0]
            self.channels[channel] = collab._decode_stun_address(
                values[ice.ATTR_XOR_PEER_ADDRESS][0], txid, xor=True)
        self.queue.append(collab.encode_stun_message(
            ice.stun_type(method, ice.CLASS_SUCCESS), txid,
            attributes=attrs, integrity_key=key))
        return len(data)


class TurnTest(unittest.TestCase):
    def test_allocate_requires_credentials_then_succeeds(self):
        server = FakeTurnServer()
        anon = ice.TurnClient("127.0.0.1", sock=server)
        with self.assertRaises(ice.TurnError) as cm:
            anon.allocate()
        self.assertEqual(cm.exception.code, "auth_required")
        self.assertEqual(cm.exception.realm, "aurea.test")
        self.assertEqual(cm.exception.nonce, "nonce-123")

        server = FakeTurnServer()
        client = ice.TurnClient("127.0.0.1", username="user",
                                password="wrong", timeout=0.3,
                                sock=server)
        # The 401 to an authenticated request is integrity-
        # protected with the correct key; with a wrong password
        # it cannot verify and is discarded (RFC 5389), so the
        # client surfaces a timeout rather than trusting it.
        with self.assertRaises(ice.TurnError) as cm:
            client.allocate()
        self.assertEqual(cm.exception.code, "timeout")

        server = FakeTurnServer()
        client = ice.TurnClient("127.0.0.1", username="user",
                                password="pass", sock=server)
        candidate = client.allocate()
        self.assertEqual(candidate.type, "relay")
        self.assertEqual(candidate.address, ("203.0.113.50", 49152))
        self.assertEqual(candidate.related_ip, "192.168.1.2")
        self.assertEqual(client.lifetime, 600)
        self.assertEqual(client.refresh(), 600)
        # Stale-nonce style retry: forget realm/nonce, refresh
        # goes out unauthenticated, takes the 401 challenge and
        # retries with long-term credentials.
        client.realm = client.nonce = None
        self.assertEqual(client.refresh(), 600)
        self.assertEqual(client.realm, "aurea.test")
        client.create_permission("198.51.100.3")
        self.assertEqual(server.permissions, [("198.51.100.3", 0)])
        client.channel_bind(0x4001, "198.51.100.3", 7000)
        self.assertEqual(server.channels[0x4001],
                         ("198.51.100.3", 7000))
        client.send_indication("198.51.100.3", 7000, b"hello")
        self.assertEqual(server.indications,
                         [(("198.51.100.3", 7000), b"hello")])

    def test_channel_data_and_data_indication_framing(self):
        frame = ice.TurnClient.channel_data(0x4001, b"payload")
        self.assertEqual(ice.TurnClient.parse_channel_data(frame),
                         (0x4001, b"payload"))
        padded = ice.TurnClient.channel_data(0x4001, b"pay", pad=True)
        self.assertEqual(len(padded) % 4, 0)
        self.assertEqual(ice.TurnClient.parse_channel_data(padded),
                         (0x4001, b"pay"))
        with self.assertRaises(ice.TurnError):
            ice.TurnClient.channel_data(0x1234, b"x")
        txid = b"\x05" * 12
        indication = collab.encode_stun_message(
            ice.stun_type(ice.METHOD_DATA, ice.CLASS_INDICATION), txid,
            attributes=[
                (ice.ATTR_XOR_PEER_ADDRESS,
                 collab._stun_address_value("198.51.100.3", 7000, txid)),
                (ice.ATTR_DATA, b"from-peer")])
        peer, payload = ice.TurnClient.parse_data_indication(indication)
        self.assertEqual(peer, ("198.51.100.3", 7000))
        self.assertEqual(payload, b"from-peer")
        # Long-term key derivation is MD5(user:realm:password).
        self.assertEqual(
            ice.turn_long_term_key("user", "realm", "pass"),
            hashlib.md5(b"user:realm:pass").digest())


if __name__ == "__main__":
    unittest.main()
