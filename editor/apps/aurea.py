"""AUREA feature core (original implementation, no app source).

The plugin catalog itself (3,126 entries in ``editor/catalog/``) and
the host browser patch already exist; this module is the reusable
logic layer over that data:

* **Catalog search/filter** — token-prefix search with relevance
  ranking (exact name > name prefix > token prefix > substring),
  kind/category/vendor/status filters, facet counts, pagination, and
  favourites/recents boosting.  Works on the real
  ``catalog-index.json`` entries.
* **Preset application** — apply a preset's values onto current
  parameter values with per-type coercion, range clamping, choice
  validation and an explicit report (applied / clamped / unknown /
  type-fixed).  Supports partial-strength blending (numeric lerp,
  colour lerp, discrete types switch at 0.5) and reset-to-defaults.
* **Parameter UI schema generation** — turns a definition's raw
  parameter list into a host-renderable schema: sections derived from
  the ``when`` visibility gates (the section switches that gate other
  params become section headers), control type per parameter type,
  visibility evaluation against current values, in-panel search, and
  a sensible default expansion (main section open, gated sections
  collapsed) so 100+-parameter effects stay usable.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

# ------------------------------------------------------------ catalog search

_TOKEN = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


@dataclass
class CatalogEntry:
    id: str
    name: str
    kind: str = "shader"
    category: str = ""
    vendor: str = ""
    status: str = "available"
    params: int = 0
    presets: int = 0
    passes: int = 1
    file: str = ""
    search: str = ""
    names: dict[str, str] = field(default_factory=dict)  # localised

    @classmethod
    def from_dict(cls, d: dict) -> "CatalogEntry":
        raw_name = d.get("name", d["id"])
        # audio entries carry localised names {"en": ..., "pt-BR": ...}
        if isinstance(raw_name, dict):
            names = {str(k): str(v) for k, v in raw_name.items()}
            name = names.get("en") or next(iter(names.values()), d["id"])
        else:
            names, name = {}, str(raw_name)
        return cls(id=d["id"], name=name, names=names,
                   kind=d.get("kind", "shader"),
                   category=d.get("category", ""),
                   vendor=d.get("vendor", ""),
                   status=d.get("status", "available"),
                   params=int(d.get("params", 0)),
                   presets=int(d.get("presets", 0)),
                   passes=int(d.get("passes", 1)),
                   file=d.get("file", ""), search=d.get("search", ""))

    @property
    def search_tokens(self) -> list[str]:
        base = self.search or " ".join(
            [self.name, self.category, self.vendor, self.kind, self.id])
        return tokens(base) + tokens(" ".join(self.names.values()))


@dataclass
class SearchResult:
    entries: list[CatalogEntry]
    total: int
    page: int
    pages: int
    facets: dict[str, dict[str, int]]


class Catalog:
    def __init__(self, entries: Iterable[CatalogEntry]):
        self.entries = list(entries)
        self._by_id = {e.id: e for e in self.entries}
        self._tokens = {e.id: e.search_tokens for e in self.entries}
        self.favourites: set[str] = set()
        self.recents: list[str] = []      # most recent first

    @classmethod
    def from_index_file(cls, path: str | Path) -> "Catalog":
        data = json.loads(Path(path).read_text())
        return cls(CatalogEntry.from_dict(e) for e in data["entries"])

    @classmethod
    def from_dicts(cls, dicts: Iterable[dict]) -> "Catalog":
        return cls(CatalogEntry.from_dict(d) for d in dicts)

    def __len__(self) -> int:
        return len(self.entries)

    def get(self, entry_id: str) -> CatalogEntry | None:
        return self._by_id.get(entry_id)

    # -- user state ---------------------------------------------------
    def set_favourite(self, entry_id: str, fav: bool = True) -> None:
        if entry_id not in self._by_id:
            raise KeyError(entry_id)
        (self.favourites.add if fav else
         self.favourites.discard)(entry_id)

    def mark_used(self, entry_id: str) -> None:
        if entry_id not in self._by_id:
            raise KeyError(entry_id)
        if entry_id in self.recents:
            self.recents.remove(entry_id)
        self.recents.insert(0, entry_id)
        del self.recents[50:]

    # -- search -------------------------------------------------------
    def _score(self, entry: CatalogEntry, query: str,
               qtokens: list[str]) -> float | None:
        """Relevance score, or None if the entry does not match.

        Every query token must prefix-match some entry token (so
        "lens fl" finds Lens Flare), except a full-query substring of
        the name also matches.  Ranking favours exact/prefix names,
        then favourites and recency.
        """
        if not qtokens:
            score = 0.0
        else:
            etokens = self._tokens[entry.id]
            name_l = entry.name.lower()
            if query == name_l:
                score = 100.0
            elif name_l.startswith(query):
                score = 80.0
            elif all(any(et.startswith(qt) for et in etokens)
                     for qt in qtokens):
                score = 60.0
                # bonus when tokens hit the name itself, in order
                name_tokens = tokens(entry.name)
                hits = sum(1 for qt in qtokens
                           if any(nt.startswith(qt)
                                  for nt in name_tokens))
                score += 5.0 * hits
            elif query in name_l:
                score = 40.0
            else:
                return None
        if entry.id in self.favourites:
            score += 10.0
        if entry.id in self.recents:
            score += max(0.0, 8.0 - self.recents.index(entry.id) * 0.2)
        if entry.status != "available":
            score -= 5.0
        return score

    def search(self, query: str = "", kind: str | None = None,
               category: str | None = None, vendor: str | None = None,
               status: str | None = None,
               min_presets: int = 0, favourites_only: bool = False,
               page: int = 0, page_size: int = 50,
               sort: str = "relevance") -> SearchResult:
        if page_size < 1 or page < 0:
            raise ValueError("page >= 0 and page_size >= 1 required")
        query = query.strip().lower()
        qtokens = tokens(query)
        matched: list[tuple[float, CatalogEntry]] = []
        for entry in self.entries:
            if kind and entry.kind != kind:
                continue
            if category and entry.category != category:
                continue
            if vendor and entry.vendor != vendor:
                continue
            if status and entry.status != status:
                continue
            if entry.presets < min_presets:
                continue
            if favourites_only and entry.id not in self.favourites:
                continue
            score = self._score(entry, query, qtokens)
            if score is not None:
                matched.append((score, entry))
        if sort == "relevance":
            matched.sort(key=lambda se: (-se[0], se[1].name.lower()))
        elif sort == "name":
            matched.sort(key=lambda se: se[1].name.lower())
        elif sort == "presets":
            matched.sort(key=lambda se: (-se[1].presets,
                                         se[1].name.lower()))
        elif sort == "params":
            matched.sort(key=lambda se: (-se[1].params,
                                         se[1].name.lower()))
        else:
            raise ValueError(f"unknown sort {sort!r}")
        facets: dict[str, dict[str, int]] = {"kind": {}, "category": {},
                                             "vendor": {}, "status": {}}
        for _score, entry in matched:
            for facet in facets:
                key = getattr(entry, facet)
                facets[facet][key] = facets[facet].get(key, 0) + 1
        total = len(matched)
        pages = max(1, math.ceil(total / page_size))
        page = min(page, pages - 1)
        start = page * page_size
        return SearchResult(
            entries=[e for _s, e in matched[start:start + page_size]],
            total=total, page=page, pages=pages, facets=facets)

    def categories(self, kind: str | None = None) -> list[tuple[str, int]]:
        counts: dict[str, int] = {}
        for e in self.entries:
            if kind is None or e.kind == kind:
                counts[e.category] = counts.get(e.category, 0) + 1
        return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


# ------------------------------------------------------- parameter values

_HEX = re.compile(r"^#([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$")


def parse_color(value: Any) -> tuple[float, float, float, float] | None:
    if isinstance(value, str):
        m = _HEX.match(value.strip())
        if not m:
            return None
        h = m.group(1)
        rgb = tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
        alpha = int(m.group(2), 16) / 255 if m.group(2) else 1.0
        return rgb + (alpha,)  # type: ignore
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        vals = [float(v) for v in value[:4]]
        if len(vals) == 3:
            vals.append(1.0)
        return tuple(min(1.0, max(0.0, v)) for v in vals)  # type: ignore
    return None


def format_color(rgba: tuple[float, float, float, float]) -> str:
    r, g, b, a = (round(min(1.0, max(0.0, c)) * 255) for c in rgba)
    base = f"#{r:02X}{g:02X}{b:02X}"
    return base if a == 255 else base + f"{a:02X}"


def default_values(definition: dict) -> dict[str, Any]:
    return {p["id"]: p.get("default") for p in definition.get("params", [])
            if "default" in p}


def coerce_value(param: dict, value: Any) -> tuple[Any, str | None]:
    """Coerce one value to a parameter's type/range.

    Returns ``(value, note)`` where note is None when the value was
    already valid, else a short reason ("clamped", "type-fixed", …).
    Raises ValueError only when the value is unusable.
    """
    ptype = param.get("type", "float")
    if ptype == "float":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{param['id']}: not a number")
        v = float(value)
        lo, hi = param.get("min"), param.get("max")
        clamped = v
        if lo is not None:
            clamped = max(float(lo), clamped)
        if hi is not None:
            clamped = min(float(hi), clamped)
        step = param.get("step")
        if step:
            base = float(lo) if lo is not None else 0.0
            clamped = base + round((clamped - base) / step) * step
            clamped = round(clamped, 10)
            if lo is not None:
                clamped = max(float(lo), clamped)
            if hi is not None:
                clamped = min(float(hi), clamped)
        return clamped, ("clamped" if clamped != v else None)
    if ptype == "switch":
        if isinstance(value, bool):
            return value, None
        if isinstance(value, (int, float)):
            return bool(value), "type-fixed"
        raise ValueError(f"{param['id']}: not a boolean")
    if ptype == "choice":
        options = param.get("options", [])
        if isinstance(value, str) and value in options:
            return options.index(value), "type-fixed"
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{param['id']}: not a choice index")
        idx = int(value)
        if not 0 <= idx < max(1, len(options)):
            clamped = min(max(0, idx), max(0, len(options) - 1))
            return clamped, "clamped"
        return idx, None
    if ptype == "color":
        rgba = parse_color(value)
        if rgba is None:
            raise ValueError(f"{param['id']}: not a colour")
        formatted = format_color(rgba)
        return formatted, (None if formatted == value else "type-fixed")
    if ptype == "point":
        if not isinstance(value, (list, tuple)) or len(value) < 2:
            raise ValueError(f"{param['id']}: not a point")
        lo = float(param.get("min", 0.0))
        hi = float(param.get("max", 1.0))
        pt = [min(hi, max(lo, float(value[0]))),
              min(hi, max(lo, float(value[1])))]
        note = "clamped" if pt != [float(value[0]),
                                   float(value[1])] else None
        return pt, note
    # layer / layerImage / curve / gradient: opaque host values,
    # passed through untouched (the host owns their editors)
    return value, None


@dataclass
class PresetReport:
    preset_id: str
    applied: list[str] = field(default_factory=list)
    clamped: list[str] = field(default_factory=list)
    type_fixed: list[str] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    strength: float = 1.0


def _blend_value(param: dict, current: Any, target: Any,
                 strength: float) -> Any:
    ptype = param.get("type", "float")
    if ptype == "float" and isinstance(current, (int, float)):
        return current + (target - current) * strength
    if ptype == "color":
        c0, c1 = parse_color(current), parse_color(target)
        if c0 and c1:
            return format_color(tuple(
                a + (b - a) * strength for a, b in zip(c0, c1)))  # type: ignore
    if ptype == "point" and isinstance(current, (list, tuple)):
        return [a + (b - a) * strength
                for a, b in zip(current, target)]
    return target if strength >= 0.5 else current


def apply_preset(definition: dict, preset_id: str,
                 current: dict[str, Any] | None = None,
                 strength: float = 1.0
                 ) -> tuple[dict[str, Any], PresetReport]:
    """Apply a preset onto current values (defaults when omitted).

    Nothing is silently dropped: unknown preset keys, clamped values
    and type fixes are all named in the report.  ``strength`` blends
    toward the preset instead of snapping to it.
    """
    if not 0.0 <= strength <= 1.0:
        raise ValueError("strength must be 0..1")
    preset = next((p for p in definition.get("presets", [])
                   if p.get("id") == preset_id), None)
    if preset is None:
        raise KeyError(f"no preset {preset_id!r} in "
                       f"{definition.get('id', '?')}")
    params = {p["id"]: p for p in definition.get("params", [])}
    values = dict(default_values(definition))
    if current:
        values.update(current)
    report = PresetReport(preset_id=preset_id, strength=strength)
    for key, raw in preset.get("values", {}).items():
        param = params.get(key)
        if param is None:
            report.unknown.append(key)
            continue
        try:
            coerced, note = coerce_value(param, raw)
        except ValueError:
            report.rejected.append(key)
            continue
        if note == "clamped":
            report.clamped.append(key)
        elif note == "type-fixed":
            report.type_fixed.append(key)
        if strength < 1.0 and key in values:
            blended = _blend_value(param, values[key], coerced, strength)
            coerced, _ = coerce_value(param, blended)
        values[key] = coerced
        report.applied.append(key)
    return values, report


def validate_values(definition: dict,
                    values: dict[str, Any]) -> list[str]:
    """Problems with a value set (missing defaults are not problems)."""
    problems = []
    params = {p["id"]: p for p in definition.get("params", [])}
    for key, value in values.items():
        param = params.get(key)
        if param is None:
            problems.append(f"unknown parameter {key!r}")
            continue
        try:
            _v, note = coerce_value(param, value)
            if note == "clamped":
                problems.append(f"{key}: value {value!r} out of range")
        except ValueError as exc:
            problems.append(str(exc))
    return problems


# --------------------------------------------------------- parameter UI schema

CONTROL_TYPES = {
    "float": "slider", "switch": "toggle", "choice": "segmented",
    "color": "color_well", "point": "point_pad",
    "layerImage": "layer_picker", "layer": "layer_picker",
    "curve": "curve_editor", "gradient": "gradient_editor",
}

# section-gate switch ids seen in definitions look like v3ShowColor,
# o4ShowGeom, extShowSection: strip the prefix/suffix for a title.
_GATE_RE = re.compile(r"^(?:v\d+|o\d+|ext)?[Ss]how(.+)$")


def _section_title(gate_id: str, gate_label: str) -> str:
    label = gate_label.strip()
    for prefix in ("Show: ", "Show ", "show: ", "show "):
        if label.startswith(prefix):
            label = label[len(prefix):]
            break
    if label and label.lower() not in ("section", "advanced"):
        return label
    m = _GATE_RE.match(gate_id)
    if m:
        words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", m.group(1))
        return words.strip() or "Advanced"
    return "Advanced"


def _is_visible(param: dict, values: dict[str, Any]) -> bool:
    """Evaluate a param's ``when`` gate: every listed gate must hold a
    value in its allowed list (switch True counts as 1)."""
    when = param.get("when")
    if not when:
        return True
    for gate_id, allowed in when.items():
        value = values.get(gate_id)
        if isinstance(value, bool):
            value = 1 if value else 0
        if value not in allowed:
            return False
    return True


def param_ui_schema(definition: dict,
                    values: dict[str, Any] | None = None,
                    query: str = "") -> dict:
    """Build a renderable parameter-panel schema from a definition.

    Sections: ungated params form the always-open "Main" section;
    each ``when`` gate becomes a section headed by its switch param
    (which is consumed as the header, not repeated as a control).
    With ``query``, only matching controls are returned (sections
    auto-expanded) — the in-panel search a 150-param effect needs.
    Visibility is evaluated against ``values`` (defaults merged in),
    so flipping a section switch in the host re-renders correctly.
    """
    params = definition.get("params", [])
    merged = dict(default_values(definition))
    if values:
        merged.update(values)
    by_id = {p["id"]: p for p in params}

    gate_ids: list[str] = []
    for p in params:
        for gate_id in (p.get("when") or {}):
            if gate_id not in gate_ids and gate_id in by_id:
                gate_ids.append(gate_id)
    gate_set = set(gate_ids)

    def control(p: dict) -> dict:
        c: dict[str, Any] = {
            "id": p["id"], "label": p.get("label", p["id"]),
            "type": p.get("type", "float"),
            "control": CONTROL_TYPES.get(p.get("type", "float"),
                                         "slider"),
            "value": merged.get(p["id"], p.get("default")),
            "visible": _is_visible(p, merged),
        }
        for key in ("min", "max", "step", "options", "unit", "accept"):
            if key in p:
                c[key] = p[key]
        return c

    query_l = query.strip().lower()

    def matches(p: dict) -> bool:
        return not query_l or query_l in p.get("label", "").lower() \
            or query_l in p["id"].lower()

    sections = []
    main = [control(p) for p in params
            if not p.get("when") and p["id"] not in gate_set
            and matches(p)]
    if main or not query_l:
        sections.append({"id": "main", "title": "Main",
                         "expanded": True, "gate": None,
                         "controls": main})
    for gate_id in gate_ids:
        gate = by_id[gate_id]
        members = [p for p in params
                   if gate_id in (p.get("when") or {})
                   and p["id"] not in gate_set and matches(p)]
        if query_l and not members:
            continue
        gate_value = merged.get(gate_id, gate.get("default"))
        sections.append({
            "id": gate_id,
            "title": _section_title(gate_id, gate.get("label", "")),
            "expanded": bool(gate_value) or bool(query_l),
            "gate": {"id": gate_id, "label": gate.get("label", gate_id),
                     "value": bool(gate_value)},
            "controls": [control(p) for p in members],
        })
    # params gated by an unknown gate (not a param): keep them visible
    # in an "Advanced" section rather than dropping them.
    orphaned = [control(p) for p in params
                if p.get("when") and not (set(p["when"]) & gate_set)
                and p["id"] not in gate_set and matches(p)]
    if orphaned:
        sections.append({"id": "advanced", "title": "Advanced",
                         "expanded": bool(query_l), "gate": None,
                         "controls": orphaned})
    total = sum(len(s["controls"]) for s in sections)
    visible = sum(1 for s in sections for c in s["controls"]
                  if c["visible"])
    return {"effect_id": definition.get("id", ""),
            "name": definition.get("name", ""),
            "sections": sections,
            "control_count": total, "visible_count": visible,
            "param_count": len(params)}
