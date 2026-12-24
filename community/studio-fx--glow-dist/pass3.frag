// Distant Glow - ported to AUREA GLSL from SkSL.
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
vec4 sk_midGlow(vec2 p) { return textureLod(t0_midGlow, p / aurea.region.zw, 0.0); }
vec2 size;
float glowWidth;
float falloff;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }





float pxu() { return max(min(screen.z, screen.w), 1.0) * 8.0 / 1080.0; }
vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  float r = glowWidth * 2.5 * pxu() * 0.125;
  float f = max(falloff, 0.8);
  vec3 acc = vec3(sk_midGlow(clamp(coord, lo, hiB)).rgb) * 0.5;
  float wSum = 0.5;
  for (int ring = 1; ring <= 3; ring++) {
    float d = float(ring) / 3.0;
    float w = 1.0 / sk_pow(max(1.0 + d * 3.4, 1e-5), f);
    float rad = r * d;
    float angOff = float(ring) * 0.45;
    for (int i = 0; i < 8; i++) {
      float ang = angOff + 0.785398 * float(i);
      vec2 off = vec2(cos(ang), sin(ang)) * rad;
      acc += vec3(sk_midGlow(clamp(coord + off, lo, hiB)).rgb) * w;
      wSum += w;
    }
  }
  return vec4(clamp(acc / max(wSum, 1e-5), 0.0, 1.0), 1.0);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    glowWidth = p_glowWidth;
    falloff = p_falloff;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
