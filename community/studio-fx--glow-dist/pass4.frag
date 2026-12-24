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

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 sk_midGlow(vec2 p) { return textureLod(t0_midGlow, p / aurea.region.zw, 0.0); }
vec4 sk_farGlow(vec2 p) { return textureLod(t0_farGlow, p / aurea.region.zw, 0.0); }
vec2 size;
float brightness;
float falloff;
float mixAmount;
vec4 glowColor;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }








vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  vec2 c = clamp(coord, lo, hiB);
  vec4 src = sk_image(coord);
  float a = float(src.a);
  vec3 mG = vec3(sk_midGlow(c).rgb);
  vec3 fG = vec3(sk_farGlow(c).rgb);
  float tail = clamp(1.35 / sk_pow(max(falloff, 0.8), 0.95), 0.15, 1.25);
  vec3 g = (mG * 0.85 + fG * tail) * vec3(glowColor.rgb) * brightness * mixAmount;
  g = g / (1.0 + g * 0.25);
  vec3 outPremul = clamp(vec3(src.rgb) + g, 0.0, 1.0);
  float outA = clamp(max(a, max(outPremul.r, max(outPremul.g, outPremul.b))), 0.0, 1.0);
  outPremul = min(outPremul, vec3(outA));
  return vec4(outPremul, outA);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    brightness = p_brightness;
    falloff = p_falloff;
    mixAmount = p_mixAmount;
    glowColor = p_glowColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
