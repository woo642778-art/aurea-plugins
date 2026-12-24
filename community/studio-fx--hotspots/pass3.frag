// Bright Hotspots - ported to AUREA GLSL from SkSL.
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
vec4 sk_spotsBlur(vec2 p) { return textureLod(t0_spotsBlur, p / aurea.region.zw, 0.0); }
vec2 size;
float brightness;
float outputMode;
vec4 hotspotColor;
vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  vec4 src = sk_image(coord);
  float a = float(src.a);
  vec3 rgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
  vec3 hot = vec3(sk_spotsBlur(clamp(coord, lo, hiB)).rgb) * vec3(hotspotColor.rgb) * brightness;
  hot = hot / (1.0 + hot * 0.16);
  if (outputMode < 0.5) {
    vec3 outP = clamp(hot, 0.0, 1.0);
    float outA = clamp(max(a, max(outP.r, max(outP.g, outP.b))), 0.0, 1.0);
    outP = min(outP, vec3(outA));
    return vec4(outP, outA);
  }
  if (outputMode < 1.5) {
    vec3 hClamped = clamp(hot, 0.0, 1.0);
    vec3 scr = vec3(1.0) - (vec3(1.0) - rgb) * (vec3(1.0) - hClamped);
    vec3 outP = clamp(scr * a + hClamped * (1.0 - a), 0.0, 1.0);
    float outA = clamp(max(a, max(outP.r, max(outP.g, outP.b))), 0.0, 1.0);
    outP = min(outP, vec3(outA));
    return vec4(outP, outA);
  }
  vec3 outPremul = clamp(vec3(src.rgb) + hot, 0.0, 1.0);
  float outA = clamp(max(a, max(outPremul.r, max(outPremul.g, outPremul.b))), 0.0, 1.0);
  outPremul = min(outPremul, vec3(outA));
  return vec4(outPremul, outA);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    brightness = p_brightness;
    outputMode = p_outputMode;
    hotspotColor = p_hotspotColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
