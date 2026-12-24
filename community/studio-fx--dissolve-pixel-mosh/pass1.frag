// Pixel Mosh Dissolve - ported to AUREA GLSL from SkSL.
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
float blockSize;
float moshDistance;
float chaos;
float smear;
float seed;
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









float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float hash21(vec2 p) {
  p = fract(p * vec2(127.1, 311.7));
  p += dot(p, p + 41.23);
  return fract(p.x * p.y);
}

float sampleLum(vec2 p) {
  vec4 c = vec4(sk_image(clamp(p, vec2(0.5), size - 0.5)));
  return dot(c.rgb, vec3(0.299, 0.587, 0.114));
}

vec4 wholePicture(vec2 coord) {
  float comp = clamp(completion, 0.0, 1.0);
  if (comp <= 0.001) {
    return sk_image(coord);
  }
  if (comp >= 0.999) {
    return vec4(0.0);
  }
  float px = max(pxu(), 0.001);
  float blkPx = max(blockSize * px, 4.0);
  vec2 blkId = floor(coord / blkPx);
  vec2 superId = floor(blkId * 0.5);
  vec2 blkCenter = (blkId + 0.5) * blkPx;
  float hCluster = hash21(superId + vec2(seed * 7.13, seed * 3.71));
  float hCell = hash21(blkId + vec2(seed * 13.7, seed * 9.19));
  float dropField = clamp(hCluster * 0.62 + hCell * 0.38, 0.0, 1.0);
  float edge = 0.015;
  float thresh = comp * (1.0 + 2.0 * edge) - edge;
  float keep = sk_smoothstep(thresh - edge, thresh + edge, dropField);
  if (keep <= 1e-4) {
    return vec4(0.0);
  }
  float lL = sampleLum(blkCenter - vec2(blkPx, 0.0));
  float lR = sampleLum(blkCenter + vec2(blkPx, 0.0));
  float lU = sampleLum(blkCenter - vec2(0.0, blkPx));
  float lD = sampleLum(blkCenter + vec2(0.0, blkPx));
  vec2 grad = vec2(lR - lL, lD - lU);
  float gradLen = length(grad);
  vec2 gradDir = gradLen > 1e-4 ? grad / gradLen : vec2(1.0, 0.0);
  float randAng = hash21(blkId + vec2(seed * 19.3 + 4.1, seed * 11.7)) * 6.2831853;
  float randMag = 0.4 + 0.85 * hash21(blkId + vec2(seed * 5.3, seed * 29.1));
  vec2 randDir = vec2(cos(randAng), sin(randAng));
  vec2 mvRaw = mix(gradDir * (0.4 + gradLen * 2.4), randDir * randMag, clamp(chaos, 0.0, 1.0));
  float mvLen = max(length(mvRaw), 1e-4);
  vec2 mvDir = mvRaw / mvLen;
  float moshPx = moshDistance * px * 220.0 * sk_pow(max(comp, 1e-5), 0.85) * min(mvLen, 1.6);
  vec2 localInBlk = coord - blkCenter;
  float alongProj = dot(localInBlk, mvDir);
  vec2 perpPart = localInBlk - mvDir * alongProj;
  float freezeFactor = smear * clamp(comp * 1.4, 0.0, 1.0);
  vec2 warpedLocal = perpPart + mvDir * (alongProj * (1.0 - 0.72 * freezeFactor));
  vec2 baseSample = blkCenter + warpedLocal - mvDir * moshPx;
  vec4 c0 = vec4(sk_image(clamp(baseSample, vec2(0.5), size - 0.5)));
  vec4 c1 = vec4(sk_image(clamp(baseSample + mvDir * (moshPx * 0.35), vec2(0.5), size - 0.5)));
  vec4 c2 = vec4(sk_image(clamp(baseSample + mvDir * (moshPx * 0.68), vec2(0.5), size - 0.5)));
  vec4 smeared = (c0 * 0.58 + c1 * 0.28 + c2 * 0.14);
  vec4 res = mix(c0, smeared, smear * clamp(comp * 1.6, 0.0, 1.0));
  float outA = clamp(res.a * keep, 0.0, 1.0);
  vec3 outPremul = clamp(res.rgb * keep, vec3(0.0), vec3(outA));
  return vec4(vec3(outPremul), float(outA));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    blockSize = p_blockSize;
    moshDistance = p_moshDistance;
    chaos = p_chaos;
    smear = p_smear;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
