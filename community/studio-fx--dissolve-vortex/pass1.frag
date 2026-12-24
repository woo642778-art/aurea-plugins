// Vortex Dissolve - ported to AUREA GLSL from SkSL.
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
float swirlAngle;
float radius;
float zoomPull;
float smear;
float softness;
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
  float bx = sk_smoothstep(0.0, 2.0, p.x) * sk_smoothstep(size.x, size.x - 2.0, p.x);
  float by = sk_smoothstep(0.0, 2.0, p.y) * sk_smoothstep(size.y, size.y - 2.0, p.y);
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
  float diag = max(length(size), 1.0);
  vec2 delta = coord - ctr;
  float dist = length(delta);
  float rNorm = dist / (0.5 * diag);
  float falloff = sk_pow(max(1.0 - clamp(rNorm / max(radius, 0.1), 0.0, 1.0), 1e-5), 1.25);
  float twistBase = radians(swirlAngle) * falloff * sk_pow(max(comp, 1e-5), 0.85);
  float pullFactor = exp(zoomPull * 1.45 * comp * (0.35 + 0.65 * falloff));
  vec2 scaledDelta = delta * pullFactor;
  float smearSpan = smear * peak * clamp(abs(twistBase) * 0.22, 0.0, 0.95);
  vec4 acc = vec4(0.0);
  float wSum = 0.0;
  for (int i = 0; i < 7; i++) {
    float frac = (float(i) / 6.0) - 0.5;
    float w = 1.0 - abs(frac) * 0.9;
    float theta = twistBase + frac * smearSpan;
    float ct = cos(theta);
    float st = sin(theta);
    vec2 rotDelta = vec2(scaledDelta.x * ct - scaledDelta.y * st, scaledDelta.x * st + scaledDelta.y * ct);
    acc += evalSoft(ctr + rotDelta) * w;
    wSum += w;
  }
  vec4 avg = acc / max(wSum, 1e-5);
  float ang = (abs(delta.x) < 1e-4 && abs(delta.y) < 1e-4) ? 0.0 : atan(delta.y, delta.x);
  float spiralArm = 0.5 + 0.5 * sin(ang * 2.0 + rNorm * 5.2 - twistBase * 0.65);
  float fadeField = clamp((1.0 - clamp(rNorm * 0.72, 0.0, 1.0)) * 0.72 + spiralArm * 0.28, 0.0, 1.0);
  float soft = clamp(softness * 0.55, 0.02, 0.35);
  float thresh = comp * (1.0 + 2.0 * soft) - soft;
  float vortexAlpha = sk_smoothstep(thresh - soft, thresh + soft, fadeField);
  float outA = clamp(avg.a * vortexAlpha, 0.0, 1.0);
  vec3 outPremul = clamp(avg.rgb * vortexAlpha, vec3(0.0), vec3(outA));
  return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    center = p_center;
    swirlAngle = degrees(p_swirlAngle);
    radius = p_radius;
    zoomPull = p_zoomPull;
    smear = p_smear;
    softness = p_softness;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
