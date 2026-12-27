# ml_mapping.py -- batch 2 (AI) effect -> model mapping and x-compat.ml
# metadata builder. Shared by convert.py (catalog conversion keeps the
# metadata) and apply_ml_metadata.py (attaches it to existing converted
# files and to the reintroduced Topaz/Roto Brush conversions).
#
# Scope (editor/batches/next-batches.md ch.2): 37 catalogue effects whose
# ML name was a classical-CV stand-in, plus 22 removed effects reintroduced
# (Topaz 21 + Roto Brush). Models come only from editor/models/models.json
# (licence-checked candidates). Effects with no suitable licensed model
# are mapped explicitly as shader-only instead of being silently dropped.
#
# Metadata contract (x-compat.ml), consumed by host patch 0004:
#   {"version": 1, "status": "interface-only"|"shader-only",
#    "fallback": "classical-shader", "passes": [MlPass], "note": str}
#   MlPass = {"target": buffer name shader passes may sample,
#             "model": models.json id, "task": str,
#             "inputs": {model input name -> graph source name},
#             "outputs": [{"name","kind": texture|mask|landmarks,...}],
#             "resolution": {...}, "tiling": {...}|None,
#             "cache": {"scope": "frame", "keyParams": [param ids]},
#             "availableUniform": "<target>_available_f"}
# A shader that samples <target> must gate on <target>_available_f and
# keep its classical path for 0; that is what makes the fallback exact.
# Parameter ids/order/enums/presets are never touched by this metadata.

import json
from pathlib import Path

MODELS_JSON = Path(__file__).resolve().parent.parent / "models" / "models.json"

# Per-model pass defaults, keyed by models.json id. Resolution/tiling are
# copied from the manifest so the converted file is self-describing; the
# manifest stays the source of truth (apply script cross-checks).
def _model_defaults():
    manifest = json.loads(MODELS_JSON.read_text())
    out = {}
    for m in manifest["models"]:
        inp = m.get("input") or {}
        resolution = {"policy": "preview-downscale"}
        for key in ("previewMaxLongEdge", "exportMaxLongEdge",
                    "multipleOf", "fixedSize", "letterbox"):
            if key in inp:
                resolution[key] = inp[key]
        out[m["id"]] = {"task": m["task"], "resolution": resolution,
                        "tiling": m.get("tiling"),
                        "output": m.get("output") or {}}
    return out

MODEL_DEFAULTS = _model_defaults()

# (target, model, inputs, output overrides, note)
def _pass(target, model, inputs=None, outputs=None, key_params=(), note=""):
    d = MODEL_DEFAULTS[model]
    if outputs is None:
        o = dict(d["output"])
        o["name"] = target
        outputs = [o]
    p = {"target": target, "model": model, "task": d["task"],
         "inputs": inputs or {"image": "image"},
         "outputs": outputs,
         "resolution": dict(d["resolution"]),
         "tiling": d["tiling"],
         "cache": {"scope": "frame", "keyParams": list(key_params)},
         "availableUniform": f"{target}_available_f"}
    if note:
        p["note"] = note
    return p

def _depth(note=""):
    return [_pass("mlDepth", "depth-anything-v2-small", note=note)]

def _relight_depth():
    return [_pass("mlDepth", "depth-anything-v2-small",
                  note="Normal is derived from depth in the shader pass; "
                       "no separate normal model.")]

def _face():
    return [
        _pass("mlFaceLandmarks", "mediapipe-face-landmarker"),
        _pass("mlFaceMask", "mediapipe-selfie-multiclass",
              note="face-skin/body-skin/hair classes gate skin work."),
    ]

def _landmarks_only():
    return [_pass("mlFaceLandmarks", "mediapipe-face-landmarker")]

# id -> {"group": str, "passes": [...]} or {"group": str, "shaderOnly": why}
EFFECT_ML = {}

def _add(group, ids, passes):
    for i in ids:
        EFFECT_ML[i] = {"group": group, "passes": passes() if callable(passes) else passes}

def _shader_only(group, ids, why):
    for i in ids:
        EFFECT_ML[i] = {"group": group, "shaderOnly": why}

# --- (B) catalogue real-inference conversion, 37 -------------------------
_add("depth", [
    "community.borisfx-continuum.depth-map-ml",          # BCC+ Depth Map ML
    "community.borisfx-continuum.bcc-plus-depth-wipe-ml",  # BCC+ Depth Wipe ML
    "community.baskl.ai-depth-of-field",                 # AI Depth of Field
    "community.blace-plugins.depth-scanner",             # Depth Scanner
    "community.premiere-resolve.resolve-depth-map",      # Resolve Depth Map
], _depth)
_add("depth", [
    "community.baskl.ai-relight",                        # AI Relight
    "community.premiere-resolve.resolve-relight",        # Resolve Relight
], _relight_depth)

_add("face", [
    "community.borisfx-continuum.face-ml",               # BCC+ Face ML
    "community.premiere-resolve.resolve-face-refinement",
    "community.vimager.facepro",                         # FacePro
    "community.borisfx-continuum.beauty-studio-plus",    # BCC+ Beauty Studio
    "community.borisfx-continuum.skin-tone",             # BCC+ Skin Tone
    "community.ignite-pro.pro-skin-retouch",             # Pro Skin Retouch
    "community.newblue.newblue-skin-touch-up",           # Skin Touch Up
    "community.imagenomic.imagenomic-portraiture",       # Portraiture
    "community.digital-anarchy.da-beauty-box",           # Beauty Box
    "community.premiere-resolve.resolve-beauty",         # Resolve Beauty
    "community.premiere-resolve.resolve-ultra-beauty",   # Resolve Ultra Beauty
], _face)
_add("face", ["community.nataworkstudio.face-3d"], _landmarks_only)

_add("matte", ["community.borisfx-continuum.matte-refine-ml"], lambda: [
    _pass("mlMatte", "modnet",
          inputs={"image": "image", "matte": "matteLayer"},
          note="Portrait matting refines the incoming matte; general "
               "subjects fall back to the classical refine.")])
_add("matte", ["community.baskl.quick-matte"], lambda: [
    _pass("mlMatte", "u2net",
          note="Salient-object matte; MODNet is the portrait alternative "
               "if base cut-out comparison favours it.")])
_add("matte", ["community.premiere-resolve.resolve-object-removal"], lambda: [
    _pass("mlInpaint", "lama-big",
          inputs={"image": "image", "mask": "objectMask"},
          note="Mask comes from the effect's mask controls / a MobileSAM "
               "prompt in the host UI; weights licence risk recorded in "
               "editor/models/MODELS.md.")])

_add("restore", ["community.borisfx-continuum.denoise-ml"], lambda: [
    _pass("mlDenoised", "nafnet-width32-denoise")])
_add("restore", ["community.vimager.scaleup",
                 "community.productioncrate.crates-video-upscaler"], lambda: [
    _pass("mlUpscaled", "realesr-general-x4v3")])
_add("restore", ["community.ae-native.detail-preserving-upscale"], lambda: [
    _pass("mlUpscaled", "realesrgan-x4plus")])
_add("restore", ["community.vimager.deepclear",
                 "community.vimager.clearplus"], lambda: [
    _pass("mlDenoised", "nafnet-width32-denoise",
          note="Denoise model feeds the existing enhance/clarity shader.")])
_add("restore", ["community.ae-native.camera-shake-deblur"], lambda: [
    _pass("mlDeblurred", "nafnet-width32-deblur")])
_shader_only("restore", [
    "community.vimager.contrastup",   # ContrastUp
    "community.vimager.colorx",       # ColorX
    "community.vimager.stylex",       # StyleX
], "AI tone/colour/style with no licence-checked candidate model in "
   "editor/models/models.json; classical shader path retained. Revisit "
   "only with a licensed tone/style model.")

_add("relight", [
    "community.borisfx-continuum.relight",               # BCC+ ReLight
    "community.tiffen.tiffen-relight",                   # ReLight
    "community.lxfx.crates-height-relight",              # Crates Height Relight
    "community.raytracing-relight.raytracing-relight",   # Raytracing Relight
], _relight_depth)

_add("temporal", ["community.vimager.speedx"], lambda: [
    _pass("mlInterpolated", "practical-rife-4.25",
          inputs={"first": "aurea_history", "second": "image", "t": "speedRatio"},
          key_params=("speedRatio", "frameNumber"),
          note="Needs the next frame for true retiming; batch 5 "
               "(deterministic frame access) supplies frame(+1). Until "
               "then history+current is the interface shape.")])

# --- (A) reintroduced removed effects, 22 --------------------------------
# ML-essential (9)
_add("reintroduce-ml", ["community.topaz.topaz-gigapixel-ai"], lambda: [
    _pass("mlUpscaled", "realesrgan-x4plus")])
_add("reintroduce-ml", ["community.topaz.topaz-video-ai"], lambda: [
    _pass("mlInterpolated", "practical-rife-4.25",
          inputs={"first": "aurea_history", "second": "image"}),
    _pass("mlUpscaled", "realesr-general-x4v3")])
_add("reintroduce-ml", ["community.topaz.topaz-video-enhance-ai"], lambda: [
    _pass("mlDenoised", "nafnet-width32-denoise"),
    _pass("mlUpscaled", "realesr-general-x4v3")])
_add("reintroduce-ml", ["community.topaz.topaz-denoise-ai"], lambda: [
    _pass("mlDenoised", "nafnet-width32-denoise")])
_add("reintroduce-ml", ["community.topaz.topaz-sharpen-ai"], lambda: [
    _pass("mlDeblurred", "nafnet-width32-deblur",
          note="Deblur model + existing sharpen shader controls.")])
_add("reintroduce-ml", ["community.topaz.topaz-photo-ai"], lambda: [
    _pass("mlDenoised", "nafnet-width32-denoise"),
    _pass("mlUpscaled", "realesrgan-x4plus")])
# Photo AI face restoration would be GFPGAN: held (licence mix), see MODELS.md.
EFFECT_ML["community.topaz.topaz-photo-ai"]["note"] = (
    "Face restoration excluded: GFPGAN held for mixed component licences "
    "(editor/models/MODELS.md).")
_add("reintroduce-ml", ["community.topaz.topaz-jpeg-to-raw-ai"], lambda: [
    _pass("mlDenoised", "nafnet-width32-denoise",
          note="Artifact removal only; no true RAW reconstruction.")])
_add("reintroduce-ml", ["community.topaz.topaz-mask-ai",
                        "community.topaz.topaz-topaz-remask"], lambda: [
    _pass("mlMatte", "modnet",
          note="Portrait matting; U2-Net for general subjects.")])
# ML-assist (2)
_add("reintroduce-assist", ["community.topaz.topaz-topaz-clean"], lambda: [
    _pass("mlDenoised", "nafnet-width32-denoise",
          note="Denoise assist under the existing clean-up shader.")])
_add("reintroduce-assist", ["community.topaz.topaz-adjust-ai"], lambda: [
    _pass("mlDepth", "depth-anything-v2-small",
          note="Depth-aware auto tone assist; tone itself stays shader.")])
# Interactive segmentation (1)
_add("reintroduce-ml", ["community.extra-missing.roto-brush"], lambda: [
    _pass("mlMatte", "mobilesam",
          inputs={"image": "image", "points": "brushStrokes"},
          note="Foreground/background brush strokes are prompt points; "
               "keyframe propagation across frames is host work "
               "(batches 3/5), matte refine (feather/choke) stays shader.")])
# Shader-sufficient (10): reintroduced as converted shaders, v2 rewrite is
# batch 10 work. Source restored from the 3,181 archive (see ai.md).
_shader_only("reintroduce-shader", [
    "community.topaz.topaz-topaz-adjust",          # Topaz Adjust
    "community.topaz.topaz-topaz-b-w-effects",     # Topaz B&W Effects
    "community.topaz.topaz-topaz-clarity",         # Topaz Clarity
    "community.topaz.topaz-topaz-detail",          # Topaz Detail
    "community.topaz.topaz-topaz-glow",            # Topaz Glow
    "community.topaz.topaz-topaz-impression",      # Topaz Impression
    "community.topaz.topaz-topaz-lens-effects",    # Topaz Lens Effects
    "community.topaz.topaz-topaz-simplify",        # Topaz Simplify
    "community.topaz.topaz-topaz-star-effects",    # Topaz Star Effects
    "community.topaz.topaz-topaz-texture-effects", # Topaz Texture Effects
], "Shader-sufficient per next-batches.md 2.1; no model. Reintroduced "
   "from the restored source as a converted shader; quality rewrite is "
   "batch 10 (remaining shaders).")

REINTRODUCED = [i for i, v in EFFECT_ML.items()
                if v["group"].startswith("reintroduce")]
CATALOGUE = [i for i in EFFECT_ML if i not in REINTRODUCED]

def ml_metadata(effect_id):
    """x-compat.ml dict for an effect id, or None if not in batch 2."""
    entry = EFFECT_ML.get(effect_id)
    if entry is None:
        return None
    if "shaderOnly" in entry:
        return {"version": 1, "status": "shader-only",
                "fallback": "classical-shader", "passes": [],
                "group": entry["group"], "note": entry["shaderOnly"]}
    meta = {"version": 1, "status": "interface-only",
            "fallback": "classical-shader", "group": entry["group"],
            "passes": entry["passes"]}
    if entry.get("note"):
        meta["note"] = entry["note"]
    return meta

def attach(effect):
    """Attach x-compat.ml (and uses+=ml) to a converted effect dict.
    Returns True if the effect is in the batch-2 mapping. Idempotent;
    touches nothing else (ids/params/enums/presets/passes preserved)."""
    meta = ml_metadata(effect.get("id"))
    if meta is None:
        return False
    compat = effect.setdefault("x-compat", {})
    compat["ml"] = meta
    uses = compat.setdefault("uses", [])
    if meta["passes"] and "ml" not in uses:
        uses.append("ml")
    return True
