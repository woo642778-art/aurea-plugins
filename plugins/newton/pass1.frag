// Newton bodies 0-1 drawn from GPU sim state.
// Single-main inline drawing: compute plugins cap execution at
// 2048 instructions and ban loops, so bodies split 2 per pass.
vec4 aurea_main(vec2 uv) {
    float q_t = mod(aurea.time.x, max(loopDuration, 0.5));
    vec2 q_res = aurea.region.zw;
    vec2 q_px = uv * q_res;
    float q_ground = groundLevel * 0.01 * q_res.y;
    vec4 q_acc = vec4(0.0);

    if (containerMode < 2.5) {
        float q_g = smoothstep(q_ground - 1.0, q_ground + 1.0, q_px.y);
        float q_fade = exp(-(q_px.y - q_ground) / max(q_res.y * 0.16, 1.0));
        q_acc = vec4(vec3(0.024, 0.028, 0.044) * q_g * q_fade,
                     q_g * 0.85 * q_fade);
        float q_edge = exp(-abs(q_px.y - q_ground) * 0.35);
        q_acc.rgb += vec3(q_edge * 0.10);
        q_acc.a = max(q_acc.a, q_edge * 0.5);
    }
    if (buoyancyAmount > 0.5) {
        float q_water = buoyancyLevel * 0.01 * q_res.y
                      + sin(q_px.x * 0.02 + q_t * 2.4) * 3.0;
        float q_w = smoothstep(q_water - 1.5, q_water + 1.5, q_px.y);
        q_acc.rgb = mix(q_acc.rgb, vec3(0.012, 0.16, 0.38) * 0.55, q_w * 0.55);
        q_acc.a = max(q_acc.a, q_w * 0.55);
        q_acc.rgb += vec3(0.7, 0.9, 1.0)
                   * exp(-abs(q_px.y - q_water) * 0.22) * 0.35;
    }

    if (jointType > 0.5 && float(1) < bodyCount) {
        vec4 q_ja = vec4(0.0); vec4 q_jb = vec4(0.0);
        float q_jaA = 0.9; float q_jbA = 0.9;
        float q_jaR = bodySize * 0.5; float q_jbR = bodySize * 0.5;
#if AUREA_COMPUTE_VALID
        q_ja = aurea_load_bodies(0u);
        q_jb = aurea_load_bodies(1u);
        q_jaA = aurea_load_spin(0u).w;
        q_jbA = aurea_load_spin(1u).w;
        q_jaR = aurea_load_aux(0u).x * q_res.y;
        q_jbR = aurea_load_aux(1u).x * q_res.y;
#endif
        vec2 q_pa = vec2(q_ja.x / 1.7778 * q_res.x, q_ja.y * q_res.y);
        vec2 q_pb = vec2(q_jb.x / 1.7778 * q_res.x, q_jb.y * q_res.y);
        if (q_jaA > 0.05 && q_jbA > 0.05) {
            vec2 q_ba = q_pb - q_pa;
            float q_hh = clamp(dot(q_px - q_pa, q_ba)
                               / max(dot(q_ba, q_ba), 1.0), 0.0, 1.0);
            float q_d = length(q_px - q_pa - q_ba * q_hh);
            int q_joint = int(floor(jointType + 0.5));
            float q_w = q_joint == 5 ? 8.4 : q_joint == 2 ? 2.8 : 3.5;
            if (q_joint == 2) {
                vec2 q_axis = normalize(q_ba + vec2(0.01));
                float q_along = dot(q_px - q_pa, q_axis);
                float q_perp = dot(q_px - q_pa, vec2(-q_axis.y, q_axis.x));
                q_d = abs(q_perp - sin(q_along / max(length(q_ba), 1.0)
                                       * 40.0) * 9.1);
                if (q_along < 0.0 || q_along > length(q_ba)) q_d = 1e4;
            }
            float q_line = (1.0 - smoothstep(q_w * 0.5, q_w * 0.5 + 1.4, q_d))
                         * min(q_jaA, q_jbA);
            if (q_joint == 3)
                q_line = max(q_line, 1.0 - smoothstep(5.6, 7.0,
                             length(q_px - (q_pa + q_pb) * 0.5)));
            if (q_joint == 6) {
                vec2 q_da = (q_px - q_pa) / max(q_jaR * 1.5, 1.0);
                vec2 q_db = (q_px - q_pb) / max(q_jbR * 1.5, 1.0);
                float q_f = 1.0 / (1.0 + dot(q_da, q_da) * 2.2)
                          + 1.0 / (1.0 + dot(q_db, q_db) * 2.2);
                q_line = smoothstep(0.42, 0.62, q_f) * 0.85;
            }
            q_acc.rgb = mix(q_acc.rgb, vec3(0.82, 0.85, 0.90) * q_line,
                            q_line);
            q_acc.a = max(q_acc.a, q_line);
        }
    }

    // body 0
    if (float(0) < bodyCount) {
        vec4 q_sim_a = vec4(0.0);
        vec4 q_spin_a = vec4(0.0, 0.0, 0.0, 0.9);
        vec4 q_aux_a = vec4(bodySize * 0.5 / 1080.0, 0.0, 0.0, 0.5);
#if AUREA_COMPUTE_VALID
        q_sim_a = aurea_load_bodies(0u);
        q_spin_a = aurea_load_spin(0u);
        q_aux_a = aurea_load_aux(0u);
#else
        q_sim_a = vec4(spawnPoint.x * 1.7778
            + (float(0) / max(bodyCount - 1.0, 1.0) - 0.5)
              * spawnWidth / 1080.0,
            spawnPoint.y + sin(q_t * 1.3 + float(0)) * 0.03, 0.0, 0.0);
        q_aux_a.z = bodyShape < 0.5
            ? floor(fract(float(0) * 4.0) * 2.99) : bodyShape - 1.0;
#endif
        vec2 q_pos_a = vec2(q_sim_a.x / 1.7778 * q_res.x,
                               q_sim_a.y * q_res.y);
        float q_rad_a = q_aux_a.x * q_res.y;
        float q_alpha_a = q_spin_a.w;
        if (q_alpha_a > 0.01) {
            if (shadowAmount > 0.5 && containerMode < 2.5
                && q_px.y > q_ground - q_rad_a * 2.5) {
                float q_h_a = clamp((q_ground - q_pos_a.y)
                                       / max(q_res.y, 1.0), 0.0, 1.0);
                vec2 q_sd_a = (q_px - vec2(q_pos_a.x + 26.0 * q_h_a,
                    q_ground + q_rad_a * 0.16))
                    / vec2(q_rad_a * (1.05 + q_h_a * 0.8),
                           q_rad_a * 0.30 + 14.0);
                float q_sh_a = (1.0 / (1.0 + dot(q_sd_a, q_sd_a) * 1.6))
                    * (1.0 - q_h_a * 0.75) * q_alpha_a
                    * shadowAmount * 0.01;
                q_acc.rgb *= 1.0 - q_sh_a * 0.85;
                q_acc.a = max(q_acc.a, q_sh_a);
            }
            vec2 q_delta_a = q_px - q_pos_a;
            if (dot(q_delta_a, q_delta_a)
                < q_rad_a * q_rad_a * 2.1) {
                float q_cs_a = cos(-q_spin_a.x);
                float q_sn_a = sin(-q_spin_a.x);
                vec2 q_local_a = vec2(
                    q_cs_a * q_delta_a.x - q_sn_a * q_delta_a.y,
                    q_sn_a * q_delta_a.x + q_cs_a * q_delta_a.y);
                q_local_a.x /= 1.0 + q_spin_a.z * 0.55;
                q_local_a.y /= max(1.0 - q_spin_a.z, 0.35);
                float q_sdf_a;
                int q_shape_a = int(floor(q_aux_a.z + 0.5));
                if (q_shape_a == 1) {
                    vec2 q_half_a = vec2(
                        q_rad_a * (q_aux_a.y == 1.0 ? 1.55 : 0.92),
                        q_rad_a * 0.78);
                    vec2 q_d_a = abs(q_local_a) - q_half_a
                                  + q_rad_a * 0.22;
                    q_sdf_a = length(max(q_d_a, vec2(0.0)))
                        + min(max(q_d_a.x, q_d_a.y), 0.0)
                        - q_rad_a * 0.22;
                } else if (q_shape_a == 2) {
                    float q_seg_a = 1.0471976;
                    float q_a_a = mod(atan(q_local_a.y, q_local_a.x),
                                         q_seg_a) - q_seg_a * 0.5;
                    q_sdf_a = cos(q_a_a) * length(q_local_a)
                               - q_rad_a * 0.88;
                } else {
                    q_sdf_a = length(q_local_a) - q_rad_a;
                }
                float q_aa_a = 1.0 - smoothstep(-1.2, 1.2, q_sdf_a);
                if (q_aa_a > 0.003) {
                    float q_hue_a = fract(float(0) * 2.197 + seed * 0.1731);
                    vec3 q_col_a = vec3(q_hue_a, fract(q_hue_a * 7.31),
                                           fract(q_hue_a * 13.73));
                    q_col_a = q_col_a * q_col_a * 1.5 + 0.08;
                    int q_pal = int(floor(colorPalette + 0.5));
                    if (q_pal == 1) q_col_a = mix(vec3(0.85, 0.18, 0.05),
                        vec3(0.16, 0.03, 0.36), q_hue_a);
                    else if (q_pal == 2) q_col_a = mix(vec3(0.01, 0.52, 0.70),
                        vec3(0.01, 0.05, 0.45), q_hue_a);
                    else if (q_pal == 3) q_col_a = vec3(mix(0.02, 0.82, q_hue_a));
                    else if (q_pal == 5) q_col_a = mix(colorA.rgb, colorB.rgb, q_hue_a);
                    else if (q_pal == 4) q_col_a *= 1.4;
                    if (q_aux_a.y == 5.0)
                        q_col_a = mix(q_col_a, vec3(0.10),
                            smoothstep(2.2, 3.4, q_t - float(0) * spawnStagger));
                    vec2 q_ln_a = q_local_a / max(q_rad_a, 1.0);
                    if (bodyShape > 2.5 && bodyShape < 3.5) {
                        vec2 q_suv_a = vec2(fract(float(0) * 0.37 + seed * 0.11),
                            fract(float(0) * 0.53 + 0.21)) * 0.55
                            + (q_ln_a * 0.5 + 0.5) * 0.42;
                        vec4 q_spr_a = aurea_unpremultiply(textureLod(
                            aurea_source, clamp(q_suv_a, vec2(0.01), vec2(0.99)), 0.0));
                        q_col_a = mix(q_col_a, q_spr_a.rgb, 0.92);
                    }
                    float q_grad_a = clamp(0.72 - q_ln_a.y * 0.38, 0.35, 1.25);
                    float q_spec_a = max(0.0, 1.0
                        - length(q_ln_a - vec2(-0.34, -0.42)) * 1.9);
                    q_spec_a *= q_spec_a;
                    q_col_a *= mix(1.0, q_grad_a, glossAmount * 0.01);
                    q_col_a += vec3(q_spec_a * glossAmount * 0.0055);
                    q_col_a *= 1.0 - smoothstep(0.55, 1.0, length(q_ln_a))
                                  * glossAmount * 0.0022;
                    if (outlineWidth > 0.1) {
                        float q_ol_a = smoothstep(-outlineWidth - 1.0,
                            -outlineWidth + 1.0, q_sdf_a);
                        q_col_a = mix(q_col_a, vec3(0.006, 0.008, 0.012),
                                         q_ol_a);
                    }
                    float q_a_a = q_aa_a * q_alpha_a;
                    q_acc.rgb = q_col_a * q_a_a
                              + q_acc.rgb * (1.0 - q_a_a);
                    q_acc.a = q_a_a + q_acc.a * (1.0 - q_a_a);
                }
            }
        }
    }

    // body 1
    if (float(1) < bodyCount) {
        vec4 q_sim_b = vec4(0.0);
        vec4 q_spin_b = vec4(0.0, 0.0, 0.0, 0.9);
        vec4 q_aux_b = vec4(bodySize * 0.5 / 1080.0, 0.0, 0.0, 0.5);
#if AUREA_COMPUTE_VALID
        q_sim_b = aurea_load_bodies(1u);
        q_spin_b = aurea_load_spin(1u);
        q_aux_b = aurea_load_aux(1u);
#else
        q_sim_b = vec4(spawnPoint.x * 1.7778
            + (float(1) / max(bodyCount - 1.0, 1.0) - 0.5)
              * spawnWidth / 1080.0,
            spawnPoint.y + sin(q_t * 1.3 + float(1)) * 0.03, 0.0, 0.0);
        q_aux_b.z = bodyShape < 0.5
            ? floor(fract(float(1) * 4.0) * 2.99) : bodyShape - 1.0;
#endif
        vec2 q_pos_b = vec2(q_sim_b.x / 1.7778 * q_res.x,
                               q_sim_b.y * q_res.y);
        float q_rad_b = q_aux_b.x * q_res.y;
        float q_alpha_b = q_spin_b.w;
        if (q_alpha_b > 0.01) {
            if (shadowAmount > 0.5 && containerMode < 2.5
                && q_px.y > q_ground - q_rad_b * 2.5) {
                float q_h_b = clamp((q_ground - q_pos_b.y)
                                       / max(q_res.y, 1.0), 0.0, 1.0);
                vec2 q_sd_b = (q_px - vec2(q_pos_b.x + 26.0 * q_h_b,
                    q_ground + q_rad_b * 0.16))
                    / vec2(q_rad_b * (1.05 + q_h_b * 0.8),
                           q_rad_b * 0.30 + 14.0);
                float q_sh_b = (1.0 / (1.0 + dot(q_sd_b, q_sd_b) * 1.6))
                    * (1.0 - q_h_b * 0.75) * q_alpha_b
                    * shadowAmount * 0.01;
                q_acc.rgb *= 1.0 - q_sh_b * 0.85;
                q_acc.a = max(q_acc.a, q_sh_b);
            }
            vec2 q_delta_b = q_px - q_pos_b;
            if (dot(q_delta_b, q_delta_b)
                < q_rad_b * q_rad_b * 2.1) {
                float q_cs_b = cos(-q_spin_b.x);
                float q_sn_b = sin(-q_spin_b.x);
                vec2 q_local_b = vec2(
                    q_cs_b * q_delta_b.x - q_sn_b * q_delta_b.y,
                    q_sn_b * q_delta_b.x + q_cs_b * q_delta_b.y);
                q_local_b.x /= 1.0 + q_spin_b.z * 0.55;
                q_local_b.y /= max(1.0 - q_spin_b.z, 0.35);
                float q_sdf_b;
                int q_shape_b = int(floor(q_aux_b.z + 0.5));
                if (q_shape_b == 1) {
                    vec2 q_half_b = vec2(
                        q_rad_b * (q_aux_b.y == 1.0 ? 1.55 : 0.92),
                        q_rad_b * 0.78);
                    vec2 q_d_b = abs(q_local_b) - q_half_b
                                  + q_rad_b * 0.22;
                    q_sdf_b = length(max(q_d_b, vec2(0.0)))
                        + min(max(q_d_b.x, q_d_b.y), 0.0)
                        - q_rad_b * 0.22;
                } else if (q_shape_b == 2) {
                    float q_seg_b = 1.0471976;
                    float q_a_b = mod(atan(q_local_b.y, q_local_b.x),
                                         q_seg_b) - q_seg_b * 0.5;
                    q_sdf_b = cos(q_a_b) * length(q_local_b)
                               - q_rad_b * 0.88;
                } else {
                    q_sdf_b = length(q_local_b) - q_rad_b;
                }
                float q_aa_b = 1.0 - smoothstep(-1.2, 1.2, q_sdf_b);
                if (q_aa_b > 0.003) {
                    float q_hue_b = fract(float(1) * 2.197 + seed * 0.1731);
                    vec3 q_col_b = vec3(q_hue_b, fract(q_hue_b * 7.31),
                                           fract(q_hue_b * 13.73));
                    q_col_b = q_col_b * q_col_b * 1.5 + 0.08;
                    int q_pal = int(floor(colorPalette + 0.5));
                    if (q_pal == 1) q_col_b = mix(vec3(0.85, 0.18, 0.05),
                        vec3(0.16, 0.03, 0.36), q_hue_b);
                    else if (q_pal == 2) q_col_b = mix(vec3(0.01, 0.52, 0.70),
                        vec3(0.01, 0.05, 0.45), q_hue_b);
                    else if (q_pal == 3) q_col_b = vec3(mix(0.02, 0.82, q_hue_b));
                    else if (q_pal == 5) q_col_b = mix(colorA.rgb, colorB.rgb, q_hue_b);
                    else if (q_pal == 4) q_col_b *= 1.4;
                    if (q_aux_b.y == 5.0)
                        q_col_b = mix(q_col_b, vec3(0.10),
                            smoothstep(2.2, 3.4, q_t - float(1) * spawnStagger));
                    vec2 q_ln_b = q_local_b / max(q_rad_b, 1.0);
                    if (bodyShape > 2.5 && bodyShape < 3.5) {
                        vec2 q_suv_b = vec2(fract(float(1) * 0.37 + seed * 0.11),
                            fract(float(1) * 0.53 + 0.21)) * 0.55
                            + (q_ln_b * 0.5 + 0.5) * 0.42;
                        vec4 q_spr_b = aurea_unpremultiply(textureLod(
                            aurea_source, clamp(q_suv_b, vec2(0.01), vec2(0.99)), 0.0));
                        q_col_b = mix(q_col_b, q_spr_b.rgb, 0.92);
                    }
                    float q_grad_b = clamp(0.72 - q_ln_b.y * 0.38, 0.35, 1.25);
                    float q_spec_b = max(0.0, 1.0
                        - length(q_ln_b - vec2(-0.34, -0.42)) * 1.9);
                    q_spec_b *= q_spec_b;
                    q_col_b *= mix(1.0, q_grad_b, glossAmount * 0.01);
                    q_col_b += vec3(q_spec_b * glossAmount * 0.0055);
                    q_col_b *= 1.0 - smoothstep(0.55, 1.0, length(q_ln_b))
                                  * glossAmount * 0.0022;
                    if (outlineWidth > 0.1) {
                        float q_ol_b = smoothstep(-outlineWidth - 1.0,
                            -outlineWidth + 1.0, q_sdf_b);
                        q_col_b = mix(q_col_b, vec3(0.006, 0.008, 0.012),
                                         q_ol_b);
                    }
                    float q_a_b = q_aa_b * q_alpha_b;
                    q_acc.rgb = q_col_b * q_a_b
                              + q_acc.rgb * (1.0 - q_a_b);
                    q_acc.a = q_a_b + q_acc.a * (1.0 - q_a_b);
                }
            }
        }
    }
    return q_acc;
}
