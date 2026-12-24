// Bubble Dissolve - ported to AUREA GLSL from SkSL.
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
float bubbleScale;
float refraction;
float iridescence;
float stagger;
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
  p += dot(p, p + 34.5);
  return fract(p.x * p.y);
}

vec2 hash22(vec2 p) {
  float h1 = hash21(p);
  float h2 = hash21(p + vec2(19.19, 73.73));
  return vec2(h1, h2);
}

vec3 thinFilm(float t) {
  vec3 ph = vec3(0.0, 2.094395, 4.18879);
  return 0.5 + 0.5 * cos(6.2831853 * t + ph);
}

vec4 wholePicture(vec2 coord) {
  float comp = clamp(completion, 0.0, 1.0);
  if (comp <= 0.001) {
    return sk_image(coord);
  }
  if (comp >= 0.999) {
    return vec4(0.0);
  }
  float cellPx = max((150.0 * max(pxu(), 0.001)) / max(bubbleScale, 0.1), 6.0);
  vec2 refractOffset = vec2(0.0);
  vec3 iridAccum = vec3(0.0);
  float specAccum = 0.0;
  float rimAlpha = 0.0;
  float poppedHole = 0.0;
  float compPow = sk_pow(max(comp, 1e-5), 2.6);
  for (int layer = 0; layer < 2; layer++) {
    float scaleMul = layer == 0 ? 1.0 : 0.65;
    float curCellPx = cellPx * scaleMul;
    vec2 layerShift = layer == 0 ? vec2(0.0) : vec2(37.3, 19.7);
    vec2 g = coord / curCellPx + layerShift;
    vec2 gid = floor(g);
    for (int dy = -1; dy <= 1; dy++) {
      for (int dx = -1; dx <= 1; dx++) {
        vec2 cid = gid + vec2(float(dx), float(dy));
        vec2 seedKey = cid + vec2(seed * 3.17 + float(layer) * 41.3, seed * 5.71);
        vec2 jitter = hash22(seedKey);
        vec2 bCenter = cid + vec2(0.18) + jitter * 0.64;
        float order = hash21(seedKey + vec2(11.3, 29.7));
        float sizeVar = 0.78 + 0.30 * hash21(seedKey + vec2(53.1, 7.9));
        float st = clamp(stagger, 0.0, 0.85);
        float lt = clamp((comp - order * st) / max(1.0 - st, 0.05), 0.0, 1.0);
        if (lt <= 0.001) {
          continue;
        }
        vec2 dVec = g - bCenter;
        float dist = length(dVec);
        float popStart = 0.52;
        if (lt < popStart) {
          float grow = sin((lt / popStart) * 1.5707963);
          float bRad = 0.58 * sizeVar * grow;
          if (dist < bRad && bRad > 0.01) {
            float rn = dist / bRad;
            float z = sqrt(max(1.0 - rn * rn, 0.0));
            vec2 nXY = dVec / max(bRad, 1e-4);
            vec3 N = vec3(nXY.x, nXY.y, z);
            float rimFade = sk_smoothstep(1.0, 0.86, rn);
            refractOffset -= nXY * (1.0 - z * 0.65) * bRad * curCellPx * refraction * 0.62 * rimFade;
            float fresnel = sk_pow(max(1.0 - z, 1e-5), 2.1);
            float filmPhase = fresnel * 1.65 + order * 2.0 + (nXY.x - nXY.y) * 0.35;
            iridAccum += thinFilm(filmPhase) * fresnel * iridescence * 0.9 * rimFade;
            vec3 L = vec3(-0.48, -0.58, 0.658);
            vec3 Hraw = L + vec3(0.0, 0.0, 1.0);
            vec3 H = Hraw / max(length(Hraw), 1e-5);
            float sp = sk_pow(max(dot(N, H), 1e-5), 32.0) * 1.2;
            float sp2 = sk_pow(max(dot(N, vec3(0.45, 0.55, 0.703)), 1e-5), 14.0) * 0.25;
            specAccum += (sp + sp2) * rimFade;
            rimAlpha = max(rimAlpha, fresnel * 0.5 * rimFade);
          }
        } else {
          float popT = (lt - popStart) / max(1.0 - popStart, 0.01);
          float holeR = (0.10 + 0.24 * popT + 1.02 * popT * popT * compPow) * sizeVar;
          float aa = max(1.6 / curCellPx, 0.015);
          float hole = 1.0 - sk_smoothstep(holeR - aa, holeR + aa, dist);
          poppedHole = max(poppedHole, hole);
          float ringW = 0.075 * (1.0 - popT * 0.65);
          float ring = sk_smoothstep(holeR + ringW, holeR, dist) * sk_smoothstep(holeR - ringW * 0.6, holeR, dist);
          float ringFade = (1.0 - popT * 0.65) * sk_smoothstep(1.0, 0.9, comp);
          iridAccum += thinFilm(order * 2.3 + dist * 1.4) * ring * iridescence * 0.95 * ringFade;
          specAccum += ring * 0.5 * ringFade;
          rimAlpha = max(rimAlpha, ring * 0.6 * ringFade);
        }
      }
    }
  }
  vec2 srcPos = coord + refractOffset;
  vec4 tex = vec4(sk_image(clamp(srcPos, vec2(0.5), size - 0.5)));
  float baseA = tex.a * (1.0 - poppedHole) * sk_smoothstep(1.0, 0.94, comp);
  vec3 baseRgb = tex.a > 1e-4 ? tex.rgb / tex.a : vec3(0.0);
  float finalA = clamp(max(baseA, rimAlpha * tex.a * sk_smoothstep(1.0, 0.94, comp)), 0.0, 1.0);
  vec3 premul = baseRgb * baseA + (iridAccum + vec3(specAccum)) * clamp(baseA + rimAlpha * 0.65, 0.0, 1.0);
  premul = clamp(premul, vec3(0.0), vec3(finalA));
  return vec4(vec3(premul), float(finalA));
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
    bubbleScale = p_bubbleScale;
    refraction = p_refraction;
    iridescence = p_iridescence;
    stagger = p_stagger;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
