"""KX Bokeh: lens defocus with a real iris, from a depth map, with HDR highlights and flares.

Independent implementation (no CROSSPHERE code, presets or assets). Pipeline, all passes in linear light:

1. Prep (1/2 res): every full-res texel is expanded to HDR before it is averaged (inverse of the soft-clip tone curve
   above the highlight threshold, times a boost), so a single bright pixel keeps its energy and opens into a bright disc.
2. Circle of confusion (1/2 res): signed blur radius from a depth layer (any channel, inverted or not), source luminance,
   a tilt-shift gradient or uniform; focus by distance or by picking the depth under a point; in-focus range, near /
   far scales, linear or thin-lens response.
3. Tiles (1/8 res): max blur per 8x8 block, dilated by the largest radius, so every pixel knows how far it has to look;
   in-focus regions skip the gather.
4. Gather (1/2 res): golden-angle samples over the local radius; a sample reaches the pixel when the pixel lies inside the
   sample's own iris (shape tested at the sample, so star and custom shapes are not mirrored). Two layers: background
   (samples that cover the pixel, background never smearing over nearer pixels when edge leak removal is on) and
   foreground (nearer, blurrier samples, energy weighted 1 / area so they spread over sharp pixels with the right
   opacity). Sparse sample spacing reads a 1/4 res prefiltered copy so discs stay solid. Per-channel radii for
   longitudinal chromatic aberration, rim weighting for soap-bubble bokeh, cat's eye vignetting toward the frame edge
   and iris dust noise.
5. Post filter, near-field coverage, flare extraction and streaks (n arms, length, falloff, spectral colour).
6. Final: full-res in-focus original where the blur is small, blurred result elsewhere, forward tone curve, flares.
"""

from lib import F, I, A, C, B, E, LI, PT, vis, visall
from px_common import PX, fx, G

EFFECTS = []

COMMON = PX + r"""
// ---- KX Bokeh shared ----
float kb_hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float kb_tl() { return px_tolin(vec3(hiThresh * 0.01)).r; }
// soft-clip tone curve above T and its exact inverse (per channel)
float kb_fwd1(float y) {
    float T = kb_tl();
    if (y <= T) return y;
    float e = (y - T) / max(hiBoost, 0.01);
    return T + (1.0 - T) * (1.0 - exp(-e / (1.0 - T)));
}
float kb_inv1(float x) {
    float T = kb_tl();
    if (x <= T) return x;
    float e = -(1.0 - T) * log(1.0 - (min(x, 0.9995) - T) / (1.0 - T));
    return T + e * max(hiBoost, 0.01);
}
// hue preserving: the curve acts on the largest channel and scales the others with it
vec3 kb_fwd(vec3 y) { float m = max(y.r, max(y.g, y.b)); return m > 1e-5 ? y * (kb_fwd1(m) / m) : y; }
vec3 kb_inv(vec3 x) { float m = max(x.r, max(x.g, x.b)); return m > 1e-5 ? x * (kb_inv1(m) / m) : x; }
vec4 kb_expand(vec4 c) {
    if (hdrOn < 0.5 || c.a <= 1e-4) return c;
    vec3 u = c.rgb / c.a;
    vec3 h = kb_inv(u);
    float l = px_l(h), l0 = px_l(u);
    if (hiSat != 100.0 && l > l0) h = mix(vec3(l), h, hiSat * 0.01);
    return vec4(mix(u, h, hiGain * 0.01) * c.a, c.a);
}
// depth (0 near .. 1 far) at a pass uv
float kb_depth(vec2 uv) {
    int ds = int(depthSrc + 0.5);
    float z = 0.5;
    if (ds == 1 && depthLayer_connected) {
        vec4 m = texture(depthLayer, aurea_layer_uv(uv));
        int ch = int(depthChannel + 0.5);
        z = ch == 0 ? px_l(px_tosrgb(m.rgb)) : (ch == 4 ? m.a : px_tosrgb(m.rgb)[ch - 1]);
    } else if (ds == 2) {
        vec4 s = texture(aurea_source, uv);
        z = px_l(px_tosrgb(s.a > 0.0 ? s.rgb / s.a : vec3(0.0)));
    } else if (ds == 3) {
        vec2 p = px_px(uv) - px_pt(tiltCenter);
        float d = dot(p, vec2(-sin(tiltAngle), cos(tiltAngle)));
        z = 0.5 + d / max(aurea.layer.y, 1.0);
    }
    if (invertDepth > 0.5) z = 1.0 - z;
    return z;
}
float kb_focusz() {
    if (int(focusMode + 0.5) == 1) {
        float z = 0.0;
        for (int j = -1; j <= 1; ++j) for (int i = -1; i <= 1; ++i)
            z += kb_depth(focusPoint + vec2(float(i), float(j)) * 2.0 / max(aurea.resolution.xy, vec2(1.0)));
        return z / 9.0;
    }
    return focusDist * 0.01;
}
// signed circle of confusion in layer px (negative = in front of the focus)
float kb_coc(vec2 uv) {
    int ds = int(depthSrc + 0.5);
    if (ds == 0) return blurAmount;
    float z = kb_depth(uv), zf = kb_focusz();
    float d;
    if (int(response + 0.5) == 1) {   // thin lens: depth maps to distance between near and far planes
        float dn = max(nearDist, 1.0), df = max(farDist, dn + 1.0);
        float D = mix(dn, df, z), Df = mix(dn, df, zf);
        d = (D - Df) / D * df / max(df - dn, 1.0) * 2.0;
    } else d = z - zf;
    float r = max(abs(d) - focusRange * 0.005, 0.0) / max(1.0 - focusRange * 0.005, 0.05) * 2.0;
    r = blurAmount * min(r, 1.0) * (d < 0.0 ? nearScale : farScale) * 0.01;
    return d < 0.0 ? -r : r;
}
float kb_rmax() { return blurAmount * max(max(nearScale, farScale) * 0.01, int(depthSrc + 0.5) == 0 ? 1.0 : 0.0) + 1.0; }
// iris: distance ratio of a kernel-space point (1 = on the edge)
float kb_iris(vec2 rel) {
    rel = px_rot(rel, -irisRot);
    rel.x *= exp(-irisAspect * 0.01);
    rel.y *= exp(irisAspect * 0.01);
    float r = length(rel);
    if (int(shapeMode + 0.5) == 1) return r;   // custom shapes are handled by kb_kernel
    float n = clamp(floor(irisBlades + 0.5), 3.0, 32.0);
    float s = 6.2831853 / n;
    float a = atan(rel.y, rel.x) + 1.5707963;
    float x = mod(a, s) - 0.5 * s;
    float poly = cos(0.5 * s) / cos(x);
    float rd = irisRound * 0.01;
    float t = abs(x) / (0.5 * s);
    float edge = rd >= 0.0 ? mix(poly, 1.0, rd) : poly * (1.0 + rd * 0.9 * pow(1.0 - t, 1.0 + starSharp * 0.03));
    return r / max(edge, 1e-3);
}
float kb_custom(vec2 rel) {
    vec2 q = px_rot(rel, -irisRot) * vec2(exp(-irisAspect * 0.01), exp(irisAspect * 0.01));
    vec2 luv = 0.5 + q * 0.5 * vec2(aurea.layer.y / aurea.layer.x, 1.0) * (100.0 / max(shapeZoom, 1.0));
    if (any(lessThan(luv, vec2(0.0))) || any(greaterThan(luv, vec2(1.0)))) return 0.0;
    vec4 m = texture(shapeLayer, luv);
    float v = int(shapeChannel + 0.5) == 0 ? px_l(px_tosrgb(m.rgb)) : m.a;
    return shapeInvert > 0.5 ? 1.0 - v : v;
}
// kernel weight of a sample whose iris radius is cs, seen at offset rel*cs from its centre
float kb_kernel(vec2 rel, float cs, vec2 spos) {
    float w;
    if (int(shapeMode + 0.5) == 1 && shapeLayer_connected) w = kb_custom(rel);
    else {
        float d = kb_iris(rel);
        w = clamp((1.0 - d) * cs + 0.5, 0.0, 1.0);
        if (w <= 0.0) return 0.0;
        if (bubble != 0.0) w *= max(mix(1.0, 0.25 + 1.6 * pow(min(d, 1.0), 4.0), bubble * 0.01), 0.0);
    }
    if (catEye > 0.0) {   // mechanical vignetting: a second aperture shifted toward the frame centre
        vec2 fc = (aurea_layer_uv(spos) - 0.5) * 2.0 * vec2(aurea.layer.x / aurea.layer.y, 1.0);
        vec2 sh = fc * catEye * 0.01 * 0.9;
        float d2 = length(rel + sh);
        w *= clamp((1.0 - d2) * cs + 0.5, 0.0, 1.0);
    }
    if (irisNoise > 0.0) w *= 1.0 - irisNoise * 0.01 * smoothstep(0.35, 0.75, q_noise(vec3(rel * 5.0 + 11.0, irisSeed)));
    return w;
}
vec2 kb_off(vec2 lu, vec2 o) { return aurea_uv_from_layer(lu + o / aurea.layer.xy); }
"""

PREP = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 t = 0.5 / max(aurea.resolution.xy, vec2(1.0));   // a quarter of this pass's texel = half a full texel
    vec4 c = vec4(0.0);
    c += kb_expand(texture(aurea_source, uv + vec2(-t.x, -t.y)));
    c += kb_expand(texture(aurea_source, uv + vec2(t.x, -t.y)));
    c += kb_expand(texture(aurea_source, uv + vec2(-t.x, t.y)));
    c += kb_expand(texture(aurea_source, uv + vec2(t.x, t.y)));
    return c * 0.25;
}
"""

COCP = COMMON + r"""
vec4 aurea_main(vec2 uv) { return vec4(kb_coc(uv), kb_depth(uv), 0.0, 1.0); }
"""

TILE = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 tx = 1.0 / max(aurea.resolution.xy, vec2(1.0));   // this pass's texel
    float m = 0.0;
    for (int j = 0; j < 4; ++j) for (int i = 0; i < 4; ++i)
        m = max(m, abs(texture(kbc, uv + (vec2(float(i), float(j)) - 1.5) * tx * 0.25).r));
    return vec4(m, 0.0, 0.0, 1.0);
}
"""

DILATE = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 tx = 1.0 / max(aurea.resolution.xy, vec2(1.0));
    float lpt = 1.0 / max(aurea.resolution.x, 1.0) * aurea.layer.x;     // layer px per tile (approx)
    int n = int(clamp(ceil(kb_rmax() / max(lpt, 1e-3)), 1.0, 7.0));
    float m = 0.0;
    for (int j = -7; j <= 7; ++j) for (int i = -7; i <= 7; ++i) {
        if (abs(i) > n || abs(j) > n) continue;
        float v = texture(kbt, uv + vec2(float(i), float(j)) * tx).r;
        float d = max(length(vec2(float(i), float(j))) - 1.5, 0.0) * lpt;
        if (v >= d) m = max(m, v);
    }
    return vec4(m, 0.0, 0.0, 1.0);
}
"""

QUARTER = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 t = 0.25 / max(aurea.resolution.xy, vec2(1.0));
    return 0.25 * (texture(kbp, uv + vec2(-t.x, -t.y)) + texture(kbp, uv + vec2(t.x, -t.y)) +
                   texture(kbp, uv + vec2(-t.x, t.y)) + texture(kbp, uv + vec2(t.x, t.y)));
}
"""

GATHER = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 cc = texture(kbc, uv);
    float c0 = cc.r, a0 = abs(c0), z0 = cc.g;
    float R = texture(kbu, uv).r;
    vec4 col0 = texture(kbp, uv);
    if (R < 0.6) return col0;
    int q = int(quality + 0.5);
    float Nq = q == 0 ? 80.0 : (q == 1 ? 160.0 : (q == 2 ? 280.0 : 440.0));
    float Rg = max(kb_rmax(), 1.0);
    float N = clamp(Nq * (R * R) / (Rg * Rg) * 1.6, 24.0, Nq);
    float lpx = 1.0 / max(aurea.layer.z, 1e-3);                 // layer px per full-res texel
    float spacing = R * sqrt(3.14159265 / N);
    bool useQ = spacing > 3.0 * lpx;
    vec2 lu = aurea_layer_uv(uv);
    float rot = kb_hash(gl_FragCoord.xy + fract(aurea.time.y) * 31.0) * 6.2831853;
    float ca = chromAb * 0.01;
    float edgeT = edgeThresh * 0.01;
    bool leak = removeLeak > 0.5;
    float areaPer = 3.14159265 * R * R / N;
    vec4 bg = col0; vec3 bw = vec3(1.0);
    vec4 fg = vec4(0.0); float fw = 0.0;
    for (int i = 0; i < 440; ++i) {
        if (float(i) >= N) break;
        float fi = float(i) + 0.5;
        float r = sqrt(fi / N) * R;
        float a = fi * 2.39996323 + rot;
        vec2 o = vec2(cos(a), sin(a)) * r;
        vec2 su = kb_off(lu, o);
        vec4 sc = texture(kbc, su);
        float cs = abs(sc.r), zs = sc.g;
        bool behind = zs > z0 + edgeT;
        bool front = zs < z0 - edgeT && cs > a0 + 0.5;
        float ce = (leak && behind) ? min(cs, a0) : cs;
        if (ce < r * (1.0 - ca) - 1.0) continue;
        vec4 col = useQ ? texture(kbs, su) : texture(kbp, su);
        vec2 rel = -o;
        vec3 k;
        if (ca != 0.0) k = vec3(kb_kernel(rel / max(ce * (1.0 - ca), 0.5), ce * (1.0 - ca), su),
                                kb_kernel(rel / max(ce, 0.5), ce, su),
                                kb_kernel(rel / max(ce * (1.0 + ca), 0.5), ce * (1.0 + ca), su));
        else k = vec3(kb_kernel(rel / max(ce, 0.5), ce, su));
        if (k.r + k.g + k.b <= 0.0) continue;
        if (front && leak) {
            float wA = k.g * areaPer / (3.14159265 * max(cs * cs, 0.25));
            fg += vec4(col.rgb * k / max(k.g, 1e-4), col.a) * wA; fw += wA;
        } else {
            bg.rgb += col.rgb * k; bg.a += col.a * k.g; bw += k;
        }
    }
    vec4 b = vec4(bg.rgb / bw, bg.a / bw.g);
    if (fw > 0.0) {
        float al = clamp(fw, 0.0, 1.0);
        b = mix(b, fg / fw, al);
    }
    return b;
}
"""

POST = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = texture(kbg, uv);
    float r = abs(texture(kbc, uv).r);
    float R = texture(kbu, uv).r;
    if (R < 1.5 || postFilter < 0.5) return c;
    vec2 tx = 1.0 / max(aurea.resolution.xy, vec2(1.0));
    vec4 s = c * 4.0; float w = 4.0;
    for (int j = -1; j <= 1; ++j) for (int i = -1; i <= 1; ++i) {
        if (i == 0 && j == 0) continue;
        vec2 su = uv + vec2(float(i), float(j)) * tx;
        float rs = abs(texture(kbc, su).r);
        float k = (abs(i) + abs(j) == 1 ? 2.0 : 1.0) * clamp(min(rs, r) - 1.0, 0.0, 1.0);
        s += texture(kbg, su) * k; w += k;
    }
    return s / w;
}
"""

NEAR = COMMON + r"""
// how much nearer, blurrier pixels spread over this one (used to let the foreground blur cover sharp pixels)
vec4 aurea_main(vec2 uv) {
    float R = texture(kbu, uv).r;
    if (R < 1.0 || removeLeak < 0.5) return vec4(0.0);
    vec4 cc = texture(kbc, uv);
    float z0 = cc.g, a0 = abs(cc.r);
    vec2 lu = aurea_layer_uv(uv);
    float cov = 0.0;
    float rot = kb_hash(gl_FragCoord.xy) * 6.2831853;
    for (int i = 0; i < 48; ++i) {
        float fi = float(i) + 0.5;
        float r = sqrt(fi / 48.0) * R;
        float a = fi * 2.39996323 + rot;
        vec2 o = vec2(cos(a), sin(a)) * r;
        vec4 sc = texture(kbc, kb_off(lu, o));
        float cs = abs(sc.r);
        if (sc.g < z0 - edgeThresh * 0.01 && cs > a0 + 0.5) cov = max(cov, clamp((cs - r) / max(cs * 0.25, 1.0), 0.0, 1.0));
    }
    return vec4(cov, 0.0, 0.0, 1.0);
}
"""

FLAREX = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    if (flareOn < 0.5) return vec4(0.0);
    vec4 c = texture(kbf, uv);
    vec3 u = c.a > 1e-4 ? c.rgb / c.a : vec3(0.0);
    float l = px_l(px_tosrgb(min(kb_fwd(u), vec3(1.0))));
    float t = flareThresh * 0.01;
    float k = smoothstep(t, min(t + 0.08, 1.0), l);
    return vec4(u * k * c.a, 1.0);
}
"""

STREAK = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    if (flareOn < 0.5) return vec4(0.0);
    int n = int(clamp(flareArms, 2.0, 16.0) + 0.5);
    vec2 lu = aurea_layer_uv(uv);
    vec3 acc = vec3(0.0);
    float L = flareLen;
    for (int ar = 0; ar < 16; ++ar) {
        if (ar >= n) break;
        float an = flareRot + 6.2831853 * float(ar) / float(n);
        vec2 d = vec2(cos(an), sin(an));
        vec3 s = vec3(0.0); float ws = 0.0;
        for (int j = 1; j <= 24; ++j) {
            float t = float(j) / 24.0;
            float w = pow(1.0 - t, 1.0 + flareFall * 0.05);
            vec3 c = texture(kbx, kb_off(lu, -d * t * L)).rgb;
            if (flareSpectral > 0.0) c *= mix(vec3(1.0), px_hue(t * 0.8) * 1.6, flareSpectral * 0.01);
            s += c * w; ws += w;
        }
        acc += s / max(ws, 1e-3);
    }
    return vec4(acc * 2.0 / float(n), 1.0);
}
"""

FINAL = COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 o = texture(aurea_source, uv);
    int om = int(outMode + 0.5);
    float c = kb_coc(uv);
    if (om == 2) return vec4(vec3(kb_depth(uv)), 1.0);
    if (om == 3) {
        float r = clamp(abs(c) / max(kb_rmax(), 1.0), 0.0, 1.0);
        return vec4(c < 0.0 ? vec3(0.2, 0.5, 1.0) * r : vec3(1.0, 0.45, 0.15) * r, 1.0);
    }
    if (om == 4) {   // the iris, drawn large
        vec2 p = (aurea_layer_uv(uv) - 0.5) * aurea.layer.xy / (aurea.layer.y * 0.4);
        float R = 120.0;
        float k = kb_kernel(p, R, uv);
        return vec4(vec3(k), 1.0);
    }
    vec4 b = texture(kbf, uv);
    float nc = texture(kbn, uv).r;
    float t = max(smoothstep(0.5, 2.0, abs(c)), smoothstep(0.0, 0.6, nc));
    if (om == 1) t = 1.0;
    if (hdrOn > 0.5 && b.a > 1e-4) {
        vec3 u = b.rgb / b.a;
        vec3 h = mix(u, kb_fwd(u), hiGain * 0.01 > 0.0 ? 1.0 : 0.0);
        b.rgb = h * b.a;
    }
    b.rgb *= exp2(bokehExposure);
    vec4 r = mix(o, b, t);
    if (flareOn > 0.5) {
        vec3 f = texture(kby, uv).rgb * flareInt * 0.01 * flareColor.rgb;
        if (om == 5) return vec4(f, 1.0);
        r.rgb += f;
        r.a = max(r.a, clamp(px_l(f), 0.0, 1.0));
    } else if (om == 5) return vec4(0.0, 0.0, 0.0, 1.0);
    return mix(o, r, mixAmt * 0.01);
}
"""


def bokeh():
    g = G()
    g.add(PREP, "kbp", 0.5)
    g.add(COCP, "kbc", 0.5)
    g.add(TILE, "kbt", 0.125, ["kbc"])
    g.add(DILATE, "kbu", 0.125, ["kbt"])
    g.add(QUARTER, "kbs", 0.25, ["kbp"])
    g.add(GATHER, "kbg", 0.5, ["kbp", "kbc", "kbu", "kbs"])
    g.add(POST, "kbf", 0.5, ["kbg", "kbc", "kbu"])
    g.add(NEAR, "kbn", 0.25, ["kbc", "kbu"])
    g.add(FLAREX, "kbx", 0.25, ["kbf"])
    g.add(STREAK, "kby", 0.25, ["kbx"])
    passes = g.final(FINAL, ["kbf", "kbn", "kby"])
    p = [F("blurAmount", "Blur Radius (px)", 30, 0, 300),
         E("quality", "Quality", ["Draft", "Normal", "High", "Best"], 1),
         # iris
         E("shapeMode", "Iris Shape", ["Parametric", "Custom Layer"], 0),
         F("irisBlades", "Vertices (blades)", 6, 3, 32), F("irisRound", "Roundness (%)", 0, -100, 100),
         F("starSharp", "Star Sharpness", 20, 0, 100), A("irisRot", "Iris Rotation", 0),
         F("irisAspect", "Iris Aspect (anamorphic)", 0, -150, 150),
         vis(LI("shapeLayer", "Custom Shape Layer"), "shapeMode", 1),
         vis(E("shapeChannel", "Shape Channel", ["Luminance", "Alpha"], 0), "shapeMode", 1),
         vis(B("shapeInvert", "Invert Shape", False), "shapeMode", 1),
         vis(F("shapeZoom", "Shape Size In Layer (%)", 100, 5, 400), "shapeMode", 1),
         F("bubble", "Edge Brightness / Soap Bubble (%)", 0, -100, 100),
         F("catEye", "Cat's Eye Vignetting (%)", 0, 0, 100), F("chromAb", "Chromatic Aberration (%)", 0, -40, 40),
         F("irisNoise", "Iris Dust (%)", 0, 0, 100), F("irisSeed", "Dust Seed", 1, 0, 1000),
         # depth
         E("depthSrc", "Depth Source", ["None (uniform blur)", "Depth Layer", "Source Luminance", "Tilt-Shift Gradient"], 1),
         vis(LI("depthLayer", "Depth Layer"), "depthSrc", 1),
         vis(E("depthChannel", "Depth Channel", ["Luminance", "Red", "Green", "Blue", "Alpha"], 0), "depthSrc", 1),
         B("invertDepth", "Invert Depth (white = near)", False),
         vis(PT("tiltCenter", "Tilt-Shift Centre", (0.5, 0.55)), "depthSrc", 3),
         vis(A("tiltAngle", "Tilt-Shift Angle", 0), "depthSrc", 3),
         E("focusMode", "Focus", ["Focus Distance", "Focus Point (pick depth)"], 0),
         vis(F("focusDist", "Focus Distance (%)", 0, 0, 100), "focusMode", 0),
         vis(PT("focusPoint", "Focus Point", (0.5, 0.5)), "focusMode", 1),
         F("focusRange", "In-Focus Range (%)", 4, 0, 100),
         F("nearScale", "Near Blur (%)", 100, 0, 300), F("farScale", "Far Blur (%)", 100, 0, 300),
         E("response", "Depth Response", ["Linear", "Thin Lens (physical)"], 0),
         vis(F("nearDist", "Near Plane Distance", 100, 1, 100000), "response", 1),
         vis(F("farDist", "Far Plane Distance", 2000, 2, 100000), "response", 1),
         B("removeLeak", "Remove Edge Leak", True), F("edgeThresh", "Detect Edge Threshold (%)", 3, 0, 100),
         # highlights
         B("hdrOn", "HDR Highlights", True), F("hiThresh", "Highlight Threshold (%)", 80, 0, 99),
         F("hiGain", "Highlight Expansion (%)", 100, 0, 200), F("hiBoost", "Highlight Boost (x)", 3, 1, 50),
         F("hiSat", "Highlight Saturation (%)", 100, 0, 200), F("bokehExposure", "Bokeh Exposure (stops)", 0, -6, 6),
         B("postFilter", "Smooth Sampling Noise", True),
         # flares
         B("flareOn", "Flares", False)]
    p += visall([F("flareThresh", "Flare Threshold (%)", 92, 0, 100), F("flareInt", "Flare Intensity (%)", 100, 0, 1000),
                 I("flareArms", "Flare Rays", 6, 2, 16), F("flareLen", "Flare Length (px)", 160, 1, 2000),
                 A("flareRot", "Flare Rotation", 15), F("flareFall", "Flare Falloff", 40, 0, 100),
                 C("flareColor", "Flare Colour", "#FFFFFF"), F("flareSpectral", "Flare Spectral (%)", 0, 0, 100)],
                "flareOn", True)
    p += [E("outMode", "Output", ["Final", "Blurred Only", "Depth Map", "Blur Map (blue near, orange far)",
                                  "Iris Preview", "Flares Only"], 0),
          F("mixAmt", "Mix (%)", 100, 0, 100)]
    presets = [
        {"name": "Hexagon Lens", "set": {"depthSrc": 0, "blurAmount": 24}},
        {"name": "Round Lens", "set": {"depthSrc": 0, "irisRound": 100, "blurAmount": 24}},
        {"name": "Nine Blade Rounded", "set": {"depthSrc": 0, "irisBlades": 9, "irisRound": 60, "blurAmount": 28}},
        {"name": "Star Bokeh", "set": {"depthSrc": 0, "irisBlades": 5, "irisRound": -70, "blurAmount": 30, "hiBoost": 6}},
        {"name": "Anamorphic Oval", "set": {"depthSrc": 0, "irisRound": 100, "irisAspect": -60, "blurAmount": 30}},
        {"name": "Soap Bubble Vintage", "set": {"depthSrc": 0, "irisRound": 100, "bubble": 80, "catEye": 45,
                                                "blurAmount": 28}},
        {"name": "Swirly Cat's Eye", "set": {"depthSrc": 0, "irisRound": 100, "catEye": 85, "blurAmount": 34}},
        {"name": "Chromatic Fringe", "set": {"depthSrc": 0, "irisRound": 80, "chromAb": 18, "blurAmount": 26}},
        {"name": "Tilt-Shift Miniature", "set": {"depthSrc": 3, "focusDist": 50, "focusRange": 6, "blurAmount": 22,
                                                 "irisRound": 100}},
        {"name": "Luminance Depth", "set": {"depthSrc": 2, "focusDist": 30, "blurAmount": 26}},
        {"name": "Dusty Old Lens", "set": {"depthSrc": 0, "irisRound": 100, "irisNoise": 60, "bubble": 30,
                                           "blurAmount": 30, "hiBoost": 8}},
        {"name": "Hot Highlights + Flares", "set": {"depthSrc": 0, "blurAmount": 26, "hiBoost": 10, "flareOn": True,
                                                    "flareThresh": 97, "flareInt": 70}},
        {"name": "Spectral Starburst", "set": {"depthSrc": 0, "blurAmount": 12, "flareOn": True, "flareArms": 8,
                                               "flareSpectral": 70, "flareThresh": 96, "flareLen": 260,
                                               "flareInt": 80}},
        {"name": "Iris Preview", "set": {"outMode": 4, "irisBlades": 7, "irisRound": 25}},
    ]
    return fx("bokeh", "KX Bokeh", "Bokeh", "Blur & Sharpen",
              "Lens defocus with a real iris: vertices, roundness down to stars, rotation and anamorphic aspect or a"
              " custom shape layer, soap-bubble edges, cat's eye vignetting, chromatic aberration and iris dust; blur"
              " from a depth layer (any channel), luminance or a tilt-shift gradient with focus distance or a picked"
              " focus point, in-focus range, near / far amounts and a thin-lens response; tile accelerated two-layer"
              " gather with edge leak removal and a detect threshold; HDR highlight expansion and tone mapping; flares"
              " with threshold, rays, length, falloff and spectral colour; depth, blur map and iris views.",
              p, passes, presets=presets, margin=160)


EFFECTS += [bokeh()]
