// CRT Emulator - wide phosphor bloom lobe (C2 quality pass).
vec4 aurea_main(vec2 uv) {
    float rot = aurea_hash(floor(uv * aurea.region.zw) + 13.0) * 6.2831853;
    vec4 sum = vec4(0.0); float wsum = 0.0;
    for (int i = 0; i < 24; ++i) {
        float t = (float(i) + 0.5) / 24.0;
        float a = float(i) * 2.39996323 + rot;
        vec2 off = vec2(cos(a), sin(a)) * 22.0 * sqrt(t);
        vec4 s = textureLod(fxa, uv + off / aurea.region.zw, 0.0);
        float k = smoothstep(0.16, 0.62, aurea_luma(s.rgb));
        float w = exp(-3.6 * t);
        sum += s * k * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
