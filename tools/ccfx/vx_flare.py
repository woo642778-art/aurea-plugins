"""VX lens flares (independent counterparts of the Video Copilot Optical Flares plug-in; own element designs,
maths and presets, no vendor lens files or textures).

VX Optical Flares (shader3d)
  A point-source flare built from 13 element families laid on the optical axis (light -> optical centre -> beyond):
  glow, hot core, anamorphic streaks, star rays with random lengths, spike ball (angular noise), chromatic halo ring,
  polygonal iris ghosts (aperture blades, roundness, caustic rim, fill, chromatic split, random hue), multi-iris
  clusters, hoop arc, caustic orb, sparkles, stripe and glint. The light follows a 2D point or a linked 3D light /
  null through the scene camera. Obscuration by another layer (area-sampled around the light), edge fade, flicker,
  procedural lens dirt revealed by the flare, tint and three render modes.

  Source "Image Highlights" (formerly a separate Auto plugin, now one effect like the original):
  an image-driven flare: bright parts of the frame (soft-knee threshold) are mirrored through the optical centre
  into a chain of ghosts with radial chromatic distortion and a halo ring, blurred, modulated by an angular
  starburst and lens dirt, plus an anamorphic streak of the highlights.
"""
from lib import F, I, A, PT, C, B, E, LI, LY, vis, visall
from gx_common import GL, fx
from vx_common import VX
from qlib import gauss_hv, dir_chain

FL = r"""
// ---- flare element library (layer px; q_k = size scale) ----
float fl_poly(vec2 q_d, float q_r, float q_n, float q_rot, float q_round) {   // normalised radius 1 at the edge
    float q_l = length(q_d) / max(q_r, 1e-3);
    if (q_n < 2.5) return q_l;
    float q_a = atan(q_d.y, q_d.x) - q_rot;
    float q_s = 6.2831853 / q_n;
    float q_m = mod(q_a, q_s) - q_s * 0.5;
    float q_p = q_l * cos(q_m) / cos(q_s * 0.5);
    return mix(q_p, q_l, clamp(q_round, 0.0, 1.0));
}
float fl_shape(float q_q, float q_soft, float q_rim, float q_fill) {
    float q_e = max(q_soft, 0.01);
    float q_in = 1.0 - smoothstep(1.0 - q_e, 1.0, q_q);
    float q_ri = exp(-pow((q_q - 1.0 + q_e * 0.5) / (q_e * 0.6 + 0.02), 2.0));
    return q_in * q_fill + q_ri * q_rim;
}
vec3 fl_hue(float q_h) { return clamp(abs(fract(q_h + vec3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }
"""

FL_MAIN = r"""
vec2 fl_light(out float q_vis) {
    q_vis = 1.0;
    vec2 q_l = aurea_layer_uv(flarePos) * aurea.layer.xy;
    if (aurea_layer_valid(lightLayer)) {
        vec3 q_w = aurea_layer_position(lightLayer);
        vec3 q_c = aurea_world_to_comp(q_w);
        if (q_c.z <= 0.0) { q_vis = 0.0; return q_l; }
        // comp px -> render uv through the documented, affine aurea_comp_px, then -> layer px
        vec2 q_c0 = aurea_comp_px(vec2(0.0));
        mat2 q_J = mat2(aurea_comp_px(vec2(1.0, 0.0)) - q_c0, aurea_comp_px(vec2(0.0, 1.0)) - q_c0);
        vec2 q_ru = inverse(q_J) * (q_c.xy - q_c0);
        q_l = aurea_layer_uv(q_ru) * aurea.layer.xy;
        // distance scales the flare a little, like a light moving away
        float q_z = aurea_world_to_view(q_w).z;
        q_vis = clamp(depthScale > 0.5 ? aurea.lens.w / max(q_z, 1.0) : 1.0, 0.25, 4.0);
    }
    return q_l;
}
float fl_obscure(vec2 q_l) {
    if (!obscureLayer_connected || obscureAmt <= 0.0) return 1.0;
    float q_r = obscureSize * aurea.layer.x / 1920.0;
    float q_o = 0.0;
    for (int q_i = 0; q_i < 13; ++q_i) {   // sunflower disc
        float q_t = float(q_i) / 13.0;
        float q_a = float(q_i) * 2.39996323;
        vec2 q_p = q_l + vec2(cos(q_a), sin(q_a)) * sqrt(q_t) * q_r;
        vec4 q_s = texture(obscureLayer, q_p / aurea.layer.xy);
        q_o += obscureChannel < 0.5 ? q_s.a : dot(aurea_unpremultiply(q_s).rgb, vec3(0.2126, 0.7152, 0.0722)) * q_s.a;
    }
    q_o /= 13.0;
    return 1.0 - clamp(q_o * obscureAmt * 0.01, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = vx_px(uv);
    float q_k = aurea.layer.x / 1920.0 * scale * 0.01;
    float q_t = aurea.time.x;
    float q_vis;
    vec2 q_L = fl_light(q_vis);
    vec2 q_C = aurea_layer_uv(flareCenter) * aurea.layer.xy;
    vec2 q_ax = q_C - q_L;
    float q_ext = length(aurea.layer.xy) * 0.5;
    // edge fade: off-screen lights fade out over edgeFade px
    vec2 q_in = min(q_L, aurea.layer.xy - q_L);
    float q_ed = edgeFade > 0.0 ? clamp(min(q_in.x, q_in.y) / (edgeFade * aurea.layer.x / 1920.0) + 1.0, 0.0, 1.0) : 1.0;
    float q_fl = 1.0;
    if (flicker > 0.0) q_fl = 1.0 - flicker * 0.01 * (0.5 + 0.5 * q_noise(vec3(q_t * flickerSpeed, seed, 1.7)));
    float q_I = brightness * 0.01 * q_vis * q_ed * q_fl * fl_obscure(q_L);
    vec3 q_acc = vec3(0.0);
    vec2 q_d = q_p - q_L; float q_r = length(q_d);
    float q_ang = atan(q_d.y, q_d.x);
    if (q_I > 0.0 && (flareSource < 0.5 || flareSource > 1.5)) {
    // glow and core
    if (glowOn > 0.5) {
        float q_g = max(glowSize * q_k, 1.0);
        float q_x = q_r / q_g;
        q_acc += glowColor.rgb * glowBright * 0.01 * (exp(-q_x * 4.0) * 0.55 + 0.45 / (1.0 + q_x * q_x * 16.0)) * (1.0 - smoothstep(2.5, 4.0, q_x));
    }
    if (coreOn > 0.5) {
        float q_x = q_r / max(coreSize * q_k, 0.5);
        q_acc += coreColor.rgb * coreBright * 0.01 * exp(-q_x * q_x * 2.0);
    }
    // anamorphic streaks: a thin hot line over a wider soft band
    if (streakOn > 0.5) {
        mat2 q_m = mat2(cos(streakAngle), -sin(streakAngle), sin(streakAngle), cos(streakAngle));
        vec2 q_s = q_m * q_d;
        float q_len = max(streakLen * q_k, 1.0); float q_th = max(streakThick * q_k, 0.3);
        float q_al = 1.0 / (1.0 + pow(abs(q_s.x) / (q_len * 0.25), 1.6));
        float q_v = exp(-abs(q_s.y) / q_th) + 0.25 * exp(-abs(q_s.y) / (q_th * 8.0)) * streakSoft * 0.01;
        int q_n = clamp(int(streakCount + 0.5), 1, 3);
        float q_sum = q_al * q_v;
        for (int q_i = 1; q_i < 3; ++q_i) {   // fainter parallel copies
            if (q_i >= q_n) break;
            float q_o = float(q_i) * q_th * 6.0;
            q_sum += 0.35 / float(q_i) * q_al * (exp(-abs(q_s.y - q_o) / q_th) + exp(-abs(q_s.y + q_o) / q_th));
        }
        q_acc += streakColor.rgb * streakBright * 0.01 * q_sum;
    }
    // star rays with random lengths
    if (raysOn > 0.5) {
        float q_n = clamp(floor(raysCount + 0.5), 2.0, 64.0);
        float q_s = 6.2831853 / q_n;
        float q_a = q_ang - raysRot;
        float q_i0 = floor(q_a / q_s + 0.5);
        float q_sum = 0.0;
        for (int q_j = -1; q_j <= 1; ++q_j) {
            float q_i = q_i0 + float(q_j);
            float q_id = mod(q_i, q_n);
            float q_rl = 1.0 - raysRandom * 0.01 * q_hash3(vec3(q_id, seed, 21.0)).x;
            float q_da = q_a - q_i * q_s;
            float q_perp = abs(sin(q_da)) * q_r;
            if (cos(q_da) <= 0.0) continue;
            float q_len = max(raysLen * q_k * q_rl, 1.0);
            float q_th = max(raysThick * q_k, 0.3) * (1.0 + q_r / q_len * 0.5);
            q_sum += exp(-q_perp / q_th) * exp(-q_r / (q_len * 0.35));
        }
        q_acc += raysColor.rgb * raysBright * 0.01 * q_sum;
    }
    // spike ball: angular ridged noise, slowly evolving
    if (spikeOn > 0.5) {
        vec2 q_dir = vec2(cos(q_ang), sin(q_ang));
        float q_n = 1.0 - abs(q_noise(vec3(q_dir * spikeDensity * 0.25, q_t * animSpeed * 0.1 + seed)));
        float q_n2 = 1.0 - abs(q_noise(vec3(q_dir * spikeDensity * 0.6, q_t * animSpeed * 0.13 + seed * 2.0)));
        float q_sp = pow(q_n, spikeSharp) * 0.7 + pow(q_n2, spikeSharp * 1.5) * 0.5;
        float q_len = max(spikeLen * q_k, 1.0);
        q_acc += spikeColor.rgb * spikeBright * 0.01 * q_sp * exp(-q_r / (q_len * 0.4)) * smoothstep(0.0, 6.0 * q_k, q_r);
    }
    // chromatic halo ring around the light
    if (haloOn > 0.5) {
        float q_R = haloRadius * q_k; float q_w = max(haloWidth * q_k, 0.5);
        float q_ch = haloChroma * 0.01;
        vec3 q_rr = vec3(q_R * (1.0 + q_ch * 0.12), q_R, q_R * (1.0 - q_ch * 0.12));
        vec3 q_v = exp(-pow((vec3(q_r) - q_rr) / q_w, vec3(2.0)));
        q_acc += haloColor.rgb * haloBright * 0.01 * mix(vec3(dot(q_v, vec3(0.3333))), q_v, clamp(q_ch * 2.0, 0.0, 1.0));
    }
    // iris ghosts along the axis
    if (ghostOn > 0.5) {
        int q_n = clamp(int(ghostCount + 0.5), 1, 16);
        float q_sides = floor(ghostSides + 0.5);
        for (int q_i = 0; q_i < 16; ++q_i) {
            if (q_i >= q_n) break;
            vec3 q_h = q_hash3(vec3(float(q_i), seed, 3.0));
            vec3 q_h2 = q_hash3(vec3(float(q_i), seed, 7.0));
            float q_tt = mix(1.0 - ghostSpread * 0.5, 1.0 + ghostSpread * 0.5, q_h.x);
            float q_sz = ghostSize * q_k * mix(1.0, 0.25 + 1.5 * q_h.y, ghostSizeRand * 0.01) * (0.6 + 0.4 * abs(q_tt - 1.0) + 0.3);
            vec3 q_col = mix(ghostColor.rgb, fl_hue(q_h.z) * 0.9 + 0.1, ghostColorRand * 0.01);
            float q_br = mix(1.0, 0.2 + q_h2.x, 0.6) / (1.0 + q_sz / (120.0 * q_k + 1.0));
            vec3 q_v;
            for (int q_c = 0; q_c < 3; ++q_c) {
                float q_ca = (float(q_c) - 1.0) * ghostChroma * 0.01 * 0.06;
                vec2 q_g = q_L + q_ax * (q_tt + q_ca);
                float q_q = fl_poly(q_p - q_g, q_sz * (1.0 + q_ca * 2.0), q_sides, ghostRot, ghostRound * 0.01);
                q_v[q_c] = fl_shape(q_q, ghostSoft * 0.01, ghostRim * 0.01, ghostFill * 0.01);
            }
            q_acc += q_col * q_v * q_br * ghostBright * 0.01;
        }
    }
    // multi-iris: a cluster of small apertures around one axis position
    if (irisOn > 0.5) {
        int q_n = clamp(int(irisCount + 0.5), 1, 24);
        for (int q_i = 0; q_i < 24; ++q_i) {
            if (q_i >= q_n) break;
            vec3 q_h = q_hash3(vec3(float(q_i), seed, 13.0));
            vec2 q_perp = normalize(vec2(-q_ax.y, q_ax.x) + 1e-5);
            vec2 q_g = q_L + q_ax * (irisPos + (q_h.x - 0.5) * irisSpread) + q_perp * (q_h.y - 0.5) * irisSpread * 0.25 * length(q_ax);
            float q_sz = irisSize * q_k * (0.5 + q_h.z);
            float q_q = fl_poly(q_p - q_g, q_sz, floor(ghostSides + 0.5), ghostRot, 0.2);
            q_acc += mix(irisColor.rgb, fl_hue(q_h.x + q_h.y) , 0.3) * fl_shape(q_q, 0.25, 0.4, 0.6) * irisBright * 0.01;
        }
    }
    // hoop: a wide arc around the optical centre facing the light
    if (hoopOn > 0.5) {
        vec2 q_hc = q_C + (q_C - q_L) * 0.15;
        vec2 q_hd = q_p - q_hc; float q_hr = length(q_hd);
        float q_R = hoopRadius * q_k; float q_w = max(hoopWidth * q_k, 0.5);
        vec2 q_fd = normalize(q_L - q_hc + 1e-4);
        float q_c = dot(q_hd / max(q_hr, 1e-4), q_fd);
        float q_arc = smoothstep(cos(radians(hoopArc)), 1.0, q_c);
        vec3 q_v;
        for (int q_c3 = 0; q_c3 < 3; ++q_c3) {
            float q_rr = q_R * (1.0 + (float(q_c3) - 1.0) * hoopChroma * 0.01 * 0.05);
            q_v[q_c3] = exp(-pow((q_hr - q_rr) / q_w, 2.0));
        }
        float q_dist = clamp(length(q_ax) / q_ext, 0.0, 1.0);
        q_acc += hoopColor.rgb * q_v * q_arc * hoopBright * 0.01 * (0.3 + q_dist);
    }
    // caustic orb on the far side
    if (orbOn > 0.5) {
        vec2 q_g = q_L + q_ax * orbPos;
        float q_sz = orbSize * q_k;
        vec2 q_od = (q_p - q_g) / max(q_sz, 1.0);
        float q_q = length(q_od);
        float q_tex = 1.0 + orbTexture * 0.01 * q_fbm(vec3(q_od * 3.0, seed + q_t * animSpeed * 0.05), 3, 0.5, 2.0);
        float q_v = (smoothstep(1.0, 0.85, q_q) * 0.35 + exp(-pow((q_q - 0.92) / 0.06, 2.0)) * 0.8) * q_tex;
        q_acc += orbColor.rgb * orbBright * 0.01 * max(q_v, 0.0);
    }
    // sparkles near the light
    if (sparkOn > 0.5 && q_r < sparkRadius * q_k * 1.2) {
        float q_cs = max(sparkRadius * q_k / max(sparkDensity, 1.0), 2.0);
        vec2 q_g = q_p / q_cs; vec2 q_gi = floor(q_g);
        float q_sum = 0.0;
        for (int q_j = -1; q_j <= 1; ++q_j) for (int q_i = -1; q_i <= 1; ++q_i) {
            vec2 q_c = q_gi + vec2(float(q_i), float(q_j));
            vec3 q_h = q_hash3(vec3(q_c, seed + 41.0));
            vec2 q_sp = (q_c + q_h.xy) * q_cs;
            float q_tw = 0.5 + 0.5 * sin(q_t * animSpeed * (1.0 + q_h.z * 3.0) + q_h.z * 40.0);
            float q_fall = exp(-length(q_sp - q_L) / (sparkRadius * q_k * 0.4));
            float q_dd = length(q_p - q_sp) / max(sparkSize * q_k, 0.3);
            q_sum += exp(-q_dd * q_dd) * mix(1.0, q_tw, sparkTwinkle * 0.01) * q_fall;
        }
        q_acc += sparkColor.rgb * sparkBright * 0.01 * q_sum;
    }
    // stripe through the light
    if (stripeOn > 0.5) {
        vec2 q_dir = vec2(cos(stripeAngle), sin(stripeAngle));
        float q_al = dot(q_d, q_dir); float q_pp = abs(dot(q_d, vec2(-q_dir.y, q_dir.x)));
        q_acc += stripeColor.rgb * stripeBright * 0.01 * exp(-q_pp / max(stripeThick * q_k, 0.3))
               / (1.0 + pow(abs(q_al) / max(stripeLen * q_k * 0.3, 1.0), 2.0));
    }
    // four-point glint
    if (glintOn > 0.5) {
        mat2 q_m = mat2(cos(glintRot), -sin(glintRot), sin(glintRot), cos(glintRot));
        vec2 q_s = abs(q_m * q_d) / max(glintSize * q_k, 1.0);
        float q_v = exp(-q_s.y * 60.0) * exp(-q_s.x * 3.0) + exp(-q_s.x * 60.0) * exp(-q_s.y * 3.0);
        q_acc += glintColor.rgb * glintBright * 0.01 * q_v;
    }
    q_acc *= q_I * tint.rgb;
    // lens dirt revealed by the flare's light around the source
    if (dirtOn > 0.5) {
        float q_ds = max(dirtScale * aurea.layer.x / 1920.0, 4.0);
        vec2 q_dp = q_p / q_ds;
        vec4 q_c1 = q_cell(vec3(q_dp, seed), 1.0);
        vec4 q_c2 = q_cell(vec3(q_dp * 2.7 + 13.0, seed + 1.0), 1.0);
        float q_spots = smoothstep(0.32, 0.05, q_c1.x) * (0.4 + 0.6 * q_hash3(vec3(floor(q_dp), seed)).x)
                      + smoothstep(0.22, 0.04, q_c2.x) * 0.5;
        float q_smudge = q_fbm(vec3(q_dp * 0.35, seed * 0.3), 4, 0.55, 2.0) * 0.5 + 0.5;
        float q_dirt = q_spots * 0.8 + smoothstep(0.45, 0.9, q_smudge) * 0.6;
        float q_rev = exp(-q_r / (max(dirtSpread * aurea.layer.x / 1920.0, 1.0)));
        q_acc += mix(glowColor.rgb, vec3(1.0), 0.4) * q_dirt * q_rev * dirtAmount * 0.01 * q_I * tint.rgb;
    }
    }
    if (flareSource > 0.5) q_acc += af_image(uv);
    if (int(render + 0.5) == 4) return vec4(texture(afb, uv).rgb, 1.0);
    int q_rm = int(render + 0.5);
    float q_la = clamp(max(q_acc.r, max(q_acc.g, q_acc.b)), 0.0, 1.0);
    if (q_rm == 1) return vec4(q_acc, 1.0);
    if (q_rm == 2) return vec4(q_acc, q_la);
    if (q_rm == 3) return vec4(q_src.rgb + q_acc - q_src.rgb * clamp(q_acc, 0.0, 1.0), q_src.a + q_la * (1.0 - q_src.a));
    return vec4(q_src.rgb + q_acc, max(q_src.a, q_la));
}
"""


def _el(key, label, on, bright, color, extra):
    return [B(f"{key}On", label, on)] + visall(
        [F(f"{key}Bright", f"{label} Brightness", bright, 0, 1000), C(f"{key}Color", f"{label} Color", color)]
        + extra, f"{key}On", True)


def lens_flares():
    p = [E("flareSource", "Source", ["Light Position (2D / 3D light)", "Image Highlights", "Both"], 0),
         PT("flarePos", "Light Position", (0.3, 0.3)), PT("flareCenter", "Optical Center", (0.5, 0.5)),
         LY("lightLayer", "Light / Null Layer (follows 3D)", ("light", "null")),
         B("depthScale", "Scale With 3D Distance", False),
         F("brightness", "Brightness", 100, 0, 1000), F("scale", "Scale", 100, 1, 1000),
         C("tint", "Color Tint", "#FFFFFF"),
         F("flicker", "Flicker", 0, 0, 100), F("flickerSpeed", "Flicker Speed", 10, 0, 100),
         F("animSpeed", "Animation Speed", 1, 0, 50), I("seed", "Random Seed", 1, 0, 9999),
         F("edgeFade", "Off-screen Fade (px)", 250, 0, 5000),
         LI("obscureLayer", "Obscuration Layer"),
         E("obscureChannel", "Obscuration Channel", ["Alpha", "Luminance"], 0),
         F("obscureAmt", "Obscuration Amount", 100, 0, 100), F("obscureSize", "Obscuration Size", 30, 0, 1000)]
    p += _el("glow", "Glow", True, 100, "#FFD9A8", [F("glowSize", "Glow Size", 420, 1, 5000)])
    p += _el("core", "Hot Core", True, 160, "#FFFFFF", [F("coreSize", "Core Size", 36, 1, 2000)])
    p += _el("streak", "Streak", True, 70, "#7FB2FF",
             [F("streakLen", "Streak Length", 1500, 1, 20000), F("streakThick", "Streak Thickness", 4, 0.3, 200),
              A("streakAngle", "Streak Angle", 0), I("streakCount", "Streak Layers", 2, 1, 3),
              F("streakSoft", "Streak Soft Band", 60, 0, 300)])
    p += _el("rays", "Star Rays", True, 45, "#FFE2C2",
             [F("raysLen", "Ray Length", 520, 1, 10000), I("raysCount", "Ray Count", 10, 2, 64),
              F("raysThick", "Ray Thickness", 2.5, 0.3, 100), F("raysRandom", "Ray Length Randomness", 60, 0, 100),
              A("raysRot", "Ray Rotation", 12)])
    p += _el("spike", "Spike Ball", False, 40, "#FFF2DE",
             [F("spikeLen", "Spike Length", 380, 1, 10000), F("spikeDensity", "Spike Density", 40, 1, 400),
              F("spikeSharp", "Spike Sharpness", 6, 1, 40)])
    p += _el("halo", "Halo Ring", True, 10, "#FFFFFF",
             [F("haloRadius", "Halo Radius", 300, 1, 10000), F("haloWidth", "Halo Width", 16, 0.5, 2000),
              F("haloChroma", "Halo Chroma", 45, 0, 100)])
    p += _el("ghost", "Iris Ghosts", True, 30, "#8FB8FF",
             [I("ghostCount", "Ghost Count", 9, 1, 16), F("ghostSize", "Ghost Size", 70, 1, 2000),
              F("ghostSizeRand", "Ghost Size Randomness", 70, 0, 100),
              F("ghostSpread", "Ghost Spread Along Axis", 1.7, 0, 4),
              I("ghostSides", "Aperture Blades (0 = round)", 6, 0, 12), A("ghostRot", "Aperture Rotation", 0),
              F("ghostRound", "Blade Roundness", 25, 0, 100), F("ghostSoft", "Ghost Softness", 25, 1, 100),
              F("ghostRim", "Caustic Rim", 45, 0, 300), F("ghostFill", "Ghost Fill", 35, 0, 200),
              F("ghostChroma", "Ghost Chromatic Split", 30, 0, 100),
              F("ghostColorRand", "Ghost Hue Randomness", 55, 0, 100)])
    p += _el("iris", "Multi-Iris Cluster", False, 25, "#B8FFD9",
             [I("irisCount", "Iris Count", 14, 1, 24), F("irisSize", "Iris Size", 20, 1, 1000),
              F("irisPos", "Iris Axis Position", 1.45, -2, 3), F("irisSpread", "Iris Spread", 0.5, 0, 3)])
    p += _el("hoop", "Hoop", False, 30, "#FFFFFF",
             [F("hoopRadius", "Hoop Radius", 650, 1, 20000), F("hoopWidth", "Hoop Width", 30, 0.5, 2000),
              F("hoopArc", "Hoop Arc (deg)", 55, 1, 180), F("hoopChroma", "Hoop Chroma", 70, 0, 100)])
    p += _el("orb", "Caustic Orb", True, 18, "#C9A8FF",
             [F("orbSize", "Orb Size", 150, 1, 5000), F("orbPos", "Orb Axis Position", 1.85, -2, 3),
              F("orbTexture", "Orb Texture", 40, 0, 100)])
    p += _el("spark", "Sparkles", False, 50, "#FFFFFF",
             [F("sparkRadius", "Sparkle Radius", 420, 1, 5000), F("sparkDensity", "Sparkle Density", 10, 1, 60),
              F("sparkSize", "Sparkle Size", 2.5, 0.3, 50), F("sparkTwinkle", "Sparkle Twinkle", 70, 0, 100)])
    p += _el("stripe", "Stripe", False, 40, "#FFFFFF",
             [F("stripeLen", "Stripe Length", 900, 1, 20000), F("stripeThick", "Stripe Thickness", 1.5, 0.3, 100),
              A("stripeAngle", "Stripe Angle", 90)])
    p += _el("glint", "Glint", False, 80, "#FFFFFF",
             [F("glintSize", "Glint Size", 140, 1, 3000), A("glintRot", "Glint Rotation", 45)])
    p += [B("dirtOn", "Lens Dirt", False)] + visall(
        [F("dirtAmount", "Dirt Amount", 40, 0, 400), F("dirtScale", "Dirt Scale", 90, 4, 2000),
         F("dirtSpread", "Dirt Reveal Spread", 600, 1, 20000)], "dirtOn", True)
    p += image_source_params()
    p += [E("render", "Render", ["Add over Layer", "Flare on Black", "Flare with Alpha", "Screen over Layer",
                                 "Highlights Bright Pass (check)"], 0)]
    presets = [
        {"id": "warm", "name": "Warm Studio Light", "set": {}},
        {"id": "anamorphic", "name": "Anamorphic Blue Streak",
         "set": {"streakBright": 180, "streakLen": 4000, "streakColor": "#3F86FF", "raysOn": False,
                 "glowColor": "#9CC4FF", "ghostColor": "#5F95FF", "ghostSides": 0, "ghostColorRand": 10,
                 "haloOn": False, "orbColor": "#6F8CFF"}},
        {"id": "sun", "name": "Sunburst", "set": {"spikeOn": True, "spikeBright": 70, "raysBright": 80,
                                                 "raysCount": 16, "raysLen": 900, "glowBright": 160,
                                                 "glowSize": 700, "streakOn": False, "hoopOn": True}},
        {"id": "scifi", "name": "Sci-Fi Ring Flare", "set": {"haloBright": 60, "haloRadius": 220, "haloWidth": 8,
                                                            "hoopOn": True, "hoopBright": 50, "irisOn": True,
                                                            "glowColor": "#7FFFE0", "streakColor": "#33FFD1",
                                                            "ghostColor": "#33FFD1"}},
        {"id": "glint", "name": "Subtle Glint", "set": {"glintOn": True, "streakOn": False, "raysOn": False,
                                                       "ghostOn": False, "haloOn": False, "orbOn": False,
                                                       "glowBright": 50, "glowSize": 160}},
        {"id": "space", "name": "Space Star", "set": {"raysCount": 4, "raysRandom": 0, "raysLen": 1600,
                                                     "raysThick": 1.5, "raysRot": 0, "raysBright": 120,
                                                     "sparkOn": True, "ghostOn": False, "orbOn": False,
                                                     "streakOn": False}},
        {"id": "vintage", "name": "Vintage Lens", "set": {"ghostSides": 5, "ghostRound": 10, "ghostCount": 14,
                                                         "ghostBright": 45, "ghostColorRand": 85, "dirtOn": True,
                                                         "dirtAmount": 70, "tint": "#FFE3C2", "streakOn": False}},
        {"id": "emerald", "name": "Emerald Spark", "set": {"glowColor": "#3DFF9B", "coreColor": "#E8FFF2",
                                                          "raysColor": "#9BFFC8", "streakColor": "#2BFF8C",
                                                          "ghostColor": "#2BFF8C", "sparkOn": True,
                                                          "glintOn": True}},
        {"id": "hl-clean", "name": "Highlights: Clean Ghosts", "set": {"flareSource": 1, "imgDirt": 0, "imgStarburst": 20}},
        {"id": "hl-dirty", "name": "Highlights: Dirty Lens", "set": {"flareSource": 1, "imgDirt": 120, "imgGhostBlur": 12}},
        {"id": "hl-anamorphic", "name": "Highlights: Anamorphic", "set": {"flareSource": 1, "imgStreakBright": 200,
                                                                         "imgStreakLen": 2400, "imgGhostBright": 30}},
        {"id": "hl-night", "name": "Highlights: Night City Lights", "set": {"flareSource": 1, "imgThreshold": 55,
                                                                           "imgGhostCount": 7, "imgGhostColorize": 85,
                                                                           "imgStreakBright": 90}},
        {"id": "both-sun", "name": "Light + Highlights", "set": {"flareSource": 2, "imgIntensity": 60}},
    ]
    return fx("optical-flares", "VX Optical Flares", "Optical Flares", "Light",
              "Point-source lens flare from 13 element families on the optical axis: glow, hot core, anamorphic "
              "streaks, star rays with random lengths, spike ball, chromatic halo, polygonal iris ghosts (blades, "
              "roundness, caustic rim, fill, chromatic split, random hue), multi-iris cluster, hoop arc, caustic orb, "
              "sparkles, stripe and glint. Follows a 2D point or a 3D light / null through the scene camera, with "
              "obscuration by a layer, off-screen fade, flicker, lens dirt, tint and render modes. Source: the light "
              "position, the image's own highlights (soft-knee threshold mirrored through the optical centre into "
              "chromatic ghosts, halo, starburst, dirt and an anamorphic streak) or both.",
              p, _flare_graph(), kind="shader3d", presets=presets, texture_params=True)


def _flare_graph():
    g = GL()
    g.add(AF_BRIGHT, "afb", 0.5)
    g.add(AF_GHOST, "afg", 0.5, ["afb"])
    gv = gauss_hv(g, "afg", "afg", "imgGhostBlur * aurea.layer.x / 1920.0", 0.25, src_scale=0.5)
    st = dir_chain(g, "afs", "afb", "vec2(cos(imgStreakAngle), sin(imgStreakAngle))",
                   "imgStreakLen * aurea.layer.x / 1920.0", "true", 0.25, True, "", 4)
    return g.final(VX + FL + AF_IMAGE + FL_MAIN, ["afb", gv, st])


# ======================================================================== image-driven source (Source: Image Highlights)
AF_BRIGHT = VX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_c = aurea_unpremultiply(q_s).rgb * q_s.a;
    float q_b = max(q_c.r, max(q_c.g, q_c.b));
    float q_t = imgThreshold * 0.01; float q_kn = max(imgKnee * 0.01, 1e-3);
    float q_s2 = clamp(q_b - q_t + q_kn, 0.0, 2.0 * q_kn);
    float q_w = max(q_s2 * q_s2 / (4.0 * q_kn), q_b - q_t) / max(q_b, 1e-4);
    float q_on = flareSource > 0.5 ? 1.0 : 0.0;
    return vec4(q_c * max(q_w, 0.0) * q_on, 1.0);
}
"""

AF_GHOST = VX + r"""
vec3 af_tap(vec2 q_u, vec2 q_dir, float q_ca) {   // chromatic tap of the bright pass
    return vec3(texture(afb, q_u + q_dir * q_ca).r, texture(afb, q_u).g, texture(afb, q_u - q_dir * q_ca).b);
}
vec4 aurea_main(vec2 uv) {
    if (flareSource < 0.5) return vec4(0.0, 0.0, 0.0, 1.0);
    vec2 q_c = flareCenter;
    vec2 q_base = q_c * 2.0 - uv;                               // mirrored through the optical centre
    vec2 q_dir = normalize(q_c - uv + 1e-5);
    float q_ca = imgChroma * 0.0004;
    vec3 q_acc = vec3(0.0);
    int q_n = clamp(int(imgGhostCount + 0.5), 0, 8);
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_n) break;
        vec2 q_u = q_base + (q_c - q_base) * (1.0 - float(q_i + 1) * imgGhostDispersal * 0.01 * 0.6);
        q_u = fract(q_u);
        float q_w = pow(1.0 - clamp(length(q_c - q_u) / 0.75, 0.0, 1.0), 6.0);
        vec3 q_tint = mix(vec3(1.0), q_spectrum(fract(float(q_i) * 0.23 + 0.1)) * 1.6, imgGhostColorize * 0.01);
        q_acc += af_tap(q_u, q_dir, q_ca * float(q_i + 1)) * q_w * q_tint;
    }
    q_acc *= imgGhostBright * 0.01;
    // halo: sample at a fixed radius toward the centre
    vec2 q_hu = fract(uv + q_dir * imgHaloWidth * 0.01);
    float q_hw = pow(1.0 - clamp(length(vec2(0.5) - q_hu) / 0.6, 0.0, 1.0), 5.0);
    q_acc += af_tap(q_hu, q_dir, q_ca * 3.0) * q_hw * imgHaloBright * 0.01;
    return vec4(q_acc, 1.0);
}
"""

AF_IMAGE = r"""
vec3 af_image(vec2 uv) {
    vec3 q_gh = texture(afgv, uv).rgb;
    vec3 q_st = texture(afs3, uv).rgb * imgStreakColor.rgb * imgStreakBright * 0.01;
    // starburst: angular modulation around the optical centre, slowly turning
    vec2 q_d = (uv - flareCenter) * vec2(aurea.layer.x / aurea.layer.y, 1.0);
    float q_a = atan(q_d.y, q_d.x);
    float q_sb = 1.0;
    if (imgStarburst > 0.0) {
        float q_r = q_a + aurea.time.x * imgBurstSpin * 0.1;
        float q_n = 0.5 + 0.5 * q_noise(vec3(cos(q_r) * 6.0, sin(q_r) * 6.0, seed));
        q_sb = mix(1.0, pow(q_n, 3.0) * 2.5 + 0.3, imgStarburst * 0.01);
    }
    float q_dirt = 1.0;
    if (imgDirt > 0.0) {
        vec2 q_dp = vx_px(uv) / max(imgDirtScale * aurea.layer.x / 1920.0, 4.0);
        vec4 q_c1 = q_cell(vec3(q_dp, seed), 1.0);
        float q_sp = smoothstep(0.3, 0.05, q_c1.x);
        float q_sm = smoothstep(0.4, 0.9, q_fbm(vec3(q_dp * 0.3, seed), 4, 0.55, 2.0) * 0.5 + 0.5);
        q_dirt = 1.0 + imgDirt * 0.01 * (q_sp * 1.5 + q_sm);
    }
    return (q_gh * q_sb * q_dirt + q_st) * tint.rgb * imgIntensity * 0.01;
}
"""


def image_source_params():
    return visall([
        F("imgIntensity", "Highlights: Intensity", 100, 0, 1000),
        F("imgThreshold", "Highlights: Threshold", 75, 0, 400), F("imgKnee", "Highlights: Threshold Knee", 20, 0, 100),
        I("imgGhostCount", "Highlights: Ghost Count", 5, 0, 8),
        F("imgGhostDispersal", "Highlights: Ghost Dispersal", 35, 1, 100),
        F("imgGhostBright", "Highlights: Ghost Brightness", 40, 0, 1000),
        F("imgGhostColorize", "Highlights: Ghost Colorize", 35, 0, 100),
        F("imgGhostBlur", "Highlights: Ghost Blur", 6, 0, 200),
        F("imgHaloWidth", "Highlights: Halo Radius", 45, 0, 100),
        F("imgHaloBright", "Highlights: Halo Brightness", 40, 0, 1000),
        F("imgChroma", "Highlights: Chromatic Distortion", 30, 0, 200),
        F("imgStreakBright", "Highlights: Streak Brightness", 60, 0, 1000),
        F("imgStreakLen", "Highlights: Streak Length", 900, 0, 8000),
        A("imgStreakAngle", "Highlights: Streak Angle", 0), C("imgStreakColor", "Highlights: Streak Color", "#7FB2FF"),
        F("imgStarburst", "Highlights: Starburst", 50, 0, 100), F("imgBurstSpin", "Highlights: Starburst Spin", 2, -100, 100),
        F("imgDirt", "Highlights: Lens Dirt", 30, 0, 400), F("imgDirtScale", "Highlights: Dirt Scale", 90, 4, 2000),
    ], "flareSource", [1, 2])


EFFECTS = [lens_flares()]
