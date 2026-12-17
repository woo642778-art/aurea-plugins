"""KX PixelBlend Accelerator: GPU pixel kernels (a library and a programmable kernel machine) with blend modes.

Independent implementation (no CROSSPHERE or Adobe code, kernels or assets). The original runs Pixel Bender (.pbk)
kernels on the GPU. AUREA compiles plugin shaders at install time and cannot load kernel source at run time, so this
counterpart carries:

- a library of thirty classic per-pixel kernels written from scratch (geometric: twirl, pinch / bulge, spherize,
  ripple, wave, kaleidoscope, polar, pixelate, mirror / tile, displacement, CRT; colour: halftones, duotone, levels,
  hue / saturation, posterize with ordered dither, false colour, chroma key; neighbourhood: edges, emboss, sharpen,
  zoom / spin / directional blur, chromatic aberration, bloom, oil paint, dissolve to a second layer, vignette), and
- a kernel machine: twelve instruction slots (opcode, destination, two sources, a constant and a write mask) over eight
  vec4 registers preloaded with the kernel output, the original pixel, a second layer, coordinates and time, with
  arithmetic, trigonometry, interpolation, colour, swizzle, rotation, polar and sampling opcodes, so new per-pixel
  filters can be built in the panel and saved as presets, the way .pbk kernels were written,
- and a final blend of the result over the original (eleven blend modes and a mix).
"""

from lib import F, I, A, C, B, E, LI, PT, vis, visall
from px_common import PX, fx, G

EFFECTS = []

KERNELS = ["Pass Through (machine only)", "Twirl", "Pinch / Bulge", "Spherize (fisheye)", "Ripple", "Wave Warp",
           "Kaleidoscope", "Polar Coordinates", "Pixelate", "Colour Halftone", "Line Screen", "Duotone / Sepia",
           "Levels", "Hue / Saturation", "Posterize + Dither", "Edge Detect", "Emboss", "Sharpen", "Zoom Blur",
           "Spin Blur", "Directional Blur", "Chromatic Aberration", "Chroma Key", "Displace By Layer 2",
           "Dissolve To Layer 2", "Bloom", "Vignette", "CRT Monitor", "Mirror / Tile", "False Colour", "Oil Paint"]

OPS = ["Off", "Move A", "A + B", "A - B", "A x B", "A / B", "Min", "Max", "Mix A to B by C", "Power A^B", "Abs A",
       "Fract A", "Floor A", "Sin A", "Cos A", "Step (A >= B)", "Smoothstep A from B.x to B.y", "Dot3 A.B",
       "Length A.xy", "Luminance A", "Clamp A 0..1", "A x C + B", "Sample Kernel Output At A.xy",
       "Sample Original At A.xy", "Sample Layer 2 At A.xy", "Rotate A.xy Around B.xy By C deg",
       "Polar A.xy About B.xy", "Swizzle A (C: 0 xxxx 1 yyyy 2 zzzz 3 wwww 4 zyxw 5 yzxw)", "Hue Rotate A By C deg",
       "Noise At A.xy x C", "Invert A (1 - A)", "Sqrt A"]
REGS = ["r0 (kernel output)", "r1 (original)", "r2 (layer 2)", "r3 (x px, y px, u, v)", "r4 (time, frame, w, h)",
        "r5", "r6", "r7"]
SRCS = REGS + ["Constant C", "Colour 1", "Colour 2", "Centre (px)", "Values (v1, v2, v3, v4)"]
MASKS = ["RGBA", "RGB", "A", "R / X", "G / Y", "B / Z"]

LIB = PX + r"""
// ---- KX kernels ----
vec4 kk_s(vec2 p) { return texture(aurea_source, px_uv(p)); }               // premultiplied, layer px
vec4 kk_l2(vec2 p) { return layer2_connected ? texture(layer2, p / aurea.layer.xy) : vec4(0.0); }
vec3 kk_un(vec4 c) { return c.a > 1e-5 ? c.rgb / c.a : vec3(0.0); }
vec4 kk_pm(vec3 c, float a) { return vec4(c * a, a); }
float kk_hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float kk_vnoise(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(kk_hash(i), kk_hash(i + vec2(1.0, 0.0)), f.x), mix(kk_hash(i + vec2(0.0, 1.0)), kk_hash(i + 1.0), f.x), f.y);
}
vec3 kk_hsv2rgb(vec3 c) { vec3 p = abs(fract(c.xxx + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0); return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y); }
vec3 kk_rgb2hsv(vec3 c) {
    vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
    vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
    vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
    float d = q.x - min(q.w, q.y);
    return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + 1e-10)), d / (q.x + 1e-10), q.x);
}
vec3 kk_huerot(vec3 c, float a) { float co = cos(a), si = sin(a); vec3 k = vec3(0.57735); return c * co + cross(k, c) * si + k * dot(k, c) * (1.0 - co); }
float kk_aa(float d, float w) { return clamp(0.5 - d / max(w, 1e-4), 0.0, 1.0); }   // coverage of d < 0 with a w px edge
vec4 kk_run(vec2 p) {
    int k = int(kernel + 0.5);
    vec2 c = px_pt(center);
    float R = max(radius, 1.0);
    float pxs = 1.0 / max(aurea.layer.z, 1e-3);    // layer px per output pixel
    float t = aurea.time.x;
    vec2 d = p - c; float r = length(d);
    if (k == 1) {    // twirl
        float f = 1.0 - clamp(r / R, 0.0, 1.0); f = f * f * (3.0 - 2.0 * f);
        return kk_s(c + px_rot(d, twAngle * f));
    }
    if (k == 2) {    // pinch (+) / bulge (-)
        if (r >= R) return kk_s(p);
        float x = r / R, a = pbAmount * 0.01;
        // pinch samples farther out (content contracts), bulge samples nearer the centre (content swells); g(1) = 1
        float g = a >= 0.0 ? pow(x, 1.0 / (1.0 + a * 2.0)) : pow(x, 1.0 - a * 2.0);
        float s = g / max(x, 1e-4);
        return kk_s(c + d * s);
    }
    if (k == 3) {    // spherize: map the disc through a sphere
        if (r >= R) return fsOutside > 0.5 ? vec4(0.0) : kk_s(p);
        float x = r / R, a = fsAmount * 0.01;
        float z = sqrt(max(1.0 - x * x, 0.0));
        float th = atan(x, z);
        float s = mix(1.0, th / 1.5707963 / max(x, 1e-4), a);
        return kk_s(c + d * s);
    }
    if (k == 4) {    // ripple
        float ph = 6.2831853 * (r / max(rpLen, 1.0) - rpSpeed * t);
        float dec = exp(-r / max(R * (1.0 - rpDecay * 0.009), 1.0) * rpDecay * 0.02);
        return kk_s(p + (r > 1e-3 ? d / r : vec2(0.0)) * sin(ph) * rpAmp * dec);
    }
    if (k == 5) {    // wave warp
        float ph = 6.2831853 * wvSpeed * t;
        vec2 o = vec2(sin(6.2831853 * p.y / max(wvLen, 1.0) + ph) * wvAmpX, sin(6.2831853 * p.x / max(wvLen, 1.0) + ph * 1.13) * wvAmpY);
        return kk_s(p + o);
    }
    if (k == 6) {    // kaleidoscope
        float n = max(floor(kaSeg + 0.5), 1.0), s = 6.2831853 / n;
        float a = atan(d.y, d.x) - kaAngle;
        float m = mod(a, s);
        if (kaMirror > 0.5 && mod(floor(a / s), 2.0) > 0.5) m = s - m;
        float ra = r * kaZoom * 0.01;
        return kk_s(c + vec2(cos(m + kaAngle), sin(m + kaAngle)) * ra);
    }
    if (k == 7) {    // polar coordinates
        vec2 L = aurea.layer.xy;
        if (int(poMode + 0.5) == 0) {   // rectangular -> polar: output x = angle, y = radius
            float a = atan(d.y, d.x);
            return kk_s(vec2(fract(a / 6.2831853 + 0.5) * L.x, clamp(r / (0.5 * length(L)), 0.0, 1.0) * L.y));
        }
        vec2 q = p / L;
        float a = (q.x - 0.5) * 6.2831853, rr = q.y * 0.5 * min(L.x, L.y);
        return kk_s(c + vec2(cos(a), sin(a)) * rr);
    }
    if (k == 8) {    // pixelate
        float s = max(pxSize, 1.0);
        int sh = int(pxShape + 0.5);
        vec2 q = p - c;
        vec2 cell, loc;
        if (sh == 1) {   // hexagons
            vec2 h = vec2(s * 1.7320508, s * 1.5);
            vec2 a = mod(q, vec2(h.x, h.y * 2.0)) - vec2(h.x, h.y * 2.0) * 0.5;
            vec2 b = mod(q - vec2(h.x * 0.5, h.y), vec2(h.x, h.y * 2.0)) - vec2(h.x, h.y * 2.0) * 0.5;
            loc = dot(a, a) < dot(b, b) ? a : b;
            cell = q - loc;
        } else { cell = (floor(q / s) + 0.5) * s; loc = q - cell; }
        vec4 col = kk_s(c + cell);
        float g = pxGap * 0.01 * s * 0.5;
        float dist = sh == 2 ? length(loc) - (0.5 * s - g) : (sh == 3 ? abs(loc.x) + abs(loc.y) - (0.5 * s - g)
                   : (sh == 1 ? max(abs(loc.x) * 0.8660254 + abs(loc.y) * 0.5, abs(loc.y)) - (0.75 * s - g)
                   : max(abs(loc.x), abs(loc.y)) - (0.5 * s - g)));
        return sh == 0 && g <= 0.0 ? col : col * kk_aa(dist, pxs);
    }
    if (k == 9) {    // colour halftone
        vec4 src = kk_s(p);
        vec3 u = kk_un(src);
        int m = int(htMode + 0.5);
        float s = max(htSize, 2.0);
        vec3 outc = vec3(0.0);
        if (m == 2) {   // mono
            vec2 q = px_rot(p - c, -htAngle); vec2 cc = (floor(q / s) + 0.5) * s;
            float v = 1.0 - px_l(kk_un(kk_s(c + px_rot(cc, htAngle))));
            float dot_ = kk_aa(length(q - cc) - sqrt(v) * s * 0.7071, pxs);
            return kk_pm(vec3(1.0 - dot_), src.a);
        }
        vec3 cmy = vec3(1.0) - px_tosrgb(u);
        float kk = m == 0 ? min(cmy.r, min(cmy.g, cmy.b)) : 0.0;
        if (m == 0) cmy = (cmy - kk) / max(1.0 - kk, 1e-3);
        vec4 ang = vec4(15.0, 75.0, 0.0, 45.0) * 0.0174533 + htAngle;
        vec3 ink = vec3(1.0);
        for (int ch = 0; ch < 4; ++ch) {
            if (ch == 3 && m != 0) break;
            vec2 q = px_rot(p - c, -ang[ch]); vec2 cc = (floor(q / s) + 0.5) * s;
            vec3 su = vec3(1.0) - px_tosrgb(kk_un(kk_s(c + px_rot(cc, ang[ch]))));
            float ks = min(su.r, min(su.g, su.b));
            float v = ch == 3 ? ks : (m == 0 ? (su[ch] - ks) / max(1.0 - ks, 1e-3) : su[ch]);
            float cov = kk_aa(length(q - cc) - sqrt(clamp(v, 0.0, 1.0)) * s * 0.7071, pxs);
            vec3 inkc = ch == 0 ? vec3(0.0, 1.0, 1.0) : (ch == 1 ? vec3(1.0, 0.0, 1.0) : (ch == 2 ? vec3(1.0, 1.0, 0.0) : vec3(0.0)));
            if (m == 1) inkc = ch == 0 ? vec3(0.0, 1.0, 1.0) : (ch == 1 ? vec3(1.0, 0.0, 1.0) : vec3(1.0, 1.0, 0.0));
            ink *= mix(vec3(1.0), inkc, cov);
        }
        return kk_pm(px_tolin(ink), src.a);
    }
    if (k == 10) {   // line screen
        vec4 src = kk_s(p);
        float v = 1.0 - px_l(px_tosrgb(kk_un(src)));
        vec2 q = px_rot(p - c, -lsAngle);
        float s = max(lsSize, 2.0);
        float f = abs(fract(q.y / s) - 0.5) * s;
        float w = v * s * 0.5 * lsWeight * 0.01;
        return kk_pm(mix(vec3(1.0), lsInk.rgb, kk_aa(f - w, pxs)), src.a);
    }
    if (k == 11) {   // duotone / sepia
        vec4 src = kk_s(p); vec3 u = kk_un(src);
        float l = px_l(px_tosrgb(u));
        vec3 dc = px_tolin(mix(px_tosrgb(dtShadow.rgb), px_tosrgb(dtHigh.rgb), smoothstep(0.0, 1.0, l)));
        return kk_pm(mix(u, dc, dtAmount * 0.01), src.a);
    }
    if (k == 12) {   // levels
        vec4 src = kk_s(p); vec3 u = px_tosrgb(kk_un(src));
        u = clamp((u - lvInBlack * 0.01) / max((lvInWhite - lvInBlack) * 0.01, 1e-3), 0.0, 1.0);
        u = pow(u, vec3(1.0 / max(lvGamma, 0.01)));
        u = mix(vec3(lvOutBlack * 0.01), vec3(lvOutWhite * 0.01), u);
        return kk_pm(px_tolin(u), src.a);
    }
    if (k == 13) {   // hue / saturation / lightness
        vec4 src = kk_s(p); vec3 h = kk_rgb2hsv(px_tosrgb(kk_un(src)));
        h.x = fract(h.x + hsHue / 6.2831853); h.y = clamp(h.y * hsSat * 0.01, 0.0, 1.0);
        vec3 o = kk_hsv2rgb(h);
        o = hsLight >= 0.0 ? mix(o, vec3(1.0), hsLight * 0.01) : o * (1.0 + hsLight * 0.01);
        return kk_pm(px_tolin(o), src.a);
    }
    if (k == 14) {   // posterize with ordered dither
        vec4 src = kk_s(p); vec3 u = px_tosrgb(kk_un(src));
        if (pzMono > 0.5) u = vec3(px_l(u));
        float n = max(floor(pzLevels + 0.5), 2.0) - 1.0;
        ivec2 ip = ivec2(mod(floor(p / max(pzScale, 1.0)), 4.0));
        int bi = ip.x + ip.y * 4;
        float bayer[16] = float[16](0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
        float th = (bayer[bi] + 0.5) / 16.0 - 0.5;
        u = floor(u * n + 0.5 + th * pzDither * 0.01) / n;
        return kk_pm(px_tolin(clamp(u, 0.0, 1.0)), src.a);
    }
    if (k == 15 || k == 16) {   // edges / emboss from a 3x3 neighbourhood of luminance
        float l[9]; vec4 cs = kk_s(p);
        for (int j = 0; j < 3; ++j) for (int i = 0; i < 3; ++i)
            l[j * 3 + i] = px_l(px_tosrgb(kk_un(kk_s(p + vec2(float(i - 1), float(j - 1)) * pxs * edWidth))));
        float gx = (l[2] + 2.0 * l[5] + l[8]) - (l[0] + 2.0 * l[3] + l[6]);
        float gy = (l[6] + 2.0 * l[7] + l[8]) - (l[0] + 2.0 * l[1] + l[2]);
        if (k == 16) {
            vec2 dir = vec2(cos(emAngle), sin(emAngle));
            float e = 0.5 + dot(vec2(gx, gy), dir) * emHeight * 0.25;
            vec3 o = emColor > 0.5 ? px_tosrgb(kk_un(cs)) + (e - 0.5) : vec3(e);
            return kk_pm(px_tolin(clamp(o, 0.0, 1.0)), cs.a);
        }
        float g = clamp(length(vec2(gx, gy)) * edStrength * 0.01, 0.0, 1.0);
        int m = int(edMode + 0.5);
        vec3 o = m == 0 ? edColor.rgb * g : (m == 1 ? mix(kk_un(cs), edColor.rgb, g) : vec3(1.0 - g));
        return kk_pm(o, m == 0 ? max(cs.a * g, 0.0) + (1.0 - edAlpha) * cs.a : cs.a);
    }
    if (k == 17) {   // sharpen (unsharp mask, 8 taps)
        vec4 s0 = kk_s(p), b = vec4(0.0);
        for (int i = 0; i < 8; ++i) { float a = float(i) * 0.785398; b += kk_s(p + vec2(cos(a), sin(a)) * shRadius * pxs); }
        b /= 8.0;
        return max(s0 + (s0 - b) * shAmount * 0.01, vec4(0.0));
    }
    if (k >= 18 && k <= 20) {   // zoom / spin / directional blur, 48 jittered taps
        vec4 acc = vec4(0.0);
        float jit = kk_hash(gl_FragCoord.xy);
        for (int i = 0; i < 48; ++i) {
            float f = (float(i) + jit) / 48.0 - 0.5;
            vec2 q;
            if (k == 18) q = c + d * (1.0 + f * zbAmount * 0.01);
            else if (k == 19) q = c + px_rot(d, f * sbAngle);
            else q = p + vec2(cos(dbAngle), sin(dbAngle)) * f * dbLen;
            acc += kk_s(q);
        }
        return acc / 48.0;
    }
    if (k == 21) {   // chromatic aberration
        vec2 dir = int(caMode + 0.5) == 0 ? d / max(length(aurea.layer.xy) * 0.5, 1.0) : vec2(cos(caAngle), sin(caAngle));
        vec2 o = dir * caAmount;
        vec4 a = kk_s(p - o), b = kk_s(p), e = kk_s(p + o);
        return vec4(a.r, b.g, e.b, max(max(a.a, b.a), e.a));
    }
    if (k == 22) {   // chroma key with spill suppression
        vec4 src = kk_s(p); vec3 u = px_tosrgb(kk_un(src));
        vec3 kc = px_tosrgb(ckColor.rgb);
        vec3 yu = vec3(dot(u, vec3(0.299, 0.587, 0.114)), dot(u, vec3(-0.169, -0.331, 0.5)), dot(u, vec3(0.5, -0.419, -0.081)));
        vec3 yk = vec3(dot(kc, vec3(0.299, 0.587, 0.114)), dot(kc, vec3(-0.169, -0.331, 0.5)), dot(kc, vec3(0.5, -0.419, -0.081)));
        float dist = length(yu.yz - yk.yz) + abs(yu.x - yk.x) * 0.15;
        float a = smoothstep(ckTol * 0.004, (ckTol + ckSoft) * 0.004 + 1e-3, dist);
        vec3 o = u;
        int dom = kc.g >= kc.r && kc.g >= kc.b ? 1 : (kc.b >= kc.r ? 2 : 0);
        float lim = dom == 1 ? max(o.r, o.b) : (dom == 2 ? max(o.r, o.g) : max(o.g, o.b));
        float sp = ckSpill * 0.01;
        if (dom == 1) o.g = mix(o.g, min(o.g, lim), sp); else if (dom == 2) o.b = mix(o.b, min(o.b, lim), sp); else o.r = mix(o.r, min(o.r, lim), sp);
        return kk_pm(px_tolin(o), src.a * a);
    }
    if (k == 23) {   // displace by layer 2
        vec4 m = kk_l2(p);
        vec2 o;
        if (int(dsMode + 0.5) == 0) o = (px_tosrgb(kk_un(m)).rg - 0.5) * 2.0 * vec2(dsAmtX, dsAmtY);
        else {
            float e = 2.0 * pxs;
            float lx = px_l(kk_un(kk_l2(p + vec2(e, 0.0)))) - px_l(kk_un(kk_l2(p - vec2(e, 0.0))));
            float ly = px_l(kk_un(kk_l2(p + vec2(0.0, e)))) - px_l(kk_un(kk_l2(p - vec2(0.0, e))));
            o = vec2(lx, ly) * vec2(dsAmtX, dsAmtY) * 2.0;
        }
        return kk_s(p + o);
    }
    if (k == 24) {   // dissolve to layer 2 through noise, with a glowing edge
        float n = kk_vnoise(p / max(dvScale, 1.0)) * 0.6 + kk_vnoise(p / max(dvScale, 1.0) * 2.7 + 9.0) * 0.4;
        float th = dvAmount * 0.01 * (1.0 + dvSoft * 0.01) - dvSoft * 0.01 * 0.5;
        float m = smoothstep(th - dvSoft * 0.005, th + dvSoft * 0.005, n);
        vec4 a = kk_s(p), b = kk_l2(p);
        vec4 o = mix(b, a, m);
        float edge = 1.0 - smoothstep(0.0, dvEdgeW * 0.01, abs(n - th));
        o.rgb += dvEdgeColor.rgb * edge * max(a.a, b.a) * float(dvEdgeW > 0.0) * 2.0;
        return o;
    }
    if (k == 25) {   // bloom: thresholded two-ring gather
        vec4 s0 = kk_s(p); vec4 acc = vec4(0.0); float w = 0.0;
        float rot = kk_hash(gl_FragCoord.xy) * 6.2831853;
        for (int i = 0; i < 32; ++i) {
            float f = (float(i) + 0.5) / 32.0;
            float rr = sqrt(f) * blRadius;
            float a = float(i) * 2.39996323 + rot;
            vec4 sc = kk_s(p + vec2(cos(a), sin(a)) * rr);
            float l = px_l(px_tosrgb(min(kk_un(sc), vec3(1.0))));
            float k2 = exp(-f * 3.0);
            acc += sc * smoothstep(blThresh * 0.01, blThresh * 0.01 + 0.1, l) * k2; w += k2;
        }
        return s0 + vec4((acc / w).rgb * blInt * 0.02, 0.0);
    }
    if (k == 26) {   // vignette
        vec4 s0 = kk_s(p);
        vec2 q = d / (R * vec2(vgRound > 0.5 ? 1.0 : aurea.layer.x / aurea.layer.y, 1.0));
        float v = smoothstep(1.0 - vgSoft * 0.01, 1.0 + vgSoft * 0.002, length(q));
        return vec4(s0.rgb * (1.0 - v * vgAmount * 0.01), s0.a);
    }
    if (k == 27) {   // CRT monitor
        vec2 q = p / aurea.layer.xy - 0.5;
        q *= 1.0 + dot(q, q) * crCurve * 0.01 * vec2(1.0, 1.2);
        vec2 sp = (q + 0.5) * aurea.layer.xy;
        if (any(greaterThan(abs(q), vec2(0.5)))) return vec4(0.0);
        vec4 s0 = kk_s(sp);
        float sl = 0.5 + 0.5 * cos(6.2831853 * sp.y / max(crLines, 1.0));
        vec3 o = s0.rgb * mix(1.0, 0.35 + 0.65 * sl, 0.7);
        int mi = int(mod(floor(sp.x / max(crLines * 0.34, 0.5)), 3.0));
        vec3 mask = mi == 0 ? vec3(1.0, 0.3, 0.3) : (mi == 1 ? vec3(0.3, 1.0, 0.3) : vec3(0.3, 0.3, 1.0));
        o *= mix(vec3(1.0), mask * 1.6, crMask * 0.01);
        float vg = smoothstep(0.75, 0.45, max(abs(q.x), abs(q.y)) * 1.0 + length(q) * 0.3);
        return vec4(o * vg, s0.a);
    }
    if (k == 28) {   // mirror / tile
        int m = int(mtMode + 0.5);
        vec2 L = aurea.layer.xy, q = p;
        if (m == 0 && q.x > c.x) q.x = 2.0 * c.x - q.x;
        if (m == 1 && q.y > c.y) q.y = 2.0 * c.y - q.y;
        if (m == 2) { if (q.x > c.x) q.x = 2.0 * c.x - q.x; if (q.y > c.y) q.y = 2.0 * c.y - q.y; }
        if (m == 3 || m == 4) { float n = m == 3 ? 2.0 : 3.0; q = fract(p / L * n) * L; }
        if (m == 5) { float n = 2.0; vec2 f = p / L * n; vec2 fi = floor(f); vec2 fr = fract(f);
                      fr = mix(fr, 1.0 - fr, mod(fi, 2.0)); q = fr * L; }
        return kk_s(q);
    }
    if (k == 29) {   // false colour
        vec4 s0 = kk_s(p); float l = clamp(px_l(px_tosrgb(kk_un(s0))), 0.0, 1.0);
        int m = int(fcMode + 0.5);
        vec3 o;
        if (m == 0) o = clamp(vec3(1.5 - abs(4.0 * l - 3.0), 1.5 - abs(4.0 * l - 2.0), 1.5 - abs(4.0 * l - 1.0)), 0.0, 1.0) * mix(0.3, 1.2, l);
        else if (m == 1) o = kk_hsv2rgb(vec3(0.8 * (1.0 - l), 1.0, 1.0));
        else if (m == 2) o = vec3(0.1, 1.0, 0.25) * (l * 1.3 + (kk_hash(p + fract(t) * 91.0) - 0.5) * 0.15);
        else o = mix(vec3(0.0, 0.05, 0.2), mix(vec3(0.0, 0.55, 0.7), vec3(0.85, 1.0, 0.95), smoothstep(0.5, 1.0, l)), smoothstep(0.0, 0.6, l));
        return kk_pm(px_tolin(clamp(o, 0.0, 1.0)), s0.a);
    }
    if (k == 30) {   // oil paint: 4-sector Kuwahara on a 5x5 grid scaled by the radius
        vec3 m[4]; vec3 s2[4];
        for (int i = 0; i < 4; ++i) { m[i] = vec3(0.0); s2[i] = vec3(0.0); }
        float st = max(kwRadius * 0.5, 0.5);
        for (int j = -2; j <= 2; ++j) for (int i = -2; i <= 2; ++i) {
            vec3 v = kk_un(kk_s(p + vec2(float(i), float(j)) * st));
            if (i <= 0 && j <= 0) { m[0] += v; s2[0] += v * v; }
            if (i >= 0 && j <= 0) { m[1] += v; s2[1] += v * v; }
            if (i <= 0 && j >= 0) { m[2] += v; s2[2] += v * v; }
            if (i >= 0 && j >= 0) { m[3] += v; s2[3] += v * v; }
        }
        vec3 best = vec3(0.0); float bv = 1e9;
        for (int i = 0; i < 4; ++i) {
            vec3 mu = m[i] / 9.0; vec3 va = s2[i] / 9.0 - mu * mu;
            float s = va.r + va.g + va.b;
            if (s < bv) { bv = s; best = mu; }
        }
        return kk_pm(best, kk_s(p).a);
    }
    return kk_s(p);
}
vec4 aurea_main(vec2 uv) { return kk_run(px_px(uv)); }
"""

FINAL = LIB.replace("vec4 aurea_main(vec2 uv) { return kk_run(px_px(uv)); }", "") + r"""
// ---- kernel machine ----
vec4 km_k(vec2 p) { return texture(kpa, px_uv(p)); }
vec4 km_src(int s, vec4 r[8], int slot) {
    if (s < 8) return r[s];
    float cv = slot == 0 ? i0c : slot == 1 ? i1c : slot == 2 ? i2c : slot == 3 ? i3c : slot == 4 ? i4c : slot == 5 ? i5c
             : slot == 6 ? i6c : slot == 7 ? i7c : slot == 8 ? i8c : slot == 9 ? i9c : slot == 10 ? i10c : i11c;
    if (s == 8) return vec4(cv);
    if (s == 9) return vec4(kmCol1.rgb, 1.0);
    if (s == 10) return vec4(kmCol2.rgb, 1.0);
    if (s == 11) return vec4(px_pt(center), 0.0, 0.0);
    return vec4(kmV1, kmV2, kmV3, kmV4);
}
vec4 km_straight(vec4 c) { return vec4(kk_un(c), c.a); }
vec4 km_exec(int op, vec4 a, vec4 b, float cv) {
    if (op == 1) return a;
    if (op == 2) return a + b;
    if (op == 3) return a - b;
    if (op == 4) return a * b;
    if (op == 5) return a / mix(b, vec4(1e-5), vec4(lessThan(abs(b), vec4(1e-5))));
    if (op == 6) return min(a, b);
    if (op == 7) return max(a, b);
    if (op == 8) return mix(a, b, cv);
    if (op == 9) return pow(max(a, vec4(0.0)), b);
    if (op == 10) return abs(a);
    if (op == 11) return fract(a);
    if (op == 12) return floor(a);
    if (op == 13) return sin(a);
    if (op == 14) return cos(a);
    if (op == 15) return step(b, a);
    if (op == 16) return smoothstep(vec4(b.x), vec4(b.y), a);
    if (op == 17) return vec4(dot(a.xyz, b.xyz));
    if (op == 18) return vec4(length(a.xy));
    if (op == 19) return vec4(px_l(a.rgb));
    if (op == 20) return clamp(a, 0.0, 1.0);
    if (op == 21) return a * cv + b;
    if (op == 22) return km_straight(km_k(a.xy));
    if (op == 23) return km_straight(kk_s(a.xy));
    if (op == 24) return km_straight(kk_l2(a.xy));
    if (op == 25) return vec4(b.xy + px_rot(a.xy - b.xy, radians(cv)), a.zw);
    if (op == 26) { vec2 q = a.xy - b.xy; return vec4(length(q), atan(q.y, q.x), a.zw); }
    if (op == 27) { int m = int(cv + 0.5); return m == 0 ? a.xxxx : m == 1 ? a.yyyy : m == 2 ? a.zzzz : m == 3 ? a.wwww : m == 4 ? a.zyxw : a.yzxw; }
    if (op == 28) return vec4(kk_huerot(a.rgb, radians(cv)), a.a);
    if (op == 29) return vec4(kk_vnoise(a.xy * cv));
    if (op == 30) return 1.0 - a;
    if (op == 31) return sqrt(max(a, vec4(0.0)));
    return a;
}
vec4 km_mask(vec4 o, vec4 n, int m) {
    if (m == 0) return n;
    if (m == 1) return vec4(n.rgb, o.a);
    if (m == 2) return vec4(o.rgb, n.a);
    if (m == 3) return vec4(n.r, o.gba);
    if (m == 4) return vec4(o.r, n.g, o.ba);
    return vec4(o.rg, n.b, o.a);
}
vec3 kb_blend(vec3 b, vec3 s, int m) {
    if (m == 1) return b + s;
    if (m == 2) return b * s;
    if (m == 3) return max(b + s - b * s, max(b, s));   // HDR safe screen
    if (m == 4) return px_overlay(b, s);
    if (m == 5) { vec3 x = px_tosrgb(b), y = px_tosrgb(s);
                  return px_tolin(mix(x - (1.0 - 2.0 * y) * x * (1.0 - x), x + (2.0 * y - 1.0) * (sqrt(x) - x), step(0.5, y))); }
    if (m == 6) return abs(b - s);
    if (m == 7) return max(b, s);
    if (m == 8) return min(b, s);
    if (m == 9) return b / max(1.0 - min(s, vec3(0.999)), 1e-3);
    if (m == 10) { vec3 hb = kk_rgb2hsv(px_tosrgb(b)), hs = kk_rgb2hsv(px_tosrgb(s)); return px_tolin(kk_hsv2rgb(vec3(hs.x, hs.y, hb.z))); }
    return s;
}
vec4 aurea_main(vec2 uv) {
    vec2 p = px_px(uv);
    vec4 ko = texture(kpa, uv);
    vec4 orig = texture(aurea_source, uv);
    vec4 r[8];
    r[0] = km_straight(ko); r[1] = km_straight(orig); r[2] = km_straight(kk_l2(p));
    r[3] = vec4(p, p / aurea.layer.xy); r[4] = vec4(aurea.time.x, aurea.time.y, aurea.layer.xy);
    r[5] = vec4(0.0); r[6] = vec4(0.0); r[7] = vec4(0.0);
    bool used = false;
    for (int s = 0; s < 12; ++s) {
        int op = int((s == 0 ? i0op : s == 1 ? i1op : s == 2 ? i2op : s == 3 ? i3op : s == 4 ? i4op : s == 5 ? i5op
                    : s == 6 ? i6op : s == 7 ? i7op : s == 8 ? i8op : s == 9 ? i9op : s == 10 ? i10op : i11op) + 0.5);
        if (op == 0) continue;
        used = true;
        int dst = int((s == 0 ? i0d : s == 1 ? i1d : s == 2 ? i2d : s == 3 ? i3d : s == 4 ? i4d : s == 5 ? i5d
                     : s == 6 ? i6d : s == 7 ? i7d : s == 8 ? i8d : s == 9 ? i9d : s == 10 ? i10d : i11d) + 0.5);
        int sa = int((s == 0 ? i0a : s == 1 ? i1a : s == 2 ? i2a : s == 3 ? i3a : s == 4 ? i4a : s == 5 ? i5a
                    : s == 6 ? i6a : s == 7 ? i7a : s == 8 ? i8a : s == 9 ? i9a : s == 10 ? i10a : i11a) + 0.5);
        int sb = int((s == 0 ? i0b : s == 1 ? i1b : s == 2 ? i2b : s == 3 ? i3b : s == 4 ? i4b : s == 5 ? i5b
                    : s == 6 ? i6b : s == 7 ? i7b : s == 8 ? i8b : s == 9 ? i9b : s == 10 ? i10b : i11b) + 0.5);
        int mk = int((s == 0 ? i0m : s == 1 ? i1m : s == 2 ? i2m : s == 3 ? i3m : s == 4 ? i4m : s == 5 ? i5m
                    : s == 6 ? i6m : s == 7 ? i7m : s == 8 ? i8m : s == 9 ? i9m : s == 10 ? i10m : i11m) + 0.5);
        float cv = s == 0 ? i0c : s == 1 ? i1c : s == 2 ? i2c : s == 3 ? i3c : s == 4 ? i4c : s == 5 ? i5c
                 : s == 6 ? i6c : s == 7 ? i7c : s == 8 ? i8c : s == 9 ? i9c : s == 10 ? i10c : i11c;
        vec4 a = km_src(sa, r, s), b = km_src(sb, r, s);
        vec4 n = km_exec(op, a, b, cv);
        for (int q = 0; q < 8; ++q) if (q == dst) r[q] = km_mask(r[q], n, mk);
    }
    vec4 res = used ? vec4(r[0].rgb * clamp(r[0].a, 0.0, 1.0), clamp(r[0].a, 0.0, 1.0)) : ko;
    int bm = int(blendMode + 0.5);
    vec4 o = res;
    if (bm != 0) {
        vec3 bu = kk_un(orig), su = kk_un(res);
        vec3 mixed = kb_blend(bu, su, bm);
        float a = res.a;
        o = vec4(mix(orig.rgb, mixed * orig.a, a) + res.rgb * (1.0 - orig.a), max(orig.a, a));
    }
    return mix(orig, o, mixAmt * 0.01);
}
"""


def instr_params():
    p = [C("kmCol1", "Machine Colour 1", "#FFFFFF"), C("kmCol2", "Machine Colour 2", "#000000"),
         F("kmV1", "Machine Value 1", 0, -100000, 100000), F("kmV2", "Machine Value 2", 0, -100000, 100000),
         F("kmV3", "Machine Value 3", 0, -100000, 100000), F("kmV4", "Machine Value 4", 0, -100000, 100000)]
    for i in range(12):
        p += [E(f"i{i}op", f"Slot {i + 1} Opcode", OPS, 0),
              E(f"i{i}d", f"Slot {i + 1} Destination", REGS, 0),
              E(f"i{i}a", f"Slot {i + 1} Source A", SRCS, 0), E(f"i{i}b", f"Slot {i + 1} Source B", SRCS, 8),
              F(f"i{i}c", f"Slot {i + 1} Constant C", 0, -100000, 100000),
              E(f"i{i}m", f"Slot {i + 1} Write Mask", MASKS, 0)]
    return p


def program(slots):
    """slots: list of (op, dst, a, b, c, mask) as names/indices -> preset set dict."""
    s = {}
    for i, (op, d, a, b, c, m) in enumerate(slots):
        s.update({f"i{i}op": OPS.index(op) if isinstance(op, str) else op, f"i{i}d": d, f"i{i}a": a, f"i{i}b": b,
                  f"i{i}c": c, f"i{i}m": m})
    return s


def accelerator():
    g = G()
    g.add(LIB, "kpa", 1.0)
    passes = g.final(FINAL, ["kpa"])

    def K(name, plist):
        return visall(plist, "kernel", KERNELS.index(name))
    p = [E("kernel", "Kernel", KERNELS, 1), PT("center", "Centre", (0.5, 0.5)), F("radius", "Radius (px)", 420, 1, 20000),
         LI("layer2", "Layer 2 (second input)")]
    p += K("Twirl", [A("twAngle", "Twirl Angle", 180, -3600, 3600)])
    p += K("Pinch / Bulge", [F("pbAmount", "Pinch (+) / Bulge (-) (%)", 50, -100, 100)])
    p += K("Spherize (fisheye)", [F("fsAmount", "Spherize Amount (%)", 100, -100, 100), B("fsOutside", "Hide Outside", False)])
    p += K("Ripple", [F("rpAmp", "Ripple Amplitude (px)", 14, -500, 500), F("rpLen", "Ripple Wavelength (px)", 70, 1, 5000),
                      F("rpSpeed", "Ripple Speed (waves/s)", 1, -50, 50), F("rpDecay", "Ripple Decay (%)", 40, 0, 100)])
    p += K("Wave Warp", [F("wvAmpX", "Wave Amplitude X (px)", 20, -1000, 1000), F("wvAmpY", "Wave Amplitude Y (px)", 12, -1000, 1000),
                         F("wvLen", "Wave Length (px)", 260, 1, 20000), F("wvSpeed", "Wave Speed (cycles/s)", 0.5, -50, 50)])
    p += K("Kaleidoscope", [F("kaSeg", "Segments", 6, 1, 64), A("kaAngle", "Kaleidoscope Angle", 0),
                            B("kaMirror", "Mirror Segments", True), F("kaZoom", "Kaleidoscope Zoom (%)", 100, 1, 1000)])
    p += K("Polar Coordinates", [E("poMode", "Conversion", ["Rectangular To Polar", "Polar To Rectangular"], 1)])
    p += K("Pixelate", [F("pxSize", "Cell Size (px)", 24, 1, 2000), E("pxShape", "Cell Shape", ["Square", "Hexagon", "Circle", "Diamond"], 0),
                        F("pxGap", "Gap (%)", 0, 0, 100)])
    p += K("Colour Halftone", [F("htSize", "Dot Cell Size (px)", 10, 2, 400), A("htAngle", "Screen Angle", 0),
                               E("htMode", "Inks", ["CMYK", "RGB (CMY)", "Mono"], 0)])
    p += K("Line Screen", [F("lsSize", "Line Spacing (px)", 8, 2, 400), A("lsAngle", "Line Angle", 45),
                           F("lsWeight", "Line Weight (%)", 100, 0, 200), C("lsInk", "Ink", "#101010")])
    p += K("Duotone / Sepia", [C("dtShadow", "Shadow Colour", "#2B1A0E"), C("dtHigh", "Highlight Colour", "#F3DFB8"),
                               F("dtAmount", "Toning (%)", 100, 0, 100)])
    p += K("Levels", [F("lvInBlack", "Input Black (%)", 0, -50, 100), F("lvInWhite", "Input White (%)", 100, 0, 150),
                      F("lvGamma", "Gamma", 1, 0.05, 10), F("lvOutBlack", "Output Black (%)", 0, 0, 100),
                      F("lvOutWhite", "Output White (%)", 100, 0, 100)])
    p += K("Hue / Saturation", [A("hsHue", "Hue Shift", 0), F("hsSat", "Saturation (%)", 100, 0, 400),
                                F("hsLight", "Lightness (%)", 0, -100, 100)])
    p += K("Posterize + Dither", [F("pzLevels", "Levels", 5, 2, 64), F("pzDither", "Ordered Dither (%)", 100, 0, 300),
                                  F("pzScale", "Dither Pixel Size (px)", 1, 1, 64), B("pzMono", "Monochrome", False)])
    p += K("Edge Detect", [F("edStrength", "Edge Strength (%)", 250, 0, 5000), C("edColor", "Edge Colour", "#FFFFFF"),
                           E("edMode", "Edge Output", ["Edges On Transparent", "Edges Over Image", "Pencil Sketch"], 0),
                           F("edAlpha", "Keep Background Alpha", 0, 0, 1)])
    p += [vis(F("edWidth", "Edge / Emboss Sample Width (px)", 1, 0.25, 50), "kernel", KERNELS.index("Edge Detect"))]
    p += K("Emboss", [A("emAngle", "Light Angle", 135), F("emHeight", "Relief Height", 3, 0, 100),
                      B("emColor", "Keep Colour", False)])
    p += K("Sharpen", [F("shAmount", "Sharpen Amount (%)", 120, 0, 2000), F("shRadius", "Sharpen Radius (px)", 1.5, 0.25, 50)])
    p += K("Zoom Blur", [F("zbAmount", "Zoom Amount (%)", 20, -200, 200)])
    p += K("Spin Blur", [A("sbAngle", "Spin Angle", 12, -360, 360)])
    p += K("Directional Blur", [F("dbLen", "Blur Length (px)", 40, 0, 5000), A("dbAngle", "Blur Direction", 0)])
    p += K("Chromatic Aberration", [F("caAmount", "Split (px)", 8, -500, 500), E("caMode", "Split Mode", ["Radial", "Linear"], 0),
                                    A("caAngle", "Linear Angle", 0)])
    p += K("Chroma Key", [C("ckColor", "Key Colour", "#00B140"), F("ckTol", "Tolerance", 28, 0, 200),
                          F("ckSoft", "Edge Softness", 18, 0, 200), F("ckSpill", "Spill Suppression (%)", 70, 0, 100)])
    p += K("Displace By Layer 2", [F("dsAmtX", "Displace X (px)", 40, -2000, 2000), F("dsAmtY", "Displace Y (px)", 40, -2000, 2000),
                                   E("dsMode", "Displace From", ["Red / Green", "Luminance Slope"], 0)])
    p += K("Dissolve To Layer 2", [F("dvAmount", "Dissolve (%)", 50, 0, 100), F("dvSoft", "Dissolve Softness (%)", 10, 0, 100),
                                   F("dvScale", "Noise Size (px)", 110, 1, 5000), C("dvEdgeColor", "Edge Colour", "#FF8A2A"),
                                   F("dvEdgeW", "Edge Width (%)", 2, 0, 50)])
    p += K("Bloom", [F("blThresh", "Bloom Threshold (%)", 70, 0, 100), F("blRadius", "Bloom Radius (px)", 30, 1, 1000),
                     F("blInt", "Bloom Intensity (%)", 100, 0, 1000)])
    p += K("Vignette", [F("vgAmount", "Vignette Amount (%)", 60, -100, 100), F("vgSoft", "Vignette Softness (%)", 60, 0, 100),
                        B("vgRound", "Round (ignore aspect)", False)])
    p += K("CRT Monitor", [F("crCurve", "Screen Curvature (%)", 25, 0, 200), F("crLines", "Scanline Spacing (px)", 4, 1, 100),
                           F("crMask", "Phosphor Mask (%)", 35, 0, 100)])
    p += K("Mirror / Tile", [E("mtMode", "Mirror / Tile", ["Mirror X At Centre", "Mirror Y At Centre", "Mirror Quadrants",
                                                           "Tile 2 x 2", "Tile 3 x 3", "Mirror Tile 2 x 2"], 0)])
    p += K("False Colour", [E("fcMode", "Palette", ["Thermal", "Rainbow", "Night Vision", "Ocean"], 0)])
    p += K("Oil Paint", [F("kwRadius", "Brush Size (px)", 6, 1, 100)])
    p += instr_params()
    p += [E("blendMode", "Blend With Original", ["Replace", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
                                                  "Difference", "Lighten", "Darken", "Colour Dodge", "Colour"], 0),
          F("mixAmt", "Mix (%)", 100, 0, 100)]
    presets = [
        {"name": "Twirl", "set": {"kernel": 1}},
        {"name": "Kaleidoscope 8", "set": {"kernel": 6, "kaSeg": 8}},
        {"name": "Hex Mosaic", "set": {"kernel": 8, "pxShape": 1, "pxSize": 18, "pxGap": 10}},
        {"name": "CMYK Halftone", "set": {"kernel": 9, "htSize": 9}},
        {"name": "Engraving Lines", "set": {"kernel": 10, "lsSize": 6, "lsAngle": 30}},
        {"name": "Sepia", "set": {"kernel": 11}},
        {"name": "Four Shade Dither", "set": {"kernel": 14, "pzLevels": 4, "pzMono": True, "pzScale": 3}},
        {"name": "Neon Edges", "set": {"kernel": 15, "edColor": "#3FF2FF", "edStrength": 400, "blendMode": 1}},
        {"name": "Pencil Sketch", "set": {"kernel": 15, "edMode": 2, "edStrength": 300}},
        {"name": "Emboss", "set": {"kernel": 16, "emHeight": 4}},
        {"name": "Zoom Burst", "set": {"kernel": 18, "zbAmount": 30, "blendMode": 3, "mixAmt": 80}},
        {"name": "Thermal Camera", "set": {"kernel": 29}},
        {"name": "Oil Painting", "set": {"kernel": 30, "kwRadius": 8}},
        {"name": "Retro CRT", "set": {"kernel": 27}},
        # radial tint: r5 = |pixel - centre| / 600 clamped; r0.rgb = mix(r0.rgb, colour 1, r5)
        {"name": "Machine: Radial Colour Tint", "set": dict(kernel=0, kmCol1="#FF5A36", **program([
            ("A - B", 5, 3, 11, 0, 0),
            ("Length A.xy", 5, 5, 8, 0, 0),
            ("A x C + B", 5, 5, 8, 0.0009, 0),
            ("Clamp A 0..1", 5, 5, 8, 0, 0),
            ("A x B", 6, 9, 5, 0, 1),
            ("Invert A (1 - A)", 5, 5, 8, 0, 0),
            ("A x B", 0, 0, 5, 0, 1),
            ("A + B", 0, 0, 6, 0, 1)]))},
        # swap red and blue, then multiply by a scanline pattern 0.75 + 0.25 sin(y / 2)
        {"name": "Machine: Channel Swap + Scanlines", "set": dict(kernel=0, kmV1=0.75, kmV2=0.75, kmV3=0.75,
                                                                   kmV4=0.75, **program([
            ("Swizzle A (C: 0 xxxx 1 yyyy 2 zzzz 3 wwww 4 zyxw 5 yzxw)", 0, 0, 8, 4, 1),
            ("A x C + B", 5, 3, 8, 0.5, 0),
            ("Swizzle A (C: 0 xxxx 1 yyyy 2 zzzz 3 wwww 4 zyxw 5 yzxw)", 5, 5, 8, 1, 0),
            ("Sin A", 5, 5, 8, 0, 0),
            ("A x C + B", 5, 5, 12, 0.25, 0),
            ("A x B", 0, 0, 5, 0, 1)]))},
    ]
    return fx("pixelblend-accelerator", "KX PixelBlend Accelerator", "PixelBlend Accelerator", "Stylize",
              "GPU pixel kernels: thirty built-in kernels (twirl, pinch / bulge, spherize, ripple, wave, kaleidoscope,"
              " polar, pixelate with square / hex / circle / diamond cells, CMYK / RGB / mono halftone, line screen,"
              " duotone, levels, hue / saturation, posterize with ordered dither, edges, emboss, sharpen, zoom / spin /"
              " directional blur, chromatic aberration, chroma key, displacement and dissolve with a second layer,"
              " bloom, vignette, CRT, mirror / tile, false colour, oil paint), then a programmable twelve-slot kernel"
              " machine over eight registers (arithmetic, trig, interpolation, colour, swizzle, rotate, polar,"
              " sampling, noise), then eleven blend modes and mix. Kernel source (.pbk) cannot be loaded at run time.",
              p, passes, presets=presets, margin=0)


EFFECTS += [accelerator()]
