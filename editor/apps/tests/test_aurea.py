import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apps.aurea import (Catalog, apply_preset, coerce_value,
                        default_values, param_ui_schema, validate_values)

EDITOR = Path(__file__).resolve().parents[2]

ENTRIES = [
    {"id": "a.lens-flare", "name": "Lens Flare", "kind": "shader",
     "category": "Light", "vendor": "a", "status": "available",
     "params": 80, "presets": 14, "search": "a lens flare light"},
    {"id": "a.glow", "name": "Glow", "kind": "shader",
     "category": "Light", "vendor": "a", "status": "available",
     "params": 40, "presets": 9, "search": "a glow light"},
    {"id": "b.lens-blur", "name": "Lens Blur", "kind": "shader",
     "category": "Blur", "vendor": "b", "status": "available",
     "params": 30, "presets": 4, "search": "b lens blur"},
    {"id": "b.panel-tool", "name": "Flare Panel", "kind": "panel",
     "category": "Tools", "vendor": "b", "status": "pending",
     "params": 10, "presets": 0, "search": "b flare panel tools"},
]

DEFINITION = {
    "id": "a.lens-flare", "name": "Lens Flare",
    "params": [
        {"id": "intensity", "label": "Intensity", "type": "float",
         "default": 50, "min": 0, "max": 200, "step": 0.5},
        {"id": "mode", "label": "Mode", "type": "choice", "default": 0,
         "options": ["Natural", "Anamorphic", "Streak"]},
        {"id": "tint", "label": "Tint", "type": "color",
         "default": "#FFFFFF"},
        {"id": "center", "label": "Center", "type": "point",
         "default": [0.5, 0.5], "min": 0, "max": 1},
        {"id": "v3ShowGhosts", "label": "Show Ghosts", "type": "switch",
         "default": False},
        {"id": "ghostCount", "label": "Ghost Count", "type": "float",
         "default": 8, "min": 0, "max": 32, "step": 1,
         "when": {"v3ShowGhosts": [1]}},
        {"id": "ghostTint", "label": "Ghost Tint", "type": "color",
         "default": "#88AAFF", "when": {"v3ShowGhosts": [1]}},
        {"id": "matte", "label": "Matte Layer", "type": "layerImage"},
    ],
    "presets": [
        {"id": "default", "name": "Default",
         "values": {"intensity": 50, "mode": 0}},
        {"id": "hot", "name": "Hot",
         "values": {"intensity": 999, "mode": "Streak",
                    "tint": "#FF8800", "ghostCount": 12,
                    "unknownParam": 3}},
    ],
}


class TestCatalogSearch(unittest.TestCase):
    def setUp(self):
        self.catalog = Catalog.from_dicts(ENTRIES)

    def test_token_prefix_ranking(self):
        result = self.catalog.search("lens fl")
        self.assertEqual(result.entries[0].id, "a.lens-flare")
        self.assertEqual(result.total, 1)
        result = self.catalog.search("lens")
        self.assertEqual([e.id for e in result.entries],
                         ["b.lens-blur", "a.lens-flare"])  # name order
        exact = self.catalog.search("glow")
        self.assertEqual(exact.entries[0].id, "a.glow")

    def test_filters_facets_pagination(self):
        result = self.catalog.search("", kind="shader",
                                     category="Light", page_size=1)
        self.assertEqual(result.total, 2)
        self.assertEqual(result.pages, 2)
        self.assertEqual(len(result.entries), 1)
        self.assertEqual(result.facets["vendor"], {"a": 2})
        page2 = self.catalog.search("", kind="shader",
                                    category="Light", page=1,
                                    page_size=1)
        self.assertNotEqual(result.entries[0].id, page2.entries[0].id)
        self.assertEqual(self.catalog.search(
            "", status="pending").total, 1)
        self.assertEqual(self.catalog.search(
            "", min_presets=10).total, 1)

    def test_favourites_and_recents_boost(self):
        self.catalog.set_favourite("b.lens-blur")
        result = self.catalog.search("lens")
        self.assertEqual(result.entries[0].id, "b.lens-blur")
        favs = self.catalog.search("", favourites_only=True)
        self.assertEqual(favs.total, 1)
        self.catalog.mark_used("a.glow")
        self.catalog.mark_used("a.glow")
        self.assertEqual(self.catalog.recents, ["a.glow"])

    def test_real_catalog_index(self):
        index = EDITOR / "catalog" / "catalog-index.json"
        if not index.exists():
            self.skipTest("catalog index not present")
        catalog = Catalog.from_index_file(index)
        self.assertGreater(len(catalog), 3000)
        result = catalog.search("lens flare")
        self.assertGreater(result.total, 0)
        self.assertIn("flare", result.entries[0].name.lower())
        kinds = catalog.search("", kind="panel")
        self.assertGreater(kinds.total, 0)
        self.assertTrue(all(e.kind == "panel" for e in kinds.entries))
        cats = catalog.categories()
        self.assertEqual(sum(c for _n, c in cats), len(catalog))


class TestPresetApply(unittest.TestCase):
    def test_apply_with_report(self):
        values, report = apply_preset(DEFINITION, "hot")
        self.assertEqual(values["intensity"], 200)      # clamped
        self.assertIn("intensity", report.clamped)
        self.assertEqual(values["mode"], 2)             # "Streak" fixed
        self.assertIn("mode", report.type_fixed)
        self.assertEqual(values["tint"], "#FF8800")
        self.assertEqual(values["ghostCount"], 12)
        self.assertEqual(report.unknown, ["unknownParam"])
        # untouched params keep defaults
        self.assertEqual(values["center"], [0.5, 0.5])

    def test_strength_blending(self):
        current = default_values(DEFINITION)
        current["intensity"] = 0
        values, _ = apply_preset(DEFINITION, "hot", current=current,
                                 strength=0.5)
        self.assertEqual(values["intensity"], 100)      # halfway to 200
        self.assertEqual(values["mode"], 2)             # discrete flips
        values25, _ = apply_preset(DEFINITION, "hot", current=current,
                                   strength=0.25)
        self.assertEqual(values25["mode"], 0)           # not yet flipped

    def test_unknown_preset_and_validation(self):
        with self.assertRaises(KeyError):
            apply_preset(DEFINITION, "nope")
        problems = validate_values(DEFINITION,
                                   {"intensity": 500, "bogus": 1,
                                    "mode": "x"})
        self.assertEqual(len(problems), 3)

    def test_coerce_types(self):
        self.assertEqual(coerce_value(
            {"id": "x", "type": "float", "min": 0, "max": 10,
             "step": 0.5}, 3.3)[0], 3.5)
        self.assertEqual(coerce_value(
            {"id": "c", "type": "color"}, [1, 0.5, 0])[0], "#FF8000")
        self.assertEqual(coerce_value(
            {"id": "p", "type": "point", "min": 0, "max": 1},
            [1.4, -0.2])[0], [1.0, 0.0])
        with self.assertRaises(ValueError):
            coerce_value({"id": "x", "type": "float"}, "high")


class TestParamUiSchema(unittest.TestCase):
    def test_sections_from_gates(self):
        schema = param_ui_schema(DEFINITION)
        titles = [s["title"] for s in schema["sections"]]
        self.assertEqual(titles, ["Main", "Ghosts"])
        main, ghosts = schema["sections"]
        self.assertTrue(main["expanded"])
        self.assertFalse(ghosts["expanded"])       # switch default off
        self.assertEqual(ghosts["gate"]["id"], "v3ShowGhosts")
        main_ids = [c["id"] for c in main["controls"]]
        self.assertNotIn("v3ShowGhosts", main_ids)  # consumed as header
        self.assertIn("matte", main_ids)
        controls = {c["id"]: c for s in schema["sections"]
                    for c in s["controls"]}
        self.assertEqual(controls["intensity"]["control"], "slider")
        self.assertEqual(controls["mode"]["control"], "segmented")
        self.assertEqual(controls["matte"]["control"], "layer_picker")
        self.assertFalse(controls["ghostCount"]["visible"])
        self.assertEqual(schema["visible_count"],
                         schema["control_count"] - 2)

    def test_gate_on_makes_controls_visible(self):
        schema = param_ui_schema(DEFINITION, {"v3ShowGhosts": True})
        ghosts = schema["sections"][1]
        self.assertTrue(ghosts["expanded"])
        self.assertTrue(all(c["visible"] for c in ghosts["controls"]))

    def test_in_panel_search(self):
        schema = param_ui_schema(DEFINITION, query="ghost")
        ids = [c["id"] for s in schema["sections"]
               for c in s["controls"]]
        self.assertEqual(sorted(ids), ["ghostCount", "ghostTint"])
        self.assertTrue(all(s["expanded"] for s in schema["sections"]
                            if s["controls"]))

    def test_real_definition_schema(self):
        converted = EDITOR / "converted"
        sample = next((p for p in sorted(converted.glob("*.json"))
                       if p.name not in ("index.json",
                                         "failures.json")), None)
        if sample is None:
            self.skipTest("no converted definitions")
        definition = json.loads(sample.read_text())
        schema = param_ui_schema(definition)
        # every param is either a control or a section gate: none lost
        gates = sum(1 for s in schema["sections"] if s["gate"])
        self.assertEqual(schema["control_count"] + gates,
                         schema["param_count"])
        self.assertGreater(schema["control_count"], 0)


if __name__ == "__main__":
    unittest.main()
