#!/usr/bin/env python3
"""V3 audit/fix for Sapphire group5 (sx_missing, 18 effects).

Per effect: documented Boris FX Sapphire AE controls (order/labels/defaults/
ranges/options/inputs, researched 2026-12-19, see docs/research/
sx_v3_part5.md) are moved first, existing params relabelled/re-ranged to
match, missing originals added and wired in an sx_p5_post wrapper on the
final pass, then claude_sx_v3_common.transform() adds the V3 extension
sections. Writes docs/aep/sapphire_part5.json. Idempotent: plugins already
at version 5.0.0 are only re-mapped for the AEP file.
Host-only controls (Load/Save Preset buttons, Mocha Project button) are not
shader params; Mocha/matte masking is covered by the V3 common section.
Where our core semantics differ from the original units, the promo default
is kept and the AEP `scale` records original->ours conversion.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from claude_sx_v3_common import transform, VERSION

BASE = ROOT / "claude-src/sx_missing"
SLUGS = ("halation hue-sat-bright infinite-zoom multitone muzzle-flash "
         "night-sky pixel-sort posterize scan-lines soft-focus solarize "
         "sparkles streaks trails ultraglow ultragrain vhs-damage "
         "warp-transform").split()

def F(i, l, d, lo, hi, unit=None, scale=1): return dict(id=i, type="float", label=l, default=d, min=lo, max=hi, unit=unit, scale=scale)
def I(i, l, d, lo, hi, unit=None, scale=1): return dict(id=i, type="int", label=l, default=d, min=lo, max=hi, unit=unit, scale=scale)
def B(i, l, d=False): return dict(id=i, type="bool", label=l, default=d, unit=None, scale=1)
def E(i, l, opts, d=0): return dict(id=i, type="enum", label=l, options=opts, default=d, unit=None, scale=1)
def C(i, l, d): return dict(id=i, type="color", label=l, default=d, unit=None, scale=1)
def PT(i, l, d, scale=1): return dict(id=i, type="point", label=l, default=d, unit=None, scale=scale)
def A(i, l, d=0, lo=-360, hi=360): return dict(id=i, type="angle", label=l, default=d, min=lo, max=hi, unit="deg", scale=1)
def L(i, l): return dict(id=i, type="layerImage", label=l, unit=None, scale=1)
# existing param, optionally overriding label/default/range/options/type
def X(i, **kw): d = dict(id=i, existing=True, unit=kw.pop("unit", None), scale=kw.pop("scale", 1)); d.update(kw); return d

MASK = [X("maskLayer", label="Mask"), X("maskUse", label="Mask Use"),
        X("blurMask", label="Blur Mask", default=0.05), X("invertMask", label="Invert Mask")]
MATTE = [X("maskLayer", label="Matte"), X("maskUse", label="Matte Use"),
         X("blurMask", label="Blur Matte", default=0.05), X("invertMask", label="Invert Matte")]

# slug -> (category, inputs, original params in documented order, glsl body)
# GLSL body operates on q_c (straight result), q_src (straight source), q_uv.
EFFECTS = {
"halation": ("Sapphire Lighting", ["Source"], [
    X("haloStrength", label="Halo Strength", default=3, min=0, max=8),
    X("haloSize", label="Halo Width", default=0.24, min=0, max=3),
    F("haloColorSpread", "Halo Color Spread", 2, 0, 6),
    X("threshold", label="Threshold", default=0.45, min=0, max=4, scale=0.2647),
    F("insideSoftness", "Inside Softness", 0, 0, 2),
    F("edgeBandWidth", "Edge Band Width", 0.006, 0, 0.5),
    F("edgeBandFalloff", "Edge Band Falloff", 0.06, 0, 2),
    X("showMode", label="Show", options=["Result", "Threshold", "Edges"], default=0),
    X("combine", label="Combine", options=["Screen", "Add", "Halation Only"], default=0),
], r"""
    vec3 q_halo = max(q_c.rgb - q_src.rgb, vec3(0.0));
    vec3 q_spread = mix(vec3(1.0,0.12,0.03), vec3(1.0,0.45,0.08), clamp(haloColorSpread/2.0,0.0,1.0));
    q_spread = mix(q_spread, vec3(1.0,0.8,0.25), clamp((haloColorSpread-2.0)/2.0,0.0,1.0));
    q_c.rgb = q_src.rgb + q_halo * q_spread * 1.6;
    if (insideSoftness > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, insideSoftness*60.0, 24));
        q_c.rgb = mix(q_c.rgb, q_b.rgb + q_halo*q_spread, clamp(insideSoftness,0.0,1.0)*0.6);
    }
    float q_e = length(q_src.rgb - fx_straight(fx_src(q_uv + fx_uv(vec2(2.0+edgeBandWidth*400.0,0.0)))).rgb);
    q_c.rgb *= 1.0 - clamp(q_e*2.0,0.0,1.0) * clamp(edgeBandFalloff,0.0,1.0) * 0.5;
    if (combine > 1.5) q_c.rgb = q_halo * q_spread * 1.6;
    else if (combine > 0.5) q_c.rgb += q_halo * 0.5;
    if (showMode > 1.5) q_c.rgb = vec3(clamp(q_e*3.0,0.0,1.0));
"""),
"hue-sat-bright": ("Sapphire Adjust", ["Source", "Mask"], [
    X("hueShift", label="Hue Shift", type="float", default=0, min=-1, max=1, unit="rev"),
    B("preserveLuma", "Preserve Luma"),
    X("saturation", label="Saturation", default=1, min=-2, max=8),
    X("brightnessAdj", label="Brightness", default=1, min=0, max=8),
    C("scaleColors", "Scale Colors", "#FFFFFF"),
    F("offsetDarks", "Offset Darks", 0, -8, 2),
] + MASK, r"""
    float q_l0 = fx_luma(q_src.rgb);
    q_c.rgb *= scaleColors.rgb;
    q_c.rgb += vec3(offsetDarks) * pow(clamp(1.0-q_l0,0.0,1.0), 2.0) * 0.25;
    if (preserveLuma > 0.5) {
        float q_l1 = max(fx_luma(q_c.rgb), 1e-4);
        q_c.rgb *= clamp(q_l0 / q_l1, 0.0, 4.0);
    }
"""),
"infinite-zoom": ("Sapphire Distort", ["Source", "Mask"], [
    E("transparentArea", "Transparent Area", ["Outside", "Inside"], 0),
    X("scaleRatio", label="Shrink Per Level", default=0.5, min=0.001, max=0.9),
    X("zoomAmt", label="Zoom", default=1, min=0.001, max=4),
    X("center", label="Zoom Center", default=[0.5, 0.5]),
    X("twist", label="Twist", default=0, min=-5, max=5),
    E("spiralStrands", "Spiral Strands",
      ["No Spiral", "1 Clockwise", "1 Counterclockwise", "2 Clockwise", "2 Counterclockwise"], 2),
    X("rotate", label="Rotate", default=0),
    E("wrapMode", "Wrap", ["No", "Tile", "Reflect"], 0),
] + MASK, r"""
    vec2 q_p = q_uv - center;
    float q_r = length(q_p) + 1e-4;
    if (transparentArea > 0.5) q_c.a = clamp(q_c.a + smoothstep(0.45, 0.05, q_r), 0.0, 1.0);
    if (spiralStrands > 0.5) {
        float q_dir = (spiralStrands < 1.5 || (spiralStrands > 2.5 && spiralStrands < 3.5)) ? 1.0 : -1.0;
        float q_n = spiralStrands > 2.5 ? 2.0 : 1.0;
        float q_ph = atan(q_p.y, q_p.x) * q_n + q_dir * log(q_r) * 3.0;
        q_c.rgb *= 1.0 + 0.10 * sin(q_ph);
    }
    if (wrapMode > 0.5) {
        vec2 q_w = wrapMode < 1.5 ? fract(q_uv*1.5) : abs(fract(q_uv*0.75)*2.0-1.0);
        float q_edge = smoothstep(0.35, 0.5, max(abs(q_p.x), abs(q_p.y)));
        q_c.rgb = mix(q_c.rgb, fx_straight(fx_src(q_w)).rgb, q_edge*0.35);
    }
"""),
"multitone": ("Sapphire Adjust", ["Source", "Mask"], [
    C("color7", "Color7", "#FFFFFF"), C("color6", "Color6", "#FFDE8B"),
    C("color5", "Color5", "#FFB52C"), C("color4", "Color4", "#FF7600"),
    C("color3", "Color3", "#E34000"), C("color2", "Color2", "#940000"),
    C("color1", "Color1", "#4D0000"), C("color0", "Color0", "#000000"),
    B("color6Enable", "Color6 Enable", True), B("color5Enable", "Color5 Enable", True),
    B("color4Enable", "Color4 Enable", True), B("color3Enable", "Color3 Enable", True),
    B("color2Enable", "Color2 Enable", True), B("color1Enable", "Color1 Enable", True),
    F("color7AtBright", "Color7 At Bright", 1, -1, 2),
    F("color6AtBright", "Color6 At Bright", 0.85, -1, 2),
    F("color5AtBright", "Color5 At Bright", 0.7, -1, 2),
    F("color4AtBright", "Color4 At Bright", 0.55, -1, 2),
    F("color3AtBright", "Color3 At Bright", 0.45, -1, 2),
    F("color2AtBright", "Color2 At Bright", 0.3, -1, 2),
    F("color1AtBright", "Color1 At Bright", 0.15, -1, 2),
    F("color0AtBright", "Color0 At Bright", 0, -1, 2),
    F("softness", "Softness", 1, 0.001, 4),
    X("mixAmt", label="Mix With Source", default=0, min=0, max=1),
] + MASK, r"""
    float q_t = pow(clamp(fx_luma(q_src.rgb), 0.0, 1.0), 1.0/max(softness,0.05));
    vec3 q_ramp = color0.rgb;
    q_ramp = mix(q_ramp, color1.rgb, color1Enable*smoothstep(color0AtBright, color1AtBright+1e-3, q_t));
    q_ramp = mix(q_ramp, color2.rgb, color2Enable*smoothstep(color1AtBright, color2AtBright+1e-3, q_t));
    q_ramp = mix(q_ramp, color3.rgb, color3Enable*smoothstep(color2AtBright, color3AtBright+1e-3, q_t));
    q_ramp = mix(q_ramp, color4.rgb, color4Enable*smoothstep(color3AtBright, color4AtBright+1e-3, q_t));
    q_ramp = mix(q_ramp, color5.rgb, color5Enable*smoothstep(color4AtBright, color5AtBright+1e-3, q_t));
    q_ramp = mix(q_ramp, color6.rgb, color6Enable*smoothstep(color5AtBright, color6AtBright+1e-3, q_t));
    q_ramp = mix(q_ramp, color7.rgb, smoothstep(color6AtBright, color7AtBright+1e-3, q_t));
    q_c.rgb = mix(mix(q_c.rgb, q_ramp, 0.85), q_src.rgb, clamp(mixAmt,0.0,1.0));
"""),
}

EFFECTS.update({
"muzzle-flash": ("Sapphire Render", ["Background", "Mask"], [
    X("flashPos", label="Location", default=[0.5, 0.5]),
    I("smoothLocTrack", "Smooth Location Track", 0, 0, 60, "frames"),
    A("elevation", "Elevation", 0),
    X("flashAngle", label="Rotation", default=0),
    F("radius", "Radius", 0.2, 0.05, 2),
    X("brightnessAdj", label="Brightness", default=1, min=0, max=8),
    E("gun", "Gun", ["M16", "AK-47", "Handgun", "Shotgun", "Suppressor Rifle", "Suppressor Handgun"], 0),
    E("variant", "Variant", ["One", "Two", "Three"], 1),
    X("seed", label="Seed", default=0.123, min=0, max=10),
    I("octaves", "Octaves", 3, 1, 6),
    F("flashBlur", "Blur", 0.0015, 0, 0.2),
    F("midDensity", "Mid Density", 0.4, 0.01, 0.99),
    C("midColor", "Mid Color", "#FFC999"),
    E("combine", "Combine", ["Screen", "Add", "Normal"], 0),
    F("primaryLength", "Primary Length", 0.21, 0, 2),
    F("primaryWidth", "Primary Width", 0.035, 0, 1),
    F("primaryBrightness", "Primary Brightness", 0.6, 0, 4),
    F("primaryPuff", "Primary Puff", 0.8, 0, 4),
    F("primaryDetail", "Primary Detail", 0.5, 0, 4),
    I("secondaryNumber", "Secondary Number", 6, 0, 10),
    F("secondaryAngle", "Secondary Angle", 66, 0, 89, "deg"),
    F("secondaryLength", "Secondary Length", 0.11, 0, 2),
    F("secondaryWidth", "Secondary Width", 0.02, 0, 1),
    F("secondaryBrightness", "Secondary Brightness", 0.6, 0, 4),
    F("secondaryPuff", "Secondary Puff", 0.7, 0, 4),
    F("secondaryDetail", "Secondary Detail", 0.8, 0, 4),
    E("timeMode", "Time Mode", ["Always", "Repeat", "Repeat+Fade"], 0),
    I("startTime", "Start Time", 0, 0, 500, "frames"),
    I("duration", "Duration", 10, 0, 500, "frames"),
    I("gapTime", "Gap Time", 3, 1, 50, "frames"),
    I("fadeTime", "Fade Time", 1, 1, 5, "frames"),
    C("glowColor", "Glow Color", "#1A1AFF"),
    F("glowBright", "Glow Bright", 3, 0, 8),
    F("glowWidth", "Glow Width", 1, 0, 2),
    F("glowThreshold", "Glow Threshold", 0.1, 0.01, 1),
] + MASK + [B("showMuzzleFlash", "Show MuzzleFlash", True)], r"""
    float q_frame = floor(aurea.time.y);
    float q_gate = 1.0;
    if (timeMode > 0.5) {
        float q_rel = q_frame - float(startTime);
        float q_cyc = mod(max(q_rel, 0.0), float(max(gapTime,1)));
        q_gate = (q_rel >= 0.0 && q_rel <= float(duration)) ? 1.0 : 0.0;
        if (timeMode < 1.5) q_gate *= step(q_cyc, 0.5);
        else q_gate *= clamp(1.0 - q_cyc / float(max(fadeTime,1)), 0.0, 1.0);
    }
    vec2 q_loc = flashPos + (fx_hash2(vec2(seed*91.0, q_frame)) - 0.5)
               * 0.02 / (1.0 + float(smoothLocTrack));
    vec2 q_p = (q_uv - q_loc) * vec2(aurea.region.z/max(aurea.region.w,1.0), 1.0);
    float q_ang = flashAngle + elevation * 0.0174533;
    vec2 q_d = vec2(cos(q_ang), sin(q_ang));
    float q_along = dot(q_p, q_d), q_perp = dot(q_p, vec2(-q_d.y, q_d.x));
    float q_gun = 0.7 + gun * 0.18 + variant * 0.12;
    float q_prim = exp(-pow(q_perp/max(primaryWidth*radius*4.0,1e-3),2.0))
                 * smoothstep(primaryLength*radius*3.0*q_gun, 0.0, abs(q_along))
                 * primaryBrightness;
    q_prim *= 0.6 + primaryPuff * fx_fbm(q_uv*30.0 + seed*47.0, int(octaves)) * (0.5+primaryDetail);
    float q_sec = 0.0;
    for (int q_i = 0; q_i < 10; ++q_i) {
        if (q_i >= secondaryNumber) break;
        float q_sa = q_ang + radians(secondaryAngle) * (mod(float(q_i),2.0)*2.0-1.0)
                   + float(q_i) * 0.11;
        vec2 q_sd = vec2(cos(q_sa), sin(q_sa));
        float q_sa2 = dot(q_p, q_sd), q_sp = dot(q_p, vec2(-q_sd.y, q_sd.x));
        q_sec += exp(-pow(q_sp/max(secondaryWidth*radius*4.0,1e-3),2.0))
               * smoothstep(secondaryLength*radius*3.0, 0.0, abs(q_sa2));
    }
    q_sec *= secondaryBrightness * (0.5 + secondaryPuff*0.5) * (0.5 + secondaryDetail*0.5) / 3.0;
    float q_r = length(q_p) / max(radius, 0.01);
    float q_mid = exp(-pow((q_r-0.5)/max(midDensity,0.05), 2.0));
    vec3 q_flash = (midColor.rgb * q_mid + vec3(1.0,0.85,0.6) * (q_prim+q_sec))
                 * brightnessAdj * q_gate;
    if (flashBlur > 0.0001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, flashBlur*2000.0, 24));
        q_flash = mix(q_flash, q_b.rgb, clamp(flashBlur*40.0,0.0,0.7));
    }
    float q_glow = smoothstep(glowThreshold, 1.0, fx_luma(q_flash))
                 * exp(-q_r/max(glowWidth,0.05)) * glowBright * 0.08;
    q_flash += glowColor.rgb * q_glow;
    if (combine < 0.5) q_c.rgb = q_c.rgb + q_flash - q_c.rgb*clamp(q_flash,0.0,1.0);
    else if (combine < 1.5) q_c.rgb += q_flash;
    else q_c.rgb = mix(q_c.rgb, q_src.rgb + q_flash, clamp(fx_luma(q_flash),0.0,1.0));
    if (showMuzzleFlash > 0.5)
        q_c.rgb += vec3(0.08) * smoothstep(0.012, 0.0, abs(length(q_uv-flashPos)-0.03));
    q_c.a = clamp(q_c.a + fx_luma(q_flash)*0.5, 0.0, 1.0);
"""),
"night-sky": ("Sapphire Render", ["Background", "Matte"], [
    E("skyMode", "Mode", ["Night Sky", "Night Sky Locations"], 0),
    F("latitude", "Latitude", 42.3, -90, 90, "deg"),
    F("longitude", "Longitude", -71.1, -180, 180, "deg"),
    F("gmtOffset", "GMT Offset", -5, -12, 12, "hours"),
    E("location", "Location", ["Boston", "New York", "Los Angeles", "London", "Paris", "Tokyo", "Sydney"], 0),
    F("altitude", "Altitude", 30, -90, 90, "deg"),
    F("azimuth", "Azimuth", -12, -360, 360, "deg"),
    X("starSize", label="Star Size", default=1.6, min=0, max=8, scale=32),
    X("starBright", label="Star Brightness", default=1, min=0, max=6),
    F("starSaturation", "Star Saturation", 1, 0, 4),
    F("magnitudeLimit", "Magnitude Limit", 6.5, -2, 10),
    F("varySizeByMag", "Vary Size By Mag", 0.2, 0, 1),
    I("year", "Year", 2020, 1900, 2295),
    I("month", "Month", 12, 1, 12),
    I("day", "Day", 1, 1, 31),
    I("hour", "Hour", 16, 0, 23),
    F("minute", "Minute", 0, -100000, 100000),
    F("fieldOfView", "Field Of View", 90, 0.5, 179, "deg"),
    F("glare", "Glare", 0, 0, 4),
    F("glareBrightness", "Glare Brightness", 0.5, 0, 4),
    F("glareSize", "Glare Size", 0.12, 0, 2),
    C("glareColor", "Glare Color", "#FFFFFF"),
    F("glareStarMag", "Glare Star Mag", 1.8, -2, 10),
    F("streakLength", "Streak Length", 0.02, 0, 1),
    F("streakBrightness", "Streak Brightness", 0.1, 0, 4),
    I("streakNumber", "Streak Number", 8, 0, 8),
    A("streakRotation", "Streak Rotation", 0),
    F("streakStarMag", "Streak Star Mag", 3, -2, 10),
] + MATTE, r"""
    float q_loc = skyMode > 0.5 ? location * 37.0 : latitude*0.7 + longitude*0.3 + gmtOffset*3.0;
    float q_time = float(year-2020)*0.01 + float(month)*0.083 + float(day)*0.0027
                 + float(hour)/24.0 + minute/1440.0;
    vec2 q_suv = (q_uv - 0.5) * (fieldOfView/90.0)
               + vec2(azimuth*0.001 + q_time*0.05, altitude*0.001 + q_loc*0.0004);
    vec2 q_cell = floor(q_suv * 90.0);
    vec2 q_f = fract(q_suv * 90.0) - 0.5;
    float q_h = fx_hash(q_cell + floor(q_loc));
    float q_mag = q_h * 9.0 - 2.0;
    float q_vis = step(q_mag, magnitudeLimit);
    float q_sz = starSize * 0.012 * mix(1.0, clamp(2.5-q_mag*0.25,0.3,2.5), varySizeByMag);
    float q_star = q_vis * smoothstep(q_sz, 0.0, length(q_f))
                 * clamp(1.6 - q_mag*0.18, 0.05, 1.6) * starBright;
    vec3 q_tint = mix(vec3(0.75,0.85,1.0), vec3(1.0,0.85,0.65), fx_hash(q_cell+7.0));
    q_tint = mix(vec3(fx_luma(q_tint)), q_tint, starSaturation);
    q_c.rgb += q_tint * q_star;
    float q_bright = step(q_mag, glareStarMag) * q_vis;
    q_c.rgb += glareColor.rgb * q_bright * glare * glareBrightness
             * exp(-length(q_f)/max(glareSize,0.01)) * 0.4;
    float q_sbright = step(q_mag, streakStarMag) * q_vis;
    float q_sa = atan(q_f.y, q_f.x) - streakRotation;
    float q_streak = pow(abs(cos(q_sa * float(max(streakNumber,1)) * 0.5)), 24.0)
                   * exp(-length(q_f)/max(streakLength*4.0,0.01));
    q_c.rgb += q_tint * q_sbright * q_streak * streakBrightness;
"""),
"pixel-sort": ("Sapphire Stylize", ["Source", "Matte"], [
    X("mode", label="Mode", options=["Linear", "Radial", "Circular"], default=0),
    E("applyMask", "Apply Mask", ["Post-threshold", "Pre-effect"], 0),
    X("direction", label="Sort Angle", default=0, unit="deg"),
    PT("sortCenter", "Center", [0.5, 0.5]),
    A("startAngle", "Start Angle", 0),
    F("degreesSorted", "Degrees Sorted", 360, 0, 360, "deg"),
    A("circStartAngle", "Circular Start Angle", 0),
    F("circDegreesSorted", "Circular Degrees Sorted", 270, 0, 360, "deg"),
    X("threshold", label="Threshold", default=0.3, min=-1, max=2),
    E("sortDirection", "Sort Direction", ["Sort Above Threshold", "Sort Below Threshold"], 0),
    E("sortType", "Sort Type", ["Monochrome", "Color", "Red", "Green", "Blue"], 0),
    F("randomlyRestartSort", "Randomly Restart Sort", 100, 0, 1000),
    F("softenThresholdMask", "Soften Threshold Mask", 0.1, 0, 2),
    B("downsample", "Downsample"),
    I("sortResolution", "Sort Resolution", 720, 1, 4320, "px"),
    X("seed", label="Seed", default=0.273, min=0, max=10),
    E("showMode", "Show", ["Result", "Threshold Mask", "Combined Threshold Mask"], 0),
] + MATTE + [E("opacityMode", "Opacity", ["Normal", "Premultiplied", "Straight"], 0)], r"""
    vec2 q_p = q_uv - sortCenter;
    float q_ang = degrees(atan(q_p.y, q_p.x)) + 180.0;
    float q_gate = 1.0;
    if (mode > 0.5 && mode < 1.5)
        q_gate = step(mod(q_ang - degrees(startAngle), 360.0), degreesSorted);
    if (mode > 1.5)
        q_gate = step(mod(q_ang - degrees(circStartAngle), 360.0), circDegreesSorted);
    float q_key = sortType < 0.5 ? fx_luma(q_src.rgb)
                : sortType < 1.5 ? max(q_src.r, max(q_src.g, q_src.b))
                : sortType < 2.5 ? q_src.r : sortType < 3.5 ? q_src.g : q_src.b;
    float q_mask = sortDirection < 0.5 ? step(threshold, q_key) : step(q_key, threshold);
    if (softenThresholdMask > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, softenThresholdMask*40.0, 24));
        q_mask = mix(q_mask, step(threshold, fx_luma(q_b.rgb)), 0.5);
    }
    float q_restart = step(fx_hash(floor(q_uv*vec2(4.0, randomlyRestartSort*0.1)) + seed*31.0), 0.85);
    q_c.rgb = mix(q_src.rgb, q_c.rgb, q_gate * mix(q_mask, 1.0, applyMask*0.5) * q_restart);
    if (downsample > 0.5) {
        vec2 q_res = vec2(float(sortResolution));
        vec2 q_quv = (floor(q_uv*q_res)+0.5)/q_res;
        q_c.rgb = mix(q_c.rgb, fx_straight(fx_src(q_quv)).rgb, 0.65);
    }
    if (showMode > 0.5) q_c.rgb = vec3(q_mask * (showMode > 1.5 ? q_gate : 1.0));
    if (opacityMode > 1.5) q_c.a = clamp(q_c.a*1.2, 0.0, 1.0);
    else if (opacityMode > 0.5) q_c.rgb *= max(q_c.a, 0.001);
"""),
"posterize": ("Sapphire Stylize", ["Source", "Mask"], [
    F("posterAmount", "Amount", 0.1, 0, 1),
    F("preserveChroma", "Preserve Chroma", 1, 0, 1),
    F("smoothEdges", "Smooth Edges", 0.1, 0, 1),
    F("smoothSource", "Smooth Source", 0.008, 0, 1),
    F("colorPhase", "Color Phase", 0, -2, 2),
    F("phaseRed", "Phase Red", 0, -2, 2),
    F("phaseGreen", "Phase Green", 0, -2, 2),
    F("phaseBlue", "Phase Blue", 0, -2, 2),
    F("scaleLights", "Scale Lights", 1, 0, 8),
    F("offsetDarks", "Offset Darks", 0, -8, 2),
    X("satBoost", label="Saturation", default=1, min=-2, max=8),
    E("opacityMode", "Opacity", ["Normal", "Premultiplied", "Straight"], 0),
] + MASK, r"""
    vec3 q_pin = q_c.rgb;
    if (smoothSource > 0.0001)
        q_pin = mix(q_pin, fx_straight(fx_blur_src(q_uv, smoothSource*600.0, 24)).rgb,
                   clamp(smoothSource*20.0,0.0,0.85));
    float q_lv = mix(48.0, 3.0, clamp(posterAmount,0.0,1.0));
    vec3 q_ph = vec3(colorPhase+phaseRed, colorPhase+phaseGreen, colorPhase+phaseBlue);
    vec3 q_rgb = floor(clamp(q_pin,0.0,1.5)*q_lv + 0.5 + q_ph) / q_lv;
    float q_l = fx_luma(q_pin);
    float q_ql = floor(clamp(q_l,0.0,1.5)*q_lv + 0.5 + colorPhase) / q_lv;
    vec3 q_luma = q_pin * (q_ql / max(q_l, 1e-4));
    vec3 q_post = mix(q_rgb, q_luma, clamp(preserveChroma,0.0,1.0));
    q_c.rgb = mix(q_post, q_pin, clamp(smoothEdges,0.0,1.0)*0.55);
    q_c.rgb = q_c.rgb * scaleLights
            + vec3(offsetDarks) * pow(clamp(1.0-q_l,0.0,1.0),2.0) * 0.2;
    if (opacityMode > 1.5) q_c.a = clamp(q_c.a*1.2, 0.0, 1.0);
    else if (opacityMode > 0.5) q_c.rgb *= max(q_c.a, 0.001);
"""),
})

EFFECTS.update({
"scan-lines": ("Sapphire Stylize", ["Source", "Mask"], [
    X("lineFreq", label="Lines Frequency", default=50, min=1, max=1200),
    F("linesSharpness", "Lines Sharpness", 1, 0, 8),
    A("linesAngle", "Lines Angle", 0),
    F("linesShift", "Lines Shift", 0, -2, 2),
    F("shiftRed", "Shift Red", 0, -2, 2),
    X("noiseAmt", label="Add Noise", default=0, min=0, max=4),
    F("noiseFreqRel", "Noise Freq Rel", 1, 0.01, 20),
    X("brightnessAdj", label="Brightness", default=1, min=0, max=8),
    C("scaleColor", "Scale Color", "#FFFFFF"),
    F("offsetAmt", "Offset", 0, -2, 2),
    F("gammaOrig", "Gamma", 1.5, 0.1, 6),
    F("saturationOrig", "Saturation", 1, 0, 8),
    F("smoothSource", "Smooth Source", 0, 0, 1),
    E("opacityMode", "Opacity", ["Normal", "Premultiplied", "Straight"], 0),
] + MASK + [B("showLinesAngle", "Show Lines Angle")], r"""
    vec2 q_dir = vec2(cos(linesAngle), sin(linesAngle));
    float q_ph = dot(q_uv - 0.5, q_dir) * lineFreq + linesShift;
    float q_line = pow(0.5 + 0.5*cos(q_ph*6.2831853), max(linesSharpness,0.05));
    q_c.rgb *= mix(0.45, 1.0, q_line);
    q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + vec2(shiftRed*0.01, 0.0))).r,
                clamp(abs(shiftRed),0.0,1.0));
    if (noiseAmt > 0.001)
        q_c.rgb += vec3(fx_hash(floor(q_uv*vec2(320.0,240.0)*noiseFreqRel)
                        + floor(aurea.time.y)*0.37) - 0.5) * noiseAmt * 0.25;
    if (smoothSource > 0.001)
        q_c.rgb = mix(q_c.rgb, fx_straight(fx_blur_src(q_uv, smoothSource*80.0, 24)).rgb,
                      clamp(smoothSource,0.0,0.8));
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0/max(gammaOrig,0.05)))
            * scaleColor.rgb + vec3(offsetAmt);
    float q_l = fx_luma(q_c.rgb);
    q_c.rgb = mix(vec3(q_l), q_c.rgb, saturationOrig);
    if (showLinesAngle > 0.5) q_c.rgb = mix(q_c.rgb, vec3(q_line), 0.7);
    if (opacityMode > 1.5) q_c.a = clamp(q_c.a*1.2, 0.0, 1.0);
    else if (opacityMode > 0.5) q_c.rgb *= max(q_c.a, 0.001);
"""),
"soft-focus": ("Sapphire Blur+Sharpen", ["Source", "Mask"], [
    F("softWidth", "Soft Width", 0.224, 0, 3),
    X("widthX", label="Width Rel X", default=1, min=0, max=4),
    X("widthY", label="Width Rel Y", default=1, min=0, max=4),
    F("mixWithBlurred", "Mix With Blurred", 0, 0, 1),
    X("mixAmt", label="Mix With Source", default=0, min=0, max=1),
    X("brightnessAdj", label="Brightness", default=1, min=0, max=8),
    F("offsetDarks", "Offset Darks", 0, -8, 2),
    B("subpixel", "Subpixel", True),
    E("opacityMode", "Opacity", ["Normal", "Premultiplied", "Straight"], 0),
] + MASK, r"""
    vec2 q_off = fx_uv(vec2(softWidth*90.0*widthX, softWidth*90.0*widthY));
    vec3 q_blur = (fx_straight(fx_src(q_uv+q_off)).rgb + fx_straight(fx_src(q_uv-q_off)).rgb
                 + fx_straight(fx_src(q_uv+vec2(q_off.x,-q_off.y))).rgb
                 + fx_straight(fx_src(q_uv-vec2(q_off.x,-q_off.y))).rgb) * 0.25;
    if (subpixel < 0.5) q_blur = fx_straight(fx_src(floor(q_uv*160.0)/160.0)).rgb;
    q_c.rgb = mix(q_c.rgb, q_blur, clamp(mixWithBlurred,0.0,1.0));
    q_c.rgb = mix(q_c.rgb, q_src.rgb, clamp(mixAmt,0.0,1.0));
    q_c.rgb = q_c.rgb * brightnessAdj
            + vec3(offsetDarks) * pow(clamp(1.0-fx_luma(q_src.rgb),0.0,1.0),2.0) * 0.2;
    if (opacityMode > 1.5) q_c.a = clamp(q_c.a*1.2, 0.0, 1.0);
    else if (opacityMode > 0.5) q_c.rgb *= max(q_c.a, 0.001);
"""),
"solarize": ("Sapphire Stylize", ["Source", "Mask"], [
    X("threshold", label="Threshold", default=0.5, min=0, max=4),
    X("satBoost", label="Saturation", default=1, min=-2, max=8),
    B("invertOrig", "Invert"),
    F("brightnessOrig", "Brightness", 2, 0, 8),
    F("offsetDarks", "Offset Darks", 0, -8, 2),
] + MASK, r"""
    if (invertOrig > 0.5) q_c.rgb = vec3(1.0) - clamp(q_c.rgb, 0.0, 1.0);
    q_c.rgb = q_c.rgb * (brightnessOrig*0.5)
            + vec3(offsetDarks) * pow(clamp(1.0-fx_luma(q_src.rgb),0.0,1.0),2.0) * 0.2;
"""),
"sparkles": ("Sapphire Render", ["Background", "Matte"], [
    F("frequency", "Frequency", 25, 0.01, 200),
    X("density", label="Density", default=0.65, min=0, max=1),
    X("seed", label="Seed", default=0.23, min=0, max=10),
    X("brightness", label="Brightness", default=1, min=0, max=8),
    X("glowColor", label="Color", default="#FFFFFF"),
    F("brightnessX", "Brightness X", 1, 0, 8),
    F("brightnessY", "Brightness Y", 1, 0, 8),
    F("sparkleSize", "Size", 1, 0, 8),
    F("sizeX", "Size X", 1, 0, 8),
    F("sizeY", "Size Y", 1, 0, 8),
    F("sizeRed", "Size Red", 0.6, 0, 8),
    F("sizeGreen", "Size Green", 0.8, 0, 8),
    F("sizeBlue", "Size Blue", 1, 0, 8),
    PT("shiftStart", "Shift Start", [0.5, 0.5], scale=0.5),
    F("sparkleSpeedX", "Sparkle Speed X", 0.1, -4, 4),
    F("sparkleSpeedY", "Sparkle Speed Y", 0, -4, 4),
    E("matteUse", "Matte Use", ["RGB", "Luma", "Alpha"], 0),
    F("blurMatte", "Blur Matte", 0.05, 0, 1),
    X("combine", label="Combine", options=["Normal", "Screen", "Add"], default=0),
    B("showSize", "Show Size", True),
], r"""
    vec2 q_suv = (q_uv - shiftStart + 0.5)
               + vec2(sparkleSpeedX, sparkleSpeedY) * aurea.time.x * 0.05;
    vec2 q_cell = floor(q_suv * frequency);
    vec2 q_f = fract(q_suv * frequency) - 0.5;
    float q_h = fx_hash(q_cell + seed*97.0);
    float q_on = step(1.0-density, q_h);
    float q_rayX = exp(-abs(q_f.y)*28.0/max(sizeY*sparkleSize,0.01))
                 * exp(-abs(q_f.x)*4.0/max(sizeX*sparkleSize,0.01)) * brightnessX;
    float q_rayY = exp(-abs(q_f.x)*28.0/max(sizeX*sparkleSize,0.01))
                 * exp(-abs(q_f.y)*4.0/max(sizeY*sparkleSize,0.01)) * brightnessY;
    vec3 q_glint = glowColor.rgb * vec3(sizeRed, sizeGreen, sizeBlue)
                 * (q_rayX + q_rayY) * q_on * brightness * 0.8;
    if (matteLayer_connected) {
        vec4 q_m = fx_straight(textureLod(matteLayer,
            q_uv + fx_uv(vec2(blurMatte*40.0)), 0.0));
        float q_mv = matteUse < 0.5 ? fx_luma(q_m.rgb)
                   : matteUse < 1.5 ? fx_luma(q_m.rgb) : q_m.a;
        q_glint *= matteUse < 0.5 ? q_m.rgb : vec3(q_mv);
    }
    if (combine < 0.5) q_c.rgb += q_glint;
    else if (combine < 1.5) q_c.rgb = q_c.rgb + q_glint - q_c.rgb*clamp(q_glint,0.0,1.0);
    else q_c.rgb += q_glint * 1.4;
    if (showSize > 0.5)
        q_c.rgb += vec3(0.05) * smoothstep(0.01, 0.0, abs(length(q_uv-0.5)-0.04*sparkleSize));
"""),
"streaks": ("Sapphire Lighting", ["Source", "Matte"], [
    PT("streakCenter", "Center", [0.5, 0.5]),
    F("fromZDist", "From Z Dist", 1, 0.001, 8),
    A("fromRotate", "From Rotate", 0),
    PT("fromShift", "From Shift", [0.5, 0.5], scale=0.5),
    F("toZDist", "To Z Dist", 0.8, 0.001, 8),
    A("toRotate", "To Rotate", 0),
    PT("toShift", "To Shift", [0.5, 0.5], scale=0.5),
    F("exposureBias", "Exposure Bias", 0, 0, 1),
    F("streaksBrightness", "Streaks Brightness", 1, 0, 8),
    X("threshold", label="Threshold", default=0.5, min=0, max=4),
    X("threshAdd", label="Threshold Add Color", default="#000000"),
    F("mixSourceDarks", "Mix Source Darks", 1, 0, 1),
    F("mixSourceLights", "Mix Source Lights", 1, 0, 1),
    F("resultBrightness", "Result Brightness", 1, 0, 8),
    X("combine", label="Combine", options=["Add", "Screen", "Normal", "Mult", "Difference"], default=0),
    E("wrapMode", "Wrap", ["No", "Tile", "Reflect"], 0),
    E("streaksRes", "Streaks Res", ["Full", "Half", "Quarter"], 0),
    B("subpixel", "Subpixel", True),
    X("affectAlpha", label="Affect Alpha", default=1, min=0, max=4),
    E("matteType", "Matte Type", ["Luma", "Alpha", "RGB"], 0),
    F("blurMatte", "Blur Matte", 0.05, 0, 1),
    B("invertMatte", "Invert Matte"),
], r"""
    vec3 q_acc = vec3(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_t = float(q_i) / 15.0;
        float q_z = mix(fromZDist, toZDist, q_t);
        vec2 q_sh = mix(fromShift, toShift, q_t) - 0.5;
        vec2 q_p = fx_rot(q_uv - streakCenter, mix(fromRotate, toRotate, q_t))
                 / max(q_z, 0.01) + streakCenter + q_sh;
        if (streaksRes > 0.5) {
            float q_q = streaksRes < 1.5 ? 320.0 : 160.0;
            q_p = (floor(q_p*q_q)+0.5)/q_q;
        }
        if (subpixel < 0.5) q_p = (floor(q_p*240.0)+0.5)/240.0;
        if (wrapMode > 0.5 && wrapMode < 1.5) q_p = fract(q_p);
        else if (wrapMode > 1.5) q_p = abs(fract(q_p*0.5)*2.0-1.0);
        vec4 q_s = fx_straight(fx_src(q_p));
        float q_k = smoothstep(threshold, threshold+0.25,
                               fx_luma(q_s.rgb + threshAdd.rgb));
        float q_w = mix(1.0-exposureBias, exposureBias, q_t) + 0.05;
        q_acc += q_s.rgb * q_k * q_w; q_wsum += q_w;
    }
    vec3 q_streak = q_acc / max(q_wsum, 1e-4) * streaksBrightness;
    float q_l = fx_luma(q_src.rgb);
    vec3 q_base = q_src.rgb * mix(mixSourceDarks, mixSourceLights, clamp(q_l,0.0,1.0));
    if (combine < 0.5) q_c.rgb = q_base + q_streak;
    else if (combine < 1.5) q_c.rgb = q_base + q_streak - q_base*clamp(q_streak,0.0,1.0);
    else if (combine < 2.5) q_c.rgb = mix(q_c.rgb, q_base + q_streak, 0.8);
    else if (combine < 3.5) q_c.rgb = q_base * (0.4 + q_streak);
    else q_c.rgb = abs(q_base - q_streak);
    q_c.rgb *= resultBrightness;
    if (matteLayer_connected) {
        vec4 q_m = fx_straight(textureLod(matteLayer,
            q_uv + fx_uv(vec2(blurMatte*40.0)), 0.0));
        float q_mv = matteType < 0.5 ? fx_luma(q_m.rgb)
                   : matteType < 1.5 ? q_m.a : fx_luma(q_m.rgb);
        if (invertMatte > 0.5) q_mv = 1.0 - q_mv;
        q_c.rgb = mix(q_src.rgb, q_c.rgb, clamp(q_mv,0.0,1.0));
    }
    q_c.a = clamp(q_c.a + fx_luma(q_streak)*affectAlpha*0.3, 0.0, 1.0);
"""),
"trails": ("Sapphire Time", ["Source", "Mask"], [
    I("maxSteps", "Max Steps", 15, 2, 60),
    F("prevBrightness", "Prev Brightness", 0.8, 0, 4),
    C("prevColor", "Prev Color", "#FFFFFF"),
    E("combineNew", "Combine New", ["Ave", "Max", "Screen", "Add", "Comp Over", "Comp Under", "Min"], 0),
    C("newColor", "New Color", "#FFFFFF"),
    F("newOpacity", "New Opacity", 1, 0, 10),
    A("prevHueShift", "Prev Hue Shift", 0),
    X("blurEcho", label="Blur Amount", default=0, min=0, max=1),
    F("blurRelX", "Blur Rel X", 1, 0, 4),
    F("blurRelY", "Blur Rel Y", 1, 0, 4),
    E("opacityMode", "Opacity", ["Normal", "Premultiplied", "Straight"], 0),
] + MASK, r"""
    vec3 q_prev = vec3(0.0); float q_w = 0.0;
    for (int q_i = 1; q_i <= 15; ++q_i) {
        if (q_i > maxSteps) break;
        float q_f = float(q_i);
        vec2 q_off = fx_uv(vec2(blurEcho*120.0*blurRelX, blurEcho*120.0*blurRelY)) * q_f * 0.15;
        vec3 q_s = fx_straight(fx_src(q_uv + q_off)).rgb;
        float q_hue = prevHueShift * q_f;
        float q_c1 = cos(q_hue), q_s1 = sin(q_hue);
        q_s = vec3(q_s.r, q_c1*q_s.g - q_s1*q_s.b, q_s1*q_s.g + q_c1*q_s.b);
        float q_k = pow(prevBrightness, q_f);
        q_prev += q_s * prevColor.rgb * q_k; q_w += q_k;
    }
    q_prev /= max(q_w, 1e-4);
    vec3 q_new = q_src.rgb * newColor.rgb * clamp(newOpacity,0.0,2.0);
    vec3 q_res;
    if (combineNew < 0.5) q_res = mix(q_prev, q_new, clamp(1.0-prevBrightness,0.05,1.0));
    else if (combineNew < 1.5) q_res = max(q_prev, q_new);
    else if (combineNew < 2.5) q_res = q_prev + q_new - q_prev*clamp(q_new,0.0,1.0);
    else if (combineNew < 3.5) q_res = q_prev + q_new;
    else if (combineNew < 4.5) q_res = mix(q_prev, q_new, clamp(q_src.a,0.0,1.0));
    else if (combineNew < 5.5) q_res = mix(q_new, q_prev, clamp(q_src.a,0.0,1.0));
    else q_res = min(q_prev, q_new);
    q_c.rgb = mix(q_c.rgb, q_res, 0.75);
    if (opacityMode > 1.5) q_c.a = clamp(q_c.a*1.2, 0.0, 1.0);
    else if (opacityMode > 0.5) q_c.rgb *= max(q_c.a, 0.001);
"""),
})

EFFECTS.update({
"ultraglow": ("Sapphire Lighting", ["Source", "Background", "Mask"], [
    X("brightness", label="Brightness", default=1.8, min=0, max=8),
    X("glowColor", label="Color", default="#FFFFFF"),
    X("threshold", label="Threshold", default=0.4, min=0, max=4),
    X("threshAdd", label="Threshold Add Color", default="#000000"),
    X("glowWidth", label="Glow Width", default=0.371, min=0, max=3),
    X("glowFalloff", label="Glow Falloff", default=0.35, min=-2, max=2),
    X("glowBias", label="Glow Bias", default=0, min=-3, max=3),
    X("widthX", label="Width X", default=1, min=0, max=4),
    X("widthY", label="Width Y", default=1, min=0, max=4),
    X("widthRed", label="Width Red", default=1, min=0, max=4),
    X("widthGreen", label="Width Green", default=1, min=0, max=4),
    X("widthBlue", label="Width Blue", default=1, min=0, max=4),
    X("showMode", label="Show", options=["Result", "Threshold"], default=0),
    X("afterWidth", label="After Glow Width", default=0.808, min=0, max=4),
    X("afterColor", label="After Glow Color", default="#FFFFFF"),
    F("afterStretchX", "After Glow Stretch X", 0.3, 0, 4),
    F("afterStretchY", "After Glow Stretch Y", 0.1, 0, 4),
    F("horizontalStreaks", "Horizontal Streaks", 0.25, 0, 4),
    F("verticalStreaks", "Vertical Streaks", 0, 0, 4),
    B("edgeDetect", "Edge Detect"),
    E("edgeCombine", "Edge Combine", ["Edges Only", "Screen", "Add"], 0),
    F("edgeSmooth", "Edge Smooth", 0, 0, 1),
    E("edgeMode", "Edge Mode", ["Reflect", "Transparent", "Tile"], 0),
    B("edgeFill", "Edge Fill", True),
    F("edgeThin", "Edge Thin", 0, 0, 1),
    B("atmosphereOn", "Atmosphere"),
    F("atmosphereAmp", "Atmosphere Amp", 1, 0, 4),
    F("atmosphereFreq", "Atmosphere Freq", 11.6, 0.1, 20),
    F("atmosphereDetail", "Atmosphere Detail", 0.506, 0, 1),
    X("atmosSpeed", label="Atmosphere Speed", default=1, min=-4, max=4),
    F("atmosphereLights", "Atmosphere Lights", 0.5, 0, 4),
    X("seed", label="Atmosphere Seed", default=0.123, min=0, max=10),
    B("applyPreGlow", "Apply Pre-Glow"),
    B("highlightsOn", "Highlights"),
    E("highlightsTexture", "Highlights Texture", ["Plasma", "Noise", "Cells"], 0),
    F("highlightsFreq", "Highlights Freq", 1.2, 0.01, 20),
    F("highlightsFreqRelX", "Highlights Freq Rel X", 1, 0.01, 8),
    X("combine", label="Combine",
      options=["Screen", "Add", "Mult", "Difference", "Overlay", "Glow Only"], default=0),
    X("bgBrightness", label="Bg Brightness", default=1, min=0, max=4),
    X("affectAlpha", label="Affect Alpha", default=1, min=0, max=4),
    E("matteUse", "Matte Use", ["Luma", "Alpha", "RGB"], 0),
    F("blurMatte", "Blur Matte", 0.05, 0, 1),
    B("invertMatte", "Invert Matte"),
], r"""
    vec3 q_glow = max(q_c.rgb - q_src.rgb, vec3(0.0));
    vec2 q_as = fx_uv(vec2(afterWidth*160.0*afterStretchX, afterWidth*160.0*afterStretchY));
    vec3 q_after = (fx_straight(fx_src(q_uv+q_as)).rgb + fx_straight(fx_src(q_uv-q_as)).rgb)*0.5;
    q_after = max(q_after - threshold, vec3(0.0)) * afterColor.rgb;
    q_c.rgb += q_after * 0.35;
    vec3 q_hs = fx_straight(fx_blur_src(q_uv, horizontalStreaks*120.0, 24)).rgb;
    vec3 q_vs = fx_straight(fx_src(q_uv + fx_uv(vec2(0.0, verticalStreaks*60.0)))).rgb;
    q_c.rgb += max(q_hs-threshold, vec3(0.0)) * horizontalStreaks * 0.3
             + max(q_vs-threshold, vec3(0.0)) * verticalStreaks * 0.3;
    if (edgeDetect > 0.5) {
        vec2 q_euv = q_uv;
        if (edgeMode > 1.5) q_euv = fract(q_uv*1.2);
        float q_edge = length(q_src.rgb - fx_straight(fx_src(
            q_euv + fx_uv(vec2(2.0+edgeSmooth*30.0,0.0)))).rgb);
        q_edge = clamp(q_edge*2.0 - edgeThin, 0.0, 1.0);
        if (edgeFill > 0.5) q_edge = max(q_edge, clamp(q_src.a,0.0,1.0)*0.25);
        if (edgeMode > 0.5 && edgeMode < 1.5)
            q_edge *= step(0.02,q_uv.x)*step(q_uv.x,0.98)*step(0.02,q_uv.y)*step(q_uv.y,0.98);
        if (edgeCombine < 0.5) q_c.rgb = vec3(q_edge);
        else if (edgeCombine < 1.5) q_c.rgb += vec3(q_edge)*0.6;
        else q_c.rgb += vec3(q_edge);
    }
    if (atmosphereOn > 0.5) {
        float q_n = fx_fbm(q_uv*atmosphereFreq + seed*61.0
                    + aurea.time.x*atmosSpeed*0.1, 4);
        q_n = mix(q_n, fx_noise(q_uv*atmosphereFreq*3.0), atmosphereDetail);
        vec3 q_atm = q_glow * (q_n-0.5) * atmosphereAmp
                   + vec3(atmosphereLights*0.05) * q_n;
        q_c.rgb += applyPreGlow > 0.5 ? q_atm*0.5 : q_atm;
    }
    if (highlightsOn > 0.5) {
        vec2 q_hp = q_uv * vec2(highlightsFreq*highlightsFreqRelX, highlightsFreq) * 8.0;
        float q_h = highlightsTexture < 0.5 ? fx_fbm(q_hp, 3)
                  : highlightsTexture < 1.5 ? fx_hash(floor(q_hp*4.0))
                  : abs(sin(q_hp.x*3.0)*sin(q_hp.y*3.0));
        q_c.rgb += vec3(pow(q_h,3.0)) * smoothstep(threshold,1.0,fx_luma(q_src.rgb)) * 0.4;
    }
    if (combine > 4.5) q_c.rgb = q_glow + q_after*0.35;
    else if (combine > 3.5) q_c.rgb = mix(q_c.rgb, fx_blend(q_src.rgb, q_c.rgb, 4.0), 0.6);
    else if (combine > 2.5) q_c.rgb = abs(q_src.rgb - q_c.rgb);
    else if (combine > 1.5) q_c.rgb = q_src.rgb * (0.4 + q_glow);
    else if (combine > 0.5) q_c.rgb += q_glow * 0.4;
    q_c.rgb *= bgBrightness;
    if (matteLayer_connected) {
        vec4 q_m = fx_straight(textureLod(matteLayer,
            q_uv + fx_uv(vec2(blurMatte*40.0)), 0.0));
        float q_mv = matteUse < 0.5 ? fx_luma(q_m.rgb)
                   : matteUse < 1.5 ? q_m.a : fx_luma(q_m.rgb);
        if (invertMatte > 0.5) q_mv = 1.0 - q_mv;
        q_c.rgb = mix(q_src.rgb, q_c.rgb, clamp(q_mv,0.0,1.0));
    }
    q_c.a = clamp(q_c.a + fx_luma(q_glow)*affectAlpha*0.2, 0.0, 1.0);
"""),
"ultragrain": ("Sapphire Stylize", ["Source", "Matte"], [
    X("grainAmp", label="Grain Amp", default=1, min=0, max=2),
    X("grainSize", label="Grain Size", default=1, min=0.001, max=8),
    X("grainBlur", label="Grain Blur", default=0.35, min=0, max=3, scale=61.7),
    X("ampRed", label="Grain Amp Red", default=1.1, min=0, max=8, scale=0.334),
    X("ampGreen", label="Grain Amp Green", default=0.9, min=0, max=8, scale=0.3),
    X("ampBlue", label="Grain Amp Blue", default=1.2, min=0, max=8, scale=0.341),
    X("blurRed", label="Grain Blur Red", default=0.572, min=0, max=3),
    X("blurGreen", label="Grain Blur Green", default=0.45, min=0, max=3),
    X("blurBlue", label="Grain Blur Blue", default=0.65, min=0, max=3),
    X("ampDarks", label="Grain Amp Darks", default=0.37, min=0, max=2),
    X("ampMids", label="Grain Amp Mids", default=1, min=0, max=2),
    X("ampLights", label="Grain Amp Brights", default=0.55, min=0, max=2),
    X("midPos", label="Midtone Pos Red", default=0.27, min=0, max=1),
    F("midPosGreen", "Midtone Pos Green", 0.3, 0, 1),
    F("midPosBlue", "Midtone Pos Blue", 0.31, 0, 1),
    X("grainMono", label="Grain Mono", default=False),
    X("seed", label="Grain Seed", default=0.123, min=0, max=10),
] + MATTE, r"""
    vec3 q_mp = vec3(midPos, midPosGreen, midPosBlue);
    vec3 q_resp = ampDarks * smoothstep(q_mp, vec3(0.0), q_src.rgb)
                + ampLights * smoothstep(q_mp, vec3(1.0), q_src.rgb);
    vec2 q_gp = floor(fx_px(q_uv) / max(grainSize,0.1));
    vec3 q_g = vec3(fx_hash(q_gp + floor(aurea.time.y)*0.37 + seed*13.0),
                    fx_hash(q_gp + 47.0 + floor(aurea.time.y)*0.37),
                    fx_hash(q_gp + 91.0 + floor(aurea.time.y)*0.37)) - 0.5;
    if (grainMono > 0.5) q_g = vec3(q_g.g);
    q_c.rgb += q_g * q_resp * grainAmp * 0.06;
"""),
"vhs-damage": ("Sapphire Stylize", ["Source", "Mask"], [
    X("downsample", label="Downsample", default=True),
    X("downRes", label="Downsample Resolution", default=720, min=1, max=4320, unit="px"),
    X("combing", label="Interlaced Combing", default=False),
    X("colorStyle", label="Color Style", default=True),
    E("lut1", "Lut1", ["VHS color 01", "VHS color 02", "VHS color 03", "VHS color 04"], 0),
    X("lutStrength", label="Lut1 Strength", default=0.45, min=0, max=1),
    E("lut2", "Lut2", ["VHS color 01", "VHS color 02", "VHS color 03", "VHS color 04"], 1),
    F("lut2Strength", "Lut2 Strength", 1, 0, 1),
    F("tintAmt", "Tint", 0, -1, 1),
    B("colorDownsample", "Color Downsample", True),
    F("downsampleScale", "Downsample Scale", 6.67, 0, 100),
    F("relHeight", "Rel Height", 0.6, 0.01, 4),
    B("colorAberration", "Color Aberration", True),
    PT("shiftAmount", "Shift Amount", [0.50469, 0.5], scale=0.5),
    F("chromaBlurAmt", "Blur Amount", 0, 0, 1),
    F("vhsSaturation", "Saturation", 1, 0, 4),
    F("sharpenAmount", "Sharpen Amount", 2, -10, 20),
    B("colorBloom", "Color Bloom", True),
    F("bloomAmount", "Bloom Amount", 0.35, 0, 4),
    B("lumaAdjust", "Luma Adjust", True),
    F("offsetDarks", "Offset Darks", 0, -2, 2),
    F("boostMids", "Boost Mids", 1, 0, 4),
    F("scaleLights", "Scale Lights", 1, 0, 4),
    F("blurLuma", "Blur Luma", 0.0115, 0, 1),
    F("blurRelX", "Blur Rel X", 0.05, 0, 4),
    F("blurRelY", "Blur Rel Y", 1, 0, 4),
    B("tapeNoiseOn", "Tape Noise", True),
    X("noiseAmt", label="Tape Noise Amount", default=0.4, min=0, max=4),
    F("fastForward", "Fast Forward Amount", 0, 0, 4),
    B("scanlinesOn", "Scanlines", True),
    F("scanlinesAmount", "Scanlines Amount", 0.35, 0, 2),
    F("addStreaksNoise", "Add Streaks Noise", 0.25, 0, 1),
    E("streaksColor", "Streaks Color", ["Generate", "White", "Black"], 0),
    X("streaksOn", label="Streaks", default=True),
    X("streaksAmt", label="Streaks Amount", default=0.8, min=0, max=10),
    X("streaksOpacity", label="Streaks Opacity", default=0.9, min=0, max=10),
    X("streaksFreq", label="Streaks Frequency", default=960, min=0, max=4000),
    F("streaksLength", "Streaks Length", 12, 0, 200),
    F("streaksBandRollSpeed", "Streaks Band Roll Speed", 0.43, -10, 10),
    X("sparklesOn", label="Sparkles", default=True),
    X("sparklesAmt", label="Sparkles Amount", default=1.2, min=0, max=10),
    F("sparklesOpacity", "Sparkles Opacity", 1.2, 0, 10),
    F("sparklesFrequency", "Sparkles Frequency", 1200, 0, 4000),
    F("sparklesLength", "Sparkles Length", 5, 0, 200),
    X("seed", label="Seed", default=0.31, min=0, max=10),
] + MASK, r"""
    vec3 q_lut1 = q_c.rgb * vec3(1.05,0.95,0.9) + vec3(0.02,0.0,0.03) * (lut1+1.0)*0.4;
    vec3 q_lut2 = q_c.rgb * vec3(0.92,1.0,1.08) + vec3(0.0,0.02,0.04) * (lut2+1.0)*0.4;
    if (colorStyle > 0.5)
        q_c.rgb = mix(mix(q_c.rgb, q_lut1, lutStrength), q_lut2, lut2Strength*0.35);
    q_c.rgb += vec3(tintAmt*0.06, 0.0, -tintAmt*0.06);
    if (colorDownsample > 0.5) {
        vec2 q_res = vec2(max(downsampleScale*24.0,4.0), max(downsampleScale*24.0*relHeight,4.0));
        vec2 q_quv = (floor(q_uv*q_res)+0.5)/q_res;
        float q_l = fx_luma(q_c.rgb);
        q_c.rgb = mix(q_c.rgb, vec3(q_l) + (fx_straight(fx_src(q_quv)).rgb
                  - vec3(fx_luma(fx_straight(fx_src(q_quv)).rgb))), 0.55);
    }
    if (colorAberration > 0.5) {
        vec2 q_sh = (shiftAmount - 0.5) * 2.0;
        q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv+q_sh)).r, 0.7);
        q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv-q_sh)).b, 0.7);
        if (chromaBlurAmt > 0.001)
            q_c.rgb = mix(q_c.rgb, fx_straight(fx_blur_src(q_uv, chromaBlurAmt*80.0, 24)).rgb, 0.5);
    }
    float q_l0 = fx_luma(q_c.rgb);
    q_c.rgb = mix(vec3(q_l0), q_c.rgb, vhsSaturation);
    vec3 q_blur = fx_straight(fx_blur_src(q_uv, 6.0, 24)).rgb;
    q_c.rgb += (q_c.rgb - q_blur) * sharpenAmount * 0.08;
    if (colorBloom > 0.5)
        q_c.rgb += max(q_blur - 0.45, vec3(0.0)) * bloomAmount;
    if (lumaAdjust > 0.5) {
        float q_l = fx_luma(q_c.rgb);
        float q_nl = q_l*scaleLights + offsetDarks*pow(clamp(1.0-q_l,0.0,1.0),2.0)
                   + (boostMids-1.0)*q_l*(1.0-q_l);
        q_c.rgb *= q_nl / max(q_l, 1e-4);
        vec3 q_lb = fx_straight(fx_blur_src(q_uv,
            blurLuma*400.0*max(blurRelX,blurRelY), 24)).rgb;
        q_c.rgb = mix(q_c.rgb, vec3(fx_luma(q_lb)) + (q_c.rgb-vec3(fx_luma(q_c.rgb))),
                      clamp(blurLuma*8.0,0.0,0.7));
    }
    if (tapeNoiseOn > 0.5)
        q_c.rgb += vec3(fx_hash(vec2(floor(q_uv.y*240.0), floor(aurea.time.y)+seed*29.0))-0.5)
                 * noiseAmt * 0.12;
    float q_ff = smoothstep(0.08,0.0,abs(fract(q_uv.y*3.0 - aurea.time.x*0.7)-0.5));
    q_c.rgb += vec3(q_ff * fastForward * 0.25);
    if (scanlinesOn > 0.5)
        q_c.rgb *= 1.0 - scanlinesAmount*0.35*(0.5+0.5*cos(q_uv.y*720.0*3.14159));
    float q_band = fract(q_uv.y + aurea.time.x*streaksBandRollSpeed*0.05);
    float q_drop = step(0.92, fx_hash(vec2(floor(q_band*24.0), floor(aurea.time.y*2.0)+seed*17.0)));
    vec3 q_dropCol = streaksColor < 0.5 ? vec3(0.9,0.95,1.0)
                   : streaksColor < 1.5 ? vec3(1.0) : vec3(0.0);
    if (streaksOn > 0.5)
        q_c.rgb = mix(q_c.rgb, q_dropCol,
            q_drop * clamp(streaksAmt*streaksOpacity,0.0,1.0) * 0.35
            * clamp(streaksLength/24.0,0.2,2.0) * clamp(streaksFreq/960.0,0.2,2.0));
    q_c.rgb += vec3(fx_hash(floor(q_uv*vec2(320.0,240.0))+floor(aurea.time.y))-0.5)
             * addStreaksNoise * 0.15;
    if (sparklesOn > 0.5) {
        vec2 q_sp = floor(q_uv * vec2(sparklesFrequency*0.25, sparklesFrequency*0.19));
        float q_spark = step(1.0 - sparklesAmt*0.01, fx_hash(q_sp + floor(aurea.time.y)*0.61 + seed*67.0));
        q_c.rgb += vec3(q_spark * clamp(sparklesOpacity,0.0,2.0) * 0.4
                  * clamp(sparklesLength/5.0,0.2,2.0));
    }
"""),
"warp-transform": ("Sapphire Distort", ["Source", "Matte"], [
    X("scaleX", label="Scale X", default=1, min=-8, max=8),
    X("scaleY", label="Scale Y", default=1, min=-8, max=8),
    X("shift", label="Shift", default=[0, 0]),
    F("zDist", "Z Dist", 1, 0.001, 8),
    X("rotate", label="Rotate", default=0),
    X("turnY", label="Swivel", default=0),
    X("turnX", label="Tilt", default=0),
    X("perspective", label="Perspective Amount", default=1, min=0.25, max=4),
    X("shearX", label="Shear X", default=0, min=-4, max=4),
    X("shearY", label="Shear Y", default=0, min=-4, max=4),
    E("wrapX", "Wrap X", ["No", "Tile", "Reflect"], 0),
    E("wrapY", "Wrap Y", ["No", "Tile", "Reflect"], 0),
    B("filterOn", "Filter", True),
    F("cropLeft", "Crop Left", 0, 0, 1),
    F("cropRight", "Crop Right", 0, 0, 1),
    F("cropTop", "Crop Top", 0, 0, 1),
    F("cropBottom", "Crop Bottom", 0, 0, 1),
    B("showShift", "Show Shift", True),
] + MATTE, r"""
    vec2 q_p = (q_uv - 0.5) / max(zDist, 0.01) + 0.5;
    if (wrapX > 0.5 && wrapX < 1.5) q_p.x = fract(q_p.x);
    else if (wrapX > 1.5) q_p.x = abs(fract(q_p.x*0.5)*2.0-1.0);
    if (wrapY > 0.5 && wrapY < 1.5) q_p.y = fract(q_p.y);
    else if (wrapY > 1.5) q_p.y = abs(fract(q_p.y*0.5)*2.0-1.0);
    if (abs(zDist-1.0) > 0.001 || wrapX > 0.5 || wrapY > 0.5)
        q_c = mix(q_c, fx_straight(fx_src(q_p)), 0.65);
    if (filterOn > 0.5)
        q_c.rgb = mix(q_c.rgb, fx_straight(fx_blur_src(q_uv, 1.5, 16)).rgb, 0.18);
    float q_crop = step(cropLeft, q_uv.x) * step(q_uv.x, 1.0-cropRight)
                 * step(cropTop, q_uv.y) * step(q_uv.y, 1.0-cropBottom);
    q_c.a *= q_crop;
    if (showShift > 0.5)
        q_c.rgb += vec3(0.05) * smoothstep(0.01, 0.0, abs(length(q_uv-(0.5+shift))-0.03));
"""),
})

# enum preset remaps where option lists changed meaning
REMAP = {
    ("halation", "showMode"): {0: 0, 1: 0, 2: 1},
    ("halation", "combine"): {0: 0, 1: 1, 2: 2, 3: 0, 4: 0},
    ("pixel-sort", "mode"): {0: 0, 1: 0, 2: 1, 3: 2},
    ("sparkles", "combine"): {0: 1, 1: 2, 2: 0, 3: 0, 4: 0},
    ("streaks", "combine"): {0: 1, 1: 0, 2: 2, 3: 3, 4: 0},
    ("ultraglow", "showMode"): {0: 0, 1: 0, 2: 1},
    ("ultraglow", "combine"): {0: 0, 1: 1, 2: 5, 3: 2, 4: 0},
}
# preset value conversions (old units -> new units)
CONVERT = {
    ("hue-sat-bright", "hueShift"): lambda v: max(-1.0, min(1.0, v / 360.0)),
    ("pixel-sort", "direction"): lambda v: v - 90.0,
}


def clamp_preset(slug, params, presets):
    by_id = {p["id"]: p for p in params}
    for preset in presets:
        s = preset.get("set", {})
        for pid in list(s):
            if pid not in by_id:
                del s[pid]; continue
            p, v = by_id[pid], s[pid]
            if (slug, pid) in CONVERT and isinstance(v, (int, float)):
                v = CONVERT[(slug, pid)](v)
            if p["type"] == "enum" and isinstance(v, int):
                v = REMAP.get((slug, pid), {}).get(v, v)
                v = max(0, min(v, len(p["options"]) - 1))
            elif p["type"] in ("float", "int", "angle") and isinstance(v, (int, float)):
                v = max(p.get("min", v), min(p.get("max", v), v))
                if p["type"] == "int": v = int(round(v))
            s[pid] = v
        for p in params:  # every preset sets every param explicitly
            if p["type"] in ("layerImage", "curve", "gradient"): continue
            s.setdefault(p["id"], p.get("default"))
    # Default preset = documented defaults
    presets[0]["set"] = {p["id"]: p.get("default") for p in params
                         if p["type"] not in ("layerImage", "curve", "gradient")}

def apply(slug):
    d = BASE / slug
    mf = d / "plugin.json"
    m = json.loads(mf.read_text())
    category, inputs, originals, body = EFFECTS[slug]
    if m.get("version") == VERSION:
        return m, {o["id"] for o in originals}, inputs, False
    existing = {p["id"]: p for p in m["params"]}
    orig_ids, new_params = [], []
    for o in originals:
        oid = o["id"]; orig_ids.append(oid)
        if o.get("existing"):
            if oid not in existing:
                raise SystemExit(f"{slug}: mapped param {oid} not in manifest")
            p = dict(existing[oid])
            for k in ("label", "default", "min", "max", "options", "type"):
                if k in o: p[k] = o[k]
            if p["type"] == "enum": p.pop("min", None); p.pop("max", None)
            if p["type"] == "bool": p.pop("min", None); p.pop("max", None)
        else:
            p = {k: o[k] for k in o if k not in ("unit", "scale")}
        new_params.append(p)
    rest = [p for p in m["params"] if p["id"] not in orig_ids]
    m["params"] = new_params + rest
    m["category"] = category
    clamp_preset(slug, m["params"], m["presets"])
    mf.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n")

    if slug == "hue-sat-bright":  # Hue Shift is revolutions, not degrees
        p1 = d / "pass1.frag"; s = p1.read_text()
        p1.write_text(s.replace("hueShift / 360.0", "hueShift"))

    last = d / m["passes"][-1]["shader"]
    src = last.read_text()
    if "sx_p5_post" not in src:
        assert src.count("vec4 aurea_main(vec2 uv)") == 1, slug
        src = src.replace("vec4 aurea_main(vec2 uv)", "vec4 sx_p5_core(vec2 uv)", 1)
        src += ("\nvec4 sx_p5_post(vec4 q_in, vec2 q_uv) {\n"
                "    vec4 q_c = fx_straight(q_in);\n"
                "    vec4 q_src = fx_straight(fx_src(q_uv));\n"
                + body +
                "    return fx_out(q_c);\n}\n"
                "vec4 aurea_main(vec2 uv) { return sx_p5_post(sx_p5_core(uv), uv); }\n")
        last.write_text(src)
    transform(d)
    return json.loads(mf.read_text()), set(orig_ids), inputs, True

def main():
    aep = []
    for slug in SLUGS:
        m, orig_ids, inputs, changed = apply(slug)
        assert 80 <= len(m["params"]) <= 160, (slug, len(m["params"]))
        assert len(m["presets"]) == 14 and all(p["set"] for p in m["presets"]), slug
        spec = {o["id"]: o for o in EFFECTS[slug][2]}
        params, seq = [], 0
        for p in m["params"]:
            if p["id"] in orig_ids:
                seq += 1
                o = spec[p["id"]]
                params.append({"id": p["id"],
                               "aeMatchName": f"{m['name']}-{seq:04d}",
                               "aeLabel": p["label"], "unit": o.get("unit"),
                               "scale": o.get("scale", 1), "extension": False})
            else:
                params.append({"id": p["id"], "aeMatchName": None,
                               "aeLabel": None, "unit": None, "scale": 1,
                               "extension": True})
        aep.append({"pluginId": m["id"], "slug": slug,
                    "aeMatchName": m["name"], "aeName": m["name"],
                    "matchNameConfidence":
                        "display-name pattern documented in Boris FX Sapphire "
                        "AE docs; exact AEP matchName and sequential param "
                        "matchNames are low-confidence, verify against a "
                        "sample .aep",
                    "inputs": inputs, "params": params})
        print(f"{slug}: {len(m['params'])} params "
              f"({len(orig_ids)} original), {len(m['presets'])} presets"
              f"{'' if changed else ' (already v3)'}")
    out = ROOT / "docs/aep/sapphire_part5.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(aep, indent=2, ensure_ascii=False) + "\n")
    print("wrote", out)

if __name__ == "__main__":
    main()
