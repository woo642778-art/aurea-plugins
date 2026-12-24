// Optical Glare - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 screen;
vec4 sk_hi(vec2 p) { return textureLod(t0_hi, p / aurea.region.zw, 0.0); }
vec2 size;
float time;
float rayCount;
float rayLength;
float rayAngle;
float ringStrength;
float shimmer;
float pxu() { return max(min(screen.z, screen.w), 1.0) * 4.0 / 1080.0; }
vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  int rays = rayCount < 0.5 ? 4 : (rayCount < 1.5 ? 6 : 8);
  float baseAng = radians(rayAngle);
  float lenPx = rayLength * pxu() * 0.25;
  vec3 streakAcc = vec3(0.0);
  float streakW = 0.0;
  for (int r = 0; r < 8; r++) {
    if (r >= rays) break;
    float rf = float(r);
    float ang = baseAng + 6.2831853 * rf / float(rays);
    float shimWave = sin(time * 4.2 + rf * 2.13 + dot(coord, vec2(0.017, 0.023)));
    float shimAmp = mix(1.0, 0.65 + 0.55 * (0.5 + 0.5 * shimWave), shimmer);
    vec2 dir = vec2(cos(ang), sin(ang));
    for (int k = 1; k <= 6; k++) {
      float frac = float(k) / 6.0;
      float dist = frac * lenPx;
      float fall = exp(-2.2 * frac) * (1.0 - 0.5 * frac);
      vec3 tap = vec3(sk_hi(clamp(coord + dir * dist, lo, hiB)).rgb);
      vec3 tint = mix(vec3(1.0), vec3(1.0 + 0.22 * sin(frac * 5.0 + rf), 1.0, 1.0 - 0.18 * sin(frac * 5.0 + rf)), 0.45);
      streakAcc += tap * tint * fall * shimAmp;
      streakW += fall;
    }
  }
  streakAcc = streakAcc / max(streakW * 0.24, 1e-5);
  vec3 ringAcc = vec3(0.0);
  float ringR = max(lenPx * 0.44, 2.0);
  for (int i = 0; i < 12; i++) {
    float aRing = 6.2831853 * float(i) / 12.0 + baseAng * 0.5;
    vec2 dRing = vec2(cos(aRing), sin(aRing));
    vec3 sRing = vec3(sk_hi(clamp(coord + dRing * ringR, lo, hiB)).rgb);
    vec3 disp = 0.55 + 0.45 * cos(6.2831853 * (float(i) / 12.0 + time * 0.12 * shimmer + vec3(0.0, 0.333, 0.667)));
    ringAcc += sRing * mix(vec3(1.0), disp, 0.6);
  }
  ringAcc = (ringAcc / 12.0) * ringStrength * 1.6;
  vec3 core = vec3(sk_hi(clamp(coord, lo, hiB)).rgb) * 0.45;
  vec3 total = core + streakAcc + ringAcc;
  return vec4(clamp(total * 0.5, 0.0, 1.0), 1.0);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    rayCount = p_rayCount;
    rayLength = p_rayLength;
    rayAngle = degrees(p_rayAngle);
    ringStrength = p_ringStrength;
    shimmer = p_shimmer;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
