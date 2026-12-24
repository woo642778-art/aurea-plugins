// Diffuse Dissolve - ported to AUREA GLSL from SkSL.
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
float maxRadius;
float anisotropy;
float angle;
float grainSize;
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
  p = fract(p * vec2(234.34, 435.345));
  p += dot(p, p + 34.23);
  return fract(p.x * p.y);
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
  float grainPx = max(grainSize * max(pxu(), 0.001), 1.0);
  vec2 gid = floor(coord / grainPx);
  vec2 key = gid + vec2(seed * 13.37, seed * 7.91);
  float hAng = hash21(key);
  float hRad = hash21(key + vec2(41.1, 17.3));
  float hDrop = hash21(key + vec2(83.7, 59.2));
  float a = hAng * 6.2831853;
  float r = sqrt(max(hRad, 0.0));
  float aniso = clamp(anisotropy, -0.95, 0.95);
  float sx = aniso >= 0.0 ? 1.0 + aniso * 1.4 : 1.0 / (1.0 - aniso * 1.4);
  float sy = aniso >= 0.0 ? 1.0 / (1.0 + aniso * 1.4) : 1.0 - aniso * 1.4;
  vec2 localOff = vec2(cos(a) * sx, sin(a) * sy) * r;
  float radAngle = radians(angle);
  float ca = cos(radAngle);
  float sa = sin(radAngle);
  vec2 rotOff = vec2(localOff.x * ca - localOff.y * sa, localOff.x * sa + localOff.y * ca);
  float spread = maxRadius * max(pxu(), 0.001) * (0.35 * comp + 0.65 * peak);
  vec2 srcPos = coord + rotOff * spread;
  if (srcPos.x < 0.0 || srcPos.y < 0.0 || srcPos.x >= size.x || srcPos.y >= size.y) {
    return vec4(0.0);
  }
  vec4 tex = vec4(sk_image(srcPos));
  float dropField = clamp(hDrop * 0.78 + (1.0 - r) * 0.22, 0.0, 1.0);
  float edge = 0.02;
  float thresh = comp * (1.0 + 2.0 * edge) - edge;
  float keep = sk_smoothstep(thresh - edge, thresh + edge, dropField);
  float outA = clamp(tex.a * keep, 0.0, 1.0);
  vec3 outPremul = clamp(tex.rgb * keep, vec3(0.0), vec3(outA));
  return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    maxRadius = p_maxRadius;
    anisotropy = p_anisotropy;
    angle = degrees(p_angle);
    grainSize = p_grainSize;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
