// Four Wedges Wipe - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 screen;
vec2 size;
float completion;
vec2 center;
float angle;
float style;
float feather;
float borderWidth;
vec4 borderColor;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec4 sk_main(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    vec4 src = sk_image(coord);
    if (t <= 0.0) return src;
    if (t >= 1.0) return vec4(0.0);
    vec2 c = center * size;
    float rad = radians(angle);
    float ca = cos(rad);
    float sa = sin(rad);
    vec2 rel = coord - c;
    vec2 lp = vec2(rel.x * ca + rel.y * sa, -rel.x * sa + rel.y * ca);
    float r = length(lp);
    float aaAng = 1.0 / max(r, 1.0);
    float mask = 1.0;
    float dBorderPx = 1e6;
    if (style < 0.5) {
        vec2 fp = abs(lp);
        fp = fp.x > fp.y ? fp.yx : fp;
        float a = r > 1e-4 ? atan(fp.x, fp.y) : 0.0;
        float fAng = max(feather * 0.35, 0.0);
        float halfAng = mix(-fAng - 0.015, 0.78539816 + fAng + 0.015, t);
        float fw = fAng + aaAng;
        mask = sk_smoothstep(-fw, fw, a - halfAng);
        float ha = clamp(halfAng, 0.0, 0.78539816);
        vec2 armDir = vec2(sin(ha), cos(ha));
        dBorderPx = length(fp - armDir * max(dot(fp, armDir), 0.0));
    } else {
        vec2 qp = style >= 1.5 ? vec2(-lp.x, lp.y) : lp;
        float rawA = r > 1e-4 ? atan(qp.x, -qp.y) : 0.0;
        float qA = mod(rawA, 1.5707963);
        float fAng = max(feather * 0.45, 0.0);
        float sweep = mix(-fAng - 0.015, 1.5707963 + fAng + 0.015, t);
        float fw = fAng + aaAng;
        float mMove = sk_smoothstep(-fw, fw, qA - sweep);
        float axisSigned = abs(qp.x) < abs(qp.y) ? (qp.y < 0.0 ? -qp.x : qp.x) : (qp.x > 0.0 ? -qp.y : qp.y);
        float nearAxis = sk_smoothstep(fAng + 0.02, fAng + 0.14, sweep) * sk_smoothstep(1.5707963 - fAng - 0.02, 1.5707963 - fAng - 0.14, sweep) * sk_smoothstep(2.0, 0.0, abs(axisSigned));
        mask = mix(mMove, sk_smoothstep(-0.85, 0.85, axisSigned), nearAxis);
        float sc = clamp(sweep, 0.0, 1.5707963);
        vec2 qv = r * vec2(sin(qA), cos(qA));
        vec2 armDir = vec2(sin(sc), cos(sc));
        vec2 armPrev = vec2(-armDir.y, armDir.x);
        vec2 armNext = vec2(armDir.y, -armDir.x);
        float d0 = length(qv - armDir * max(dot(qv, armDir), 0.0));
        float d1 = length(qv - armPrev * max(dot(qv, armPrev), 0.0));
        float d2 = length(qv - armNext * max(dot(qv, armNext), 0.0));
        dBorderPx = min(d0, min(d1, d2));
    }
    float bw = max(borderWidth, 0.0) * max(pxu(), 0.001);
    float srcA = float(src.a);
    vec3 srcRgb = srcA > 1e-4 ? vec3(src.rgb) / srcA : vec3(0.0);
    float outA = srcA * mask;
    float bA = 0.0;
    float bCore = 0.0;
    if (bw > 0.01) {
        float env = sk_smoothstep(0.0, 0.06, t) * sk_smoothstep(1.0, 0.94, t) * sk_smoothstep(0.0, 0.5, bw);
        float u1 = dBorderPx / max(bw * 0.45, 0.5);
        float u2 = dBorderPx / max(bw * 1.15, 1.0);
        bCore = exp(-u1 * u1) * env;
        float bGlow = exp(-u2 * u2) * 0.45 * env;
        bA = clamp((bCore * 0.9 + bGlow * 0.5) * srcA, 0.0, 1.0);
    }
    vec3 bCol = mix(vec3(borderColor.rgb), vec3(1.0), bCore * 0.35);
    float compA = bA + outA * (1.0 - bA);
    vec3 compRgb = bCol * bA + srcRgb * outA * (1.0 - bA) + bCol * (bCore * 0.3 * srcA);
    return vec4(vec3(clamp(compRgb, 0.0, compA)), float(clamp(compA, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    center = p_center;
    angle = degrees(p_angle);
    style = p_style;
    feather = p_feather;
    borderWidth = p_borderWidth;
    borderColor = p_borderColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
