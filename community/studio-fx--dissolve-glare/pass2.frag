// Glare Dissolve - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 screen;
vec4 sk_brights(vec2 p) { return textureLod(t0_brights, p / aurea.region.zw, 0.0); }
vec2 size;
float completion;
float glareSize;
float rayAngle;
float ringStrength;
float pxu() { return max(min(screen.z, screen.w), 1.0) * 4.0 / 1080.0; }

vec4 sk_main(vec2 coord) {
    if (completion <= 0.001 || completion >= 0.999) {
        return vec4(0.0, 0.0, 0.0, 1.0);
    }
    float t = clamp(completion, 0.0, 1.0);
    float peak = sin(t * 3.14159265);
    float rad = glareSize * peak * pxu() * 0.25;
    float baseA = radians(rayAngle);
    vec3 raySum = vec3(sk_brights(clamp(coord, vec2(0.5), size - 0.5)).rgb) * 0.85;
    float rayW = 0.85;
    for (int r = 0; r < 6; r++) {
        float ang = baseA + float(r) * 1.04719755;
        vec2 dir = vec2(cos(ang), sin(ang));
        for (int s = 1; s <= 6; s++) {
            float frac = float(s) / 6.0;
            vec2 p = clamp(coord + dir * (frac * rad), vec2(0.5), size - 0.5);
            float w = exp(-frac * 2.1);
            vec3 disp = mix(vec3(1.0, 0.96, 0.9), vec3(0.9, 0.96, 1.08), frac);
            raySum += vec3(sk_brights(p).rgb) * disp * w;
            rayW += w;
        }
    }
    raySum /= max(rayW * 0.24, 1e-5);
    float ringR = rad * 0.58;
    vec3 ringSum = vec3(0.0);
    for (int k = 0; k < 8; k++) {
        float ka = float(k) * 0.78539816 + baseA;
        vec2 rdir = vec2(cos(ka), sin(ka));
        vec2 pR = clamp(coord + rdir * (ringR * 0.84), vec2(0.5), size - 0.5);
        vec2 pG = clamp(coord + rdir * (ringR * 1.00), vec2(0.5), size - 0.5);
        vec2 pB = clamp(coord + rdir * (ringR * 1.16), vec2(0.5), size - 0.5);
        vec3 cR = vec3(sk_brights(pR).rgb);
        vec3 cG = vec3(sk_brights(pG).rgb);
        vec3 cB = vec3(sk_brights(pB).rgb);
        float eR = dot(cR, vec3(0.35, 0.45, 0.2));
        float eG = dot(cG, vec3(0.3, 0.5, 0.2));
        float eB = dot(cB, vec3(0.2, 0.35, 0.45));
        ringSum += vec3(eR * 1.25, eG * 1.05, eB * 1.35);
    }
    ringSum *= (0.125 * ringStrength);
    vec3 total = raySum + ringSum * 1.4;
    vec3 encoded = total / (vec3(1.0) + total * 0.5);
    return vec4(vec3(clamp(encoded, 0.0, 1.0)), float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    glareSize = p_glareSize;
    rayAngle = degrees(p_rayAngle);
    ringStrength = p_ringStrength;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
