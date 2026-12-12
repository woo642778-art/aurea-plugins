from lib import F, I, A, PT, C, B, E, LI
import bump

BEND_IT = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 S = cc_px(startPoint);
    vec2 Ep = cc_px(endPoint);
    vec2 ax = Ep - S;
    float L = max(length(ax), 1.0);
    vec2 a = ax / L;
    vec2 n = vec2(-a.y, a.x);
    vec2 loc = vec2(dot(P - S, a), dot(P - S, n));
    float maxA = cc_i(distortMode) == 0 ? AUREA_PI : 2.0 * AUREA_PI * 0.999;
    float theta = clamp(bend / 100.0 * AUREA_PI, -maxA, maxA);
    vec2 srcLoc = loc;
    bool valid = true;
    if (abs(theta) > 1e-4) {
        float R = L / theta;
        float k = sign(R);
        vec2 v = loc - vec2(0.0, R);
        float r = length(v);
        float phi = atan(k * v.x, -k * v.y);
        float t = phi * R;
        float s = R - k * r;
        vec2 endPt = vec2(0.0, R) + R * vec2(sin(theta), -cos(theta));
        vec2 T = vec2(cos(theta), sin(theta));
        vec2 Nn = vec2(-sin(theta), cos(theta));
        float t2 = L + dot(loc - endPt, T);
        float s2 = dot(loc - endPt, Nn);
        int pre = cc_i(renderPrestart);
        if (t >= 0.0 && t <= L && k * (R - s) > 0.0) srcLoc = vec2(t, s);
        else if (t2 > L && dot(loc - endPt, T) > 0.0) srcLoc = vec2(t2, s2);
        else if (loc.x < 0.0) {
            if (pre == 0) valid = false;
            else if (pre == 1) srcLoc = loc;
            else srcLoc = vec2(t, s);
        } else valid = false;
    }
    if (!valid) return vec4(0.0);
    vec2 src = S + a * srcLoc.x + n * srcLoc.y;
    vec2 suv = cc_uv(src);
    return cc_tex(suv) * cc_inlayer(suv);
}
"""

BENDER = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Bp = cc_px(basePoint);
    vec2 Tp = cc_px(topPoint);
    vec2 ax = Tp - Bp;
    float L = max(length(ax), 1.0);
    vec2 a = ax / L;
    vec2 n = vec2(-a.y, a.x);
    float t = clamp(dot(P - Bp, a) / L, 0.0, 1.0);
    int st = cc_i(style);
    float f;
    if (st == 0) f = t * t;
    else if (st == 1) f = sin(t * AUREA_PI);
    else if (st == 2) f = t;
    else { float q = max(t - 0.5, 0.0) * 2.0; f = q * q * (3.0 - 2.0 * q); }
    float span = adjustToDistance > 0.5 ? L : aurea.layer.y;
    vec2 src = P - n * (amount / 100.0) * span * 0.5 * f;
    vec2 suv = cc_uv(src);
    return cc_tex(suv) * cc_inlayer(suv);
}
"""

FLO_MOTION = r"""
vec2 fm_pull(vec2 q_p, vec2 q_k, float q_amt, float q_sigma) {
    vec2 d = q_p - q_k;
    float g = exp(-dot(d, d) / (2.0 * q_sigma * q_sigma));
    return q_k + d * (1.0 + q_amt * g);
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    float sigma = max(falloff, 0.01) * 0.25 * length(aurea.layer.xy);
    vec2 s = fm_pull(P, cc_px(knot1), amount1 / 100.0, sigma);
    s = fm_pull(s, cc_px(knot2), amount2 / 100.0, sigma);
    vec2 suv = cc_uv(s);
    if (tileEdges > 0.5) {
        vec2 l = fract(aurea_layer_uv(suv));
        suv = aurea_uv_from_layer(l);
        return cc_tex(suv);
    }
    return cc_tex(suv) * cc_inlayer(suv);
}
"""

GRIDDLER = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    float ts = max(tileSize / 100.0 * aurea.layer.x, 2.0);
    vec2 cell = floor(P / ts);
    vec2 Cc = (cell + 0.5) * ts;
    vec2 local = P - Cc;
    vec2 sc = max(vec2(horizontalScale, verticalScale) / 100.0, vec2(0.01));
    vec2 l2 = cc_rot(local, -rotation) / sc;
    if (cutTiles > 0.5 && (abs(local.x) > ts * 0.5 * min(sc.x, 1.0) - 0.5 || abs(local.y) > ts * 0.5 * min(sc.y, 1.0) - 0.5))
        return vec4(0.0);
    vec2 suv = cc_uv(Cc + l2);
    return cc_tex(suv) * cc_inlayer(suv);
}
"""

LENS = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    float R = max(size / 100.0 * 0.5 * min(aurea.layer.x, aurea.layer.y), 1.0);
    vec2 d = P - Cp;
    float r = length(d) / R;
    if (r > 1.0) return vec4(0.0);
    float e = exp(convergence / 100.0 * 1.2);
    float rs = pow(r, e);
    vec2 dir = r > 1e-6 ? d / (r * R) : vec2(0.0);
    vec2 suv = cc_uv(Cp + dir * rs * R);
    float edge = smoothstep(1.0, 1.0 - 1.5 / R, r);
    return cc_tex(suv) * edge;
}
"""

PAGE_TURN = r"""
vec4 pt_front(vec2 q_px) { vec2 q = cc_uv(q_px); return cc_tex(q) * cc_inlayer(q); }
float pt_valid(vec2 q_px) { return cc_inlayer(cc_uv(q_px)); }
vec4 pt_back(vec2 q_px, float q_shade) {
    vec2 q = cc_uv(q_px);
    vec4 img = cc_tex(q);
    vec4 paper = backPage_connected ? texture(backPage, q) : vec4(paperColor.rgb, 1.0);
    vec4 c = mix(img, paper, backOpacity / 100.0);
    c.a = 1.0;
    return vec4(c.rgb * q_shade, 1.0) * cc_inlayer(q);
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Fp = cc_px(foldPosition);
    vec2 n = cc_dir(foldDirection);
    float r = max(foldRadius, 0.5);
    float d = dot(P - Fp, n);
    vec2 base = P - n * d;
    vec3 Lv = normalize(vec3(cc_dir(lightDirection), 1.2));
    int mode = cc_i(renderMode);
    bool showBack = mode != 2;
    bool showFront = mode != 1;
    vec4 top = vec4(0.0);
    vec4 under = vec4(0.0);
    if (d < 0.0) {
        vec2 s3 = base + n * (AUREA_PI * r - d);
        if (showBack && pt_valid(s3) > 0.0) top = pt_back(s3, 0.35 + 0.65 * Lv.z);
        if (showFront) {
            vec4 f = pt_front(P);
            float shadow = 1.0 - 0.35 * exp(d / r) * step(0.0, -d);
            under = vec4(f.rgb * shadow, f.a);
        }
    } else if (d <= r) {
        float th1 = asin(clamp(d / r, 0.0, 1.0));
        float th2 = AUREA_PI - th1;
        vec2 s2 = base + n * (r * th2);
        vec2 s1 = base + n * (r * th1);
        vec3 o2 = vec3(sin(th2) * n, -cos(th2));
        vec3 o1 = -vec3(sin(th1) * n, -cos(th1));
        if (showBack && pt_valid(s2) > 0.0) top = pt_back(s2, 0.35 + 0.65 * max(dot(o2, Lv), 0.0));
        if (showFront) {
            vec4 f = pt_front(s1);
            under = vec4(f.rgb * (0.25 + 0.6 * max(dot(o1, Lv), 0.0)), f.a);
        }
    }
    return cc_over(top, under);
}
"""

POWER_PIN = r"""
float pp_cross(vec2 q_a, vec2 q_b) { return q_a.x * q_b.y - q_a.y * q_b.x; }
vec2 pp_bilinear(vec2 q_p, vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d) {
    vec2 e = q_b - q_a; vec2 f = q_d - q_a; vec2 g = q_a - q_b + q_c - q_d; vec2 h = q_p - q_a;
    float k2 = pp_cross(g, f);
    float k1 = pp_cross(e, f) + pp_cross(h, g);
    float k0 = pp_cross(h, e);
    float v;
    if (abs(k2) < 1e-7) {
        v = -k0 / k1;
    } else {
        float w = k1 * k1 - 4.0 * k0 * k2;
        if (w < 0.0) return vec2(-1.0);
        w = sqrt(w);
        float ik2 = 0.5 / k2;
        v = (-k1 - w) * ik2;
        float den0 = abs(e.x + g.x * v) > abs(e.y + g.y * v) ? (h.x - f.x * v) / (e.x + g.x * v) : (h.y - f.y * v) / (e.y + g.y * v);
        if (den0 < 0.0 || den0 > 1.0 || v < 0.0 || v > 1.0) v = (-k1 + w) * ik2;
    }
    float u = abs(e.x + g.x * v) > abs(e.y + g.y * v) ? (h.x - f.x * v) / (e.x + g.x * v) : (h.y - f.y * v) / (e.y + g.y * v);
    return vec2(u, v);
}
vec2 pp_project(vec2 q_p, vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3) {
    float dx1 = q_p1.x - q_p2.x; float dx2 = q_p3.x - q_p2.x; float dx3 = q_p0.x - q_p1.x + q_p2.x - q_p3.x;
    float dy1 = q_p1.y - q_p2.y; float dy2 = q_p3.y - q_p2.y; float dy3 = q_p0.y - q_p1.y + q_p2.y - q_p3.y;
    float den = dx1 * dy2 - dx2 * dy1;
    float g = abs(den) < 1e-9 ? 0.0 : (dx3 * dy2 - dx2 * dy3) / den;
    float h = abs(den) < 1e-9 ? 0.0 : (dx1 * dy3 - dx3 * dy1) / den;
    mat3 M = mat3(vec3(q_p1.x - q_p0.x + g * q_p1.x, q_p1.y - q_p0.y + g * q_p1.y, g),
                  vec3(q_p3.x - q_p0.x + h * q_p3.x, q_p3.y - q_p0.y + h * q_p3.y, h),
                  vec3(q_p0.x, q_p0.y, 1.0));
    vec3 r = inverse(M) * vec3(q_p, 1.0);
    if (r.z <= 0.0) return vec2(-1.0);
    return r.xy / r.z;
}
vec4 aurea_main(vec2 uv) {
    vec2 p = aurea_layer_uv(uv);
    vec2 a = aurea_layer_uv(topLeft);
    vec2 b = aurea_layer_uv(topRight);
    vec2 c = aurea_layer_uv(bottomRight);
    vec2 d = aurea_layer_uv(bottomLeft);
    vec2 pr = pp_project(p, a, b, c, d);
    vec2 bl = pp_bilinear(p, a, b, c, d);
    vec2 s = mix(bl, pr, clamp(perspective / 100.0, 0.0, 1.0));
    if (s.x < 0.0 || s.x > 1.0 || s.y < 0.0 || s.y > 1.0) return vec4(0.0);
    return cc_tex(aurea_uv_from_layer(s));
}
"""

RIPPLE_PULSE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 dv = P - Cp;
    float d = length(dv);
    float diag = length(aurea.layer.xy);
    float wl = max(diag * 0.04, 4.0);
    float span = max(timeSpan, 0.05);
    float front = aurea.time.x / span * diag * 0.5;
    float env = exp(-d / (diag * 0.6)) * smoothstep(front + wl * 2.0, front - wl, d);
    float w = sin(2.0 * AUREA_PI * (d / wl - aurea.time.x / span * 4.0));
    float disp = amplitude * (pulseLevel / 100.0) * w * env;
    vec2 dir = d > 1e-4 ? dv / d : vec2(0.0);
    vec2 suv = cc_uv(P - dir * disp);
    return cc_tex(suv);
}
"""

SLANT = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv) * aurea.layer.xy;
    float y0 = floorLevel / 100.0 * aurea.layer.y;
    float hs = max(height / 100.0, 0.01);
    float sy = y0 + (lp.y - y0) / hs;
    float shear = slant / 100.0;
    float sx = lp.x - (y0 - sy) * shear;
    if (stretching > 0.5) {
        float k = 1.0 + abs(shear) * aurea.layer.y / max(aurea.layer.x, 1.0);
        float cx = aurea.layer.x * 0.5 + (y0 - aurea.layer.y * 0.5) * shear;
        sx = cx + (lp.x - cx) * k - (y0 - sy) * shear * k;
    }
    vec2 suv = aurea_uv_from_layer(vec2(sx, sy) / aurea.layer.xy);
    return cc_tex(suv) * cc_inlayer(suv);
}
"""

SMEAR = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 A = cc_px(fromPoint);
    vec2 delta = (cc_px(toPoint) - A) * (reach / 100.0);
    float r = max(radius, 1.0);
    vec2 s = P;
    for (int i = 0; i < 6; ++i) {
        vec2 q = s - A;
        float w = exp(-dot(q, q) / (r * r));
        s = P - delta * w;
    }
    return cc_tex(cc_uv(s));
}
"""

SPLIT = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 A = cc_px(pointA);
    vec2 Bp = cc_px(pointB);
    vec2 ax = Bp - A;
    float L = max(length(ax), 1.0);
    vec2 a = ax / L;
    vec2 n = vec2(-a.y, a.x);
    float t = dot(P - A, a) / L;
    float s = dot(P - A, n);
    float shape = (t > 0.0 && t < 1.0) ? sin(AUREA_PI * t) : 0.0;
    float h = (s < 0.0 ? SPLIT_LEFT : SPLIT_RIGHT) * 0.5 * shape;
    if (abs(s) < h) return vec4(0.0);
    vec2 suv = cc_uv(P - n * sign(s) * h);
    return cc_tex(suv) * cc_inlayer(suv);
}
"""

TILER = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 Cl = aurea_layer_uv(center) * aurea.layer.xy;
    float sc = max(scale / 100.0, 0.01);
    vec2 q = (P - Cl) / sc + Cl;
    vec2 l = fract(q / aurea.layer.xy);
    vec4 tiled = cc_tex(aurea_uv_from_layer(l));
    vec4 orig = cc_tex(uv);
    return mix(tiled * cc_inlayer(uv), orig, blendWithOriginal / 100.0);
}
"""

blob_params, blob_passes = bump.make("blobbylize")

EFFECTS = [
    dict(slug="bend-it", name="CC Bend It", cat="Distort", margin=400,
         desc="Bends the layer along an arc defined by a start and an end point.",
         params=[F("bend", "Bend", 30, -200, 200), PT("startPoint", "Start", (0.5, 0.95)),
                 PT("endPoint", "End", (0.5, 0.35)),
                 E("renderPrestart", "Render Prestart", ["None", "Static", "Bend"], 1),
                 E("distortMode", "Distort", ["Legal", "Extended"])],
         frag=BEND_IT),
    dict(slug="bender", name="CC Bender", cat="Distort", margin=300,
         desc="Bends the layer sideways between a base and a top point (Bend, Marilyn, Sharp, Boxer styles).",
         params=[F("amount", "Amount", 25, -100, 100), E("style", "Style", ["Bend", "Marilyn", "Sharp", "Boxer"]),
                 B("adjustToDistance", "Adjust To Distance", True),
                 PT("topPoint", "Top", (0.5, 0.05)), PT("basePoint", "Base", (0.5, 0.95))],
         frag=BENDER),
    dict(slug="blobbylize", name="CC Blobbylize", cat="Distort", margin=40,
         desc="Turns the layer (or a blob layer) into shiny, liquid-looking blobs with lighting.",
         params=blob_params, passes=blob_passes),
    dict(slug="flo-motion", name="CC Flo Motion", cat="Distort", margin=0,
         desc="Pulls or pushes the image around two knots with a smooth falloff.",
         params=[PT("knot1", "Knot 1", (0.3, 0.5)), F("amount1", "Amount 1", 50, -100, 100),
                 PT("knot2", "Knot 2", (0.7, 0.5)), F("amount2", "Amount 2", -30, -100, 100),
                 B("tileEdges", "Tile Edges", True), F("falloff", "Falloff", 1, 0.05, 4)],
         frag=FLO_MOTION),
    dict(slug="griddler", name="CC Griddler", cat="Distort",
         desc="Cuts the image into a grid of tiles, each scaled and rotated around its own center.",
         params=[F("horizontalScale", "Horizontal Scale", 100, 1, 400),
                 F("verticalScale", "Vertical Scale", 100, 1, 400),
                 F("tileSize", "Tile Size", 10, 1, 100), A("rotation", "Rotation", 0),
                 B("cutTiles", "Cut Tiles", False)],
         frag=GRIDDLER),
    dict(slug="lens", name="CC Lens", cat="Distort",
         desc="Spherical lens distortion inside a circle, with positive (bulge) or negative convergence.",
         params=[PT("center", "Center"), F("size", "Size", 100, 0, 500),
                 F("convergence", "Convergence", 50, -100, 100)],
         frag=LENS),
    dict(slug="page-turn", name="CC Page Turn", cat="Distort", margin=300,
         desc="Curls the layer like a turning page around a fold line, with a back page and paper colour.",
         params=[PT("foldPosition", "Fold Position", (0.62, 0.55)), A("foldDirection", "Fold Direction", 135),
                 F("foldRadius", "Fold Radius", 60, 1, 500), A("lightDirection", "Light Direction", -45),
                 E("renderMode", "Render", ["Front & Back Page", "Back Page", "Front Page"]),
                 LI("backPage", "Back Page"), F("backOpacity", "Back Opacity", 90, 0, 100),
                 C("paperColor", "Paper Color", "#F2F0EA")],
         frag=PAGE_TURN),
    dict(slug="power-pin", name="CC Power Pin", cat="Distort", margin=1024,
         desc="Pins the four corners of the layer anywhere, with perspective-correct mapping.",
         params=[PT("topLeft", "Top Left", (0.0, 0.0)), PT("topRight", "Top Right", (1.0, 0.0)),
                 PT("bottomLeft", "Bottom Left", (0.0, 1.0)), PT("bottomRight", "Bottom Right", (1.0, 1.0)),
                 F("perspective", "Perspective", 100, 0, 100)],
         frag=POWER_PIN),
    dict(slug="ripple-pulse", name="CC Ripple Pulse", cat="Distort",
         desc="Ripples that travel out from a center; animate Pulse Level to drive them.",
         params=[PT("center", "Center"), F("pulseLevel", "Pulse Level", 50, 0, 100),
                 F("timeSpan", "Time Span (sec)", 1, 0.05, 10), F("amplitude", "Amplitude", 10, 0, 100)],
         frag=RIPPLE_PULSE),
    dict(slug="slant", name="CC Slant", cat="Distort", margin=400,
         desc="Slants (shears) the layer above a floor line, with height scaling.",
         params=[F("slant", "Slant", 20, -100, 100), B("stretching", "Stretching", False),
                 F("height", "Height", 100, 1, 400), F("floorLevel", "Floor", 100, -100, 200)],
         frag=SLANT),
    dict(slug="smear", name="CC Smear", cat="Distort",
         desc="Smears the pixels around one point towards another, like dragging wet paint.",
         params=[PT("fromPoint", "From", (0.4, 0.5)), PT("toPoint", "To", (0.6, 0.5)),
                 F("reach", "Reach", 100, 0, 200), F("radius", "Radius", 80, 1, 1000)],
         frag=SMEAR),
    dict(slug="split", name="CC Split", cat="Distort",
         desc="Splits the layer open along a line between two points.",
         params=[PT("pointA", "Point A", (0.5, 0.2)), PT("pointB", "Point B", (0.5, 0.8)),
                 F("split", "Split", 60, 0, 2000)],
         frag=SPLIT.replace("SPLIT_LEFT", "split").replace("SPLIT_RIGHT", "split")),
    dict(slug="split-2", name="CC Split 2", cat="Distort",
         desc="Splits the layer along a line with independent opening on each side.",
         params=[PT("pointA", "Point A", (0.5, 0.2)), PT("pointB", "Point B", (0.5, 0.8)),
                 F("split1", "Split 1", 60, 0, 2000), F("split2", "Split 2", 30, 0, 2000)],
         frag=SPLIT.replace("SPLIT_LEFT", "split1").replace("SPLIT_RIGHT", "split2")),
    dict(slug="tiler", name="CC Tiler", cat="Distort",
         desc="Repeats a scaled copy of the layer as tiles around a center.",
         params=[F("scale", "Scale", 50, 1, 100), PT("center", "Center"),
                 F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
         frag=TILER),
]
