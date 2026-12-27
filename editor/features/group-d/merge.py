"""3-way project merge (Group D, original impl).

Project schema (host-agnostic JSON):
  {id, name, settings:{...},
   layers:[{id, name, props:{...},
            keyframes:{prop:[{id?, time, value, easing?}]},
            effects:[{id, effectId, params:{...}}]}]}

Merge rules, recursively:
- dicts merge key-wise; scalars/lists-of-scalars: one side changed ->
  take it; both changed identically -> take it; both changed
  differently -> conflict.
- id-keyed lists (layers, effects, keyframes) merge by identity
  (keyframe identity = id, else "prop@time"): additions from either
  side are kept, deletions apply unless the other side modified the
  item (delete-vs-modify conflict), matched items merge recursively.
- layer order: if only one side reordered, take that order (new
  layers appended in their side's relative order); if both reordered
  differently -> order conflict.

Policies: "ours" / "theirs" auto-resolve conflicts to that side;
"manual" (default) keeps OURS in the result but marks the conflict
unresolved so the UI must ask. Every conflict is reported either way:
{path, kind, base, ours, theirs, resolution}.
"""
from __future__ import annotations
import copy

MISSING = object()

def _eq(a, b): return a is b or (a is not MISSING and b is not MISSING and a == b)

class Merger:
    def __init__(self, policy="manual"):
        if policy not in ("manual", "ours", "theirs"):
            raise ValueError(policy)
        self.policy = policy
        self.conflicts = []

    def conflict(self, path, kind, base, ours, theirs):
        if self.policy == "theirs":
            chosen, res = theirs, "theirs"
        elif self.policy == "ours":
            chosen, res = ours, "ours"
        else:
            chosen, res = ours, "unresolved(kept ours)"
        self.conflicts.append({
            "path": path, "kind": kind,
            "base": None if base is MISSING else copy.deepcopy(base),
            "ours": None if ours is MISSING else copy.deepcopy(ours),
            "theirs": None if theirs is MISSING else copy.deepcopy(theirs),
            "resolution": res})
        return chosen

    def merge(self, path, base, ours, theirs):
        if _eq(ours, theirs): return copy.deepcopy(ours)
        if _eq(base, ours): return copy.deepcopy(theirs)
        if _eq(base, theirs): return copy.deepcopy(ours)
        if all(isinstance(x, dict) for x in (base, ours, theirs)):
            return self.merge_dict(path, base, ours, theirs)
        if all(isinstance(x, list) for x in (base, ours, theirs)) and \
                all(isinstance(i, dict) and "id" in i
                    for x in (base, ours, theirs) for i in x):
            return self.merge_id_list(path, base, ours, theirs,
                                      key=lambda i: i["id"])
        return copy.deepcopy(self.conflict(path, "value", base, ours, theirs))

    def merge_dict(self, path, base, ours, theirs):
        out = {}
        for k in sorted(set(base) | set(ours) | set(theirs)):
            b, o, t = base.get(k, MISSING), ours.get(k, MISSING), theirs.get(k, MISSING)
            if k == "keyframes" and all(isinstance(x, dict) for x in (b, o, t) if x is not MISSING):
                out[k] = self.merge_keyframes(f"{path}.keyframes",
                                              b if b is not MISSING else {},
                                              o if o is not MISSING else {},
                                              t if t is not MISSING else {})
                continue
            if o is MISSING or t is MISSING:
                if b is MISSING:  # added on one side only
                    out[k] = copy.deepcopy(o if t is MISSING else t); continue
                # deleted on one side
                if _eq(b, o) or _eq(b, t):
                    continue  # other side untouched -> deletion stands
                chosen = self.conflict(f"{path}.{k}", "delete-vs-modify", b, o, t)
                if chosen is not MISSING: out[k] = copy.deepcopy(chosen)
                continue
            out[k] = self.merge(f"{path}.{k}", b, o, t) if b is not MISSING \
                else self.merge_added(f"{path}.{k}", o, t)
        return out

    def merge_added(self, path, ours, theirs):
        """Key added on both sides (possibly with different values)."""
        if ours == theirs:
            return copy.deepcopy(ours)
        if isinstance(ours, dict) and isinstance(theirs, dict):
            return self.merge_dict(path, {}, ours, theirs)
        return copy.deepcopy(self.conflict(path, "both-added", MISSING, ours, theirs))

    def merge_keyframes(self, path, base, ours, theirs):
        out = {}
        for prop in sorted(set(base) | set(ours) | set(theirs)):
            key = lambda kf, p=prop: kf.get("id") or f"{p}@{kf.get('time')}"
            merged = self.merge_id_list(f"{path}.{prop}", base.get(prop, []),
                                        ours.get(prop, []), theirs.get(prop, []),
                                        key=key)
            if merged: out[prop] = sorted(merged, key=lambda kf: kf.get("time", 0))
        return out

    def merge_id_list(self, path, base, ours, theirs, key):
        bmap = {key(i): i for i in base}
        omap = {key(i): i for i in ours}
        tmap = {key(i): i for i in theirs}
        items = {}
        for k in set(bmap) | set(omap) | set(tmap):
            b, o, t = bmap.get(k, MISSING), omap.get(k, MISSING), tmap.get(k, MISSING)
            p = f"{path}[{k}]"
            if b is MISSING:  # added on one or both sides
                items[k] = copy.deepcopy(o) if t is MISSING else \
                    copy.deepcopy(t) if o is MISSING else \
                    self.merge_added(p, o, t)
            elif o is MISSING or t is MISSING:  # deleted on a side
                survivor = t if o is MISSING else o
                if _eq(b, survivor):
                    continue
                chosen = self.conflict(p, "delete-vs-modify", b, o, t)
                if chosen is not MISSING: items[k] = copy.deepcopy(chosen)
            else:
                items[k] = self.merge(p, b, o, t)
        order = self.merge_order(path, [key(i) for i in base],
                                 [key(i) for i in ours], [key(i) for i in theirs],
                                 set(items))
        return [items[k] for k in order]

    def merge_order(self, path, base, ours, theirs, keep):
        def rel(seq): return [k for k in seq if k in keep]
        b, o, t = rel(base), rel(ours), rel(theirs)
        common = [k for k in b if k in o and k in t]
        o_rel = [k for k in o if k in common]
        t_rel = [k for k in t if k in common]
        if o_rel == t_rel:
            primary = o
        elif o_rel == common:
            primary = t
        elif t_rel == common:
            primary = o
        else:
            self.conflict(path, "order", base, ours, theirs)
            primary = t if self.policy == "theirs" else o
        result = [k for k in primary if k in keep]
        for k in o + t:  # additions missing from primary, in side order
            if k in keep and k not in result: result.append(k)
        return result

def three_way_merge(base: dict, ours: dict, theirs: dict,
                    policy: str = "manual") -> dict:
    """Returns {project, conflicts, clean}."""
    m = Merger(policy)
    project = m.merge("$", base, ours, theirs)
    return {"project": project, "conflicts": m.conflicts,
            "clean": not m.conflicts}
