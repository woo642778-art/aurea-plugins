// CC Ripple Pulse (original reimplementation).
// Rings are emitted continuously from Center and die after Time Span seconds.
vec4 aurea_main(vec2 uv) {
    vec2 p = aurea_uv_to_px(uv);
    vec2 c = aurea_uv_to_px(center);
    vec2 d = p - c;
    float r = length(d);
    vec2 dir = r > 1e-3 ? d / r : vec2(0.0);
    float diag = length(aurea.layer.xy);
    float speed = diag / timeSpan;                 // a ring crosses the layer during its life
    float age = r / speed;
    float fade = clamp(1.0 - age / timeSpan, 0.0, 1.0);
    fade *= fade;
    float phase = (r - aurea.time.x * speed) / wavelength * 2.0 * AUREA_PI;
    float k = pulseLevel / 100.0 * fade;
    float wave = sin(phase) * k;
    if (bumpMap > 0.5) {
        float slope = cos(phase) * k;
        float g = 0.5 + 0.5 * slope;
        float a = texture(aurea_source, uv).a;
        return vec4(vec3(g) * a, a);
    }
    vec2 off = dir * wave * amplitude * 4.0;
    return texture(aurea_source, uv + aurea_px_to_uv(off));
}
