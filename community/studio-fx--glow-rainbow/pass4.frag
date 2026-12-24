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

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 sk_rainbowSoft(vec2 p) { return textureLod(t0_rainbowSoft, p / aurea.region.zw, 0.0); }
vec2 size;
float brightness;
float saturation;
float mixAmount;
vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  vec4 src = sk_image(coord);
  float a = float(src.a);
  vec3 g = vec3(sk_rainbowSoft(clamp(coord, lo, hiB)).rgb) * 2.0;
  float gLum = dot(g, vec3(0.299, 0.587, 0.114));
  g = max(mix(vec3(gLum), g, saturation), vec3(0.0));
  g = g * brightness * mixAmount;
  g = g / (1.0 + g * 0.25);
  vec3 outPremul = clamp(vec3(src.rgb) + g, 0.0, 1.0);
  float outA = clamp(max(a, max(outPremul.r, max(outPremul.g, outPremul.b))), 0.0, 1.0);
  outPremul = min(outPremul, vec3(outA));
  return vec4(outPremul, outA);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    brightness = p_brightness;
    saturation = p_saturation;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
