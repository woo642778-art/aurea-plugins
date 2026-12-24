// Static Dissolve - ported to AUREA GLSL from SkSL.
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
float staticAmount;
float colorStatic;
float scanlines;
float grainSize;
float speed;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float hash21(vec2 p) {
  p = fract(p * vec2(127.1, 311.7));
  p += dot(p, p + 34.19);
  return fract(p.x * p.y);
}

float vnoise1(float x) {
  float i = floor(x);
  float f = fract(x);
  float u = f * f * (3.0 - 2.0 * f);
  float a = hash21(vec2(i, 1.7));
  float b = hash21(vec2(i + 1.0, 1.7));
  return mix(a, b, u);
}

vec4 wholePicture(vec2 coord) {
  float comp = clamp(completion, 0.0, 1.0);
  if (comp <= 0.001) {
    return sk_image(coord);
  }
  if (comp >= 0.999) {
    return vec4(0.0);
  }
  float peak = sin(comp * 3.14159265);
  float px = max(pxu(), 0.001);
  float tFrame = floor(time * speed * 24.0);
  float grainPx = max(grainSize * px, 1.0);
  vec2 snowCell = floor(vec2(coord.x / (grainPx * 1.7), coord.y / grainPx));
  vec2 tOff = vec2(seed * 7.3 + tFrame * 13.1, seed * 11.9 + tFrame * 5.7);
  float snowMono = hash21(snowCell + tOff);
  float snowR = hash21(snowCell + tOff + vec2(17.3, 3.1));
  float snowG = hash21(snowCell + tOff + vec2(5.9, 29.7));
  float snowB = hash21(snowCell + tOff + vec2(41.1, 13.3));
  vec3 snowRgb = mix(vec3(snowMono), vec3(snowR, snowG, snowB), clamp(colorStatic, 0.0, 1.0));
  float yNorm = coord.y / max(size.y, 1.0);
  float bandFine = vnoise1(yNorm * 28.0 + seed * 3.1 + tFrame * 0.37);
  float bandBroad = vnoise1(yNorm * 6.5 + seed * 9.7 + time * speed * 1.8);
  float burst = sk_smoothstep(0.62, 0.92, bandFine * 0.65 + bandBroad * 0.35);
  float dropBand = vnoise1(yNorm * 14.0 + seed * 5.3);
  float dropPatch = hash21(floor(vec2(coord.x / (grainPx * 4.0), coord.y / (grainPx * 2.0))) + vec2(seed * 3.7, seed * 19.3));
  float dropField = clamp(dropBand * 0.52 + dropPatch * 0.32 + snowMono * 0.16, 0.0, 1.0);
  float edge = 0.055;
  float thresh = comp * (1.0 + 2.0 * edge) - edge;
  float keep = sk_smoothstep(thresh - edge, thresh + edge, dropField);
  if (keep <= 1e-4) {
    return vec4(0.0);
  }
  float syncWave = (bandFine - 0.5) * 2.0;
  float jitterX = syncWave * (18.0 + 55.0 * burst) * px * staticAmount * peak;
  vec2 samplePos = vec2(coord.x + jitterX, coord.y);
  vec4 tex = vec4(sk_image(clamp(samplePos, vec2(0.5), size - 0.5)));
  float a = tex.a;
  vec3 imgRgb = a > 1e-4 ? tex.rgb / a : vec3(0.0);
  float edgeStatic = (1.0 - keep) * 0.65;
  float snowMix = clamp((staticAmount * peak * (0.48 + 0.52 * burst) + edgeStatic * staticAmount), 0.0, 0.96);
  vec3 outRgb = mix(imgRgb, snowRgb, snowMix);
  float scanPeriod = max(grainPx * 1.8, 2.0);
  float scanWave = 0.5 + 0.5 * sin(coord.y * (6.2831853 / scanPeriod));
  float scanMul = 1.0 - scanlines * peak * 0.38 * scanWave;
  outRgb = clamp(outRgb * scanMul, 0.0, 1.0);
  float outA = clamp(a * keep, 0.0, 1.0);
  return vec4(vec3(outRgb * outA), float(outA));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    completion = p_completion;
    staticAmount = p_staticAmount;
    colorStatic = p_colorStatic;
    scanlines = p_scanlines;
    grainSize = p_grainSize;
    speed = p_speed;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
