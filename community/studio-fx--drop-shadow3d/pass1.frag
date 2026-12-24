// 3D Drop Shadow - ported to AUREA GLSL from SkSL.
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
vec4 color;
float opacity;
float shadowDistance;
float softness;
float angle;
float perspectiveSkew;
float scale;
float castMode;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float ign(vec2 p) {
    return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));
}
vec4 sampleLayer(vec2 uv) {
    vec2 px = uv * size;
    vec2 d = min(px, size - px);
    float mask = clamp(min(d.x, d.y), 0.0, 1.0);
    if (mask <= 0.0) return vec4(0.0);
    vec2 hi = max(size - 0.5, vec2(0.5));
    return sk_image(clamp(px, vec2(0.5), hi)) * float(mask);
}
float shadowTap(vec2 q, float baseY, float distPx, float tanAng, float persp, float mode, vec2 fgDim) {
    float dy = mode < 0.5 ? (q.y - baseY) : (baseY - q.y);
    float t = dy / distPx;
    if (t < 0.0 || t > 1.0) return 0.0;
    float wScale = mode < 0.5 ? max(1.0 + persp * t, 0.25) : max(1.0 / max(1.0 + persp * t, 0.3), 0.25);
    float h = t * (1.0 + 0.35 * persp) / max(1.0 + 0.35 * persp * t, 0.25);
    float dx = (q.x - 0.5 * size.x) - dy * tanAng;
    float fgU = 0.5 + dx / max(fgDim.x * wScale, 1.0);
    float fgV = 1.0 - h;
    return float(sampleLayer(vec2(fgU, fgV)).a);
}
vec4 sk_main(vec2 coord) {
    float s = clamp(scale, 0.4, 1.0);
    float lift = (1.0 - s) * 0.36;
    vec2 fgOrigin = vec2(0.5 - 0.5 * s, 0.5 - lift - 0.5 * s) * size;
    vec2 fgDim = max(size * s, vec2(1.0));
    vec2 fgUv = (coord - fgOrigin) / fgDim;
    vec4 fg = sampleLayer(fgUv);
    if (float(fg.a) >= 0.999) return fg;
    float baseY = fgOrigin.y + fgDim.y;
    float distPx = max(shadowDistance, 1.0) * max(pxu(), 0.001);
    float rawT = castMode < 0.5 ? (coord.y - baseY) / distPx : (baseY - coord.y) / distPx;
    float maxSoft = max(softness, 0.0) * max(pxu(), 0.001);
    float padT = maxSoft / distPx + 0.05;
    if (rawT < -padT || rawT > 1.0 + padT) return fg;
    float rad = radians(clamp(angle, -65.0, 65.0));
    float tanAng = sin(rad) / max(cos(rad), 0.15);
    float tClamped = clamp(rawT, 0.0, 1.0);
    float blurR = maxSoft * (0.06 + 0.94 * tClamped);
    float sh = 0.0;
    if (blurR < 0.35) {
        sh = shadowTap(coord, baseY, distPx, tanAng, perspectiveSkew, castMode, fgDim);
    } else {
        float jitter = ign(coord);
        for (int i = 0; i < 24; i++) {
            float r = sqrt((float(i) + 0.5) / 24.0) * blurR;
            float a = float(i) * 2.39996323 + jitter * 6.2831853;
            vec2 q = coord + vec2(cos(a), sin(a)) * r;
            sh += shadowTap(q, baseY, distPx, tanAng, perspectiveSkew, castMode, fgDim);
        }
        sh /= 24.0;
    }
    sh *= mix(1.0, 0.35, tClamped);
    float shadowA = clamp(sh * clamp(opacity, 0.0, 1.0), 0.0, 1.0);
    vec3 shRgb = vec3(color.rgb) * shadowA;
    float invFgA = 1.0 - float(fg.a);
    vec3 outRgb = vec3(fg.rgb) + shRgb * invFgA;
    float outA = float(fg.a) + shadowA * invFgA;
    return vec4(vec3(clamp(outRgb, 0.0, 1.0)), float(clamp(outA, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    color = p_color;
    opacity = p_opacity;
    shadowDistance = p_shadowDistance;
    softness = p_softness;
    angle = degrees(p_angle);
    perspectiveSkew = p_perspectiveSkew;
    scale = p_scale;
    castMode = p_castMode;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
