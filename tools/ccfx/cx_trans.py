"""CX Transitions / Wipes: counterparts of Continuum transitions.

Every transition goes from this layer (A) to an optional Destination layer (B).
Without a destination, B is transparent, so the effect works as a transition-out.
"""
from lib import F, I, A, PT, C, B, E, LI

PRE = r"""
vec4 tr_a(vec2 q_uv) { return cc_tex(q_uv); }
vec4 tr_b(vec2 q_uv) { return destination_connected ? texture(destination, q_uv) : vec4(0.0); }
float tr_p() { return clamp(completion / 100.0, 0.0, 1.0); }
"""
BORDER = r"""
vec4 tr_border(vec4 q_mixed, float q_edge) {
    vec4 bc = vec4(borderColor.rgb, 1.0) * borderColor.a;
    return mix(q_mixed, bc, clamp(q_edge, 0.0, 1.0));
}
"""


def common(extra, border=False):
    p = [F("completion", "Transition Completion", 0, 0, 100), LI("destination", "Destination Layer")] + extra
    if border:
        p += [F("borderWidth", "Border Width (px)", 0, 0, 200), C("borderColor", "Border Color", "#FFFFFF")]
    return p


FLASH = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    float w = max(crossWidth / 100.0, 0.001) * 0.5;
    float m = smoothstep(0.5 - w, 0.5 + w, p);
    vec4 c = mix(tr_a(uv), tr_b(uv), m);
    float f = pow(clamp(1.0 - abs(2.0 * p - 1.0), 0.0, 1.0), 1.0 / max(flashDuration / 50.0, 0.05));
    vec4 s = aurea_unpremultiply(c);
    vec3 rgb = s.rgb * (1.0 + f * exposureBoost / 100.0 * 4.0) + flashColor.rgb * f * flashIntensity / 100.0;
    float a = clamp(max(s.a, f * flashIntensity / 100.0 * fillFrame), 0.0, 1.0);
    if (s.a < 1e-4) rgb = flashColor.rgb * f * flashIntensity / 100.0;
    return vec4(rgb * a, a);
}
"""

GLITCH = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    float k = sin(p * AUREA_PI) * intensity / 100.0;
    vec2 lp = aurea_layer_uv(uv);
    float fr = floor(aurea.time.x * max(glitchRate, 0.1)) + randomSeed * 11.0;
    vec2 bs = vec2(max(blockSize, 2.0)) * vec2(4.0, 1.0);
    vec2 cell = floor(lp * aurea.layer.xy / bs);
    vec3 h = cc_h32(cell + fr * 1.37);
    float isOn = step(1.0 - k, h.x);
    float shift = (h.y - 0.5) * displacement * isOn * k;
    vec2 q = uv + cc_uv(vec2(shift, 0.0));
    float sw = step(h.z * 0.6 + 0.2, p + (isOn * (h.x - 0.5) * 0.4));
    vec2 ca = cc_uv(vec2(rgbSplit * k, 0.0));
    vec4 ar = tr_a(q + ca), ag = tr_a(q), ab = tr_a(q - ca);
    vec4 br = tr_b(q + ca), bg = tr_b(q), bb = tr_b(q - ca);
    vec4 A0 = vec4(ar.r, ag.g, ab.b, max(ag.a, max(ar.a, ab.a)));
    vec4 B0 = vec4(br.r, bg.g, bb.b, max(bg.a, max(br.a, bb.a)));
    vec4 c = mix(A0, B0, sw);
    float sl = 1.0 - scanlines / 100.0 * k * (0.5 + 0.5 * sin(lp.y * aurea.layer.y * AUREA_PI * 0.5));
    c.rgb *= sl;
    float noiseLine = step(0.985, cc_h11(floor(lp.y * aurea.layer.y / 2.0) + fr * 7.1)) * k;
    c.rgb = mix(c.rgb, vec3(c.a), noiseLine * 0.6);
    return c;
}
"""

BURN = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 lp = aurea_layer_uv(uv);
    vec2 P = lp * aurea.layer.xy / max(burnScale, 1.0) + randomSeed * 7.0;
    float n = cc_fbm(P) * 0.7 + cc_fbm(P * 3.1 + 2.0) * 0.3;
    vec2 org = aurea_layer_uv(burnOrigin);
    float asp = aurea.layer.x / max(aurea.layer.y, 1.0);
    float dist = length((lp - org) * vec2(asp, 1.0)) / length(vec2(asp, 1.0));
    float field = mix(n, dist, originWeight / 100.0) + n * 0.15;
    float thr = p * 1.3 - 0.15;
    float ew = max(edgeWidth / 100.0, 0.002);
    float burnt = smoothstep(thr, thr - ew * 0.25, field);
    float glowE = smoothstep(thr + ew, thr, field) * (1.0 - burnt);
    float charE = smoothstep(thr + ew * 2.5, thr + ew * 0.5, field) * (1.0 - burnt);
    vec4 a = tr_a(uv);
    vec4 s = aurea_unpremultiply(a);
    s.rgb = mix(s.rgb, charColor.rgb * 0.3, charE * 0.85);
    vec4 Ac = vec4(s.rgb * s.a, s.a);
    vec4 c = mix(Ac, tr_b(uv), burnt);
    float flick = 0.8 + 0.4 * cc_noise(vec2(aurea.time.x * 12.0, lp.x * 10.0));
    vec3 g = mix(burnColor.rgb, vec3(1.0, 0.95, 0.7), glowE * glowE) * glowE * glowIntensity / 100.0 * 3.0 * flick;
    c.rgb += g * max(a.a, 0.0);
    return c;
}
"""

BD_FINAL = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    float sa = maxBlur * cx_ease(p);
    float sb = maxBlur * cx_ease(1.0 - p);
    vec4 A0 = mix(tr_a(uv), texture(av, uv), smoothstep(0.0, 3.0, sa));
    vec4 B0 = mix(tr_b(uv), texture(bv, uv), smoothstep(0.0, 3.0, sb));
    float m = smoothstep(0.5 - dissolveWidth / 200.0, 0.5 + dissolveWidth / 200.0, p);
    return mix(A0, B0, m);
}
"""
BD_AH = PRE + "vec4 aurea_main(vec2 uv) { return cx_gauss(aurea_source, uv, cc_uv(vec2(max(maxBlur * cx_ease(tr_p()) * 0.5, 0.01), 0.0))); }"
BD_AV = PRE + "vec4 aurea_main(vec2 uv) { return cx_gauss(ah, uv, cc_uv(vec2(0.0, max(maxBlur * cx_ease(tr_p()) * 0.5, 0.01)))); }"
BD_BH = PRE + "vec4 aurea_main(vec2 uv) { return destination_connected ? cx_gauss(destination, uv, cc_uv(vec2(max(maxBlur * cx_ease(1.0 - tr_p()) * 0.5, 0.01), 0.0))) : vec4(0.0); }"
BD_BV = PRE + "vec4 aurea_main(vec2 uv) { return cx_gauss(bh, uv, cc_uv(vec2(0.0, max(maxBlur * cx_ease(1.0 - tr_p()) * 0.5, 0.01)))); }"

FILM_DISSOLVE = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec4 a = tr_a(uv), b = tr_b(uv);
    vec4 sa = aurea_unpremultiply(a), sb = aurea_unpremultiply(b);
    float am = mix(a.a, b.a, p);
    vec3 ca = sa.a > 1e-4 ? sa.rgb : sb.rgb;
    vec3 cb = sb.a > 1e-4 ? sb.rgb : sa.rgb;
    float g = 1.0 + filmResponse / 100.0 * 3.0;
    vec3 la = log(max(ca, vec3(1e-4))) / g, lb = log(max(cb, vec3(1e-4))) / g;
    vec3 rgb = exp(mix(la, lb, p) * g);
    rgb = mix(mix(ca, cb, p), rgb, filmResponse > 0.0 ? 1.0 : 0.0);
    rgb *= 1.0 + sin(p * AUREA_PI) * brightness / 100.0;
    return vec4(rgb * am, am);
}
"""

CROSS_ZOOM = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 Cc = cc_px(center);
    vec2 P = cc_px(uv);
    float strength = sin(p * AUREA_PI) * blurStrength / 100.0 * 0.6;
    float m = smoothstep(0.4, 0.6, p);
    float za = 1.0 + cx_ease(p) * zoomAmount / 100.0;
    float zb = 1.0 + cx_ease(1.0 - p) * zoomAmount / 100.0 * -0.5;
    vec4 accA = vec4(0.0), accB = vec4(0.0);
    for (int i = 0; i < 24; ++i) {
        float t = float(i) / 23.0;
        float s = 1.0 - strength * t;
        vec2 qa = Cc + (P - Cc) / za * s;
        vec2 qb = Cc + (P - Cc) / max(zb, 0.2) * s;
        accA += tr_a(cc_uv(qa));
        accB += tr_b(cc_uv(qb));
    }
    vec4 c = mix(accA, accB, m) / 24.0;
    vec4 s = aurea_unpremultiply(c);
    s.rgb *= 1.0 + sin(p * AUREA_PI) * flashAmount / 100.0;
    return vec4(s.rgb * s.a, s.a);
}
"""

SWISH = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    float e = p * p * (3.0 - 2.0 * p);
    e = mix(p, e, easing / 100.0);
    vec2 dir = cc_dir(swishDirection);
    float span = abs(dir.x) * aurea.layer.x + abs(dir.y) * aurea.layer.y;
    span *= 1.0 + gap / 100.0;
    float blur = sin(p * AUREA_PI) * blurAmount / 100.0 * span * 0.25;
    vec2 P = cc_px(uv);
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 32; ++i) {
        float t = float(i) / 31.0 - 0.5;
        vec2 base = P - dir * (e * span + t * blur);
        vec4 a = tr_a(cc_uv(base)) * cc_inlayer(cc_uv(base));
        vec2 bp = P - dir * ((e - 1.0) * span + t * blur);
        vec4 b = tr_b(cc_uv(bp));
        acc += cc_over(b, a);
    }
    return acc / 32.0;
}
"""

LINEAR_WIPE = PRE + BORDER + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 lp = aurea_layer_uv(uv);
    vec2 d = cc_dir(wipeAngle);
    vec2 P = (lp - 0.5) * aurea.layer.xy;
    float ext = 0.5 * (abs(d.x) * aurea.layer.x + abs(d.y) * aurea.layer.y);
    float fe = feather + borderWidth;
    float pos = mix(-ext - fe, ext + fe, p);
    float s = dot(P, d);
    float m = 1.0 - smoothstep(pos - feather * 0.5 - 0.5, pos + feather * 0.5 + 0.5, s);
    vec4 c = mix(tr_a(uv), tr_b(uv), m);
    float edge = borderWidth > 0.0 ? 1.0 - smoothstep(borderWidth * 0.5, borderWidth * 0.5 + 1.0, abs(s - pos)) : 0.0;
    return tr_border(c, edge * step(0.001, p) * step(p, 0.999));
}
"""

RADIAL_WIPE = PRE + BORDER + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 P = cc_px(uv) - cc_px(center);
    float a = atan(P.x, -P.y) - startAngle;
    a = mod(a, 2.0 * AUREA_PI) / (2.0 * AUREA_PI);
    int dm = cc_i(wipeDirection);
    if (dm == 1) a = 1.0 - a;
    if (dm == 2) a = min(a, 1.0 - a) * 2.0;
    float r = length(P);
    float fe = feather / max(r * 2.0 * AUREA_PI, 1.0);
    float pos = p * (1.0 + fe * 2.0) - fe;
    float m = 1.0 - smoothstep(pos - fe * 0.5, pos + fe * 0.5 + 1e-5, a);
    vec4 c = mix(tr_a(uv), tr_b(uv), m);
    float arcPx = abs(a - pos) * r * 2.0 * AUREA_PI * (dm == 2 ? 0.5 : 1.0);
    float edge = borderWidth > 0.0 ? 1.0 - smoothstep(borderWidth * 0.5, borderWidth * 0.5 + 1.0, arcPx) : 0.0;
    return tr_border(c, edge * step(0.001, p) * step(p, 0.999));
}
"""

RECT_WIPE = PRE + BORDER + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 P = cc_rot(cc_px(uv) - cc_px(center), -rotation);
    vec2 half_ = vec2(max(aspect, 0.05), 1.0);
    vec2 corner = aurea.layer.xy * 0.5 + abs(cc_px(center) - cc_px(aurea_uv_from_layer(vec2(0.5))));
    float need = max(corner.x / half_.x, corner.y / half_.y) * 1.5 + feather + borderWidth;
    float sz = cx_ease(p) * need;
    if (invertWipe > 0.5) sz = (1.0 - cx_ease(p)) * need;
    vec2 q = abs(P) / half_;
    float rr = roundness / 100.0 * sz;
    vec2 dq = max(q - vec2(sz - rr), 0.0);
    float d = length(dq) + min(max(q.x - (sz - rr), q.y - (sz - rr)), 0.0) - rr;
    float inside = 1.0 - smoothstep(-feather * 0.5 - 0.5, feather * 0.5 + 0.5, d);
    float m = invertWipe > 0.5 ? 1.0 - inside : inside;
    vec4 c = mix(tr_a(uv), tr_b(uv), m);
    float edge = borderWidth > 0.0 ? 1.0 - smoothstep(borderWidth * 0.5, borderWidth * 0.5 + 1.0, abs(d)) : 0.0;
    return tr_border(c, edge * step(0.001, p) * step(p, 0.999));
}
"""

PIXEL_DISSOLVE = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 lp = aurea_layer_uv(uv);
    vec2 cell = floor(lp * aurea.layer.xy / max(blockSize, 1.0));
    float r = cc_h12(cell + randomSeed * 3.3);
    if (cc_i(pattern) == 1) r = mix(r, lp.x, 0.7);
    if (cc_i(pattern) == 2) r = mix(r, length(lp - 0.5) * 1.41, 0.7);
    float sw = max(softness / 100.0, 0.001);
    float m = smoothstep(r - sw * 0.5, r + sw * 0.5, p * (1.0 + sw) - sw * 0.5);
    return mix(tr_a(uv), tr_b(uv), m);
}
"""

EFFECTS = [
    dict(slug="flash", name="CX Flash", orig="BCC Flash", cat="Transitions",
         desc="Exposure flash transition: A blows out to a coloured flash and settles into B.",
         params=common([C("flashColor", "Flash Color", "#FFFFFF"), F("flashIntensity", "Flash Intensity", 100, 0, 400),
                        F("exposureBoost", "Exposure Boost", 60, 0, 200), F("flashDuration", "Flash Duration", 50, 1, 100),
                        F("crossWidth", "Crossfade Width", 30, 0, 100), B("fillFrame", "Fill Transparent Areas", True)]),
         frag=FLASH, libs=["cx"]),
    dict(slug="glitch-transition", name="CX Glitch Transition", orig="BCC Glitch Transition", cat="Transitions", margin=50,
         desc="Digital glitch transition: displaced blocks, RGB split, scanlines and noise lines peaking mid-way.",
         params=common([F("intensity", "Intensity", 100, 0, 200), F("blockSize", "Block Size (px)", 16, 2, 200),
                        F("displacement", "Displacement (px)", 80, 0, 1000), F("rgbSplit", "RGB Split (px)", 12, 0, 200),
                        F("scanlines", "Scanlines", 40, 0, 100), F("glitchRate", "Glitch Rate", 12, 0.1, 60),
                        F("randomSeed", "Random Seed", 0, 0, 1000)]),
         frag=GLITCH, libs=["cx"]),
    dict(slug="burnt-film", name="CX Burnt Film", orig="BCC Burnt Film", cat="Transitions",
         desc="Film burn-through: an organic burning front with glowing edge and charred border reveals B.",
         params=common([PT("burnOrigin", "Burn Origin", (0.5, 0.5)), F("originWeight", "Origin Weight", 50, 0, 100),
                        F("burnScale", "Burn Scale", 120, 5, 2000), F("edgeWidth", "Edge Width", 6, 0.2, 50),
                        C("burnColor", "Burn Color", "#FF6A10"), C("charColor", "Char Color", "#3A2412"),
                        F("glowIntensity", "Glow Intensity", 100, 0, 400), F("randomSeed", "Random Seed", 0, 0, 1000)]),
         frag=BURN, libs=["cx"]),
    dict(slug="blur-dissolve", name="CX Blur Dissolve", orig="BCC Blur Dissolve", cat="Transitions", margin=200,
         desc="A blurs out while B un-blurs in (separable gaussian on both layers), crossfaded mid-way.",
         params=common([F("maxBlur", "Max Blur", 40, 0, 400), F("dissolveWidth", "Dissolve Width", 60, 0, 100)]),
         passes=[{"body": BD_AH, "target": "ah", "scale": 0.5, "libs": ["cx"]},
                 {"body": BD_AV, "target": "av", "scale": 0.5, "inputs": {"ah": "ah"}, "libs": ["cx"]},
                 {"body": BD_BH, "target": "bh", "scale": 0.5, "libs": ["cx"]},
                 {"body": BD_BV, "target": "bv", "scale": 0.5, "inputs": {"bh": "bh"}, "libs": ["cx"]},
                 {"body": BD_FINAL, "inputs": {"av": "av", "bv": "bv"}, "libs": ["cx"]}]),
    dict(slug="film-dissolve", name="CX Film Dissolve", orig="BCC Film Dissolve", cat="Transitions",
         desc="Optical-printer dissolve: crossfade in log (density) space with an optional brightness bump.",
         params=common([F("filmResponse", "Film Response", 60, 0, 100), F("brightness", "Mid Brightness", 0, -100, 100)]),
         frag=FILM_DISSOLVE, libs=["cx"]),
    dict(slug="cross-zoom", name="CX Cross Zoom", orig="BCC Cross Zoom", cat="Transitions",
         desc="Zooms into A with radial blur and lands on B, with a brightness flash at the cut.",
         params=common([PT("center", "Center", (0.5, 0.5)), F("zoomAmount", "Zoom Amount", 100, 0, 1000),
                        F("blurStrength", "Blur Strength", 80, 0, 100), F("flashAmount", "Flash", 30, 0, 200)]),
         frag=CROSS_ZOOM, libs=["cx"]),
    dict(slug="swish-pan", name="CX Swish Pan", orig="BCC Swish Pan", cat="Transitions",
         desc="Whip-pan: A slides out and B slides in along a direction with heavy motion blur.",
         params=common([A("swishDirection", "Direction", 90), F("blurAmount", "Blur Amount", 80, 0, 200),
                        F("easing", "Easing", 100, 0, 100), F("gap", "Gap", 0, 0, 100)]),
         frag=SWISH, libs=["cx"]),
    dict(slug="linear-wipe", name="CX Linear Wipe", orig="BCC Linear Wipe", cat="Transitions",
         desc="Straight wipe at any angle with feather and optional coloured border.",
         params=common([A("wipeAngle", "Wipe Angle", 90), F("feather", "Feather (px)", 20, 0, 2000)], border=True),
         frag=LINEAR_WIPE, libs=["cx"]),
    dict(slug="radial-wipe", name="CX Radial Wipe", orig="BCC Radial Wipe", cat="Transitions",
         desc="Clock wipe around a center, clockwise, counter-clockwise or both, with feather and border.",
         params=common([PT("center", "Center", (0.5, 0.5)), A("startAngle", "Start Angle", 0),
                        E("wipeDirection", "Direction", ["Clockwise", "Counter-clockwise", "Both"]),
                        F("feather", "Feather (px)", 10, 0, 1000)], border=True),
         frag=RADIAL_WIPE, libs=["cx"]),
    dict(slug="rectangular-wipe", name="CX Rectangular Wipe", orig="BCC Rectangular Wipe", cat="Transitions",
         desc="Box iris wipe from a center with aspect, roundness, rotation, feather, border and invert.",
         params=common([PT("center", "Center", (0.5, 0.5)), F("aspect", "Aspect", 1.6, 0.05, 20),
                        F("roundness", "Roundness", 0, 0, 100), A("rotation", "Rotation", 0),
                        F("feather", "Feather (px)", 10, 0, 1000), B("invertWipe", "Invert (close in)", False)], border=True),
         frag=RECT_WIPE, libs=["cx"]),
    dict(slug="pixel-dissolve", name="CX Pixel Dissolve", orig="BCC Pixel Dissolve", cat="Transitions",
         desc="Blocks switch from A to B in random, left-to-right or radial order, hard or soft.",
         params=common([F("blockSize", "Block Size (px)", 8, 1, 400), E("pattern", "Pattern", ["Random", "Left to Right", "Radial"]),
                        F("softness", "Softness", 5, 0, 100), F("randomSeed", "Random Seed", 0, 0, 1000)]),
         frag=PIXEL_DISSOLVE, libs=["cx"]),
]
