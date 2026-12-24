// Hyper Pull Transition - ported to AUREA GLSL from SkSL.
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
vec2 size;
float completion;
vec2 center;
float direction;
float zoomAmount;
float warpStrength;
float blurStrength;
float chromaShift;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }










vec4 evalSoft(vec2 p) {
  float bx = sk_smoothstep(0.0, 2.5, p.x) * sk_smoothstep(size.x, size.x - 2.5, p.x);
  float by = sk_smoothstep(0.0, 2.5, p.y) * sk_smoothstep(size.y, size.y - 2.5, p.y);
  float b = bx * by;
  if (b <= 1e-4) {
    return vec4(0.0);
  }
  return vec4(sk_image(clamp(p, vec2(0.5), size - 0.5))) * b;
}

vec4 sk_main(vec2 coord) {
  float comp = clamp(completion, 0.0, 1.0);
  if (comp <= 0.001) {
    return sk_image(coord);
  }
  if (comp >= 0.999) {
    return vec4(0.0);
  }
  float peak = sin(comp * 3.14159265);
  vec2 ctr = center * size;
  vec2 halfSize = max(size * 0.5, vec2(1.0));
  vec2 rel = (coord - ctr) / halfSize;
  float r2 = dot(rel, rel);
  float r = sqrt(max(r2, 0.0));
  float ease = sk_pow(max(comp, 1e-5), 1.05);
  float pullIn = direction < 0.5 ? 1.0 : 0.0;
  float baseZoom = pullIn > 0.5 ? mix(1.0, 1.0 + 3.6 * zoomAmount, ease) : mix(1.0, 1.0 / (1.0 + 3.8 * zoomAmount), ease);
  float warpMul = pullIn > 0.5 ? (1.0 + warpStrength * peak * 0.65 * r2) : (1.0 / (1.0 + warpStrength * peak * 0.55 * r2));
  float blurSpan = blurStrength * peak * 0.95;
  float chromaAmt = chromaShift * peak;
  vec3 accPremul = vec3(0.0);
  vec3 accAlpha = vec3(0.0);
  vec3 sumW = vec3(0.0);
  for (int i = 0; i < 16; i++) {
    float u = float(i) / 15.0;
    float s = u * 2.0 - 1.0;
    float baseW = 1.0 - abs(s) * 0.65;
    float wR = baseW * mix(1.0, sk_smoothstep(0.95, -0.35, s), chromaAmt);
    float wG = baseW * mix(1.0, 1.0 - 0.55 * abs(s), chromaAmt);
    float wB = baseW * mix(1.0, sk_smoothstep(-0.95, 0.35, s), chromaAmt);
    float scaleT = baseZoom * warpMul * max(1.0 + s * 0.5 * blurSpan, 0.08);
    vec2 samplePos = ctr + rel * (scaleT * halfSize);
    vec4 c = evalSoft(samplePos);
    accPremul += vec3(c.r * wR, c.g * wG, c.b * wB);
    accAlpha += vec3(c.a * wR, c.a * wG, c.a * wB);
    sumW += vec3(wR, wG, wB);
  }
  vec3 chPremul = accPremul / max(sumW, vec3(1e-5));
  vec3 chAlpha = accAlpha / max(sumW, vec3(1e-5));
  float rawA = max(max(chAlpha.r, chAlpha.g), chAlpha.b);
  float fade = pullIn > 0.5 ? sk_smoothstep(1.0, 0.72, comp) : sk_smoothstep(1.0, 0.55, comp) * sk_smoothstep(comp * 1.15 - 0.25, comp * 1.15 + 0.35, r);
  float outA = clamp(rawA * fade, 0.0, 1.0);
  vec3 outPremul = clamp(chPremul * fade, vec3(0.0), vec3(outA));
  return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    center = p_center;
    direction = p_direction;
    zoomAmount = p_zoomAmount;
    warpStrength = p_warpStrength;
    blurStrength = p_blurStrength;
    chromaShift = p_chromaShift;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
