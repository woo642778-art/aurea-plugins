"""True-Motion-character effect inventory over the catalog (Group D).

Honesty constraint: the catalog (3,126 entries) contains NO entry
attributable to True Motion (no vendor/category/name match; the one
"mushroom" hit is Blace "I Ate Mushrooms"). True Motion's source is
unavailable, so its exclusive effects cannot be enumerated from the
original. What CAN be done exhaustively: classify every catalog entry
by the character areas True Motion is known for (native particles,
audio animation, colour grading, plugin tools -- see
editor/docs/TRUE_MOTION.md) plus adjacent motion-graphics areas, so
coverage/gaps per area are visible and every entry is accounted for
exactly once as a primary class (secondary tags may repeat).

Classification is keyword-based over name+search+category+kind and is
therefore approximate; counts are a coverage map, not provenance.
"""
from __future__ import annotations
import json, re
from collections import Counter

# Ordered: first match wins as primary class. Patterns match whole
# tokens in name/search/category (lowercased).
RULES = [
    ("particle", r"particle|particles|foam|bubbles|snow|rain|confetti|sparks|embers|dust|smoke|fire|flame|stardust|plexus|trail|trails"),
    ("audio-reactive", r"audio|spectrum|waveform|beat|frequency|freq|sound|music|equalizer|visualizer"),
    ("color-grading", r"color|colour|grade|grading|lut|curves|levels|hue|saturation|tint|temperature|white balance|filmconvert|dehancer|look|vignette|grain|halftone|duotone|posterize|channel mixer|selective|monochrome|tritone|film stocks|film process|contrast|diffusion|chromatic|aberration|channel|rgb|broadcast|sdr|hdr|skin|beauty"),
    ("glow-light-flare", r"glow|flare|light|lights|bloom|shine|rays|streak|star|stars|sparkle|glint|halo|leak|leaks|optical"),
    ("distortion-warp", r"warp|distort|displace|displacement|bulge|twirl|ripple|wave|liquify|mesh|bend|curl|twist|fisheye|lens|optics|refraction|glitch|pixel sort|mosaic|kaleida|mirror|tile|kaleido|datamosh|pixel|edges|emboss|transform|perspective|corner pin|rolling|waves"),
    ("blur-sharpen", r"blur|sharpen|defocus|bokeh|denoise|noise reduction|upscale|detail"),
    ("keying-matte", r"key|keyer|matte|chroma|spill|mask|roto|rotoscope|extract|alpha|silhouette|background removal|sky replacement"),
    ("tracking-3d-camera", r"track|tracking|3d|camera|depth|parallax|model|extrude|bevel|environment|reflection|shadow"),
    ("text-title", r"text|title|type|typography|subtitle|caption|kinetic|letter|font"),
    ("transition", r"transition|wipe|dissolve|slide|zoom|swish|whip|morph|cut|roll|spin|flip|page|blinds|iris|gradient wipe"),
    ("generate-shape-pattern", r"generate|gradient|ramp|checkerboard|cell|fractal|noise|pattern|grid|lines|shapes|stroke|paint|brush|scribble|fill|solid|voronoi|hex"),
    ("time-motion", r"time|slow|speed|ramp time|echo|strobe|frame|motion blur|stabiliz|warp stabilizer|retime|freeze"),
    ("rig-character", r"bones|bone|rig|puppet|character|limber|pose|joint|ik|morph"),
    ("stylize", r"cartoon|sketch|pencil|paint effect|poster|threshold|invert|find edges|emboss|glass|metal|chrome|neon|electric|lightning|aurora|atmosphere|night|retro|crt|dither|texture|paper"),
    ("plugin-tool-panel", r"script|extension|panel|tool|tools|manager|browser|preset|template|import|export|downloader|library"),
]
_COMPILED = [(name, re.compile(r"\b(?:" + pat + r")\b")) for name, pat in RULES]

def _name(entry):
    n = entry.get("name")
    return n.get("en") or next(iter(n.values()), "") if isinstance(n, dict) else n

def classify(entry: dict) -> dict:
    text = re.sub(r"[_+./\-]+", " ", " ".join(
        [str(_name(entry) or "")] +
        [str(entry.get(k, "")) for k in
         ("search", "category", "vendor")]).lower())
    tags = [name for name, rx in _COMPILED if rx.search(text)]
    if entry.get("kind") == "audio" and "audio-reactive" not in tags:
        tags.insert(0, "audio-reactive")
    if entry.get("kind") == "panel" and "plugin-tool-panel" not in tags:
        tags.append("plugin-tool-panel")
    return {"id": entry["id"], "name": _name(entry),
            "category": entry.get("category"), "kind": entry.get("kind"),
            "vendor": entry.get("vendor"),
            "primary": tags[0] if tags else "other", "tags": tags}

def build_inventory(catalog: dict) -> dict:
    entries = [classify(e) for e in catalog["entries"]]
    primary = Counter(e["primary"] for e in entries)
    tagged = Counter(t for e in entries for t in e["tags"])
    tm_hits = [e["id"] for e in catalog["entries"]
               if re.search(r"true ?motion|mushroom65",
                            json.dumps(e).lower())]
    return {
        "catalogTotal": len(entries),
        "trueMotionAttributableEntries": tm_hits,
        "note": "No True Motion source/catalog entries available; this is "
                "a character-area coverage classification of the existing "
                "catalog, not a list of True Motion originals.",
        "primaryCounts": dict(sorted(primary.items(), key=lambda kv: -kv[1])),
        "tagCounts": dict(sorted(tagged.items(), key=lambda kv: -kv[1])),
        "entries": entries,
    }

def render_markdown(inv: dict) -> str:
    lines = ["# True Motion 성격 이펙트 인벤토리 (Group D)", "",
             f"- 카탈로그 전수: {inv['catalogTotal']}개 (전부 1차 분류됨)",
             f"- True Motion 출처로 귀속 가능한 항목: "
             f"{len(inv['trueMotionAttributableEntries'])}개 "
             f"(소스 없음 — 원본 전용 이펙트 열거 불가, 성격 영역 커버리지 맵임)",
             "- other: 이름/검색어만으로 영역 판정 불가한 항목(벤더 고유명 등). "
             "전수 목록은 JSON 참조.",
             "", "| 1차 분류 | 개수 | 태그 총계(중복 포함) |", "|---|---:|---:|"]
    for name, n in inv["primaryCounts"].items():
        lines.append(f"| {name} | {n} | {inv['tagCounts'].get(name, 0)} |")
    lines += ["", "영역별 대표 항목 (최대 15개):", ""]
    for name in inv["primaryCounts"]:
        names = [e["name"] for e in inv["entries"] if e["primary"] == name][:15]
        lines.append(f"- **{name}**: " + ", ".join(names))
    return "\n".join(lines) + "\n"

if __name__ == "__main__":
    import pathlib, sys
    root = pathlib.Path(__file__).resolve().parents[2]
    catalog = json.loads((root / "catalog/catalog-index.json").read_text())
    inv = build_inventory(catalog)
    out = pathlib.Path(__file__).parent / "inventory"
    out.mkdir(exist_ok=True)
    (out / "true-motion-character-inventory.json").write_text(
        json.dumps(inv, ensure_ascii=False, indent=1))
    (out / "true-motion-character-inventory.md").write_text(render_markdown(inv))
    print(inv["catalogTotal"], inv["primaryCounts"],
          "tm:", inv["trueMotionAttributableEntries"])
