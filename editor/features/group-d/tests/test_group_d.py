import copy, io, json, pathlib, sys, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from versioning import VersionVector, ChangeLog
from package import export_package, import_package, PackageError
from merge import three_way_merge
import inventory as inv_mod

def project():
    return {"id": "p1", "name": "Demo", "settings": {"fps": 30, "w": 1080},
            "layers": [
                {"id": "L1", "name": "Title", "props": {"opacity": 1.0},
                 "keyframes": {"position": [{"time": 0, "value": [0, 0]},
                                            {"time": 1, "value": [10, 0]}]},
                 "effects": [{"id": "E1", "effectId": "glow",
                              "params": {"radius": 5}}]},
                {"id": "L2", "name": "BG", "props": {}, "keyframes": {},
                 "effects": []}]}

# --- version vector / changelog ---
def test_vector_compare_and_merge():
    a = VersionVector().increment("alice").increment("alice")
    b = VersionVector().increment("bob")
    assert a.compare(b) == "concurrent"
    m = a.merged(b)
    assert m.compare(a) == "dominates" and m.to_dict() == {"alice": 2, "bob": 1}
    assert a.compare(VersionVector.from_dict(a.to_dict())) == "equal"

def test_changelog_chain_and_tamper():
    log = ChangeLog(); log.append("alice", "add-layer", "layers[L1]")
    log.append("bob", "set", "layers[L1].props.opacity", 0.5)
    assert log.verify() and len(log.since(log.entries[0]["hash"])) == 1
    log.entries[0]["op"] = "evil"
    assert not log.verify()

# --- package ---
def test_package_roundtrip_deterministic():
    log = ChangeLog(); log.append("alice", "create", "$")
    kw = dict(assets={"img/logo.png": b"\x89PNGdata"},
              vector=VersionVector({"alice": 1}), changelog=log)
    data1, data2 = export_package(project(), **kw), export_package(project(), **kw)
    assert data1 == data2
    got = import_package(data1)
    assert got["project"] == project()
    assert got["assets"] == {"img/logo.png": b"\x89PNGdata"}
    assert got["vector"].to_dict() == {"alice": 1}
    assert got["changelog"].head == log.head

def test_package_rejects_tamper_and_traversal():
    data = export_package(project(), assets={"a.bin": b"1234"})
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as zin, \
         zipfile.ZipFile(buf, "w") as zout:
        for n in zin.namelist():
            zout.writestr(n, b"evil" if n == "assets/a.bin" else zin.read(n))
    for fn in (lambda: import_package(buf.getvalue()),
               lambda: export_package(project(), assets={"../escape": b"x"})):
        try:
            fn(); raise AssertionError("expected PackageError")
        except PackageError:
            pass

# --- merge ---
def test_merge_nonconflicting_edits():
    base, ours, theirs = project(), project(), project()
    ours["layers"][0]["props"]["opacity"] = 0.5
    theirs["settings"]["fps"] = 60
    theirs["layers"].append({"id": "L3", "name": "New", "props": {},
                              "keyframes": {}, "effects": []})
    r = three_way_merge(base, ours, theirs)
    assert r["clean"]
    p = r["project"]
    assert p["layers"][0]["props"]["opacity"] == 0.5
    assert p["settings"]["fps"] == 60
    assert [l["id"] for l in p["layers"]] == ["L1", "L2", "L3"]

def test_merge_keyframe_and_effect_conflicts():
    base, ours, theirs = project(), project(), project()
    ours["layers"][0]["keyframes"]["position"][1]["value"] = [20, 0]
    theirs["layers"][0]["keyframes"]["position"][1]["value"] = [30, 0]
    ours["layers"][0]["effects"][0]["params"]["radius"] = 9
    theirs["layers"][0]["effects"][0]["params"]["radius"] = 12
    r = three_way_merge(base, ours, theirs)  # manual
    assert not r["clean"] and len(r["conflicts"]) == 2
    assert all(c["resolution"].startswith("unresolved") for c in r["conflicts"])
    r2 = three_way_merge(base, ours, theirs, policy="theirs")
    assert r2["project"]["layers"][0]["effects"][0]["params"]["radius"] == 12
    assert r2["project"]["layers"][0]["keyframes"]["position"][1]["value"] == [30, 0]

def test_merge_delete_vs_modify_and_clean_delete():
    base, ours, theirs = project(), project(), project()
    ours["layers"] = ours["layers"][:1]              # delete L2
    theirs["layers"][1]["name"] = "BG renamed"       # modify L2
    r = three_way_merge(base, ours, theirs)
    assert [c["kind"] for c in r["conflicts"]] == ["delete-vs-modify"]
    base2, o2, t2 = project(), project(), project()
    o2["layers"] = o2["layers"][:1]
    r2 = three_way_merge(base2, o2, t2)
    assert r2["clean"] and [l["id"] for l in r2["project"]["layers"]] == ["L1"]

def test_merge_order_conflict_and_one_side_reorder():
    base = project(); base["layers"].append(
        {"id": "L3", "name": "C", "props": {}, "keyframes": {}, "effects": []})
    ours, theirs = copy.deepcopy(base), copy.deepcopy(base)
    ours["layers"] = [ours["layers"][i] for i in (2, 0, 1)]
    r = three_way_merge(base, ours, theirs)
    assert r["clean"] and [l["id"] for l in r["project"]["layers"]] == ["L3", "L1", "L2"]
    theirs["layers"] = [theirs["layers"][i] for i in (1, 2, 0)]
    r2 = three_way_merge(base, ours, theirs)
    assert any(c["kind"] == "order" for c in r2["conflicts"])

def test_merge_both_add_same_layer_id():
    base, ours, theirs = project(), project(), project()
    ours["layers"].append({"id": "LX", "name": "A", "props": {"x": 1},
                            "keyframes": {}, "effects": []})
    theirs["layers"].append({"id": "LX", "name": "A", "props": {"x": 1, "y": 2},
                              "keyframes": {}, "effects": []})
    r = three_way_merge(base, ours, theirs)
    assert r["clean"]
    assert r["project"]["layers"][-1]["props"] == {"x": 1, "y": 2}

# --- inventory ---
def test_inventory_covers_catalog():
    root = pathlib.Path(__file__).resolve().parents[3]
    catalog = json.loads((root / "catalog/catalog-index.json").read_text())
    inv = inv_mod.build_inventory(catalog)
    assert inv["catalogTotal"] == len(catalog["entries"]) == 3126
    assert sum(inv["primaryCounts"].values()) == 3126
    assert inv["trueMotionAttributableEntries"] == []
    for area in ("particle", "audio-reactive", "color-grading"):
        assert inv["primaryCounts"].get(area, 0) > 0, area
    assert all(e["primary"] for e in inv["entries"])

if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items())
           if n.startswith("test_") and callable(f)]
    for n, f in fns:
        f(); print("PASS", n)
    print(f"{len(fns)}/{len(fns)} passed")
