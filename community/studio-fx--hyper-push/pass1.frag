// Hyper Push Transition - ported to AUREA GLSL from SkSL.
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
float angle;
float warpStrength;
float blurStrength;
float chromaShift;
float feather;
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









vec4 evalFeathered(vec2 p, float edgePx) {
  float bx = sk_smoothstep(0.0, edgePx, p.x) * sk_smoothstep(size.x, size.x - edgePx, p.x);
  float by = sk_smoothstep(0.0, edgePx, p.y) * sk_smoothstep(size.y, size.y - edgePx, p.y);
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
  float rad = radians(angle);
  vec2 dir = vec2(cos(rad), sin(rad));
  vec2 perp = vec2(-sin(rad), cos(rad));
  float span = max(abs(dir.x) * size.x + abs(dir.y) * size.y, 1.0);
  float minDim = max(min(size.x, size.y), 1.0);
  vec2 rel = coord - 0.5 * size;
  float uPerp = dot(rel, perp) / (0.5 * minDim);
  float ease = sk_pow(max(comp, 1e-5), 1.08);
  float bow = warpStrength * peak * 0.14 * (uPerp * uPerp - 0.35) * span;
  float alongRel = dot(rel, dir);
  float stretchDelta = alongRel * (1.0 / (1.0 + warpStrength * peak * 0.25) - 1.0);
  vec2 basePos = coord - dir * (ease * span * 1.15 + bow) + dir * stretchDelta;
  float blurLen = blurStrength * peak * span * 0.36;
  float chromaAmt = chromaShift * peak;
  float edgePx = max(2.0 + feather * peak * minDim * 0.14, 2.0);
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
    vec2 samplePos = basePos - dir * (s * 0.5 * blurLen);
    vec4 c = evalFeathered(samplePos, edgePx);
    accPremul += vec3(c.r * wR, c.g * wG, c.b * wB);
    accAlpha += vec3(c.a * wR, c.a * wG, c.a * wB);
    sumW += vec3(wR, wG, wB);
  }
  vec3 chPremul = accPremul / max(sumW, vec3(1e-5));
  vec3 chAlpha = accAlpha / max(sumW, vec3(1e-5));
  float rawA = max(max(chAlpha.r, chAlpha.g), chAlpha.b);
  float endFade = sk_smoothstep(1.0, 0.94, comp);
  float outA = clamp(rawA * endFade, 0.0, 1.0);
  vec3 outPremul = clamp(chPremul * endFade, vec3(0.0), vec3(outA));
  return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    angle = degrees(p_angle);
    warpStrength = p_warpStrength;
    blurStrength = p_blurStrength;
    chromaShift = p_chromaShift;
    feather = p_feather;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
