// CC Lens (original reimplementation).
vec4 aurea_main(vec2 uv) {
    vec2 p = aurea_uv_to_px(uv), c = aurea_uv_to_px(center);
    float R = size / 100.0 * 0.5 * max(aurea.layer.x, aurea.layer.y);
    vec2 d = p - c;
    float r = length(d);
    if (R < 0.5) return vec4(0.0);
    float nd = r / R;
    float aa = clamp((R - r) + 0.5, 0.0, 1.0);          // anti-aliased rim
    if (aa <= 0.0) return vec4(0.0);
    float k = convergence / 100.0;
    float sd;
    if (k >= 0.0) {
        sd = pow(nd, 1.0 + 2.0 * k);                      // bulge: magnify the middle
    } else {
        sd = pow(nd, 1.0 / (1.0 - 2.0 * k));              // pinch
    }
    vec2 src = c + (r > 1e-4 ? d / r : vec2(0.0)) * sd * R;
    return texture(aurea_source, uv + aurea_px_to_uv(src - p)) * aa;
}
