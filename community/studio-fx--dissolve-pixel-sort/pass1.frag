// Pixel Sort Dissolve - ported to AUREA GLSL from SkSL.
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
float angle;
float sortLength;
float threshold;
float stripeWidth;
float invert;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float hash11(float p) {
  p = fract(p * 0.1031);
  p *= p + 33.33;
  p *= p + p;
  return fract(p);
}

float lumaOf(vec4 c) {
  vec3 rgb = c.a > 1e-4 ? c.rgb / c.a : vec3(0.0);
  return dot(rgb, vec3(0.299, 0.587, 0.114));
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
  float px = max(pxu(), 0.001);
  float rad = radians(angle);
  vec2 axisDir = vec2(cos(rad), sin(rad));
  vec2 perpDir = vec2(-sin(rad), cos(rad));
  float stripePx = max(stripeWidth * px, 1.5);
  float perpCoord = dot(coord, perpDir);
  float alongCoord = dot(coord, axisDir);
  float stripeId = floor(perpCoord / stripePx);
  float stripeCenterPerp = (stripeId + 0.5) * stripePx;
  vec2 sortOrigin = axisDir * alongCoord + perpDir * mix(perpCoord, stripeCenterPerp, clamp(comp * 2.2, 0.0, 1.0));
  float sLenRand = hash11(stripeId + seed * 13.7 + 1.3);
  float sDropRand = hash11(stripeId * 1.73 + seed * 29.3 + 5.7);
  float sFineRand = hash11(stripeId * 3.11 + floor(dot(coord, axisDir) / max(stripePx * 14.0, 8.0)) * 7.1 + seed);
  vec2 uvNorm = coord / max(size, vec2(1.0)) - 0.5;
  float alongNorm = clamp(dot(uvNorm, axisDir) + 0.5, 0.0, 1.0);
  float dissolveVal = clamp(sDropRand * 0.66 + alongNorm * 0.22 + sFineRand * 0.12, 0.0, 1.0);
  float edge = 0.035;
  float thresh = comp * (1.0 + 2.0 * edge) - edge;
  float keep = sk_smoothstep(thresh - edge, thresh + edge, dissolveVal);
  if (keep <= 1e-4) {
    return vec4(0.0);
  }
  float maxDist = sortLength * px * 320.0 * (0.35 * comp + 0.65 * peak) * (0.45 + 0.9 * sLenRand);
  vec4 baseCol = vec4(sk_image(coord));
  float baseKey = invert > 0.5 ? 1.0 - lumaOf(baseCol) : lumaOf(baseCol);
  float bestScore = baseKey * sk_smoothstep(threshold - 0.06, threshold + 0.06, baseKey);
  vec4 bestCol = baseCol;
  float sortedHit = 0.0;
  for (int i = 1; i < 24; i++) {
    float frac = float(i) / 23.0;
    vec2 sPos = sortOrigin - axisDir * (frac * maxDist);
    if (sPos.x < 0.0 || sPos.y < 0.0 || sPos.x >= size.x || sPos.y >= size.y) {
      continue;
    }
    vec4 sc = vec4(sk_image(sPos));
    if (sc.a <= 1e-3) {
      continue;
    }
    float k = invert > 0.5 ? 1.0 - lumaOf(sc) : lumaOf(sc);
    float qual = sk_smoothstep(threshold - 0.06, threshold + 0.06, k);
    float score = k * qual * (1.0 - 0.14 * frac);
    if (score > bestScore && qual > 0.05) {
      bestScore = score;
      bestCol = sc;
      sortedHit = qual;
    }
  }
  vec4 res = mix(baseCol, bestCol, sortedHit * clamp(comp * 2.2, 0.0, 1.0));
  float outA = clamp(res.a * keep, 0.0, 1.0);
  vec3 outPremul = clamp(res.rgb * keep, vec3(0.0), vec3(outA));
  return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    angle = degrees(p_angle);
    sortLength = p_sortLength;
    threshold = p_threshold;
    stripeWidth = p_stripeWidth;
    invert = p_invert;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
