// Tile Dissolve - ported to AUREA GLSL from SkSL.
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
float tileCount;
float aspect;
float stagger;
float scatter;
float spin;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float hash21(vec2 p) {
  p = fract(p * vec2(127.1, 311.7));
  p += dot(p, p + 37.21);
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
  float cols = max(floor(tileCount + 0.5), 2.0);
  float cw = max(size.x / cols, 2.0);
  float ch = max(cw / max(aspect, 0.25), 2.0);
  vec2 tileSize = vec2(cw, ch);
  vec2 halfTile = 0.5 * tileSize;
  vec2 baseCell = floor(coord / tileSize);
  float st = clamp(stagger, 0.0, 0.85);
  float spinRad = radians(spin);
  float bestZ = -1.0;
  float bestMask = 0.0;
  float bestEase = 0.0;
  vec2 bestSrc = coord;
  vec2 bestU = vec2(0.0);
  for (int dy = -1; dy <= 1; dy++) {
    for (int dx = -1; dx <= 1; dx++) {
      vec2 cid = baseCell + vec2(float(dx), float(dy));
      if (cid.x < 0.0 || cid.y < 0.0 || cid.x * cw >= size.x || cid.y * ch >= size.y) {
        continue;
      }
      vec2 key = cid + vec2(seed * 7.13, seed * 13.37);
      float order = hash21(key);
      float lt = clamp((comp - order * st) / max(1.0 - st, 0.05), 0.0, 1.0);
      if (lt >= 0.995) {
        continue;
      }
      float ease = lt * lt * (3.0 - 2.0 * lt);
      float sc = max(1.0 - ease, 0.001);
      float spinDir = hash21(key + vec2(19.1, 3.7)) * 2.0 - 1.0;
      float scAng = hash21(key + vec2(41.3, 17.9)) * 6.2831853;
      float scMag = 0.35 + 0.65 * hash21(key + vec2(67.7, 29.1));
      float zPri = hash21(key + vec2(83.3, 53.9)) + (1.0 - ease) * 0.5;
      vec2 homeCenter = (cid + 0.5) * tileSize;
      vec2 disp = vec2(cos(scAng) * cw, sin(scAng) * ch) * (0.62 * scMag * scatter * ease);
      vec2 curCenter = homeCenter + disp;
      float rot = spinDir * spinRad * ease;
      float cr = cos(rot);
      float sr = sin(rot);
      vec2 rel = coord - curCenter;
      vec2 local = vec2(rel.x * cr + rel.y * sr, -rel.x * sr + rel.y * cr) / sc;
      vec2 u = local / max(halfTile, vec2(1.0));
      float mask = 0.0;
      if (lt <= 0.002) {
        if (abs(u.x) <= 1.0 && abs(u.y) <= 1.0) {
          mask = 1.0;
        }
      } else {
        vec2 aa = vec2(1.35) / max(halfTile * sc, vec2(1.0));
        float mx = 1.0 - sk_smoothstep(1.0 - aa.x, 1.0 + aa.x, abs(u.x));
        float my = 1.0 - sk_smoothstep(1.0 - aa.y, 1.0 + aa.y, abs(u.y));
        mask = mx * my;
      }
      if (mask > 0.001 && zPri > bestZ) {
        bestZ = zPri;
        bestMask = mask;
        bestEase = ease;
        bestSrc = homeCenter + clamp(local, -halfTile, halfTile);
        bestU = u;
      }
    }
  }
  if (bestMask <= 0.001) {
    return vec4(0.0);
  }
  vec4 tex = vec4(sk_image(clamp(bestSrc, vec2(0.5), size - 0.5)));
  float a = tex.a;
  vec3 rgb = a > 1e-4 ? tex.rgb / a : vec3(0.0);
  float bevel = sk_smoothstep(0.84, 0.99, max(abs(bestU.x), abs(bestU.y))) * bestEase;
  float edgeLight = (bestU.x + bestU.y < 0.0 ? 0.16 : -0.18) * bevel;
  rgb = clamp(rgb + vec3(edgeLight), 0.0, 1.0);
  float fade = sk_smoothstep(1.0, 0.85, bestEase);
  float outA = clamp(a * bestMask * fade, 0.0, 1.0);
  return vec4(vec3(rgb * outA), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    tileCount = p_tileCount;
    aspect = p_aspect;
    stagger = p_stagger;
    scatter = p_scatter;
    spin = degrees(p_spin);
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
