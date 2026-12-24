// Orthicon Glow - ported to AUREA GLSL from SkSL.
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
vec4 sk_innerBloom(vec2 p) { return textureLod(t0_innerBloom, p / aurea.region.zw, 0.0); }
vec4 sk_outerHalo(vec2 p) { return textureLod(t0_outerHalo, p / aurea.region.zw, 0.0); }
vec2 size;
float brightness;
float darkHaloStrength;
float mixAmount;
vec4 tintColor;
vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  vec2 c = clamp(coord, lo, hiB);
  vec4 src = sk_image(coord);
  float a = float(src.a);
  vec3 rgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
  vec3 inn = vec3(sk_innerBloom(c).rgb);
  vec3 wide = vec3(sk_outerHalo(c).rgb);
  vec3 overshoot = max(wide - inn * 0.7, vec3(0.0));
  float ovLum = dot(overshoot, vec3(0.299, 0.587, 0.114));
  float darkMoat = clamp(1.0 - ovLum * darkHaloStrength * 2.4, 0.06, 1.0);
  vec3 bloom = inn * vec3(tintColor.rgb) * brightness;
  vec3 lit = rgb * darkMoat + bloom;
  lit = lit / (1.0 + max(lit - vec3(0.85), vec3(0.0)) * 0.45);
  vec3 straightRes = clamp(mix(rgb, lit, mixAmount), 0.0, 1.0);
  vec3 outPremul = clamp(straightRes * a + bloom * mixAmount * (1.0 - a), 0.0, 1.0);
  float outA = clamp(max(a, max(outPremul.r, max(outPremul.g, outPremul.b))), 0.0, 1.0);
  outPremul = min(outPremul, vec3(outA));
  return vec4(outPremul, outA);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    brightness = p_brightness;
    darkHaloStrength = p_darkHaloStrength;
    mixAmount = p_mixAmount;
    tintColor = p_tintColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
