// Procedural Moon - ported to AUREA GLSL from SkSL.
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
vec2 center;
float moonRadius;
float phase;
float craters;
float earthshine;
float glow;
float blendMode;
float opacity;
vec4 moonColor;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float hash31(vec3 p) {
  p = fract(p * vec3(0.1031, 0.1030, 0.0973));
  p += dot(p, p.yxz + 33.33);
  return fract((p.x + p.y) * p.z);
}
vec3 hash33(vec3 p) {
  float n1 = hash31(p);
  float n2 = hash31(p + vec3(17.1, 31.7, 53.3));
  float n3 = hash31(p + vec3(43.9, 11.3, 29.7));
  return vec3(n1, n2, n3);
}
float vnoise3(vec3 p) {
  vec3 i = floor(p);
  vec3 f = fract(p);
  vec3 u = f * f * (3.0 - 2.0 * f);
  float n000 = hash31(i + vec3(0.0, 0.0, 0.0));
  float n100 = hash31(i + vec3(1.0, 0.0, 0.0));
  float n010 = hash31(i + vec3(0.0, 1.0, 0.0));
  float n110 = hash31(i + vec3(1.0, 1.0, 0.0));
  float n001 = hash31(i + vec3(0.0, 0.0, 1.0));
  float n101 = hash31(i + vec3(1.0, 0.0, 1.0));
  float n011 = hash31(i + vec3(0.0, 1.0, 1.0));
  float n111 = hash31(i + vec3(1.0, 1.0, 1.0));
  float nx00 = mix(n000, n100, u.x);
  float nx10 = mix(n010, n110, u.x);
  float nx01 = mix(n001, n101, u.x);
  float nx11 = mix(n011, n111, u.x);
  return mix(mix(nx00, nx10, u.y), mix(nx01, nx11, u.y), u.z);
}
float fbm3(vec3 p) {
  float v = 0.0;
  float amp = 0.5;
  for (int i = 0; i < 4; i++) {
    v += amp * vnoise3(p);
    p = p * 2.07 + vec3(13.1, 27.3, 19.7);
    amp *= 0.5;
  }
  return v;
}
vec4 craterField(vec3 pos, float scale) {
  vec3 sp = pos * scale;
  vec3 ip = floor(sp);
  vec3 fp = fract(sp);
  vec3 grad = vec3(0.0);
  float rimAcc = 0.0;
  for (int z = -1; z <= 1; z++) {
    for (int y = -1; y <= 1; y++) {
      for (int x = -1; x <= 1; x++) {
        vec3 g = vec3(float(x), float(y), float(z));
        vec3 cell = ip + g;
        float prob = hash31(cell + vec3(7.1, 13.7, 23.3));
        if (prob > 0.32) {
          vec3 o = hash33(cell) * 0.72 + 0.14;
          vec3 vec = fp - (g + o);
          float d = length(vec);
          float cr = 0.22 + 0.26 * hash31(cell + vec3(41.2, 5.9, 17.4));
          float u = d / max(cr, 0.05);
          if (u < 1.35) {
            vec3 dir = vec / max(d, 1e-4);
            float bowlSlope = u < 0.85 ? (u / 0.85) * 0.72 : 0.0;
            float rimArg = (u - 0.92) / 0.17;
            float rimGauss = exp(-rimArg * rimArg);
            float rimSlope = -0.35 * rimArg * rimGauss;
            grad += dir * (bowlSlope + rimSlope);
            rimAcc += rimGauss * 0.35;
          }
        }
      }
    }
  }
  return vec4(grad, rimAcc);
}
vec4 sk_main(vec2 coord) {
  vec4 src = sk_image(coord);
  float a = float(src.a);
  vec3 rgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
  float minDim = max(min(size.x, size.y), 1.0);
  float R = max(moonRadius * minDim, 2.0);
  vec2 p = (coord - center * size) / R;
  float r2 = dot(p, p);
  float r = sqrt(max(r2, 0.0));
  float aa = 1.5 / R;
  float diskMask = sk_smoothstep(1.0 + aa, 1.0 - aa, r);
  float rad = radians(phase);
  vec3 sunDir = normalize(vec3(sin(rad), -0.16 * cos(rad), cos(rad)));
  vec3 moonSurf = vec3(0.0);
  if (r < 1.0 + aa) {
    vec3 N = vec3(p.x, p.y, sqrt(max(1.0 - min(r2, 0.9999), 0.0)));
    vec3 warp = vec3(fbm3(N * 2.4 + vec3(3.1, 1.7, -2.2)), fbm3(N * 2.4 + vec3(-1.9, 4.3, 2.8)), fbm3(N * 2.4 + vec3(2.2, -3.5, 1.4)));
    float mareNoise = fbm3(N * 1.9 + warp * 0.55 + vec3(1.2, -0.9, 2.5));
    float mareMask = sk_smoothstep(0.45, 0.61, mareNoise);
    float detail = fbm3(N * 9.5 + vec3(5.3, -2.7, 4.1));
    float grit = fbm3(N * 24.0 + vec3(-3.1, 6.4, 2.2));
    vec4 cLarge = craterField(N, 4.2);
    vec4 cMed = craterField(N, 9.8);
    vec3 cGrad = (cLarge.xyz * 0.65 + cMed.xyz * 0.42) * craters;
    cGrad = cGrad - N * dot(cGrad, N);
    vec3 npRaw = N + cGrad * 0.52 + vec3(grit - 0.5, detail - 0.5, 0.0) * 0.14;
    float npLen = length(npRaw);
    vec3 Npert = npLen > 1e-4 ? npRaw / npLen : N;
    float baseAlbedo = mix(0.84, 0.34, mareMask);
    baseAlbedo *= 0.8 + 0.32 * detail + 0.12 * (grit - 0.5);
    baseAlbedo += (cLarge.w * 0.22 + cMed.w * 0.14) * craters;
    vec3 albedo = vec3(baseAlbedo) * mix(vec3(1.01, 0.99, 0.96), vec3(0.86, 0.89, 0.95), mareMask);
    float macroNdl = dot(N, sunDir);
    float detailNdl = max(dot(Npert, sunDir), 0.0);
    float ndv = max(N.z, 0.06);
    float lommel = detailNdl / max(detailNdl + ndv * 0.55, 0.08);
    float lit = mix(detailNdl, lommel, 0.58) * sk_smoothstep(-0.07, 0.11, macroNdl);
    vec3 nightSide = albedo * earthshine * vec3(0.72, 0.82, 1.0);
    moonSurf = clamp(albedo * vec3(moonColor.rgb) * (lit * 1.2) + nightSide, 0.0, 1.0);
  }
  float distOut = max(r - 1.0, 0.0);
  vec2 pDir = r > 1e-4 ? p / r : vec2(0.0, 0.0);
  float sunRim = clamp(dot(pDir, sunDir.xy) * 0.5 + 0.5, 0.0, 1.0);
  float glowSide = mix(sunRim, 1.0, clamp(sunDir.z * 0.5 + 0.5, 0.0, 1.0));
  float glowEnv = (exp(-distOut * 4.8) * 0.62 + exp(-distOut * 1.65) * 0.38) * glow * (0.28 + 0.72 * glowSide);
  vec3 glowCol = vec3(moonColor.rgb) * glowEnv * (1.0 - diskMask * 0.85);
  vec3 moonAll = clamp(moonSurf * diskMask + glowCol, 0.0, 1.0);
  if (blendMode < 0.5) {
    vec3 addFX = moonAll * opacity;
    vec3 scr = vec3(1.0) - (vec3(1.0) - rgb) * (vec3(1.0) - addFX);
    vec3 outP = clamp(scr * a + addFX * (1.0 - a), 0.0, 1.0);
    float outA = clamp(max(a, max(diskMask * opacity, max(outP.r, max(outP.g, outP.b)))), 0.0, 1.0);
    outP = min(outP, vec3(outA));
    return vec4(outP, outA);
  }
  if (blendMode < 1.5) {
    float mA = clamp(diskMask * opacity, 0.0, 1.0);
    vec3 baseBlend = mix(rgb, moonSurf, mA);
    vec3 outP = clamp(baseBlend * max(a, mA) + glowCol * opacity, 0.0, 1.0);
    float outA = clamp(max(max(a, mA), max(outP.r, max(outP.g, outP.b))), 0.0, 1.0);
    outP = min(outP, vec3(outA));
    return vec4(outP, outA);
  }
  vec3 outPremul = clamp(vec3(src.rgb) + moonAll * opacity, 0.0, 1.0);
  float outA = clamp(max(a, max(outPremul.r, max(outPremul.g, outPremul.b))), 0.0, 1.0);
  outPremul = min(outPremul, vec3(outA));
  return vec4(outPremul, outA);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    center = p_center;
    moonRadius = p_moonRadius;
    phase = degrees(p_phase);
    craters = p_craters;
    earthshine = p_earthshine;
    glow = p_glow;
    blendMode = p_blendMode;
    opacity = p_opacity;
    moonColor = p_moonColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
