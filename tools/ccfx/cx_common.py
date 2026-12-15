"""Shared controls and GLSL for the CX (Continuum counterpart) suite, v3.

Apply Mode: the 32 Continuum composite modes (names from the Apply Modes reference page; the maths are written
independently). Add, Screen and Lighten work on premultiplied linear light (so glows add like light); the other
separable and non-separable modes follow the W3C compositing formulas on sRGB-encoded straight colour, then the
result is composited with the effect's alpha. Apply Mix fades from the plain Normal composite to the chosen mode.

Color Correct group, Mix with Original and Use Source Alpha are shared helpers so every CX effect exposes the
same controls with the same ids.
"""
import lib
import prolib  # noqa: F401  (registers the "pro" GLSL library)
import cc_common  # noqa: F401  (registers "ccq")
from lib import F, A, B, E, vis

CX_APPLY = ["Normal", "Lighten", "Darken", "Multiply", "Screen", "Difference", "Lighter", "Darker",
            "Scale Multiply", "Scale Screen", "Difference X 2", "Difference X 4", "Add", "Subtract", "Overlay",
            "Soft Light", "Hard Light", "Hue", "Saturation", "Color", "Luminosity", "Transparency", "Opacity",
            "Boost Expo 1", "Boost Expo 2", "Boost Eq Power +", "Boost Eq Power -", "Boost Bias", "50-50 Mix",
            "Behind", "In Front", "None"]
AM = {n: i for i, n in enumerate(CX_APPLY)}

GLSL_CX = r"""
// ---- CX shared: apply modes, colour correction ----
float cx_l(vec3 q_c) { return dot(q_c, vec3(0.2126, 0.7152, 0.0722)); }
vec3 cx_pm(vec3 q_b, vec3 q_s, float q_p) {
    vec3 q_x = pow(max(q_b, 0.0), vec3(q_p)) + pow(max(q_s, 0.0), vec3(q_p));
    return pow(q_x, vec3(1.0 / q_p));
}
// Straight sRGB-encoded blend of effect q_s onto base q_b (both 0..1 nominal, HDR passes through where sensible).
vec3 cx_bm(vec3 q_b, vec3 q_s, int q_m) {
    if (q_m == 1) return max(q_b, q_s);
    if (q_m == 2) return min(q_b, q_s);
    if (q_m == 3) return q_b * q_s;
    if (q_m == 4) return q_b + q_s - q_b * q_s;
    if (q_m == 5) return abs(q_b - q_s);
    if (q_m == 6) return cx_l(q_s) > cx_l(q_b) ? q_s : q_b;
    if (q_m == 7) return cx_l(q_s) < cx_l(q_b) ? q_s : q_b;
    if (q_m == 8) return q_b * q_s * 2.0;
    if (q_m == 9) return 1.0 - (1.0 - clamp(q_b, 0.0, 1.0)) * (1.0 - clamp(q_s, 0.0, 1.0)) * (1.0 - 0.5 * clamp(q_s, 0.0, 1.0));
    if (q_m == 10) return abs(q_b - q_s) * 2.0;
    if (q_m == 11) return abs(q_b - q_s) * 4.0;
    if (q_m == 12) return q_b + q_s;
    if (q_m == 13) return max(q_b - q_s, 0.0);
    if (q_m == 14) return mix(2.0 * q_b * q_s, 1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_s), step(0.5, q_b));
    if (q_m == 15) return vec3(cc_soft1(q_b.r, q_s.r), cc_soft1(q_b.g, q_s.g), cc_soft1(q_b.b, q_s.b));
    if (q_m == 16) return mix(2.0 * q_b * q_s, 1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_s), step(0.5, q_s));
    if (q_m == 17) return cc_aemode(q_b, q_s, 26);
    if (q_m == 18) return cc_aemode(q_b, q_s, 27);
    if (q_m == 19) return cc_aemode(q_b, q_s, 28);
    if (q_m == 20) return cc_aemode(q_b, q_s, 29);
    if (q_m == 23) return cx_pm(q_b, q_s, 3.0);
    if (q_m == 24) return cx_pm(q_b, q_s, 6.0);
    if (q_m == 25) return cx_pm(q_b, q_s, 2.0);
    if (q_m == 26) return sqrt(max(q_b * q_b + q_s * q_s - q_b * q_s, 0.0));
    if (q_m == 27) return q_b + q_s - 0.5 * q_b * q_s;
    if (q_m == 28) return mix(q_b, q_s, 0.5);
    return q_s;
}
// Composite premultiplied linear effect q_s onto premultiplied linear base q_b with Continuum apply mode q_m.
vec4 cx_apply(vec4 q_b, vec4 q_s, int q_m) {
    if (q_m == 31) return q_s;
    if (q_m == 0 || q_m == 30) return q_s + q_b * (1.0 - q_s.a);
    if (q_m == 29) return q_b + q_s * (1.0 - q_b.a);
    float q_a = q_s.a + q_b.a * (1.0 - q_s.a);
    if (q_m == 12) return vec4(q_b.rgb + q_s.rgb, q_a);
    if (q_m == 4) return vec4(q_b.rgb + q_s.rgb - min(q_b.rgb, vec3(1.0)) * min(q_s.rgb, vec3(1.0)), q_a);
    if (q_m == 1) return vec4(max(q_b.rgb, q_s.rgb), q_a);
    if (q_m == 21) return q_b * (1.0 - clamp(cx_l(cc_enc(aurea_unpremultiply(q_s).rgb)), 0.0, 1.0) * q_s.a);
    if (q_m == 22) return q_b * mix(1.0, clamp(cx_l(cc_enc(aurea_unpremultiply(q_s).rgb)), 0.0, 1.0), q_s.a);
    vec4 q_su = aurea_unpremultiply(q_s); vec4 q_bu = aurea_unpremultiply(q_b);
    vec3 q_bl = cc_dec(cx_bm(cc_enc(q_bu.rgb), cc_enc(q_su.rgb), q_m));
    vec3 q_mx = mix(q_su.rgb, q_bl, q_bu.a);
    return vec4(q_mx * q_s.a + q_b.rgb * (1.0 - q_s.a), q_a);
}
vec4 cx_applym(vec4 q_b, vec4 q_s, float q_mode, float q_mix) {
    int q_m = int(q_mode + 0.5);
    vec4 q_r = cx_apply(q_b, q_s, q_m);
    if (q_m == 0 || q_m == 31 || q_m == 29 || q_m == 30) return q_r;
    return mix(cx_apply(q_b, q_s, 0), q_r, clamp(q_mix, 0.0, 1.0));
}
// Light layer (additive linear rgb, alpha from its brightness) for the apply step.
vec4 cx_light(vec3 q_c) { q_c = max(q_c, 0.0); return vec4(q_c, clamp(max(q_c.r, max(q_c.g, q_c.b)), 0.0, 1.0)); }
// Mix with Original: 0 = full effect, 100 = untouched source.
vec4 cx_mixo(vec4 q_fx, vec4 q_orig, float q_pct) { return mix(q_fx, q_orig, clamp(q_pct * 0.01, 0.0, 1.0)); }
// Colour correction on straight linear rgb (works in sRGB-encoded values like a grading panel).
vec3 cx_cc(vec3 q_c, float q_hue, float q_sat, float q_bri, float q_con, float q_gam, float q_tmp, float q_cm,
           vec3 q_rgb) {
    vec3 q_e = cc_enc(q_c);
    q_e += q_rgb * 0.01;
    q_e += vec3(q_tmp, 0.0, -q_tmp) * 0.002 + vec3(0.0, -q_cm, 0.0) * 0.002;
    if (q_hue != 0.0) {
        vec3 q_k = vec3(0.57735);
        float q_c0 = cos(q_hue); float q_s0 = sin(q_hue);
        q_e = q_e * q_c0 + cross(q_k, q_e) * q_s0 + q_k * dot(q_k, q_e) * (1.0 - q_c0);
    }
    float q_l = cx_l(q_e);
    q_e = mix(vec3(q_l), q_e, max(1.0 + q_sat * 0.01, 0.0));
    q_e = (q_e - 0.5) * max(1.0 + q_con * 0.01, 0.0) + 0.5;
    q_e += q_bri * 0.005;
    q_e = pow(max(q_e, 0.0), vec3(1.0 / max(q_gam, 0.01)));
    return cc_dec(q_e);
}
"""
lib.LIBS["cxq"] = GLSL_CX
LIBS = ("q", "ccq", "pro", "cxq")


def apply_params(prefix="", default="Normal", mix=True, src_alpha=False, label="Apply Mode"):
    ps = []
    if src_alpha:
        ps.append(B(prefix + "useSrcAlpha", "Use Source Alpha", False))
    ps.append(E(prefix + "applyMode", label, CX_APPLY, AM[default]))
    if mix:
        ps.append(F(prefix + "applyMix", "Apply Mix", 100, 0, 100))
    return ps


def apply_expr(base, fx, prefix=""):
    """GLSL expression applying light/effect fx onto base with the apply params."""
    return f"cx_applym({base}, {fx}, {prefix}applyMode, {prefix}applyMix * 0.01)"


def cc_group(prefix="cc", gate=None):
    ps = [A(prefix + "Hue", "Hue", 0, -180, 180), F(prefix + "Sat", "Saturation", 0, -100, 100),
          F(prefix + "Bri", "Brightness", 0, -100, 100), F(prefix + "Con", "Contrast", 0, -100, 100),
          F(prefix + "Gam", "Gamma", 1.0, 0.1, 5), F(prefix + "Tmp", "Temperature", 0, -100, 100),
          F(prefix + "Cm", "Cyan/Magenta", 0, -100, 100), F(prefix + "R", "Red", 0, -100, 100),
          F(prefix + "G", "Green", 0, -100, 100), F(prefix + "B", "Blue", 0, -100, 100)]
    if gate:
        ps = [vis(p, gate[0], gate[1]) for p in ps]
    return ps


def cc_expr(col, prefix="cc"):
    p = prefix
    return (f"cx_cc({col}, {p}Hue, {p}Sat, {p}Bri, {p}Con, {p}Gam, {p}Tmp, {p}Cm, vec3({p}R, {p}G, {p}B))")


def mixo_param(default=0):
    return F("mixOrig", "Mix with Original", default, 0, 100)


def fx(slug, name, orig, cat, desc, params, passes=None, frag=None, **kw):
    d = dict(slug=slug, name=name, orig=orig, cat=cat, desc=desc, params=params)
    if passes is not None:
        d["passes"] = passes
    else:
        d["frag"] = frag
        d.setdefault("libs", list(LIBS))
    d.update(kw)
    if "libs" not in d and frag is not None:
        d["libs"] = list(LIBS)
    return d
