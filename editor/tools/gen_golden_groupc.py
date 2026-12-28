#!/usr/bin/env python3
"""Generate verify/golden_groupc.json from the Python originals
(features/group-c/group_c: assets.py, downloads.py, home.py,
model.py, lottie.py, ae_json.py; apps/maki.py home layout + pack
downloader).

The Kotlin side is features/groupc/{AssetLibrary,DownloadQueue,
HomeLayout,CompositionImport}.kt (patch 0031, replacing the 0015
interface stubs) plus the wiring (Importer JSON branch, Community
fetch resume, MediaTab ranked search, ThemeMaker contrast warning).
GroupCCoreTest embeds these vectors. Regenerate only when the Python
originals change on purpose, and update the Kotlin test in the same
change.
"""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "features", "group-c"))
sys.path.insert(0, ROOT)

from group_c.assets import AssetLibrary, AssetRecord, kind_for_path, tokens  # noqa: E402
from group_c.downloads import (DownloadError, DownloadQueue,  # noqa: E402
                               sanitize_filename, validate_url)
from group_c.home import HomeConfig, HomeTheme, contrast_ratio, parse_hex  # noqa: E402
from group_c.ae_json import parse_ae_json  # noqa: E402
from group_c.lottie import parse_lottie  # noqa: E402
from group_c.model import Easing  # noqa: E402
from apps.maki import PackDownloader, PackFile, drop_target_index, layout_home  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def assets_section():
    out = {}
    out["kinds"] = [kind_for_path(p) for p in (
        "a/b.PNG", "clip.mp4", "song.flac", "font.woff2", "proj.aep",
        "anim.lottie", "mesh.glb", "look.cube", "notes.txt", "noext",
        "archive.tar.gz")]
    out["tokens"] = tokens("Hello, World! foo_bar 42 x-ray")
    lib = AssetLibrary()
    lib.add(AssetRecord("a1", "media/red sunset.png", size_bytes=100,
                        sha256=sha(b"one"), tags=["Sunset", " red "],
                        favorite=True, added_at=10.0, last_used_at=50.0,
                        use_count=3))
    lib.add(AssetRecord("a2", "media/blue ocean.mp4", size_bytes=5000,
                        sha256=sha(b"two"), tags=["ocean"],
                        added_at=20.0, last_used_at=90.0, use_count=1))
    lib.add(AssetRecord("a3", "other/red car.jpg", size_bytes=200,
                        sha256=sha(b"one"), tags=["car", "red"],
                        added_at=30.0, last_used_at=70.0, use_count=9))
    lib.add(AssetRecord("a4", "audio/red theme.mp3", size_bytes=300,
                        tags=["theme"], added_at=40.0,
                        last_used_at=60.0, use_count=0))
    out["derived"] = [[r.name, r.kind, r.tags] for r in
                      (lib.assets[k] for k in ("a1", "a2", "a4"))]
    out["search_red"] = [r.id for r in lib.search("red")]
    out["search_red_sun"] = [r.id for r in lib.search("red sun")]
    out["search_prefix"] = [r.id for r in lib.search("oce")]
    out["search_kind"] = [r.id for r in lib.search("", kind="image")]
    out["search_tag"] = [r.id for r in lib.search("", tags=["RED"])]
    out["search_fav"] = [r.id for r in lib.search("", favorites_only=True)]
    out["search_size"] = [r.id for r in lib.search(
        "", min_size=150, max_size=1000)]
    out["sort_recent"] = [r.id for r in lib.search("", sort="recent")]
    out["sort_newest"] = [r.id for r in lib.search("", sort="newest")]
    out["sort_name"] = [r.id for r in lib.search("", sort="name")]
    out["sort_size"] = [r.id for r in lib.search("", sort="size")]
    out["all_tags"] = lib.all_tags()
    out["duplicates"] = {h[:8]: [r.id for r in rs]
                         for h, rs in lib.duplicates().items()}
    out["total_bytes"] = [lib.total_bytes(), lib.total_bytes("image")]
    lib.create_collection("favs")
    lib.add_to_collection("favs", "a2")
    lib.add_to_collection("favs", "a1")
    lib.add_to_collection("favs", "a2")
    out["collection"] = [r.id for r in lib.collection_assets("favs")]
    out["plan_import"] = lib.plan_import([
        {"path": "in/red sunset.png", "sha256": sha(b"new")},
        {"path": "in/red sunset.png", "sha256": sha(b"newer")},
        {"path": "in/copy.png", "sha256": sha(b"one")},
        {"path": "in/fresh.mov"},
    ], "library")
    lib.tag("a4", "RED", "loop")
    lib.untag("a4", "theme")
    out["tags_after"] = lib.assets["a4"].tags
    lib.mark_used("a4", when=123.0)
    out["used"] = [lib.assets["a4"].use_count,
                   lib.assets["a4"].last_used_at]
    removed = lib.prune_missing(
        {"media/red sunset.png", "media/blue ocean.mp4",
         "audio/red theme.mp3"})
    out["pruned"] = [removed, sorted(lib.assets)]
    round_trip = AssetLibrary.from_dict(lib.to_dict())
    out["round_trip"] = [sorted(round_trip.assets),
                         round_trip.collections]
    return out


def downloads_section():
    out = {}
    out["sanitize"] = [sanitize_filename(n) for n in (
        "../etc/passwd", "a\\b\\c d?.png", "  .hidden  ", "...", "",
        "résumé (final).mp4", "x" * 200 + ".png")]
    errors = []
    for url in ("ftp://example.com/f", "https:///nohost",
                "https://user:pw@example.com/f"):
        try:
            validate_url(url)
            errors.append("")
        except DownloadError as exc:
            errors.append(str(exc))
    out["url_errors"] = errors
    out["url_ok"] = validate_url("https://example.com/a/b.zip?x=1")

    q = DownloadQueue(max_concurrent=2, quota_bytes=1000)
    a = q.enqueue("https://example.com/a.bin", total_bytes=10,
                  expected_sha256=sha(b"0123456789"), priority=1)
    b = q.enqueue("https://example.com/a.bin", total_bytes=4,
                  expected_sha256=sha(b"wxyz"), priority=5)
    c = q.enqueue("https://example.com/c.bin", total_bytes=3, priority=3)
    out["ids_names"] = [[i.id, i.filename] for i in (a, b, c)]
    try:
        q.enqueue("https://example.com/big.bin", total_bytes=2000)
        out["quota"] = ""
    except DownloadError as exc:
        out["quota"] = str(exc)
    out["next_runnable"] = [i.id for i in q.next_runnable()]
    started = q.start_next()
    out["started"] = [[i.id, i.state.value, i.attempts] for i in started]
    # Resume path: prime with stored prefix, receive the rest.
    q.resolved(b.id)
    q.prime_hash(b.id, b"wx")
    out["resumed"] = [b.received_bytes, b.progress, b.resumable]
    q.receive(b.id, b"yz")
    done = q.finish(b.id)
    out["finished_b"] = [done.state.value, done.actual_sha256 == sha(b"wxyz"),
                         done.progress]
    q.pause(c.id)  # free a concurrency slot for a
    out["started_a"] = [i.id for i in q.start_next()]
    q.resolved(a.id)
    q.receive(a.id, b"01234")
    q.pause(a.id)
    out["paused_a"] = [a.state.value, a.resumable, a.progress]
    q.resume(a.id)
    out["summary"] = q.summary()
    # Hash mismatch fails; retry budget + backoff.
    q2 = DownloadQueue(max_concurrent=1)
    d = q2.enqueue("https://example.com/d.bin", total_bytes=3,
                   expected_sha256=sha(b"abc"), max_attempts=2)
    q2.start_next()
    q2.resolved(d.id)
    q2.receive(d.id, b"xyz")
    failed = q2.finish(d.id)
    out["hash_fail"] = [failed.state.value, failed.error,
                        failed.backoff_seconds()]
    q2.retry(d.id, reset=True)
    q2.start_next()
    out["backoff2"] = d.backoff_seconds()
    q2.fail(d.id, "boom")
    try:
        q2.retry(d.id)
        out["retry_max"] = ""
    except DownloadError as exc:
        out["retry_max"] = str(exc)
    # Oversize receive fails the item.
    q3 = DownloadQueue()
    e = q3.enqueue("https://example.com/e.bin", total_bytes=2)
    q3.start_next()
    q3.resolved(e.id)
    try:
        q3.receive(e.id, b"toolong")
        out["oversize"] = ""
    except DownloadError as exc:
        out["oversize"] = [str(exc), e.state.value, e.error]
    # Invalid transition.
    try:
        q3.pause(e.id)
        out["invalid"] = ""
    except DownloadError as exc:
        out["invalid"] = str(exc)
    # Persistence: active item restarts paused.
    q4 = DownloadQueue(max_concurrent=3, quota_bytes=99)
    f = q4.enqueue("https://example.com/f.bin", total_bytes=8,
                   expected_sha256=sha(b"12345678"), tags=["pack:x"])
    # NOTE: DownloadQueue.to_dict() on a started item raises TypeError
    # in the Python original (dataclasses.asdict deep-copies the live
    # hashlib object before _hasher is popped).  The Kotlin port
    # excludes the hasher correctly -- a deliberate deviation.  Build
    # the persisted shape by hand here to golden-test from_dict's
    # active->paused restart rule.
    raw = q4.to_dict()
    raw["items"][0]["state"] = "downloading"
    raw["items"][0]["received_bytes"] = 3
    restored = DownloadQueue.from_dict(raw)
    rf = restored.get(f.id)
    out["restored"] = [rf.state.value, rf.received_bytes, rf.tags,
                       restored.max_concurrent, restored.quota_bytes]

    # Maki pack layer over the queue.
    packs = PackDownloader(DownloadQueue(max_concurrent=4))
    packs.enqueue_pack("starter", [
        PackFile("https://example.com/p/one.png", "one.png",
                 sha(b"one!"), 4),
        PackFile("https://example.com/p/two.png", "two.png",
                 sha(b"two!"), 4),
        PackFile("https://example.com/p/three.png", "three.png", "", 5),
    ], version="1.2")
    out["pack_initial"] = packs.pack_status("starter")
    for item in packs.queue.start_next():
        packs.queue.resolved(item.id)
    one = packs.queue.get(packs.packs["starter"].item_ids[0])
    packs.queue.receive(one.id, b"one!")
    packs.queue.finish(one.id)
    two = packs.queue.get(packs.packs["starter"].item_ids[1])
    packs.queue.receive(two.id, b"bad!")
    packs.queue.finish(two.id)
    out["pack_mid"] = packs.pack_status("starter")
    out["pack_verify"] = packs.verify_pack("starter", {
        "one.png": b"one!", "two.png": b"two!", "three.png": b"12345"})
    out["pack_verify_bad"] = packs.verify_pack("starter", {
        "one.png": b"corrupt!", "three.png": b"123"})
    out["pack_retry"] = packs.retry_failed("starter")
    try:
        packs.enqueue_pack("starter", [PackFile(
            "https://example.com/x", "x")])
        out["pack_dup"] = ""
    except DownloadError as exc:
        out["pack_dup"] = str(exc)
    return out


def home_section():
    out = {}
    out["parse_hex"] = [list(parse_hex(c)) for c in
                        ("#7c5cff", "#FF000080", "#000000")]
    out["contrast"] = [contrast_ratio(fg, bg) for fg, bg in (
        ("#ffffff", "#000000"), ("#f2f2f5", "#101014"),
        ("#a7a7b3", "#101014"), ("#ffffff", "#7c5cff"),
        ("#777777", "#888888"))]
    out["theme_ok"] = HomeTheme().validate()
    out["theme_bad"] = HomeTheme(
        background="#888888", text="#777777", muted_text="#999999",
        accent="#ffffff", on_accent="#fefefe",
        corner_radius=99.0).validate()
    out["theme_hex_bad"] = HomeTheme(accent="purple").validate()
    cfg = HomeConfig()
    cfg.move_section("tips", 0)
    cfg.move_section("greeting", 99)
    cfg.set_section_visible("community", False)
    cfg.set_section_visible("tips", False)
    cfg.set_section_visible("tips", True)
    cfg.pin_tool("assets", 0)
    cfg.pin_tool("camera")
    cfg.unpin_tool("import")
    out["widgets"] = [cfg.toggle_widget("storage"),
                      cfg.toggle_widget("clock"),
                      cfg.toggle_widget("storage")]
    out["config"] = {
        "order": cfg.section_order, "hidden": cfg.hidden_sections,
        "visible": cfg.visible_sections(), "pinned": cfg.pinned_tools,
        "widgets": cfg.widgets, "validate": cfg.validate(),
    }
    out["config_bad"] = HomeConfig(
        columns=9, density="roomy", background_dim=2.0,
        recent_limit=0, pinned_tools=["a", "a"]).validate()
    loaded, notes = HomeConfig.from_dict({
        "version": 2,
        "section_order": ["tools", "bogus", "tools", "greeting"],
        "hidden_sections": ["tools", "nope"],
        "widgets": ["clock", "bogus"],
        "pinned_tools": ["import", "import", "assets"],
        "theme": {"accent": "#ff0000", "unknown": 1},
        "columns": 99, "density": "weird", "background_dim": -1.0,
        "recent_limit": 500, "greeting_name": "Lee",
    })
    out["loaded"] = {
        "notes": notes, "order": loaded.section_order,
        "hidden": loaded.hidden_sections, "widgets": loaded.widgets,
        "pinned": loaded.pinned_tools, "accent": loaded.theme.accent,
        "columns": loaded.columns, "density": loaded.density,
        "dim": loaded.background_dim, "recent": loaded.recent_limit,
        "greeting": loaded.greeting_name,
    }
    migrated, mig_notes = HomeConfig.from_dict({
        "version": 1, "order": ["recent_projects", "greeting"],
        "hidden": ["tips"], "accent": "#00ff00", "dark": False})
    out["migrated"] = {
        "notes": mig_notes, "order": migrated.section_order,
        "hidden": migrated.hidden_sections,
        "accent": migrated.theme.accent,
        "background": migrated.theme.background,
        "text": migrated.theme.text,
    }
    rects = layout_home(HomeConfig(), 400.0)
    out["layout_default"] = {k: [r.x, r.y, r.w, r.h]
                             for k, r in rects.items()}
    compact = HomeConfig(columns=3, density="compact",
                         hidden_sections=["community", "tips"])
    rects2 = layout_home(compact, 900.0, margin=20.0, gap=10.0)
    out["layout_compact"] = {k: [r.x, r.y, r.w, r.h]
                             for k, r in rects2.items()}
    out["drop"] = [
        drop_target_index(HomeConfig(), 400.0, "tools", 200.0, 30.0),
        drop_target_index(HomeConfig(), 400.0, "tools", 30.0, 400.0),
        drop_target_index(HomeConfig(), 400.0, "tools", 390.0, 5000.0),
        drop_target_index(compact, 900.0, "assets", 850.0, 60.0),
    ]
    return out


LOTTIE_DOC = {
    "v": "5.7.4", "fr": 30, "ip": 0, "op": 60, "w": 400, "h": 300,
    "nm": "Golden Lottie",
    "assets": [
        {"id": "img1", "w": 100, "h": 80, "u": "images/", "p": "cat.png"},
        {"id": "pre1", "layers": [
            {"ty": 4, "ind": 11, "nm": "Inner", "ip": 0, "op": 60,
             "ks": {"o": {"a": 0, "k": 100},
                    "p": {"a": 0, "k": [50, 40, 0]},
                    "a": {"a": 0, "k": [0, 0, 0]},
                    "s": {"a": 0, "k": [100, 100, 100]},
                    "r": {"a": 0, "k": 0}},
             "shapes": [{"ty": "gr", "nm": "g", "it": [
                 {"ty": "el", "nm": "dot",
                  "s": {"a": 0, "k": [40, 40]},
                  "p": {"a": 0, "k": [0, 0]}},
                 {"ty": "fl", "nm": "fill",
                  "c": {"a": 0, "k": [1, 0, 0, 1]},
                  "o": {"a": 0, "k": 100}},
                 {"ty": "tr", "p": {"a": 0, "k": [0, 0]},
                  "a": {"a": 0, "k": [0, 0]},
                  "s": {"a": 0, "k": [100, 100]},
                  "r": {"a": 0, "k": 0},
                  "o": {"a": 0, "k": 100}}]}]},
        ]},
    ],
    "layers": [
        {"ty": 1, "ind": 1, "nm": "BG", "ip": 0, "op": 60,
         "sc": "#102030", "sw": 400, "sh": 300,
         "ks": {"o": {"a": 0, "k": 100}, "p": {"a": 0, "k": [200, 150, 0]},
                "a": {"a": 0, "k": [200, 150, 0]},
                "s": {"a": 0, "k": [100, 100, 100]},
                "r": {"a": 0, "k": 0}}},
        {"ty": 4, "ind": 2, "nm": "Box", "parent": 3, "ip": 0, "op": 60,
         "bm": 1,
         "ks": {"o": {"a": 1, "k": [
                    {"t": 0, "s": [0], "o": {"x": [0.42], "y": [0]}},
                    {"t": 30, "s": [100], "i": {"x": [0.58], "y": [1]}},
                    {"t": 60, "s": [50]}]},
                "p": {"a": 1, "k": [
                    {"t": 0, "s": [0, 0, 0], "to": [50, -20, 0],
                     "o": {"x": [0], "y": [0]}},
                    {"t": 60, "s": [200, 100, 0], "ti": [-50, 20, 0],
                     "i": {"x": [1], "y": [1]}}]},
                "a": {"a": 0, "k": [25, 25, 0]},
                "s": {"a": 0, "k": [50, 200, 100]},
                "r": {"a": 1, "k": [
                    {"t": 0, "s": [0], "h": 1},
                    {"t": 30, "s": [90]},
                    {"t": 60, "s": [180]}]}},
         "shapes": [
             {"ty": "rc", "nm": "rect", "s": {"a": 0, "k": [50, 50]},
              "p": {"a": 0, "k": [0, 0]}, "r": {"a": 0, "k": 8}},
             {"ty": "fl", "nm": "fill", "c": {"a": 0, "k": [0, 1, 0, 1]},
              "o": {"a": 0, "k": 80}},
             {"ty": "st", "nm": "line", "c": {"a": 0, "k": [0, 0, 1, 1]},
              "o": {"a": 0, "k": 100}, "w": {"a": 0, "k": 4},
              "lc": 2, "lj": 2},
             {"ty": "zz", "nm": "mystery"}]},
        {"ty": 3, "ind": 3, "nm": "Null", "ip": 0, "op": 60,
         "ks": {"o": {"a": 0, "k": 100}, "p": {"a": 0, "k": [100, 100, 0]},
                "a": {"a": 0, "k": [0, 0, 0]},
                "s": {"a": 0, "k": [100, 100, 100]},
                "r": {"a": 0, "k": 0}}},
        {"ty": 2, "ind": 4, "nm": "Cat", "refId": "img1", "ip": 15,
         "op": 45, "ks": {"o": {"a": 0, "k": 100},
                          "p": {"a": 0, "k": [200, 150, 0]},
                          "a": {"a": 0, "k": [50, 40, 0]},
                          "s": {"a": 0, "k": [100, 100, 100]},
                          "r": {"a": 0, "k": 0}}},
        {"ty": 5, "ind": 5, "nm": "Title", "ip": 0, "op": 60,
         "t": {"d": {"k": [{"s": {"t": "Hello"}}]}},
         "ks": {"o": {"a": 0, "k": 100}, "p": {"a": 0, "k": [200, 40, 0]},
                "a": {"a": 0, "k": [0, 0, 0]},
                "s": {"a": 0, "k": [100, 100, 100]},
                "r": {"a": 0, "k": 0}}},
        {"ty": 0, "ind": 6, "nm": "Pre", "refId": "pre1", "ip": 0,
         "op": 60, "ks": {"o": {"a": 0, "k": 100},
                          "p": {"a": 0, "k": [200, 150, 0]},
                          "a": {"a": 0, "k": [0, 0, 0]},
                          "s": {"a": 0, "k": [100, 100, 100]},
                          "r": {"a": 0, "k": 0}}},
        {"ty": 9, "ind": 7, "nm": "Odd", "ip": 0, "op": 60, "ks": {}},
    ],
    "markers": [{"tm": 30, "dr": 15, "cm": "mid"}],
}

AE_DOC = {
    "compositions": [{
        "name": "Golden AE", "width": 1920, "height": 1080,
        "frameRate": 24, "duration": 4.0,
        "backgroundColor": [0.1, 0.2, 0.3],
        "layers": [
            {"index": 1, "name": "Hero", "type": "solid",
             "inPoint": 0.5, "outPoint": 3.5, "parent": "Rig",
             "solidColor": [255, 128, 0],
             "transform": {
                 "opacity": {"keyframes": [
                     {"time": 0.5, "value": 0,
                      "interpolationType": "bezier"},
                     {"time": 1.5, "value": 100,
                      "easing": {"influence": 75}},
                     {"time": 3.5, "value": 50,
                      "interpolationType": "hold"}]},
                 "position": [960, 540],
                 "scale": [100, 100],
                 "anchorPoint": [100, 100],
                 "rotation": 45},
             "effects": [{"name": "Glow", "matchName": "ADBE Glow",
                          "enabled": True, "properties": {}}]},
            {"index": 2, "name": "Rig", "type": "null",
             "transform": {"position": {"keyframes": [
                 {"time": 0, "value": [0, 0]},
                 {"time": 4, "value": [400, 200],
                  "easing": {"x1": 0.42, "y1": 0, "x2": 0.58,
                             "y2": 1}}]}}},
            {"index": 3, "name": "Cam", "type": "camera"},
            {"index": 4, "name": "Caption", "type": "text",
             "text": "Caption text", "enabled": False},
        ],
        "markers": [{"time": 1.0, "duration": 0.5, "comment": "beat"}],
    }],
}


def prop_summary(prop, sample_times):
    def val(v):
        if isinstance(v, (tuple, list)):
            return [float(x) for x in v]
        return None if v is None else float(v)
    return {
        "static": val(prop.static),
        "keyframes": [[k.time, val(k.value),
                       [k.easing_out.x1, k.easing_out.y1,
                        k.easing_out.x2, k.easing_out.y2,
                        k.easing_out.hold]] for k in prop.keyframes],
        "samples": [val(prop.value_at(t)) for t in sample_times],
    }


def comp_summary(comp, sample_times=(0.0, 0.5, 1.0, 1.5, 2.0)):
    return {
        "name": comp.name, "width": comp.width, "height": comp.height,
        "fps": comp.fps, "duration": comp.duration,
        "source_format": comp.source_format,
        "background": (list(comp.background)
                       if comp.background else None),
        "warnings": comp.warnings,
        "validate": comp.validate(),
        "markers": [[m.time, m.duration, m.comment]
                    for m in comp.markers],
        "assets": [[a.id, a.kind, a.path, a.width, a.height,
                    len(a.layers)] for a in comp.assets],
        "layers": [{
            "id": l.id, "name": l.name, "kind": l.kind,
            "parent": l.parent_id, "in": l.in_time, "out": l.out_time,
            "hidden": l.hidden, "blend": l.blend_mode,
            "matte": l.matte, "text": l.text, "asset": l.asset_id,
            "solid": list(l.solid_color) if l.solid_color else None,
            "opacity": prop_summary(l.opacity, sample_times),
            "rotation": prop_summary(l.rotation, sample_times),
            "position": prop_summary(l.position, sample_times),
            "scale": prop_summary(l.scale, sample_times),
            "anchor": prop_summary(l.anchor, sample_times),
            "shapes": [[s.kind, s.name] for s in l.shapes],
            "effects": [[e.get("name", ""), e.get("match_name", "")]
                        for e in l.effects],
        } for l in comp.layers],
    }


def import_section():
    out = {}
    out["easing"] = {
        "linear": [Easing().sample(u) for u in (0, 0.25, 0.5, 1)],
        "easy": [Easing(0.42, 0.0, 0.58, 1.0).sample(u)
                 for u in (0, 0.25, 0.5, 0.75, 1)],
        "hold": [Easing(hold=True).sample(u) for u in (0, 0.5, 0.999, 1)],
        "overshoot": [Easing(0.34, 1.56, 0.64, 1.0).sample(u)
                      for u in (0.25, 0.5, 0.75)],
    }
    out["lottie"] = comp_summary(parse_lottie(json.dumps(LOTTIE_DOC)))
    out["ae"] = comp_summary(parse_ae_json(json.dumps(AE_DOC))[0])
    out["ae_delegates_lottie"] = parse_ae_json(
        json.dumps(LOTTIE_DOC))[0].source_format
    errors = []
    for doc in ('{"nope": 1}', '[1,2]', 'not json'):
        try:
            parse_ae_json(doc)
            errors.append("")
        except Exception as exc:  # noqa: BLE001 - golden records text
            errors.append(str(exc))
    out["ae_errors"] = errors
    return out


def compute():
    return {
        "assets": assets_section(),
        "downloads": downloads_section(),
        "home": home_section(),
        "import": import_section(),
    }


if __name__ == "__main__":
    path = os.path.join(ROOT, "verify", "golden_groupc.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(compute(), f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"wrote {path}")
