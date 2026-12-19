#!/usr/bin/env python3
"""V3 extension section for Red Giant plugins: functional grade/detail/mask
params appended after original controls + existing finish. All defaults
neutral so promo default look is unchanged. visible_if toggles keep UI usable.
GLSL: gx_v3_apply(straight result, straight original, uv) -> straight."""
import copy

def _f(i, label, d, lo, hi): return {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}
def _b(i, label, d=False): return {"id": i, "type": "bool", "label": label, "default": d}
def _e(i, label, opts, d=0): return {"id": i, "type": "enum", "label": label, "options": opts, "default": d}
def _c(i, label, d): return {"id": i, "type": "color", "label": label, "default": d}
def _p(i, label, d): return {"id": i, "type": "point", "label": label, "default": d}
def _a(i, label, d=0): return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}
def _vis(params, toggle):
    for p in params: p["visible_if"] = {"param": toggle, "equals": True}
    return params

_GRADE = _vis([
 _f("x3LiftR","Grade: Lift Red",0,-0.5,0.5), _f("x3LiftG","Grade: Lift Green",0,-0.5,0.5),
 _f("x3LiftB","Grade: Lift Blue",0,-0.5,0.5), _f("x3GainR","Grade: Gain Red",1,0,2),
 _f("x3GainG","Grade: Gain Green",1,0,2), _f("x3GainB","Grade: Gain Blue",1,0,2),
 _f("x3Shadows","Grade: Shadows (%)",0,-100,100), _f("x3Highlights","Grade: Highlights (%)",0,-100,100),
 _f("x3Whites","Grade: Whites (%)",0,-100,100), _f("x3Blacks","Grade: Blacks (%)",0,-100,100),
 _f("x3Clarity","Grade: Clarity (%)",0,-100,100), _f("x3Dehaze","Grade: Dehaze (%)",0,-100,100),
 _f("x3Vibrance","Grade: Vibrance (%)",0,-100,100), _f("x3Tint","Grade: Tint",0,-100,100),
 _c("x3SplitShadow","Grade: Split Shadow Color","#224466"),
 _f("x3SplitShadowAmt","Grade: Split Shadow (%)",0,0,100),
 _c("x3SplitHigh","Grade: Split Highlight Color","#FFCC99"),
 _f("x3SplitHighAmt","Grade: Split Highlight (%)",0,0,100),
 _f("x3SplitBalance","Grade: Split Balance (%)",0,-100,100),
 _f("x3MonoAmt","Grade: Monochrome (%)",0,0,100), _c("x3MonoColor","Grade: Mono Tint","#FFFFFF"),
 _f("x3InvertAmt","Grade: Invert (%)",0,0,100),
 _f("x3Posterize","Grade: Posterize Mix (%)",0,0,100), _f("x3PosterLevels","Grade: Posterize Levels",8,2,64),
], "x3ShowGrade")
_HSL = []
for _n in ["Red","Yellow","Green","Cyan","Blue","Magenta"]:
    _HSL += [_f(f"x3Hsl{_n}Hue",f"HSL {_n}: Hue (deg)",0,-180,180),
             _f(f"x3Hsl{_n}Sat",f"HSL {_n}: Saturation (%)",0,-100,100),
             _f(f"x3Hsl{_n}Lum",f"HSL {_n}: Luminance (%)",0,-100,100)]
_HSL = _vis(_HSL, "x3ShowHsl")
_DETAIL = _vis([
 _f("x3Sharpen","Detail: Sharpen (%)",0,0,300), _f("x3SharpenRadius","Detail: Sharpen Radius (px)",2,0.5,20),
 _f("x3SharpenThresh","Detail: Sharpen Threshold",0,0,0.5),
 _f("x3SoftBlur","Detail: Soft Blur (%)",0,0,100), _f("x3SoftRadius","Detail: Soft Radius (px)",8,1,80),
 _f("x3ChromaAmt","Detail: Chromatic Aberration (px)",0,0,40), _a("x3ChromaAngle","Detail: CA Angle (deg)",0),
 _f("x3GlowThresh","Detail: Glow Threshold",0.6,0,2), _f("x3GlowRadius","Detail: Glow Radius (px)",24,1,160),
 _c("x3GlowColor","Detail: Glow Color","#FFFFFF"), _f("x3GlowAmt2","Detail: Glow Amount (%)",0,0,200),
 _f("x3GrainSize","Detail: Grain Size (px)",1.5,0.5,8), _f("x3GrainColor","Detail: Grain Color (%)",0,0,100),
 _f("x3GrainAmt2","Detail: Grain Amount (%)",0,0,100),
 _f("x3Dither","Detail: Dither (%)",0,0,100),
 _f("x3PulseAmt","Detail: Pulse Amount (%)",0,0,100), _f("x3PulseSpeed","Detail: Pulse Speed (Hz)",1,0,10),
], "x3ShowDetail")
_MASK = _vis([
 _p("x3MaskCenter","Mask: Ellipse Center",[0.5,0.5]),
 _f("x3MaskWidth","Mask: Width (%)",80,1,200), _f("x3MaskHeight","Mask: Height (%)",80,1,200),
 _f("x3MaskFeather","Mask: Feather (%)",20,0,100), _b("x3MaskInvert","Mask: Invert",False),
 _f("x3MaskOpacity","Mask: Effect Inside (%)",100,0,100),
 _f("x3AlphaGamma","Mask: Alpha Gamma",1,0.2,3), _f("x3AlphaGain","Mask: Alpha Gain (%)",100,0,300),
 _e("x3BlendMode","Mask: Blend Mode",["Normal","Add","Screen","Overlay","Soft Light","Lighten","Multiply","Difference"],0),
 _f("x3BlendAmt","Mask: Blend Amount (%)",0,0,100),
 _f("x3VigMid","Mask: Vignette Midpoint (%)",50,0,100), _f("x3VigRound","Mask: Vignette Roundness (%)",0,-100,100),
 _c("x3VigColor","Mask: Vignette Color","#000000"), _f("x3VigAmt2","Mask: Vignette Amount (%)",0,0,100),
], "x3ShowMask")

EXT_PARAMS = ([_b("x3ShowGrade","Show: Color Grade",False)] + _GRADE +
              [_b("x3ShowHsl","Show: HSL Bands",False)] + _HSL +
              [_b("x3ShowDetail","Show: Detail / Glow",False)] + _DETAIL +
              [_b("x3ShowMask","Show: Mask / Blend",False)] + _MASK)

def ext_params():
    return copy.deepcopy(EXT_PARAMS)

EXT_GLSL = r"""
vec3 gx_v3_hslband(vec3 q_c, float q_center, float q_hue, float q_sat, float q_lum) {
    if (abs(q_hue) < 0.01 && abs(q_sat) < 0.01 && abs(q_lum) < 0.01) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_d = abs(fract(q_h.x - q_center + 0.5) - 0.5);
    float q_w = smoothstep(0.1667, 0.0, q_d) * clamp(q_h.y * 2.0, 0.0, 1.0);
    q_h.x = fract(q_h.x + q_hue / 360.0 * q_w);
    q_h.y = clamp(q_h.y * (1.0 + q_sat * 0.01 * q_w), 0.0, 1.0);
    q_h.z = max(q_h.z * (1.0 + q_lum * 0.01 * q_w), 0.0);
    return fx_hsv2rgb(q_h);
}
vec4 gx_v3_apply(vec4 q_res, vec4 q_orig, vec2 q_uv) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    float q_l = fx_luma(q_c);
    if (x3ShowGrade > 0.5) {
        q_c = q_c * vec3(x3GainR, x3GainG, x3GainB) + vec3(x3LiftR, x3LiftG, x3LiftB) * (1.0 - clamp(q_l, 0.0, 1.0));
        float q_sh = pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
        float q_hi = pow(clamp(q_l, 0.0, 1.0), 2.0);
        q_c *= 1.0 + x3Shadows * 0.005 * q_sh + x3Highlights * 0.005 * q_hi;
        q_c += vec3(x3Whites * 0.002 * q_hi + x3Blacks * 0.002 * q_sh);
        q_c = mix(q_c, q_c * (0.75 + 0.5 * clamp(q_l, 0.0, 1.0)), x3Clarity * 0.01);
        q_c = mix(q_c, max(q_c - vec3(0.08), vec3(0.0)) * 1.18, x3Dehaze * 0.01);
        float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
        q_c = mix(vec3(fx_luma(q_c)), q_c, 1.0 + x3Vibrance * 0.01 * (1.0 - clamp(q_sat0, 0.0, 1.0)));
        q_c *= vec3(1.0 + x3Tint * 0.0012, 1.0 - x3Tint * 0.0012, 1.0 + x3Tint * 0.0006);
        float q_bal = x3SplitBalance * 0.01;
        q_c = mix(q_c, q_c * x3SplitShadow.rgb * 2.0, x3SplitShadowAmt * 0.01 * clamp(q_sh - q_bal, 0.0, 1.0));
        q_c = mix(q_c, q_c * x3SplitHigh.rgb * 2.0, x3SplitHighAmt * 0.01 * clamp(q_hi + q_bal, 0.0, 1.0));
        q_c = mix(q_c, vec3(fx_luma(q_c)) * x3MonoColor.rgb, x3MonoAmt * 0.01);
        q_c = mix(q_c, max(vec3(1.0) - q_c, vec3(0.0)), x3InvertAmt * 0.01);
        if (x3Posterize > 0.01) {
            vec3 q_p = floor(clamp(q_c, 0.0, 1.0) * x3PosterLevels) / max(x3PosterLevels - 1.0, 1.0);
            q_c = mix(q_c, q_p, x3Posterize * 0.01);
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowHsl > 0.5) {
        q_c = gx_v3_hslband(q_c, 0.0, x3HslRedHue, x3HslRedSat, x3HslRedLum);
        q_c = gx_v3_hslband(q_c, 0.1667, x3HslYellowHue, x3HslYellowSat, x3HslYellowLum);
        q_c = gx_v3_hslband(q_c, 0.3333, x3HslGreenHue, x3HslGreenSat, x3HslGreenLum);
        q_c = gx_v3_hslband(q_c, 0.5, x3HslCyanHue, x3HslCyanSat, x3HslCyanLum);
        q_c = gx_v3_hslband(q_c, 0.6667, x3HslBlueHue, x3HslBlueSat, x3HslBlueLum);
        q_c = gx_v3_hslband(q_c, 0.8333, x3HslMagentaHue, x3HslMagentaSat, x3HslMagentaLum);
    }
    if (x3ShowDetail > 0.5) {
        if (x3Sharpen > 0.01 || x3SoftBlur > 0.01) {
            vec4 q_b = fx_straight(fx_blur_src(q_uv, max(x3SharpenRadius, x3SoftRadius * step(0.01, x3SoftBlur)), 20));
            vec3 q_diff = q_c - q_b.rgb;
            q_diff *= smoothstep(0.0, max(x3SharpenThresh, 0.001), length(q_diff));
            q_c += q_diff * x3Sharpen * 0.01;
            q_c = mix(q_c, q_b.rgb, x3SoftBlur * 0.01);
        }
        if (x3ChromaAmt > 0.01) {
            vec2 q_off = fx_dir(x3ChromaAngle) * fx_uv(vec2(x3ChromaAmt));
            q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, 0.65);
            q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, 0.65);
        }
        if (x3GlowAmt2 > 0.01) {
            vec4 q_g = fx_straight(fx_blur_src(q_uv, x3GlowRadius, 24));
            vec3 q_br = q_g.rgb * smoothstep(x3GlowThresh, x3GlowThresh + 0.5, fx_luma(q_g.rgb));
            q_c += q_br * x3GlowColor.rgb * x3GlowAmt2 * 0.01;
            q_a = max(q_a, clamp(q_g.a * x3GlowAmt2 * 0.003, 0.0, 1.0));
        }
        if (x3GrainAmt2 > 0.01) {
            vec2 q_gp = floor(fx_px(q_uv) / max(x3GrainSize, 0.5));
            float q_n = fx_hash(q_gp + floor(aurea.time.y) * 7.13) - 0.5;
            vec3 q_nc = vec3(fx_hash(q_gp + 31.7), fx_hash(q_gp + 57.3), fx_hash(q_gp + 91.1)) - 0.5;
            q_c += mix(vec3(q_n), q_nc, x3GrainColor * 0.01) * x3GrainAmt2 * 0.004;
        }
        if (x3Dither > 0.01) {
            float q_d = (fx_hash(floor(fx_px(q_uv))) - 0.5) / 255.0;
            q_c += vec3(q_d * x3Dither * 0.04);
        }
        q_c *= 1.0 + x3PulseAmt * 0.01 * sin(aurea.time.x * x3PulseSpeed * 6.2831853);
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowMask > 0.5) {
        vec2 q_d = (q_uv - x3MaskCenter) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        vec2 q_r = vec2(x3MaskWidth, x3MaskHeight) * 0.005;
        float q_e = length(q_d / max(q_r, vec2(0.001)));
        float q_m = 1.0 - smoothstep(1.0 - x3MaskFeather * 0.01, 1.0, q_e);
        if (x3MaskInvert > 0.5) q_m = 1.0 - q_m;
        q_m *= x3MaskOpacity * 0.01;
        q_c = mix(q_orig.rgb, q_c, q_m);
        q_a = mix(q_orig.a, q_a, q_m);
        q_a = clamp(pow(q_a, 1.0 / max(x3AlphaGamma, 0.05)) * x3AlphaGain * 0.01, 0.0, 1.0);
        if (x3BlendAmt > 0.01) {
            float q_bm = x3BlendMode;
            vec3 q_bl = fx_blend(q_orig.rgb, q_c, q_bm == 1.0 ? 1.0 : q_bm == 2.0 ? 3.0 : q_bm == 3.0 ? 4.0 :
                        q_bm == 4.0 ? 5.0 : q_bm == 5.0 ? 8.0 : q_bm == 6.0 ? 2.0 : q_bm == 7.0 ? 9.0 : 0.0);
            q_c = mix(q_c, q_bl, x3BlendAmt * 0.01);
        }
        if (x3VigAmt2 > 0.01) {
            vec2 q_vd = (q_uv - 0.5) * vec2(mix(1.4, 1.0, x3VigRound * 0.01 + 0.5), 1.0);
            float q_v = smoothstep(x3VigMid * 0.01, 1.05, length(q_vd) * 1.35);
            q_c = mix(q_c, x3VigColor.rgb, q_v * x3VigAmt2 * 0.01);
        }
    }
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}
"""
