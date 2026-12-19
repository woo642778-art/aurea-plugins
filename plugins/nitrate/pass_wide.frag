// Nitrate - wide halation lobe (C2 quality pass): soft outer glow of
// the tight halation pass, at 1/8 resolution.
vec4 aurea_main(vec2 uv) {
    float rot = aurea_hash(floor(uv * aurea.region.zw) + 5.0) * 6.2831853;
    float radius = 26.0 + halSoften * 1.1;
    vec4 sum = vec4(0.0); float wsum = 0.0;
    for (int i = 0; i < 24; ++i) {
        float t = (float(i) + 0.5) / 24.0;
        float a = float(i) * 2.39996323 + rot;
        vec2 off = vec2(cos(a), sin(a)) * radius * sqrt(t);
        float w = exp(-2.6 * t);
        sum += textureLod(fxb, uv + off / aurea.region.zw, 0.0) * w;
        wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
