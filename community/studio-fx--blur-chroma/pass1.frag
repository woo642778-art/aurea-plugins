// Luma Chroma Blur - ported to AUREA GLSL from SkSL.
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
float lumaRadius;
float chromaRadius;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec4 sk_main(vec2 coord) {
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    float stepL = lumaRadius * pxu() / 8.0;
    float stepC = chromaRadius * pxu() / 8.0;
    float ySum = 0.0;
    float yW = 0.0;
    float cbSum = 0.0;
    float crSum = 0.0;
    float cW = 0.0;
    for (int i = -10; i <= 10; i++) {
        float fi = float(i);
        float w = exp(-0.045 * fi * fi);
        vec2 pL = clamp(coord + vec2(fi * stepL, 0.0), vec2(0.5), maxC);
        vec4 sL = vec4(sk_image(pL));
        float aL = clamp(sL.a, 0.0, 1.0);
        vec3 rgbL = aL > 1e-5 ? clamp(sL.rgb / aL, 0.0, 1.0) : vec3(0.0);
        float yv = 0.299 * rgbL.r + 0.587 * rgbL.g + 0.114 * rgbL.b;
        ySum += yv * w * aL;
        yW += w * aL;
        vec2 pC = clamp(coord + vec2(fi * stepC, 0.0), vec2(0.5), maxC);
        vec4 sC = vec4(sk_image(pC));
        float aC = clamp(sC.a, 0.0, 1.0);
        vec3 rgbC = aC > 1e-5 ? clamp(sC.rgb / aC, 0.0, 1.0) : vec3(0.0);
        float cbv = -0.168736 * rgbC.r - 0.331264 * rgbC.g + 0.5 * rgbC.b;
        float crv = 0.5 * rgbC.r - 0.418688 * rgbC.g - 0.081312 * rgbC.b;
        cbSum += cbv * w * aC;
        crSum += crv * w * aC;
        cW += w * aC;
    }
    float yOut = yW > 1e-5 ? ySum / yW : 0.0;
    float cbOut = cW > 1e-5 ? cbSum / cW : 0.0;
    float crOut = cW > 1e-5 ? crSum / cW : 0.0;
    return vec4(clamp(yOut, 0.0, 1.0), clamp(cbOut + 0.5, 0.0, 1.0), clamp(crOut + 0.5, 0.0, 1.0), 1.0);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    lumaRadius = p_lumaRadius;
    chromaRadius = p_chromaRadius;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
