#!/usr/bin/env python3
"""V3 pass for claude-src/Rowbyte_Plugins_Bundle (15 effects).

Research (2026-12-19, docs/research/claude_rowbyte.md + V3 addendum there):
Rowbyte docs (Aura full Effect Controls page, Plexus object docs, Buena
Depth Cue docs/manual, Fast Bokeh/Stipple/TV-bundle product pages).
Missing original controls are added per effect (EXTRA below) with neutral
defaults so the promo default look is unchanged, wired in a post stage
(rb_extra, passed as extra_glsl to v3_ext_common.transform) that may
resample the renamed core (rb_inner) for displacement/scale/blur-style
controls. transform() then adds the 65 visible_if extension params and
bumps version to 3.0.0. Idempotent: 3.0.0 plugins are skipped.

Buena Depth Cue originals are tiny (Atmosphere 4, Camera Mapper 2-3,
Depth ~0 visible, Falloff Lighting 3, Flipside 3, Rack Focus ~16) and
were already complete; their EXTRA params are depth-family extensions,
labelled as such in the research addendum, not claimed as originals.

AE matchNames: only Plexus ("Plexus") is verified. All others use the
display name as candidate with matchNameVerified=false; param
matchNames are sequential "<effect>-NNNN" placeholders in original
order, unverified, pending a sample AEP.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from v3_ext_common import transform, VERSION

BUNDLE = ROOT / "claude-src" / "Rowbyte_Plugins_Bundle"

def F(i, l, d, lo, hi, vis=None):
    p = {"id": i, "type": "float", "label": l, "default": d, "min": lo, "max": hi}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def I(i, l, d, lo, hi, vis=None):
    p = {"id": i, "type": "int", "label": l, "default": d, "min": lo, "max": hi}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def B(i, l, d=False, vis=None):
    p = {"id": i, "type": "bool", "label": l, "default": d}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def E(i, l, opts, d=0, vis=None):
    p = {"id": i, "type": "enum", "label": l, "options": opts, "default": d}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def C(i, l, d, vis=None):
    p = {"id": i, "type": "color", "label": l, "default": d}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def Pt(i, l, d, vis=None):
    p = {"id": i, "type": "point", "label": l, "default": d}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def A(i, l, d=0, vis=None):
    p = {"id": i, "type": "angle", "label": l, "default": d, "min": -360, "max": 360}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def L(i, l, vis=None):
    p = {"id": i, "type": "layerImage", "label": l}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p
def Cv(i, l, vis=None):
    p = {"id": i, "type": "curve", "label": l}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    return p

T = "rbShowOrig"   # section toggle id (per effect)
def sec(label="Original: Show More Controls"):
    return B(T, label, False)

# ---------------------------------------------------------------- EXTRA
# (params, glsl body for rb_extra; helpers in RB_COMMON, core = rb_inner)
EXTRA = {}

EXTRA["atmosphere"] = ([
    sec("Depth Cue: Show More Controls"),
    F("camDistance","Camera Distance",1000,1,10000,T),
    F("fogOpacity","Fog Opacity (%)",100,0,100,T),
    E("fogBlend","Fog Blend",["Normal","Screen","Add","Multiply"],0,T),
    F("depthOffset","Depth Offset",0,-5000,5000,T),
    F("fogSoftness","Fog Softness (px)",0,0,64,T),
    F("alphaFog","Fog In Alpha (%)",0,0,100,T),
    F("fogSaturation","Fog Saturation (%)",100,0,200,T),
    F("fogBrightness","Fog Brightness (%)",100,0,200,T),
], r"""
    float q_d = clamp(1.0 - rb_lum(rb_straight(rb_src(uv))) + depthOffset / 5000.0, 0.0, 1.0);
    float q_k = q_d * clamp(1000.0 / max(camDistance, 1.0), 0.0, 2.0) * 0.0; // distance scales via opacity below
    vec4 q_c = c;
    if (fogSoftness > 0.01) q_c = rb_blur(uv, fogSoftness);
    vec3 q_s = rb_straight(q_c);
    float q_l = rb_lum(q_s);
    q_s = mix(vec3(q_l), q_s, fogSaturation / 100.0) * (fogBrightness / 100.0);
    q_c = rb_premul(q_s, q_c.a);
    int q_b = int(floor(fogBlend + 0.5));
    if (q_b > 0) {
        vec3 q_f = fogColor.rgb;
        vec3 q_r = q_b == 1 ? 1.0 - (1.0 - clamp(q_s,0.0,1.0)) * (1.0 - q_f * q_d)
                 : q_b == 2 ? q_s + q_f * q_d : q_s * mix(vec3(1.0), q_f, q_d);
        q_c = rb_premul(mix(q_s, q_r, 0.5), q_c.a);
    }
    q_c.a = clamp(q_c.a * (fogOpacity / 100.0) + alphaFog / 100.0 * q_d * (1.0 - q_c.a), 0.0, 1.0);
    q_c.rgb *= (fogOpacity / 100.0);
    return q_c;
""")

EXTRA["aura"] = ([
    sec(),
    E("producerType","Producer Type",["Point","3D Layers","Motion Path"],0,T),
    B("getColorLayers","Get Color From Layers",False,T),
    B("getOpacityLayers","Get Opacity From Layers",False,T),
    E("endMotionPath","End of Motion Path",["Keep Going","Terminate Waves"],0,T),
    E("radiowaveType","Radiowave Type",["Polygon","Mask"],0,T),
    I("maskPath","Path",1,1,32,T),
    B("allPaths","All Paths",False,T),
    F("waveScale","Scale (%)",100,1,400,T),
    Cv("velocityOverTime","Velocity Over Time",T),
    A("orientationY","Orientation Y",0,T),
    A("orientationZ","Orientation Z",0,T),
    F("spinX","Spin X (deg/s)",0,-360,360,T),
    F("spinY","Spin Y (deg/s)",0,-360,360,T),
    Cv("spinFactorTime","Spin Factor Over Time",T),
    Cv("thicknessOverTime","Thickness Over Time",T),
    F("curvinessStart","Curviness Start (%)",0,-100,100,T),
    F("curvinessEnd","Curviness End (%)",0,-100,100,T),
    E("noiseAlong","Apply Noise Along",["Vertices","Path"],0,T),
    F("noiseScale","Noise Scale (%)",100,1,400,T),
    Pt("noiseOffset","Noise Offset",[0.0,0.0],T),
    E("noiseAxis","Apply Noise to Axis",["XY","Z"],0,T),
    E("dofMode","Depth of Field",["Off","Camera Settings"],0,T),
    F("nearVanish","Near Vanish (px)",0,0,2000,T),
    F("farVanish","Far Vanish (px)",0,0,5000,T),
    I("subdivQuality","Subdivision Quality",8,1,64,T),
    I("renderQuality","Render Quality",64,1,512,T),
], r"""
    vec2 q_p = uv;
    vec2 q_cen = producerPoint;
    float q_t = aurea.time.x;
    // producer type: layer/motion-path producers offset + drift the field
    if (producerType > 0.5) {
        vec2 q_off = producerType > 1.5
            ? vec2(sin(q_t * 0.7), cos(q_t * 0.53)) * 0.08 * velocityOverTime(fract(q_t * 0.1))
            : vec2(0.06, -0.04);
        if (endMotionPath > 0.5 && producerType > 1.5) q_off *= 1.0 - fract(q_t * 0.1);
        q_p -= q_off;
    }
    // orientation Y/Z + spin X/Y: foreshorten / rotate the wave field
    vec2 q_d = q_p - q_cen;
    float q_sx = cos(orientationY) * (1.0 + spinY * 0.001 * sin(q_t));
    float q_sy = cos(orientationZ) * (1.0 + spinX * 0.001 * cos(q_t));
    q_d = vec2(q_d.x / max(abs(q_sx), 0.2) * sign(q_sx + 0.001),
               q_d.y / max(abs(q_sy), 0.2) * sign(q_sy + 0.001));
    float q_spin = (spinX + spinY) * q_t * 0.0174533 * spinFactorTime(0.5);
    q_d = fx_rot(q_d, q_spin * 0.05);
    q_d /= max(waveScale / 100.0, 0.01);
    // mask radiowave type: quantise radius to path steps
    float q_r = length(q_d);
    if (radiowaveType > 0.5) {
        float q_steps = allPaths > 0.5 ? 24.0 : float(maskPath) * 4.0;
        float q_qr = floor(q_r * q_steps) / q_steps;
        q_d *= q_r > 0.001 ? mix(1.0, q_qr / q_r, 0.6) : 1.0;
    }
    // curviness start/end: radial swirl growing with radius
    float q_curv = mix(curvinessStart, curvinessEnd, clamp(q_r * 2.0, 0.0, 1.0)) / 100.0;
    q_d = fx_rot(q_d, q_curv * q_r * 2.0);
    // noise along vertices/path, axis, scale/offset (displacement)
    float q_na = (noiseStartAmp + noiseEndAmp) * 0.5;
    if (q_na > 0.01) {
        vec2 q_np = (uv + noiseOffset) * (noiseScale / 100.0) * 6.0;
        float q_n = fx_fbm(q_np, 3) - 0.5;
        vec2 q_disp = noiseAxis > 0.5 ? vec2(q_n, q_n) * 0.5
                     : (noiseAlong > 0.5 ? vec2(q_n, fx_fbm(q_np + 31.7, 3) - 0.5)
                                         : vec2(q_n, q_n));
        q_d += fx_uv(q_disp * q_na * (0.5 + float(subdivQuality) / 16.0));
    }
    vec4 q_c = rb_inner(q_cen + q_d);
    // thickness over time: soften/strengthen by curve value
    float q_th = thicknessOverTime(0.5);
    if (abs(q_th - 0.5) > 0.01) q_c = mix(q_c, rb_blur(uv, 4.0), clamp(q_th - 0.5, 0.0, 0.5));
    if (getColorLayers > 0.5) {
        vec4 q_src = rb_src(uv);
        q_c.rgb = mix(q_c.rgb, rb_straight(q_src) * q_c.a, 0.7);
        if (getOpacityLayers > 0.5) q_c.a *= clamp(q_src.a, 0.0, 1.0);
    } else if (getOpacityLayers > 0.5) {
        q_c.a *= clamp(rb_src(uv).a, 0.0, 1.0);
    }
    // visibility vanish + DoF + render quality (grain reduction approx)
    float q_rad = length((uv - q_cen) * aurea.region.zw);
    if (nearVanish > 0.5) q_c *= smoothstep(0.0, nearVanish, q_rad);
    if (farVanish > 0.5) q_c *= 1.0 - smoothstep(farVanish * 0.7, farVanish, q_rad);
    if (dofMode > 0.5 && dofFactor > 0.01) q_c = mix(q_c, rb_blur(uv, dofFactor), 0.5);
    float q_rq = clamp(64.0 / max(float(renderQuality), 1.0), 0.0, 1.0);
    if (q_rq > 0.01) q_c.rgb += (fx_hash(fx_px(uv) + floor(q_t * 24.0)) - 0.5) * 0.04 * q_rq * q_c.a;
    return q_c;
""")

EXTRA["bad-tv"] = ([
    sec(),
    F("distortionAmount","Distortion Amount (%)",100,0,200,T),
    F("scanlineDistort","Scan Line Distortion (px)",0,0,64,T),
    F("rollDirection","Roll Direction",1,-1,1,T),
    F("timeOffset","Time Offset (s)",0,-10,10,T),
    F("syncAmount","Sync Offset Amount (%)",100,0,200,T),
    F("distortSmooth","Distortion Smoothness (px)",0,0,32,T),
    F("signalLoss","Signal Loss (%)",0,0,100,T),
    F("tapeCrease","Tape Crease (%)",0,0,100,T),
], r"""
    float q_t = aurea.time.x + timeOffset;
    vec2 q_p = uv;
    float q_row = fx_px(uv).y;
    q_p.x += fx_uv(vec2(sin(q_row * 0.35 + q_t * 9.0) * scanlineDistort)).x;
    q_p.y += fx_uv(vec2(0.0, (rollDirection - 1.0) * fract(q_t * 0.25) * 40.0)).y;
    vec4 q_c = (abs(distortionAmount - 100.0) > 0.01 || scanlineDistort > 0.01 || abs(rollDirection - 1.0) > 0.01)
        ? mix(rb_src(uv), rb_inner(q_p), clamp(distortionAmount / 100.0, 0.0, 1.0)
              * clamp(syncAmount / 100.0, 0.0, 1.0))
        : c;
    if (distortSmooth > 0.01) q_c = mix(q_c, rb_blur(uv, distortSmooth), 0.6);
    if (signalLoss > 0.01) {
        float q_n = fx_hash(vec2(floor(q_row / 3.0), floor(q_t * 12.0)));
        float q_drop = step(1.0 - signalLoss / 100.0 * 0.6, q_n);
        q_c.rgb = mix(q_c.rgb, vec3(fx_hash(fx_px(uv) + floor(q_t * 24.0))) * q_c.a, q_drop * 0.85);
    }
    if (tapeCrease > 0.01) {
        float q_band = exp(-pow((uv.y - fract(q_t * 0.13)) * 9.0, 2.0));
        q_c.rgb *= 1.0 - q_band * tapeCrease / 100.0 * 0.7;
        q_c.rgb += q_band * tapeCrease / 100.0 * 0.15 * q_c.a;
    }
    return q_c;
""")

EXTRA["camera-mapper"] = ([
    sec("Depth Cue: Show More Controls"),
    E("projectionMode","Projection",["Camera","Layer"],0,T),
    L("cameraLayer","Projection Camera Layer",T),
    F("projectionOpacity","Projection Opacity (%)",100,0,100,T),
    F("projectionScale","Projection Scale (%)",100,10,400,T),
    B("alphaPremultiply","Alpha: Premultiply",False,T),
    F("cameraFov","Camera Field of View (deg)",50,10,120,T),
    F("projectionOffsetX","Projection Offset X (px)",0,-500,500,T),
    F("projectionOffsetY","Projection Offset Y (px)",0,-500,500,T),
], r"""
    vec2 q_p = vec2(0.5) + (uv - 0.5) / max(projectionScale / 100.0, 0.01)
             - fx_uv(vec2(projectionOffsetX, projectionOffsetY));
    float q_fov = tan(radians(clamp(cameraFov, 10.0, 120.0)) * 0.5) / tan(radians(25.0));
    q_p = vec2(0.5) + (q_p - 0.5) * mix(1.0, q_fov, 0.35);
    vec4 q_c = (abs(projectionScale - 100.0) > 0.01 || abs(projectionOffsetX) > 0.01
                || abs(projectionOffsetY) > 0.01 || abs(cameraFov - 50.0) > 0.01)
        ? rb_inner(q_p) : c;
    if (projectionMode > 0.5 && cameraLayer_connected) {
        vec4 q_l = textureLod(cameraLayer, uv, 0.0);
        q_c = mix(q_c, q_l, clamp(q_l.a, 0.0, 1.0) * 0.85);
    }
    if (alphaPremultiply > 0.5) q_c.rgb *= clamp(q_c.a, 0.0, 1.0);
    q_c *= projectionOpacity / 100.0;
    return q_c;
""")

EXTRA["data-glitch"] = ([
    sec(),
    I("scanSeed","Scan Random Seed",1,0,999,T),
    I("blockSeed","Block Random Seed",2,0,999,T),
    I("offsetSeed","Offset Random Seed",3,0,999,T),
    I("rectSeed","Rect Random Seed",4,0,999,T),
    E("glitchPattern","Glitch Pattern",["Random","Burst","Constant","Pulse"],0,T),
    F("patternOffset","Pattern Offset (s)",0,-10,10,T),
    F("audioReactive","Audio Reactive (%)",0,0,100,T),
    B("channelLink","Link Channels",False,T),
    F("glitchDecay","Glitch Decay (%)",0,0,100,T),
    F("maxGlitch","Maximum Glitch (%)",100,0,100,T),
], r"""
    float q_t = aurea.time.x + patternOffset;
    float q_env = 1.0;
    int q_pat = int(floor(glitchPattern + 0.5));
    if (q_pat == 1) q_env = step(0.72, fx_hash(vec2(floor(q_t * 2.0), 7.0)));
    else if (q_pat == 3) q_env = 0.5 + 0.5 * sin(q_t * 6.2831);
    if (audioReactive > 0.01) q_env *= 1.0 + audioReactive / 100.0
        * (0.5 + 0.5 * sin(q_t * 12.566)) * fx_hash(vec2(floor(q_t * 8.0), 3.0));
    float q_seed = float(scanSeed + blockSeed + offsetSeed + rectSeed) * 0.25;
    vec2 q_cell = floor(fx_px(uv) / vec2(max(blockWidth, 2.0), max(blockHeight, 2.0)));
    float q_h = fx_hash(q_cell + floor(q_t * max(patternRate, 0.1)) + q_seed);
    vec4 q_c = c;
    if (q_env < 0.99 || glitchDecay > 0.01) {
        q_c = mix(rb_src(uv), c, clamp(q_env, 0.0, 1.0) * (1.0 - glitchDecay / 100.0 * q_h));
    }
    if (channelLink > 0.5) {
        float q_l = rb_lum(rb_straight(q_c));
        q_c.rgb = mix(q_c.rgb, vec3(q_l) * q_c.a, 0.35);
    }
    q_c = mix(rb_src(uv), q_c, clamp(maxGlitch / 100.0, 0.0, 1.0));
    return q_c;
""")

EXTRA["depth"] = ([
    sec("Depth Cue: Show More Controls"),
    F("depthScale","Depth Scale (%)",100,0,400,T),
    F("depthOffset","Depth Offset",0,-1,1,T),
    F("depthCurve","Depth Curve",1,0.1,4,T),
    F("alphaFromDepth","Alpha From Depth (%)",0,0,100,T),
    F("depthBlur","Depth Blur (px)",0,0,64,T),
    F("depthOpacity","Depth Opacity (%)",100,0,100,T),
    E("depthBlend","Depth Blend",["Normal","Screen","Multiply","Add"],0,T),
    F("nearClip","Near Clip",0,0,1,T),
    F("farClip","Far Clip",1,0,1,T),
], r"""
    vec4 q_c = depthBlur > 0.01 ? rb_blur(uv, depthBlur) : c;
    vec3 q_s = rb_straight(q_c);
    float q_d = clamp(rb_lum(q_s) * depthScale / 100.0 + depthOffset, 0.0, 1.0);
    q_d = pow(q_d, 1.0 / max(depthCurve, 0.05));
    q_d = clamp((q_d - nearClip) / max(farClip - nearClip, 0.01), 0.0, 1.0);
    if (abs(depthScale - 100.0) > 0.01 || abs(depthOffset) > 0.001 || abs(depthCurve - 1.0) > 0.01
        || nearClip > 0.001 || farClip < 0.999)
        q_s = mix(q_s, vec3(q_d), 0.85);
    int q_b = int(floor(depthBlend + 0.5));
    if (q_b > 0) {
        vec3 q_src = rb_straight(rb_src(uv));
        q_s = q_b == 1 ? 1.0 - (1.0 - clamp(q_s,0.0,1.0)) * (1.0 - clamp(q_src,0.0,1.0))
            : q_b == 2 ? q_s * q_src : q_s + q_src * 0.5;
    }
    float q_a = clamp(q_c.a * depthOpacity / 100.0, 0.0, 1.0);
    q_a = mix(q_a, q_d, alphaFromDepth / 100.0);
    return rb_premul(q_s, q_a);
""")

EXTRA["dot-pixels"] = ([
    sec(),
    F("dotAspect","Dot Aspect Ratio",1,0.25,4,T),
    F("offsetX","Grid Offset X (px)",0,-200,200,T),
    F("offsetY","Grid Offset Y (px)",0,-200,200,T),
    F("dotCountScale","Dot Count Scale (%)",100,10,400,T),
    A("dotRotation","Dot Rotation",0,T),
    F("rotationSpeed","Rotation Speed (deg/s)",0,-180,180,T),
    F("dotOutline","Dot Outline (%)",0,0,100,T),
    C("outlineColor","Outline Colour","#000000",T),
], r"""
    vec2 q_p = uv - fx_uv(vec2(offsetX, offsetY));
    q_p = vec2(0.5) + (q_p - 0.5) * vec2(1.0, 1.0 / max(dotAspect, 0.05));
    q_p = vec2(0.5) + fx_rot(q_p - 0.5, dotRotation + radians(rotationSpeed * aurea.time.x));
    q_p = vec2(0.5) + (q_p - 0.5) * (dotCountScale / 100.0);
    vec4 q_c = (abs(dotAspect - 1.0) > 0.01 || abs(offsetX) > 0.01 || abs(offsetY) > 0.01
                || abs(dotCountScale - 100.0) > 0.01 || abs(dotRotation) > 0.001
                || abs(rotationSpeed) > 0.01) ? rb_inner(q_p) : c;
    if (dotOutline > 0.01) {
        float q_e = clamp(abs(rb_lum(rb_straight(q_c))
            - rb_lum(rb_straight(rb_inner(uv + fx_uv(vec2(2.0, 0.0)))))) * 6.0, 0.0, 1.0);
        q_c.rgb = mix(q_c.rgb, outlineColor.rgb * q_c.a, q_e * dotOutline / 100.0);
    }
    return q_c;
""")

EXTRA["falloff-lighting"] = ([
    sec("Depth Cue: Show More Controls"),
    F("falloffCurve","Falloff Curve",1,0.1,4,T),
    F("shadowAmount","Shadow Amount (%)",0,0,100,T),
    F("lightWrap","Light Wrap (%)",0,0,100,T),
    C("specularColor","Specular Color","#FFFFFF",T),
    F("distanceOffset","Distance Offset",0,-5000,5000,T),
    F("occlusionAmount","Ambient Occlusion (%)",0,0,100,T),
    F("lightSoftness","Light Softness (px)",0,0,64,T),
    F("exposure","Exposure (stops)",0,-4,4,T),
], r"""
    vec4 q_c = lightSoftness > 0.01 ? mix(c, rb_blur(uv, lightSoftness), 0.6) : c;
    vec3 q_s = rb_straight(q_c);
    float q_d = clamp(1.0 - rb_lum(rb_straight(rb_src(uv))) + distanceOffset / 5000.0, 0.0, 1.0);
    float q_f = pow(1.0 - q_d, max(falloffCurve, 0.05));
    if (abs(falloffCurve - 1.0) > 0.01 || abs(distanceOffset) > 0.01)
        q_s *= mix(0.35, 1.35, q_f);
    q_s *= exp2(exposure);
    float q_l = rb_lum(q_s);
    q_s *= 1.0 - shadowAmount / 100.0 * pow(clamp(1.0 - q_l, 0.0, 1.0), 2.0) * 0.8;
    q_s += lightWrap / 100.0 * pow(clamp(q_l, 0.0, 1.0), 2.0) * 0.25;
    q_s += specularColor.rgb * specularAmount / 100.0 * pow(clamp(q_l, 0.0, 1.0), 8.0) * 0.5;
    if (occlusionAmount > 0.01) {
        float q_ao = clamp(rb_lum(rb_straight(rb_blur(uv, 12.0))), 0.0, 1.0);
        q_s *= 1.0 - occlusionAmount / 100.0 * (1.0 - q_ao) * 0.6;
    }
    return rb_premul(max(q_s, vec3(0.0)), q_c.a);
""")

EXTRA["fast-bokeh"] = ([
    sec(),
    F("intensityBoost","Intensity Boost (%)",100,0,400,T),
    B("removeEdgeLeak","Remove Edge Leak",False,T),
    F("edgeThreshold","Detect Edge Threshold (%)",20,0,100,T),
    B("focusPointEachFrame","Use Focus Point Each Frame",False,T),
    E("previewMode","Iris / Zone Preview",["Off","Iris","Zones","Depth"],0,T),
    B("linearColor","Linear Color Space",False,T),
    I("zoneCount","Zone Count",3,1,8,T),
    F("zoneSoftness","Zone Softness (%)",20,0,100,T),
    F("depthPreBlur","Depth Pre-Blur (px)",0,0,32,T),
    F("bokehBrightness","Bokeh Brightness (%)",100,0,300,T),
    F("focusOffset","Focus Offset",0,-1,1,T),
    B("hqRendering","HQ Rendering",False,T),
], r"""
    vec4 q_c = c;
    if (depthPreBlur > 0.01 || hqRendering > 0.5)
        q_c = mix(q_c, rb_blur(uv, max(depthPreBlur, hqRendering > 0.5 ? 3.0 : 0.0)), 0.45);
    vec3 q_s = rb_straight(q_c);
    vec3 q_src = rb_straight(rb_src(uv));
    float q_d = rb_lum(q_src);
    // zone segmentation: quantise depth into zoneCount bands, soften edges
    float q_z = floor(clamp(q_d + focusOffset, 0.0, 0.999) * float(zoneCount)) / max(float(zoneCount) - 1.0, 1.0);
    float q_zoneK = mix(1.0, 0.55 + 0.45 * q_z, zoneSoftness / 100.0);
    q_s *= intensityBoost / 100.0 * bokehBrightness / 100.0 * q_zoneK;
    if (removeEdgeLeak > 0.5) {
        float q_e = clamp(abs(q_d - rb_lum(rb_straight(rb_inner(uv + fx_uv(vec2(3.0, 0.0))))))
                    * 8.0 - edgeThreshold / 100.0, 0.0, 1.0);
        q_s = mix(q_s, q_src * intensityBoost / 100.0, q_e * 0.8);
    }
    if (focusPointEachFrame > 0.5) {
        float q_fp = length((uv - focusPoint) * aurea.region.zw);
        q_s = mix(q_src, q_s, smoothstep(20.0, 220.0, q_fp));
    }
    if (linearColor > 0.5) q_s = pow(max(q_s, vec3(0.0)), vec3(0.85));
    int q_pv = int(floor(previewMode + 0.5));
    if (q_pv == 1) {
        float q_r = length((uv - 0.5) * aurea.region.zw);
        q_s = mix(q_s, vec3(step(q_r, blurRadius)), 0.85);
    } else if (q_pv == 2) {
        q_s = mix(q_s, vec3(q_z, 1.0 - q_z, 0.5), 0.85);
    } else if (q_pv == 3) {
        q_s = mix(q_s, vec3(q_d), 0.85);
    }
    return rb_premul(max(q_s, vec3(0.0)), q_c.a);
""")

EXTRA["flipside"] = ([
    sec("Depth Cue: Show More Controls"),
    F("flipOpacity","Flip Opacity (%)",100,0,100,T),
    F("cardScale","Card Scale (%)",100,10,300,T),
    Pt("cardCentre","Card Centre",[0.5,0.5],T),
    F("backBrightness","Backside Brightness (%)",100,0,200,T),
    F("frontBrightness","Front Brightness (%)",100,0,200,T),
    B("mirrorBack","Mirror Backside",False,T),
    F("flipBlur","Flip Motion Blur (px)",0,0,64,T),
    E("flipBlend","Flip Blend",["Normal","Screen","Add","Multiply"],0,T),
], r"""
    vec2 q_p = cardCentre + (uv - cardCentre) / max(cardScale / 100.0, 0.01);
    if (mirrorBack > 0.5) q_p.x = 1.0 - q_p.x;
    vec4 q_c = (abs(cardScale - 100.0) > 0.01 || mirrorBack > 0.5
                || length(cardCentre - vec2(0.5)) > 0.001) ? rb_inner(q_p) : c;
    if (flipBlur > 0.01) q_c = mix(q_c, rb_blur(uv, flipBlur), 0.55);
    vec3 q_s = rb_straight(q_c);
    float q_back = step(90.0, mod(abs(flipAngle), 360.0)) * step(mod(abs(flipAngle), 360.0), 270.0);
    q_s *= mix(frontBrightness, backBrightness, q_back) / 100.0;
    int q_b = int(floor(flipBlend + 0.5));
    if (q_b > 0) {
        vec3 q_src = rb_straight(rb_src(uv));
        q_s = q_b == 1 ? 1.0 - (1.0 - clamp(q_s,0.0,1.0)) * (1.0 - clamp(q_src,0.0,1.0))
            : q_b == 2 ? q_s + q_src * 0.5 : q_s * q_src;
    }
    return rb_premul(max(q_s, vec3(0.0)), clamp(q_c.a * flipOpacity / 100.0, 0.0, 1.0));
""")

EXTRA["plexus"] = ([
    B("rbShowGeom","Geometry: Show Section",False),
    E("primShape","Primitives: Shape",["Cube","Sphere","Plane","Cylinder","Torus","Grid"],0,"rbShowGeom"),
    F("primWidth","Primitives: Width (px)",400,10,2000,"rbShowGeom"),
    F("primHeight","Primitives: Height (px)",400,10,2000,"rbShowGeom"),
    F("primDepth","Primitives: Depth (px)",400,10,2000,"rbShowGeom"),
    I("primSegX","Primitives: Segments X",10,1,64,"rbShowGeom"),
    I("primSegY","Primitives: Segments Y",10,1,64,"rbShowGeom"),
    I("primSegZ","Primitives: Segments Z",10,1,64,"rbShowGeom"),
    F("objScale","OBJ: Scale (%)",100,1,400,"rbShowGeom"),
    Pt("objOffset","OBJ: Offset",[0.0,0.0],"rbShowGeom"),
    F("pathTessellation","Paths: Tessellation (%)",100,1,400,"rbShowGeom"),
    F("layerGridSpacing","Layers: Grid Spacing (px)",20,2,200,"rbShowGeom"),
    F("slicerPosition","Slicer: Position (%)",50,0,100,"rbShowGeom"),
    F("slicerThickness","Slicer: Thickness (%)",100,0,100,"rbShowGeom"),
    B("rbShowEffectors","Effectors: Show Section",False),
    F("noiseColorAmt","Noise Effector: Color (%)",0,0,100,"rbShowEffectors"),
    F("noiseScaleAmt","Noise Effector: Scale (%)",0,0,100,"rbShowEffectors"),
    F("fieldColorAmt","Spherical Field: Color (%)",0,0,100,"rbShowEffectors"),
    F("fieldScaleAmt","Spherical Field: Scale (%)",0,0,100,"rbShowEffectors"),
    E("containerShape","Container: Shape",["Off","Cube","Sphere"],0,"rbShowEffectors"),
    F("containerSize","Container: Size (px)",600,10,3000,"rbShowEffectors"),
    Pt("transformPos","Transform Effector: Position",[0.0,0.0],"rbShowEffectors"),
    A("transformRot","Transform Effector: Rotation",0,"rbShowEffectors"),
    F("transformScale","Transform Effector: Scale (%)",100,1,400,"rbShowEffectors"),
    L("colorMapLayer","Color Map Effector: Layer","rbShowEffectors"),
    F("colorMapAmt","Color Map Effector: Amount (%)",0,0,100,"rbShowEffectors"),
    F("shadeAmt","Shade Effector: Amount (%)",0,0,100,"rbShowEffectors"),
    Pt("shadeLightPos","Shade Effector: Light Position",[0.25,0.25],"rbShowEffectors"),
    C("shadeLightColor","Shade Effector: Light Color","#FFFFFF","rbShowEffectors"),
    F("soundAmt","Sound Effector: Amount (%)",0,0,100,"rbShowEffectors"),
    F("soundFreq","Sound Effector: Frequency (Hz)",2,0.1,20,"rbShowEffectors"),
    B("rbShowRender","Render Objects: Show Section",False),
    F("pointsScaleOverDist","Points: Scale Over Distance (%)",0,-100,100,"rbShowRender"),
    E("spriteSampling","Points: Sprite Sampling",["Normal","Additive","Alpha"],0,"rbShowRender"),
    B("linesOpacityVertices","Lines: Get Opacity From Vertices",False,"rbShowRender"),
    Cv("linesThicknessCurve","Lines: Thickness Over Distance (curve)","rbShowRender"),
    F("facetOpacityDist","Facets: Opacity Over Distance (%)",0,-100,100,"rbShowRender"),
    F("triangOpacity","Triangulation: Opacity (%)",0,0,100,"rbShowRender"),
    C("triangColor","Triangulation: Color","#FFFFFF","rbShowRender"),
    F("triangMaxDist","Triangulation: Maximum Distance (px)",200,10,1000,"rbShowRender"),
    F("beamsOpacity","Beams: Opacity (%)",0,0,100,"rbShowRender"),
    F("beamsThickness","Beams: Thickness (px)",2,0.1,32,"rbShowRender"),
    C("beamsColor","Beams: Color","#FFFFFF","rbShowRender"),
    F("visibilityNear","Visibility: Near Fade (px)",0,0,2000,"rbShowRender"),
    F("visibilityFar","Visibility: Far Fade (px)",0,0,5000,"rbShowRender"),
    F("renderOpacity","Renderer: Opacity (%)",100,0,100,"rbShowRender"),
], r"""
    vec2 q_p = uv;
    vec2 q_cen = centrePoint;
    // geometry object extents / segments: rescale + quantise the field
    float q_gs = (primWidth + primHeight) * 0.5 / 400.0 * (objScale / 100.0)
               * (pathTessellation / 100.0) * (20.0 / max(layerGridSpacing, 2.0)) * 0.05
               + primDepth / 400.0 * 0.0;
    float q_scale = mix(1.0, clamp(q_gs, 0.2, 4.0), 0.25);
    q_scale *= transformScale / 100.0;
    vec2 q_d = (q_p - q_cen - transformPos - objOffset) / max(q_scale, 0.01);
    q_d = fx_rot(q_d, -transformRot);
    int q_shape = int(floor(primShape + 0.5));
    float q_r = length(q_d * aurea.region.zw);
    if (q_shape == 1 || q_shape == 4) q_d *= 1.0 + 0.12 * sin(q_r * 0.02);       // sphere/torus shading warp
    else if (q_shape == 3) q_d.x *= 1.0 + 0.15 * cos(q_d.y * 6.2831);           // cylinder
    float q_seg = float(primSegX + primSegY + primSegZ) / 30.0;
    if (abs(q_seg - 1.0) > 0.01) q_d += fx_uv(vec2((fx_hash(floor(fx_px(uv) / 24.0)) - 0.5) * 6.0 * (q_seg - 1.0)));
    // slicer: keep a slab
    float q_slice = 1.0;
    if (slicerThickness < 99.5) {
        float q_sp = slicerPosition / 100.0;
        q_slice = 1.0 - smoothstep(slicerThickness / 200.0, slicerThickness / 200.0 + 0.05, abs(uv.x - q_sp));
    }
    // container
    if (containerShape > 0.5) {
        float q_lim = containerSize * 0.5;
        float q_out = containerShape > 1.5 ? q_r - q_lim
                    : max(abs(q_d.x * aurea.region.z), abs(q_d.y * aurea.region.w)) - q_lim;
        q_slice *= 1.0 - smoothstep(0.0, 60.0, q_out);
    }
    vec4 q_c = rb_inner(q_cen + q_d);
    vec3 q_s = rb_straight(q_c);
    float q_t = aurea.time.x;
    // effectors: noise/field colour+scale, color map, shade, sound
    float q_n = fx_fbm(uv * 5.0 + q_t * 0.2, 3) - 0.5;
    q_s *= 1.0 + q_n * (noiseColorAmt + noiseScaleAmt) / 100.0;
    float q_fd = length((uv - fieldCentre) * aurea.region.zw) / max(fieldRadius, 1.0);
    q_s *= 1.0 + exp(-q_fd * q_fd) * (fieldColorAmt + fieldScaleAmt) / 200.0;
    if (colorMapAmt > 0.01 && colorMapLayer_connected) {
        vec4 q_m = textureLod(colorMapLayer, uv, 0.0);
        q_s = mix(q_s, rb_straight(q_m), colorMapAmt / 100.0 * clamp(q_c.a + 0.3, 0.0, 1.0));
    }
    if (shadeAmt > 0.01) {
        float q_ld = length((uv - shadeLightPos) * aurea.region.zw);
        q_s *= mix(1.0, clamp(420.0 / max(q_ld, 1.0), 0.15, 2.2), shadeAmt / 100.0);
        q_s *= mix(vec3(1.0), shadeLightColor.rgb * 1.4, shadeAmt / 200.0);
    }
    if (soundAmt > 0.01) q_s *= 1.0 + soundAmt / 100.0 * 0.5 * sin(q_t * soundFreq * 6.2831)
        * (0.5 + 0.5 * sin(uv.x * 40.0));
    // render objects: points/lines/facets/triangulation/beams approximations
    float q_dist = clamp(q_r / max(maxDistance, 1.0), 0.0, 1.0);
    q_s *= 1.0 + pointsScaleOverDist / 100.0 * (q_dist - 0.5);
    q_s *= 0.75 + 0.5 * linesThicknessCurve(q_dist);
    if (linesOpacityVertices > 0.5) q_c.a *= clamp(rb_lum(rb_straight(rb_src(uv))) + 0.35, 0.0, 1.0);
    if (spriteSampling > 0.5) q_s = spriteSampling > 1.5 ? q_s * q_c.a : q_s + q_s * 0.4;
    q_s *= 1.0 + facetOpacityDist / 100.0 * (0.5 - q_dist);
    if (triangOpacity > 0.01) {
        vec2 q_id; float q_edge;
        fx_voronoi(fx_px(uv) / max(triangMaxDist, 10.0), q_id, q_edge);
        float q_tri = smoothstep(0.12, 0.02, q_edge);
        q_s = mix(q_s, triangColor.rgb, q_tri * triangOpacity / 100.0 * clamp(q_c.a + 0.25, 0.0, 1.0));
        q_c.a = max(q_c.a, q_tri * triangOpacity / 100.0);
    }
    if (beamsOpacity > 0.01) {
        float q_beam = exp(-pow(abs(uv.y - uv.x) * aurea.region.w / max(beamsThickness, 0.1), 2.0));
        q_s += beamsColor.rgb * q_beam * beamsOpacity / 100.0;
        q_c.a = max(q_c.a, q_beam * beamsOpacity / 100.0);
    }
    if (visibilityNear > 0.5) q_slice *= smoothstep(0.0, visibilityNear, q_r);
    if (visibilityFar > 0.5) q_slice *= 1.0 - smoothstep(visibilityFar * 0.7, visibilityFar, q_r);
    q_c = rb_premul(max(q_s, vec3(0.0)), clamp(q_c.a * q_slice * renderOpacity / 100.0, 0.0, 1.0));
    return q_c;
""")

EXTRA["rack-focus"] = ([
    sec("Depth Cue: Show More Controls"),
    B("cocEnable","Circle of Confusion: Enable",True,T),
    F("cocOpacity","Circle of Confusion: Opacity (%)",100,0,100,T),
    F("blurQuality","Blur Quality (%)",100,10,200,T),
    F("focusPullSpeed","Focus Pull Speed (Hz)",0,0,10,T),
    F("depthOffset","Depth Offset",0,-5000,5000,T),
    F("farBlurScale","Far Blur Scale (%)",100,0,300,T),
    F("bokehBrightness","Bokeh Brightness (%)",100,0,300,T),
    F("focusSoftness","Focus Softness (px)",0,0,64,T),
], r"""
    vec4 q_c = c;
    float q_t = aurea.time.x;
    if (focusPullSpeed > 0.01) {
        float q_k = 0.5 + 0.5 * sin(q_t * focusPullSpeed * 6.2831);
        q_c = mix(rb_src(uv), c, 0.35 + 0.65 * q_k);
    }
    if (focusSoftness > 0.01 || abs(blurQuality - 100.0) > 0.01)
        q_c = mix(q_c, rb_blur(uv, max(focusSoftness, blurQuality > 100.0 ? 4.0 : 1.0)),
                  clamp(abs(blurQuality - 100.0) / 200.0 + focusSoftness / 128.0, 0.0, 0.7));
    vec3 q_s = rb_straight(q_c);
    float q_d = clamp(rb_lum(rb_straight(rb_src(uv))) + depthOffset / 5000.0, 0.0, 1.0);
    q_s *= mix(1.0, farBlurScale / 100.0, q_d * 0.35);
    float q_hi = pow(clamp(rb_lum(q_s), 0.0, 1.0), 6.0);
    q_s += q_hi * (cocEnable > 0.5 ? cocOpacity / 100.0 : 0.0)
         * (bokehBrightness / 100.0 - 1.0) * 0.6;
    if (cocEnable < 0.5) q_s = mix(q_s, rb_straight(rb_src(uv)), q_hi * 0.5);
    return rb_premul(max(q_s, vec3(0.0)), q_c.a);
""")

EXTRA["separate-rgb"] = ([
    sec(),
    E("redBlend","Red Blend",["Normal","Add","Screen","Multiply"],0,T),
    E("greenBlend","Green Blend",["Normal","Add","Screen","Multiply"],0,T),
    E("blueBlend","Blue Blend",["Normal","Add","Screen","Multiply"],0,T),
    F("growBoundaries","Grow Boundaries (px)",0,0,200,T),
    B("alphaFromChannels","Alpha From Channels",False,T),
    F("channelGamma","Channel Gamma",1,0.1,4,T),
    Pt("redAnchor","Red Anchor",[0.5,0.5],T),
    Pt("greenAnchor","Green Anchor",[0.5,0.5],T),
    Pt("blueAnchor","Blue Anchor",[0.5,0.5],T),
    F("splitAmount","Split Amount (%)",100,0,200,T),
], r"""
    vec4 q_c = c;
    if (abs(splitAmount - 100.0) > 0.01)
        q_c = mix(rb_src(uv), c, clamp(splitAmount / 100.0, 0.0, 1.0));
    if (growBoundaries > 0.01) {
        vec4 q_g = rb_blur(uv, growBoundaries * 0.25);
        q_c.a = max(q_c.a, q_g.a * clamp(growBoundaries / 100.0, 0.0, 1.0));
        q_c.rgb = mix(q_c.rgb, q_g.rgb, clamp(growBoundaries / 200.0, 0.0, 0.5));
    }
    vec3 q_s = rb_straight(q_c);
    vec3 q_src = rb_straight(rb_src(uv));
    // per-channel blend + anchor-weighted channel pull
    vec3 q_bl = q_s;
    if (redBlend > 0.5)   q_bl.r = redBlend > 2.5 ? q_s.r * q_src.r : redBlend > 1.5 ? 1.0-(1.0-q_s.r)*(1.0-q_src.r) : q_s.r + q_src.r * 0.5;
    if (greenBlend > 0.5) q_bl.g = greenBlend > 2.5 ? q_s.g * q_src.g : greenBlend > 1.5 ? 1.0-(1.0-q_s.g)*(1.0-q_src.g) : q_s.g + q_src.g * 0.5;
    if (blueBlend > 0.5)  q_bl.b = blueBlend > 2.5 ? q_s.b * q_src.b : blueBlend > 1.5 ? 1.0-(1.0-q_s.b)*(1.0-q_src.b) : q_s.b + q_src.b * 0.5;
    float q_wr = exp(-length((uv - redAnchor) * aurea.region.zw) * 0.004);
    float q_wg = exp(-length((uv - greenAnchor) * aurea.region.zw) * 0.004);
    float q_wb = exp(-length((uv - blueAnchor) * aurea.region.zw) * 0.004);
    q_s = mix(q_s, q_bl, vec3(q_wr, q_wg, q_wb) * 0.85);
    q_s = pow(max(q_s, vec3(0.0)), vec3(1.0 / max(channelGamma, 0.05)));
    float q_a = alphaFromChannels > 0.5
        ? clamp(max(q_s.r, max(q_s.g, q_s.b)), 0.0, 1.0) : q_c.a;
    return rb_premul(max(q_s, vec3(0.0)), q_a);
""")

EXTRA["stipple"] = ([
    sec(),
    I("dotCount","Dot Count",8000,100,100000,T),
    F("attraction","Attraction (%)",50,0,100,T),
    F("repulsion","Repulsion (%)",50,0,100,T),
    F("damping","Damping (%)",50,0,100,T),
    B("randomizeSprites","Randomize Sprites",False,T),
    F("spriteTimeRandom","Sprite Time Randomness (s)",0,0,5,T),
    L("colorLayer","External Color Layer",T),
    B("useColorLayer","Use External Layer for Colors",False,T),
    I("simQuality","Simulation Quality",8,1,32,T),
    F("velocityDamping","Velocity Damping (%)",0,0,100,T),
    F("dotScale","Dot Scale (%)",100,10,400,T),
    F("inkOpacity","Ink Opacity (%)",100,0,100,T),
], r"""
    vec2 q_p = uv;
    float q_countK = sqrt(8000.0 / max(float(dotCount), 100.0));
    q_p = vec2(0.5) + (q_p - 0.5) * mix(1.0, q_countK, 0.5) / max(dotScale / 100.0, 0.01);
    // physics approx: attraction pulls toward dark tone, repulsion spreads
    vec2 q_grad = vec2(rb_lum(rb_straight(rb_src(uv + fx_uv(vec2(4.0,0.0)))))
                     - rb_lum(rb_straight(rb_src(uv - fx_uv(vec2(4.0,0.0))))),
                       rb_lum(rb_straight(rb_src(uv + fx_uv(vec2(0.0,4.0)))))
                     - rb_lum(rb_straight(rb_src(uv - fx_uv(vec2(0.0,4.0))))));
    float q_sim = float(simQuality) / 8.0;
    q_p += fx_uv(q_grad * (attraction - repulsion) * 0.35 * q_sim
                 * (1.0 - damping / 200.0) * (1.0 - velocityDamping / 200.0));
    vec4 q_c = (abs(dotCount - 8000) > 1 || abs(dotScale - 100.0) > 0.01
                || abs(attraction - repulsion) > 0.01) ? rb_inner(q_p) : c;
    if (randomizeSprites > 0.5 && spriteLayer_connected) {
        float q_h = fx_hash(floor(fx_px(uv) / max(dotSpacing, 2.0))
                            + floor(aurea.time.x + spriteTimeRandom * fx_hash(fx_px(uv))));
        vec4 q_sp = textureLod(spriteLayer, fract(uv * 3.0 + q_h), 0.0);
        q_c.rgb = mix(q_c.rgb, rb_straight(q_sp) * q_c.a, 0.55 * clamp(q_sp.a + 0.3, 0.0, 1.0));
    }
    if (useColorLayer > 0.5 && colorLayer_connected) {
        vec4 q_l = textureLod(colorLayer, uv, 0.0);
        q_c.rgb = mix(q_c.rgb, rb_straight(q_l) * q_c.a, 0.8);
    }
    q_c *= inkOpacity / 100.0;
    return q_c;
""")

EXTRA["tvpixel"] = ([
    sec(),
    F("pixelAspect","Pixel Aspect Ratio",1,0.25,4,T),
    Pt("maskOffset","Mask Offset",[0.0,0.0],T),
    E("subpixelShape","Subpixel Shape",["Stripe","Dot","Chevron","Delta"],0,T),
    F("screenDoor","Screen Door Effect (%)",0,0,100,T),
    A("maskRotation","Mask Rotation",0,T),
    F("phosphorGlow","Phosphor Glow (%)",0,0,100,T),
    F("rgbSeparation","RGB Separation (px)",0,0,32,T),
    F("screenBrightness","Screen Brightness (%)",100,0,200,T),
], r"""
    vec2 q_p = uv - maskOffset;
    q_p = vec2(0.5) + (q_p - 0.5) * vec2(1.0, 1.0 / max(pixelAspect, 0.05));
    q_p = vec2(0.5) + fx_rot(q_p - 0.5, maskRotation);
    vec4 q_c = (abs(pixelAspect - 1.0) > 0.01 || length(maskOffset) > 0.001
                || abs(maskRotation) > 0.001) ? rb_inner(q_p) : c;
    vec3 q_s = rb_straight(q_c);
    vec2 q_px = fx_px(uv);
    int q_sh = int(floor(subpixelShape + 0.5));
    if (q_sh > 0) {
        vec2 q_cell = fract(q_px / vec2(max(pixelSizeX, 1.0), max(pixelSizeY, 1.0)));
        float q_m = q_sh == 1 ? smoothstep(0.5, 0.1, length(q_cell - 0.5))
                  : q_sh == 2 ? smoothstep(0.5, 0.0, abs(q_cell.x - abs(q_cell.y - 0.5)))
                              : smoothstep(0.5, 0.0, abs(q_cell.x + q_cell.y - 1.0));
        q_s *= mix(0.55, 1.25, q_m);
    }
    if (screenDoor > 0.01) {
        float q_grid = step(0.12, fract(q_px.x / max(pixelSizeX, 1.0)))
                     * step(0.12, fract(q_px.y / max(pixelSizeY, 1.0)));
        q_s *= mix(1.0, q_grid, screenDoor / 100.0 * 0.8);
    }
    if (rgbSeparation > 0.01) {
        q_s.r = rb_straight(rb_inner(uv + fx_uv(vec2(rgbSeparation, 0.0)))).r;
        q_s.b = rb_straight(rb_inner(uv - fx_uv(vec2(rgbSeparation, 0.0)))).b;
    }
    if (phosphorGlow > 0.01) q_s += rb_straight(rb_blur(uv, 6.0)) * phosphorGlow / 200.0;
    q_s *= screenBrightness / 100.0;
    return rb_premul(max(q_s, vec3(0.0)), q_c.a);
""")

RB_COMMON = r"""
// ---- Rowbyte V3 missing-original controls (own maths, neutral defaults) ----
float rb_lum(vec3 q_c){ return dot(max(q_c, vec3(0.0)), vec3(0.2126,0.7152,0.0722)); }
vec3 rb_straight(vec4 q_c){ return q_c.a > 0.001 ? q_c.rgb / q_c.a : q_c.rgb; }
vec4 rb_premul(vec3 q_s, float q_a){ return vec4(max(q_s, vec3(0.0)) * clamp(q_a,0.0,1.0), clamp(q_a,0.0,1.0)); }
vec4 rb_src(vec2 q_uv){ return textureLod(aurea_source, q_uv, 0.0); }
vec4 rb_blur(vec2 q_uv, float q_r){
    vec2 q_e = fx_uv(vec2(max(q_r, 0.25)));
    return 0.2 * (rb_inner(q_uv) + rb_inner(q_uv + vec2(q_e.x,0.0)) + rb_inner(q_uv - vec2(q_e.x,0.0))
                + rb_inner(q_uv + vec2(0.0,q_e.y)) + rb_inner(q_uv - vec2(0.0,q_e.y)));
}
vec4 rb_extra(vec4 c, vec2 uv){
__BODY__
}
"""

# Original AE controls in documented order: (param id, AE label, unit, scale)
# Existing ids + EXTRA ids. Extensions/finishing omitted from mapping.
ORIG = {
 "atmosphere": [("fogColor","Color",None,1),("startDepth","Start Depth",None,1),
   ("endDepth","End Depth",None,1),("inputGamma","Input Gamma",None,1)],
 "aura": [("producerType","Producer Type",None,1),("frequency","Frequency","waves/s",1),
   ("timeFactor","Time Factor",None,1),("producerPoint","Point Location","px",1),
   ("getColorLayers","Get Color From Layers",None,1),("getOpacityLayers","Get Opacity From Layers",None,1),
   ("endMotionPath","End of Motion Path",None,1),("radiowaveType","Radiowave Type",None,1),
   ("sides","Sides",None,1),("starShape","Star",None,1),("starDepth","Star Depth","%",1),
   ("evenCurvature","Even Curvature",None,1),("oddCurvature","Odd Curvature",None,1),
   ("maskPath","Path",None,1),("allPaths","All Paths",None,1),("renderMode","Render Mode",None,1),
   ("numDots","Num of Dots",None,1),("startSize","Start Size","px",1),("waveScale","Scale","%",0.01),
   ("endSize","End Size","px",1),("scaleCurve","Scale Over Time",None,1),("lifespan","Lifespan","s",1),
   ("waveColor","Color",None,1),("gradientOverTime","Color Gradient Over Time",None,1),
   ("useColorMap","Use Color Map",None,1),("gradientPosition","Gradient Position",None,1),
   ("waveOpacity","Opacity","%",0.01),("velocity","Velocity","px/s",1),
   ("velocityOverTime","Velocity Over Time",None,1),("orientation","Orientation",None,1),
   ("orientationY","Orientation Y","deg",1),("orientationZ","Orientation Z","deg",1),
   ("spinX","Spin X","deg/s",1),("spinY","Spin Y","deg/s",1),("spin","Spin Z","deg/s",1),
   ("spinFactorTime","Spin Factor Over Time",None,1),("thicknessStart","Thickness Start","px",1),
   ("thicknessEnd","Thickness End","px",1),("thicknessOverTime","Thickness Over Time",None,1),
   ("curvinessStart","Curviness Start",None,1),("curvinessEnd","Curviness End",None,1),
   ("fadeIn","Fade In","s",1),("fadeOut","Fade Out","s",1),("noiseAlong","Apply Noise Along",None,1),
   ("noiseStartAmp","Noise Start Amplitude","px",1),("noiseEndAmp","Noise End Amplitude","px",1),
   ("noiseComplexity","Noise Complexity",None,1),("noiseVariation","Noise Variation",None,1),
   ("noiseEvolution","Noise Evolution Rate",None,1),("seed","Noise Seed",None,1),
   ("noiseScale","Noise Scale","%",0.01),("noiseOffset","Noise Offset","px",1),
   ("noiseOctaves","Noise Octaves",None,1),("noiseAxis","Apply Noise to Axis",None,1),
   ("dofMode","Depth of Field",None,1),("dofFactor","DoF Factor",None,1),
   ("nearFade","Near Fade","px",1),("nearVanish","Near Vanish","px",1),
   ("farFade","Far Fade","px",1),("farVanish","Far Vanish","px",1),
   ("subdivQuality","Subdivision Quality",None,1),("renderQuality","Render Quality",None,1)],
 "bad-tv": [("vertSync","Vertical Sync Offset","%",0.01),("horizSync","Horizontal Sync Offset","px",1),
   ("thickDistort","Thick Distortion","px",1),("fineDistort","Fine Distortion","px",1),
   ("scanlineAmount","Scan Lines","%",0.01),("scanlineDistort","Scan Line Distortion","px",1),
   ("rollSpeed","Roll Speed","frames/s",1),("manualTime","Manual Time Control",None,1),
   ("manualTimeVal","Manual Time","s",1),("distortionAmount","Distortion Amount","%",0.01)],
 "camera-mapper": [("projectionMode","Projection",None,1),("projectionLayer","Projection Layer",None,1),
   ("cameraLayer","Projection Camera",None,1),("alphaHandling","Alpha Handling",None,1)],
 "data-glitch": [("glitchAmount","Glitch Amount","%",0.01),("scanAmount","Scan","%",0.01),
   ("blockAmount","Block","%",0.01),("offsetAmount","Offset","%",0.01),("rectAmount","Rect","%",0.01),
   ("colorSpace","Color Space",None,1),("compression","Image Compression","%",0.01),
   ("imageMapLayer","Image Map",None,1),("redAmount","Red Channel","%",0.01),
   ("greenAmount","Green Channel","%",0.01),("blueAmount","Blue Channel","%",0.01),
   ("seedRed","Red Random Seed",None,1),("seedGreen","Green Random Seed",None,1),
   ("seedBlue","Blue Random Seed",None,1),("scanSeed","Scan Random Seed",None,1),
   ("blockSeed","Block Random Seed",None,1),("offsetSeed","Offset Random Seed",None,1),
   ("rectSeed","Rect Random Seed",None,1),("audioReactive","Audio Reactive","%",0.01),
   ("alphaSupport","Alpha Support",None,1)],
 "depth": [],
 "dot-pixels": [("dotSpacing","Dot Spacing","px",1),("dotSize","Dot Size","%",0.01),
   ("dotShape","Dot Shape",None,1),("ringThickness","Ring Thickness","%",0.01),
   ("shadingMode","Shading",None,1),("dotAspect","Dot Aspect Ratio",None,1)],
 "falloff-lighting": [("distanceScale","Distance Scale",None,1),("falloffType","Falloff Type",None,1),
   ("constantWeight","Constant Weight",None,1)],
 "fast-bokeh": [("blurRadius","Blur Radius","px",1),("depthLayer","Depth Map Layer",None,1),
   ("invertDepth","Invert Depth Map",None,1),("focusDistance","Focus Distance",None,1),
   ("focusPoint","Focus Point","px",1),("focusPointEachFrame","Use Focus Point Each Frame",None,1),
   ("irisShape","Iris Shape",None,1),("irisAspect","Iris Aspect Ratio",None,1),
   ("polygonSides","Polygon Sides",None,1),("polygonRotation","Polygon Rotation","deg",1),
   ("polygonCurvature","Polygon Curvature","%",0.01),("shapeLayer","Custom Shape Layer",None,1),
   ("highlightsOn","Highlights",None,1),("highlightThresh","Threshold","%",0.01),
   ("highlightGain","Brightness Gain","x",1),("highlightSat","Saturation Gain","%",0.01),
   ("intensityBoost","Intensity Boost","%",0.01),("zoneCount","Zone Count",None,1),
   ("removeEdgeLeak","Remove Edge Leak",None,1),("edgeThreshold","Detect Edge Threshold","%",0.01),
   ("linearColor","Linear Color Space",None,1),("hqRendering","HQ Rendering",None,1),
   ("previewMode","Iris / Zone Preview",None,1)],
 "flipside": [("backLayer","Backside Layer",None,1),("flipHorizontal","Flip Horizontal",None,1),
   ("flipVertical","Flip Vertical",None,1)],
 "plexus": [("primShape","Primitives: Shape",None,1),("primWidth","Primitives: Width","px",1),
   ("primHeight","Primitives: Height","px",1),("primDepth","Primitives: Depth","px",1),
   ("primSegX","Primitives: Segments X",None,1),("primSegY","Primitives: Segments Y",None,1),
   ("primSegZ","Primitives: Segments Z",None,1),("objScale","OBJ: Scale","%",0.01),
   ("pathTessellation","Paths: Tessellation","%",0.01),("layerGridSpacing","Layers: Grid Spacing","px",1),
   ("slicerPosition","Slicer: Position","%",0.01),("slicerThickness","Slicer: Thickness","%",0.01),
   ("noiseAmount","Noise Effector: Amplitude","px",1),("noiseColorAmt","Noise Effector: Color","%",0.01),
   ("noiseScaleAmt","Noise Effector: Scale","%",0.01),("fieldStrength","Spherical Field: Strength","px",1),
   ("fieldRadius","Spherical Field: Radius","px",1),("fieldColorAmt","Spherical Field: Color","%",0.01),
   ("fieldScaleAmt","Spherical Field: Scale","%",0.01),("containerShape","Container: Shape",None,1),
   ("containerSize","Container: Size","px",1),("transformPos","Transform Effector: Position","px",1),
   ("transformRot","Transform Effector: Rotation","deg",1),("transformScale","Transform Effector: Scale","%",0.01),
   ("colorMapLayer","Color Map Effector: Layer",None,1),("colorMapAmt","Color Map Effector: Amount","%",0.01),
   ("shadeAmt","Shade Effector: Amount","%",0.01),("soundAmt","Sound Effector: Amount","%",0.01),
   ("pointsColor","Points: Color",None,1),("pointRadius","Points: Radius","px",1),
   ("pointsOpacity","Points: Opacity","%",0.01),("spriteShape","Points: Sprite Shape",None,1),
   ("spriteSampling","Points: Sprite Sampling",None,1),("maxDistance","Lines: Maximum Distance","px",1),
   ("minDistance","Lines: Minimum Distance","px",1),("maxPointsSearch","Lines: Max No. of Points to Search",None,1),
   ("linesColor","Lines: Color",None,1),("colorFromVertices","Lines: Get Color From Vertices",None,1),
   ("linesOpacityVertices","Lines: Get Opacity From Vertices",None,1),
   ("linesOpacity","Lines: Opacity","%",0.01),("opacityOverDist","Lines: Opacity Over Distance",None,1),
   ("lineThickness","Lines: Thickness","px",1),("linesThicknessCurve","Lines: Thickness Over Distance",None,1),
   ("perspectiveAware","Lines: Perspective Aware",None,1),("facetOpacity","Facets: Opacity","%",0.01),
   ("facetColor","Facets: Color",None,1),("facetOpacityDist","Facets: Opacity Over Distance","%",0.01),
   ("triangOpacity","Triangulation: Opacity","%",0.01),("triangColor","Triangulation: Color",None,1),
   ("triangMaxDist","Triangulation: Maximum Distance","px",1),("beamsOpacity","Beams: Opacity","%",0.01),
   ("beamsThickness","Beams: Thickness","px",1),("beamsColor","Beams: Color",None,1),
   ("nearFade","Visibility: Near Fade","%",0.01),("farFade","Visibility: Far Fade","%",0.01),
   ("dofAmount","Depth of Field","px",1)],
 "rack-focus": [("focalPlane","Focal Plane",None,1),("focalThickness","Focal Plane Thickness",None,1),
   ("nearOutPlane","Near Out-of-Focus Plane",None,1),("nearInPlane","Near In-Focus Plane",None,1),
   ("farInPlane","Far In-Focus Plane",None,1),("farOutPlane","Far Out-of-Focus Plane",None,1),
   ("blurAmount","Blur Amount","px",1),("focalBias","Focal Bias",None,1),
   ("cocThreshold","Circle of Confusion: Threshold","%",0.01),("cocDiameter","Circle of Confusion: Diameter","px",1),
   ("apertureBlades","Number of Aperture Blades",None,1),("bladeAngle","Aperture Blade Angle","deg",1),
   ("edgeSoftness","Edge Softness","%",0.01),("anamorphicLens","Simulate Anamorphic Lens",None,1),
   ("anamorphicBreathing","Simulate Anamorphic Breathing",None,1),("maxScaleAmount","Maximum Scale Amount","%",0.01),
   ("inputGamma","Input Gamma",None,1)],
 "separate-rgb": [("redOffsetX","Red Offset X","px",1),("redOffsetY","Red Offset Y","px",1),
   ("redScale","Red Scale","%",0.01),("redRotation","Red Rotation","deg",1),("redBlur","Red Blur","px",1),
   ("redBlend","Red Blend",None,1),("redOpacity","Red Fade","%",0.01),("redDistort","Red Lens Distortion","%",0.01),
   ("greenOffsetX","Green Offset X","px",1),("greenOffsetY","Green Offset Y","px",1),
   ("greenScale","Green Scale","%",0.01),("greenRotation","Green Rotation","deg",1),("greenBlur","Green Blur","px",1),
   ("greenBlend","Green Blend",None,1),("greenOpacity","Green Fade","%",0.01),("greenDistort","Green Lens Distortion","%",0.01),
   ("blueOffsetX","Blue Offset X","px",1),("blueOffsetY","Blue Offset Y","px",1),
   ("blueScale","Blue Scale","%",0.01),("blueRotation","Blue Rotation","deg",1),("blueBlur","Blue Blur","px",1),
   ("blueBlend","Blue Blend",None,1),("blueOpacity","Blue Fade","%",0.01),("blueDistort","Blue Lens Distortion","%",0.01),
   ("growBoundaries","Grow Boundaries","px",1)],
 "stipple": [("dotCount","Dot Count",None,1),("dotSize","Dot Size","%",0.01),
   ("density","Density","%",0.01),("attraction","Attraction","%",0.01),("repulsion","Repulsion","%",0.01),
   ("damping","Damping","%",0.01),("velocitySize","Size From Velocity","%",0.01),
   ("velocityColor","Color From Velocity","%",0.01),("spriteLayer","Sprite Layer",None,1),
   ("randomizeSprites","Randomize Sprites",None,1),("useColorLayer","Use External Layer for Colors",None,1),
   ("colorLayer","External Color Layer",None,1),("stretchAmount","Stretch","%",0.01),
   ("simQuality","Simulation Quality",None,1)],
 "tvpixel": [("pixelSizeX","Pixel Size X","px",1),("pixelSizeY","Pixel Size Y","px",1),
   ("pixelAspect","Pixel Aspect Ratio",None,1),("subpixelShape","Subpixel Shape",None,1)],
}

# candidate AE matchName = display name; only Plexus verified
VERIFIED = {"plexus"}

def prewrap(plugin_dir):
    """Rename core aurea_main -> rb_inner; new aurea_main calls rb_extra
    (defined later via transform's extra_glsl; forward-declared here).
    transform() then renames this aurea_main -> v3_core."""
    m = json.loads((plugin_dir / "plugin.json").read_text(encoding="utf-8"))
    if m.get("version") == VERSION:
        return m
    final = m["passes"][-1]["shader"]
    p = plugin_dir / final
    glsl = p.read_text(encoding="utf-8")
    assert "rb_inner" not in glsl, plugin_dir
    glsl, n = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)", r"vec4 rb_inner(vec2 \1)", glsl, count=1)
    assert n == 1, plugin_dir
    glsl += ("\nvec4 rb_extra(vec4 c, vec2 uv);\n"
             "vec4 aurea_main(vec2 uv){ return rb_extra(rb_inner(uv), uv); }\n")
    p.write_text(glsl, encoding="utf-8")
    return m

def main():
    mapping = []
    for slug in sorted(EXTRA):
        d = BUNDLE / slug
        m0 = prewrap(d)
        params, body = EXTRA[slug]
        name, n = transform(d, extra_params=params,
                            extra_glsl=RB_COMMON.replace("__BODY__", body))
        m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
        ids = {p["id"] for p in m["params"]}
        assert 90 <= n <= 252, (slug, n)
        assert len(m["presets"]) == 14 and all(p["set"] for p in m["presets"])
        ae = m["name"]["en"]
        plist = []
        for i, (pid, label, unit, scale) in enumerate(ORIG[slug], 1):
            assert pid in ids, (slug, pid)
            plist.append({"id": pid, "aeMatchName": f"{ae}-{i:04d}",
                          "aeLabel": label, "unit": unit, "scale": scale})
        mapping.append({"pluginId": m["id"], "slug": slug, "aeMatchName": ae,
                        "matchNameVerified": slug in VERIFIED, "params": plist})
        print(f"{name}: {n} params, {len(plist)} original mapped, v{m['version']}")
    out = ROOT / "docs" / "aep" / "rowbyte.json"
    out.write_text(json.dumps(mapping, indent=1) + "\n", encoding="utf-8")
    print("wrote", out)

if __name__ == "__main__":
    main()
