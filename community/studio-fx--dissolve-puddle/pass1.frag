// Puddle Dissolve - ported to AUREA GLSL from SkSL.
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
vec2 size;
float time;
float completion;
vec2 center;
float waveFreq;
float amplitude;
float damping;
float highlight;
float rippleSpeed;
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

vec4 sk_main(vec2 coord) {
  float comp = clamp(completion, 0.0, 1.0);
  if (comp <= 0.001) {
    return sk_image(coord);
  }
  if (comp >= 0.999) {
    return vec4(0.0);
  }
  float peak = sin(comp * 3.14159265);
  float px = max(pxu(), 0.001);
  vec2 ctr = center * size;
  float minDim = max(min(size.x, size.y), 1.0);
  vec2 delta = coord - ctr;
  float dist = length(delta);
  float rNorm = dist / minDim;
  vec2 rDir = dist > 1e-4 ? delta / dist : vec2(0.0, 0.0);
  float phase = rNorm * waveFreq * 6.2831853 - time * rippleSpeed * 6.0 - comp * 8.0;
  float centerEnv = sk_smoothstep(0.0, 0.035, rNorm);
  float damp = exp(-rNorm * damping * 1.65);
  float slope = cos(phase) * damp * centerEnv;
  float refractPx = amplitude * peak * 105.0 * px;
  vec2 srcPos = coord + rDir * (slope * refractPx);
  float bx = sk_smoothstep(0.0, 2.0, srcPos.x) * sk_smoothstep(size.x, size.x - 2.0, srcPos.x);
  float by = sk_smoothstep(0.0, 2.0, srcPos.y) * sk_smoothstep(size.y, size.y - 2.0, srcPos.y);
  float inBounds = bx * by;
  vec4 tex = vec4(sk_image(clamp(srcPos, vec2(0.5), size - 0.5))) * inBounds;
  float a = tex.a;
  vec3 rgb = a > 1e-4 ? tex.rgb / a : vec3(0.0);
  vec3 nRaw = vec3(-rDir.x * slope * amplitude * peak * 1.15, -rDir.y * slope * amplitude * peak * 1.15, 1.0);
  vec3 N = nRaw / max(length(nRaw), 1e-5);
  vec3 lRaw = vec3(0.4, -0.55, 0.73);
  vec3 L = lRaw / max(length(lRaw), 1e-5);
  vec3 hRaw = L + vec3(0.0, 0.0, 1.0);
  vec3 H = hRaw / max(length(hRaw), 1e-5);
  float spec = sk_pow(max(dot(N, H), 1e-5), 26.0) * highlight * peak * (0.25 + 0.75 * amplitude);
  float crestTint = max(slope, 0.0) * 0.14 * highlight * peak * amplitude;
  rgb = clamp(rgb + vec3(spec * 0.92 + crestTint * 0.7, spec * 0.97 + crestTint * 0.85, spec + crestTint), 0.0, 1.0);
  float radialTerm = clamp(rNorm * 1.15, 0.0, 1.0);
  float ringTerm = 0.5 + 0.5 * sin(phase * 0.85);
  float dissolveField = clamp(radialTerm * 0.62 + ringTerm * 0.38, 0.0, 1.0);
  float soft = 0.14;
  float thresh = comp * (1.0 + 2.0 * soft) - soft;
  float ringMask = sk_smoothstep(thresh - soft, thresh + soft, dissolveField);
  float outA = clamp(a * ringMask, 0.0, 1.0);
  return vec4(vec3(rgb * outA), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    completion = p_completion;
    center = p_center;
    waveFreq = p_waveFreq;
    amplitude = p_amplitude;
    damping = p_damping;
    highlight = p_highlight;
    rippleSpeed = p_rippleSpeed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
