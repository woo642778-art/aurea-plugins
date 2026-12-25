"""Effects the True Motion engine draws in C++ (motion.cpp, effects.cpp, pieces3d.cpp,
true_particles.cpp, spectrum.cpp) rewritten as AUREA GLSL or frame scripts.

SCRIPTS: id -> animate(env, el, p) body, same ABI as the old packs.
SHADERS: id -> (controls it uses, builder(g, v)); v holds the GLSL value of a control.
"""
from port_sksl import convert_source

WAVE = "function __wave(c, kind) { const f = c - Math.floor(c); return kind > 0.5 ? 1 - 4 * Math.abs((f + 0.25) % 1 - 0.5) : Math.sin(f * Math.PI * 2); }\n"
HASH = "function __unit(s, k) { const x = Math.sin(s * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); }\n"
MOVE = "function __go(el, deg, d) { const a = deg * Math.PI / 180; el.transform.location.x += Math.cos(a) * d; el.transform.location.y += Math.sin(a) * d; }\n"
S = "const s = env.time * env.duration;\n"
SCRIPTS = {
    "autoshake": MOVE + "function animate(env, el, p) {" + S + """
  const x = s * p.frequency + p.evolution;
  __go(el, p.angle, p.magnitude * AM.simplexNoise(x, p.seed));
  __go(el, p.angle + 90, p.magnitude * p.slack * AM.simplexNoise(x + 7.225, p.seed - 8.075));
  el.transform.location.z += p.zshake * AM.simplexNoise(x + 3.61, p.seed + 5.27);
  return el;
}""",
    "randomdisplace": "function animate(env, el, p) {" + S + """
  const x = p.evolution + s * p.speed, y = p.seed * 7.919 + 0.5;
  el.transform.location.x += p.magnitude * AM.simplexNoise(x, y);
  el.transform.location.y += p.magnitude * AM.simplexNoise(x + 57.31, y + 23.17);
  return el;
}""",
    "randomjitter": HASH + MOVE + "function animate(env, el, p) {" + S + """
  const k = Math.floor(s * p.frequency + 1e-6);
  const along = (k % 2 ? -1 : 1) * (0.35 + 0.65 * __unit(p.seed + 1, k));
  __go(el, p.angle, p.magnitude * along);
  __go(el, p.angle + 90, p.magnitude * p.slack * (2 * __unit(p.seed + 2, k) - 1));
  el.transform.location.z += p.zjitter * (2 * __unit(p.seed + 3, k) - 1);
  return el;
}""",
    "oscillate": WAVE + MOVE + "function animate(env, el, p) {" + S + """
  const c = s * p.frequency + p.phase / 2;
  if (p.direction == 1) el.transform.location.z += p.magnitude * __wave(c, p.wave);
  else if (p.direction == 2) { __go(el, p.angle, p.magnitude * __wave(c + 0.25, p.wave)); __go(el, p.angle + 90, p.magnitude * __wave(c, p.wave)); }
  else __go(el, p.angle, p.magnitude * __wave(c, p.wave));
  return el;
}""",
    "swing": WAVE + "function animate(env, el, p) {" + S + """
  el.transform.angle += (p.angle1 + p.angle2) / 2 + (p.angle2 - p.angle1) / 2 * __wave(s * p.freq + p.phase / 2, p.wave);
  return el;
}""",
    "spin": "function animate(env, el, p) {" + S + "  el.transform.angle += (6 * p.rpm * s) % 360;\n  return el;\n}",
    "pulsesize": WAVE + "function animate(env, el, p) {" + S + """
  const k = Math.max(0, (p.shrink + p.grow) / 2 + (p.grow - p.shrink) / 2 * __wave(s * p.frequency + p.phase / 2, p.wave));
  el.transform.scale.x *= k; el.transform.scale.y *= k;
  return el;
}""",
    "pulseopacity": WAVE + "function animate(env, el, p) {" + S + """
  el.alpha *= 1 - p.strength * (0.5 - 0.5 * __wave(s * p.frequency + p.phase / 2, p.wave));
  return el;
}""",
    "scaleassist": """function animate(env, el, p) {
  if (p.axis != 1) el.transform.scale.x *= p.scale;
  if (p.axis == 1) el.transform.scale.y *= p.scale;
  else if (p.axis == 2) el.transform.scale.y *= p.scale * p.damp;
  else if (p.axis == 3) el.transform.scale.y *= 1 - p.damp * (p.scale - 1);
  return el;
}""",
}

COMMON = """float nh(float n) { return fract(sin(n * 12.9898 + 4.137) * 43758.5453); }
vec2 rot2(vec2 p, float a) { float c = cos(a), s = sin(a); return vec2(c * p.x - s * p.y, s * p.x + c * p.y); }
bool inside(vec2 p) { return all(greaterThanEqual(p, vec2(-1.0))) && all(lessThan(p, aurea.region.zw + 1.0)); }
"""
CENTRE = "vec2 centre = aurea.layer.xy * 0.5 - aurea.region.xy, p0 = uv * aurea.region.zw;"


def out(g, code, inputs=()):
    g.add(COMMON + code, g.target("out"), 1, list(inputs))


def gauss(g, src, axis, sigma, name):
    f = "sk_layer(p)" if src is None else f"textureLod({src}, p / aurea.region.zw, 0.0)"
    return g.add(f"""vec4 f(vec2 p) {{ return {f}; }}
vec4 aurea_main(vec2 uv) {{
    vec2 p = uv * aurea.region.zw;
    float s = {sigma};
    if (s < 0.05) return f(p);
    vec4 sum = vec4(0.0); float w = 0.0;
    int n = int(clamp(ceil(s * 3.0), 1.0, 32.0));
    for (int i = -n; i <= n; i++) {{
        float x = float(i) / float(n) * 3.0, k = exp(-0.5 * x * x);
        sum += f(p + {axis} * x * s) * k; w += k;
    }}
    return sum / w;
}}
""", g.target(name), 1, [src])


def box(g, src, axis, reach, name):
    f = "sk_layer(p)" if src is None else f"textureLod({src}, p / aurea.region.zw, 0.0)"
    return g.add(f"""vec4 f(vec2 p) {{ return {f}; }}
vec4 aurea_main(vec2 uv) {{
    vec2 p = uv * aurea.region.zw;
    float r = {reach};
    if (r < 0.1) return f(p);
    int n = int(clamp(ceil(r), 1.0, 32.0));
    vec4 sum = vec4(0.0);
    for (int i = 0; i < 2 * n; i++) sum += f(p + {axis} * ((float(i) + 0.5) / float(n) - 1.0) * r);
    return sum / float(2 * n);
}}
""", g.target(name), 1, [src])


X, Y = "vec2(1.0, 0.0)", "vec2(0.0, 1.0)"


def blur_with(g, v, strength):
    # Smooth: gaussian, sigma strength / 3. Box: one square average. Fast Box: `iterations` box rounds.
    b = f"({v['shape']} > 0.5 && {v['shape']} < 1.5)"
    fast = f"({v['shape']} > 1.5)"
    k = f"(({strength}) / 3.0)"
    s = f"({fast} ? {k} * sqrt((170.0 + 445.0 / max({v['iterations']}, 1.0)) / 259.0) : {k})"
    a = gauss(g, None, X, f"{b} ? 0.0 : {s}", "gx")
    a = gauss(g, a, Y, f"{b} ? 0.0 : {s}", "gy")
    a = box(g, a, X, f"{b} ? {k} : 0.0", "bx")
    box(g, a, Y, f"{b} ? {k} : 0.0", "by")


def smear(g, v):
    a = f"radians({v['angle']})"
    gauss(g, None, f"vec2(cos({a}), sin({a}))", f"max({v['length']}, 0.0) * 0.3", "smear")


def distance_field(g, limit):
    """Distance in pixels to the shape, as in kGlowRows / kGlowColumns but with sub-pixel steps."""
    a = g.add(f"""vec4 aurea_main(vec2 uv) {{
    vec2 p = uv * aurea.region.zw;
    float n = {limit}, best = n; int k = int(clamp(ceil(n), 1.0, 96.0));
    for (int i = 0; i <= k; i++) {{
        float d = float(i) / float(k) * n;
        if (d >= best) break;
        if (sk_layer(p + vec2(d, 0.0)).a > 0.5 || sk_layer(p - vec2(d, 0.0)).a > 0.5) best = d;
    }}
    return vec4(best / n, 0.0, 0.0, 1.0);
}}
""", g.target("rows"), 1, [])
    return g.add(f"""vec4 aurea_main(vec2 uv) {{
    vec2 p = uv * aurea.region.zw;
    float n = {limit}, best = n * n; int k = int(clamp(ceil(n), 1.0, 96.0));
    for (int i = -k; i <= k; i++) {{
        float y = float(i) / float(k) * n;
        vec2 q = (p + vec2(0.0, y)) / aurea.region.zw;
        float r = q.y < 0.0 || q.y > 1.0 ? n : textureLod({a}, q, 0.0).r * n;
        best = min(best, r * r + y * y);
    }}
    return vec4(min(sqrt(best) / n, 1.0), 0.0, 0.0, 1.0);
}}
""", g.target("field"), 1, [a])


def glow(g, v):
    reach = f"(max({v['radius']}, 0.0) * 0.345)"
    f = distance_field(g, f"max({reach} * 1.05 + 2.0, 1.0)")
    out(g, f"""vec4 aurea_main(vec2 uv) {{
    vec4 src = sk_layer(uv * aurea.region.zw);
    float reach = {reach}, n = max(reach * 1.05 + 2.0, 1.0), hard = clamp({v['hardness']}, 0.0, 1.0);
    if (reach <= 0.0) return src;
    float edge = min(reach / 4.0, 1.0), grow = hard * reach - 0.5 * edge, soft = (1.0 - hard) * reach + edge;
    float r = textureLod({f}, uv, 0.0).r, d = max(r * n - 0.5, 0.0);
    float g = r > 0.995 ? 0.0 : 1.0 - smoothstep(grow - soft, grow + soft, d);
    if ({v['spread']} > 0.5 && src.a > 0.0) g = 1.0;
    vec4 tint = {v['color']};
    float k = g * clamp({v['alpha']}, 0.0, 1.0) * tint.a;
    return src + vec4(tint.rgb * k, k) * (1.0 - src.a);
}}
""", [f])


def outline(g, v):
    f = distance_field(g, f"max({v['radius']} + 1.0, 1.0)")
    out(g, f"""vec4 aurea_main(vec2 uv) {{
    vec4 src = sk_layer(uv * aurea.region.zw), tint = {v['color']};
    float w = max({v['radius']}, 0.0), n = max(w + 1.0, 1.0), d = textureLod({f}, uv, 0.0).r * n - 0.5;
    float k = w > 0.0 ? clamp(w - d + 0.5, 0.0, 1.0) * tint.a : 0.0;
    if ({v['style']} > 0.5 && {v['style']} < 1.5) return vec4(tint.rgb * k, k);
    if ({v['style']} > 1.5) {{
        vec4 c = src.a >= 0.5 ? src : vec4(1.0, 0.0, 0.0, 1.0) * clamp(w - d + 0.5, 0.0, 1.0);
        return mix(c, vec4(0.0, 1.0, 0.0, 1.0), src.a >= 0.5 ? 0.0 : clamp(w * 0.5 - d + 0.5, 0.0, 1.0));
    }}
    return src + vec4(tint.rgb * k, k) * (1.0 - src.a);
}}
""", [f])


def backdrop(g, v):
    g.backdrop, g.backdrop_label = True, "Layer Beneath"
    out(g, f"""vec4 aurea_main(vec2 uv) {{
    vec4 own = sk_layer(uv * aurea.region.zw);
    if (!p_backdrop_connected) return own;
    vec4 b = textureLod(p_backdrop, uv, 0.0);
    b = vec4(b.rgb * b.a, b.a);
    vec4 cut = {v['mask']} > 0.5 && {v['spill']} < 0.5 ? b * own.a : b;
    float m = clamp({v['mix']}, 0.0, 1.0);
    return cut + (own * m) - cut * own.a * m;
}}
""")


RANGE = ("rangePosition rangeScale rangeRotation rangeOpacity fillColor fillAmount rangeStart rangeEnd rangeOffset easing randomOrder seed "
         "randomPosition randomRotation randomScale randomOpacity").split()


def copies(g, v, most, head, spot, total="n"):
    """Copies are met from the front one to the back one, so opaque pictures stop early."""
    top = f"{v['style']} > 0.5" if "style" in v else "true"
    out(g, f"""float eased(float x) {{ float e = {v['easing']}; return e < 0.5 ? x : e < 1.5 ? x * x : e < 2.5 ? 1.0 - (1.0 - x) * (1.0 - x) : x * x * (3.0 - 2.0 * x); }}
vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    vec4 sum = vec4(0.0), fill = {v['fillColor']};
    {head}
    int total = {total};
    float a0 = {v['rangeStart']} + {v['rangeOffset']}, a1 = {v['rangeEnd']} + {v['rangeOffset']}, sd = {v['seed']} * 17.31 + 3.0;
    for (int k = 0; k < {most}; k++) {{
        if (k >= total || sum.a > 0.996) break;
        int i = {top} ? total - 1 - k : k;
        float fi = float(i), u = total > 1 ? fi / float(total - 1) : 0.0, turn = 0.0, size = 1.0;
        vec2 at = vec2(0.0);
        {spot}
        if ({v['randomOrder']} > 0.5) u = nh(sd * 3.7 + fi);
        float w = eased(a1 - a0 > 1e-6 ? clamp((u - a0) / (a1 - a0), 0.0, 1.0) : (u >= a0 ? 1.0 : 0.0));
        vec4 r = vec4(nh(sd + fi * 5.0), nh(sd + fi * 5.0 + 1.0), nh(sd + fi * 5.0 + 2.0), nh(sd + fi * 5.0 + 3.0)) * 2.0 - 1.0;
        at += {v['rangePosition']} * w + {v['randomPosition']} * r.xy;
        turn += {v['rangeRotation']} * w + {v['randomRotation']} * r.z;
        size *= mix(1.0, max({v['rangeScale']}, 0.0), w) * max(0.0, 1.0 + {v['randomScale']} * r.w);
        float alpha = clamp(mix(1.0, clamp({v['rangeOpacity']}, 0.0, 1.0), w) + {v['randomOpacity']} * (nh(sd + fi * 5.0 + 4.0) * 2.0 - 1.0), 0.0, 1.0);
        if (size < 1e-4 || alpha <= 0.0) continue;
        vec2 q = rot2(p0 - centre - at, -radians(turn)) / size + centre;
        if (!inside(q)) continue;
        vec4 c = sk_layer(q);
        c.rgb = mix(c.rgb, fill.rgb * c.a, clamp({v['fillAmount']} * w, 0.0, 1.0));
        sum += c * alpha * (1.0 - sum.a);
    }}
    return sum;
}}
""")


def linear(g, v):
    copies(g, v, 150, f"int n = int(clamp({v['count']} + 0.5, 0.0, 150.0));",
           f"at = ((n > 1 ? u : 0.5) - 0.5) * {v['position']};")


def grid(g, v):
    copies(g, v, 1024, f"int n = int(clamp({v['count']} + 0.5, 0.0, 32.0));",
           f"vec2 cell = vec2(float(i % n), float(i / n)) / float(max(n - 1, 1)); if (n == 1) cell = vec2(0.5);\n"
           f"        at = (cell - 0.5) * {v['position']} + vec2((i / n) % 2 == 1 ? {v['stagger']} : 0.0, 0.0);", "n * n")


def radial(g, v):
    copies(g, v, 150, f"int n = int(clamp({v['count']} + 0.5, 0.0, 150.0)); float sweep = {v['sweep']};",
           f"float a = {v['angle']} + (n > 1 ? sweep * fi / (abs(sweep) >= 359.999 ? float(n) : float(n - 1)) : 0.0);\n"
           f"        at = vec2(sin(radians(a)), -cos(radians(a))) * {v['radius']}; turn = a + {v['orientation']}; size = max({v['scale']}, 0.0);")


def scattered(g, v):
    copies(g, v, 150, f"int n = int(clamp({v['count']} + 0.5, 0.0, 150.0)); float ss = {v['scatterSeed']} * 31.7 + 0.5;",
           f"float a = 6.2831853 * (nh(ss + fi * 3.0) + {v['evolution']} * (nh(ss + fi * 3.0 + 1.0) * 2.0 - 1.0));\n"
           f"        at = vec2(cos(a), sin(a)) * max({v['radius']}, 0.0) * sqrt(nh(ss + fi * 3.0 + 2.0));")


def repeat(g, v):
    out(g, f"""vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    int n = int(clamp({v['count']} + 0.5, 0.0, 256.0));
    float turn = radians({v['angle']}), size = max({v['scale']}, 1e-4);
    vec2 q = p0 - centre;
    vec4 sum = vec4(0.0);
    // Copy i sits at offset + turn + scale applied i times; copy 0 is on top.
    for (int i = 0; i < 256; i++) {{
        if (i >= n || sum.a > 0.996) break;
        if (inside(q + centre)) {{
            float alpha = n > 1 ? mix(1.0, clamp({v['alpha']}, 0.0, 1.0), float(i) / float(n - 1)) : 1.0;
            sum += sk_layer(q + centre) * alpha * (1.0 - sum.a);
        }}
        q = rot2(q - {v['offset']}, -turn) / size;
    }}
    return sum;
}}
""")


def feedback(g, v):
    out(g, f"""vec3 hue(vec3 c, float deg) {{
    float a = radians(deg), k = cos(a), s = sin(a) / sqrt(3.0), q = (1.0 - k) / 3.0;
    return clamp(mat3(k + q, q + s, q - s, q - s, k + q, q + s, q + s, q - s, k + q) * c, 0.0, 1.0);
}}
vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    int n = int(clamp({v['copies']} + 0.5, 1.0, 64.0));
    float zoom = clamp({v['zoom']}, 0.1, 1.5), turn = radians({v['rotation']}), fade = clamp({v['fade']}, 0.0, 1.0), mode = {v['blend']};
    vec2 pivot = centre + {v['center']}, q = p0;
    vec4 own = sk_layer(p0), acc = own;
    // Smaller copies lie over the picture, larger ones behind it.
    bool inward = zoom < 1.0;
    vec4 behind = own;
    float alpha = 1.0;
    for (int i = 1; i <= 64; i++) {{
        if (i > n) break;
        alpha *= fade;
        if (alpha < 0.004) break;
        q = rot2(q - pivot - {v['offset']}, -turn) / zoom + pivot;
        if (!inside(q)) continue;
        vec4 c = sk_layer(q);
        c.rgb = hue(c.rgb, {v['hueShift']} * float(i));
        c *= alpha;
        if (mode > 1.5) acc = acc + c - acc * c;
        else if (mode > 0.5) acc = min(acc + c, vec4(1.0));
        else if (inward) acc = c + acc * (1.0 - c.a);
        else acc = acc + c * (1.0 - acc.a);
    }}
    return acc;
}}
""")


def field(g, v):
    out(g, f"""vec3 blend(vec3 b, vec3 s, float m) {{
    if (m < 0.5) return s; if (m < 1.5) return min(b + s, 1.0); if (m < 2.5) return b + s - b * s; if (m < 3.5) return b * s;
    if (m < 4.5) return max(b, s); if (m < 5.5) return min(b, s);
    if (m < 6.5) return mix(2.0 * b * s, 1.0 - 2.0 * (1.0 - b) * (1.0 - s), step(0.5, b)); return abs(b - s);
}}
float h3(vec3 c, float k) {{ vec3 q = fract(c * vec3(0.1031, 0.1030, 0.0973) + k * 0.137); q += dot(q, q.yxz + 33.33); return fract((q.x + q.y) * q.z); }}
vec3 grad(float u) {{ vec3 a = {v['color1']}.rgb, b = {v['color2']}.rgb, c = {v['color3']}.rgb; u *= 2.0; return u < 1.0 ? mix(a, b, u) : mix(b, c, u - 1.0); }}
vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    float focal = max(aurea.layer.x, aurea.layer.y), cell = focal * 0.2 * clamp({v['scale']}, 0.05, 20.0), size = max({v['size']}, 0.0);
    float far = clamp({v['amount']}, 0.0, 40.0), radius = 0.5 * length(aurea.layer.xy), seed = {v['seed']} + 11.0;
    int layers = int(ceil(far)) + 1;
    vec4 sum = vec4(0.0);
    vec2 px = p0 - centre;
    float first = floor({v['z']} / cell) + 1.0;
    // From the nearest slice of the field to the farthest one.
    for (int k = 0; k < 42; k++) {{
        if (k >= layers || sum.a > 0.996) break;
        float iz = first + float(k);
        vec2 base = floor((px * ((iz + 0.5) * cell - {v['z']}) / focal + {v['position']}) / cell);
        for (int j = 0; j < 9; j++) {{
            vec3 id = vec3(base + vec2(float(j % 3) - 1.0, float(j / 3) - 1.0), iz);
            if (h3(id, seed) >= clamp({v['density']}, 0.0, 1.0)) continue;
            vec3 r = vec3(h3(id, seed + 1.0), h3(id, seed + 2.0), h3(id, seed + 3.0)) - 0.5;
            r += 0.35 * sin({v['evolution']} * 0.5 * 3.1 + vec3(h3(id, seed + 11.0), h3(id, seed + 12.0), h3(id, seed + 13.0)) * 40.0) * step(1e-5, abs({v['evolution']}));
            r *= clamp({v['slack']}, 0.0, 1.0);
            float z = (iz + 0.5 + r.z) * cell - {v['z']}, near = clamp((z - cell) / cell, 0.0, 1.0), depth = clamp((z / cell - 1.0) / max(far - 1.0, 0.001), 0.0, 1.0);
            if (z <= cell || z >= far * cell) continue;
            float k3 = focal / z, s = size * max(0.0, 1.0 + {v['sizeVariance']} * (2.0 * h3(id, seed + 4.0) - 1.0)) * k3 * cell * 0.5 / radius;
            if (s < 1e-5) continue;
            vec2 at = ((id.xy + 0.5 + r.xy) * cell - {v['position']}) * k3;
            vec2 q = rot2(px - at, -radians({v['angle']} + {v['angleVariance']} * 180.0 * (2.0 * h3(id, seed + 5.0) - 1.0))) / s + centre;
            if (any(lessThan(q, -aurea.region.xy)) || any(greaterThan(q, aurea.layer.xy - aurea.region.xy))) continue;
            vec4 c = sk_layer(q) * clamp({v['alpha']}, 0.0, 1.0) * (1.0 - clamp({v['fade']}, 0.0, 1.0) * depth) * near * near * (3.0 - 2.0 * near);
            if ({v['coloring']} > 0.5) {{
                vec3 t = grad({v['coloring']} < 1.5 ? h3(id, seed + 6.0) : depth);
                float lt = dot(t, vec3(0.3, 0.59, 0.11)), lc = c.a > 0.0 ? dot(c.rgb / c.a, vec3(0.3, 0.59, 0.11)) : 0.0;
                c.rgb = ({v['lockLuminance']} > 0.5 ? clamp(t + lc - lt, 0.0, 1.0) : t) * c.a;
            }}
            if ({v['blending']} > 0.5 && sum.a > 0.0 && c.a > 0.0) {{
                vec3 m = blend(c.rgb / c.a, sum.rgb / sum.a, {v['blending']});
                sum = vec4(c.rgb * (1.0 - sum.a) + sum.rgb * (1.0 - c.a) + m * c.a * sum.a, c.a + sum.a - c.a * sum.a);
            }} else sum += c * (1.0 - sum.a);
        }}
    }}
    return sum;
}}
""")


KINDS = """float shape(vec2 q, float kind, out float light) {
    float r = length(q); light = 1.0;
    if (kind < 0.5) return 1.0 - smoothstep(0.35, 1.0, r);                                         // snow
    if (kind < 1.5) return exp(-r * r * 6.0) + 0.6 * max(0.0, 1.0 - r * 2.2);                      // sparks
    if (kind < 2.5) return step(abs(q.x), 0.85) * step(abs(q.y), 0.5);                             // confetti
    if (kind < 3.5) { float ring = smoothstep(0.7, 0.92, r) * (1.0 - smoothstep(0.92, 1.0, r)); float d = length(q - vec2(-0.35, -0.4)); return clamp(ring * 0.9 + 0.12 * step(r, 0.95) + 0.8 * (1.0 - smoothstep(0.08, 0.2, d)), 0.0, 1.0); } // bubbles
    if (kind < 4.5) return 0.55 * (1.0 - smoothstep(0.0, 1.0, r));                                 // dust
    if (kind < 5.5) { vec2 h = vec2(abs(q.x), -q.y + 0.25) * 1.15; float a = atan(h.x, h.y) / 3.14159; float d = (13.0 * a - 22.0 * a * a + 10.0 * a * a * a) / (6.0 - 5.0 * a); return 1.0 - smoothstep(d - 0.05, d + 0.02, length(h)); } // hearts
    if (kind < 6.5) { float a = atan(q.x, -q.y), k = 6.2831853 / 5.0; float m = cos(floor(0.5 + a / k) * k - a) * r; float s = 0.42 / max(cos(mod(a + k * 0.5, k) - k * 0.5), 0.2); float e = mix(0.95, 0.42, abs(mod(a / k + 0.5, 1.0) - 0.5) * 2.0); return 1.0 - smoothstep(e - 0.05, e + 0.02, r); } // stars
    vec2 e = vec2(q.x * 1.7, q.y); float d = length(e) + 0.25 * q.y * abs(q.x); light = 0.85 + 0.15 * q.x; return 1.0 - smoothstep(0.9, 1.0, d); // petals
}
"""


def particles(g, v):
    out(g, KINDS + f"""vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    vec4 own = sk_layer(p0), sum = vec4(0.0);
    vec2 px = p0 - centre - {v['position']};
    float t = aurea.time.x, life0 = max({v['lifetime']}, 0.1), kind = {v['kind']}, sd = {v['seed']} * 13.7 + 1.0, em = {v['emission']};
    float every = {v['every']}, beat = 60.0 / max({v['bpm']}, 1.0) * exp2({v['beats']});
    // Continuous: a ring of rate * lifetime particles reborn one after the other.
    int n = int(clamp(em < 0.5 ? {v['rate']} * life0 : {v['count']}, 0.0, 400.0));
    float period = em < 0.5 ? life0 : em < 1.5 ? (every > 0.0 ? max(every, 0.05) : 1e6) : beat;
    float base = 0.010 * min(aurea.layer.x, aurea.layer.y) * max({v['size']}, 0.0) * (kind < 0.5 ? 0.55 : kind < 1.5 ? 0.45 : kind < 2.5 ? 0.9 : kind < 3.5 ? 1.5 : kind < 4.5 ? 0.35 : kind > 7.5 ? 6.0 : 1.3);
    vec2 area = aurea.layer.xy * 0.5 * max({v['emitterSize']}, 0.0);
    float drag = max({v['drag']}, 0.0);
    for (int i = 0; i < 400; i++) {{
        if (i >= n || sum.a > 0.996) break;
        float fi = float(i), since = t - (em < 0.5 ? fi / float(max(n, 1)) * life0 : em < 1.5 ? {v['start']} : 0.0);
        if ({v['prewarm']} > 0.5 && em < 0.5) since += life0;
        if (since < 0.0) continue;
        float cyc = floor(since / period), age = since - cyc * period, h = sd + fi * 7.31 + mod(cyc, 997.0) * 3.77;
        float life = life0 * (1.0 - {v['lifeVariation']} * nh(h)), u = age / life;
        if (u >= 1.0) continue;
        float dir = radians({v['direction']} + (nh(h + 1.0) - 0.5) * {v['spread']}), sp = {v['speed']} * (1.0 - {v['speedVariation']} * nh(h + 2.0));
        vec2 r = vec2(nh(h + 3.0), nh(h + 4.0)) * 2.0 - 1.0;
        vec2 at = {v['emitter']} < 0.5 ? vec2(0.0) : {v['emitter']} < 1.5 ? vec2(r.x * area.x, -area.y) : {v['emitter']} < 2.5 ? r * area
            : (abs(r.x) > abs(r.y) ? vec2(sign(r.x), r.y / max(abs(r.x), 1e-3)) : vec2(r.x / max(abs(r.y), 1e-3), sign(r.y))) * area;
        float move = drag > 1e-4 ? (1.0 - exp(-drag * age)) / drag : age, fall = drag > 1e-4 ? (age - move) / drag : age * age * 0.5;
        vec2 vel = vec2(cos(dir), sin(dir)) * sp, acc = vec2({v['wind']}, {v['gravity']}) * (0.7 + 0.6 * nh(h + 5.0));
        at += vel * move + acc * fall;
        float ph = 6.2831853 * nh(h + 6.0), sw = {v['swirlSpeed']} * 6.2831853;
        at += {v['swirl']} * vec2(sin(age * sw + ph), 0.5 * cos(age * sw * 0.8 + ph));
        float size = base * mix(1.0, {v['endSize']}, u) * (1.0 - {v['sizeVariation']} * nh(h + 7.0));
        if ({v['depth']} > 0.5) {{ float z = {v['zSpeed']} * age + {v['zSpread']} * (nh(h + 8.0) - 0.5), k = 1.0 / max(1.0 + z * {v['perspective']} / max(aurea.layer.x, aurea.layer.y), 0.05); at *= k; size *= k; }}
        vec2 q = px - at;
        if (size < 0.05 || max(abs(q.x), abs(q.y)) > size * 1.5) continue;
        vec2 vn = vel * exp(-drag * age) + acc * move;
        float turn = {v['randomRotation']} * ph + radians({v['spin']}) * age * (1.0 - {v['spinVariation']} * nh(h + 9.0));
        if ({v['orientation']} > 0.5) turn += atan(vn.y, vn.x);
        q = rot2(q, -turn) / size;
        float fade = smoothstep(0.0, max({v['fadeIn']}, 1e-4), u) * (1.0 - smoothstep(1.0 - max({v['fadeOut']}, 1e-4), 1.0, u));
        fade *= 1.0 - {v['twinkle']} * (0.5 + 0.5 * sin(age * 18.0 + ph));
        vec4 col = {v['colorMode']} < 0.5 ? {v['color']} : mix({v['color']}, {v['color2']}, {v['colorMode']} < 1.5 ? nh(h + 10.0) : u);
        if (kind > 1.5 && kind < 2.5 && {v['colorMode']} < 0.5 && {v['colorVariation']} <= 0.0) col.rgb *= 0.55 + 0.45 * cos(6.2831853 * (nh(h + 11.0) + vec3(0.0, 0.33, 0.67)));
        col.rgb = clamp(col.rgb + (vec3(nh(h + 12.0), nh(h + 13.0), nh(h + 14.0)) - 0.5) * {v['colorVariation']}, 0.0, 1.0);
        vec4 c;
        if (kind > 7.5) {{
            vec2 s = q * vec2(1.0, aurea.layer.x / aurea.layer.y) * aurea.layer.xy * 0.5 + centre;
            if (abs(q.x) > 1.0 || abs(q.y * aurea.layer.x / aurea.layer.y) > 1.0) continue;
            c = sk_layer(s); c.rgb = mix(c.rgb, col.rgb * c.a, clamp({v['tint']}, 0.0, 1.0)); c *= fade;
        }} else {{
            float light, k = shape(q, kind, light) * fade * col.a;
            c = vec4(col.rgb * light * k, k);
        }}
        if ({v['blend']} > 1.5) sum = sum + c - sum * c; else if ({v['blend']} > 0.5) sum = min(sum + c, vec4(1.0)); else sum += c * (1.0 - sum.a);
    }}
    if ({v['layer']} > 1.5) return sum;
    if ({v['blend']} > 0.5) return vec4({v['blend']} > 1.5 ? own.rgb + sum.rgb - own.rgb * sum.rgb : min(own.rgb + sum.rgb, vec3(1.0)), own.a + sum.a - own.a * sum.a);
    return {v['layer']} < 0.5 ? sum + own * (1.0 - sum.a) : own + sum * (1.0 - own.a);
}}
""")


PHYS = ("amount life lifeRandom timeScale timeOffset emitter originX originY originZ spawnX spawnY spawnZ velocityX velocityY velocityZ spread directionSpread "
        "velocityRandom speedStart speedEnd gravityX gravity gravityZ windX windY windZ forceRandom drag turbulence noiseFrequency radius sizeStart sizeEnd lifeCurve "
        "variation tint colorStart colorEnd colorRandom opacityStart opacityEnd opacityRandom softFade rotation rotationRandom rotationSpeed spinRandom alignVelocity "
        "useTexture additive cameraX cameraY cameraZ camRotationX camRotationY camRotationZ fov worldScale spriteAspect dimension").split()


def true_particles(g, v):
    V = lambda n, z=True: f"vec3({v[n + 'X']}, {v[n + 'Y']}, {v[n + 'Z']})"  # noqa: E731
    out(g, f"""vec3 back(vec3 p, vec3 d) {{
    vec3 a = -radians(d);
    p.xy = rot2(p.xy, a.z);
    p = vec3(cos(a.y) * p.x + sin(a.y) * p.z, p.y, -sin(a.y) * p.x + cos(a.y) * p.z);
    p.yz = rot2(p.yz, a.x);
    return p;
}}
vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    vec2 px = p0 - centre;
    int n = int(clamp({v['amount']} + 0.5, 1.0, 512.0));
    bool flat2 = {v['dimension']} < 0.5, tex = {v['useTexture']} > 0.5;
    float time = aurea.time.x * {v['timeScale']} + {v['timeOffset']}, k = {v['drag']}, focal = {v['worldScale']} / tan(radians({v['fov']}) * 0.5);
    vec3 cam = {V('camera')}, look = {V('camRotation')}, vel0 = {V('velocity')}, origin = {V('origin')}, box = {V('spawn')};
    vec3 push = vec3({v['gravityX']}, {v['gravity']}, {v['gravityZ']}) + {V('wind')};
    vec4 sum = vec4(0.0);
    for (int i = 0; i < 512; i++) {{
        if (i >= n) break;
        float fi = float(i), life = max(0.05, {v['life']} * (1.0 - {v['lifeRandom']} * nh(fi * 1.7 + 97.0))), since = time - fi * life / float(n);
        if (since < 0.0) continue;
        float cyc = floor(since / life), age = since - cyc * life, u = age / life, h = fi * 13.37 + mod(cyc, 997.0) * 5.71 + 1.0;
        float an = nh(h) * 6.2831853, z = nh(h + 1.0) * 2.0 - 1.0, q3 = nh(h + 2.0);
        vec3 dir = vec3(sqrt(max(0.0, 1.0 - z * z)) * vec2(cos(an), sin(an)), z), spawn = vec3(0.0);
        if ({v['emitter']} > 2.5) spawn = vec3(vec2(cos(an), sin(an)) * sqrt(q3) * box.xy, 0.0);
        else if ({v['emitter']} > 1.5) spawn = (vec3(nh(h + 3.0), nh(h + 4.0), nh(h + 5.0)) * 2.0 - 1.0) * box;
        else if ({v['emitter']} > 0.5) spawn = dir * pow(q3, 1.0 / 3.0) * box;
        float cone = radians({v['directionSpread']});
        if (flat2) {{ float b = {v['directionSpread']} >= 179.999 ? an : atan(vel0.y, vel0.x) + (nh(h + 6.0) * 2.0 - 1.0) * cone; dir = vec3(cos(b), sin(b), 0.0); spawn.z = 0.0; }}
        else if ({v['directionSpread']} < 179.999) {{
            vec3 ax = length(vel0) > 1e-6 ? normalize(vel0) : vec3(0.0, -1.0, 0.0), tg = normalize(cross(ax, abs(ax.z) < 0.9 ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 1.0, 0.0)));
            float ca = 1.0 + (cos(cone) - 1.0) * nh(h + 6.0);
            dir = ax * ca + (tg * cos(an) + cross(ax, tg) * sin(an)) * sqrt(max(0.0, 1.0 - ca * ca));
        }}
        vec3 v0 = (vel0 + dir * {v['spread']}) * (1.0 + {v['velocityRandom']} * (nh(h + 7.0) * 2.0 - 1.0));
        vec3 acc = push * (1.0 + {v['forceRandom']} * (nh(h + 8.0) * 2.0 - 1.0)) + v0 * (({v['speedEnd']} - {v['speedStart']}) / life);
        float go = k > 1e-4 ? (1.0 - exp(-k * age)) / k : age, fo = k > 1e-4 ? (age - go) / k : age * age * 0.5;
        vec3 p = origin + spawn + v0 * {v['speedStart']} * go + acc * fo, vn = v0 * {v['speedStart']} * exp(-k * age) + acc * go;
        if ({v['turbulence']} > 0.0) {{
            float f = max({v['noiseFrequency']}, 0.01); vec3 ph = vec3(nh(h + 9.0), nh(h + 10.0), nh(h + 11.0)) * 6.2831853 + p.yzx * f;
            p += {v['turbulence']} * (sin(ph) * age / f * 0.0 + (cos(ph) * age - (sin(ph + age * f) - sin(ph)) / f) / f);
        }}
        if (flat2) {{ p.z = 0.0; vn.z = 0.0; }}
        vec3 e = back(p - cam, look);
        if (e.z <= 0.05) continue;
        float mixed = pow(u, {v['lifeCurve']}), r = {v['radius']} * mix({v['sizeStart']}, {v['sizeEnd']}, mixed) * (1.0 - {v['variation']} * nh(h + 12.0)) * focal / e.z;
        vec2 q = px - e.xy * focal / e.z;
        float reach = r * max(1.0, {v['spriteAspect']}) * 1.45;
        if (r <= 0.02 || max(abs(q.x), abs(q.y)) > reach) continue;
        float turn = {v['rotation']} + {v['rotationRandom']} * (nh(h + 13.0) * 2.0 - 1.0) + {v['rotationSpeed']} * (1.0 + {v['spinRandom']} * (nh(h + 14.0) * 2.0 - 1.0)) * age;
        if ({v['alignVelocity']} > 0.5) {{ vec3 w = back(vn, look); vec2 d = w.xy * e.z - e.xy * w.z; turn += degrees(atan(d.y, d.x)); }}
        q = rot2(q, -radians(turn)) / r; q.x /= max({v['spriteAspect']}, 0.01);
        float alpha = mix({v['opacityStart']}, {v['opacityEnd']}, mixed) * (1.0 - {v['opacityRandom']} * nh(h + 15.0));
        if ({v['softFade']} > 0.5) alpha *= smoothstep(0.0, 0.08, u) * (1.0 - smoothstep(0.65, 1.0, u));
        vec4 col = {v['tint']} * mix({v['colorStart']}, {v['colorEnd']}, mixed);
        col.rgb *= 1.0 - {v['colorRandom']} * vec3(nh(h + 16.0), nh(h + 17.0), nh(h + 18.0));
        vec4 c;
        if (tex) {{ if (max(abs(q.x), abs(q.y)) > 1.0) continue; c = sk_layer(q * aurea.layer.xy * 0.5 + centre); c.rgb *= col.rgb; c *= col.a * clamp(alpha, 0.0, 1.0); }}
        else {{ float d = clamp((1.0 - length(q)) / 0.8, 0.0, 1.0) * col.a * clamp(alpha, 0.0, 1.0); c = vec4(col.rgb * d, d); }}
        sum = {v['additive']} > 0.5 ? vec4(sum.rgb + c.rgb, sum.a + c.a - sum.a * c.a) : sum + c * (1.0 - sum.a);
    }}
    vec4 own = tex ? vec4(0.0) : sk_layer(p0);
    return {v['additive']} > 0.5 ? vec4(min(own.rgb + sum.rgb, vec3(1.0)), own.a + sum.a - own.a * sum.a) : sum + own * (1.0 - sum.a);
}}
""")


def spectrum(g, v):
    g.uses.append("audio")
    out(g, f"""float level(float k, float n) {{
    if ({v['reverse']} > 0.5) k = n - 1.0 - k;
    float f = {v['minHz']} * pow(max({v['maxHz']}, {v['minHz']} + 1.0) / {v['minHz']}, (k + 0.5) / n);
    float a = AUREA_AUDIO_VALID ? aurea_audio(clamp(f / 22050.0, 0.0, 1.0)) : 0.18 + 0.12 * sin(k * 0.7);
    a = max(0.0, (a - {v['gate']}) / (1.0 - {v['gate']})) * {v['gain']};
    float db = 20.0 * log(max(a, 1e-6)) / log(10.0);
    return max({v['minimum']}, clamp((db - {v['floorDb']}) / -{v['floorDb']}, 0.0, 1.0));
}}
float seg(vec2 p, vec2 a, vec2 b) {{ vec2 q = p - a, d = b - a; return length(q - d * clamp(dot(q, d) / max(dot(d, d), 1e-6), 0.0, 1.0)); }}
vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    vec4 own = sk_layer(p0);
    vec2 p = p0 - centre;
    float n = floor(clamp({v['count']}, 4.0, 256.0) + 0.5), w = {v['width']}, h = {v['height']}, st = floor({v['style']} + 0.5), th = {v['thickness']} * 0.5, d = 1e5;
    float r0 = {v['radius']}, sweep = radians({v['sweep']}), a0 = radians({v['angle']});
    bool radial = st == 3.0 || st == 4.0 || st == 6.0, closed = {v['sweep']} > 359.9;
    if (st == 0.0) {{
        float stp = w / n, i = floor((p.x + w * 0.5) / stp);
        if (i >= 0.0 && i < n) {{
            float hh = h * level(i, n), x = -w * 0.5 + stp * (i + 0.5);
            vec2 c = vec2(x, {v['mirror']} > 0.5 ? 0.0 : h * 0.5 - hh * 0.5), q = abs(p - c) - vec2(stp * (1.0 - {v['gap']}) * 0.5, hh * 0.5);
            d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
        }}
    }} else if (!radial) {{
        float x = clamp((p.x + w * 0.5) / w, 0.0, 1.0) * (n - 1.0), i = min(floor(x), n - 2.0);
        for (float k = max(i - 1.0, 0.0); k <= min(i + 1.0, n - 2.0); k += 1.0) {{
            vec2 a = vec2(-w * 0.5 + w * k / (n - 1.0), h * 0.5 - h * level(k, n)), b = vec2(-w * 0.5 + w * (k + 1.0) / (n - 1.0), h * 0.5 - h * level(k + 1.0, n));
            if (st == 5.0) d = min(d, min(length(p - a), length(p - b)) - th);
            else {{
                d = min(d, seg(p, a, b) - (st == 1.0 ? th : 0.5));
                if (st == 1.0 && {v['mirror']} > 0.5) d = min(d, seg(vec2(p.x, -p.y), a, b) - th);
                if (st == 2.0 && p.x >= a.x && p.x <= b.x && p.y <= h * 0.5 && p.y >= mix(a.y, b.y, (p.x - a.x) / max(b.x - a.x, 1e-4))) d = -1.0;
            }}
        }}
    }} else {{
        float m = closed ? n : n - 1.0, an = atan(p.y, p.x) - a0; an = mod(an, 6.2831853);
        float x = an / max(sweep, 1e-4) * m, i = floor(x);
        for (float k = i - 1.0; k <= i + 1.0; k += 1.0) {{
            float ka = closed ? mod(k, n) : k, kb = closed ? mod(k + 1.0, n) : k + 1.0;
            if (!closed && (ka < 0.0 || kb > n - 1.0) && st != 3.0) continue;
            if (!closed && (ka < 0.0 || ka > n - 1.0)) continue;
            float aa = a0 + sweep * ka / m, ab = a0 + sweep * kb / m, ra = r0 + h * level(ka, n), rb = r0 + h * level(kb, n);
            vec2 va = vec2(cos(aa), sin(aa)), vb = vec2(cos(ab), sin(ab));
            if (st == 3.0) {{ d = min(d, seg(p, va * r0, va * ra) - th); continue; }}
            d = min(d, seg(p, va * ra, vb * rb) - (st == 4.0 ? th : 0.5));
            if (st == 6.0) {{ vec2 A = va * ra, B = vb * rb; float s1 = A.x * p.y - A.y * p.x, s2 = p.x * B.y - p.y * B.x, s3 = (B.x - A.x) * (p.y - A.y) - (B.y - A.y) * (p.x - A.x); if (s1 >= 0.0 && s2 >= 0.0 && s3 >= 0.0) d = -1.0; }}
        }}
    }}
    vec2 g1 = vec2(w, -h); float u = radial ? length(p) / max(r0 + h, 1.0) : dot(p - vec2(-w, h) * 0.5, g1) / max(dot(g1, g1), 1.0);
    vec4 col = mix({v['colorLow']}, {v['colorHigh']}, clamp(u, 0.0, 1.0));
    float k = clamp(0.5 - d, 0.0, 1.0), gl = {v['glow']} > 0.0 ? exp(-max(d, 0.0) * max(d, 0.0) / (2.0 * {v['glow']} * {v['glow']})) * 0.6 : 0.0;
    float a = max(k, gl) * col.a;
    return vec4(col.rgb * a, a) + own * (1.0 - a);
}}
""")


def reactive(g, v):
    g.uses.append("audio")
    out(g, f"""vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    float s = AUREA_AUDIO_VALID ? clamp(AUREA_AUDIO_PEAK, 0.0, 1.0) : 0.0, t = {v['target']}, m = {v['amount']};
    vec2 q = p0 - centre;
    if (t < 0.5) q /= max(1.0 + clamp(m, -1.0, 5.0) * s, 1e-3);
    else if (t < 1.5) q = rot2(q, -radians(clamp(m, -360.0, 360.0) * s));
    else if (t < 2.5) q.y -= m * s;
    vec4 c = inside(q + centre) ? sk_layer(q + centre) : vec4(0.0);
    return t > 2.5 ? c * (1.0 - clamp(m, 0.0, 1.0) * (1.0 - s)) : c;
}}
""")


TURN3 = """mat3 turn3(vec3 deg) {
    vec3 a = radians(deg), c = cos(a), s = sin(a);
    return mat3(c.z, s.z, 0.0, -s.z, c.z, 0.0, 0.0, 0.0, 1.0) * mat3(c.y, 0.0, -s.y, 0.0, 1.0, 0.0, s.y, 0.0, c.y) * mat3(1.0, 0.0, 0.0, 0.0, c.x, s.x, 0.0, -s.x, c.x);
}
float lit(vec3 n, vec3 l, float power, float shade) { return clamp(1.0 - shade + shade * (0.25 + power * max(0.0, dot(n, l))), 0.0, 1.5); }
"""


def scatter3d(g, v):
    out(g, TURN3 + f"""vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    vec2 area = aurea.layer.xy; float space = max({v['spacing']}, max(area.x, area.y) / 220.0);
    vec2 cells = max(ceil(area / space), 1.0), step0 = area / cells;
    float far = max(area.x, area.y) * mix(8.0, 1.2, clamp({v['perspective']}, 0.0, 1.0)), size = space * clamp({v['size']}, 0.0, 2.0) * 0.5;
    int depth = int(clamp({v['depth']} + 0.5, 1.0, 16.0));
    mat3 grid = turn3(vec3({v['rotX']}, {v['rotY']}, {v['rotZ']})), inv = transpose(grid);
    float la = radians({v['light']}), sc = {v['scatter']} * 2.0;
    vec3 light = normalize(vec3(cos(la), -sin(la), -clamp({v['lightHeight']}, 0.0, 4.0)));
    vec3 ro = vec3(0.0, 0.0, -far), rd = normalize(vec3(p0 - centre, far));
    vec3 go = inv * ro, gd = inv * rd;
    float best = 1e9; vec4 hit = vec4(0.0);
    // Pieces close to where the ray meets each sheet of the grid.
    int reach = int(clamp(ceil(({v['scatter']} + size * 1.8) / space), 1.0, 3.0));
    for (int z = 0; z < 16; z++) {{
        if (z >= depth) break;
        float zz = (float(z) - float(depth - 1) * 0.5) * {v['depthSpacing']};
        if (abs(gd.z) < 1e-4) continue;
        float t0 = (zz - go.z) / gd.z; if (t0 <= 0.0) continue;
        vec2 at = (go + gd * t0).xy;
        float across = {v['axis']} < 0.5 ? at.x / area.x : {v['axis']} < 1.5 ? at.y / area.y : depth > 1 ? float(z) / float(depth - 1) - 0.5 : 0.0, tw = {v['twist']} * across;
        mat3 twist = turn3(vec3({v['axis']} < 0.5 ? tw : 0.0, abs({v['axis']} - 1.0) < 0.5 ? tw : 0.0, {v['axis']} > 1.5 ? tw : 0.0)), untwist = transpose(twist);
        vec3 to = untwist * go, td = untwist * gd;
        if (abs(td.z) < 1e-4) continue;
        at = (to + td * ((zz - to.z) / td.z)).xy;
        vec2 base = floor((at + area * 0.5) / step0);
        for (int y = -reach; y <= reach; y++) for (int x = -reach; x <= reach; x++) {{
            vec2 id = base + vec2(float(x), float(y));
            if (any(lessThan(id, vec2(0.0))) || any(greaterThanEqual(id, cells))) continue;
            float h = (float(z) * cells.y + id.y) * cells.x + id.x + {v['seed']} * 7.13; h = mod(h, 9973.0) * 6.0;
            vec2 flat0 = (id + 0.5) * step0 - area * 0.5;
            vec3 c = vec3(flat0, zz) + (vec3(nh(h), nh(h + 1.0), nh(h + 2.0)) - 0.5) * sc;
            mat3 rot = turn3((vec3(nh(h + 3.0), nh(h + 4.0), nh(h + 5.0)) - 0.5) * 2.0 * {v['spin']}), un = transpose(rot);
            vec3 o = un * (to - c) / size, d = un * td / size, n = vec3(0.0);
            float t = -1.0, cover = 1.0;
            if ({v['shape']} < 0.5) {{
                vec3 k = 1.0 / d, a = (-1.0 - o) * k, b = (1.0 - o) * k, lo = min(a, b), hi = max(a, b); float tn = max(max(lo.x, lo.y), lo.z), tf = min(min(hi.x, hi.y), hi.z);
                if (tn > tf || tn < 0.0) continue; t = tn; n = -sign(d) * step(lo.yzx, lo.xyz) * step(lo.zxy, lo.xyz);
            }} else if ({v['shape']} < 1.5) {{
                float A = dot(d, d), B = dot(o, d), C = dot(o, o) - 1.0, D = B * B - A * C; if (D < 0.0) continue; t = (-B - sqrt(D)) / A; n = o + d * t;
            }} else {{
                t = -o.z / d.z; vec2 q = o.xy + d.xy * t; if (t < 0.0 || ({v['shape']} < 2.5 ? max(abs(q.x), abs(q.y)) : length(q)) > 1.0) continue; n = vec3(0.0, 0.0, -sign(d.z));
            }}
            if (t <= 0.0 || t >= best) continue;
            vec4 col = sk_layer(flat0 + centre); if (col.a < 0.01) continue;
            best = t; hit = vec4(min(col.rgb * lit(normalize(grid * (twist * (rot * n))), light, {v['intensity']}, {v['shading']}), col.a), col.a);
        }}
    }}
    return hit;
}}
""")


def fracture3d(g, v):
    seeds = f"""vec2 seedAt(float i) {{ float s = {v['seed']} * 3.17 + 1.0; return (vec2(nh(i * 2.0 + s), nh(i * 2.0 + 1.0 + s)) - 0.5) * aurea.layer.xy; }}
"""
    # Which shard every pixel of the still picture belongs to.
    cells = g.add(COMMON + seeds + f"""vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    vec2 p = p0 - centre; float a = 1e12, b = 1e12, id = 0.0, n = floor(clamp({v['pieces']}, 1.0, 128.0) + 0.5); vec2 sa = vec2(0.0), sb = vec2(1e6);
    for (float i = 0.0; i < 128.0; i += 1.0) {{
        if (i >= n) break;
        vec2 s = seedAt(i); float d = dot(p - s, p - s);
        if (d < a) {{ b = a; sb = sa; a = d; id = i; sa = s; }} else if (d < b) {{ b = d; sb = s; }}
    }}
    return vec4(id / 255.0, 0.0, 0.0, 1.0);
}}
""", g.target("cells"), 1, [])
    out(g, seeds + TURN3 + f"""vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    float t = clamp({v['progress']}, 0.0, 1.0);
    if (t <= 0.0) return sk_layer(p0);
    vec2 px = p0 - centre; float far = max(aurea.layer.x, aurea.layer.y) * 1.2, n = floor(clamp({v['pieces']}, 1.0, 128.0) + 0.5), la = radians({v['light']});
    vec3 ro = vec3(0.0, 0.0, -far), rd = normalize(vec3(px, far)), light = normalize(vec3(cos(la), -sin(la), -1.0));
    float best = 1e9, sd = {v['seed']} * 5.3 + 2.0; vec4 hit = vec4(0.0);
    for (float i = 0.0; i < 128.0; i += 1.0) {{
        if (i >= n) break;
        vec2 s = seedAt(i), away = s - {v['impact']}; float len = max(length(away), 1.0);
        float an = radians({v['direction']}); vec2 dir = normalize(mix(vec2(cos(an), sin(an)), away / len, clamp({v['spread']}, 0.0, 1.0)) + 1e-4);
        float power = {v['force']} * (0.5 + nh(i * 7.0 + sd)) * (0.4 + 0.6 * exp(-len / max(aurea.layer.x, 1.0) * 2.0));
        vec3 c = vec3(s + dir * power * t + vec2(0.0, {v['gravity']} * t * t * 4.0), -{v['depthPush']} * t * (nh(i * 7.0 + 1.0 + sd) * 2.0 - 0.4));
        mat3 rot = turn3((vec3(nh(i * 7.0 + 2.0 + sd), nh(i * 7.0 + 3.0 + sd), nh(i * 7.0 + 4.0 + sd)) - 0.5) * 2.0 * {v['spin']} * t), un = transpose(rot);
        vec3 o = un * (ro - c), d = un * rd; float half0 = {v['thickness']} * 0.5;
        for (int k = 0; k < 4; k++) {{
            // The front face, then slices of the edge.
            float zc = -sign(d.z) * half0 * (1.0 - float(k) * 0.6667), tt = (zc - o.z) / d.z;
            if (tt <= 0.0 || tt >= best) continue;
            vec2 q = o.xy + d.xy * tt + s; vec2 w = (q + centre) / aurea.region.zw;
            if (abs(q.x) > aurea.layer.x * 0.5 || abs(q.y) > aurea.layer.y * 0.5) continue;
            if (abs(texelFetch({cells}, clamp(ivec2(w * vec2(textureSize({cells}, 0))), ivec2(0), textureSize({cells}, 0) - 1), 0).r * 255.0 - i) > 0.25) continue;
            vec4 col = sk_layer(q + centre); if (col.a < 0.01) continue;
            float shade = lit(rot * vec3(0.0, 0.0, -sign(d.z)), light, {v['intensity']}, 0.6) * (k > 0 ? 0.6 : 1.0);
            best = tt; col *= 1.0 - {v['fade']} * smoothstep(0.55, 1.0, t); hit = vec4(min(col.rgb * shade, vec3(col.a)), col.a);
            if (half0 < 0.05) break;
            break;
        }}
    }}
    return hit;
}}
""", [cells])


def clouds(g, v, source):
    """The engine's own SkSL (kVolumetricClouds), at half size when Resolution asks for it."""
    _, body = convert_source(source, {})
    size = "aurea.layer.xy"
    values = {"size": ("vec2", size), "time": ("float", "aurea.time.x"), "camPos": ("vec3", f"vec3({v['camera']}, {v['cameraZ']})"),
              "camAngles": ("vec2", f"radians(vec2({v['cameraYaw']}, clamp({v['cameraTilt']}, -80.0, 80.0)))"),
              "sunDir": ("vec3", f"vec3(sin(radians({v['sunAngle']})) * cos(radians(clamp({v['sunElevation']}, 2.0, 85.0))), sin(radians(clamp({v['sunElevation']}, 2.0, 85.0))), "
                                 f"cos(radians({v['sunAngle']})) * cos(radians(clamp({v['sunElevation']}, 2.0, 85.0))))"),
              "wind": ("vec2", v["wind"])}
    for n in ("sunColor", "lightColor", "shadowColor", "skyTop", "skyHorizon"):
        values[n] = ("vec4", v[n])
    for n in ("coverage", "density", "height", "thickness", "scale", "evolution", "sky", "seed", "quality"):
        values[n] = ("float", v[n])
    decl = "\n".join(f"{t} {n};" for n, (t, _) in values.items())
    fill = "\n".join(f"    {n} = {e};" for n, (_, e) in values.items())
    t = g.add(f"{decl}\n{body.strip()}\nvec4 aurea_main(vec2 uv) {{\n{fill}\n    return sk_main(uv * aurea.region.zw + aurea.region.xy);\n}}\n", g.target("clouds"), 2, [])
    out(g, f"""vec4 aurea_main(vec2 uv) {{
    vec4 src = sk_layer(uv * aurea.region.zw), cl = textureLod({t}, uv, 0.0);
    if (src.a <= 0.0001) return vec4(0.0);
    return {v['sky']} > 0.5 ? vec4(cl.rgb * src.a, src.a) : vec4(cl.rgb * src.a + src.rgb * (1.0 - cl.a), src.a);
}}
""", [t])


def pixelsort(g, v):
    """Every pixel finds its run, then the value with its own rank in it (up to 96 samples a run)."""
    out(g, f"""float key(vec4 c) {{
    vec3 s = c.a > 0.0 ? c.rgb / c.a : vec3(0.0); float k = {v['sortBy']};
    float hi = max(s.r, max(s.g, s.b)), lo = min(s.r, min(s.g, s.b)), d = hi - lo;
    if (k < 0.5) return dot(s, vec3(0.2126, 0.7152, 0.0722));
    if (k < 1.5) return d < 1e-5 ? 0.0 : fract((hi == s.r ? (s.g - s.b) / d : hi == s.g ? (s.b - s.r) / d + 2.0 : (s.r - s.g) / d + 4.0) / 6.0);
    if (k < 2.5) return hi > 0.0 ? d / hi : 0.0;
    return k < 3.5 ? s.r : k < 4.5 ? s.g : s.b;
}}
bool masked(vec4 c, vec2 lim) {{ if (c.a <= 0.0) return false; float k = key(c); bool i = k >= lim.x && k <= lim.y; return {v['maskMode']} > 0.5 ? !i : i; }}
vec4 aurea_main(vec2 uv) {{
    vec2 p = floor(uv * aurea.region.zw) + 0.5; float a = {v['direction']} < 0.5 ? 0.0 : {v['direction']} < 1.5 ? 1.5707963 : radians({v['angle']});
    vec2 dir = vec2(cos(a), sin(a)); float line = floor(dot(p, vec2(-dir.y, dir.x)) + 0.5);
    float j = (nh(line * 1.37 + {v['seed']} * 7.7) - 0.5) * {v['jitter']};
    vec2 lim = clamp(vec2(min({v['lower']}, {v['upper']}), max({v['lower']}, {v['upper']})) + j, 0.0, 1.0);
    vec4 own = sk_layer(p); bool on = masked(own, lim);
    if ({v['showMask']} > 0.5) return vec4(vec3(on ? own.a : 0.0), own.a);
    if (!on) return own;
    float span = max({v['maxSpan']}, 2.0), stp = max(span / 96.0, 1.0), pos = dot(p, dir), slot = floor(pos / span), lo = 0.0, hi = 0.0;
    // Runs never cross the edge of a slot of maxSpan pixels, so neighbours agree on their run.
    for (int i = 1; i <= 96; i++) {{ float o = float(i) * stp; if (floor((pos - o) / span) != slot || !masked(sk_layer(p - dir * o), lim)) break; lo = o; }}
    for (int i = 1; i <= 96; i++) {{ float o = float(i) * stp; if (floor((pos + o) / span) != slot || !masked(sk_layer(p + dir * o), lim)) break; hi = o; }}
    int n = int((lo + hi) / stp + 0.5) + 1, rank = int(lo / stp + 0.5); if (n < 2) return own;
    if ({v['order']} > 0.5) rank = n - 1 - rank;
    // Bisect the key whose rank in the run is `rank`.
    float a0 = 0.0, a1 = 1.0; vec2 start = p - dir * lo;
    for (int b = 0; b < 8; b++) {{
        float m = 0.5 * (a0 + a1); int c = 0;
        for (int i = 0; i < 97; i++) {{ if (i >= n) break; if (key(sk_layer(start + dir * float(i) * stp)) <= m) c++; }}
        if (c > rank) a1 = m; else a0 = m;
    }}
    vec4 pick = own; float gap = 1e9;
    for (int i = 0; i < 97; i++) {{ if (i >= n) break; vec4 c = sk_layer(start + dir * float(i) * stp); float d = abs(key(c) - 0.5 * (a0 + a1)); if (d < gap) {{ gap = d; pick = c; }} }}
    return mix(own, pick, clamp({v['amount']}, 0.0, 1.0));
}}
""")


SHADERS = {
    "blur": ("strength shape iterations".split(), lambda g, v: blur_with(g, v, v["strength"])),
    "boxblur": ("strength scale shape iterations".split(), lambda g, v: blur_with(g, v, f"max({v['strength']}, 0.0) * {v['scale']}")),
    "gaussianblur": ("strength scale".split(), lambda g, v: blur_with(g, {"shape": "0.0", "iterations": "3.0"}, f"max({v['strength']}, 0.0) * {v['scale']}")),
    "smear": ("angle length".split(), smear),
    "glow": ("radius alpha hardness color spread".split(), glow),
    "outline": ("radius color style".split(), outline),
    "backdrop": ("mix mask spill".split(), backdrop),
    "repeat": ("count offset angle scale alpha".split(), repeat),
    "linearrepeat": (["count", "position", "style"] + RANGE, linear),
    "gridrepeat": (["count", "position", "stagger", "style"] + RANGE, grid),
    "radialrepeat": ("count radius orientation angle sweep scale style".split() + RANGE, radial),
    "scatterrepeat": ("count radius evolution scatterSeed".split() + RANGE, scattered),
    "videofeedback": ("copies zoom rotation offset center fade hueShift blend".split(), feedback),
    "scatterfield": ("position z density evolution seed scale size angle sizeVariance angleVariance amount fade alpha slack blending coloring color1 color2 color3 "
                     "lockLuminance".split(), field),
    "particles": ("kind emitter emission rate count start every beats bpm lifetime speed direction spread gravity wind swirl size color color2 tint layer depth zSpeed "
                  "zSpread perspective emitterSize position prewarm lifeVariation speedVariation drag swirlSpeed sizeVariation endSize orientation randomRotation spin "
                  "spinVariation fadeIn fadeOut twinkle colorMode colorVariation blend seed".split(), particles),
    "true-particles": (PHYS, true_particles),
    "true-spectrum": ("style count width height radius thickness gap angle sweep minimum glow gain gate minHz maxHz floorDb mirror reverse colorLow colorHigh".split(), spectrum),
    "true-audio-reactive": ("target amount".split(), reactive),
    "scatter3d": ("shape spacing size depth depthSpacing scatter seed spin rotX rotY rotZ axis twist perspective light lightHeight intensity shading".split(), scatter3d),
    "fracture3d": ("progress pieces seed impact force spread direction gravity spin depthPush thickness light intensity fade".split(), fracture3d),
    "volumetricclouds": ("coverage density height thickness scale wind evolution camera cameraZ cameraTilt cameraYaw sunAngle sunElevation sunColor lightColor shadowColor "
                         "skyTop skyHorizon sky seed quality".split(), None),
    "pixelsort": ("direction angle sortBy order lower upper maskMode maxSpan jitter amount showMask seed".split(), pixelsort),
}

def audio_scale(g, v):
    g.uses.append("audio")
    out(g, f"""vec4 aurea_main(vec2 uv) {{
    {CENTRE}
    float s = AUREA_AUDIO_VALID ? clamp(AUREA_AUDIO_PEAK * {v['sensitivity']}, 0.0, 1.0) : 0.0;
    vec2 q = (p0 - centre) / (1.0 + {v['strength']} * s) + centre;
    return inside(q) ? sk_layer(q) : vec4(0.0);
}}
""")


# Pack effects whose work is done by the app and not by their own shader.
REWRITTEN = {"legacy-256d1e2060e8": (["strength", "sensitivity"], audio_scale)}

# Same tool under another name inside AUREA; these work on time, text, paths, pins or tracking data,
# which a plugin shader cannot reach.
BUILT_IN = {
    "motionblur": "Motion Blur switch of the layer / aurea.blur.transform_motion", "shutterblur": "Motion Blur switch of the layer / aurea.blur.transform_motion_shutter",
    "puppet": "aurea.distort.puppet", "movealongpath": "aurea.move.path", "repeatalongpath": "aurea.repeat.path", "parenthelper": "aurea.transform.parenting_helper",
    "parentinghelper": "aurea.transform.parenting_helper", "facetrack": "AUREA tracker (aurea.tracking.points)", "objecttrack": "AUREA tracker (aurea.tracking.points)",
    "stabilizer": "AUREA tracker (stabilise)", "echo": "aurea.time.echo", "timequant": "aurea.time.low_fps", "timeslice": "aurea.time.slice",
    "textprogress": "aurea.text.progress", "texttransform": "aurea.text.transform", "textrandomizer": "aurea.text.randomizer", "textspacing": "aurea.text.spacing",
    "true-text-spacing": "aurea.text.spacing", "true-text-animator": "aurea.text.animator_pro", "textshake": "aurea.text.animator (wiggly selector)",
    "fontweight": "weight axis of the text panel", "textpath": "path option of the text layer", "drawingprogress": "aurea.draw.drawing_progress",
    "stroketaper": "aurea.draw.width", "strokecolor": "aurea.draw.color",
}
NOT_IN_AUREA = {
    "spritecontroller": "game controller (joystick) of the app itself, not a picture effect", "collider2d": "only does something with the Sprite Controller and Text Physics",
    "textphysics": "needs the engine's rigid body simulation of letter outlines", "textblips": "sound generator tied to the text engine",
}

MARGIN = {k: 1024 for k in "repeat linearrepeat gridrepeat radialrepeat scatterrepeat videofeedback scatterfield particles true-particles true-spectrum true-audio-reactive scatter3d fracture3d".split()}
MARGIN.update({k: 256 for k in "blur boxblur gaussianblur smear glow outline".split()})
