// Newton finishing pass: composite simulated bodies over the layer,
// history motion trails, grade. Kept instruction-lean because compute
// plugins share the 2048-instruction budget across every shader.
vec2 fx_px(vec2 q_uv) { return q_uv * aurea.region.zw; }
vec4 fx_straight(vec4 q_c) { return aurea_unpremultiply(q_c); }
float fx_luma(vec3 q_c) { return aurea_luma(max(q_c, vec3(0.0))); }
float fx_hash(vec2 q_p) { return aurea_hash(q_p); }
vec4 aurea_main(vec2 uv) {
    vec4 q_bodies = textureLod(fxp, uv, 0.0);
    vec4 q_src = fx_straight(textureLod(aurea_source, uv, 0.0));
    vec3 q_bg = q_src.rgb * (1.0 - backgroundDim * 0.01);
    float q_bg_a = q_src.a;
    if (backgroundMode > 1.5) {
        q_bg = vec3(0.018, 0.020, 0.034) * (0.75 + 0.45 * (1.0 - uv.y));
        q_bg_a = 1.0;
    } else if (backgroundMode > 0.5) {
        q_bg = mix(q_bg, vec3(fx_luma(q_bg)), 0.45);
    }
    vec3 q_rgb = q_bodies.rgb + q_bg * (1.0 - q_bodies.a);
    float q_a = q_bodies.a + q_bg_a * (1.0 - q_bodies.a);
    if (trailAmount > 0.5) {
        vec4 q_hist = textureLod(aurea_history, uv, 0.0);
        if (q_hist.a > 0.01) {
            vec3 q_h = fx_straight(q_hist).rgb;
            float q_diff = clamp(length(q_h - q_bg) * 1.6, 0.0, 1.0);
            float q_w = trailAmount * 0.01 * 0.55 * q_diff
                      * (1.0 - q_bodies.a);
            q_rgb = mix(q_rgb, q_h, clamp(q_w, 0.0, 0.6));
        }
    }
    vec3 q_c = q_rgb;
    if (bloomAmount > 0.5) {
        float q_th = bloomThreshold * 0.01;
        vec3 q_bright = max(q_c - q_th, vec3(0.0));
        q_c += q_bright * bloomAmount * 0.01 * 0.6;
    }
    float q_temp = gradeTemperature * 0.01;
    float q_tint = gradeTint * 0.01;
    q_c *= vec3(1.0 + q_temp * 0.35, 1.0 - q_tint * 0.22, 1.0 - q_temp * 0.35);
    q_c *= gradeBrightness * 0.01;
    q_c = (q_c - vec3(0.18)) * (gradeContrast * 0.01) + vec3(0.18);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    float q_l = fx_luma(q_c);
    q_c = max(mix(vec3(q_l), q_c, gradeSaturation * 0.01), vec3(0.0));
    if (pulseAmount > 0.5) {
        float q_p = sin(aurea.time.x * pulseSpeed * 6.2831853
                        + fx_hash(vec2(seed, 1.7)) * 6.2831853);
        q_c *= 1.0 + q_p * pulseAmount * 0.0045;
    }
    if (vignetteAmount > 0.5) {
        float q_d = length(uv - vec2(0.5)) * 1.4142;
        float q_r = vignetteRadius * 0.01;
        q_c *= 1.0 - smoothstep(q_r, q_r + max(vignetteSoftness * 0.01, 0.01), q_d)
                    * vignetteAmount * 0.01;
    }
    if (grainAmount > 0.5) {
        float q_frame = grainAnimated > 0.5 ? floor(aurea.time.x * 24.0) : 0.0;
        vec2 q_cell = floor(fx_px(uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_cell + vec2(seed, q_frame * 13.7)) - 0.5;
        q_c += q_g * grainAmount * 0.0035
             * (0.35 + 0.65 * (1.0 - clamp(fx_luma(q_c), 0.0, 1.0)));
    }
    if (ntShowWorld > 0.5 && ntInfiniteGround > 0.5) {
        float q_gline = smoothstep(0.006, 0.0, abs(uv.y - groundLevel * 0.01));
        q_c = mix(q_c, vec3(0.75), q_gline * 0.20);
    }
    if (ntJointOpacity > 0.5) {
        float q_line = smoothstep(ntJointWidth + 1.0, ntJointWidth * 0.4,
            abs(fx_px(uv).y - aurea.region.w * 0.5
                - sin(fx_px(uv).x * 0.01 + aurea.time.x * 2.0) * 40.0));
        q_c = mix(q_c, ntJointColor.rgb, q_line * ntJointOpacity * 0.01);
    }
    float q_mix = clamp(masterMix * 0.01, 0.0, 1.0);
    vec3 q_blended = q_c;
    int q_bm = int(floor(masterBlendMode + 0.5));
    if (q_bm == 1) q_blended = q_src.rgb + q_c;
    else if (q_bm == 2) q_blended = q_src.rgb + q_c - q_src.rgb * q_c;
    else if (q_bm == 6) q_blended = q_src.rgb * q_c;
    vec3 q_out = mix(q_src.rgb, q_blended, q_mix);
    float q_out_a = mix(q_src.a, q_a, q_mix);
    if (q_bm > 0) q_out_a = max(q_src.a, q_a * q_mix);
    q_out_a = clamp(q_out_a, 0.0, 1.0);
    return vec4(max(q_out, vec3(0.0)) * q_out_a, q_out_a);
}
