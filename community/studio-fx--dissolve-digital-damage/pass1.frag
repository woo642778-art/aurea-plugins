// Glitch Dissolve - ported to AUREA GLSL from SkSL.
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
float blockSize;
float glitchStrength;
float chromaSplit;
float scanlineTear;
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
  p += dot(p, p + 34.17);
  return fract(p.x * p.y);
}

vec4 evalSafe(vec2 p) {
  if (p.x < 0.0 || p.y < 0.0 || p.x >= size.x || p.y >= size.y) {
    return vec4(0.0);
  }
  return vec4(sk_image(p));
}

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
  float tTick = floor(time * speed * 12.0);
  vec2 tKey = vec2(seed * 3.7 + tTick * 0.37, seed * 7.1 + tTick * 0.19);
  float blkH = max(blockSize * px, 4.0);
  float blkW = blkH * 2.2;
  vec2 blkId = floor(vec2(coord.x / blkW, coord.y / blkH));
  float stripH = max(blkH * 0.22, 2.0);
  float stripY = floor(coord.y / stripH);
  float hBlkDrop = hash21(blkId + vec2(seed * 11.3, seed * 5.9));
  float hStripDrop = hash21(vec2(stripY, blkId.x * 0.5) + vec2(seed * 17.1, 3.3));
  float hSubDrop = hash21(floor(coord / max(blkH * 0.5, 2.0)) + vec2(seed * 2.3, 9.7));
  float dropVal = clamp(hBlkDrop * 0.56 + hStripDrop * 0.28 + hSubDrop * 0.16, 0.0, 1.0);
  float edge = 0.02;
  float thresh = comp * (1.0 + 2.0 * edge) - edge;
  float keep = sk_smoothstep(thresh - edge, thresh + edge, dropVal);
  if (keep <= 1e-4) {
    return vec4(0.0);
  }
  float hBlkActive = hash21(blkId + tKey + vec2(41.2, 13.8));
  float hBlkJump = (hash21(blkId + tKey + vec2(88.1, 27.4)) - 0.5) * 2.0;
  float hBlkY = (hash21(blkId + tKey + vec2(19.6, 63.2)) - 0.5) * 2.0;
  float hStripAct = hash21(vec2(stripY, 1.0) + tKey);
  float hStripJump = (hash21(vec2(stripY, 7.0) + tKey) - 0.5) * 2.0;
  float blkGate = step(0.42, hBlkActive);
  float stripGate = step(0.55 - 0.3 * scanlineTear * peak, hStripAct);
  float shiftX = (blkGate * hBlkJump * 130.0 * glitchStrength + stripGate * hStripJump * 165.0 * scanlineTear) * px * peak;
  float shiftY = blkGate * hBlkY * 26.0 * glitchStrength * px * peak;
  vec2 basePos = coord + vec2(shiftX, shiftY);
  float splitPx = chromaSplit * (28.0 + 34.0 * stripGate) * px * peak;
  vec2 rgbOff = vec2(splitPx, 0.0);
  vec4 cR = evalSafe(basePos + rgbOff);
  vec4 cG = evalSafe(basePos);
  vec4 cB = evalSafe(basePos - rgbOff);
  float a = max(max(cR.a, cG.a), cB.a);
  vec3 premul = vec3(cR.r, cG.g, cB.b);
  vec3 rgb = a > 1e-4 ? premul / a : vec3(0.0);
  float corruptHash = hash21(blkId + tKey + vec2(71.5, 91.2));
  if (corruptHash > 1.0 - 0.28 * glitchStrength * peak) {
    rgb = floor(rgb * 5.0 + 0.5) / 5.0;
    if (corruptHash > 1.0 - 0.1 * glitchStrength * peak) {
      rgb = mix(rgb, vec3(rgb.b, 1.0 - rgb.g, rgb.r), 0.55 * peak);
    }
  }
  float scan = 1.0 - 0.22 * scanlineTear * peak * (0.5 + 0.5 * sin(coord.y * (3.14159265 / max(px * 1.5, 1.0))));
  rgb = clamp(rgb * scan, 0.0, 1.0);
  float outA = clamp(a * keep, 0.0, 1.0);
  return vec4(vec3(rgb * outA), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    completion = p_completion;
    blockSize = p_blockSize;
    glitchStrength = p_glitchStrength;
    chromaSplit = p_chromaSplit;
    scanlineTear = p_scanlineTear;
    speed = p_speed;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
