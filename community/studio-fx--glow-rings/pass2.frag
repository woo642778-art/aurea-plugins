// Ring Glow - ported to AUREA GLSL from SkSL.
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
float ringRadius;
float ringThickness;
float secondaryRing;
float pxu() { return max(min(screen.z, screen.w), 1.0) * 4.0 / 1080.0; }
vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  float r = max(ringRadius * pxu() * 0.25, 2.0);
  float halfT = clamp(ringThickness * 0.38 * pxu() * 0.25, 0.25, r * 0.45);
  vec3 acc = vec3(0.0);
  float wSum = 0.0;
  for (int i = 0; i < 20; i++) {
    float ang = 6.2831853 * float(i) / 20.0;
    vec2 off = vec2(cos(ang), sin(ang)) * r;
    acc += vec3(sk_hi(clamp(coord + off, lo, hiB)).rgb);
    wSum += 1.0;
  }
  for (int i = 0; i < 12; i++) {
    float ang = 6.2831853 * (float(i) + 0.25) / 12.0;
    vec2 d = vec2(cos(ang), sin(ang));
    acc += vec3(sk_hi(clamp(coord + d * max(r - halfT, 0.5), lo, hiB)).rgb) * 0.55;
    acc += vec3(sk_hi(clamp(coord + d * (r + halfT), lo, hiB)).rgb) * 0.55;
    wSum += 1.1;
  }
  vec3 ring1 = acc / max(wSum, 1e-5);
  vec3 acc2 = vec3(0.0);
  float r2 = r * 1.65;
  for (int i = 0; i < 16; i++) {
    float ang = 6.2831853 * (float(i) + 0.5) / 16.0;
    vec2 off = vec2(cos(ang), sin(ang)) * r2;
    acc2 += vec3(sk_hi(clamp(coord + off, lo, hiB)).rgb);
  }
  vec3 ring2 = (acc2 / 16.0) * secondaryRing * 0.72;
  vec3 total = ring1 + ring2;
  return vec4(clamp(total * 0.5, 0.0, 1.0), 1.0);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    ringRadius = p_ringRadius;
    ringThickness = p_ringThickness;
    secondaryRing = p_secondaryRing;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
