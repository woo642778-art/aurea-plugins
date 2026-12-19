// DehancerPro - wide halation/bloom lobe (C2 quality pass): blurred
// highlight-energy map at 1/8 resolution for the global diffusion.
vec4 aurea_main(vec2 uv) {
    float rot = aurea_hash(floor(uv * aurea.region.zw) + 9.0) * 6.2831853;
    vec4 sum = vec4(0.0); float wsum = 0.0;
    for (int i = 0; i < 24; ++i) {
        float t = (float(i) + 0.5) / 24.0;
        float a = float(i) * 2.39996323 + rot;
        vec2 off = vec2(cos(a), sin(a))
                 * max(halationGlobalDiffusion, 4.0) * sqrt(t);
        float w = exp(-2.6 * t);
        sum += textureLod(fxa, uv + off / aurea.region.zw, 0.0) * w;
        wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
