"""Makes a plugin.json fit the rules AUREA 1.2.5 checks when it reads a plugin; a plugin that breaks one is refused as a whole.

- visible_if: the parameter it looks at has to be always visible itself, and "equals" has to be a value that parameter can have.
- presets: a value for a point has to be between -1 and 2 on both axes; a number has to be inside min and max after AUREA
  has rounded those two to 32 bits, so 0.1 is refused where min is 0.1.
"""
import struct

LOW, HIGH = -1, 2


def single(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def repair(m):
    """Changes the manifest in place and returns what was done."""
    done, params = [], {p["id"]: p for p in m.get("params", []) if isinstance(p, dict) and "id" in p}
    for p in params.values():
        v = p.get("visible_if")
        if not v:
            continue
        c = params.get(v.get("param"))
        eq = v.get("equals")
        kind = c and c.get("type")
        fits = (kind == "bool" and isinstance(eq, bool)) or (kind == "enum" and isinstance(eq, int) and not isinstance(eq, bool) and 0 <= eq < len(c.get("options", [])))
        if not fits:
            del p["visible_if"]
            done.append(f"{p['id']}: always visible, its condition could never be true")
    for p in params.values():
        c = p.get("visible_if", {}).get("param")
        if c and params[c].pop("visible_if", None):
            done.append(f"{c}: always visible, other parameters depend on it")
    for s in m.get("presets", []):
        for k, v in list(s.get("set", {}).items()):
            p = params.get(k, {})
            if p.get("type") in ("float", "int", "angle") and isinstance(v, (int, float)):
                w = min(max(v, single(p["min"])) if "min" in p else v, single(p["max"]) if "max" in p else v)
                if w != v:
                    s["set"][k] = w
                    done.append(f"preset {s.get('id')}: {k} rounded into its range")
            elif p.get("type") == "point" and not all(LOW <= x <= HIGH for x in v):
                del s["set"][k]
                done.append(f"preset {s.get('id')}: {k} keeps its value")
    return done
