// 3D Surface Light - ported to AUREA GLSL from SkSL.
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
vec4 screen;
vec4 sk_heightMap(vec2 p) { return textureLod(t0_heightMap, p / aurea.region.zw, 0.0); }
vec2 size;
vec2 lightPos;
float lightZ;
float bumpHeight;
float bumpSmooth;
float ambient;
float diffuse;
float specular;
float shininess;
vec4 lightColor;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }













float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float heightAt(vec2 p, vec2 lo, vec2 hiB) {
  return float(sk_heightMap(clamp(p, lo, hiB)).r);
}
vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  vec4 src = sk_image(coord);
  float a = float(src.a);
  vec3 rgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
  float st = max((1.0 + bumpSmooth * 0.4) * pxu(), 1.0);
  float hTL = heightAt(coord + vec2(-st, -st), lo, hiB);
  float hT  = heightAt(coord + vec2(0.0, -st), lo, hiB);
  float hTR = heightAt(coord + vec2(st, -st), lo, hiB);
  float hL  = heightAt(coord + vec2(-st, 0.0), lo, hiB);
  float hR  = heightAt(coord + vec2(st, 0.0), lo, hiB);
  float hBL = heightAt(coord + vec2(-st, st), lo, hiB);
  float hB  = heightAt(coord + vec2(0.0, st), lo, hiB);
  float hBR = heightAt(coord + vec2(st, st), lo, hiB);
  float dx = ((hTR + 2.0 * hR + hBR) - (hTL + 2.0 * hL + hBL)) * 0.25;
  float dy = ((hBL + 2.0 * hB + hBR) - (hTL + 2.0 * hT + hTR)) * 0.25;
  vec3 nRaw = vec3(-dx * bumpHeight * 1.65, -dy * bumpHeight * 1.65, 1.0);
  vec3 N = nRaw / max(length(nRaw), 1e-5);
  float minDim = max(min(size.x, size.y), 1.0);
  vec3 P = vec3((coord - 0.5 * size) / minDim, 0.0);
  vec3 Lpos = vec3((lightPos * size - 0.5 * size) / minDim, max(lightZ, 0.05));
  vec3 Lvec = Lpos - P;
  float dist = length(Lvec);
  vec3 L = Lvec / max(dist, 1e-5);
  float atten = 1.0 / (1.0 + dist * dist * 1.35);
  float diff = max(dot(N, L), 0.0);
  vec3 Hraw = L + vec3(0.0, 0.0, 1.0);
  vec3 H = Hraw / max(length(Hraw), 1e-5);
  float spec = sk_pow(max(dot(N, H), 1e-5), max(shininess, 1.0)) * sk_smoothstep(0.0, 0.1, diff);
  vec3 lCol = vec3(lightColor.rgb);
  vec3 lit = rgb * (ambient + lCol * diff * diffuse * atten * 1.75) + lCol * spec * specular * atten * 1.35;
  vec3 res = clamp(lit, 0.0, 1.0);
  return vec4(res * a, a);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    lightPos = p_lightPos;
    lightZ = p_lightZ;
    bumpHeight = p_bumpHeight;
    bumpSmooth = p_bumpSmooth;
    ambient = p_ambient;
    diffuse = p_diffuse;
    specular = p_specular;
    shininess = p_shininess;
    lightColor = p_lightColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
