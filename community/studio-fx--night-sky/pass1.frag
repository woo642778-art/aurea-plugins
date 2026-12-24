// Starry Night Sky - ported to AUREA GLSL from SkSL.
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
float time;
float starDensity;
float starBrightness;
float twinkle;
float nebulaStrength;
float seed;
float blendMode;
float opacity;
vec4 skyColor;
vec4 nebulaColor;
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












float hash21(vec2 p) {
  p = fract(p * vec2(127.1, 311.7));
  p += dot(p, p + 34.53);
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
  float amp = 0.5;
  for (int i = 0; i < 4; i++) {
    v += amp * vnoise(p);
    p = vec2(p.x * 1.65 - p.y * 1.15, p.x * 1.15 + p.y * 1.65) + vec2(17.3, 31.1);
    amp *= 0.5;
  }
  return v;
}
vec3 starTint(float t) {
  if (t < 0.28) return vec3(0.7, 0.85, 1.0);
  if (t < 0.62) return vec3(0.98, 0.99, 1.0);
  if (t < 0.84) return vec3(1.0, 0.92, 0.76);
  return vec3(1.0, 0.74, 0.48);
}
vec4 firstPicture(vec2 coord) {
  vec4 src = sk_image(coord);
  float a = float(src.a);
  vec3 rgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
  float minDim = max(min(size.x, size.y), 1.0);
  vec2 uv = coord / max(size, vec2(1.0));
  vec2 p = (coord - 0.5 * size) / minDim;
  vec2 sOff = vec2(seed * 1.73, seed * 2.41);
  vec3 baseSky = vec3(skyColor.rgb);
  float horizon = sk_pow(max(clamp(uv.y, 0.0, 1.0), 1e-5), 2.1);
  vec3 sky = mix(baseSky * 0.25, baseSky * 1.55 + vec3(0.03, 0.06, 0.13), horizon);
  vec2 gP = vec2(p.x * 0.84 + p.y * 0.54, -p.x * 0.54 + p.y * 0.84);
  float bandCenter = gP.y + 0.07 * sin(gP.x * 3.4 + seed);
  float bc1 = bandCenter / 0.24;
  float band = exp(-bc1 * bc1);
  float mwCloud = fbm(gP * 4.2 + sOff);
  float mwFine = fbm(gP * 10.5 - sOff * 0.6 + vec2(mwCloud * 1.4, -mwCloud));
  float bc2 = bandCenter / 0.1;
  float dustLane = sk_smoothstep(0.34, 0.68, fbm(gP * 6.2 + vec2(3.7, 9.1) + sOff)) * exp(-bc2 * bc2);
  float nebDensity = band * sk_smoothstep(0.24, 0.82, mwCloud * 0.65 + mwFine * 0.35) * (1.0 - dustLane * 0.72);
  vec3 nCol = mix(vec3(nebulaColor.rgb), vec3(0.84, 0.6, 0.76), sk_smoothstep(0.42, 0.78, mwFine) * 0.48);
  sky += nCol * nebDensity * nebulaStrength * 0.62;
  vec3 stars = vec3(0.0);
  vec2 gp1 = p * 13.0 + sOff;
  vec2 id1 = floor(gp1);
  vec2 f1 = fract(gp1);
  for (int j = -1; j <= 1; j++) {
    for (int i = -1; i <= 1; i++) {
      vec2 cell = id1 + vec2(float(i), float(j));
      float ch = hash21(cell + vec2(1.3, 7.9));
      if (ch < starDensity * 0.34) {
        vec2 off = vec2(hash21(cell + vec2(13.7, 2.1)), hash21(cell + vec2(5.9, 29.3))) * 0.76 + 0.12;
        vec2 dv = vec2(float(i), float(j)) + off - f1;
        float d = length(dv);
        float mag = 0.55 + 0.65 * hash21(cell + vec2(41.1, 17.3));
        float tw = mix(1.0, 0.58 + 0.42 * sin(time * (2.4 + 3.8 * hash21(cell + vec2(3.1, 19.7))) + ch * 62.83), twinkle);
        float core = exp(-d * d * 280.0) * 1.4 + exp(-d * 18.0) * 0.28;
        float spikeH = exp(-abs(dv.y) * 52.0) * exp(-abs(dv.x) * 7.0);
        float spikeV = exp(-abs(dv.x) * 52.0) * exp(-abs(dv.y) * 7.0);
        float spikes = (spikeH + spikeV) * 0.42 * mag;
        vec3 tint = starTint(hash21(cell + vec2(61.3, 11.7)));
        stars += tint * (core + spikes) * mag * tw;
      }
    }
  }
  vec2 gp2 = p * 34.0 + sOff * 1.9 + vec2(43.1, 19.7);
  vec2 id2 = floor(gp2);
  vec2 f2 = fract(gp2);
  float ch2 = hash21(id2 + vec2(8.3, 14.1));
  if (ch2 < starDensity * (0.28 + 0.26 * band)) {
    vec2 off2 = vec2(hash21(id2 + vec2(21.7, 3.3)), hash21(id2 + vec2(9.1, 37.9))) * 0.64 + 0.18;
    float d2 = length(f2 - off2);
    float mag2 = 0.35 + 0.55 * hash21(id2 + vec2(51.3, 7.7));
    float tw2 = mix(1.0, 0.55 + 0.45 * sin(time * (3.1 + 4.2 * ch2) + mag2 * 31.4), twinkle);
    float s2 = exp(-d2 * d2 * 125.0) * mag2 * tw2;
    stars += starTint(hash21(id2 + vec2(73.1, 23.9))) * s2;
  }
  vec2 gp3 = p * 76.0 + sOff * 3.1 + vec2(97.3, 61.9);
  vec2 id3 = floor(gp3);
  vec2 f3 = fract(gp3);
  float ch3 = hash21(id3 + vec2(4.7, 22.3));
  if (ch3 < starDensity * (0.22 + 0.5 * band)) {
    vec2 off3 = vec2(hash21(id3 + vec2(17.9, 6.1)), hash21(id3 + vec2(11.3, 43.7))) * 0.6 + 0.2;
    float d3 = length(f3 - off3);
    float mag3 = 0.18 + 0.42 * hash21(id3 + vec2(67.1, 13.3));
    float tw3 = mix(1.0, 0.6 + 0.4 * sin(time * (3.8 + 5.0 * ch3) + mag3 * 45.0), twinkle);
    float s3 = exp(-d3 * d3 * 80.0) * mag3 * tw3;
    stars += starTint(hash21(id3 + vec2(83.7, 31.1))) * s3 * 0.85;
  }
  vec3 skyTotal = clamp(sky + stars * starBrightness, 0.0, 1.0);
  if (blendMode < 0.5) {
    vec3 outRGB = mix(rgb, skyTotal, opacity);
    float outA = clamp(mix(a, 1.0, opacity), 0.0, 1.0);
    return vec4(clamp(outRGB, 0.0, 1.0) * outA, outA);
  }
  if (blendMode < 1.5) {
    vec3 fx = skyTotal * opacity;
    vec3 scr = vec3(1.0) - (vec3(1.0) - rgb) * (vec3(1.0) - fx);
    vec3 outP = clamp(scr * a + fx * (1.0 - a), 0.0, 1.0);
    float outA = clamp(max(a, max(outP.r, max(outP.g, outP.b))), 0.0, 1.0);
    outP = min(outP, vec3(outA));
    return vec4(outP, outA);
  }
  vec3 outPremul = clamp(vec3(src.rgb) + skyTotal * opacity, 0.0, 1.0);
  float outA = clamp(max(a, max(outPremul.r, max(outPremul.g, outPremul.b))), 0.0, 1.0);
  outPremul = min(outPremul, vec3(outA));
  return vec4(outPremul, outA);
}
vec4 wholePicture(vec2 coord) {
    vec4 c = vec4(firstPicture(coord));
    c *= sk_image(coord).a;
    return vec4(clamp(c.rgb, vec3(0.0), vec3(c.a)), c.a);
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    starDensity = p_starDensity;
    starBrightness = p_starBrightness;
    twinkle = p_twinkle;
    nebulaStrength = p_nebulaStrength;
    seed = p_seed;
    blendMode = p_blendMode;
    opacity = p_opacity;
    skyColor = p_skyColor;
    nebulaColor = p_nebulaColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
