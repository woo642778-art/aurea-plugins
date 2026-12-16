"""Shared pieces for the CC-compatible effect generator.

Parameter helpers (P_*), the GLSL helper library prepended to every pass,
and the emulated AUREA header used to compile-check passes with glslang.
"""

# --------------------------------------------------------------------------
# Parameter helpers. Labels are plain English strings (they match the After
# Effects parameter names, which is what people search for).
# --------------------------------------------------------------------------

def F(pid, label, default, lo, hi, animatable=True):
    p = {"id": pid, "type": "float", "label": label, "default": default, "min": lo, "max": hi}
    if not animatable:
        p["animatable"] = False
    return p


def I(pid, label, default, lo, hi):
    return {"id": pid, "type": "int", "label": label, "default": default, "min": lo, "max": hi}


def A(pid, label, default=0, lo=-360, hi=360):
    return {"id": pid, "type": "angle", "label": label, "default": default, "min": lo, "max": hi}


def PT(pid, label, default=(0.5, 0.5)):
    return {"id": pid, "type": "point", "label": label, "default": list(default)}


def C(pid, label, default="#FFFFFF"):
    return {"id": pid, "type": "color", "label": label, "default": default}


def B(pid, label, default=False):
    return {"id": pid, "type": "bool", "label": label, "default": default}


def E(pid, label, options, default=0):
    return {"id": pid, "type": "enum", "label": label, "options": list(options), "default": default}


def LI(pid, label):
    return {"id": pid, "type": "layerImage", "label": label}


def LY(pid, label, accept=("any",)):
    """shader3d linked layer (camera, null, light). Never animatable."""
    return {"id": pid, "type": "layer", "label": label, "accept": list(accept)}


def CV(pid, label):
    return {"id": pid, "type": "curve", "label": label}


def GR(pid, label):
    return {"id": pid, "type": "gradient", "label": label}


def vis(p, ctrl, equals):
    """Format 3.1 visible_if: show p only while bool/enum `ctrl` equals `equals` (a supervised control)."""
    p = dict(p)
    p["visible_if"] = {"param": ctrl, "equals": equals}
    return p


def visall(params, ctrl, equals):
    return [vis(p, ctrl, equals) for p in params]


def static(p):
    p = dict(p)
    p["animatable"] = False
    return p


def param_slots(params, uses=()):
    return sum(16 if p["type"] == "curve" else 32 if p["type"] == "gradient" else 0 if p["type"] == "layerImage"
               else 1 for p in params) + (1 if "audio" in uses else 0)


PROPERTY_OPTIONS = ["Red", "Green", "Blue", "Alpha", "Luminance", "Lightness", "Hue", "Saturation"]
BLEND_OPTIONS = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light", "Hard Light",
                 "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]


# --------------------------------------------------------------------------
# GLSL helper library. Every helper argument starts with q_ so it can never
# collide with a parameter macro (parameter ids never start with q_).
# --------------------------------------------------------------------------

GLSL_LIB = r"""
// ---- CC compat helper library (shared by every pass) ----
vec2 cc_px(vec2 q_uv) { return q_uv * aurea.region.zw; }
vec2 cc_uv(vec2 q_px) { return q_px / max(aurea.region.zw, vec2(1.0)); }
int cc_i(float q_v) { return int(floor(q_v + 0.5)); }
float cc_h11(float q_p) { q_p = fract(q_p * 0.1031); q_p *= q_p + 33.33; q_p *= q_p + q_p; return fract(q_p); }
float cc_h12(vec2 q_p) { vec3 q3 = fract(vec3(q_p.xyx) * 0.1031); q3 += dot(q3, q3.yzx + 33.33); return fract((q3.x + q3.y) * q3.z); }
vec2 cc_h22(vec2 q_p) { vec3 q3 = fract(vec3(q_p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q3 += dot(q3, q3.yzx + 33.33); return fract((q3.xx + q3.yz) * q3.zy); }
vec3 cc_h31(float q_p) { vec3 q3 = fract(vec3(q_p) * vec3(0.1031, 0.1030, 0.0973)); q3 += dot(q3, q3.yzx + 33.33); return fract((q3.xxy + q3.yzz) * q3.zyx); }
vec3 cc_h32(vec2 q_p) { vec3 q3 = fract(vec3(q_p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q3 += dot(q3, q3.yxz + 33.33); return fract((q3.xxy + q3.yzz) * q3.zyx); }
float cc_noise(vec2 q_p) {
    vec2 q_i = floor(q_p); vec2 q_f = fract(q_p); vec2 q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    return mix(mix(cc_h12(q_i), cc_h12(q_i + vec2(1.0, 0.0)), q_u.x),
               mix(cc_h12(q_i + vec2(0.0, 1.0)), cc_h12(q_i + vec2(1.0, 1.0)), q_u.x), q_u.y);
}
float cc_fbm(vec2 q_p) {
    float q_s = 0.0; float q_a = 0.5;
    for (int q_k = 0; q_k < 5; ++q_k) { q_s += q_a * cc_noise(q_p); q_p = q_p * 2.03 + vec2(17.1, 9.7); q_a *= 0.5; }
    return q_s / 0.96875;
}
vec2 cc_rot(vec2 q_v, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y); }
vec4 cc_tex(vec2 q_uv) { return texture(aurea_source, q_uv); }
vec4 cc_over(vec4 q_top, vec4 q_bot) { return q_top + q_bot * (1.0 - q_top.a); }
float cc_inlayer(vec2 q_uv) {
    vec2 q_l = aurea_layer_uv(q_uv);
    return step(0.0, q_l.x) * step(q_l.x, 1.0) * step(0.0, q_l.y) * step(q_l.y, 1.0);
}
vec3 cc_to_srgb(vec3 q_c) { return aurea_linear_to_srgb(max(q_c, vec3(0.0))); }
vec3 cc_to_lin(vec3 q_c) { return aurea_srgb_to_linear(max(q_c, vec3(0.0))); }
vec3 cc_rgb2hsv(vec3 q_c) {
    vec4 q_K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
    vec4 q_p = mix(vec4(q_c.bg, q_K.wz), vec4(q_c.gb, q_K.xy), step(q_c.b, q_c.g));
    vec4 q_q = mix(vec4(q_p.xyw, q_c.r), vec4(q_c.r, q_p.yzx), step(q_p.x, q_c.r));
    float q_d = q_q.x - min(q_q.w, q_q.y);
    return vec3(abs(q_q.z + (q_q.w - q_q.y) / (6.0 * q_d + 1e-6)), q_d / (q_q.x + 1e-6), q_q.x);
}
vec3 cc_hsv2rgb(vec3 q_c) {
    vec3 q_p = abs(fract(q_c.xxx + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
    return q_c.z * mix(vec3(1.0), clamp(q_p - 1.0, 0.0, 1.0), q_c.y);
}
// Property of a straight-alpha linear colour, measured in sRGB (0..1) like AE.
// 0 Red 1 Green 2 Blue 3 Alpha 4 Luminance 5 Lightness 6 Hue 7 Saturation
float cc_prop(vec4 q_s, float q_mode) {
    int q_m = cc_i(q_mode);
    vec3 q_c = clamp(cc_to_srgb(q_s.rgb), 0.0, 1.0);
    if (q_m == 0) return q_c.r * q_s.a;
    if (q_m == 1) return q_c.g * q_s.a;
    if (q_m == 2) return q_c.b * q_s.a;
    if (q_m == 3) return q_s.a;
    if (q_m == 4) return dot(q_c, vec3(0.2126, 0.7152, 0.0722)) * q_s.a;
    if (q_m == 5) return 0.5 * (max(max(q_c.r, q_c.g), q_c.b) + min(min(q_c.r, q_c.g), q_c.b)) * q_s.a;
    vec3 q_h = cc_rgb2hsv(q_c);
    if (q_m == 6) return q_h.x * q_s.a;
    return q_h.y * q_s.a;
}
// Blend modes on straight-alpha colours (0..n). Order = BLEND_OPTIONS.
vec3 cc_blend(vec3 q_a, vec3 q_b, float q_mode) {
    int q_m = cc_i(q_mode);
    if (q_m == 1) return q_a + q_b;
    if (q_m == 2) return q_a * q_b;
    if (q_m == 3) return q_a + q_b - q_a * q_b;
    if (q_m == 4) return mix(2.0 * q_a * q_b, 1.0 - 2.0 * (1.0 - q_a) * (1.0 - q_b), step(0.5, q_a));
    if (q_m == 5) return mix(q_a - (1.0 - 2.0 * q_b) * q_a * (1.0 - q_a), q_a + (2.0 * q_b - 1.0) * (sqrt(max(q_a, 0.0)) - q_a), step(0.5, q_b));
    if (q_m == 6) return mix(2.0 * q_a * q_b, 1.0 - 2.0 * (1.0 - q_a) * (1.0 - q_b), step(0.5, q_b));
    if (q_m == 7) return min(q_a, q_b);
    if (q_m == 8) return max(q_a, q_b);
    if (q_m == 9) return abs(q_a - q_b);
    if (q_m == 10) return q_a + q_b - 2.0 * q_a * q_b;
    if (q_m == 11) return max(q_a - q_b, 0.0);
    return q_b;
}
// Composite premultiplied q_top onto premultiplied q_bot with a blend mode.
vec4 cc_composite(vec4 q_top, vec4 q_bot, float q_mode) {
    vec4 q_t = aurea_unpremultiply(q_top); vec4 q_b = aurea_unpremultiply(q_bot);
    vec3 q_mixd = mix(q_t.rgb, cc_blend(q_b.rgb, q_t.rgb, q_mode), q_b.a);
    float q_al = q_t.a + q_b.a * (1.0 - q_t.a);
    vec3 q_rgb = q_mixd * q_t.a + q_b.rgb * q_b.a * (1.0 - q_t.a);
    return vec4(q_rgb, q_al);
}
// Direction (AE convention: 0 = up, clockwise) to a 2D screen vector (y down).
vec2 cc_dir(float q_a) { return vec2(sin(q_a), -cos(q_a)); }
"""

# Bump/lighting helpers (Blobbylize, Glass, Plastic, Cylinder, Sphere...).
GLSL_SHADE = r"""
// ---- CC compat lighting ----
// Light vector for AE-style controls: type 0 distant (direction + height), 1 point.
vec3 cc_light_vec(float q_type, float q_dirA, float q_height, vec2 q_lpos_px, vec2 q_p_px) {
    float q_el = clamp(q_height, -100.0, 100.0) / 100.0 * 1.5707963;
    if (cc_i(q_type) == 1) {
        float q_hpx = max(abs(q_height), 1.0) * 10.0;
        return normalize(vec3(q_lpos_px - q_p_px, q_hpx * sign(q_height + 1e-4)));
    }
    vec2 q_d = cc_dir(q_dirA);
    return normalize(vec3(q_d * cos(q_el), sin(q_el)));
}
vec3 cc_shade(vec3 q_base, vec3 q_N, vec3 q_L, vec3 q_lcol, float q_lint,
              float q_amb, float q_dif, float q_spec, float q_rough, float q_metal) {
    vec3 q_V = vec3(0.0, 0.0, 1.0);
    vec3 q_H = normalize(q_L + q_V);
    float q_nl = max(dot(q_N, q_L), 0.0);
    float q_sh = mix(400.0, 4.0, clamp(q_rough, 0.0, 1.0));
    float q_sp = pow(max(dot(q_N, q_H), 0.0), q_sh) * (q_sh + 8.0) / 64.0;
    vec3 q_scol = mix(q_lcol, q_base * q_lcol, clamp(q_metal, 0.0, 1.0));
    return q_base * (q_amb + q_dif * q_nl * q_lcol * q_lint) + q_spec * q_sp * q_lint * q_scol;
}
"""

LIBS = {"shade": GLSL_SHADE}


def assemble(body, libs=()):
    parts = [GLSL_LIB]
    for name in libs:
        parts.append(LIBS[name])
    parts.append("// ---- effect ----\n" + body.strip() + "\n")
    return "\n".join(p.strip("\n") + "\n" for p in parts)


# --------------------------------------------------------------------------
# Emulated AUREA header (section 4 of the plugin guide), only for an offline
# glslang compile check. The real header is injected by the app.
# --------------------------------------------------------------------------

def emulated_header(manifest, pass_index, inputs):
    params = manifest.get("params", [])
    kind = manifest.get("kind")
    lines = ["#version 450", "#define AUREA_PLUGIN 1",
             f"#define AUREA_PASS_INDEX {pass_index}",
             f"#define AUREA_PASS_COUNT {len(manifest['passes'])}",
             "#define AUREA_COLOR_SRGB 0",
             "layout(location = 0) in vec2 v_uv;",
             "layout(location = 0) out vec4 o_color;",
             "layout(binding = 0) uniform sampler2D aurea_source;"]
    binding = 1
    for name in inputs:
        lines.append(f"layout(binding = {binding}) uniform sampler2D {name};")
        binding += 1
    textures = list((manifest.get("textures") or {}).keys())
    for name in textures:
        lines.append(f"layout(binding = {binding}) uniform sampler2D {name};")
        binding += 1
    lines.append("#define getFile(n) n")
    lines.append(f"#define AUREA_TEXTURE_COUNT {len(textures)}")
    slots = []
    macros = []
    funcs = []
    slot = 0
    nlayer = 0
    for p in params:
        t = p["type"]
        pid = p["id"]
        if t in ("float", "int", "bool", "enum", "angle"):
            macros.append(f"#define {pid} (aurea.params[{slot}].x)")
            slot += 1
        elif t == "color":
            macros.append(f"#define {pid} (aurea.params[{slot}])")
            slot += 1
        elif t == "point":
            macros.append(f"#define {pid} (aurea.params[{slot}].xy)")
            slot += 1
        elif t == "layer":
            macros.append(f"#define {pid} {nlayer}")
            nlayer += 1
            slot += 1
        elif t == "curve":
            funcs.append(f"float {pid}(float q_t) {{ return q_t * aurea.params[{slot}].x; }}")
            slot += 16
        elif t == "gradient":
            funcs.append(f"vec4 {pid}(float q_t) {{ return aurea.params[{slot}] * q_t; }}")
            slot += 32
        elif t == "layerImage":
            lines.append(f"layout(binding = {binding}) uniform sampler2D {pid};")
            macros.append(f"#define {pid}_connected (aurea.params[0].w > 0.5)")
            binding += 1
    n = max(slot, 1)
    extra3d = ""
    if kind == "shader3d":
        extra3d = ("mat4 view; mat4 compFromWorld; mat4 compFromLayer; vec4 camera; vec4 lens; vec4 comp;"
                   " mat4 layerWorld[8]; vec4 layerPos[8]; vec4 layerInfo[8];")
    lines.append(f"layout(std140, binding = 12) uniform AureaBlock {{ vec4 resolution; vec4 time; vec4 layer;"
                 f" vec4 region; vec4 params[{n}]; {extra3d} }} aurea;")
    for q_k, buf in enumerate(manifest.get("buffers") or []):
        bt = buf.get("type", "vec4")
        lines.append(f"layout(std430, binding = {20 + q_k}) readonly buffer AureaBuf_{buf['name']} {{ {bt} q_d[]; }} aurea_buf_{buf['name']};")
        lines.append(f"{bt} aurea_load_{buf['name']}(uint i) {{ return aurea_buf_{buf['name']}.q_d[i]; }}")
    if manifest.get("buffers"):
        lines.append("#define AUREA_COMPUTE_VALID 1")
    if "history" in manifest.get("uses", []):
        lines.append(f"layout(binding = {binding}) uniform sampler2D aurea_history;")
        lines.append("#define AUREA_HISTORY 1")
        binding += 1
    lines += macros
    lines += funcs
    lines += [
        "const float AUREA_PI = 3.14159265358979;",
        "float aurea_srgb_to_linear(float x) { return x <= 0.04045 ? x / 12.92 : pow((x + 0.055) / 1.055, 2.4); }",
        "vec3 aurea_srgb_to_linear(vec3 x) { return vec3(aurea_srgb_to_linear(x.r), aurea_srgb_to_linear(x.g), aurea_srgb_to_linear(x.b)); }",
        "float aurea_linear_to_srgb(float x) { return x <= 0.0031308 ? x * 12.92 : 1.055 * pow(x, 1.0 / 2.4) - 0.055; }",
        "vec3 aurea_linear_to_srgb(vec3 x) { return vec3(aurea_linear_to_srgb(x.r), aurea_linear_to_srgb(x.g), aurea_linear_to_srgb(x.b)); }",
        "float aurea_luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }",
        "vec4 aurea_unpremultiply(vec4 c) { return c.a > 0.0 ? vec4(c.rgb / c.a, c.a) : vec4(0.0); }",
        "vec4 aurea_premultiply(vec4 c) { return vec4(c.rgb * c.a, c.a); }",
        "float aurea_hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }",
        "vec2 aurea_px_to_uv(vec2 px) { return px * aurea.layer.zw * aurea.resolution.zw; }",
        "vec2 aurea_uv_to_px(vec2 uv) { return uv * aurea.resolution.xy / aurea.layer.zw; }",
        "vec2 aurea_layer_uv(vec2 uv) { return (aurea.region.xy + uv * aurea.region.zw) / aurea.layer.xy; }",
        "vec2 aurea_uv_from_layer(vec2 p) { return (p * aurea.layer.xy - aurea.region.xy) / aurea.region.zw; }",
    ]
    if kind == "shader3d":
        lines += [
            "#define AUREA_SCENE3D 1",
            "vec2 aurea_comp_px(vec2 uv) { return (aurea.compFromLayer * vec4(aurea.region.xy + uv * aurea.region.zw, 0.0, 1.0)).xy; }",
            "vec3 aurea_camera_position() { return aurea.camera.xyz; }",
            "vec3 aurea_camera_right() { return normalize(vec3(aurea.view[0][0], aurea.view[1][0], aurea.view[2][0])); }",
            "vec3 aurea_camera_down() { return normalize(vec3(aurea.view[0][1], aurea.view[1][1], aurea.view[2][1])); }",
            "vec3 aurea_camera_forward() { return normalize(vec3(aurea.view[0][2], aurea.view[1][2], aurea.view[2][2])); }",
            "void aurea_ray(vec2 uv, out vec3 ro, out vec3 rd) { ro = aurea.camera.xyz; vec2 q_p = aurea_comp_px(uv) - aurea.comp.xy * 0.5;"
            " rd = normalize(aurea_camera_right() * q_p.x + aurea_camera_down() * q_p.y + aurea_camera_forward() * aurea.lens.w); }",
            "vec3 aurea_world_to_view(vec3 p) { return (aurea.view * vec4(p, 1.0)).xyz; }",
            "vec3 aurea_world_to_comp(vec3 p) { vec4 q_h = aurea.compFromWorld * vec4(p, 1.0); return vec3(q_h.xy / q_h.w, q_h.w); }",
            "bool aurea_layer_valid(int i) { return aurea.layerPos[i].w > 0.5; }",
            "vec3 aurea_layer_position(int i) { return aurea.layerPos[i].xyz; }",
            "mat4 aurea_layer_matrix(int i) { return aurea.layerWorld[i]; }",
            "vec3 aurea_layer_axis(int i, int a) { return normalize(aurea.layerWorld[i][a].xyz); }",
            "int aurea_layer_kind(int i) { return int(aurea.layerInfo[i].x); }",
            "float aurea_layer_fov(int i) { return aurea.layerInfo[i].y; }",
        ]
        if manifest.get("sceneDepth"):
            lines += [
                f"layout(binding = {binding}) uniform sampler2D aurea_depth_tex;",
                "#define AUREA_DEPTH_VALID (aurea.lens.y > 0.0)",
                "const float AUREA_DEPTH_SKY = 1e20;",
                "float aurea_depth(vec2 uv) { return texture(aurea_depth_tex, uv).r; }",
                "vec3 aurea_world_pos(vec2 uv) { vec3 q_o, q_d; aurea_ray(uv, q_o, q_d); return q_o + q_d * aurea_depth(uv); }",
                "vec3 aurea_normal(vec2 uv) { return normalize(cross(dFdx(aurea_world_pos(uv)), dFdy(aurea_world_pos(uv)))); }",
            ]
    return "\n".join(lines) + "\n"


EMULATED_MAIN = "\nvoid main() { o_color = aurea_main(v_uv); }\n"


def emulated_compute_header(manifest, cpass):
    """Header for a compute pass (format 3.2), for the offline glslang check."""
    group = cpass.get("workgroupSize", 64)
    lines = ["#version 450", f"layout(local_size_x = {group}) in;"]
    bufs = manifest.get("buffers") or []
    names = [b["name"] for b in bufs]
    reads = cpass.get("reads", names)
    writes = cpass.get("writes", names)
    for k, b in enumerate(bufs):
        n, bt = b["name"], b.get("type", "vec4")
        lines.append(f"layout(std430, binding = {k}) readonly buffer In_{n} {{ {bt} q_d[]; }} q_in_{n};")
        lines.append(f"layout(std430, binding = {k + 8}) writeonly buffer Out_{n} {{ {bt} q_d[]; }} q_out_{n};")
        if n in reads:
            lines.append(f"{bt} aurea_load_{n}(uint i) {{ return q_in_{n}.q_d[i]; }}")
        if n in writes:
            lines.append(f"void aurea_store_{n}(uint i, {bt} v) {{ q_out_{n}.q_d[i] = v; }}")
    macros, slot = [], 0
    for p in manifest.get("params", []):
        t, pid = p["type"], p["id"]
        if t in ("float", "int", "bool", "enum", "angle"):
            macros.append(f"#define {pid} (aurea.params[{slot}].x)"); slot += 1
        elif t == "color":
            macros.append(f"#define {pid} (aurea.params[{slot}])"); slot += 1
        elif t == "point":
            macros.append(f"#define {pid} (aurea.params[{slot}].xy)"); slot += 1
        elif t in ("layer",):
            slot += 1
        elif t == "curve":
            slot += 16
        elif t == "gradient":
            slot += 32
    lines.append(f"layout(std140, binding = 16) uniform AureaBlock {{ vec4 params[{max(slot, 1)}]; }} aurea;")
    lines.append("layout(std140, binding = 17) uniform AureaSim { float t; float dt; uint step; uint reset; } q_sim;")
    lines += macros
    lines += ["#define AUREA_SIM_TIME (q_sim.t)", "#define AUREA_SIM_DT (q_sim.dt)",
              "#define AUREA_SIM_STEP (q_sim.step)", "#define AUREA_SIM_RESET (q_sim.reset != 0u)"]
    return "\n".join(lines) + "\n"


def emulated_compute_main(elements):
    return f"\nvoid main() {{ uint i = gl_GlobalInvocationID.x; if (i < {elements}u) aurea_compute(i); }}\n"


# --------------------------------------------------------------------------
# CX (Continuum-style) helpers: separable gaussian, prefilter, film tone.
# --------------------------------------------------------------------------
GLSL_CX = r"""
// ---- CX helpers ----
// 33-tap gaussian along q_sig (one sigma, in uv), covering +-3 sigma.
vec4 cx_gauss(sampler2D q_s, vec2 q_uv, vec2 q_sig) {
    vec4 q_acc = vec4(0.0); float q_w = 0.0;
    for (int q_i = -16; q_i <= 16; ++q_i) {
        float q_x = float(q_i) / 16.0 * 3.0;
        float q_k = exp(-0.5 * q_x * q_x);
        q_acc += texture(q_s, q_uv + q_sig * q_x) * q_k;
        q_w += q_k;
    }
    return q_acc / q_w;
}
// 4 bilinear taps = 4x4 texel box (anti-aliased downsample).
vec4 cx_box(sampler2D q_s, vec2 q_uv, vec2 q_t) {
    return 0.25 * (texture(q_s, q_uv + q_t * vec2(-1.0, -1.0)) + texture(q_s, q_uv + q_t * vec2(1.0, -1.0))
                 + texture(q_s, q_uv + q_t * vec2(-1.0, 1.0)) + texture(q_s, q_uv + q_t * vec2(1.0, 1.0)));
}
// Bright-pass mask on a straight colour (sRGB-measured luminance), soft knee.
float cx_bright(vec4 q_s, float q_thr, float q_soft) {
    float q_l = dot(clamp(cc_to_srgb(q_s.rgb), 0.0, 4.0), vec3(0.2126, 0.7152, 0.0722));
    return smoothstep(q_thr - q_soft * 0.5, q_thr + q_soft * 0.5 + 1e-4, q_l) * q_s.a;
}
// Combine premultiplied glow onto premultiplied base. 0 Add 1 Screen 2 Lighten 3 Normal(over).
vec4 cx_apply(vec4 q_base, vec4 q_g, float q_mode, bool q_only) {
    if (q_only) return q_g;
    int q_m = cc_i(q_mode);
    vec3 q_c;
    if (q_m == 1) q_c = q_base.rgb + q_g.rgb - q_base.rgb * clamp(q_g.rgb, 0.0, 1.0);
    else if (q_m == 2) q_c = max(q_base.rgb, q_g.rgb);
    else if (q_m == 3) return cc_over(q_g, q_base);
    else q_c = q_base.rgb + q_g.rgb;
    return vec4(q_c, clamp(max(q_base.a, q_g.a), 0.0, 1.0));
}
float cx_ease(float q_t) { q_t = clamp(q_t, 0.0, 1.0); return q_t * q_t * (3.0 - 2.0 * q_t); }
// Transition helpers: destination layer (or transparent) at uv.
"""
LIBS["cx"] = GLSL_CX

from qlib import GLSL_Q  # noqa: E402
LIBS["q"] = GLSL_Q
