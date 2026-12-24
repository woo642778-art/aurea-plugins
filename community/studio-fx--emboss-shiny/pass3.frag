// Shiny Emboss - ported to AUREA GLSL from SkSL.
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
vec4 sk_smoothMap(vec2 p) { return textureLod(t0_smoothMap, p / aurea.region.zw, 0.0); }
vec2 size;
float smoothness;
float bumpHeight;
float lightAngle;
float lightElevation;
float shininess;
float specIntensity;
float metallic;
vec4 tintColor;
float sourceColorMix;
float mixAmount;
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

vec3 toRgb(vec4 c) {
    float a = float(c.a);
    return a > 1e-5 ? vec3(c.rgb) / a : vec3(0.0);
}

float heightAt(vec2 p, vec2 maxP) {
    return float(sk_smoothMap(clamp(p, vec2(0.5), maxP)).r);
}

vec3 chromeEnv(vec3 r, vec2 lDir) {
    float up = -r.y * 1.4 + 0.06;
    float horizonBand = sk_smoothstep(-0.12, 0.12, up);
    float darkSeam = 1.0 - 0.58 * exp(-sk_pow(max(abs(up), 1e-5) * 6.5, 2.0));
    vec3 ground = mix(vec3(0.14, 0.16, 0.20), vec3(0.42, 0.39, 0.36), clamp(-up * 1.3, 0.0, 1.0));
    vec3 sky = mix(vec3(0.68, 0.74, 0.84), vec3(1.12, 1.10, 1.06), sk_smoothstep(0.14, 0.80, up));
    vec3 env = mix(ground, sky, horizonBand) * darkSeam;
    float stripCoord = dot(r.xy, lDir) - r.y * 0.45;
    float softbox = exp(-sk_pow(max(abs(stripCoord - 0.48), 1e-5) * 4.5, 2.0));
    float rimBand = exp(-sk_pow(max(abs(stripCoord + 0.44), 1e-5) * 5.2, 2.0));
    env += vec3(1.0, 0.99, 0.96) * softbox * 0.78 + vec3(0.62, 0.74, 0.90) * rimBand * 0.36;
    return clamp(env, 0.0, 1.8);
}

vec4 wholePicture(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 orig = sk_image(clamp(coord, vec2(0.5), maxP));
    float origA = clamp(float(orig.a), 0.0, 1.0);
    if (origA < 1e-5) {
        return vec4(0.0);
    }
    vec3 origRgb = clamp(toRgb(orig), 0.0, 1.0);

    float sc = max(pxu(), 1e-4);
    float d = max((1.0 + smoothness * 0.4) * sc, 1.0);
    float tl = heightAt(coord + vec2(-d, -d), maxP);
    float tc = heightAt(coord + vec2(0.0, -d), maxP);
    float tr = heightAt(coord + vec2(d, -d), maxP);
    float ml = heightAt(coord + vec2(-d, 0.0), maxP);
    float mr = heightAt(coord + vec2(d, 0.0), maxP);
    float bl = heightAt(coord + vec2(-d, d), maxP);
    float bc = heightAt(coord + vec2(0.0, d), maxP);
    float br = heightAt(coord + vec2(d, d), maxP);

    float gx = (-tl - 2.0 * ml - bl + tr + 2.0 * mr + br) * 0.25;
    float gy = (-tl - 2.0 * tc - tr + bl + 2.0 * bc + br) * 0.25;

    vec3 nRaw = vec3(-gx * bumpHeight * 6.5, -gy * bumpHeight * 6.5, 1.0);
    vec3 N = nRaw / max(length(nRaw), 1e-5);

    float az = radians(lightAngle);
    float el = radians(clamp(lightElevation, 5.0, 85.0));
    vec2 lDir2 = vec2(cos(az), sin(az));
    vec3 L = vec3(lDir2.x * cos(el), lDir2.y * cos(el), sin(el));
    L /= max(length(L), 1e-5);
    vec3 V = vec3(0.0, 0.0, 1.0);
    vec3 H = (L + V) / max(length(L + V), 1e-5);

    float ndl = max(dot(N, L), 0.0);
    float ndh = max(dot(N, H), 0.0);
    float slopeVis = sk_smoothstep(0.02, 0.35, length(N.xy));
    float specExp = mix(10.0, 96.0, shininess);
    float spec = sk_pow(max(ndh, 1e-5), specExp) * specIntensity * (0.35 + 1.15 * slopeVis);
    float broadSpec = sk_pow(max(ndh, 1e-5), max(specExp * 0.22, 3.0)) * specIntensity * 0.24 * (0.4 + 0.6 * slopeVis);

    vec3 R = vec3(2.0 * N.z * N.x, 2.0 * N.z * N.y, 2.0 * N.z * N.z - 1.0);
    vec3 env = chromeEnv(R, lDir2);

    vec3 tint = vec3(tintColor.rgb);
    vec3 baseCol = mix(tint * (0.45 + 0.55 * dot(origRgb, vec3(0.299, 0.587, 0.114))), origRgb, sourceColorMix);
    float fresnel = 0.28 + 0.72 * sk_pow(max(1.0 - clamp(N.z, 0.0, 1.0), 1e-5), 1.8);

    vec3 diffuseLit = baseCol * (0.24 + 0.92 * ndl);
    vec3 chromeLit = baseCol * mix(vec3(0.38 + 0.78 * ndl), env, 0.76) * mix(0.88, 1.24, fresnel);
    vec3 metal = mix(diffuseLit, chromeLit, metallic);
    metal += mix(vec3(1.0), tint, 0.25) * (spec + broadSpec);
    metal = clamp(metal, 0.0, 1.0);

    vec3 res = mix(origRgb, metal, clamp(mixAmount, 0.0, 1.0));
    return vec4(vec3(clamp(res, 0.0, 1.0) * origA), float(origA));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    smoothness = p_smoothness;
    bumpHeight = p_bumpHeight;
    lightAngle = degrees(p_lightAngle);
    lightElevation = degrees(p_lightElevation);
    shininess = p_shininess;
    specIntensity = p_specIntensity;
    metallic = p_metallic;
    tintColor = p_tintColor;
    sourceColorMix = p_sourceColorMix;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
