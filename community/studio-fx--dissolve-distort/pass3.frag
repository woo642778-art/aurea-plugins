// Distort Dissolve - ported to AUREA GLSL from SkSL.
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
vec4 sk_smoothLens(vec2 p) { return textureLod(t0_smoothLens, p / aurea.region.zw, 0.0); }
vec2 size;
float completion;
float warpAmount;
float lensSmoothness;
float rotateWarp;
float softness;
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
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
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

float fbm(vec2 p) {
  float v = 0.0;
  float amp = 0.55;
  for (int i = 0; i < 3; i++) {
    v += amp * vnoise(p);
    p = p * 2.03 + vec2(17.1, 31.7);
    amp *= 0.5;
  }
  return v / 0.9625;
}

float lensLum(vec2 p, vec2 maxP) {
  return float(sk_smoothLens(clamp(p, vec2(0.5), maxP)).r);
}

vec4 evalReflect(vec2 p, vec2 s) {
  vec2 safeS = max(s, vec2(1.0));
  vec2 maxP = max(safeS - 0.5, vec2(0.5));
  vec2 u = p / safeS;
  vec2 m = 1.0 - abs(mod(u, 2.0) - 1.0);
  return vec4(sk_image(clamp(m * safeS, vec2(0.5), maxP)));
}

vec4 wholePicture(vec2 coord) {
  float comp = clamp(completion, 0.0, 1.0);
  if (comp <= 0.001) {
    return sk_image(coord);
  }
  if (comp >= 0.999) {
    return vec4(0.0);
  }
  vec2 maxP = max(size - 0.5, vec2(0.5));
  float peak = sin(comp * 3.14159265);
  float px = max(pxu(), 0.001);
  float d = max((2.0 + lensSmoothness * 0.35) * px, 1.0);
  float lC = lensLum(coord, maxP);
  float lTL = lensLum(coord + vec2(-d, -d), maxP);
  float lTC = lensLum(coord + vec2(0.0, -d), maxP);
  float lTR = lensLum(coord + vec2(d, -d), maxP);
  float lML = lensLum(coord + vec2(-d, 0.0), maxP);
  float lMR = lensLum(coord + vec2(d, 0.0), maxP);
  float lBL = lensLum(coord + vec2(-d, d), maxP);
  float lBC = lensLum(coord + vec2(0.0, d), maxP);
  float lBR = lensLum(coord + vec2(d, d), maxP);
  float gx = (lTR + 2.0 * lMR + lBR - lTL - 2.0 * lML - lBL) * 0.25;
  float gy = (lBL + 2.0 * lBC + lBR - lTL - 2.0 * lTC - lTR) * 0.25;
  vec2 lumGrad = vec2(gx, gy) * 2.8;
  float minDim = max(min(size.x, size.y), 1.0);
  vec2 uv = coord / minDim;
  vec2 sOff = vec2(seed * 3.17, seed * 7.41);
  float n1 = fbm(uv * 3.6 + sOff);
  float n2 = fbm(uv * 3.6 + sOff + vec2(5.2, 1.3));
  vec2 flowVec = vec2(n1 - 0.5, n2 - 0.5) * 1.8;
  vec2 rawDisp = lumGrad + flowVec;
  float rotRad = radians(rotateWarp);
  float cr = cos(rotRad);
  float sr = sin(rotRad);
  vec2 disp = vec2(rawDisp.x * cr - rawDisp.y * sr, rawDisp.x * sr + rawDisp.y * cr);
  float warpPx = warpAmount * peak * 115.0 * px;
  vec2 mainPos = coord + disp * warpPx;
  vec2 caOff = disp * warpPx * 0.1;
  vec4 cR = evalReflect(mainPos + caOff, size);
  vec4 cG = evalReflect(mainPos, size);
  vec4 cB = evalReflect(mainPos - caOff, size);
  float a = max(max(cR.a, cG.a), cB.a);
  vec3 premul = vec3(cR.r, cG.g, cB.b);
  vec3 rgb = a > 1e-4 ? clamp(premul / a, 0.0, 1.0) : vec3(0.0);
  float dissolveField = clamp(0.5 + (n1 - 0.5) * 1.9 + (lC - 0.45) * 0.35, 0.0, 1.0);
  float edge = clamp(softness * 0.75, 0.03, 0.4);
  float thresh = comp * (1.0 + 2.0 * edge) - edge;
  float wipeMask = sk_smoothstep(thresh - edge, thresh + edge, dissolveField);
  float mask = mix(1.0 - comp, wipeMask, 0.7) * sk_smoothstep(1.0, 0.95, comp);
  float outA = clamp(a * mask, 0.0, 1.0);
  return vec4(vec3(rgb * outA), float(outA));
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
    warpAmount = p_warpAmount;
    lensSmoothness = p_lensSmoothness;
    rotateWarp = degrees(p_rotateWarp);
    softness = p_softness;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
