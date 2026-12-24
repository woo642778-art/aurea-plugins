// Wave Dissolve - ported to AUREA GLSL from SkSL.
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
float angle;
float waveFreq;
float amplitude;
float crossWave;
float softness;
float phaseSpeed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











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
  float rad = radians(angle);
  vec2 dir = vec2(cos(rad), sin(rad));
  vec2 perp = vec2(-sin(rad), cos(rad));
  float minDim = max(min(size.x, size.y), 1.0);
  vec2 rel = coord - 0.5 * size;
  float u = dot(rel, dir) / minDim;
  float v = dot(rel, perp) / minDim;
  float p1 = u * waveFreq * 6.2831853 - time * phaseSpeed * 5.0 - comp * 6.0;
  float p2 = v * waveFreq * 4.4 + time * phaseSpeed * 3.5;
  float w1 = sin(p1);
  float w1Slope = cos(p1);
  float w2 = sin(p2) * crossWave;
  float dispPx = amplitude * peak * 115.0 * px;
  vec2 disp = (perp * w1 + dir * (w2 * 0.65 + w1Slope * 0.22)) * dispPx;
  vec2 srcPos = coord + disp;
  float bx = sk_smoothstep(0.0, 2.0, srcPos.x) * sk_smoothstep(size.x, size.x - 2.0, srcPos.x);
  float by = sk_smoothstep(0.0, 2.0, srcPos.y) * sk_smoothstep(size.y, size.y - 2.0, srcPos.y);
  float inBounds = bx * by;
  vec4 tex = vec4(sk_image(clamp(srcPos, vec2(0.5), size - 0.5))) * inBounds;
  float a = tex.a;
  vec3 rgb = a > 1e-4 ? tex.rgb / a : vec3(0.0);
  float shade = w1Slope * 0.14 * amplitude * peak;
  rgb = clamp(rgb + vec3(shade), 0.0, 1.0);
  float spanProj = max(abs(dir.x) * size.x + abs(dir.y) * size.y, 1.0);
  float uSpan = clamp(dot(rel, dir) / spanProj + 0.5, 0.0, 1.0);
  float waveBand = 0.5 + 0.5 * sin(p1 * 0.7 + w2 * 1.4);
  float waveField = clamp(uSpan * 0.64 + waveBand * 0.36, 0.0, 1.0);
  float soft = clamp(softness * 0.45, 0.02, 0.35);
  float thresh = comp * (1.0 + 2.0 * soft) - soft;
  float mask = sk_smoothstep(thresh - soft, thresh + soft, waveField);
  float outA = clamp(a * mask, 0.0, 1.0);
  return vec4(vec3(rgb * outA), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    completion = p_completion;
    angle = degrees(p_angle);
    waveFreq = p_waveFreq;
    amplitude = p_amplitude;
    crossWave = p_crossWave;
    softness = p_softness;
    phaseSpeed = p_phaseSpeed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
