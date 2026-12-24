// Film Halation - ported to AUREA GLSL from SkSL.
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
vec4 sk_innerHal(vec2 p) { return textureLod(t0_innerHal, p / aurea.region.zw, 0.0); }
vec4 sk_outerHal(vec2 p) { return textureLod(t0_outerHal, p / aurea.region.zw, 0.0); }
vec2 size;
float strength;
float mixAmount;
vec4 innerColor;
vec4 outerColor;
vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  vec2 c = clamp(coord, lo, hiB);
  vec4 src = sk_image(coord);
  float a = float(src.a);
  vec3 rgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
  float inn = float(sk_innerHal(c).r);
  float outH = float(sk_outerHal(c).r);
  vec3 hal = (vec3(innerColor.rgb) * inn * 1.2 + vec3(outerColor.rgb) * outH * 0.95) * strength;
  vec3 filmic = vec3(1.0) - (vec3(1.0) - rgb) * exp(-hal * 1.35) + hal * 0.16;
  filmic = filmic / (1.0 + max(filmic - vec3(0.9), vec3(0.0)) * 0.45);
  vec3 res = clamp(mix(rgb, filmic, mixAmount), 0.0, 1.0);
  vec3 outPremul = clamp(res * a + hal * 0.65 * mixAmount * (1.0 - a), 0.0, 1.0);
  float outA = clamp(max(a, max(outPremul.r, max(outPremul.g, outPremul.b))), 0.0, 1.0);
  outPremul = min(outPremul, vec3(outA));
  return vec4(outPremul, outA);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    strength = p_strength;
    mixAmount = p_mixAmount;
    innerColor = p_innerColor;
    outerColor = p_outerColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
