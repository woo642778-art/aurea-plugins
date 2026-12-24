// BPM Flash - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Compositor FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec2 size;
float time;
float bpm;
float firstBeat;
float every;
float fade;
float amount;
vec4 tint;
float change;
float hash(float n) { return fract(sin(n * 127.1 + 11.7) * 43758.5453); }
float gap() { float n = every < 0.5 ? 0.5 : (every < 1.5 ? 1.0 : (every < 2.5 ? 2.0 : 4.0)); return n * 60.0 / clamp(bpm, 20.0, 400.0); }
float hit() { return floor((time - firstBeat) / gap() + 0.0005); }
float since() { return max(time - firstBeat - hit() * gap(), 0.0); }
float power() { return hit() < 0.0 ? 0.0 : exp(-since() * 4.0 / max(fade, 0.02)); }



vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    float k = power() * amount;
    if (k < 0.002) return c;
    float h = hash(hit()) * 6.28318;
    vec3 other = vec3(0.5 + 0.5 * cos(h + vec3(0.0, 2.0944, 4.18879)));
    vec3 glow = mix(tint.rgb, other, float(change)) * float(k) * c.a;
    return vec4(c.rgb + glow - c.rgb * glow / max(c.a, 0.001), c.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    bpm = p_bpm;
    firstBeat = p_firstBeat;
    every = p_every;
    fade = p_fade;
    amount = p_amount;
    tint = p_tint;
    change = p_change;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
