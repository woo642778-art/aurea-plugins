// Speckle Dissolve - ported to AUREA GLSL from SkSL.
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
float completion;
float speckleSize;
float detail;
float softness;
float aspect;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }








float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float hash21(vec2 p) {
  p = fract(p * vec2(127.1, 311.7));
  p += dot(p, p + 34.53);
  return fract(p.x * p.y);
}

vec2 hash22(vec2 p) {
  return vec2(hash21(p), hash21(p + vec2(19.31, 73.17)));
}

float vnoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  float a = hash21(i);
  float b = hash21(i + vec2(1.0, 0.0));
  float c = hash21(i + vec2(0.0, 1.0));
  float d = hash21(i + vec2(1.0, 1.0));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float worley(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  float minD = 4.0;
  for (int dy = -1; dy <= 1; dy++) {
    for (int dx = -1; dx <= 1; dx++) {
      vec2 nb = vec2(float(dx), float(dy));
      vec2 pt = nb + hash22(i + nb) - f;
      float d = dot(pt, pt);
      if (d < minD) {
        minD = d;
      }
    }
  }
  return clamp(sqrt(max(minD, 0.0)), 0.0, 1.0);
}

vec4 sk_main(vec2 coord) {
  float comp = clamp(completion, 0.0, 1.0);
  if (comp <= 0.001) {
    return sk_image(coord);
  }
  if (comp >= 0.999) {
    return vec4(0.0);
  }
  float px = max(pxu(), 0.001);
  float spPx = max(speckleSize * px, 1.5);
  float asp = clamp(aspect, -0.95, 0.95);
  float sx = asp >= 0.0 ? 1.0 + asp * 1.6 : 1.0 / (1.0 - asp * 1.6);
  float sy = asp >= 0.0 ? 1.0 / (1.0 + asp * 1.6) : 1.0 - asp * 1.6;
  vec2 p = vec2(coord.x / (spPx * sx), coord.y / (spPx * sy)) + vec2(seed * 7.31, seed * 13.17);
  float w0 = 1.0;
  float w1 = 0.55 * (0.3 + 0.7 * detail);
  float w2 = 0.35 * detail;
  float w3 = 0.25 * detail;
  float n0 = vnoise(p);
  float n1 = vnoise(p * 2.13 + vec2(11.3, 5.7));
  float n2 = vnoise(p * 4.47 + vec2(29.1, 17.9));
  float n3 = vnoise(p * 9.11 + vec2(43.7, 31.3));
  float fbmVal = (n0 * w0 + n1 * w1 + n2 * w2 + n3 * w3) / max(w0 + w1 + w2 + w3, 1e-5);
  float cellVal = 1.0 - worley(p * 1.65 + vec2(3.7, 8.9));
  float fineSpeck = hash21(floor(coord / max(px * 1.6, 1.0)) + vec2(seed * 5.3, seed * 19.1));
  float combined = fbmVal * 0.56 + cellVal * 0.3 + mix(0.5, fineSpeck, detail) * 0.14;
  float speckleField = clamp((combined - 0.5) * 1.55 + 0.5, 0.0, 1.0);
  float edge = clamp(softness * 0.45, 0.005, 0.25);
  float thresh = comp * (1.0 + 2.0 * edge) - edge;
  float mask = sk_smoothstep(thresh - edge, thresh + edge, speckleField);
  vec4 tex = vec4(sk_image(coord));
  float outA = clamp(tex.a * mask, 0.0, 1.0);
  vec3 outPremul = clamp(tex.rgb * mask, vec3(0.0), vec3(outA));
  return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    completion = p_completion;
    speckleSize = p_speckleSize;
    detail = p_detail;
    softness = p_softness;
    aspect = p_aspect;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
