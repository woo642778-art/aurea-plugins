#!/usr/bin/env python3
"""Rebuild claude-src/bx_all (BAO Plugins counterparts) in place.

Source of truth for the 11 plugins. Research: docs/research/claude_bx.md.
Original controls first, promo defaults, generic finishing last (neutral).
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "claude-src" / "bx_all"
SHARED = (ROOT / "tools" / "shared.glsl").read_text()

# ------------------------------------------------------------ param helpers
def F(pid, label, lo, hi, dflt, step=0.1):
    return {"id": pid, "type": "float", "label": label, "min": lo, "max": hi,
            "default": dflt, "step": step}
def I(pid, label, lo, hi, dflt):
    return {"id": pid, "type": "int", "label": label, "min": lo, "max": hi,
            "default": dflt, "step": 1}
def B(pid, label, dflt=False):
    return {"id": pid, "type": "bool", "label": label, "default": dflt}
def E(pid, label, options, dflt=0):
    return {"id": pid, "type": "enum", "label": label, "options": options,
            "default": dflt}
def COL(pid, label, dflt):
    return {"id": pid, "type": "color", "label": label, "default": dflt}
def PT(pid, label, x, y):
    return {"id": pid, "type": "point", "label": label, "default": [x, y]}
def ANG(pid, label, dflt=0):
    return {"id": pid, "type": "angle", "label": label, "default": dflt}
def LIMG(pid, label):
    return {"id": pid, "type": "layerImage", "label": label, "default": None}

BLENDS = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
          "Hard Light", "Darken", "Lighten", "Difference", "Exclusion",
          "Subtract"]

def finish_params():
    return [
        F("mixAmt", "Mix With Original (%)", 0, 100, 100, 1),
        E("blendMode", "Blend With Original", BLENDS, 0),
        F("brightness", "Brightness", -1, 1, 0, 0.01),
        F("contrast", "Contrast", -1, 1, 0, 0.01),
        F("saturation", "Saturation (%)", 0, 300, 100, 1),
        F("hueShift", "Hue Shift (deg)", -180, 180, 0, 1),
        F("gamma", "Gamma", 0.2, 3, 1, 0.01),
        F("glowAmt", "Glow (%)", 0, 200, 0, 1),
        F("glowRadius", "Glow Radius (px)", 0, 200, 40, 1),
        F("grainAmt", "Grain (%)", 0, 100, 0, 1),
        F("vignetteAmt", "Vignette (%)", 0, 100, 0, 1),
        F("opacity", "Opacity (%)", 0, 100, 100, 1),
    ]

FINISH_GLSL = r"""
vec4 bao_finish(vec4 col, vec2 uv, vec4 orig) {
    vec3 rgb = col.rgb;
    if (glowAmt > 0.01) {
        vec4 bl = fx_blur_src(uv, glowRadius, 12);
        rgb += fx_bright(bl, 0.35, 0.5).rgb * (glowAmt / 100.0);
        rgb += fx_bright(col, 0.6, 0.4).rgb * (glowAmt / 200.0);
    }
    rgb = rgb * pow(2.0, brightness * 2.0);
    rgb = (rgb - 0.18) * (1.0 + contrast) + 0.18;
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, saturation / 100.0);
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
        hsv.x = fract(hsv.x + hueShift / 360.0);
        rgb = fx_hsv2rgb(hsv);
    }
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    if (grainAmt > 0.01) {
        float g = fx_hash(floor(uv * aurea.region.zw) +
                          vec2(floor(aurea.time.x * 24.0) * 17.0));
        rgb += (g - 0.5) * (grainAmt / 100.0) * 0.35 * col.a;
    }
    if (vignetteAmt > 0.01) {
        vec2 d = (uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        rgb *= 1.0 - (vignetteAmt / 100.0) * smoothstep(0.35, 1.1, length(d) * 1.4);
    }
    vec4 graded = vec4(max(rgb, vec3(0.0)), col.a * (opacity / 100.0));
    vec4 comp = fx_composite(graded, orig, blendMode);
    return mix(orig, comp, clamp(mixAmt / 100.0, 0.0, 1.0));
}
"""

PLUGINS = []

def shader_plugin(slug, name, category, summary, core_params, passes,
                  presets, margin=256):
    """passes: list of (filename, glsl_body, scale_or_None, inputs_dict)"""
    PLUGINS.append(dict(slug=slug, name=name, category=category,
                        summary=summary, params=core_params + finish_params(),
                        passes=passes, presets=presets, margin=margin,
                        kind="shader"))

def desc(name, summary):
    en = (f"{summary} Independent counterpart of the BAO Plugins tool "
          f"\"{name}\" for AUREA, written from scratch. Not affiliated "
          f"with or endorsed by BAO Plugins.")
    pt = (f"{summary} Equivalente independente da ferramenta \"{name}\" "
          f"da BAO Plugins para o AUREA, escrito do zero. Sem vinculo "
          f"com a BAO Plugins.")
    assert len(en) <= 512 and len(pt) <= 512, (name, len(en), len(pt))
    return {"en": en, "pt-BR": pt}

def build_presets(params, named):
    defaults = {}
    for p in params:
        if p["type"] in ("curve", "gradient", "layerImage"):
            continue
        defaults[p["id"]] = p["default"]
    out = [{"id": "default", "name": "Default", "set": dict(defaults)}]
    by_id = {p["id"]: p for p in params}
    for pname, overrides in named:
        s = dict(defaults)
        for k, v in overrides.items():
            assert k in by_id, (pname, k)
            p = by_id[k]
            if p["type"] in ("float", "int", "angle") and "min" in p:
                assert p["min"] - 1e-6 <= v <= p["max"] + 1e-6, (pname, k, v)
            s[k] = v
        assert s != defaults, pname
        pid = pname.lower().replace(" ", "-").replace("'", "")
        out.append({"id": pid, "name": pname, "set": s})
    assert len(out) == 14, len(out)
    return out

# ===================================================================== BOA
BOA_GLSL = r"""
vec2 boa_path(float t) {
    vec2 a = fx_px(pathP1); vec2 b = fx_px(pathP2);
    vec2 c = fx_px(pathP3); vec2 d = fx_px(pathP4);
    float u = 1.0 - t;
    return u*u*u*a + 3.0*u*u*t*b + 3.0*u*t*t*c + t*t*t*d;
}
vec2 boa_tangent(float t) {
    vec2 a = fx_px(pathP1); vec2 b = fx_px(pathP2);
    vec2 c = fx_px(pathP3); vec2 d = fx_px(pathP4);
    float u = 1.0 - t;
    vec2 v = 3.0*u*u*(b-a) + 6.0*u*t*(c-b) + 3.0*t*t*(d-c);
    float l = length(v);
    return l > 0.001 ? v / l : vec2(1.0, 0.0);
}
float boa_interp4(float v1, float v2, float v3, float v4, float t) {
    float x = clamp(t, 0.0, 1.0) * 3.0;
    float f = fract(x);
    if (interpType > 0.5) f = 0.5 - 0.5 * cos(f * AUREA_PI);
    float a = x < 1.0 ? v1 : (x < 2.0 ? v2 : v3);
    float b = x < 1.0 ? v2 : (x < 2.0 ? v3 : v4);
    return mix(a, b, f);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    // nearest point on path: coarse scan + golden refine
    float bestT = 0.0; float bestD = 1e12;
    int steps = int(clamp(meshDef, 8.0, 32.0));
    for (int i = 0; i <= 32; i++) {
        if (i > steps) break;
        float t = float(i) / float(steps);
        vec2 q = boa_path(t) - p;
        float d = dot(q, q);
        if (d < bestD) { bestD = d; bestT = t; }
    }
    float span = 1.0 / float(steps);
    float lo = max(bestT - span, 0.0); float hi = min(bestT + span, 1.0);
    for (int i = 0; i < 10; i++) {
        float m1 = mix(lo, hi, 0.382); float m2 = mix(lo, hi, 0.618);
        vec2 q1 = boa_path(m1) - p; vec2 q2 = boa_path(m2) - p;
        if (dot(q1, q1) < dot(q2, q2)) hi = m2; else lo = m1;
    }
    float t = 0.5 * (lo + hi);
    vec2 onPath = boa_path(t);
    vec2 tanv = boa_tangent(t);
    vec2 norv = vec2(-tanv.y, tanv.x);
    if (flipSide > 0.5) norv = -norv;
    float side = dot(p - onPath, norv);
    float along = dot(p - onPath, tanv);
    // arc-length approximation for u mapping
    float pathLen = length(fx_px(pathP4) - fx_px(pathP1)) * 1.35 + 1.0;
    float u0 = startPoint / 100.0;
    float u1 = stretchPath > 0.5 ? 1.0 : endPoint / 100.0;
    float su = mix(u0, u1, t) + along / pathLen * (stretchPath > 0.5 ? 0.0 : 1.0);
    if (vertsMatch > 0.5) su = mix(u0, u1, pow(t, vertsBias));
    float scaleT = mix(scaleStart, scaleEnd, t) / 100.0 *
        boa_interp4(vScale1, vScale2, vScale3, vScale4, t) / 100.0;
    float twist = mix(twistStart, twistEnd, t) * AUREA_PI / 180.0 +
        twistTurns * t * 6.2831853;
    float zT = boa_interp4(zVert1, zVert2, zVert3, zVert4, t);
    float persp = camDist / max(camDist - zT, 1.0);
    float sv = side / max(scaleT * persp, 0.01);
    float twistScale = cos(twist);
    float srcY = sv / max(abs(twistScale), 0.08) * sign(twistScale == 0.0 ? 1.0 : twistScale);
    vec2 srcPx;
    float halfW = aurea.region.z * 0.5; float halfH = aurea.region.w * 0.5;
    if (axisMode < 0.5) {           // layer X axis along path
        srcPx = vec2(su * aurea.region.z, halfH + axisOffset + srcY);
    } else {                        // layer Y axis along path
        srcPx = vec2(halfW + axisOffset + srcY, su * aurea.region.w);
    }
    if (srcRotation > 0.5 && srcRotation < 1.5) srcPx = vec2(srcPx.y, aurea.region.w - srcPx.x);
    else if (srcRotation > 1.5 && srcRotation < 2.5) srcPx = aurea.region.zw - srcPx;
    else if (srcRotation > 2.5) srcPx = vec2(aurea.region.z - srcPx.y, srcPx.x);
    if (flipSource > 0.5) srcPx.x = aurea.region.z - srcPx.x;
    vec2 srcUv = fx_uv(srcPx);
    float reveal = smoothstep(revealStart / 100.0 - 0.02, revealStart / 100.0 + revealSoft / 100.0, t)
                 * (1.0 - smoothstep(revealEnd / 100.0 - revealSoft / 100.0, revealEnd / 100.0 + 0.02, t));
    float inSrc = step(0.0, srcUv.x) * step(srcUv.x, 1.0) *
                  step(0.0, srcUv.y) * step(srcUv.y, 1.0);
    vec4 warped = fx_src(srcUv) * inSrc * reveal;
    // extrusion: darkened offset copies behind
    if (extrude > 0.5) {
        vec2 eoff = fx_uv(vec2(extrudeX, extrudeY));
        vec4 ex = fx_src(srcUv - eoff * (extrude / 100.0)) * inSrc * reveal;
        vec3 exRgb = fx_straight(ex).rgb * extrudeShade / 100.0;
        warped = fx_composite(warped, vec4(exRgb * ex.a, ex.a), 0.0);
    }
    // lighting from twist + z
    float shade = 1.0 + sin(twist) * lightAmt / 100.0 +
                  clamp(zT / 400.0, -0.5, 0.5) * lightAmt / 100.0;
    warped.rgb *= shade;
    // undistort region: blend back to original
    float und = smoothstep(undStart / 100.0, undStart / 100.0 + undSoft / 100.0, su)
              * (1.0 - smoothstep(undEnd / 100.0 - undSoft / 100.0, undEnd / 100.0, su));
    vec4 col = mix(warped, orig, und * (undAmt / 100.0));
    if (showPath > 0.5) {
        float dPath = length(p - onPath);
        float line = 1.0 - smoothstep(1.0, 2.5, dPath);
        col = mix(col, vec4(pathColor.rgb, 1.0), line * 0.9);
    }
    return bao_finish(col, uv, orig);
}
""" + FINISH_GLSL

shader_plugin(
    "boa", "BAO Boa", "BAO Distort",
    "Warp the layer along a spline path with twist, scale, reveal, "
    "per-vertex Z and extrusion, like a ribbon following a curve.",
    [PT("pathP1", "Path Point 1", 0.08, 0.72), PT("pathP2", "Path Point 2", 0.35, 0.15),
     PT("pathP3", "Path Point 3", 0.65, 0.85), PT("pathP4", "Path Point 4", 0.92, 0.28),
     F("startPoint", "Start Point (%)", -100, 200, 0, 1),
     F("endPoint", "End Point (%)", -100, 200, 100, 1),
     B("stretchPath", "Stretch Along Path", True),
     B("vertsMatch", "Stretch With Verts Match", False),
     F("vertsBias", "Verts Match Bias", 0.2, 3, 1, 0.01),
     E("srcRotation", "Source Rotation", ["0 deg", "90 deg", "180 deg", "270 deg"], 0),
     B("flipSource", "Flip Source", False),
     E("axisMode", "Layer Axis Along Path", ["Horizontal (X)", "Vertical (Y)"], 0),
     F("axisOffset", "Axis Offset (px)", -500, 500, 0, 1),
     B("flipSide", "Flip Side", False),
     F("twistStart", "Twist At Start (deg)", -720, 720, 0, 1),
     F("twistEnd", "Twist At End (deg)", -720, 720, 0, 1),
     F("twistTurns", "Twist Turns Along Path", -4, 4, 0, 0.05),
     F("scaleStart", "Scale At Start (%)", 1, 400, 100, 1),
     F("scaleEnd", "Scale At End (%)", 1, 400, 100, 1),
     F("vScale1", "Scale At Vertex 1 (%)", 1, 400, 100, 1),
     F("vScale2", "Scale At Vertex 2 (%)", 1, 400, 100, 1),
     F("vScale3", "Scale At Vertex 3 (%)", 1, 400, 100, 1),
     F("vScale4", "Scale At Vertex 4 (%)", 1, 400, 100, 1),
     F("zVert1", "Z At Vertex 1 (px)", -1000, 1000, 0, 1),
     F("zVert2", "Z At Vertex 2 (px)", -1000, 1000, 0, 1),
     F("zVert3", "Z At Vertex 3 (px)", -1000, 1000, 0, 1),
     F("zVert4", "Z At Vertex 4 (px)", -1000, 1000, 0, 1),
     E("interpType", "Vertex Interpolation", ["Linear", "Cosine"], 1),
     F("camDist", "Camera Distance (px)", 200, 5000, 1200, 10),
     F("revealStart", "Reveal At Start (%)", 0, 100, 0, 1),
     F("revealEnd", "Reveal At End (%)", 0, 100, 100, 1),
     F("revealSoft", "Reveal Softness (%)", 0, 50, 2, 0.5),
     F("undStart", "Undistort Start (%)", 0, 100, 100, 1),
     F("undEnd", "Undistort End (%)", 0, 100, 100, 1),
     F("undSoft", "Undistort Softness (%)", 0, 50, 5, 0.5),
     F("undAmt", "Undistort Amount (%)", 0, 100, 100, 1),
     F("extrude", "Extrusion (%)", 0, 100, 0, 1),
     F("extrudeX", "Extrude Direction X (px)", -200, 200, 24, 1),
     F("extrudeY", "Extrude Direction Y (px)", -200, 200, 24, 1),
     F("extrudeShade", "Extrude Shade (%)", 0, 100, 45, 1),
     F("lightAmt", "Twist Lighting (%)", 0, 100, 35, 1),
     I("meshDef", "Mesh Definition", 8, 32, 24),
     B("showPath", "Show Path", False),
     COL("pathColor", "Path Colour", "#FF3355")],
    [("main.frag", BOA_GLSL, None, {})],
    [("Gentle Ribbon", {"pathP2": [0.3, 0.35], "pathP3": [0.7, 0.65]}),
     ("Full Twist", {"twistTurns": 1.0, "lightAmt": 70}),
     ("Half Twist Ribbon", {"twistEnd": 180, "lightAmt": 80}),
     ("Tapered Snake", {"scaleStart": 35, "scaleEnd": 130, "vScale2": 70}),
     ("Write On", {"revealEnd": 55, "revealSoft": 12}),
     ("Deep Z Wave", {"zVert2": 350, "zVert3": -300, "lightAmt": 60}),
     ("Extruded Banner", {"extrude": 80, "extrudeShade": 35, "glowAmt": 15}),
     ("Vertical Falls", {"axisMode": 1, "pathP1": [0.3, 0.05], "pathP4": [0.7, 0.95],
                          "pathP2": [0.75, 0.35], "pathP3": [0.25, 0.65]}),
     ("Undistorted Head", {"undStart": 78, "undEnd": 100, "undSoft": 10}),
     ("Loop Curl", {"pathP1": [0.15, 0.5], "pathP2": [0.5, -0.1],
                    "pathP3": [0.5, 1.1], "pathP4": [0.85, 0.5], "twistTurns": 0.5}),
     ("Compressed Middle", {"vScale2": 45, "vScale3": 45, "vertsMatch": True}),
     ("Flipped Underside", {"flipSide": True, "twistStart": 90, "twistEnd": 270}),
     ("Glow Trail", {"scaleStart": 60, "scaleEnd": 60, "glowAmt": 90,
                     "glowRadius": 70, "saturation": 140})],
    margin=512)

# ==================================================================== BONES
BONES_GLSL = r"""
float bn_seg_dist(vec2 p, vec2 a, vec2 b, out float tt) {
    vec2 ab = b - a;
    float l2 = max(dot(ab, ab), 1.0);
    tt = clamp(dot(p - a, ab) / l2, 0.0, 1.0);
    return length(p - (a + ab * tt));
}
vec2 bn_map(vec2 p, vec2 pa, vec2 pb, vec2 ra, vec2 rb, float scl) {
    vec2 pab = pb - pa; vec2 rab = rb - ra;
    float lp = max(length(pab), 1.0); float lr = max(length(rab), 1.0);
    vec2 up = pab / lp; vec2 ur = rab / lr;
    vec2 rel = p - pa;
    float along = dot(rel, up) * (lr / lp) / max(scl, 0.05);
    float side = dot(rel, vec2(-up.y, up.x)) / max(scl, 0.05);
    if (autoScale > 0.5) side *= lr / lp;
    return ra + ur * along + vec2(-ur.y, ur.x) * side;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    vec2 s1 = fx_px(select1); vec2 s2 = fx_px(select2); vec2 s3 = fx_px(select3);
    vec2 s4 = fx_px(select4);
    vec2 d1 = fx_px(distort1); vec2 d2 = fx_px(distort2); vec2 d3 = fx_px(distort3);
    vec2 d4 = fx_px(distort4);
    float l1 = max(length(s2 - s1), 1.0);
    float l2 = max(length(s3 - s2), 1.0);
    if (ikMode < 0.5) {  // Automatic IK: solve d2/d3 from target
        vec2 tgt = d1 + fx_rot(fx_px(ikTarget) - d1, startAngle * AUREA_PI / 180.0);
        vec2 toT = tgt - d1;
        float dist = length(toT);
        float maxReach = (l1 + l2) * (clampMax > 0.5 ? ikScale / 100.0 : 4.0);
        float reach = min(dist, maxReach);
        if (ikStretch > 0.5 && dist > l1 + l2) {
            float k = dist / (l1 + l2);
            l1 *= mix(1.0, k, ikStretchAmt / 100.0);
            l2 *= mix(1.0, k, ikStretchAmt / 100.0);
            reach = dist;
        }
        float cosA = clamp((l1*l1 + reach*reach - l2*l2) / (2.0 * l1 * max(reach, 1.0)), -1.0, 1.0);
        float ang = acos(cosA);
        float base = atan(toT.y, toT.x);
        float bendSign = flipBend > 0.5 ? -1.0 : 1.0;
        if (keepBend > 0.5) {
            float cross0 = (s2.x - s1.x) * (s3.y - s2.y) - (s2.y - s1.y) * (s3.x - s2.x);
            bendSign = cross0 >= 0.0 ? 1.0 : -1.0;
        }
        float prop = mix(ikPropLR, ikPropUD, 0.5) / 100.0;
        float a1 = base + bendSign * ang * clamp(prop * 2.0, 0.0, 2.0) * 0.5
                 + bendSign * ang * 0.5;
        float bendAng = acos(clamp((l1*l1 + l2*l2 - reach*reach) / (2.0 * l1 * l2), -1.0, 1.0));
        bendAng = clamp(bendAng, bendMin * AUREA_PI / 180.0, bendMax * AUREA_PI / 180.0);
        d2 = d1 + vec2(cos(a1), sin(a1)) * l1 * (ikScale / 100.0);
        vec2 dirT = dist > 1.0 ? toT / dist : vec2(1.0, 0.0);
        d3 = d1 + dirT * reach;
        if (unbendStart > 0.5) d2 = mix(d2, d1 + dirT * l1, 0.35);
        vec2 childDir = normalize(mix(normalize(s4 - s3 + vec2(0.001)),
            normalize(d3 - d2 + vec2(0.001)), childInfluence / 100.0));
        d4 = d3 + childDir * length(s4 - s3);
    }
    float t1; float t2; float t3;
    float dist1 = bn_seg_dist(p, d1, d2, t1);
    float dist2 = bn_seg_dist(p, d2, d3, t2);
    float dist3 = bn_seg_dist(p, d3, d4, t3);
    float rad = max(radius, 1.0);
    float fall = meshDef / 100.0;
    float w1 = exp(-pow(dist1 / rad, 1.0 + fall * 2.0));
    float w2 = exp(-pow(dist2 / rad, 1.0 + fall * 2.0));
    float w3 = childOn > 0.5 ? exp(-pow(dist3 / rad, 1.0 + fall * 2.0)) : 0.0;
    float wRoot = rootPin / 100.0 * exp(-pow(length(p - d1) / rad, 2.0));
    vec2 q1 = bn_map(p, d1, d2, s1, s2, scalePt1 / 100.0);
    vec2 q2 = bn_map(p, d2, d3, s2, s3, scalePt2 / 100.0);
    vec2 q3 = bn_map(p, d3, d4, s3, s4, scalePt3 / 100.0);
    float wSum = w1 + w2 + w3 + wRoot + 1e-5;
    vec2 q = (q1 * w1 + q2 * w2 + q3 * w3 + p * wRoot) / wSum;
    float cover = clamp((w1 + w2 + w3) * skinAmt / 50.0, 0.0, 1.0);
    vec2 srcUv = fx_uv(q);
    vec4 warped = fx_src(srcUv);
    // overlaps: darken by z-order blend near joint
    float zMix = mix(zStart, zEnd, t2) / 100.0;
    warped.rgb *= 1.0 - overlapShade / 100.0 * zMix * w2 / wSum;
    vec4 col = mix(orig, warped, cover);
    col.a = mix(orig.a, warped.a, cover * (alphaBlend / 100.0) +
                cover * (1.0 - alphaBlend / 100.0));
    if (showMesh > 0.5) {
        float dl = min(dist1, min(dist2, childOn > 0.5 ? dist3 : 1e6));
        float line = 1.0 - smoothstep(1.0, 3.0, dl);
        float ring = abs(min(dist1, dist2) - rad);
        float ringL = (1.0 - smoothstep(1.0, 3.0, ring)) * 0.5;
        col = mix(col, vec4(meshColor.rgb, 1.0), max(line, ringL) * 0.85);
        float dots = 0.0;
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(p - d1)));
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(p - d2)));
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(p - d3)));
        col = mix(col, vec4(1.0, 0.85, 0.2, 1.0), dots);
    }
    return bao_finish(col, uv, orig);
}
""" + FINISH_GLSL

shader_plugin(
    "bones", "BAO Bones", "BAO Rigging",
    "Rig and animate a limb with a two-bone IK chain and smooth mesh "
    "skinning: place three selection points, move the IK target.",
    [PT("select1", "Select 1 (Root)", 0.30, 0.25),
     PT("select2", "Select 2 (Joint)", 0.32, 0.52),
     PT("select3", "Select 3 (End)", 0.34, 0.80),
     PT("distort1", "Distort 1 (Root)", 0.30, 0.25),
     PT("distort2", "Distort 2 (Joint)", 0.48, 0.50),
     PT("distort3", "Distort 3 (End)", 0.38, 0.78),
     E("ikMode", "IK Mode", ["Automatic (Target)", "Manual (Distort Points)"], 0),
     PT("ikTarget", "IK Target", 0.62, 0.72),
     B("flipBend", "Flip Bend Direction", False),
     B("keepBend", "Keep Original Bend", True),
     F("radius", "Radius (px)", 10, 800, 220, 1),
     F("meshDef", "Mesh Definition (%)", 0, 100, 50, 1),
     F("skinAmt", "Skinning Amount (%)", 0, 100, 100, 1),
     F("rootPin", "Root Pin (%)", 0, 100, 40, 1),
     F("ikScale", "IK Scale (%)", 10, 300, 100, 1),
     B("autoScale", "Auto-Scale Thickness", True),
     B("clampMax", "Clamp Max Size", True),
     B("ikStretch", "IK Stretch", False),
     F("ikStretchAmt", "IK Stretch Amount (%)", 0, 100, 60, 1),
     F("ikPropLR", "IK Proportion Left/Right (%)", 0, 100, 50, 1),
     F("ikPropUD", "IK Proportion Up/Down (%)", 0, 100, 50, 1),
     F("bendMin", "Bending Minimum (deg)", 0, 180, 5, 1),
     F("bendMax", "Bending Maximum (deg)", 0, 180, 175, 1),
     B("unbendStart", "Un-bend At Start", False),
     F("scalePt1", "Scale Point 1 (%)", 10, 300, 100, 1),
     F("scalePt2", "Scale Point 2 (%)", 10, 300, 100, 1),
     F("scalePt3", "Scale Point 3 (%)", 10, 300, 100, 1),
     B("childOn", "Child Bone", False),
     PT("select4", "Select 4 (Child End)", 0.36, 0.95),
     PT("distort4", "Distort 4 (Child End)", 0.40, 0.95),
     F("zStart", "Overlap Z At Start (%)", -100, 100, 0, 1),
     F("zEnd", "Overlap Z At End (%)", -100, 100, 50, 1),
     F("overlapShade", "Overlap Shading (%)", 0, 100, 25, 1),
     F("alphaBlend", "Alpha Blending (%)", 0, 100, 100, 1),
     B("showMesh", "Show Mesh", False),
     COL("meshColor", "Mesh Colour", "#FF3355"),
     F("startAngle", "Start Angle (deg)", -180, 180, 0, 1),
     F("childInfluence", "Child Angle Influence (%)", 0, 100, 50, 1)],
    [("main.frag", BONES_GLSL, None, {})],
    [("Arm Reach", {"ikTarget": [0.78, 0.45]}),
     ("Leg Step", {"select1": [0.45, 0.15], "select2": [0.47, 0.5],
                   "select3": [0.45, 0.85], "distort1": [0.45, 0.15],
                   "ikTarget": [0.68, 0.8], "radius": 180}),
     ("Deep Crouch", {"ikTarget": [0.45, 0.55], "radius": 260}),
     ("Flip Elbow", {"flipBend": True, "keepBend": False, "ikTarget": [0.6, 0.6]}),
     ("Manual Pose", {"ikMode": 1, "distort2": [0.55, 0.42], "distort3": [0.42, 0.75]}),
     ("Stretchy Toon", {"ikStretch": True, "ikTarget": [0.9, 0.85],
                        "scalePt2": 75, "saturation": 130}),
     ("Tight Skin", {"radius": 110, "meshDef": 85}),
     ("Soft Skin", {"radius": 380, "meshDef": 15}),
     ("Big Forearm", {"scalePt2": 160, "scalePt1": 85}),
     ("Child Hand", {"childOn": True, "ikTarget": [0.58, 0.66]}),
     ("Show Rig", {"showMesh": True, "ikTarget": [0.55, 0.7]}),
     ("Punch", {"ikTarget": [0.85, 0.3], "ikScale": 115, "glowAmt": 20}),
     ("Folded", {"ikTarget": [0.34, 0.38], "bendMax": 160, "overlapShade": 55})],
    margin=512)

# ==================================================================== JOINT
JOINT_GLSL = r"""
vec2 jt_xform(vec2 p, vec2 pivot, float ang, vec2 off, float scl) {
    vec2 rel = (p - pivot - off) / max(scl, 0.05);
    float c = cos(-ang); float s = sin(-ang);
    return pivot + vec2(c * rel.x - s * rel.y, s * rel.x + c * rel.y);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    vec2 jA = fx_px(jointA); vec2 jB = fx_px(jointB);
    vec2 axis = jB - jA;
    float axisLen = max(length(axis), 1.0);
    vec2 axisDir = axis / axisLen;
    float tRaw = dot(p - jA, axisDir) / axisLen;
    float t = clamp(tRaw, -0.5, 1.5);
    // bezier-tension blend curve around midpoint
    float mid = midpoint / 100.0;
    float wdt = max(bendWidth / 100.0, 0.02);
    float x = clamp((t - (mid - wdt)) / (2.0 * wdt), 0.0, 1.0);
    float curve = blendCurve < 0.5 ? x * x * (3.0 - 2.0 * x)
        : blendCurve < 1.5 ? x : smoothstep(0.35, 0.65, x);
    float tens = tension / 100.0;
    curve = mix(x, curve, tens);
    curve = pow(curve, bendBias);
    if (invertBlend > 0.5) curve = 1.0 - curve;
    curve += sin(curve * AUREA_PI) * elastic / 400.0;
    float pinW = smoothstep(0.0, 0.18, t) * (1.0 - smoothstep(0.82, 1.0, t));
    curve = mix(curve, step(0.5, t), (pinEnds / 100.0) * (1.0 - pinW) * 0.6);
    float follow = followAmt / 100.0;
    float angA = parentARot * follow; float angB = parentBRot * follow;
    vec2 offA = vec2(parentAOffX, parentAOffY) * follow;
    vec2 offB = vec2(parentBOffX, parentBOffY) * follow;
    float sclA = mix(1.0, parentAScale / 100.0, followScale / 100.0);
    float sclB = mix(1.0, parentBScale / 100.0, followScale / 100.0);
    vec2 qA = jt_xform(p, fx_px(pivotA), angA, offA, sclA);
    vec2 qB = jt_xform(p, fx_px(pivotB), angB, offB, sclB);
    vec2 q = mix(qA, qB, clamp(curve, 0.0, 1.0));
    q += axisDir * offsetAlong + vec2(-axisDir.y, axisDir.x) * offsetSide;
    float bulge = 1.0 + bulgeAmt / 100.0 * exp(-pow((t - mid) / max(wdt, 0.02), 2.0));
    vec2 bc0 = mix(jA, jB, clamp(t, 0.0, 1.0));
    q = bc0 + (q - bc0) * bulge;
    float twA = twistAmt * AUREA_PI / 180.0 * (t - 0.5);
    q = bc0 + fx_rot(q - bc0, twA * meshQuality / 100.0);
    vec2 gc = aurea.region.zw * 0.5;
    q = gc + fx_rot(q - gc, globalRot * AUREA_PI / 180.0) / max(globalScale / 100.0, 0.05);
    // squash & stretch from parent distance change
    float restLen = max(length(fx_px(restB) - fx_px(restA)), 1.0);
    float stretchRatio = axisLen / restLen;
    float sq = squashAmt / 100.0;
    float alongScale = mix(1.0, 1.0 / max(stretchRatio, 0.2), sq * sin(clamp(t, 0.0, 1.0) * AUREA_PI));
    float sideScale = mix(1.0, sqrt(max(stretchRatio, 0.2)), sq * sin(clamp(t, 0.0, 1.0) * AUREA_PI));
    vec2 centre = mix(jA, jB, clamp(t, 0.0, 1.0));
    vec2 relQ = q - centre;
    float qa = dot(relQ, axisDir); float qs = dot(relQ, vec2(-axisDir.y, axisDir.x));
    q = centre + axisDir * qa * alongScale + vec2(-axisDir.y, axisDir.x) * qs * sideScale;
    // limb width mask: fade distortion away from axis
    float sideDist = abs(dot(p - centre, vec2(-axisDir.y, axisDir.x)));
    float limbW = limbWidth > 1.0 ? limbWidth : aurea.region.z;
    float cover = 1.0 - smoothstep(limbW * 0.5, limbW * 0.5 + limbFeather, sideDist);
    cover *= smoothstep(-0.25, 0.0, tRaw) * (1.0 - smoothstep(1.0, 1.25, tRaw)) * 0.5 + 0.5;
    vec2 srcUv = fx_uv(mix(p, q, cover * (distortAmt / 100.0)));
    vec4 warped = fx_src(srcUv);
    float crease = exp(-pow((t - mid) / max(wdt, 0.02), 2.0));
    warped.rgb *= 1.0 + overlapZ / 500.0 * curve;
    warped.a *= alphaBlend / 100.0 + (1.0 - alphaBlend / 100.0) * cover;
    warped.rgb *= 1.0 - creaseShade / 100.0 * crease *
                  clamp(abs(parentARot - parentBRot), 0.0, 1.5);
    vec4 col = mix(orig, warped, cover);
    if (showJoint > 0.5) {
        float dl = abs(dot(p - jA, vec2(-axisDir.y, axisDir.x))) *
                   step(0.0, tRaw) * step(tRaw, 1.0);
        float line = (1.0 - smoothstep(1.0, 3.0, dl)) * step(0.0, tRaw) * step(tRaw, 1.0);
        float dotM = 1.0 - smoothstep(4.0, 7.0, length(p - mix(jA, jB, mid)));
        col = mix(col, vec4(jointColor.rgb, 1.0), max(line, dotM) * 0.85);
    }
    return bao_finish(col, uv, orig);
}
""" + FINISH_GLSL

shader_plugin(
    "joint", "BAO Joint", "BAO Rigging",
    "Connect the layer to two parents at once: it bends and distorts "
    "between them with Bezier tension, midpoint and squash and stretch.",
    [PT("jointA", "Joint Point A", 0.30, 0.30),
     PT("jointB", "Joint Point B", 0.70, 0.70),
     PT("pivotA", "Parent A Pivot", 0.30, 0.30),
     PT("pivotB", "Parent B Pivot", 0.70, 0.70),
     ANG("parentARot", "Parent A Rotation", -0.5),
     ANG("parentBRot", "Parent B Rotation", 0.6),
     F("parentAOffX", "Parent A Offset X (px)", -600, 600, 0, 1),
     F("parentAOffY", "Parent A Offset Y (px)", -600, 600, -30, 1),
     F("parentBOffX", "Parent B Offset X (px)", -600, 600, 40, 1),
     F("parentBOffY", "Parent B Offset Y (px)", -600, 600, 0, 1),
     F("parentAScale", "Parent A Scale (%)", 10, 300, 100, 1),
     F("parentBScale", "Parent B Scale (%)", 10, 300, 100, 1),
     F("followAmt", "Follow Parents (%)", 0, 100, 100, 1),
     F("followScale", "Follow Scale (%)", 0, 100, 100, 1),
     F("distortAmt", "Distortion Amount (%)", 0, 100, 100, 1),
     F("midpoint", "Bend Midpoint (%)", 0, 100, 50, 1),
     F("bendWidth", "Bend Width (%)", 2, 100, 35, 1),
     F("tension", "Bezier Tension (%)", 0, 100, 70, 1),
     F("bendBias", "Bend Bias", 0.2, 4, 1, 0.01),
     F("squashAmt", "Squash And Stretch (%)", 0, 100, 40, 1),
     PT("restA", "Rest Point A", 0.30, 0.30),
     PT("restB", "Rest Point B", 0.70, 0.70),
     F("limbWidth", "Limb Width (px, 0=Full)", 0, 2000, 0, 1),
     F("limbFeather", "Limb Feather (px)", 0, 500, 80, 1),
     F("creaseShade", "Crease Shading (%)", 0, 100, 30, 1),
     B("showJoint", "Show Joint", False),
     COL("jointColor", "Joint Colour", "#FF3355"),
     F("twistAmt", "Twist Along Limb (deg)", -180, 180, 0, 1),
     F("bulgeAmt", "Joint Bulge (%)", -100, 200, 0, 1),
     F("pinEnds", "Pin Ends (%)", 0, 100, 60, 1),
     E("blendCurve", "Blend Curve", ["Smooth", "Linear", "Sharp"], 0),
     F("overlapZ", "Overlap Z (%)", -100, 100, 0, 1),
     F("alphaBlend", "Alpha Blending (%)", 0, 100, 100, 1),
     F("meshQuality", "Mesh Quality (%)", 0, 100, 70, 1),
     B("invertBlend", "Invert Blend", False),
     F("offsetAlong", "Offset Along Axis (px)", -400, 400, 0, 1),
     F("offsetSide", "Offset Sideways (px)", -400, 400, 0, 1),
     F("globalRot", "Global Rotation (deg)", -180, 180, 0, 1),
     F("globalScale", "Global Scale (%)", 10, 300, 100, 1),
     F("elastic", "Elastic Overshoot (%)", 0, 100, 0, 1)],
    [("main.frag", JOINT_GLSL, None, {})],
    [("Elbow Bend", {"parentARot": -0.9, "parentBRot": 0.9, "midpoint": 45}),
     ("Sharp Knee", {"bendWidth": 12, "tension": 95, "creaseShade": 60}),
     ("Soft Shoulder", {"bendWidth": 60, "tension": 40, "parentBRot": 0.3}),
     ("Stretch Reach", {"jointB": [0.85, 0.6], "squashAmt": 80}),
     ("Squash Landing", {"jointB": [0.55, 0.55], "squashAmt": 90, "bulgeAmt": 40}),
     ("Twisted Limb", {"twistAmt": 70, "parentBRot": 1.0}),
     ("Offset Parents", {"parentAOffX": -80, "parentBOffX": 90, "parentBOffY": -60}),
     ("Scaled End", {"parentBScale": 150, "followScale": 100}),
     ("Show Rig", {"showJoint": True}),
     ("Narrow Limb", {"limbWidth": 260, "limbFeather": 60}),
     ("Bias To A", {"bendBias": 2.2, "midpoint": 35}),
     ("Bias To B", {"bendBias": 0.45, "midpoint": 65}),
     ("Toon Joint", {"squashAmt": 70, "bulgeAmt": 60, "saturation": 140,
                     "elastic": 50})],
    margin=512)

# ====================================================== DISTORTION SELECTOR
DSEL_GLSL = r"""
float ds_shape(vec2 p) {
    vec2 c = fx_px(zoneCenter);
    vec2 size = vec2(zoneW, zoneH) * 0.5;
    float a = -zoneRot * AUREA_PI / 180.0;
    vec2 q = fx_rot(p - c, a);
    float d;
    if (zoneShape < 0.5) {           // ellipse
        vec2 e = q / max(size, vec2(1.0));
        d = (length(e) - 1.0) * min(size.x, size.y);
    } else if (zoneShape < 1.5) {    // rectangle
        vec2 dd = abs(q) - size;
        d = length(max(dd, vec2(0.0))) + min(max(dd.x, dd.y), 0.0);
    } else if (zoneShape < 2.5) {    // rounded rect
        vec2 dd = abs(q) - size + zoneCorner;
        d = length(max(dd, vec2(0.0))) + min(max(dd.x, dd.y), 0.0) - zoneCorner;
    } else {                          // diamond
        d = (abs(q.x) / max(size.x, 1.0) + abs(q.y) / max(size.y, 1.0) - 1.0)
            * min(size.x, size.y);
    }
    return d;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    float feather = max(zoneFeather, 0.5);
    float zone = 1.0 - smoothstep(-feather, feather, ds_shape(p) - zoneExpand);
    float luma = fx_luma(fx_straight(orig).rgb);
    if (matteLayer_connected) {
        vec4 m = textureLod(matteLayer, uv, 0.0);
        luma = matteChannel < 0.5 ? fx_luma(fx_straight(m).rgb)
             : matteChannel < 1.5 ? m.a
             : matteChannel < 2.5 ? fx_straight(m).r : fx_straight(m).g;
    }
    float matte = smoothstep(matteBlack / 100.0, matteWhite / 100.0, luma);
    matte = pow(matte, matteGamma);
    float sel;
    if (combineMode < 0.5) sel = zone;
    else if (combineMode < 1.5) sel = matte;
    else if (combineMode < 2.5) sel = zone * matte;
    else if (combineMode < 3.5) sel = max(zone, matte);
    else sel = zone * (1.0 - matte);
    if (selInvert > 0.5) sel = 1.0 - sel;
    sel = pow(clamp(sel, 0.0, 1.0), selCurve);
    sel *= selAmount / 100.0;
    float timeGate = smoothstep(timeIn, timeIn + timeFade, aurea.time.x) *
        (1.0 - smoothstep(timeOut - timeFade, timeOut, aurea.time.x));
    if (timeOut > timeIn + 0.01) sel *= timeGate;
    // distortion field
    float amt = distortAmt / 100.0;
    vec2 disp = vec2(0.0);
    vec2 c = fx_px(zoneCenter);
    vec2 rel = p - c;
    float evol = aurea.time.x * evolSpeed + phase;
    if (distortType < 0.5) {         // turbulent displace
        vec2 np = p / max(turbSize, 1.0) + seedOff;
        float n1 = fx_fbm(np + vec2(evol * 0.13, 0.0), 4);
        float n2 = fx_fbm(np + vec2(31.7, evol * 0.11), 4);
        disp = (vec2(n1, n2) - 0.5) * 2.0 * turbAmt;
    } else if (distortType < 1.5) {  // liquify push
        vec2 dirv = fx_dir(pushAngle * AUREA_PI / 180.0);
        float fall = exp(-pow(length(rel) / max(brushRadius, 1.0), 2.0));
        disp = dirv * pushAmt * fall;
    } else if (distortType < 2.5) {  // twirl
        float r = length(rel);
        float fall = exp(-pow(r / max(brushRadius, 1.0), 2.0));
        float ang = twirlAmt * AUREA_PI / 180.0 * fall;
        disp = fx_rot(rel, ang) - rel;
    } else if (distortType < 3.5) {  // bulge / pinch
        float r = length(rel);
        float fall = exp(-pow(r / max(brushRadius, 1.0), 2.0));
        disp = rel * (bulgeAmt / 100.0) * fall;
    } else if (distortType < 4.5) {  // wave
        vec2 dirv = fx_dir(waveAngle * AUREA_PI / 180.0);
        float ph = dot(p, vec2(-dirv.y, dirv.x)) / max(waveLength, 1.0) * 6.2831853
                 + evol * waveSpeed;
        disp = dirv * sin(ph) * waveAmt;
    } else {                          // swirl noise mix
        vec2 np = p / max(turbSize, 1.0) + seedOff;
        float n1 = fx_fbm(np + vec2(evol * 0.1), 3);
        float ang = (n1 - 0.5) * twirlAmt * AUREA_PI / 90.0;
        disp = fx_rot(rel, ang * 0.2) - rel;
        disp += (vec2(fx_fbm(np + 7.0, 3), fx_fbm(np + 13.0, 3)) - 0.5) * turbAmt;
    }
    float grad = abs(fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(3.0, 0.0)))).rgb) - luma)
               + abs(fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(0.0, 3.0)))).rgb) - luma);
    float protect = 1.0 - clamp(grad * 6.0, 0.0, 1.0) * edgeProtect / 100.0;
    protect *= 1.0 - detailProtect / 200.0;
    vec2 srcUv = fx_uv(p - disp * amt * sel * protect);
    vec4 warped = fx_src(srcUv);
    vec4 col = mix(orig, warped, clamp(sel * 2.0, 0.0, 1.0));
    if (showZone > 0.5) {
        vec3 tint = mix(vec3(0.1, 0.1, 0.1), zoneColor.rgb, sel);
        col = mix(col, vec4(tint, 1.0), 0.75);
    }
    return bao_finish(col, uv, orig);
}
""" + FINISH_GLSL

shader_plugin(
    "distortion-selector", "BAO Distortion Selector 2", "BAO Distort",
    "Limit distortion to a zone: define the area with a feathered mask "
    "shape and/or a luma matte, then distort only inside it.",
    [E("combineMode", "Selector Source",
       ["Mask Zone", "Luma Matte", "Zone And Matte", "Zone Or Matte",
        "Zone Minus Matte"], 0),
     E("zoneShape", "Zone Shape", ["Ellipse", "Rectangle", "Rounded Rect", "Diamond"], 0),
     PT("zoneCenter", "Zone Center", 0.5, 0.5),
     F("zoneW", "Zone Width (px)", 10, 3000, 620, 1),
     F("zoneH", "Zone Height (px)", 10, 3000, 620, 1),
     F("zoneRot", "Zone Rotation (deg)", -180, 180, 0, 1),
     F("zoneCorner", "Zone Corner Radius (px)", 0, 600, 80, 1),
     F("zoneFeather", "Zone Feather (px)", 0, 800, 90, 1),
     F("zoneExpand", "Zone Expansion (px)", -400, 400, 0, 1),
     LIMG("matteLayer", "Luma Matte Layer"),
     E("matteChannel", "Matte Channel", ["Luma", "Alpha", "Red", "Green"], 0),
     F("matteBlack", "Matte Black Point (%)", 0, 100, 15, 1),
     F("matteWhite", "Matte White Point (%)", 0, 100, 85, 1),
     F("matteGamma", "Matte Gamma", 0.2, 4, 1, 0.01),
     F("selAmount", "Selector Amount (%)", 0, 200, 100, 1),
     B("selInvert", "Invert Selector", False),
     F("selCurve", "Selector Smoothness Curve", 0.2, 4, 1, 0.01),
     E("distortType", "Distortion",
       ["Turbulent Displace", "Liquify Push", "Twirl", "Bulge / Pinch",
        "Wave", "Noise Swirl"], 0),
     F("distortAmt", "Distortion Amount (%)", 0, 300, 100, 1),
     F("turbAmt", "Turbulence Amount (px)", 0, 600, 90, 1),
     F("turbSize", "Turbulence Size (px)", 5, 800, 140, 1),
     F("evolSpeed", "Evolution Speed", -4, 4, 0.4, 0.01),
     F("phase", "Phase", -20, 20, 0, 0.1),
     F("seedOff", "Seed", 0, 100, 3, 0.1),
     F("brushRadius", "Brush Radius (px)", 10, 1500, 340, 1),
     F("pushAmt", "Push Amount (px)", -600, 600, 140, 1),
     F("pushAngle", "Push Direction (deg)", -180, 180, 90, 1),
     F("twirlAmt", "Twirl Angle (deg)", -720, 720, 160, 1),
     F("bulgeAmt", "Bulge Amount (%)", -90, 300, 55, 1),
     F("waveAmt", "Wave Amount (px)", 0, 400, 45, 1),
     F("waveLength", "Wave Length (px)", 10, 1200, 220, 1),
     F("waveAngle", "Wave Direction (deg)", -180, 180, 0, 1),
     F("waveSpeed", "Wave Speed", -8, 8, 1.5, 0.1),
     F("timeIn", "Selector Time In (s)", 0, 60, 0, 0.1),
     F("timeOut", "Selector Time Out (s)", 0, 60, 0, 0.1),
     F("timeFade", "Selector Time Fade (s)", 0, 10, 0.5, 0.1),
     B("showZone", "Show Selector Zone", False),
     COL("zoneColor", "Zone Colour", "#33CCFF"),
     F("edgeProtect", "Edge Protection (%)", 0, 100, 50, 1),
     F("detailProtect", "Detail Protection (%)", 0, 100, 0, 1)],
    [("main.frag", DSEL_GLSL, None, {})],
    [("Melt Inside Circle", {"turbAmt": 160, "turbSize": 90, "zoneFeather": 140}),
     ("Liquify Push Right", {"distortType": 1, "pushAmt": 220, "brushRadius": 420}),
     ("Twirl Vortex", {"distortType": 2, "twirlAmt": 320, "zoneShape": 0}),
     ("Bulge Face", {"distortType": 3, "bulgeAmt": 90, "zoneW": 520, "zoneH": 520}),
     ("Pinch", {"distortType": 3, "bulgeAmt": -55}),
     ("Wave Band", {"distortType": 4, "zoneShape": 1, "zoneH": 300, "waveAmt": 70}),
     ("Luma Melt", {"combineMode": 1, "turbAmt": 130, "matteBlack": 30}),
     ("Zone And Luma", {"combineMode": 2, "turbAmt": 180, "zoneFeather": 60}),
     ("Outside Only", {"selInvert": True, "turbAmt": 110, "zoneFeather": 120}),
     ("Hard Edge Glitch Zone", {"zoneShape": 1, "zoneFeather": 2, "turbSize": 45,
                                "turbAmt": 150, "evolSpeed": 2.5}),
     ("Diamond Swirl", {"zoneShape": 3, "distortType": 5, "twirlAmt": 220}),
     ("Show Zone", {"showZone": True, "zoneFeather": 160}),
     ("Timed Reveal", {"timeIn": 0.5, "timeOut": 4.0, "timeFade": 1.0,
                       "turbAmt": 200})],
    margin=384)

# ========================================================== LAYER SCULPTOR
SCULPT_GLSL = r"""
vec2 sc_one(vec2 p, vec2 centre, float w, float h, float rot, vec2 off,
            float scl, float rotT, float amt, float feather, float fallPow) {
    float a = -rot * AUREA_PI / 180.0;
    vec2 q = fx_rot(p - centre, a);
    vec2 e = q / max(vec2(w, h) * 0.5, vec2(1.0));
    float d = (length(e) - 1.0) * min(w, h) * 0.5;
    float weight = 1.0 - smoothstep(-feather, feather, d);
    weight = pow(clamp(weight, 0.0, 1.0), fallPow);
    vec2 target = centre + off + fx_rot((p - centre) * scl,
                                        rotT * AUREA_PI / 180.0);
    return mix(p, target, weight * amt);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    float morph = inBetween / 100.0;
    if (animateMorph > 0.5) {
        float ph = fract(aurea.time.x / max(morphDur, 0.1));
        morph = morphMode < 0.5 ? ph : (ph < 0.5 ? ph * 2.0 : 2.0 - ph * 2.0);
        morph = morph * morph * (3.0 - 2.0 * morph);
    }
    float timeGate = 1.0;
    if (timeOut > timeIn + 0.01) {
        timeGate = smoothstep(timeIn, timeIn + timeFade, aurea.time.x) *
            (1.0 - smoothstep(timeOut - timeFade, timeOut, aurea.time.x));
    }
    float globalAmt = distortAmt / 100.0 * morph * timeGate;
    vec2 q = p;
    // inverse: apply sculptors in reverse with negated offsets
    if (cage3On > 0.5) q = sc_one(q, fx_px(cage3Center), cage3W, cage3H, cage3Rot,
        -vec2(cage3OffX, cage3OffY), 1.0 / max(cage3Scale / 100.0, 0.05),
        -cage3RotT, cage3Amt / 100.0 * globalAmt, cage3Feather, falloffPow);
    if (cage2On > 0.5) q = sc_one(q, fx_px(cage2Center), cage2W, cage2H, cage2Rot,
        -vec2(cage2OffX, cage2OffY), 1.0 / max(cage2Scale / 100.0, 0.05),
        -cage2RotT, cage2Amt / 100.0 * globalAmt, cage2Feather, falloffPow);
    if (cage1On > 0.5) q = sc_one(q, fx_px(cage1Center), cage1W, cage1H, cage1Rot,
        -vec2(cage1OffX, cage1OffY), 1.0 / max(cage1Scale / 100.0, 0.05),
        -cage1RotT, cage1Amt / 100.0 * globalAmt, cage1Feather, falloffPow);
    vec2 disp = q - p;
    float maxDisp = maxDispPx > 1.0 ? maxDispPx : 4000.0;
    if (noFold > 0.5) disp = clamp(disp, vec2(-maxDisp), vec2(maxDisp));
    vec2 srcUv = fx_uv(p + disp);
    vec4 warped = fx_src(srcUv);
    float stretch = clamp(length(disp) / 300.0, 0.0, 1.0);
    warped.rgb *= 1.0 + stretchShade / 100.0 * (stretch - 0.3);
    vec4 col = warped;
    if (showCages > 0.5) {
        float ring = 0.0;
        vec2 c1 = fx_px(cage1Center);
        float d1 = abs(length((p - c1) / max(vec2(cage1W, cage1H) * 0.5, vec2(1.0))) - 1.0);
        ring = max(ring, 1.0 - smoothstep(0.01, 0.03, d1));
        col = mix(col, vec4(cageColor.rgb, 1.0), ring * 0.8);
    }
    return bao_finish(col, uv, orig);
}
""" + FINISH_GLSL

def cage_params(n, cx, cy, w, h, offx, offy, on=True):
    return [B(f"cage{n}On", f"Sculptor {n} On", on),
            PT(f"cage{n}Center", f"Sculptor {n} Center", cx, cy),
            F(f"cage{n}W", f"Sculptor {n} Width (px)", 20, 3000, w, 1),
            F(f"cage{n}H", f"Sculptor {n} Height (px)", 20, 3000, h, 1),
            F(f"cage{n}Rot", f"Sculptor {n} Mask Rotation (deg)", -180, 180, 0, 1),
            F(f"cage{n}OffX", f"Sculptor {n} Move X (px)", -800, 800, offx, 1),
            F(f"cage{n}OffY", f"Sculptor {n} Move Y (px)", -800, 800, offy, 1),
            F(f"cage{n}Scale", f"Sculptor {n} Scale (%)", 20, 300, 100, 1),
            F(f"cage{n}RotT", f"Sculptor {n} Rotate (deg)", -180, 180, 0, 1),
            F(f"cage{n}Amt", f"Sculptor {n} Amount (%)", 0, 200, 100, 1),
            F(f"cage{n}Feather", f"Sculptor {n} Feather (px)", 0, 800, 120, 1)]

shader_plugin(
    "layer-sculptor", "BAO Layer Sculptor", "BAO Distort",
    "Sculpt the layer precisely with mask-shaped cages: draw a cage where "
    "you need it, move or scale it, and the layer warps to follow.",
    [F("distortAmt", "Distortion Amount (%)", 0, 200, 100, 1),
     F("falloffPow", "Falloff Curve", 0.2, 4, 1, 0.01),
     B("noFold", "No Fold (Clamp)", True),
     F("maxDispPx", "Max Displacement (px)", 0, 2000, 600, 1),
     F("inBetween", "In-Betweener Morph (%)", 0, 100, 100, 1),
     B("animateMorph", "Animate Morph", False),
     E("morphMode", "Morph Mode", ["Loop", "Ping-Pong"], 1),
     F("morphDur", "Morph Duration (s)", 0.2, 20, 2, 0.1),
     F("timeIn", "Time Selection In (s)", 0, 60, 0, 0.1),
     F("timeOut", "Time Selection Out (s)", 0, 60, 0, 0.1),
     F("timeFade", "Time Selection Fade (s)", 0, 10, 0.5, 0.1),
     F("stretchShade", "Stretch Shading (%)", 0, 100, 15, 1),
     B("showCages", "Show Cages", False),
     COL("cageColor", "Cage Colour", "#33CCFF")]
    + cage_params(1, 0.38, 0.42, 520, 520, 90, -40)
    + cage_params(2, 0.66, 0.62, 460, 460, -70, 60)
    + cage_params(3, 0.5, 0.5, 700, 380, 0, 0, on=False),
    [("main.frag", SCULPT_GLSL, None, {})],
    [("Face Slim", {"cage1W": 380, "cage1H": 560, "cage1Scale": 82,
                    "cage2On": False}),
     ("Big Head", {"cage1Center": [0.5, 0.32], "cage1Scale": 145,
                   "cage2On": False, "cage1Feather": 180}),
     ("Squeeze Middle", {"cage3On": True, "cage3Scale": 70, "cage1On": False,
                         "cage2On": False}),
     ("Twist Sculpt", {"cage1RotT": 35, "cage2RotT": -30}),
     ("Morph Halfway", {"inBetween": 50}),
     ("Animated Morph", {"animateMorph": True, "morphDur": 1.6}),
     ("Hard Cage", {"cage1Feather": 8, "cage2Feather": 8, "falloffPow": 2.2}),
     ("Feathered Melt", {"cage1Feather": 320, "cage2Feather": 320,
                         "falloffPow": 0.5, "cage1OffX": 160}),
     ("Show Cages", {"showCages": True}),
     ("Three Point Warp", {"cage3On": True, "cage3OffY": -90,
                           "cage3Scale": 115}),
     ("Stretch Up", {"cage1OffY": -180, "cage1Scale": 120, "cage2On": False}),
     ("Squash Down", {"cage1OffY": 140, "cage1Scale": 78, "cage2On": False,
                      "saturation": 125}),
     ("Timed Sculpt", {"timeIn": 0.5, "timeOut": 3.5, "timeFade": 0.8,
                       "distortAmt": 150})],
    margin=512)

# ========================================================== MASK 3D WARPER
M3D_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    // height field: blurred alpha/luma shaped by inflate + terrain
    vec4 bl = fx_blur_src(uv, inflateWidth, 24);
    float h = heightSource < 0.5 ? bl.a
            : heightSource < 1.5 ? fx_luma(fx_straight(bl).rgb) * bl.a
            : max(bl.a, fx_luma(fx_straight(bl).rgb));
    h = pow(clamp(h, 0.0, 1.0), inflateCurve);
    float terr = fx_fbm(uv * terrainScale + seedOff, 4);
    h += (terr - 0.5) * terrainAmt / 100.0 * step(0.02, bl.a);
    float bump = fx_fbm(uv * bumpScale + seedOff * 2.7, 3);
    h += (bump - 0.5) * bumpAmt / 100.0 * step(0.02, bl.a);
    return vec4(clamp(h, 0.0, 1.5), bl.a, 0.0, 1.0);
}
"""
M3D_PASS2 = r"""
float m3_h(vec2 uv) { return textureLod(m3height, uv, 0.0).r; }
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    vec2 centre = aurea.region.zw * 0.5 + vec2(offsetX, offsetY);
    // explode: voronoi cells push outward
    vec2 cellId; float cellEdge;
    float vd = fx_voronoi(uv * explodeCells + seedOff, cellId, cellEdge);
    vec2 explodeOff = vec2(0.0);
    if (explodeAmt > 0.01) {
        vec2 dirv = fx_hash2(cellId + seedOff) - 0.5;
        explodeOff = dirv * explodeAmt * 2.0;
        explodeOff += normalize(p - centre + vec2(0.001)) * explodeAmt * 0.4;
    }
    // camera orbit -> parallax direction
    float ox = orbitX * AUREA_PI / 180.0;
    float oy = orbitY * AUREA_PI / 180.0;
    vec2 viewDir = vec2(sin(oy), sin(ox)) * (camDist / max(fov, 5.0)) * 0.9;
    // distorters on sample position (bend/twist/taper/wave)
    vec2 rel = (p - centre) / max(aurea.region.zw, vec2(1.0));
    float bendA = bendAmt * AUREA_PI / 180.0;
    vec2 warped = rel;
    warped.x += bendA * rel.y * rel.y * 0.6;
    warped = fx_rot(warped, twistAmt * AUREA_PI / 180.0 * length(rel));
    warped.x *= 1.0 + taperAmt / 100.0 * rel.y;
    warped.x += sin(rel.y * waveLength + aurea.time.x * waveSpeed + wavePhase)
              * waveAmt / 1000.0;
    vec2 baseUv = warped + 0.5 + fx_uv(vec2(offsetX, offsetY) - explodeOff);
    baseUv = (baseUv - 0.5) / max(zoom / 100.0, 0.05) + 0.5;
    baseUv = fx_rot(baseUv - 0.5, orbitZ * AUREA_PI / 180.0) + 0.5;
    // march along view dir for extrude walls
    float depthPx = extrudeDepth;
    vec2 stepUv = fx_uv(viewDir * depthPx / 16.0);
    float hitH = -1.0; vec2 hitUv = baseUv; float wall = 0.0;
    for (int i = 0; i < 16; i++) {
        float fi = float(i) / 15.0;
        vec2 suv = baseUv + stepUv * float(i);
        float h = m3_h(suv);
        float level = fi * (inflateAmt / 100.0);
        if (h >= level && hitH < 0.0) {
            hitH = h; hitUv = suv;
            wall = fi;
            break;
        }
    }
    if (hitH < 0.0) {
        return bao_finish(vec4(0.0), uv, orig);
    }
    vec2 faceUv = (hitUv - 0.5) * (uvScale / 100.0) + 0.5;
    vec4 face = fx_src(faceUv);
    // normal from height gradient
    float e = 2.0 / max(aurea.region.z, 1.0);
    float hx = m3_h(hitUv + vec2(e, 0.0)) - m3_h(hitUv - vec2(e, 0.0));
    float hy = m3_h(hitUv + vec2(0.0, e)) - m3_h(hitUv - vec2(0.0, e));
    vec3 nrm = normalize(vec3(-hx * bevelAmt / 10.0, -hy * bevelAmt / 10.0, 1.0));
    vec3 lightDir = normalize(vec3(fx_dir(lightAngle * AUREA_PI / 180.0), 0.8));
    float diff = max(dot(nrm, lightDir), 0.0);
    vec3 hv = normalize(lightDir + vec3(0.0, 0.0, 1.0));
    float spec = pow(max(dot(nrm, hv), 0.0), specPower) * specAmt / 100.0;
    vec3 rgb = fx_straight(face).rgb;
    rgb = mix(rgb, faceTint.rgb, tintAmt / 100.0);
    float shade = ambient / 100.0 + diff * lightAmt / 100.0;
    rgb = rgb * shade + spec * lightColor.rgb;
    // side walls darker + tinted
    float wallMix = smoothstep(0.02, 0.35, wall) * (wall > 0.001 ? 1.0 : 0.0);
    vec3 wallRgb = mix(rgb * sideShade / 100.0, sideColor.rgb,
                       sideTintAmt / 100.0);
    rgb = mix(rgb, wallRgb, wallMix);
    float alpha = face.a * (1.0 - openMask / 100.0 * wall);
    if (explodeAmt > 0.01) alpha *= smoothstep(0.0, 0.06, cellEdge);
    vec4 col = vec4(rgb * alpha, alpha);
    if (showHeight > 0.5) col = vec4(vec3(hitH), 1.0);
    return bao_finish(col, uv, orig);
}
""" + FINISH_GLSL

shader_plugin(
    "mask-3d-warper", "BAO Mask 3D Warper", "BAO Perspective",
    "Turn the layer mask into a 3D shape: extrude, bevel and inflate it, "
    "add terrain, distort and light it under an orbiting camera.",
    [F("extrudeDepth", "Extrude Depth (px)", 0, 600, 120, 1),
     F("bevelAmt", "Bevel Amount", 0, 100, 35, 1),
     F("inflateAmt", "Inflate Amount (%)", 0, 200, 70, 1),
     F("inflateWidth", "Inflate Width (px)", 1, 300, 60, 1),
     F("inflateCurve", "Inflate Curve", 0.2, 4, 1.2, 0.01),
     E("heightSource", "Height Source", ["Alpha (Mask)", "Luma", "Alpha + Luma"], 0),
     F("terrainAmt", "Terrain Amount (%)", 0, 200, 0, 1),
     F("terrainScale", "Terrain Scale", 1, 60, 9, 0.5),
     F("bumpAmt", "Bump Amount (%)", 0, 200, 25, 1),
     F("bumpScale", "Bump Scale", 1, 120, 42, 1),
     F("seedOff", "Seed", 0, 100, 5, 0.1),
     F("bendAmt", "Distorter Bend (deg)", -180, 180, 0, 1),
     F("twistAmt", "Distorter Twist (deg)", -360, 360, 0, 1),
     F("taperAmt", "Distorter Taper (%)", -90, 200, 0, 1),
     F("waveAmt", "Distorter Wave (px)", 0, 200, 0, 1),
     F("waveLength", "Wave Length", 1, 60, 14, 0.5),
     F("wavePhase", "Wave Phase", -20, 20, 0, 0.1),
     F("waveSpeed", "Wave Speed", -8, 8, 0, 0.1),
     F("explodeAmt", "Explode Amount (px)", 0, 400, 0, 1),
     F("explodeCells", "Explode Cells", 2, 40, 10, 0.5),
     F("orbitX", "Camera Orbit X (deg)", -80, 80, 18, 1),
     F("orbitY", "Camera Orbit Y (deg)", -80, 80, -24, 1),
     F("orbitZ", "Camera Roll (deg)", -180, 180, 0, 1),
     F("fov", "Camera FOV (deg)", 10, 120, 50, 1),
     F("camDist", "Camera Distance", 100, 3000, 900, 10),
     F("zoom", "Zoom (%)", 20, 300, 100, 1),
     F("offsetX", "Offset X (px)", -600, 600, 0, 1),
     F("offsetY", "Offset Y (px)", -600, 600, 0, 1),
     F("lightAngle", "Light Angle (deg)", -180, 180, -45, 1),
     F("lightAmt", "Light Amount (%)", 0, 200, 75, 1),
     COL("lightColor", "Light Colour", "#FFFFFF"),
     F("ambient", "Ambient (%)", 0, 150, 45, 1),
     F("specAmt", "Specular (%)", 0, 200, 40, 1),
     F("specPower", "Specular Power", 2, 200, 42, 1),
     COL("faceTint", "Face Tint", "#FFFFFF"),
     F("tintAmt", "Face Tint Amount (%)", 0, 100, 0, 1),
     COL("sideColor", "Side Colour", "#334455"),
     F("sideTintAmt", "Side Tint Amount (%)", 0, 100, 35, 1),
     F("sideShade", "Side Shade (%)", 0, 100, 55, 1),
     B("showHeight", "Show Height Map", False),
     F("uvScale", "UV Scale (%)", 10, 400, 100, 1),
     F("openMask", "Open Mask Fade (%)", 0, 100, 0, 1)],
    [("pass1.frag", M3D_PASS1, 0.5, {}),
     ("pass2.frag", M3D_PASS2, None, {"m3height": "m3height"})],
    [("Inflated Balloon", {"inflateAmt": 130, "inflateWidth": 130, "orbitX": 10,
                           "orbitY": -14, "specAmt": 80}),
     ("Deep Extrude", {"extrudeDepth": 320, "orbitY": -42, "sideTintAmt": 70}),
     ("Flat Bevel Logo", {"extrudeDepth": 36, "bevelAmt": 80, "inflateAmt": 25,
                          "orbitX": 6, "orbitY": -8}),
     ("Terrain Relief", {"terrainAmt": 110, "terrainScale": 7, "heightSource": 1,
                         "lightAngle": -70}),
     ("Bumpy Clay", {"bumpAmt": 120, "bumpScale": 26, "ambient": 60,
                     "specAmt": 15}),
     ("Exploded", {"explodeAmt": 90, "explodeCells": 12}),
     ("Twisted Totem", {"twistAmt": 90, "extrudeDepth": 200}),
     ("Bent Banner", {"bendAmt": 55, "waveAmt": 40, "waveSpeed": 1.2}),
     ("Tapered Tower", {"taperAmt": -45, "orbitX": 28}),
     ("Golden Sides", {"sideColor": "#CC8822", "sideTintAmt": 85,
                       "lightColor": "#FFE0B0"}),
     ("Top Down", {"orbitX": 55, "orbitY": 0, "extrudeDepth": 180}),
     ("Height Map", {"showHeight": True, "terrainAmt": 60}),
     ("Neon Rim", {"glowAmt": 70, "glowRadius": 55, "saturation": 150,
                   "sideColor": "#00CCFF", "sideTintAmt": 80})],
    margin=640)

# =========================================================== MASK AVENGER
AVENGER_GLSL = r"""
vec2 av_vert(int i) {
    float t = aurea.time.x * wiggleSpeed;
    vec2 base = i == 0 ? vert1 : i == 1 ? vert2 : i == 2 ? vert3 :
                i == 3 ? vert4 : i == 4 ? vert5 : i == 5 ? vert6 :
                i == 6 ? vert7 : vert8;
    vec2 px = fx_px(base);
    if (shapePreset > 0.5) {
        float ang0 = float(i) / 8.0 * 6.2831853 - 1.5707963;
        float rr = shapePreset < 1.5 ? 0.34 + 0.05 * sin(ang0 * 3.0)
            : shapePreset < 2.5 ? (mod(float(i), 2.0) < 0.5 ? 0.38 : 0.18)
            : shapePreset < 3.5 ? 0.30 + 0.10 * sin(ang0 + 1.57)
            : 0.36;
        px = fx_px(vec2(0.5) + vec2(cos(ang0), sin(ang0)) * rr);
    }
    if (vertexSnap > 0.5) px = floor(px / vertexSnap + 0.5) * vertexSnap;
    if (wiggleAmt > 0.01) {
        float fi = float(i);
        px += vec2(sin(t * 1.7 + fi * 2.39 + seedOff),
                   cos(t * 1.3 + fi * 3.71 + seedOff)) * wiggleAmt;
    }
    // 3D tilt of the mask plane
    vec2 c = aurea.region.zw * 0.5;
    vec2 rel = px - c;
    rel.x *= cos(tiltY * AUREA_PI / 180.0);
    rel.y *= cos(tiltX * AUREA_PI / 180.0);
    rel = fx_rot(rel, maskRot * AUREA_PI / 180.0);
    return c + rel * (maskScale / 100.0) + vec2(maskOffX, maskOffY);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    int n = int(clamp(vertexCount, 3.0, 8.0));
    float minDist = 1e6;
    float winding = 0.0;
    float tanDist = 1e6;
    for (int i = 0; i < 8; i++) {
        if (i >= n) break;
        int j = (i + 1) % 8;
        if (closedPath < 0.5 && i == n - 1) break;
        if (j >= n) j = 0;
        vec2 a = av_vert(i);
        vec2 b = av_vert(j);
        // tangent handles from tension
        vec2 mid = (a + b) * 0.5;
        vec2 nrm = normalize(vec2(-(b.y - a.y), b.x - a.x) + vec2(0.001));
        vec2 ctrl = mid + nrm * length(b - a) * tangentAmt / 200.0 *
                    (0.4 + pathSmooth / 100.0);
        vec2 prev = a;
        for (int s = 1; s <= 6; s++) {
            float t = float(s) / 6.0;
            vec2 q = mix(mix(a, ctrl, t), mix(ctrl, b, t), t);
            vec2 ab = q - prev;
            float tt = clamp(dot(p - prev, ab) / max(dot(ab, ab), 1.0), 0.0, 1.0);
            minDist = min(minDist, length(p - (prev + ab * tt)));
            prev = q;
        }
        tanDist = min(tanDist, length(p - ctrl));
        // winding sign (crossing)
        if ((a.y > p.y) != (b.y > p.y)) {
            float xint = a.x + (p.y - a.y) / (b.y - a.y) * (b.x - a.x);
            if (p.x < xint) winding = 1.0 - winding;
        }
    }
    float signedD = (winding > 0.5 ? -minDist : minDist) - expansion;
    if (closedPath < 0.5) signedD = minDist - expansion;
    float feather = max(maskFeather, 0.5);
    float inside = 1.0 - smoothstep(-feather, feather, signedD);
    if (invertMask > 0.5) inside = 1.0 - inside;
    float stroke = (1.0 - smoothstep(strokeWidth * 0.5,
                    strokeWidth * 0.5 + feather, minDist)) * step(0.5, strokeWidth);
    vec4 col = orig;
    float mAmt = maskOpacity / 100.0;
    if (maskMode < 0.5) {            // Add (reveal inside)
        col.a *= mix(1.0, inside, mAmt);
        col.rgb *= mix(1.0, inside, mAmt);
    } else if (maskMode < 1.5) {     // Subtract
        float keep = mix(1.0, 1.0 - inside, mAmt);
        col.a *= keep; col.rgb *= keep;
    } else if (maskMode < 2.5) {     // Intersect with soft edge glow
        col.a *= mix(1.0, inside, mAmt);
        col.rgb = col.rgb * mix(1.0, inside, mAmt) +
                  edgeColor.rgb * (inside * (1.0 - inside) * 4.0) * edgeGlow / 100.0;
    } else {                          // Fill shape with colour/gradient
        vec3 fill = mix(fillColor1.rgb, fillColor2.rgb,
                        clamp(uv.y + fillAngle / 360.0, 0.0, 1.0));
        float srcMix = fillSourceMix / 100.0;
        fill = mix(fill, fx_straight(orig).rgb, srcMix);
        col = mix(col, vec4(fill * inside, inside), mAmt);
    }
    if (strokeWidth > 0.5) {
        col = mix(col, vec4(strokeColor.rgb * stroke, stroke),
                  stroke * (strokeOpacity / 100.0));
    }
    if (previewMode > 0.5) {
        float ri = readerPos / 100.0 * float(n);
        int r0 = int(floor(ri)) % 8; int r1 = (r0 + 1) % 8;
        vec2 rp = mix(av_vert(r0), av_vert(r1), fract(ri));
        col = mix(col, vec4(0.2, 1.0, 0.4, 1.0),
                  1.0 - smoothstep(5.0, 8.0, length(p - rp)));
        float vDots = 0.0;
        for (int i = 0; i < 8; i++) {
            if (i >= n) break;
            vDots = max(vDots, 1.0 - smoothstep(4.0, 7.0, length(p - av_vert(i))));
        }
        float line = 1.0 - smoothstep(1.0, 2.5, minDist);
        float tDots = (1.0 - smoothstep(3.0, 6.0, tanDist)) * step(0.5, showTangents);
        col = mix(col, vec4(1.0, 0.2, 0.3, 1.0), line * 0.9);
        col = mix(col, vec4(1.0, 0.85, 0.2, 1.0), vDots);
        col = mix(col, vec4(0.2, 0.8, 1.0, 1.0), tDots * 0.9);
    }
    return bao_finish(col, uv, orig);
}
""" + FINISH_GLSL

shader_plugin(
    "mask-avenger", "BAO Mask Avenger 2", "BAO Mask",
    "Free every mask vertex: an editable 8-vertex path with tangent "
    "control, wiggle, 3D tilt and add, subtract, intersect or fill modes.",
    [I("vertexCount", "Vertex Count", 3, 8, 6),
     B("closedPath", "Closed Path", True),
     PT("vert1", "Vertex 1", 0.50, 0.12), PT("vert2", "Vertex 2", 0.80, 0.28),
     PT("vert3", "Vertex 3", 0.88, 0.58), PT("vert4", "Vertex 4", 0.68, 0.85),
     PT("vert5", "Vertex 5", 0.36, 0.88), PT("vert6", "Vertex 6", 0.14, 0.60),
     PT("vert7", "Vertex 7", 0.20, 0.30), PT("vert8", "Vertex 8", 0.50, 0.50),
     F("tangentAmt", "Tangent Tension (%)", -100, 100, 18, 1),
     E("maskMode", "Mask Mode", ["Add", "Subtract", "Intersect", "Fill"], 0),
     F("maskFeather", "Mask Feather (px)", 0, 400, 6, 1),
     F("expansion", "Mask Expansion (px)", -300, 300, 0, 1),
     B("invertMask", "Invert Mask", False),
     F("maskOpacity", "Mask Opacity (%)", 0, 100, 100, 1),
     F("maskScale", "Mask Scale (%)", 10, 300, 100, 1),
     F("maskRot", "Mask Rotation (deg)", -180, 180, 0, 1),
     F("maskOffX", "Mask Offset X (px)", -600, 600, 0, 1),
     F("maskOffY", "Mask Offset Y (px)", -600, 600, 0, 1),
     F("tiltX", "3D Tilt X (deg)", -80, 80, 0, 1),
     F("tiltY", "3D Tilt Y (deg)", -80, 80, 0, 1),
     F("wiggleAmt", "Vertex Wiggle (px)", 0, 200, 0, 1),
     F("wiggleSpeed", "Wiggle Speed", 0, 8, 1.2, 0.1),
     F("seedOff", "Seed", 0, 100, 7, 0.1),
     F("strokeWidth", "Stroke Width (px)", 0, 120, 0, 1),
     COL("strokeColor", "Stroke Colour", "#FF3355"),
     F("strokeOpacity", "Stroke Opacity (%)", 0, 100, 100, 1),
     COL("fillColor1", "Fill Colour 1", "#FF8833"),
     COL("fillColor2", "Fill Colour 2", "#7733FF"),
     F("fillAngle", "Fill Gradient Angle (deg)", -180, 180, 0, 1),
     F("fillSourceMix", "Fill Source Mix (%)", 0, 100, 25, 1),
     COL("edgeColor", "Edge Glow Colour", "#33CCFF"),
     F("edgeGlow", "Edge Glow (%)", 0, 200, 60, 1),
     B("previewMode", "Mask Preview", False),
     B("showTangents", "Show Tangents", True),
     F("readerPos", "Mask Reader Position (%)", 0, 100, 25, 1),
     F("vertexSnap", "Vertex Snap (px)", 0, 100, 0, 1),
     F("pathSmooth", "Path Smoothness (%)", 0, 100, 50, 1),
     E("shapePreset", "Shape Preset",
       ["Custom", "Blob", "Star", "Heart-ish", "Polygon"], 0)],
    [("main.frag", AVENGER_GLSL, None, {})],
    [("Soft Blob Mask", {"maskFeather": 60, "tangentAmt": 45}),
     ("Subtract Hole", {"maskMode": 1, "maskScale": 62, "maskFeather": 24}),
     ("Neon Intersect", {"maskMode": 2, "edgeGlow": 160, "glowAmt": 40}),
     ("Gradient Fill", {"maskMode": 3, "fillSourceMix": 0}),
     ("Stroked Outline", {"strokeWidth": 14, "maskMode": 3, "fillSourceMix": 85}),
     ("Wiggling Blob", {"wiggleAmt": 42, "wiggleSpeed": 1.8, "maskFeather": 30}),
     ("3D Tilted Mask", {"tiltX": 38, "tiltY": -30, "maskMode": 2}),
     ("Triangle Cut", {"vertexCount": 3, "vert1": [0.5, 0.08],
                       "vert2": [0.9, 0.85], "vert3": [0.1, 0.85],
                       "tangentAmt": 0}),
     ("Open Path Stroke", {"closedPath": False, "strokeWidth": 22,
                           "maskOpacity": 0, "vertexCount": 5}),
     ("Preview Vertices", {"previewMode": True}),
     ("Expanded Feather", {"expansion": 70, "maskFeather": 90}),
     ("Shrunk Vignette Shape", {"expansion": -80, "maskFeather": 120,
                                "invertMask": True}),
     ("Spiky Star", {"tangentAmt": -65, "vertexCount": 8,
                     "vert8": [0.5, 0.2], "maskMode": 2, "edgeGlow": 100})],
    margin=384)

# ============================================================= MASK BRUSH
BRUSH_COMMON = r"""
vec2 mb_path(float t) {
    vec2 a = fx_px(pathP1); vec2 b = fx_px(pathP2);
    vec2 c = fx_px(pathP3); vec2 d = fx_px(pathP4);
    float u = 1.0 - t;
    return u*u*u*a + 3.0*u*u*t*b + 3.0*u*t*t*c + t*t*t*d;
}
vec2 mb_tangent(float t) {
    vec2 a = fx_px(pathP1); vec2 b = fx_px(pathP2);
    vec2 c = fx_px(pathP3); vec2 d = fx_px(pathP4);
    float u = 1.0 - t;
    vec2 v = 3.0*u*u*(b-a) + 6.0*u*t*(c-b) + 3.0*t*t*(d-c);
    float l = length(v);
    return l > 0.001 ? v / l : vec2(1.0, 0.0);
}
float mb_stamp(vec2 q, float size) {
    float r = length(q) / max(size, 1.0);
    float d;
    if (tipShape < 0.5) d = r;                                   // round
    else if (tipShape < 1.5) d = max(abs(q.x), abs(q.y)) / max(size, 1.0);
    else if (tipShape < 2.5) {                                   // diamond
        d = (abs(q.x) + abs(q.y)) / max(size, 1.0);
    } else if (tipShape < 3.5) {                                 // star
        float ang = atan(q.y, q.x);
        float rr = 0.72 + 0.28 * cos(ang * 5.0);
        d = r / rr;
    } else if (tipShape < 4.5) {                                 // leaf
        vec2 e = q / max(vec2(size, size * 0.45), vec2(1.0));
        d = length(e);
    } else {                                                     // ring
        d = abs(r - 0.72) / 0.28;
    }
    float hard = clamp(hardness / 100.0, 0.0, 0.98);
    return 1.0 - smoothstep(hard, 1.0, d);
}
vec3 mb_color(float t, float idx, vec2 atUv) {
    vec3 col;
    if (colorMode < 0.5) col = mix(color1.rgb, color2.rgb, t);
    else if (colorMode < 1.5) col = color1.rgb;
    else if (colorMode < 2.5) {
        col = fx_straight(fx_src(atUv)).rgb;
    } else {
        float h = fx_hash1(idx * 7.31 + seedOff);
        col = fx_hsv2rgb(vec3(h, 0.75, 1.0));
    }
    float hj = (fx_hash1(idx * 3.17 + seedOff) - 0.5) * hueJitter / 180.0;
    vec3 hsv = fx_rgb2hsv(max(col, vec3(0.0)));
    hsv.x = fract(hsv.x + hj);
    hsv.z *= 1.0 + (fx_hash1(idx * 5.71 + seedOff) - 0.5) * brightJitter / 50.0;
    return fx_hsv2rgb(hsv);
}
"""
BRUSH_GLSL = BRUSH_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    // nearest t on path
    float bestT = 0.0; float bestD = 1e12;
    for (int i = 0; i <= 24; i++) {
        float t = float(i) / 24.0;
        vec2 q = mb_path(t) - p;
        float d = dot(q, q);
        if (d < bestD) { bestD = d; bestT = t; }
    }
    float lo = max(bestT - 0.045, 0.0); float hi = min(bestT + 0.045, 1.0);
    for (int i = 0; i < 8; i++) {
        float m1 = mix(lo, hi, 0.382); float m2 = mix(lo, hi, 0.618);
        vec2 q1 = mb_path(m1) - p; vec2 q2 = mb_path(m2) - p;
        if (dot(q1, q1) < dot(q2, q2)) hi = m2; else lo = m1;
    }
    float tNear = 0.5 * (lo + hi);
    float count = max(brushCount, 1.0);
    float idxNear = pow(tNear, spacingEase) * count;
    vec4 acc = vec4(0.0);
    int blurTaps = int(clamp(motionBlur, 0.0, 4.0));
    for (int k = -2; k <= 2; k++) {
        float idx = floor(idxNear) + float(k);
        if (idx < 0.0 || idx >= count) continue;
        float t = pow((idx + 0.5) / count, 1.0 / spacingEase);
        if (t < revealStart / 100.0 || t > revealEnd / 100.0) continue;
        float revealFade = smoothstep(revealStart / 100.0,
            revealStart / 100.0 + revealSoft / 100.0, t) *
            (1.0 - smoothstep(revealEnd / 100.0 - revealSoft / 100.0,
                              revealEnd / 100.0, t));
        vec2 centre = mb_path(t);
        vec2 tanv = mb_tangent(t);
        float j1 = fx_hash1(idx * 1.93 + seedOff) - 0.5;
        float j2 = fx_hash1(idx * 2.87 + seedOff) - 0.5;
        centre += vec2(-tanv.y, tanv.x) * j1 * posJitter;
        float size = brushSize * (1.0 + j2 * sizeJitter / 50.0);
        size *= mix(sizeStart, sizeEnd, t) / 100.0;
            size *= mix(1.0, revealFade, growIn / 100.0);
        size *= mix(1.0, revealFade, growIn / 100.0);
        float rot = brushRot * AUREA_PI / 180.0 + j1 * rotJitter * AUREA_PI / 90.0;
        if (alignPath > 0.5) rot += atan(tanv.y, tanv.x);
        float squash = 1.0 + squashAmt / 100.0 *
            sin(t * 6.2831853 * squashFreq + (aurea.time.x + timeOffset) * squashSpeed);
        for (int mb = 0; mb <= 4; mb++) {
            if (mb > blurTaps) break;
            float bt = t + (float(mb) - float(blurTaps) * 0.5) * blurSpan / 1000.0;
            vec2 bc = mb_path(clamp(bt, 0.0, 1.0)) +
                      vec2(-tanv.y, tanv.x) * j1 * posJitter;
            vec2 q = fx_rot(p - bc, -rot);
            q.x /= max(squash, 0.1);
            q.y *= sqrt(max(squash, 0.1));
            q.x /= max(stretchTip / 100.0, 0.05);
            q.y /= max(cos(tilt3d * AUREA_PI / 180.0), 0.15);
            float a = mb_stamp(q, size) * (brushOpacity / 100.0) *
                      (1.0 + j2 * opacityJitter / 50.0) * revealFade /
                      float(blurTaps + 1);
            a = clamp(a, 0.0, 1.0);
            vec3 col = mb_color(t, idx, fx_uv(bc));
            acc = fx_composite(vec4(col * a, a), acc, blendStamps);
        }
    }
    vec4 col = fx_composite(acc, orig * (sourceBehind / 100.0), 0.0);
    if (showPath > 0.5) {
        float dPath = length(p - mb_path(tNear));
        col = mix(col, vec4(1.0, 0.2, 0.3, 1.0),
                  (1.0 - smoothstep(1.0, 2.5, dPath)) * 0.8);
    }
    return bao_finish(col, uv, orig);
}
""" + FINISH_GLSL

def brush_params(count_dflt, size_dflt):
    return [PT("pathP1", "Path Point 1", 0.08, 0.75),
     PT("pathP2", "Path Point 2", 0.35, 0.15),
     PT("pathP3", "Path Point 3", 0.65, 0.85),
     PT("pathP4", "Path Point 4", 0.92, 0.30),
     E("tipShape", "Brush Tip Shape",
       ["Round", "Square", "Diamond", "Star", "Leaf", "Ring"], 0),
     F("brushCount", "Brush Count", 1, 400, count_dflt, 1),
     F("brushSize", "Brush Size (px)", 2, 600, size_dflt, 1),
     F("hardness", "Brush Hardness (%)", 0, 100, 55, 1),
     F("stretchTip", "Tip Stretch (%)", 10, 400, 100, 1),
     F("sizeStart", "Size At Start (%)", 0, 300, 100, 1),
     F("sizeEnd", "Size At End (%)", 0, 300, 100, 1),
     F("brushRot", "Brush Rotation (deg)", -180, 180, 0, 1),
     B("alignPath", "Align To Path", True),
     F("brushOpacity", "Brush Opacity (%)", 0, 100, 90, 1),
     E("colorMode", "Colour Mode",
       ["Gradient Along Path", "Solid", "Sample Source", "Random Hue"], 0),
     COL("color1", "Colour 1", "#FF5533"),
     COL("color2", "Colour 2", "#3366FF"),
     F("sizeJitter", "Size Jitter (%)", 0, 100, 25, 1),
     F("rotJitter", "Rotation Jitter (deg)", 0, 180, 20, 1),
     F("posJitter", "Position Jitter (px)", 0, 300, 12, 1),
     F("opacityJitter", "Opacity Jitter (%)", 0, 100, 15, 1),
     F("hueJitter", "Hue Jitter (deg)", 0, 180, 12, 1),
     F("brightJitter", "Brightness Jitter (%)", 0, 100, 15, 1),
     F("seedOff", "Seed", 0, 100, 11, 0.1),
     F("revealStart", "Reveal Start (%)", 0, 100, 0, 1),
     F("revealEnd", "Reveal End (%)", 0, 100, 100, 1),
     F("revealSoft", "Reveal Softness (%)", 0, 50, 4, 0.5),
     F("squashAmt", "Squash And Stretch (%)", 0, 100, 25, 1),
     F("squashFreq", "Squash Frequency", 0, 20, 3, 0.5),
     F("squashSpeed", "Squash Speed", 0, 12, 2, 0.1),
     I("motionBlur", "Motion Blur Samples", 0, 4, 2),
     F("blurSpan", "Motion Blur Span", 0, 100, 18, 1),
     F("tilt3d", "3D Tilt (deg)", -80, 80, 0, 1),
     F("sourceBehind", "Source Behind (%)", 0, 100, 100, 1),
     B("showPath", "Show Path", False),
     F("spacingEase", "Spacing Ease", 0.2, 4, 1, 0.01),
     F("timeOffset", "Time Offset (s)", -10, 10, 0, 0.1),
     F("growIn", "Grow In (%)", 0, 100, 0, 1),
     E("blendStamps", "Stamp Blending", BLENDS, 0)]

shader_plugin(
    "mask-brush", "BAO Mask Brush", "BAO Generate",
    "Align custom brushes along a mask path: dynamic paint strokes with "
    "jitter, squash and stretch, motion blur and reveal.",
    brush_params(46, 54),
    [("main.frag", BRUSH_GLSL, None, {})],
    [("Paint Stroke", {"brushCount": 90, "brushSize": 42, "hardness": 35,
                       "color1": "#FFAA22", "color2": "#FF2266"}),
     ("Dotted Trail", {"brushCount": 26, "brushSize": 34, "hardness": 90,
                       "sizeJitter": 5, "posJitter": 0}),
     ("Star Confetti", {"tipShape": 3, "colorMode": 3, "brushCount": 60,
                        "rotJitter": 90, "alignPath": False}),
     ("Leaf Vine", {"tipShape": 4, "color1": "#33AA44", "color2": "#BBEE66",
                    "brushCount": 70, "stretchTip": 160}),
     ("Ring Bubbles", {"tipShape": 5, "hardness": 70, "brushSize": 70,
                       "brushCount": 34, "color1": "#66DDFF",
                       "color2": "#2266FF"}),
     ("Write On Reveal", {"revealEnd": 58, "revealSoft": 10, "brushCount": 80}),
     ("Tapered Brush", {"sizeStart": 25, "sizeEnd": 150, "brushCount": 80}),
     ("Source Sampled", {"colorMode": 2, "brushSize": 64, "brushCount": 60}),
     ("Squashy Toon", {"squashAmt": 75, "squashFreq": 5, "tipShape": 0,
                       "hardness": 85}),
     ("Motion Smear", {"motionBlur": 4, "blurSpan": 55, "brushCount": 40}),
     ("Square Mosaic Path", {"tipShape": 1, "hardness": 95, "brushCount": 55,
                             "colorMode": 3}),
     ("Diamond Chain", {"tipShape": 2, "brushCount": 36, "brushSize": 48,
                        "alignPath": True}),
     ("Glow Trail", {"glowAmt": 90, "glowRadius": 60, "brushSize": 38,
                     "color1": "#FFEE88", "color2": "#FF8800"})],
    margin=384)

# ======================================================== MASK BRUSH FILL
FILL_GLSL = BRUSH_COMMON + r"""
float mf_inside(vec2 p) {
    // closed shape: ellipse from path points bounding box, or polygon
    vec2 c = (fx_px(pathP1) + fx_px(pathP4)) * 0.5;
    vec2 size = abs(fx_px(pathP4) - fx_px(pathP1)) * 0.5;
    vec2 q = fx_rot(p - c, -fillRot * AUREA_PI / 180.0);
    float d;
    if (fillShape < 0.5) {
        vec2 e = q / max(size, vec2(1.0));
        d = (length(e) - 1.0) * min(size.x, size.y);
    } else if (fillShape < 1.5) {
        vec2 dd = abs(q) - size;
        d = length(max(dd, vec2(0.0))) + min(max(dd.x, dd.y), 0.0);
    } else {
        d = (abs(q.x) / max(size.x, 1.0) + abs(q.y) / max(size.y, 1.0) - 1.0)
            * min(size.x, size.y);
    }
    return 1.0 - smoothstep(-fillFeather, fillFeather, d - fillExpand);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = fx_px(uv);
    float inside = mf_inside(p);
    vec2 pat = fx_rot(p, -patternRot * AUREA_PI / 180.0) +
               vec2(patternOffX, patternOffY);
    float cell = max(patternSpacing, 4.0);
    pat = sign(pat) * pow(abs(pat) / 400.0, vec2(spacingEase)) * 400.0;
    vec2 cellId = floor(pat / cell);
    vec4 acc = vec4(0.0);
    for (int cy = -1; cy <= 1; cy++) {
        for (int cx = -1; cx <= 1; cx++) {
            vec2 id = cellId + vec2(float(cx), float(cy));
            float h1 = fx_hash(id + seedOff);
            float h2 = fx_hash(id + seedOff + 19.19);
            if (h1 > density / 100.0 * clamp(brushCount / 100.0, 0.05, 2.0)) continue;
            vec2 centrePat = (id + 0.5) * cell +
                (vec2(h1, h2) - 0.5) * (scatterAmt * cell / 50.0 + posJitter);
            if (patternMode > 0.5 && patternMode < 1.5) {
                centrePat.x += mod(id.y, 2.0) * cell * 0.5;   // brick offset
            }
            vec2 centre = fx_rot(centrePat - vec2(patternOffX, patternOffY),
                                 patternRot * AUREA_PI / 180.0);
            float idx = id.x * 57.0 + id.y * 131.0;
            float t = clamp(centre.x / max(aurea.region.z, 1.0), 0.0, 1.0);
            if (revealMode > 0.5) {
                float rr = length(centre - aurea.region.zw * 0.5) /
                           max(aurea.region.z, 1.0);
                t = clamp(rr * 1.6, 0.0, 1.0);
            }
            if (t < revealStart / 100.0 || t > revealEnd / 100.0) continue;
            float size = brushSize * (1.0 + (h2 - 0.5) * sizeJitter / 50.0);
            size *= mix(sizeStart, sizeEnd, t) / 100.0;
            float rFade = smoothstep(revealStart / 100.0,
                revealStart / 100.0 + revealSoft / 100.0, t) *
                (1.0 - smoothstep(revealEnd / 100.0 - revealSoft / 100.0,
                                  revealEnd / 100.0, t));
            size *= mix(1.0, rFade, growIn / 100.0);
            float rot = brushRot * AUREA_PI / 180.0 +
                        (h1 - 0.5) * rotJitter * AUREA_PI / 90.0 +
                        patternRot * AUREA_PI / 180.0 +
                        (alignPath > 0.5 ? fillRot * AUREA_PI / 180.0 : 0.0);
            float squash = 1.0 + squashAmt / 100.0 *
                sin(idx * squashFreq + (aurea.time.x + timeOffset) * squashSpeed);
            vec2 q = fx_rot(p - centre, -rot);
            q.x /= max(squash, 0.1) * max(stretchTip / 100.0, 0.05);
            q.y *= sqrt(max(squash, 0.1));
            q.y /= max(cos(tilt3d * AUREA_PI / 180.0), 0.15);
            float stampA = mb_stamp(q, size);
            if (motionBlur > 0.5) {
                vec2 mq = q + vec2(blurSpan * 0.4, 0.0);
                stampA = (stampA + mb_stamp(mq, size)) * 0.5;
            }
            float a = stampA * (brushOpacity / 100.0) *
                      (1.0 + (h1 - 0.5) * opacityJitter / 50.0);
            a = clamp(a, 0.0, 1.0) * inside;
            vec3 col = mb_color(t, idx, fx_uv(centre));
            acc = fx_composite(vec4(col * a * rFade, a * rFade), acc, blendStamps);
        }
    }
    vec4 base = orig * (sourceBehind / 100.0);
    if (fillBase > 0.5) {
        vec3 bc = mix(color2.rgb, color1.rgb, uv.y);
        base = fx_composite(vec4(bc * inside, inside), base, 0.0);
    }
    vec4 col = fx_composite(acc, base, 0.0);
    if (showPath > 0.5) {
        float edge = inside * (1.0 - inside) * 4.0;
        col = mix(col, vec4(1.0, 0.2, 0.3, 1.0), edge * 0.8);
    }
    return bao_finish(col, uv, orig);
}
""" + FINISH_GLSL

shader_plugin(
    "mask-brush-fill", "BAO Mask Brush Fill", "BAO Generate",
    "Fill a closed mask path with brushes to create dynamic patterns "
    "and textures that follow the shape.",
    brush_params(100, 40)[:4] + [
     E("fillShape", "Fill Shape", ["Ellipse", "Rectangle", "Diamond"], 0),
     F("fillRot", "Shape Rotation (deg)", -180, 180, 0, 1),
     F("fillFeather", "Shape Feather (px)", 0, 400, 4, 1),
     F("fillExpand", "Shape Expansion (px)", -300, 300, 0, 1),
     B("fillBase", "Fill Base Colour", False),
     E("patternMode", "Pattern Mode", ["Grid", "Brick Offset", "Scatter"], 2),
     F("patternSpacing", "Pattern Spacing (px)", 8, 600, 74, 1),
     F("patternRot", "Pattern Rotation (deg)", -180, 180, 0, 1),
     F("patternOffX", "Pattern Offset X (px)", -600, 600, 0, 1),
     F("patternOffY", "Pattern Offset Y (px)", -600, 600, 0, 1),
     F("density", "Density (%)", 0, 100, 88, 1),
     F("scatterAmt", "Scatter Amount (%)", 0, 100, 55, 1),
     E("revealMode", "Reveal Mode", ["Left To Right", "From Center"], 0),
    ] + brush_params(100, 40)[4:],
    [("pass1.frag", FILL_GLSL, None, {})],
    [("Confetti Fill", {"tipShape": 1, "colorMode": 3, "patternSpacing": 58,
                        "brushSize": 30, "rotJitter": 120}),
     ("Polka Dots", {"patternMode": 0, "scatterAmt": 0, "brushSize": 30,
                     "patternSpacing": 84, "hardness": 90, "sizeJitter": 0,
                     "posJitter": 0}),
     ("Brick Pattern", {"patternMode": 1, "tipShape": 1, "stretchTip": 190,
                        "brushSize": 34, "patternSpacing": 76, "scatterAmt": 4}),
     ("Star Field", {"tipShape": 3, "color1": "#FFDD55", "color2": "#FF8833",
                     "fillBase": True, "density": 70}),
     ("Leaf Texture", {"tipShape": 4, "color1": "#2E8B3A", "color2": "#9EDB6A",
                       "brushSize": 56, "patternSpacing": 62}),
     ("Ring Pattern", {"tipShape": 5, "hardness": 75, "brushSize": 52,
                       "patternSpacing": 92, "scatterAmt": 15}),
     ("Dense Paint", {"density": 100, "brushSize": 72, "patternSpacing": 52,
                      "hardness": 30}),
     ("Sparse Sprinkle", {"density": 38, "brushSize": 26,
                          "patternSpacing": 96, "colorMode": 3}),
     ("Rect Poster", {"fillShape": 1, "fillBase": True, "tipShape": 2,
                      "patternRot": 18}),
     ("Diamond Fill", {"fillShape": 2, "tipShape": 2, "alignPath": False,
                       "rotJitter": 0, "brushRot": 45}),
     ("Center Reveal", {"revealMode": 1, "revealEnd": 62}),
     ("Source Texture", {"colorMode": 2, "brushSize": 58,
                         "patternSpacing": 66, "hardness": 45}),
     ("Glow Pattern", {"glowAmt": 75, "glowRadius": 48, "fillBase": True,
                       "color1": "#FFEE88", "color2": "#221133"})],
    margin=384)

# ==================================================== PERSPECTIVE CHANGER
PERSP_GLSL = r"""
vec3 pc_homography(vec2 s1, vec2 s2, vec2 s3, vec2 s4,
                   vec2 d1, vec2 d2, vec2 d3, vec2 d4, vec2 p) {
    // solve via basis method: map p from dst quad back to src quad
    vec2 e1 = d2 - d1; vec2 e2 = d4 - d1; vec2 e3 = d1 - d2 + d3 - d4;
    float den = e1.x * e2.y - e1.y * e2.x;
    vec2 g = vec2((e3.x * e2.y - e3.y * e2.x) / den,
                  (e1.x * e3.y - e1.y * e3.x) / den);
    vec2 a = e1 + g.x * d2; vec2 b = e2 + g.y * d4; vec2 cc = d1;
    float w = g.x * p.x + g.y * p.y + 1.0;
    vec2 q = vec2(a.x * p.x + b.x * p.y + cc.x,
                  a.y * p.x + b.y * p.y + cc.y) / w;
    // q is in dst-normalised space only if src is unit square; remap:
    vec2 f1 = s2 - s1; vec2 f2 = s4 - s1; vec2 f3 = s1 - s2 + s3 - s4;
    float den2 = f1.x * f2.y - f1.y * f2.x;
    vec2 g2 = vec2((f3.x * f2.y - f3.y * f2.x) / den2,
                   (f1.x * f3.y - f1.y * f3.x) / den2);
    float w2 = g2.x * q.x + g2.y * q.y + 1.0;
    vec2 r = vec2((f1.x + g2.x * s2.x) * q.x + (f2.x + g2.y * s4.x) * q.y + s1.x,
                  (f1.y + g2.x * s2.y) * q.x + (f2.y + g2.y * s4.y) * q.y + s1.y) / w2;
    return vec3(r, w);
}
vec4 pc_sample(vec2 uv) {
    vec4 c = fx_src(uv);
    if (edgeMode > 0.5 && edgeMode < 1.5) {          // clamp edges
        c = fx_src(clamp(uv, vec2(0.001), vec2(0.999)));
    } else if (edgeMode > 1.5 && edgeMode < 2.5) {   // mirror
        vec2 m = abs(fract(uv * 0.5) * 2.0 - 1.0);
        c = fx_src(1.0 - m);
    } else if (edgeMode > 2.5) {                      // repeat
        c = fx_src(fract(uv));
    }
    return c;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 p = uv;
    // camera model first (tilt/pan/roll/fov)
    vec2 q = p - 0.5;
    q.x *= aspectFix / 100.0;
    q.x *= 1.0 + keystoneH / 100.0 * q.y;
    q.y *= 1.0 + keystoneV / 100.0 * q.x;
    q.y -= horizon / 400.0 + camHeight / 400.0;
    q = fx_rot(q, -roll * AUREA_PI / 180.0);
    float f = 1.0 / tan(fov * AUREA_PI / 360.0);
    float denom = f * (camDist / 1000.0) + q.y * sin(tilt * AUREA_PI / 180.0) * 2.0
                    + q.x * sin(pan * AUREA_PI / 180.0) * 2.0;
    vec2 cam = vec2(q.x * f / max(denom, 0.05),
                    q.y * f / max(denom, 0.05));
    cam.y -= tan(tilt * AUREA_PI / 180.0) * 0.5;
    cam.x -= tan(pan * AUREA_PI / 180.0) * 0.5;
    vec2 camUv = cam / max(zoom / 100.0, 0.05) + 0.5 +
                 vec2(shiftX, shiftY) / 1000.0;
    vec2 srcUv = camUv;
    float wgt = 1.0;
    if (pinOn > 0.5) {
        float dirSel = invertPin > 0.5 ? 1.0 - direction : direction;
        vec3 h = dirSel < 0.5
            ? pc_homography(sel1, sel2, sel3, sel4, dst1, dst2, dst3, dst4, camUv)
            : pc_homography(dst1, dst2, dst3, dst4, sel1, sel2, sel3, sel4, camUv);
        srcUv = mix(camUv, h.xy, pinAmount / 100.0); wgt = h.z;
    }
    srcUv = (srcUv - 0.5) * (1.0 + lensCurve / 100.0 *
             dot(srcUv - 0.5, srcUv - 0.5) * 4.0) + 0.5;
    vec4 col = vec4(0.0);
    int taps = int(clamp(quality, 1.0, 4.0));
    vec2 pxStep = fx_uv(vec2(1.0)) * aaAmt / 100.0 *
        (interpMode < 0.5 ? 1.0 : interpMode < 1.5 ? 0.4 : 1.8);
    for (int i = 0; i < 4; i++) {
        if (i >= taps) break;
        vec2 off = (vec2(float(i % 2), float(i / 2)) - 0.5) * pxStep *
                   (taps > 1 ? 1.0 : 0.0);
        col += pc_sample(srcUv + off) / float(taps);
    }
    if (crop > 0.5) {
        float inside = step(0.0, srcUv.x) * step(srcUv.x, 1.0) *
                       step(0.0, srcUv.y) * step(srcUv.y, 1.0);
        float softIn = smoothstep(-pinFeather / 500.0, pinFeather / 500.0 + 0.001,
            min(min(srcUv.x, 1.0 - srcUv.x), min(srcUv.y, 1.0 - srcUv.y)));
        col *= mix(inside, softIn, step(0.5, pinFeather));
    }
    col.rgb *= 1.0 - vignetteFix / 200.0 * clamp(abs(wgt - 1.0), 0.0, 1.0);
    col.rgb *= 1.0 - depthFade / 200.0 * clamp(1.0 - wgt, 0.0, 1.0);
    if (gridAmt > 0.5) {
        vec2 gv = abs(fract(srcUv * gridDiv) - 0.5);
        float gl = 1.0 - smoothstep(0.44, 0.5, max(gv.x, gv.y));
        col = mix(col, vec4(gridColor.rgb, 1.0), gl * gridAmt / 100.0);
    }
    if (showPoints > 0.5) {
        vec2 pp = fx_px(uv);
        float dots = 0.0;
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(pp - fx_px(dst1))));
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(pp - fx_px(dst2))));
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(pp - fx_px(dst3))));
        dots = max(dots, 1.0 - smoothstep(4.0, 7.0, length(pp - fx_px(dst4))));
        col = mix(col, vec4(pointColor.rgb, 1.0), dots);
    }
    return bao_finish(col, uv, orig);
}
""" + FINISH_GLSL

shader_plugin(
    "perspective-changer", "BAO Perspective Changer", "BAO Perspective",
    "Corner pin on steroids: move the selection points to new "
    "transformation points, or re-shoot the image with a virtual camera.",
    [B("pinOn", "Corner Pin", True),
     PT("sel1", "Selection Point 1 (Top Left)", 0.0, 0.0),
     PT("sel2", "Selection Point 2 (Top Right)", 1.0, 0.0),
     PT("sel3", "Selection Point 3 (Bottom Right)", 1.0, 1.0),
     PT("sel4", "Selection Point 4 (Bottom Left)", 0.0, 1.0),
     PT("dst1", "Transformation Point 1", 0.14, 0.10),
     PT("dst2", "Transformation Point 2", 0.88, 0.20),
     PT("dst3", "Transformation Point 3", 0.80, 0.92),
     PT("dst4", "Transformation Point 4", 0.08, 0.82),
     F("pinAmount", "Pin Amount (%)", 0, 100, 100, 1),
     E("direction", "Direction", ["Selection To Transformation",
                                  "Transformation To Selection"], 0),
     B("crop", "Crop To Selection", False),
     F("tilt", "Camera Tilt (deg)", -80, 80, 0, 1),
     F("pan", "Camera Pan (deg)", -80, 80, 0, 1),
     F("roll", "Camera Roll (deg)", -180, 180, 0, 1),
     F("fov", "Camera FOV (deg)", 10, 140, 55, 1),
     F("zoom", "Zoom (%)", 20, 400, 100, 1),
     F("shiftX", "Shift X", -500, 500, 0, 1),
     F("shiftY", "Shift Y", -500, 500, 0, 1),
     F("lensCurve", "Lens Curve (%)", -100, 100, 0, 1),
     I("quality", "Resampling Quality", 1, 4, 4),
     F("aaAmt", "Anti-Aliasing (%)", 0, 300, 100, 1),
     E("edgeMode", "Edge Mode", ["Transparent", "Clamp", "Mirror", "Repeat"], 0),
     B("showPoints", "Show Points", False),
     COL("pointColor", "Point Colour", "#FF3355"),
     F("keystoneH", "Keystone Horizontal (%)", -100, 100, 0, 1),
     F("keystoneV", "Keystone Vertical (%)", -100, 100, 0, 1),
     F("horizon", "Horizon Shift (%)", -100, 100, 0, 1),
     F("aspectFix", "Aspect Correction (%)", 50, 200, 100, 1),
     F("gridAmt", "Grid Overlay (%)", 0, 100, 0, 1),
     F("gridDiv", "Grid Divisions", 2, 24, 8, 1),
     COL("gridColor", "Grid Colour", "#33CCFF"),
     F("vignetteFix", "Perspective Shading (%)", 0, 100, 0, 1),
     F("depthFade", "Depth Fade (%)", 0, 100, 0, 1),
     B("invertPin", "Invert Pin", False),
     F("pinFeather", "Pin Feather (px)", 0, 200, 0, 1),
     F("camHeight", "Camera Height (%)", -100, 100, 0, 1),
     F("camDist", "Camera Distance", 100, 3000, 1000, 10),
     E("interpMode", "Interpolation", ["Bilinear", "Sharp", "Smooth"], 0)],
    [("main.frag", PERSP_GLSL, None, {})],
    [("Floor Plane", {"dst1": [0.30, 0.35], "dst2": [0.70, 0.35],
                      "dst3": [1.05, 0.95], "dst4": [-0.05, 0.95]}),
     ("Wall Left", {"dst1": [0.05, 0.10], "dst2": [0.60, 0.30],
                    "dst3": [0.60, 0.70], "dst4": [0.05, 0.90]}),
     ("Wall Right", {"dst1": [0.40, 0.30], "dst2": [0.95, 0.10],
                     "dst3": [0.95, 0.90], "dst4": [0.40, 0.70]}),
     ("Ceiling", {"dst1": [-0.05, 0.05], "dst2": [1.05, 0.05],
                  "dst3": [0.70, 0.65], "dst4": [0.30, 0.65]}),
     ("Camera Tilt Down", {"pinOn": False, "tilt": 32, "zoom": 115}),
     ("Camera Pan Left", {"pinOn": False, "pan": -30, "fov": 70}),
     ("Dutch Angle", {"pinOn": False, "roll": 14, "zoom": 120}),
     ("Wide FOV", {"pinOn": False, "fov": 110, "tilt": 12}),
     ("Screen Insert", {"sel1": [0.2, 0.2], "sel2": [0.8, 0.2],
                        "sel3": [0.8, 0.8], "sel4": [0.2, 0.8],
                        "dst1": [0.32, 0.28], "dst2": [0.74, 0.36],
                        "dst3": [0.70, 0.78], "dst4": [0.28, 0.68],
                        "crop": True}),
     ("Mirror Edges", {"edgeMode": 2, "zoom": 75, "pinOn": False, "tilt": 18}),
     ("Show Points", {"showPoints": True}),
     ("Keystone Fix", {"pinOn": False, "keystoneV": 35, "tilt": -10}),
     ("Grid Check", {"gridAmt": 70, "dst1": [0.2, 0.15], "dst2": [0.85, 0.25]})],
    margin=512)

# ========================================================== DYNAMIC COMP 2
def C(cid, ctype, **kw):
    d = {"id": cid, "type": ctype}
    d.update(kw)
    return d
def btn(cid, label, fn, style="secondary"):
    return C(cid, "button", label=label, onClick=fn, style=style)
def row(cid, *children):
    return C(cid, "row", children=list(children))
def section(cid, title, children, collapsed=False):
    return C(cid, "section", title=title, collapsed=collapsed, children=children)

DC_CONTROLS = [
    C("dcStatus", "label", text="Export a composition to share it, or link one from a reference package."),
    section("dcSecExport", "Export Composition", [
        C("dcExportName", "text", label="Reference Name", default="",
          placeholder="Defaults to the composition name", maxLength=200),
        C("dcCollect", "toggle", label="Collect Files (list dependencies)", default=True),
        C("dcLinkNested", "toggle", label="Link Nested Pre-Comps", default=True),
        C("dcIncrement", "toggle", label="Use Incremented Versions", default=True),
        C("dcNote", "text", label="Version Note", default="",
          placeholder="What changed in this version", maxLength=500),
        btn("dcExport", "Export Composition", "dcExportComp", "primary"),
        row("dcExpRow",
            btn("dcCopyPkg", "Copy Package JSON", "dcCopyPackage"),
            btn("dcBatch", "Export All Comps", "dcExportAll")),
    ]),
    section("dcSecLinked", "Linked Compositions", [
        C("dcList", "list", label="References in library", items=[],
          onSelect="dcOnSelect"),
        C("dcVersionList", "list", label="Versions (newest first)", items=[],
          onSelect="dcOnVersion"),
        row("dcUpdRow",
            btn("dcUpdate", "Update From Reference", "dcUpdateFromRef", "primary"),
            btn("dcPush", "Push To Reference", "dcPushToRef")),
        row("dcLinkRow",
            btn("dcInsert", "Insert Linked Comp", "dcInsertLinked"),
            btn("dcRelink", "Relink", "dcRelink")),
        row("dcDelRow",
            btn("dcRemoveVer", "Remove Version", "dcRemoveVersion"),
            btn("dcRemove", "Remove Reference", "dcRemoveRef", "danger")),
        C("dcInfo", "label", text=""),
    ]),
    section("dcSecImport", "Import Reference Package", [
        C("dcImportText", "text", label="Package JSON", default="",
          placeholder="Paste a Dynamic Comp package", multiline=True,
          maxLength=100000),
        row("dcImpRow",
            btn("dcImport", "Import Package", "dcImportPackage", "primary"),
            btn("dcPaste", "Paste From Clipboard", "dcPastePackage")),
        C("dcCheck", "toggle", label="Check For Newer Versions On Open",
          default=True),
        btn("dcRefresh", "Refresh Library", "dcRefresh"),
    ], collapsed=True),
]

DC_JS = r"""
// BAO Dynamic Comp 2 counterpart: share compositions between projects via
// reference packages (JSON), update either way, incremented versions.
var DC_KEY = "baoDynamicComp.library.v2";
var dcSel = {name: null, version: 0};
function dcComp() {
    var c = app.project && app.project.activeItem;
    if (!c) throw new Error("Open a composition first.");
    return c;
}
function dcGuard(name, fn) {
    try {
        app.beginUndoGroup(name);
        var r = fn();
        app.endUndoGroup();
        return r;
    } catch (e) {
        try { app.endUndoGroup(); } catch (e2) {}
        ui.alert(String(e && e.message ? e.message : e));
    }
}
function dcStatus(msg) { try { ui.setText("dcStatus", msg); } catch (e) {} }
function dcToast(msg) { try { ui.toast(msg); } catch (e) {} }
function dcLib() {
    try {
        var v = storage.get(DC_KEY);
        return (v && typeof v === "object") ? v : {};
    } catch (e) { return {}; }
}
function dcSaveLib(lib) { storage.set(DC_KEY, lib); }
function dcLayers(c) {
    if (c.allLayers) return c.allLayers;
    if (c.layers && c.layers.toArray) return c.layers.toArray();
    var out = [];
    for (var i = 1; i <= (c.numLayers || 0); i++) out.push(c.layer(i));
    return out;
}
function dcVal(prop) {
    try { return prop ? prop.value : null; } catch (e) { return null; }
}
function dcKeys(prop) {
    var out = [];
    try {
        var n = prop.numKeys || 0;
        for (var i = 1; i <= n; i++) {
            out.push({t: prop.keyTime(i), v: prop.keyValue(i)});
        }
    } catch (e) {}
    return out;
}
function dcFx(layer) {
    var out = [], e = layer.effects;
    if (!e) return out;
    var n = (e.length !== undefined) ? e.length : (e.numProperties || 0);
    for (var i = 0; i <= n; i++) {
        var x = null;
        try { x = e[i]; } catch (err) { x = null; }
        if (x && out.indexOf(x) < 0) out.push(x);
    }
    return out;
}
function dcSerializeLayer(l, collect, linkNested) {
    var d = {name: l.name, type: l.type || "layer",
             inPoint: l.inPoint, outPoint: l.outPoint,
             position: dcVal(l.position), scale: dcVal(l.scale),
             rotation: dcVal(l.rotation), opacity: dcVal(l.opacity),
             anchor: dcVal(l.anchorPoint),
             posKeys: dcKeys(l.position), rotKeys: dcKeys(l.rotation),
             opaKeys: dcKeys(l.opacity), effects: [], masks: []};
    try { if (l.text !== undefined) d.text = String(dcVal(l.text) || ""); } catch (e) {}
    try { if (l.fillColor) d.fillColor = dcVal(l.fillColor); } catch (e) {}
    var fx = dcFx(l);
    for (var i = 0; i < fx.length; i++) {
        var f = {name: fx[i].name, matchName: fx[i].matchName || fx[i].name,
                 params: {}};
        try {
            var props = fx[i].properties || [];
            for (var j = 0; j < props.length; j++) {
                try { f.params[props[j].id || props[j].name] = props[j].value; }
                catch (e2) {}
            }
        } catch (e3) {}
        d.effects.push(f);
    }
    try {
        var masks = l.masks || [];
        for (var m = 0; m < masks.length; m++) {
            var mk = masks[m];
            d.masks.push({name: mk.name, mode: mk.mode,
                          feather: dcVal(mk.feather),
                          expansion: dcVal(mk.expansion),
                          path: mk.path ? {vertices: mk.path.vertices,
                                           inTangents: mk.path.inTangents,
                                           outTangents: mk.path.outTangents,
                                           closed: mk.path.closed} : null});
        }
    } catch (e4) {}
    if (collect) {
        try { if (l.source) d.source = String(l.source.name || l.source); }
        catch (e5) {}
    }
    if (linkNested) {
        try { if (l.source && l.source.isComp) d.nestedComp = l.source.name; }
        catch (e6) {}
    }
    return d;
}
function dcSerializeComp(c, opts) {
    var layers = dcLayers(c), out = [];
    for (var i = 0; i < layers.length; i++) {
        out.push(dcSerializeLayer(layers[i], opts.collect, opts.linkNested));
    }
    return {format: "bao-dynamic-comp", formatVersion: 2,
            name: opts.name || c.name, compName: c.name,
            width: c.width, height: c.height, frameRate: c.frameRate,
            duration: c.duration, layers: out,
            collectFiles: !!opts.collect, linkNested: !!opts.linkNested,
            exportedAt: new Date().toISOString(), note: opts.note || ""};
}
function dcApplyLayer(c, d) {
    var l = null;
    if (d.type === "text") l = c.layers.addText(d.text || d.name);
    else if (d.type === "null") l = c.layers.addNull();
    else if (d.type === "shape") l = c.layers.addShape();
    else if (d.type === "camera") l = c.layers.addCamera(d.name);
    else if (d.type === "light") l = c.layers.addLight(d.name);
    else l = c.layers.addSolid([0.5, 0.5, 0.5], d.name, c.width, c.height);
    l.name = d.name;
    try { l.inPoint = d.inPoint; l.outPoint = d.outPoint; } catch (e) {}
    function setP(prop, v, keys) {
        if (!prop) return;
        try {
            if (keys && keys.length) {
                for (var i = 0; i < keys.length; i++) {
                    prop.setValueAtTime(keys[i].t, keys[i].v);
                }
            } else if (v !== null && v !== undefined) prop.setValue(v);
        } catch (e2) {}
    }
    setP(l.position, d.position, d.posKeys);
    setP(l.scale, d.scale, null);
    setP(l.rotation, d.rotation, d.rotKeys);
    setP(l.opacity, d.opacity, d.opaKeys);
    setP(l.anchorPoint, d.anchor, null);
    if (d.text !== undefined) { try { l.text.setValue(d.text); } catch (e3) {} }
    for (var i = 0; i < (d.effects || []).length; i++) {
        try {
            var fx = l.addEffect(d.effects[i].matchName);
            var params = d.effects[i].params || {};
            for (var k in params) {
                try { fx.property(k).setValue(params[k]); } catch (e4) {}
            }
        } catch (e5) {}
    }
    return l;
}
function dcRebuild(c, pkg) {
    var old = dcLayers(c);
    for (var i = old.length - 1; i >= 0; i--) {
        try { old[i].remove(); } catch (e) {}
    }
    var made = [];
    for (var j = 0; j < pkg.layers.length; j++) {
        made.push(dcApplyLayer(c, pkg.layers[j]));
    }
    return made.length;
}
function dcOpts(name) {
    return {name: name, collect: !!ui.get("dcCollect"),
            linkNested: !!ui.get("dcLinkNested"),
            note: String(ui.get("dcNote") || "")};
}
function dcStorePackage(pkg, increment) {
    var lib = dcLib();
    if (!lib[pkg.name] || !increment) lib[pkg.name] = {versions: []};
    pkg.version = lib[pkg.name].versions.length + 1;
    lib[pkg.name].versions.push(pkg);
    dcSaveLib(lib);
    return pkg.version;
}
function dcExportComp() {
    dcGuard("Dynamic Comp Export", function() {
        var c = dcComp();
        var name = String(ui.get("dcExportName") || "").trim() || c.name;
        var pkg = dcSerializeComp(c, dcOpts(name));
        var v = dcStorePackage(pkg, !!ui.get("dcIncrement"));
        dcSel = {name: name, version: v - 1};
        dcRefresh();
        dcStatus("Exported \"" + name + "\" v" + v + " (" +
                 pkg.layers.length + " layers). Copy the package to use " +
                 "it in another project.");
        dcToast("Exported " + name + " v" + v);
    });
}
function dcExportAll() {
    dcGuard("Dynamic Comp Export All", function() {
        var items = (app.project && app.project.items) || [];
        var n = 0;
        for (var i = 0; i < items.length; i++) {
            var it = items[i];
            if (it && it.isComp) {
                dcStorePackage(dcSerializeComp(it, dcOpts(it.name)),
                               !!ui.get("dcIncrement"));
                n++;
            }
        }
        if (!n) throw new Error("No compositions found in this project.");
        dcRefresh();
        dcStatus("Batch-exported " + n + " composition(s).");
    });
}
function dcCurrentPkg() {
    var lib = dcLib();
    if (!dcSel.name || !lib[dcSel.name]) {
        throw new Error("Select a linked composition first.");
    }
    var vs = lib[dcSel.name].versions;
    var idx = Math.max(0, Math.min(vs.length - 1,
                    vs.length - 1 - (dcSel.version || 0)));
    return vs[idx];
}
function dcCopyPackage() {
    dcGuard("Dynamic Comp Copy", function() {
        var pkg = dcCurrentPkg();
        var text = JSON.stringify(pkg);
        try { ui.set("dcImportText", text); } catch (e) {}
        try {
            clipboard.writeText(text);
            dcStatus("Package for \"" + pkg.name + "\" v" + pkg.version +
                     " copied to the clipboard.");
        } catch (e2) {
            dcStatus("Clipboard unavailable; package JSON is in the " +
                     "Import box below.");
        }
    });
}
function dcImportPackage() {
    dcGuard("Dynamic Comp Import", function() {
        var text = String(ui.get("dcImportText") || "").trim();
        if (!text) throw new Error("Paste a package JSON first.");
        var pkg = JSON.parse(text);
        if (pkg.format !== "bao-dynamic-comp" || !pkg.layers) {
            throw new Error("That is not a Dynamic Comp package.");
        }
        var v = dcStorePackage(pkg, true);
        dcSel = {name: pkg.name, version: 0};
        dcRefresh();
        dcStatus("Linked \"" + pkg.name + "\" (stored as v" + v + "). " +
                 "Use Insert Linked Comp or Update From Reference.");
    });
}
function dcPastePackage() {
    dcGuard("Dynamic Comp Paste", function() {
        var text = "";
        try { text = clipboard.readText() || clipboard.getText() || ""; }
        catch (e) {}
        if (!text) throw new Error("Clipboard is empty or unavailable.");
        ui.set("dcImportText", text);
        dcImportPackage();
    });
}
function dcUpdateFromRef() {
    dcGuard("Dynamic Comp Update", function() {
        var c = dcComp();
        var pkg = dcCurrentPkg();
        var n = dcRebuild(c, pkg);
        dcStatus("Updated \"" + c.name + "\" from reference \"" + pkg.name +
                 "\" v" + pkg.version + " (" + n + " layers).");
        dcToast("Updated from reference");
    });
}
function dcPushToRef() {
    dcGuard("Dynamic Comp Push", function() {
        var c = dcComp();
        if (!dcSel.name) throw new Error("Select a linked composition first.");
        var pkg = dcSerializeComp(c, dcOpts(dcSel.name));
        var v = dcStorePackage(pkg, !!ui.get("dcIncrement"));
        dcSel.version = 0;
        dcRefresh();
        dcStatus("Pushed \"" + c.name + "\" to reference \"" + dcSel.name +
                 "\" as v" + v + ". Other projects can now update.");
    });
}
function dcInsertLinked() {
    dcGuard("Dynamic Comp Insert", function() {
        var c = dcComp();
        var pkg = dcCurrentPkg();
        var made = 0;
        for (var i = 0; i < pkg.layers.length; i++) {
            dcApplyLayer(c, pkg.layers[i]);
            made++;
        }
        dcStatus("Inserted " + made + " layer(s) from \"" + pkg.name +
                 "\" v" + pkg.version + " into \"" + c.name + "\".");
    });
}
function dcRelink() {
    dcGuard("Dynamic Comp Relink", function() {
        var lib = dcLib();
        var names = Object.keys(lib);
        if (!names.length) throw new Error("Library is empty; export or import first.");
        var c = dcComp();
        var match = lib[c.name] ? c.name : names[0];
        dcSel = {name: match, version: 0};
        dcRefresh();
        dcStatus("Relinked \"" + c.name + "\" to reference \"" + match +
                 "\" (newest version).");
    });
}
function dcRemoveVersion() {
    dcGuard("Dynamic Comp Remove Version", function() {
        var lib = dcLib();
        if (!dcSel.name || !lib[dcSel.name]) throw new Error("Select a reference first.");
        var vs = lib[dcSel.name].versions;
        var idx = Math.max(0, Math.min(vs.length - 1,
                        vs.length - 1 - (dcSel.version || 0)));
        vs.splice(idx, 1);
        if (!vs.length) delete lib[dcSel.name];
        dcSaveLib(lib);
        dcSel.version = 0;
        dcRefresh();
        dcStatus("Removed one version of \"" + dcSel.name + "\".");
    });
}
function dcRemoveRef() {
    dcGuard("Dynamic Comp Remove", function() {
        var lib = dcLib();
        if (!dcSel.name || !lib[dcSel.name]) throw new Error("Select a reference first.");
        delete lib[dcSel.name];
        dcSaveLib(lib);
        dcStatus("Removed reference \"" + dcSel.name + "\" and all versions.");
        dcSel = {name: null, version: 0};
        dcRefresh();
    });
}
function dcOnSelect() {
    var lib = dcLib();
    var names = Object.keys(lib).sort();
    var idx = Number(ui.get("dcList"));
    if (names[idx]) { dcSel = {name: names[idx], version: 0}; }
    dcRefresh();
}
function dcOnVersion() {
    dcSel.version = Number(ui.get("dcVersionList")) || 0;
    dcShowInfo();
}
function dcShowInfo() {
    try {
        var pkg = dcCurrentPkg();
        ui.setText("dcInfo", "\"" + pkg.name + "\" v" + pkg.version + " - " +
            pkg.layers.length + " layers, " + pkg.width + "x" + pkg.height +
            ", exported " + String(pkg.exportedAt || "").substring(0, 10) +
            (pkg.note ? " - " + pkg.note : ""));
    } catch (e) {
        try { ui.setText("dcInfo", ""); } catch (e2) {}
    }
}
function dcRefresh() {
    var lib = dcLib();
    var names = Object.keys(lib).sort();
    var items = [];
    for (var i = 0; i < names.length; i++) {
        var vs = lib[names[i]].versions;
        items.push(names[i] + "  (v" + vs.length + ", " +
                   vs[vs.length - 1].layers.length + " layers)");
    }
    try { ui.setItems("dcList", items); } catch (e) {}
    var vItems = [];
    if (dcSel.name && lib[dcSel.name]) {
        var vs2 = lib[dcSel.name].versions;
        for (var j = vs2.length - 1; j >= 0; j--) {
            vItems.push("v" + vs2[j].version + " - " +
                        String(vs2[j].exportedAt || "").substring(0, 10) +
                        (vs2[j].note ? " - " + vs2[j].note : ""));
        }
    }
    try { ui.setItems("dcVersionList", vItems); } catch (e2) {}
    dcShowInfo();
}
function dcOpened() {
    dcRefresh();
    try {
        if (ui.get("dcCheck")) {
            var lib = dcLib();
            var names = Object.keys(lib);
            if (names.length) {
                dcStatus(names.length + " linked reference(s) in library. " +
                         "Select one to update or push.");
            }
        }
    } catch (e) {}
}
"""

# ==================================================================== WRITE
def write_plugin(p):
    folder = OUT / p["slug"]
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        if old.is_file():
            old.unlink()
    params = p["params"]
    assert 50 <= len(params) <= 65, (p["slug"], len(params))
    ids = [x["id"] for x in params]
    assert len(set(ids)) == len(ids), p["slug"]
    for x in params:
        assert len(x["id"]) <= 32 and "__" not in x["id"], x["id"]
        assert x["id"] not in ("distance", "smooth", "texture", "filter",
                               "sample", "input", "output", "time", "color")
        assert len(x["label"]) <= 48, x["label"]
    passes = []
    all_glsl = ""
    for i, (fname, glsl, scale, inputs) in enumerate(p["passes"]):
        if "vec4 bao_finish" in glsl:  # GLSL needs it declared before main
            head, tail = glsl.split("vec4 bao_finish", 1)
            glsl = "vec4 bao_finish" + tail + "\n" + head
        (folder / fname).write_text(SHARED + "\n" + glsl.strip() + "\n")
        all_glsl += glsl
        entry = {"shader": fname}
        if i + 1 < len(p["passes"]):
            nxt_inputs = p["passes"][i + 1][3]
            entry["target"] = list(nxt_inputs.keys())[0]
        if scale:
            entry["scale"] = scale
        if inputs:
            entry["inputs"] = inputs
        passes.append(entry)
    for x in params:
        assert x["id"] in all_glsl, (p["slug"], "unused", x["id"])
    manifest = {
        "aureaPlugin": 3.1,
        "id": f"community.bao.{p['slug']}",
        "version": "2.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": p["name"], "pt-BR": p["name"]},
        "description": desc(p["name"], p["summary"]),
        "category": p["category"],
        "kind": "shader",
        "params": params,
        "presets": build_presets(params, p["presets"]),
        "passes": passes,
        "margin": p["margin"],
    }
    assert len(p["category"]) <= 32 and len(p["name"]) <= 64
    (folder / "plugin.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(p["slug"], p["name"], len(params), "params",
          len(manifest["presets"]), "presets", len(passes), "passes")

def write_panel():
    folder = OUT / "dynamic-comp"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        if old.is_file():
            old.unlink()
    summary = ("Share compositions between projects: export a reference "
               "package, link it elsewhere and update either way, with "
               "collect-files, nested pre-comp and version options.")
    manifest = {
        "aureaPlugin": 3.1,
        "id": "community.bao.dynamic-comp",
        "version": "2.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": "BAO Dynamic Comp 2", "pt-BR": "BAO Dynamic Comp 2"},
        "description": desc("BAO Dynamic Comp 2", summary),
        "category": "BAO Workflow",
        "kind": "panel",
        "script": "main.js",
        "ui": {
            "panels": [{
                "id": "dcMain", "title": "BAO Dynamic Comp 2",
                "icon": "layers", "placement": ["editor.panel"],
                "onOpen": "dcOpened", "controls": DC_CONTROLS,
            }],
            "actions": [
                {"id": "dcOpen", "title": "BAO Dynamic Comp 2",
                 "placement": "editor.menu", "panel": "dcMain"},
                {"id": "dcQuickExport",
                 "title": "Dynamic Comp: Export Composition",
                 "placement": "layer.menu", "call": "dcExportComp"},
                {"id": "dcQuickUpdate",
                 "title": "Dynamic Comp: Update From Reference",
                 "placement": "layer.menu", "call": "dcUpdateFromRef"},
            ],
        },
        "permissions": {"clipboard": True, "files": True},
    }
    (folder / "plugin.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    (folder / "main.js").write_text(DC_JS.strip() + "\n")
    print("dynamic-comp BAO Dynamic Comp 2 panel")

if __name__ == "__main__":
    for p in PLUGINS:
        write_plugin(p)
    write_panel()
