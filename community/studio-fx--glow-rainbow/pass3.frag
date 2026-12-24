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
vec4 sk_rainbowRaw(vec2 p) { return textureLod(t0_rainbowRaw, p / aurea.region.zw, 0.0); }
vec2 size;
float glowWidth;
float pxu() { return max(min(screen.z, screen.w), 1.0) * 4.0 / 1080.0; }
vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  float r = glowWidth * 0.16 * pxu() * 0.25;
  vec3 acc = vec3(sk_rainbowRaw(clamp(coord, lo, hiB)).rgb) * 1.4;
  float wSum = 1.4;
  for (int i = 0; i < 8; i++) {
    float ang = 0.785398 * float(i);
    vec2 off = vec2(cos(ang), sin(ang)) * r;
    acc += vec3(sk_rainbowRaw(clamp(coord + off, lo, hiB)).rgb);
    wSum += 1.0;
  }
  return vec4(clamp(acc / max(wSum, 1e-5), 0.0, 1.0), 1.0);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    glowWidth = p_glowWidth;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
