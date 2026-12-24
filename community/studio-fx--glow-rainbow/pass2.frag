// Rainbow Glow - ported to AUREA GLSL from SkSL.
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
float glowWidth;
float spectrumCycles;
float spectrumShift;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }






float pxu() { return max(min(screen.z, screen.w), 1.0) * 4.0 / 1080.0; }
vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  float r = glowWidth * pxu() * 0.25;
  vec3 cTap = vec3(sk_hi(clamp(coord, lo, hiB)).rgb);
  vec3 acc = cTap * 0.4;
  float wSum = 0.4;
  for (int ring = 1; ring <= 4; ring++) {
    float rf = float(ring) * 0.25;
    float w = exp(-1.1 * rf * rf);
    float rad = r * rf;
    float angOff = float(ring) * 0.261799;
    vec3 spec = 0.5 + 0.5 * cos(6.2831853 * (rf * spectrumCycles + spectrumShift + vec3(0.0, 0.333, 0.667)));
    spec = sk_pow(max(spec, vec3(1e-5)), vec3(1.1));
    for (int i = 0; i < 12; i++) {
      float ang = angOff + 0.523599 * float(i);
      vec2 off = vec2(cos(ang), sin(ang)) * rad;
      vec3 tap = vec3(sk_hi(clamp(coord + off, lo, hiB)).rgb);
      float tapLum = dot(tap, vec3(0.299, 0.587, 0.114));
      acc += mix(vec3(tapLum), tap, 0.25) * spec * w;
      wSum += w;
    }
  }
  return vec4(clamp((acc / max(wSum * 0.55, 1e-5)) * 0.5, 0.0, 1.0), 1.0);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    glowWidth = p_glowWidth;
    spectrumCycles = p_spectrumCycles;
    spectrumShift = p_spectrumShift;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
