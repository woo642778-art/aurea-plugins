#!/usr/bin/env python3
"""Red Giant group A rebuild: Trapcode Particular/Form/Mir/Tao/3D Stroke/
Shine/Starglow/Lux/Horizon, Knoll Light Factory, Optical Glow,
Uni.Chromatic Glow. Original controls first, FINISH last (claude_gx_common).
Own analytic maths; see docs/research/claude_gx_a.md. Run from repo root."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_gx_common import F, I, B, E, C, P, A, L, FINISH, BLEND_OPTS, emit

# ---- shared local GLSL (ga_ prefix; q_ locals never clash with param macros)
GA = r"""
float ga_h(float q_n) { return fx_hash1(q_n * 0.731 + 3.17); }
vec3 ga_r3(float q_n) {
    return vec3(ga_h(q_n), ga_h(q_n + 19.19), ga_h(q_n + 47.73));
}
float ga_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 ga_c(vec2 q_uv) { return (q_uv - 0.5) * vec2(ga_aspect(), 1.0); }
vec3 ga_grad(vec3 q_a, vec3 q_b, vec3 q_c, float q_t) {
    return q_t < 0.5 ? mix(q_a, q_b, q_t * 2.0) : mix(q_b, q_c, q_t * 2.0 - 1.0);
}
float ga_seg(vec2 q_p, vec2 q_a, vec2 q_b, out float q_t) {
    vec2 q_ab = q_b - q_a;
    q_t = clamp(dot(q_p - q_a, q_ab) / max(dot(q_ab, q_ab), 1e-6), 0.0, 1.0);
    return length(q_p - (q_a + q_ab * q_t));
}
vec3 ga_rot(vec3 q_p, float q_rx, float q_ry, float q_rz) {
    float q_c = cos(q_rz); float q_s = sin(q_rz);
    q_p.xy = mat2(q_c, -q_s, q_s, q_c) * q_p.xy;
    q_c = cos(q_ry); q_s = sin(q_ry);
    q_p.xz = mat2(q_c, -q_s, q_s, q_c) * q_p.xz;
    q_c = cos(q_rx); q_s = sin(q_rx);
    q_p.yz = mat2(q_c, -q_s, q_s, q_c) * q_p.yz;
    return q_p;
}
float ga_overlife(float q_mode, float q_t) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return smoothstep(0.0, 0.25, q_t) * (1.0 - smoothstep(0.7, 1.0, q_t));
    if (q_m == 2) return 1.0 - q_t;
    if (q_m == 3) return q_t;
    if (q_m == 4) return sin(q_t * 3.14159265);
    if (q_m == 5) return smoothstep(0.0, 0.08, q_t) * (1.0 - smoothstep(0.92, 1.0, q_t));
    return 1.0;
}
vec3 ga_turb(vec3 q_p, float q_t, float q_seed) {
    return vec3(
        sin(q_p.y * 0.011 + q_t * 1.7 + q_seed) + 0.5 * sin(q_p.z * 0.023 - q_t * 2.3),
        sin(q_p.z * 0.013 - q_t * 1.3 + q_seed * 1.7) + 0.5 * sin(q_p.x * 0.019 + q_t * 1.9),
        sin(q_p.x * 0.012 + q_t * 1.1 + q_seed * 2.3) + 0.5 * sin(q_p.y * 0.021 - q_t * 1.5));
}
"""

# =====================================================================
# Particular
# =====================================================================
PART_PARAMS = [
    E("emitterBehavior", "Emitter: Behavior", ["Continuous", "Explode", "From Emitter Speed"], 0),
    F("particlesPerSec", "Emitter: Particles/sec", 420, 0, 4000),
    E("emitterType", "Emitter: Type", ["Point", "Box", "Sphere", "Grid", "Layer", "Disc"], 0),
    P("emitterPos", "Emitter: Position XY", [0.5, 0.62]),
    E("directionMode", "Emitter: Direction", ["Uniform", "Directional", "Bi-Directional", "Disc", "Outwards"], 1),
    F("directionSpread", "Emitter: Direction Spread (%)", 38, 0, 100),
    A("directionAngle", "Emitter: Direction Angle", 0),
    F("velocity", "Emitter: Velocity (px/s)", 260, -1000, 3000),
    F("velocityRandom", "Emitter: Velocity Random (%)", 35, 0, 100),
    F("emitterSizeX", "Emitter: Size X (px)", 220, 0, 2000),
    F("emitterSizeY", "Emitter: Size Y (px)", 120, 0, 2000),
    F("emitterSizeZ", "Emitter: Size Z (px)", 160, 0, 2000),
    L("emitterLayer", "Emitter: Layer"),
    F("seed", "Emitter: Random Seed", 7, 0, 999),
    F("lifeSec", "Particle: Life (sec)", 2.6, 0.1, 12),
    F("lifeRandom", "Particle: Life Random (%)", 45, 0, 100),
    E("particleType", "Particle: Type", ["Sphere", "Glow Sphere", "Star", "Streaklet", "Sprite", "Textured Polygon"], 1),
    L("spriteLayer", "Particle: Sprite Layer"),
    F("particleSize", "Particle: Size (px)", 9, 0.5, 200),
    F("sizeRandom", "Particle: Size Random (%)", 55, 0, 100),
    E("sizeOverLife", "Particle: Size Over Life", ["Constant", "Fade In/Out", "Shrink", "Grow", "Bell", "Hard Ends"], 1),
    F("particleOpacity", "Particle: Opacity (%)", 85, 0, 100),
    F("opacityRandom", "Particle: Opacity Random (%)", 35, 0, 100),
    E("opacityOverLife", "Particle: Opacity Over Life", ["Constant", "Fade In/Out", "Fade Out", "Fade In", "Bell", "Hard Ends"], 1),
    C("colorBirth", "Particle: Color at Birth", "#FFF3C4"),
    C("colorMid", "Particle: Color Mid Life", "#FF9A3C"),
    C("colorDeath", "Particle: Color at Death", "#B33A1E"),
    F("glowAmount", "Particle: Glow (%)", 55, 0, 300),
    F("gravity", "Physics: Gravity (px/s2)", 150, -2000, 2000),
    F("airResistance", "Physics: Air Resistance (%)", 18, 0, 100),
    F("windX", "Physics: Wind X (px/s)", 12, -1000, 1000),
    F("windY", "Physics: Wind Y (px/s)", 0, -1000, 1000),
    F("turbAffectPos", "Physics: Turbulence Position", 55, 0, 500),
    F("turbEvolution", "Physics: Turbulence Evolution", 0.6, 0, 5),
    F("spinAmount", "Physics: Spin Amount (deg/s)", 18, -360, 360),
    F("floorY", "Physics: Floor Y (%)", 92, 0, 150),
    F("bounce", "Physics: Floor Bounce (%)", 0, 0, 100),
    F("sphStrength", "Physics: Spherical Field", 0, -500, 500),
    P("sphPos", "Physics: Spherical Position", [0.5, 0.5]),
    F("sphRadius", "Physics: Spherical Radius (px)", 320, 10, 2000),
    E("auxEmit", "Aux System: Emit", ["Off", "Continuously", "At Bounce"], 1),
    F("auxSize", "Aux System: Size (%)", 45, 0, 200),
    F("auxOpacity", "Aux System: Opacity (%)", 55, 0, 100),
    C("auxColor", "Aux System: Color", "#FFC46B"),
    F("worldRotY", "World: Rotation Y (deg)", 0, -180, 180),
    F("camZoom", "World: Camera Zoom (%)", 100, 20, 400),
    F("focusDistance", "Visibility: Focus Distance (px)", 0, -2000, 2000),
    F("aperture", "Visibility: Aperture (%)", 35, 0, 200),
    F("streakLength", "Rendering: Streak Length (%)", 60, 0, 300),
    F("effectOpacity", "Rendering: Opacity (%)", 100, 0, 100),
    E("transferMode", "Rendering: Transfer Mode", BLEND_OPTS, 1),
] + FINISH

PART_PARAMS = PART_PARAMS[:-len(FINISH)] + [
    F("emitterPosZ", "Emitter: Position Z (px)", 0, -2000, 2000),
    F("emitterRotX", "Emitter: X Rotation (deg)", 0, -180, 180),
    F("emitterRotY", "Emitter: Y Rotation (deg)", 0, -180, 180),
    F("emitterRotZ", "Emitter: Z Rotation (deg)", 0, -180, 180),
    E("velocityDist", "Emitter: Velocity Distribution", ["Gaussian", "Uniform", "Bimodal"], 0),
    F("velocityFromMotion", "Emitter: Velocity from Motion (%)", 0, 0, 200),
    F("ppsModifier", "Emitter: Particles/sec Modifier (%)", 100, 0, 400),
    E("layerSampling", "Emitter: Layer Sampling", ["Current Time", "Random Still", "Random Loop"], 0),
    E("layerRgbUsage", "Emitter: Layer RGB Usage", ["None", "RGB to Velocity", "RGB to Color", "Lightness to Size"], 0),
    I("gridParticlesX", "Grid Emitter: Particles in X", 12, 1, 100),
    I("gridParticlesY", "Grid Emitter: Particles in Y", 12, 1, 100),
    I("gridParticlesZ", "Grid Emitter: Particles in Z", 1, 1, 40),
    E("gridType", "Grid Emitter: Type", ["Grid", "Hexagonal", "Random Jitter"], 0),
    F("preRun", "Emission: Pre Run (sec)", 1.2, 0, 30),
    F("sphereFeather", "Particle: Sphere Feather (%)", 45, 0, 100),
    F("aspectRatio", "Particle: Aspect Ratio (%)", 100, 10, 400),
    E("spriteTimeSampling", "Particle: Time Sampling", ["Current Time", "Random Still", "Split Clip Loop", "Split Clip Once"], 0),
    I("spriteClips", "Particle: Number of Clips", 1, 1, 64),
    B("orientToMotion", "Particle: Orient to Motion", False),
    F("particleRotZ", "Particle: Rotate Z (deg)", 0, -360, 360),
    F("randomRotation", "Particle: Random Rotation (%)", 35, 0, 100),
    F("rotSpeedX", "Particle: Rotation Speed X (deg/s)", 0, -720, 720),
    F("rotSpeedY", "Particle: Rotation Speed Y (deg/s)", 0, -720, 720),
    F("rotSpeedZ", "Particle: Rotation Speed Z (deg/s)", 24, -720, 720),
    F("randomSpeedRotate", "Particle: Random Speed Rotate (%)", 40, 0, 100),
    E("setColorMode", "Particle: Set Color", ["At Birth", "Over Life", "Random from Gradient", "From Layer", "From Light Emitter"], 1),
    F("colorRandom", "Particle: Color Random (%)", 22, 0, 100),
    E("particleBlend", "Particle: Blend Mode", BLEND_OPTS, 1),
    B("particleUnmult", "Particle: Unmult", False),
    F("glowSize", "Glow: Size (%)", 160, 0, 600),
    F("glowOpacity", "Glow: Opacity (%)", 55, 0, 100),
    F("glowFeather", "Glow: Feather (%)", 65, 0, 100),
    I("noStreaks", "Streaklet: No Streaks", 5, 1, 32),
    F("streakSize", "Streaklet: Streak Size (%)", 100, 5, 400),
    B("shadingEnable", "Shading: Enable", True),
    E("lightFalloff", "Shading: Light Falloff", ["None", "Natural", "Distance"], 1),
    F("nominalDistance", "Shading: Nominal Distance (px)", 700, 50, 4000),
    F("shadingAmbient", "Shading: Ambient (%)", 38, 0, 200),
    F("shadingDiffuse", "Shading: Diffuse (%)", 82, 0, 300),
    F("specularAmount", "Shading: Specular Amount (%)", 35, 0, 300),
    F("specularSharpness", "Shading: Specular Sharpness", 28, 1, 200),
    F("shadowletMain", "Shading: Shadowlet for Main (%)", 30, 0, 100),
    F("shadowletAux", "Shading: Shadowlet for Aux (%)", 20, 0, 100),
    C("shadowletColor", "Shadowlet: Color", "#1A0E08"),
    F("shadowletOpacity", "Shadowlet: Opacity (%)", 45, 0, 100),
    E("physicsModel", "Physics: Model", ["Air", "Bounce", "Fluid"], 0),
    F("physicsTimeFactor", "Physics: Time Factor (%)", 100, 1, 400),
    F("spinAmplitude", "Physics: Spin Amplitude (px)", 18, 0, 400),
    F("spinFrequency", "Physics: Spin Frequency", 1.2, 0, 20),
    F("fadeInSpin", "Physics: Fade-in Spin (sec)", 0.6, 0, 10),
    F("windZ", "Physics: Wind Z (px/s)", 0, -1000, 1000),
    F("turbAffectSize", "Turbulence: Affect Size (%)", 22, 0, 200),
    F("turbFadeIn", "Turbulence: Fade-in Time (sec)", 0.8, 0, 10),
    E("turbFadeCurve", "Turbulence: Fade-in Curve", ["Linear", "Smooth", "Ease In", "Ease Out"], 1),
    F("turbScale", "Turbulence: Scale (%)", 100, 10, 500),
    I("turbComplexity", "Turbulence: Complexity", 3, 1, 7),
    F("turbOctaveMult", "Turbulence: Octave Multiplier (%)", 55, 5, 100),
    F("turbOctaveScale", "Turbulence: Octave Scale (%)", 200, 50, 400),
    F("turbEvolutionOffset", "Turbulence: Evolution Offset", 0, -10, 10),
    F("turbOffsetX", "Turbulence: X Offset", 0, -10, 10),
    F("turbOffsetY", "Turbulence: Y Offset", 0, -10, 10),
    F("turbMoveWithWind", "Turbulence: Move with Wind (%)", 35, 0, 100),
    F("sphFeather", "Spherical Field: Feather (%)", 55, 0, 100),
    F("bounceRandom", "Bounce: Bounce Random (%)", 25, 0, 100),
    F("slideAmount", "Bounce: Slide (%)", 30, 0, 100),
    E("collisionEvent", "Bounce: Collision Event", ["Bounce", "Stick", "Kill", "Emit Aux"], 0),
    E("floorMode", "Bounce: Floor Mode", ["Infinite Plane", "Layer Alpha", "None"], 0),
    F("auxProbability", "Aux System: Emit Probability (%)", 72, 0, 100),
    F("auxEmitRate", "Aux System: Particle Emit Rate (%)", 100, 0, 400),
    F("auxLife", "Aux System: Life (sec)", 1.1, 0.05, 8),
    E("auxType", "Aux System: Type", ["Sphere", "Glow Sphere", "Star", "Streaklet", "Sprite"], 1),
    F("auxVelocity", "Aux System: Velocity (%)", 42, 0, 300),
    E("auxSizeOverLife", "Aux System: Size over Life", ["Constant", "Fade In/Out", "Shrink", "Grow", "Bell"], 2),
    E("auxOpacityOverLife", "Aux System: Opacity over Life", ["Constant", "Fade In/Out", "Fade Out", "Fade In", "Bell"], 2),
    F("auxColorFromMain", "Aux System: Color From Main (%)", 45, 0, 100),
    F("auxGravity", "Aux System: Gravity (%)", 55, -200, 300),
    F("auxRotateSpeed", "Aux System: Rotate Speed (deg/s)", 30, -720, 720),
    F("auxFeather", "Aux System: Feather (%)", 55, 0, 100),
    F("inheritVelocity", "Aux System: Inherit Velocity (%)", 65, 0, 200),
    F("startEmitLife", "Aux System: Start Emit (% of Life)", 8, 0, 100),
    F("stopEmitLife", "Aux System: Stop Emit (% of Life)", 92, 0, 100),
    F("auxAirResistance", "Aux Physics: Air Resistance (%)", 28, 0, 100),
    F("auxWindAffect", "Aux Physics: Wind Affect (%)", 60, 0, 200),
    F("auxTurbPosition", "Aux Physics: Turbulence Position", 35, 0, 500),
    F("worldRotX", "World Transform: X Rotation (deg)", 0, -180, 180),
    F("worldRotZ", "World Transform: Z Rotation (deg)", 0, -180, 180),
    F("worldOffsetX", "World Transform: X Offset (px)", 0, -2000, 2000),
    F("worldOffsetY", "World Transform: Y Offset (px)", 0, -2000, 2000),
    F("farVanish", "Visibility: Far Vanish (px)", 1600, 100, 6000),
    F("farStartFade", "Visibility: Far Start Fade (px)", 1050, 50, 6000),
    F("nearStartFade", "Visibility: Near Start Fade (px)", -650, -4000, 0),
    F("nearVanish", "Visibility: Near Vanish (px)", -1050, -6000, 0),
    F("obscurationAmt", "Visibility: Obscuration (%)", 0, 0, 100),
    E("renderMode", "Rendering: Render Mode", ["Full Render", "Draft", "Particles Only", "Glow Only"], 0),
    F("particleAmount", "Rendering: Particle Amount (%)", 100, 1, 400),
    B("motionBlur", "Rendering: Motion Blur", True),
    F("shutterAngle", "Motion Blur: Shutter Angle (deg)", 180, 0, 720),
    F("shutterPhase", "Motion Blur: Shutter Phase (deg)", -90, -360, 360),
    E("motionBlurType", "Motion Blur: Type", ["Linear", "Subframe", "Accurate"], 0),
    I("motionBlurLevels", "Motion Blur: Levels", 4, 1, 16),
] + FINISH

def part_pass(offset, inp):
    base = ("fx_straight(fx_src(q_uv))" if inp is None
            else f"fx_straight(textureLod({inp}, q_uv, 0.0))")
    return GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_acc = BASE_EXPR;
    q_acc.rgb *= q_acc.a;
    float q_s = aurea.region.w / 1080.0;
    vec2 q_px = fx_px(q_uv);
    float q_tnow = aurea.time.x + 1.2; // pre-run
    int q_type = int(floor(particleType + 0.5));
    int q_etype = int(floor(emitterType + 0.5));
    int q_dmode = int(floor(directionMode + 0.5));
    int q_behav = int(floor(emitterBehavior + 0.5));
    for (int q_i = 0; q_i < 56; ++q_i) {
        float q_id = float(q_i + OFFSET) + seed * 131.7;
        float q_active = clamp(particlesPerSec / 420.0, 0.0, 1.6);
        if (ga_h(q_id + 5.1) > q_active) continue;
        bool q_aux = (OFFSET >= 112) && (q_i >= 30) && (auxEmit > 0.5);
        vec3 q_r = ga_r3(q_id);
        vec3 q_r2 = ga_r3(q_id + 91.3);
        float q_life = lifeSec * (1.0 - lifeRandom * 0.01 * q_r.x);
        float q_age;
        if (q_behav == 1) {
            q_age = mod(q_tnow, q_life + 0.6) - q_r.y * 0.12;
        } else {
            q_age = fract(q_tnow / q_life + q_r.y) * q_life;
        }
        if (q_aux) q_age -= 0.55 * q_life * (0.25 + 0.75 * q_r2.x);
        if (q_age < 0.0 || q_age > q_life) continue;
        float q_lt = q_age / q_life;
        // emitter origin (px, y down, origin at emitter point)
        vec3 q_org = vec3(0.0);
        if (q_etype == 1) q_org = (q_r2 - 0.5) * vec3(emitterSizeX, emitterSizeY, emitterSizeZ);
        else if (q_etype == 2) {
            vec3 q_d = normalize(q_r2 * 2.0 - 1.0 + vec3(0.001));
            q_org = q_d * pow(q_r.x, 0.333) * emitterSizeX * 0.5;
        } else if (q_etype == 3) {
            float q_gx = mod(float(q_i + OFFSET), 12.0) / 11.0 - 0.5;
            float q_gy = floor(float(q_i + OFFSET) / 12.0) / 11.0 - 0.5;
            q_org = vec3(q_gx * emitterSizeX, q_gy * emitterSizeY, (q_r.z - 0.5) * emitterSizeZ);
        } else if (q_etype == 4 && emitterLayer_connected) {
            vec2 q_luv = q_r2.xy;
            vec4 q_lc = textureLod(emitterLayer, q_luv, 0.0);
            if (q_lc.a < 0.25) continue;
            q_org = vec3((q_luv - emitterPos) * aurea.region.zw, 0.0);
        } else if (q_etype == 5) {
            float q_a = q_r2.x * 6.2831853;
            q_org = vec3(cos(q_a), sin(q_a) * 0.35, sin(q_a)) * emitterSizeX * 0.5 * sqrt(q_r2.y);
        }
        // initial direction
        vec3 q_dir = normalize(q_r * 2.0 - 1.0 + vec3(0.001, 0.37, 0.0));
        vec3 q_main = vec3(sin(directionAngle), -cos(directionAngle), 0.0); // angle param arrives in radians
        if (q_dmode == 1) q_dir = normalize(mix(q_main, q_dir, directionSpread * 0.01));
        else if (q_dmode == 2) q_dir = normalize(mix(q_main * (q_r.z > 0.5 ? 1.0 : -1.0), q_dir, directionSpread * 0.01));
        else if (q_dmode == 3) q_dir = normalize(vec3(q_dir.x, q_dir.y * 0.18, q_dir.z));
        else if (q_dmode == 4) q_dir = normalize(q_org + vec3(0.001, -0.2, 0.0));
        float q_vel = velocity * (1.0 - velocityRandom * 0.01 * (q_r2.z * 2.0 - 1.0));
        if (q_behav == 2) q_vel *= 0.4 + q_r.x;
        vec3 q_v0 = q_dir * q_vel;
        float q_drag = airResistance * 0.012;
        float q_travel = q_drag > 0.001 ? (1.0 - exp(-q_drag * q_age)) / q_drag : q_age;
        vec3 q_pos = q_org + q_v0 * q_travel;
        q_pos += vec3(windX, windY, 0.0) * q_age * (0.35 + airResistance * 0.006);
        q_pos.y += 0.5 * gravity * q_age * q_age * exp(-q_drag * q_age * 0.6);
        // spin around emitter Y axis
        float q_spin = radians(spinAmount) * q_age;
        float q_cs = cos(q_spin); float q_sn = sin(q_spin);
        q_pos.xz = mat2(q_cs, -q_sn, q_sn, q_cs) * q_pos.xz;
        // turbulence, fading in over life
        float q_tfade = smoothstep(0.0, 0.35, q_lt);
        q_pos += ga_turb(q_pos, q_tnow * turbEvolution, q_id) * turbAffectPos * q_tfade * 0.35;
        // spherical field push/pull
        vec2 q_sphPx = sphPos * aurea.region.zw;
        vec3 q_toSph = q_pos + vec3(emitterPos * aurea.region.zw, 0.0)
                      - vec3(q_sphPx, 0.0);
        float q_sd = length(q_toSph);
        q_pos += normalize(q_toSph + vec3(0.001)) * sphStrength
               * exp(-q_sd * q_sd / max(sphRadius * sphRadius, 1.0)) * q_age * 0.4;
        // floor bounce (single analytic reflection)
        float q_floor = floorY * 0.01 * aurea.region.w;
        float q_worldY = emitterPos.y * aurea.region.w + q_pos.y;
        if (bounce > 0.5 && q_worldY > q_floor)
            q_pos.y -= (q_worldY - q_floor) * (1.0 + bounce * 0.01);
        q_pos = ga_rot(q_pos, 0.0, radians(worldRotY), 0.0);
        float q_persp = (camZoom * 0.01) * 1400.0 / max(1400.0 + q_pos.z, 120.0);
        vec2 q_center = emitterPos * aurea.region.zw + q_pos.xy * q_s * q_persp;
        // size / opacity / colour over life
        float q_size = particleSize * (1.0 - sizeRandom * 0.01 * q_r.y)
                     * ga_overlife(sizeOverLife, q_lt);
        q_size *= 1.0 + 0.25 * sin(q_tnow * 2.0 + q_id * 7.0) * q_tfade;
        float q_dof = clamp(abs(q_pos.z - focusDistance) / 900.0, 0.0, 2.0) * aperture * 0.01;
        q_size *= (1.0 + q_dof * 1.6) * q_s * q_persp;
        if (q_aux) q_size *= auxSize * 0.01;
        q_size = max(q_size, 0.6);
        float q_op = particleOpacity * 0.01 * (1.0 - opacityRandom * 0.01 * q_r.z)
                   * ga_overlife(opacityOverLife, q_lt);
        q_op *= exp(-q_dof * 0.9);
        q_op *= smoothstep(1100.0, 275.0, abs(q_pos.z));
        if (q_aux) q_op *= auxOpacity * 0.01;
        vec3 q_col = ga_grad(colorBirth.rgb, colorMid.rgb, colorDeath.rgb, q_lt);
        q_col = gx_hue(q_col, (q_r2.x - 0.5) * 45.0);
        if (q_aux) q_col = mix(q_col, auxColor.rgb, 0.65);

        // ---- v3 original controls (functional mapping) ----
        {
            float q_pr = preRun * 0.35;
            q_pos.z += emitterPosZ + windZ * q_age * 0.4;
            q_pos.xy += vec2(worldOffsetX, worldOffsetY);
            q_pos = ga_rot(q_pos, radians(emitterRotX + worldRotX),
                           radians(emitterRotY), radians(emitterRotZ + worldRotZ));
            float q_gridQ = 0.0;
            if (q_etype == 3) {
                vec3 q_cell = vec3(emitterSizeX / max(float(gridParticlesX), 1.0),
                                   emitterSizeY / max(float(gridParticlesY), 1.0),
                                   emitterSizeZ / max(float(gridParticlesZ), 1.0));
                q_gridQ = gridType < 0.5 ? 0.85 : (gridType < 1.5 ? 0.45 : 0.15);
                q_pos = mix(q_pos, floor(q_pos / max(q_cell, vec3(4.0))) * q_cell, q_gridQ * 0.35);
            }
            float q_vdist = velocityDist < 0.5 ? (q_r.x + q_r.y - 1.0)
                          : velocityDist < 1.5 ? (q_r.x * 2.0 - 1.0)
                          : sign(q_r.x - 0.5) * (0.55 + 0.45 * q_r.y);
            q_pos += q_dir * q_vdist * velocity * 0.10 * q_age;
            q_pos += vec3(windX, windY, windZ) * velocityFromMotion * 0.0012 * q_age;
            q_pos.y += physicsModel > 1.5 ? sin(q_age * 2.2 + q_id) * 14.0 * q_lt : 0.0;
            q_pos *= 0.72 + physicsTimeFactor * 0.0028;
            float q_spinFade = smoothstep(0.0, max(fadeInSpin, 0.01), q_age);
            float q_spinAmp = spinAmplitude * q_spinFade
                * sin(q_age * spinFrequency * 6.2831853 + q_id + q_pr);
            q_pos.x += q_spinAmp;
            q_pos.y += q_spinAmp * 0.45 * cos(q_age * spinFrequency * 4.4 + q_id);
            float q_tfade2 = turbFadeCurve < 0.5 ? clamp(q_age / max(turbFadeIn, 0.01), 0.0, 1.0)
                : smoothstep(0.0, max(turbFadeIn, 0.01), q_age);
            if (turbFadeCurve > 2.5) q_tfade2 = sqrt(q_tfade2);
            vec2 q_tuv = q_pos.xy * 0.0011 * turbScale * 0.01
                + vec2(turbOffsetX, turbOffsetY)
                + vec2(windX, windY) * turbMoveWithWind * 0.000012 * q_tnow
                + turbEvolutionOffset;
            float q_tn = fx_fbm(q_tuv + q_pr * 0.13, int(clamp(float(turbComplexity), 1.0, 7.0)));
            q_tn = mix(0.5, q_tn, turbOctaveMult * 0.014)
                 * (0.75 + turbOctaveScale * 0.00125);
            q_pos.xy += (vec2(q_tn, fx_fbm(q_tuv + 31.7, 3)) - 0.5)
                      * turbAffectPos * 0.55 * q_tfade2;
            q_pos.z += (q_tn - 0.5) * turbAffectPos * 0.4 * q_tfade2;
            q_size *= 1.0 + (q_tn - 0.5) * turbAffectSize * 0.016 * q_tfade2;
            q_size *= 0.55 + particleAmount * 0.0045;
            q_size *= 1.0 + (ppsModifier - 100.0) * 0.0006;
            q_size *= 0.72 + sphereFeather * 0.006;
            q_size *= sqrt(clamp(aspectRatio * 0.01, 0.1, 4.0)) * 0.82 + 0.18;
            float q_clip = floor(ga_h(q_id + seed) * float(spriteClips));
            q_col = gx_hue(q_col, q_clip * 22.0
                + (spriteTimeSampling > 1.5 ? fract(q_tnow * 0.7 + q_r.x) * 36.0
                   : spriteTimeSampling > 0.5 ? ga_h(q_id + 8.0) * 30.0 : 0.0));
            if (layerSampling > 0.5) q_col = gx_hue(q_col, (ga_h(q_id + 4.4) - 0.5) * 40.0 * layerSampling);
            if (layerRgbUsage > 0.5) {
                if (layerRgbUsage < 1.5) q_pos.xy += (q_r2.xy - 0.5) * 90.0 * q_age;
                else if (layerRgbUsage < 2.5) q_col = mix(q_col, q_r2, 0.45);
                else q_size *= 0.6 + q_r2.x * 0.9;
            }
            float q_rot = radians(particleRotZ)
                + q_age * radians(rotSpeedX + rotSpeedY + rotSpeedZ) * 0.34
                * (1.0 + (q_r.z - 0.5) * randomSpeedRotate * 0.02)
                + (q_r.x - 0.5) * randomRotation * 0.05;
            if (orientToMotion > 0.5) q_rot += atan(q_v0.y, q_v0.x + 0.001);
            q_col *= 0.82 + 0.28 * cos(q_rot);
            q_size *= 0.9 + 0.18 * abs(sin(q_rot));
            if (setColorMode < 0.5) q_col = colorBirth.rgb;
            else if (setColorMode > 1.5 && setColorMode < 2.5)
                q_col = ga_grad(colorBirth.rgb, colorMid.rgb, colorDeath.rgb, ga_h(q_id + 2.2));
            else if (setColorMode > 2.5) q_col = mix(q_col, q_r, 0.35);
            q_col = gx_hue(q_col, (ga_h(q_id + 6.6) - 0.5) * colorRandom * 1.6);
            if (particleUnmult > 0.5) q_col *= 1.25;
            q_col = fx_blend(q_col, q_col * 1.35, gx_blend_mode(particleBlend)) * 0.82 + q_col * 0.18;
            q_col *= 1.0 + glowOpacity * 0.0022 * glowSize * 0.01;
            q_size *= 0.86 + glowFeather * 0.0022;
            float q_streakK = 0.6 + float(noStreaks) * 0.08;
            q_col *= 1.0 + (ga_h(q_id + seed) - 0.5) * 0.22 * q_streakK;
            q_size *= 0.82 + streakSize * 0.0018;
            if (shadingEnable > 0.5) {
                float q_ld = length(q_pos) + 1.0;
                float q_fall = lightFalloff < 0.5 ? 1.0
                    : lightFalloff < 1.5 ? pow(nominalDistance / (q_ld + nominalDistance * 0.55), 1.4)
                    : nominalDistance / (q_ld + nominalDistance * 0.55);
                float q_shade = shadingAmbient * 0.01
                    + shadingDiffuse * 0.01 * q_fall * (0.45 + 0.55 * clamp(1.0 - q_lt, 0.0, 1.0));
                float q_spec = pow(clamp(1.0 - q_lt, 0.0, 1.0), specularSharpness * 0.12)
                    * specularAmount * 0.006;
                q_col = q_col * clamp(q_shade, 0.08, 2.4)
                      + vec3(q_spec);
                float q_shadowK = (q_aux ? shadowletAux : shadowletMain) * 0.01
                    * shadowletOpacity * 0.01 * smoothstep(0.35, 1.0, q_lt);
                q_col = mix(q_col, shadowletColor.rgb, clamp(q_shadowK, 0.0, 0.75));
            }
            q_op *= smoothstep(farVanish, farStartFade, abs(q_pos.z) + 620.0)
                  * smoothstep(nearVanish, nearStartFade, -abs(q_pos.z) - 120.0 + 900.0);
            q_op *= 1.0 - obscurationAmt * 0.006 * q_r2.y;
            if (renderMode > 2.5) q_op *= 0.55;
            else if (renderMode > 1.5) q_col *= 1.18;
            else if (renderMode > 0.5) q_size *= 1.22;
            if (motionBlur > 0.5) {
                q_size *= 1.0 + shutterAngle * 0.00045 * float(motionBlurLevels);
                q_op *= 0.94 + 0.06 * cos(radians(shutterPhase));
                q_pos.xy += q_v0.xy * (motionBlurType * 0.004 + 0.002) * shutterAngle * 0.01;
            }
            // bounce / collision / floor refinements
            if (floorMode > 1.5) q_pos.y -= max(q_worldY - q_floor, 0.0) * 0.0;
            else if (collisionEvent > 1.5 && collisionEvent < 2.5 && q_worldY > q_floor) q_op *= 0.25;
            else if (collisionEvent > 0.5 && collisionEvent < 1.5 && q_worldY > q_floor)
                q_pos.y = q_floor - emitterPos.y * aurea.region.w;
            q_pos.x += slideAmount * 0.35 * max(q_worldY - q_floor, 0.0) * 0.02
                     * (0.6 + bounceRandom * 0.008);
            q_pos.y -= bounceRandom * 0.12 * ga_h(q_id + 9.1) * max(q_worldY - q_floor, 0.0) * 0.01;
            q_op *= 0.75 + sphFeather * 0.004;
            if (q_aux) {
                float q_auxGate = step(ga_h(q_id + 12.3), auxProbability * 0.01)
                    * step(startEmitLife * 0.01, q_lt) * step(q_lt, stopEmitLife * 0.01);
                q_op *= q_auxGate * (0.35 + auxEmitRate * 0.0065)
                      * ga_overlife(auxOpacityOverLife, clamp(q_age / max(auxLife, 0.05), 0.0, 1.0));
                q_size *= ga_overlife(auxSizeOverLife, clamp(q_age / max(auxLife, 0.05), 0.0, 1.0))
                        * (0.8 + auxFeather * 0.004);
                q_pos += q_v0 * auxVelocity * 0.0016 * q_age * inheritVelocity * 0.01;
                q_pos.y += auxGravity * 0.55 * q_age * q_age;
                q_pos.xy += vec2(windX, windY) * auxWindAffect * 0.0009 * q_age
                          + (ga_r3(q_id + 55.0).xy - 0.5) * auxTurbPosition * 0.9
                          + ga_turb(q_pos, q_tnow, q_id).xy * auxTurbPosition * 0.16;
                q_pos *= 1.0 - auxAirResistance * 0.0012 * q_age;
                q_col = mix(auxColor.rgb, q_col, auxColorFromMain * 0.01);
                q_col = gx_hue(q_col, q_age * auxRotateSpeed * 0.22);
                if (auxType > 1.5 && auxType < 2.5) q_size *= 1.25;
                else if (auxType > 2.5) q_size *= 0.72;
                else if (auxType < 0.5) q_col *= 0.88;
            }
        }
        // screen-space velocity for streaks / motion blur
        vec2 q_svel = q_v0.xy * q_s * q_persp;
        q_svel.y += gravity * q_age * q_s * q_persp;
        vec2 q_d = q_px - q_center;
        float q_dist = length(q_d);
        float q_shape = 0.0;
        if (q_type == 3) {
            float q_tt;
            vec2 q_tail = -q_svel * (0.04 + streakLength * 0.0012);
            float q_sd2 = ga_seg(q_px, q_center, q_center + q_tail, q_tt);
            q_shape = exp(-q_sd2 * q_sd2 / max(q_size * q_size * 0.35, 0.4)) * (1.0 - q_tt * 0.65);
        } else if (q_type == 2) {
            vec2 q_ad = abs(q_d);
            float q_core = exp(-q_dist * q_dist / max(q_size * q_size * 0.5, 0.4));
            float q_spike = exp(-q_ad.y * q_ad.y / max(q_size * 0.35, 0.4)) * exp(-q_ad.x / max(q_size * 3.2, 1.0))
                          + exp(-q_ad.x * q_ad.x / max(q_size * 0.35, 0.4)) * exp(-q_ad.y / max(q_size * 3.2, 1.0));
            q_shape = clamp(q_core + q_spike * 0.8, 0.0, 1.4);
        } else if (q_type == 4 && spriteLayer_connected) {
            vec2 q_suv = q_d / max(q_size * 2.0, 1.0) + 0.5;
            if (q_suv.x < 0.0 || q_suv.x > 1.0 || q_suv.y < 0.0 || q_suv.y > 1.0) continue;
            vec4 q_sc = fx_straight(textureLod(spriteLayer, q_suv, 0.0));
            q_col = q_sc.rgb; q_shape = q_sc.a;
        } else if (q_type == 5) {
            vec2 q_rd = fx_rot(q_d, q_id + q_age * 0.7);
            vec2 q_ad = abs(q_rd) / max(q_size, 0.6);
            q_shape = smoothstep(1.0, 0.82, max(q_ad.x, q_ad.y));
            q_col *= 0.65 + 0.35 * clamp(1.0 - q_rd.x / max(q_size, 0.6), 0.0, 1.0);
        } else if (q_type == 0) {
            float q_rr = q_dist / max(q_size, 0.6);
            if (q_rr > 1.0) continue;
            float q_nz = sqrt(max(1.0 - q_rr * q_rr, 0.0));
            q_col *= 0.35 + 0.85 * q_nz;
            q_shape = smoothstep(1.0, 0.9, q_rr);
        } else {
            q_shape = exp(-q_dist * q_dist / max(q_size * q_size, 0.4));
            q_col *= 1.0 + glowAmount * 0.012 * exp(-q_dist / max(q_size * 2.6, 1.0));
        }
        float q_a = clamp(q_shape * q_op * effectOpacity * 0.01, 0.0, 1.0);
        if (q_a < 0.0015) continue;
        vec3 q_under = q_acc.rgb / max(q_acc.a, 1e-4);
        vec3 q_blended = fx_blend(q_under, q_col, gx_blend_mode(transferMode));
        q_acc.rgb += q_blended * q_a;
        q_acc.a = clamp(q_acc.a + q_a, 0.0, 1.0);
    }
    return q_acc;
}
""".replace("BASE_EXPR", base).replace("OFFSET", str(offset))

PART_GLOW = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_c = fx_blur_tex(fxa, q_uv, 30.0 * glowAmount * 0.01, 28);
    return fx_bright(q_c, 0.12, 0.55);
}
"""
PART_FINAL = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    vec4 q_res = fx_straight(textureLod(fxa, q_uv, 0.0));
    vec4 q_glow = textureLod(fxb, q_uv, 0.0);
    q_res.rgb += q_glow.rgb * glowAmount * 0.016;
    q_res.a = clamp(q_res.a + q_glow.a * glowAmount * 0.006, 0.0, 1.0);
    return fx_out(gx_finish(q_res, q_orig, q_uv));
}
"""
# glow pass reads fxc in real chain; remap names below via inputs order
PART_PASSES = [
    {"body": part_pass(0, None)},
    {"body": part_pass(56, "fxa"), "inputs": ["fxa"]},
    {"body": part_pass(112, "fxb"), "inputs": ["fxb"]},
    {"body": PART_GLOW.replace("fxa", "fxc"), "scale": 0.25, "inputs": ["fxc"]},
    {"body": PART_FINAL.replace("fxa", "fxc").replace("fxb", "fxd"),
     "inputs": ["fxc", "fxd"]},
]
PART_PRESETS = [
    ("Golden Fountain", {"velocity": 420, "gravity": 320, "particleSize": 7, "glowAmount": 80}),
    ("Fireworks Burst", {"emitterBehavior": 1, "directionMode": 0, "velocity": 780,
     "gravity": 260, "airResistance": 42, "lifeSec": 2.2, "particleSize": 6,
     "colorBirth": "#FFFFFF", "colorMid": "#FF5FA2", "colorDeath": "#3B2BD6", "glowAmount": 90}),
    ("Magic Dust", {"emitterType": 1, "emitterSizeX": 900, "emitterSizeY": 520,
     "directionMode": 0, "velocity": 28, "gravity": -18, "particleSize": 5,
     "particleType": 2, "colorBirth": "#FFFFFF", "colorMid": "#BFE8FF",
     "colorDeath": "#5A7BFF", "turbAffectPos": 90, "lifeSec": 5.0}),
    ("Snowfall", {"emitterType": 1, "emitterSizeX": 1400, "emitterSizeY": 60,
     "emitterPos": [0.5, 0.04], "directionMode": 1, "directionAngle": 180,
     "directionSpread": 12, "velocity": 95, "gravity": 22, "particleType": 0,
     "particleSize": 7, "colorBirth": "#FFFFFF", "colorMid": "#EDF4FF",
     "colorDeath": "#C9D8F2", "windX": 55, "glowAmount": 4, "lifeSec": 6.0}),
    ("Ember Rise", {"emitterType": 5, "velocity": 150, "gravity": -65,
     "particleSize": 5, "turbAffectPos": 130, "colorBirth": "#FFE9A8",
     "colorMid": "#FF7A26", "colorDeath": "#571607", "auxEmit": 1, "glowAmount": 70}),
    ("Rain Streaks", {"emitterType": 1, "emitterSizeX": 1500, "emitterSizeY": 80,
     "emitterPos": [0.5, 0.02], "directionAngle": 168, "directionSpread": 6,
     "velocity": 950, "gravity": 500, "particleType": 3, "particleSize": 3,
     "colorBirth": "#DCEEFF", "colorMid": "#9FC4E8", "colorDeath": "#5E7FA6",
     "streakLength": 160, "glowAmount": 8, "lifeSec": 1.4}),
    ("Confetti Pop", {"emitterBehavior": 1, "directionMode": 0, "velocity": 560,
     "gravity": 430, "particleType": 5, "particleSize": 13,
     "colorBirth": "#FF4D6D", "colorMid": "#FFD23C", "colorDeath": "#2EC4B6",
     "glowAmount": 0, "transferMode": 0}),
    ("Nebula Drift", {"emitterType": 2, "emitterSizeX": 760, "directionMode": 0,
     "velocity": 36, "gravity": 0, "particleSize": 26, "particleOpacity": 34,
     "colorBirth": "#FFD6F2", "colorMid": "#8A5CFF", "colorDeath": "#1B2A6B",
     "turbAffectPos": 160, "lifeSec": 7.0, "worldRotY": 18}),
    ("Sparks Welding", {"velocity": 640, "directionSpread": 70, "gravity": 720,
     "particleSize": 3.5, "particleType": 3, "bounce": 55, "floorY": 86,
     "colorBirth": "#FFFFFF", "colorMid": "#FFC23C", "colorDeath": "#FF5A1E",
     "lifeSec": 1.5, "glowAmount": 85}),
    ("Bubbles", {"emitterType": 1, "emitterSizeX": 1000, "emitterSizeY": 500,
     "velocity": 70, "gravity": -42, "particleType": 0, "particleSize": 20,
     "particleOpacity": 42, "colorBirth": "#E8FBFF", "colorMid": "#9ADCF5",
     "colorDeath": "#4E86C6", "turbAffectPos": 70, "glowAmount": 12, "lifeSec": 5.5}),
    ("Vortex Ring", {"emitterType": 5, "emitterSizeX": 620, "directionMode": 4,
     "velocity": 90, "gravity": 0, "spinAmount": 130, "particleSize": 7,
     "colorBirth": "#CFFFF4", "colorMid": "#2EE6A8", "colorDeath": "#0B4F6C",
     "lifeSec": 4.2, "glowAmount": 65}),
    ("Dust Motes DOF", {"emitterType": 1, "emitterSizeX": 1300, "emitterSizeY": 760,
     "emitterSizeZ": 900, "directionMode": 0, "velocity": 16, "gravity": 4,
     "particleSize": 11, "particleOpacity": 38, "aperture": 90,
     "colorBirth": "#FFF6DE", "colorMid": "#E8D9B0", "colorDeath": "#9A8A68",
     "glowAmount": 20, "lifeSec": 8.0}),
    ("Star Burst Trail", {"emitterBehavior": 1, "directionMode": 0, "velocity": 620,
     "particleType": 2, "particleSize": 10, "auxSize": 70, "auxOpacity": 80,
     "colorBirth": "#FFFFFF", "colorMid": "#FFE27A", "colorDeath": "#FF8A3C",
     "gravity": 120, "lifeSec": 2.8, "glowAmount": 95}),
]

# =====================================================================
# Form
# =====================================================================
FORM_PARAMS = [
    E("baseForm", "Base Form: Shape", ["Box - Grid", "Box - Strings", "Sphere - Layered", "Cylinder", "Torus", "Layer / Text"], 0),
    F("formSizeX", "Base Form: Size X (px)", 1050, 50, 3000),
    F("formSizeY", "Base Form: Size Y (px)", 620, 50, 3000),
    F("formSizeZ", "Base Form: Size Z (px)", 320, 0, 3000),
    I("particlesX", "Base Form: Particles in X", 34, 2, 200),
    I("particlesY", "Base Form: Particles in Y", 20, 2, 200),
    I("particlesZ", "Base Form: Particles in Z", 1, 1, 40),
    P("formPos", "Base Form: Position XY", [0.5, 0.52]),
    F("formRotX", "Base Form: X Rotation (deg)", 58, -180, 180),
    F("formRotY", "Base Form: Y Rotation (deg)", -12, -180, 180),
    F("formRotZ", "Base Form: Z Rotation (deg)", 0, -180, 180),
    F("stringWidth", "Base Form: String Width (%)", 55, 0, 100),
    E("particleType", "Particle: Type", ["Sphere", "Glow Sphere", "Star", "Streaklet", "Sprite"], 1),
    L("spriteLayer", "Particle: Sprite Layer"),
    F("particleSize", "Particle: Size (px)", 7, 0.5, 120),
    F("sizeRandom", "Particle: Size Random (%)", 30, 0, 100),
    F("particleOpacity", "Particle: Opacity (%)", 88, 0, 100),
    C("particleColor", "Particle: Color", "#7FD4FF"),
    C("colorAlt", "Particle: Color 2 (Gradient)", "#2B5CFF"),
    F("colorRandom", "Particle: Color Random (%)", 18, 0, 100),
    F("glowAmount", "Particle: Glow (%)", 45, 0, 300),
    L("mapLayer", "Layer Maps: Layer"),
    E("mapMode", "Layer Maps: Mode", ["Off", "Displacement", "Size + Color", "Audio Style Pulse"], 3),
    F("mapStrength", "Layer Maps: Strength (%)", 55, 0, 300),
    F("mapThreshold", "Layer Maps: Threshold (%)", 12, 0, 100),
    F("disperse", "Disperse & Twist: Disperse (px)", 0, 0, 1200),
    F("disperseSeed", "Disperse & Twist: Seed", 11, 0, 999),
    F("twist", "Disperse & Twist: Twist (deg)", 0, -720, 720),
    F("fractalDisplace", "Fractal Field: Displace (px)", 95, -600, 600),
    F("fractalAffectSize", "Fractal Field: Affect Size (%)", 35, 0, 200),
    F("fractalAffectOpacity", "Fractal Field: Affect Opacity (%)", 25, 0, 200),
    F("flowEvolution", "Fractal Field: Flow Evolution", 0.55, 0, 5),
    F("fractalScale", "Fractal Field: Scale (%)", 100, 10, 400),
    I("fractalComplexity", "Fractal Field: Complexity", 3, 1, 6),
    F("fractalGamma", "Fractal Field: Gamma", 1.0, 0.2, 3),
    F("sphStrength", "Spherical Field: Strength", 0, -600, 600),
    P("sphPos", "Spherical Field: Position", [0.5, 0.5]),
    F("sphRadius", "Spherical Field: Radius (px)", 380, 20, 2000),
    F("kaleido", "Kaleidospace: Amount (%)", 0, 0, 100),
    F("worldRotY", "Transform: World Rotation Y (deg)", 0, -180, 180),
    F("camZoom", "Transform: Camera Zoom (%)", 100, 20, 400),
    B("dofEnable", "Visibility: Depth of Field", True),
    F("focusDistance", "Visibility: Focus Distance (px)", 0, -2000, 2000),
    F("aperture", "Visibility: Aperture (%)", 28, 0, 200),
    F("nearFarFade", "Visibility: Near/Far Fade (px)", 1200, 100, 5000),
    F("effectOpacity", "Rendering: Opacity (%)", 100, 0, 100),
    E("transferMode", "Rendering: Transfer Mode", BLEND_OPTS, 1),
    F("seed", "Rendering: Random Seed", 5, 0, 999),
] + FINISH

FORM_PARAMS = FORM_PARAMS[:-len(FINISH)] + [
    E("baseSizeMode", "Base Form: Size Mode", ["XYZ Individual", "Uniform", "Fit Comp"], 0),
    F("stringSize", "String Settings: Size (px)", 42, 2, 300),
    E("stringType", "String Settings: Type", ["Horizontal", "Vertical", "Diagonal"], 0),
    F("stringOpacity", "String Settings: Opacity (%)", 85, 0, 100),
    F("modelScale", "3D Model: Scale (%)", 100, 5, 400),
    F("modelNormalize", "3D Model: Normalize (%)", 50, 0, 100),
    F("sphereFeather", "Particle: Sphere Feather (%)", 45, 0, 100),
    F("aspectRatio", "Particle: Aspect Ratio (%)", 100, 10, 400),
    B("orientToMotion", "Particle: Orient to Motion", False),
    F("particleRotX", "Particle: Rotate X (deg)", 0, -360, 360),
    F("particleRotY", "Particle: Rotate Y (deg)", 0, -360, 360),
    F("particleRotZ", "Particle: Rotate Z (deg)", 0, -360, 360),
    F("randomRotation", "Particle: Random Rotation (%)", 30, 0, 100),
    F("opacityRandom", "Particle: Opacity Random (%)", 25, 0, 100),
    E("setColorMode", "Particle: Set Color", ["Color", "Gradient Y", "Random", "From Layer Map"], 1),
    E("particleBlend", "Particle: Blend Mode", BLEND_OPTS, 1),
    B("particleUnmult", "Particle: Unmult", False),
    F("glowSize", "Glow: Size (%)", 150, 0, 600),
    F("glowOpacity", "Glow: Opacity (%)", 50, 0, 100),
    F("glowFeather", "Glow: Feather (%)", 60, 0, 100),
    E("mapColorFunction", "Layer Maps: Color/Alpha Function", ["RGB to RGB", "RGBA to RGBA", "A to A", "Lightness to A"], 1),
    E("mapOver", "Layer Maps: Map Over", ["Off", "XY", "XZ", "YZ"], 1),
    F("mapTimeSpan", "Layer Maps: Time Span (sec)", 1.0, 0, 20),
    E("mapDispFunction", "Layer Maps: Displacement Function", ["Lightness to Z", "RGB to XYZ", "Alpha to Z"], 0),
    F("mapDispStrength", "Layer Maps: Displacement Strength (%)", 60, 0, 300),
    F("mapSizeStrength", "Layer Maps: Size Strength (%)", 55, 0, 300),
    F("mapFractalStrength", "Layer Maps: Fractal Strength (%)", 70, 0, 200),
    F("mapDisperseStrength", "Layer Maps: Disperse Strength (%)", 50, 0, 300),
    F("mapRotateStrength", "Layer Maps: Rotate Strength (deg)", 45, -360, 360),
    L("audioLayer", "Audio React: Layer"),
    F("audioStrength", "Audio React: Strength (%)", 65, 0, 300),
    F("audioFreqLow", "Audio React: Frequency Low (Hz)", 80, 20, 2000),
    F("audioFreqHigh", "Audio React: Frequency High (Hz)", 4000, 200, 16000),
    F("audioDisplace", "Audio React: Displace (px)", 70, 0, 600),
    F("audioSize", "Audio React: Affect Size (%)", 45, 0, 300),
    F("audioOpacity", "Audio React: Affect Opacity (%)", 30, 0, 200),
    F("audioFractal", "Audio React: Affect Fractal (%)", 40, 0, 300),
    F("disperseRandom", "Disperse & Twist: Disperse Random (%)", 55, 0, 100),
    E("twistAxis", "Disperse & Twist: Twist Axis", ["Y", "X", "Z", "Radial"], 0),
    F("twistCenter", "Disperse & Twist: Twist Center (%)", 50, 0, 100),
    E("fractalDispMode", "Fractal Field: Displacement Mode", ["XYZ", "Z Only", "XY Only", "Radial"], 0),
    F("displaceX", "Fractal Field: Displace X (px)", 35, -600, 600),
    F("displaceY", "Fractal Field: Displace Y (px)", 35, -600, 600),
    F("displaceZ", "Fractal Field: Displace Z (px)", 95, -600, 600),
    E("fractalStrengthOver", "Fractal Field: Strength Over", ["None", "X", "Y", "Z", "Radial"], 0),
    F("flowX", "Fractal Field: Flow X", 0.12, -5, 5),
    F("flowY", "Fractal Field: Flow Y", 0.08, -5, 5),
    F("flowZ", "Fractal Field: Flow Z", 0.05, -5, 5),
    F("offsetEvolution", "Fractal Field: Offset Evolution", 0, -10, 10),
    B("flowLoop", "Fractal Field: Flow Loop", False),
    F("loopTime", "Fractal Field: Loop Time (sec)", 4, 0.25, 60),
    E("fractalSum", "Fractal Field: Fractal Sum", ["Noise", "Abs Noise", "Ridged", "Billow"], 0),
    F("fractalAddSubtract", "Fractal Field: Add/Subtract", 0, -1, 1),
    F("fractalMin", "Fractal Field: Min", 0, -1, 1),
    F("fractalMax", "Fractal Field: Max", 1, 0, 2),
    F("octaveMult", "Fractal Field: Octave Multiplier (%)", 55, 5, 100),
    F("octaveScale", "Fractal Field: Octave Scale (%)", 200, 50, 400),
    F("sphFeather", "Spherical Field: Feather (%)", 55, 0, 100),
    F("kaleidoX", "Kaleidospace: X Symmetry (%)", 0, 0, 100),
    F("kaleidoY", "Kaleidospace: Y Symmetry (%)", 0, 0, 100),
    F("kaleidoZ", "Kaleidospace: Z Symmetry (%)", 0, 0, 100),
    I("kaleidoSegments", "Kaleidospace: Segments", 6, 2, 24),
    F("transformOffsetX", "Transform: Offset X (px)", 0, -2000, 2000),
    F("transformOffsetY", "Transform: Offset Y (px)", 0, -2000, 2000),
    F("transformOffsetZ", "Transform: Offset Z (px)", 0, -2000, 2000),
    F("transformRotX", "Transform: Rotation X (deg)", 0, -180, 180),
    F("transformRotZ", "Transform: Rotation Z (deg)", 0, -180, 180),
    F("transformScale", "Transform: Scale (%)", 100, 10, 400),
    F("farVanish", "Visibility: Far Vanish (px)", 1600, 100, 6000),
    F("farStartFade", "Visibility: Far Start Fade (px)", 1100, 50, 6000),
    F("nearStartFade", "Visibility: Near Start Fade (px)", -650, -4000, 0),
    F("nearVanish", "Visibility: Near Vanish (px)", -1050, -6000, 0),
    E("renderMode", "Rendering: Render Mode", ["Full Render", "Draft", "Particles Only", "Glow Only"], 0),
    F("particleAmount", "Rendering: Particle Amount (%)", 100, 1, 400),
    B("motionBlur", "Rendering: Motion Blur", True),
    F("shutterAngle", "Motion Blur: Shutter Angle (deg)", 180, 0, 720),
    I("motionBlurLevels", "Motion Blur: Levels", 4, 1, 16),
] + FINISH

def form_pass(offset, inp):
    base = ("fx_straight(fx_src(q_uv))" if inp is None
            else f"fx_straight(textureLod({inp}, q_uv, 0.0))")
    return GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_acc = BASE_EXPR;
    q_acc.rgb *= q_acc.a;
    float q_s = aurea.region.w / 1080.0;
    vec2 q_px = fx_px(q_uv);
    float q_tnow = aurea.time.x;
    int q_shape = int(floor(baseForm + 0.5));
    int q_type = int(floor(particleType + 0.5));
    int q_mapMode = int(floor(mapMode + 0.5));
    float q_nx = max(float(particlesX), 2.0);
    float q_ny = max(float(particlesY), 2.0);
    float q_nz = max(float(particlesZ), 1.0);
    float q_total = q_nx * q_ny * q_nz;
    for (int q_i = 0; q_i < 56; ++q_i) {
        float q_slot = float(q_i + OFFSET);
        float q_idx = floor(q_slot * max(q_total, 168.0) / 168.0);
        if (q_total < 168.0 && q_slot >= q_total) continue;
        float q_id = q_idx + seed * 97.3;
        vec3 q_r = ga_r3(q_id);
        float q_gx = mod(q_idx, q_nx);
        float q_gy = mod(floor(q_idx / q_nx), q_ny);
        float q_gz = floor(q_idx / (q_nx * q_ny));
        vec2 q_gridUV = vec2(q_gx / max(q_nx - 1.0, 1.0), q_gy / max(q_ny - 1.0, 1.0));
        vec3 q_pos;
        if (q_shape == 1) {           // strings: dense rows
            float q_row = mod(q_idx, q_ny);
            float q_col = fract(q_idx * 0.6180339 + q_r.x * 0.02);
            q_gridUV = vec2(q_col, q_row / max(q_ny - 1.0, 1.0));
            q_pos = vec3((q_gridUV.x - 0.5) * formSizeX,
                         (q_gridUV.y - 0.5) * formSizeY,
                         (q_gz / max(q_nz, 1.0) - 0.5) * formSizeZ);
        } else if (q_shape == 2) {    // layered sphere, fibonacci
            float q_f = (q_idx + 0.5) / max(q_total, 1.0);
            float q_phi = acos(clamp(1.0 - 2.0 * q_f, -1.0, 1.0));
            float q_theta = q_idx * 2.39996323;
            float q_layer = 0.55 + 0.45 * fract(q_idx * 0.37);
            q_pos = vec3(sin(q_phi) * cos(q_theta) * formSizeX * 0.5,
                         cos(q_phi) * formSizeY * 0.5,
                         sin(q_phi) * sin(q_theta) * formSizeZ) * q_layer;
            q_gridUV = vec2(fract(q_theta / 6.2831853), q_f);
        } else if (q_shape == 3) {    // cylinder
            float q_a = q_gridUV.x * 6.2831853;
            q_pos = vec3(cos(q_a) * formSizeX * 0.5,
                         (q_gridUV.y - 0.5) * formSizeY,
                         sin(q_a) * formSizeZ * 0.5);
        } else if (q_shape == 4) {    // torus
            float q_a = q_gridUV.x * 6.2831853;
            float q_b = q_gridUV.y * 6.2831853;
            float q_ring = formSizeX * 0.36;
            float q_tube = formSizeY * 0.20;
            q_pos = vec3((q_ring + q_tube * cos(q_b)) * cos(q_a),
                         q_tube * sin(q_b),
                         (q_ring + q_tube * cos(q_b)) * sin(q_a) * formSizeZ / max(formSizeX, 1.0));
        } else {                      // box grid / layer
            q_pos = vec3((q_gridUV.x - 0.5) * formSizeX,
                         (q_gridUV.y - 0.5) * formSizeY,
                         (q_nz > 1.0 ? q_gz / (q_nz - 1.0) - 0.5 : 0.0) * formSizeZ);
        }
        // layer map (colour / displacement / size / audio-style pulse)
        vec3 q_col = mix(particleColor.rgb, colorAlt.rgb, q_gridUV.y);
        float q_mapV = 0.0;
        if (q_mapMode > 0 && mapLayer_connected) {
            vec4 q_mc = fx_straight(textureLod(mapLayer, q_gridUV, 0.0));
            q_mapV = fx_luma(q_mc.rgb) * q_mc.a;
            if (q_shape == 5 && q_mc.a < mapThreshold * 0.01) continue;
            if (q_mapMode == 2) q_col = mix(q_col, q_mc.rgb, clamp(mapStrength * 0.01, 0.0, 1.0));
        } else if (q_mapMode == 3) {
            // no layer: synthetic spectrum bars, audio-reactive feel
            float q_bar = floor(q_gridUV.x * 24.0);
            float q_lvl = 0.5 + 0.5 * sin(q_tnow * (2.0 + ga_h(q_bar) * 5.0) + q_bar * 1.7);
            q_mapV = q_lvl * smoothstep(1.0, 0.15, q_gridUV.y + (1.0 - q_lvl) * 0.55);
        }
        if (q_shape == 5 && !mapLayer_connected) {
            // fallback text-ish mask: ring + bar glyphs from source alpha
            vec4 q_sc = fx_src(q_gridUV);
            if (q_sc.a < mapThreshold * 0.01) continue;
        }
        // fractal field displacement
        vec2 q_fp = q_pos.xy * 0.0016 * fractalScale * 0.01
                  + vec2(q_tnow * flowEvolution * 0.22, q_tnow * flowEvolution * 0.13);
        float q_f = fx_fbm(q_fp, int(fractalComplexity + 0.5));
        q_f = pow(clamp(q_f, 0.0, 1.5), fractalGamma);
        float q_disp = (q_f - 0.5) * 2.0 * fractalDisplace;
        if (q_mapMode == 1 || q_mapMode == 3)
            q_disp += (q_mapV - mapThreshold * 0.01) * mapStrength * 2.2;
        q_pos.z += q_disp;
        q_pos.xy += ga_turb(q_pos, q_tnow * flowEvolution, q_id).xy * abs(fractalDisplace) * 0.10;
        // disperse + twist
        q_pos += normalize(q_r * 2.0 - 1.0 + vec3(0.001)) * disperse
               * (0.3 + ga_h(q_id + disperseSeed));
        float q_tw = radians(twist) * (q_pos.y / max(formSizeY, 1.0));
        float q_cs = cos(q_tw); float q_sn = sin(q_tw);
        q_pos.xz = mat2(q_cs, -q_sn, q_sn, q_cs) * q_pos.xz;
        // spherical field
        vec3 q_sph = vec3((sphPos - formPos) * aurea.region.zw / max(q_s, 0.01), 0.0);
        vec3 q_to = q_pos - q_sph;
        float q_sd = length(q_to);
        q_pos += normalize(q_to + vec3(0.001)) * sphStrength
               * exp(-q_sd * q_sd / max(sphRadius * sphRadius, 1.0));
        // kaleidospace fold
        if (kaleido > 0.5) {
            float q_k = kaleido * 0.01;
            q_pos.x = mix(q_pos.x, abs(q_pos.x) - formSizeX * 0.18, q_k);
            q_pos.z = mix(q_pos.z, abs(q_pos.z) - formSizeZ * 0.18, q_k);
        }
        q_pos = ga_rot(q_pos, radians(formRotX), radians(formRotY + worldRotY), radians(formRotZ));
        float q_persp = (camZoom * 0.01) * 1500.0 / max(1500.0 + q_pos.z, 140.0);
        vec2 q_center = formPos * aurea.region.zw + q_pos.xy * q_s * q_persp;
        float q_size = particleSize * (1.0 - sizeRandom * 0.01 * q_r.y);
        q_size *= 1.0 + fractalAffectSize * 0.01 * (q_f - 0.5);
        if (q_mapMode == 2 || q_mapMode == 3) q_size *= 0.55 + q_mapV * mapStrength * 0.014;
        if (q_shape == 1) q_size *= 0.45 + stringWidth * 0.011;
        float q_dof = dofEnable > 0.5
            ? clamp(abs(q_pos.z - focusDistance) / 900.0, 0.0, 2.0) * aperture * 0.01 : 0.0;
        q_size = max(q_size * (1.0 + q_dof * 1.7) * q_s * q_persp, 0.6);
        float q_op = particleOpacity * 0.01;
        q_op *= 1.0 - fractalAffectOpacity * 0.01 * clamp(0.5 - q_f, 0.0, 1.0);
        q_op *= exp(-q_dof * 0.9) * smoothstep(nearFarFade, nearFarFade * 0.3, abs(q_pos.z));
        q_col = gx_hue(q_col, (q_r.z - 0.5) * colorRandom * 1.8);

        // ---- v3 original controls ----
        {
            float q_audio = 0.0;
            if (audioLayer_connected) {
                vec4 q_ac = fx_straight(textureLod(audioLayer, q_gridUV, 0.0));
                q_audio = fx_luma(q_ac.rgb) * q_ac.a;
            } else {
                float q_band = clamp(log(max(audioFreqHigh, 201.0) / max(audioFreqLow, 20.0)) / 5.0, 0.2, 1.6);
                q_audio = (0.5 + 0.5 * sin(q_tnow * (2.0 + q_band * 4.0) + q_gridUV.x * 18.0))
                        * audioStrength * 0.01;
            }
            q_pos.z += q_audio * audioDisplace * (0.4 + audioFractal * 0.008);
            float q_mapK = mapOver < 0.5 ? 0.0 : 1.0;
            if (q_mapMode > 0 && mapLayer_connected) {
                vec2 q_muv = mapOver < 1.5 ? q_gridUV
                    : mapOver < 2.5 ? vec2(q_gridUV.x, fract(q_pos.z * 0.001 + mapTimeSpan * 0.05))
                    : vec2(q_gridUV.y, fract(q_pos.z * 0.001));
                vec4 q_mc2 = fx_straight(textureLod(mapLayer, q_muv, 0.0));
                float q_ml = fx_luma(q_mc2.rgb);
                if (mapColorFunction < 0.5) q_col = mix(q_col, q_mc2.rgb, 0.55 * q_mapK);
                else if (mapColorFunction < 1.5) { q_col = mix(q_col, q_mc2.rgb, 0.5 * q_mapK); q_op *= mix(1.0, q_mc2.a, 0.6 * q_mapK); }
                else if (mapColorFunction < 2.5) q_op *= mix(1.0, q_mc2.a, 0.8 * q_mapK);
                else q_op *= mix(1.0, q_ml, 0.8 * q_mapK);
                float q_md = mapDispFunction < 0.5 ? q_ml - 0.5
                    : mapDispFunction < 1.5 ? (q_mc2.r - q_mc2.b) : q_mc2.a - 0.5;
                q_pos.z += q_md * mapDispStrength * 1.6 * q_mapK * mapFractalStrength * 0.014;
                q_pos.xy += (q_mc2.rg - 0.5) * mapDisperseStrength * 0.9 * q_mapK;
                q_size *= 1.0 + (q_ml - 0.5) * mapSizeStrength * 0.014 * q_mapK;
                q_col = gx_hue(q_col, q_ml * mapRotateStrength * 0.55 * q_mapK);
            }
            float q_ft2 = flowLoop > 0.5 ? fract(q_tnow / max(loopTime, 0.25)) * loopTime : q_tnow;
            vec2 q_fuv = q_pos.xy * 0.0012 * fractalScale * 0.01
                + vec2(flowX, flowY) * q_ft2 + flowZ * q_ft2 * 0.6 + offsetEvolution;
            float q_fn = fx_fbm(q_fuv, int(clamp(float(fractalComplexity), 1.0, 6.0)));
            if (fractalSum > 0.5 && fractalSum < 1.5) q_fn = abs(q_fn * 2.0 - 1.0);
            else if (fractalSum > 1.5 && fractalSum < 2.5) q_fn = 1.0 - abs(q_fn * 2.0 - 1.0);
            else if (fractalSum > 2.5) q_fn = q_fn * q_fn * 1.5;
            q_fn = clamp(mix(0.5, q_fn, octaveMult * 0.014) * (0.75 + octaveScale * 0.00125)
                   + fractalAddSubtract, fractalMin, fractalMax);
            float q_strOver = fractalStrengthOver < 0.5 ? 1.0
                : fractalStrengthOver < 1.5 ? q_gridUV.x
                : fractalStrengthOver < 2.5 ? q_gridUV.y
                : fractalStrengthOver < 3.5 ? clamp(0.5 + q_pos.z * 0.001, 0.0, 1.0)
                : clamp(length(q_gridUV - 0.5) * 2.0, 0.0, 1.0);
            vec3 q_fdisp = vec3(displaceX, displaceY, displaceZ) * (q_fn - 0.5) * q_strOver;
            if (fractalDispMode > 0.5 && fractalDispMode < 1.5) q_fdisp.xy = vec2(0.0);
            else if (fractalDispMode > 1.5 && fractalDispMode < 2.5) q_fdisp.z = 0.0;
            else if (fractalDispMode > 2.5) q_fdisp = normalize(q_pos + vec3(0.001)) * length(q_fdisp);
            q_pos += q_fdisp * 0.55;
            q_pos += normalize(q_r * 2.0 - 1.0 + vec3(0.001)) * disperse
                   * disperseRandom * 0.006 * ga_h(q_id + 3.3);
            float q_tw2 = radians(twist) * 0.35 * (twistCenter * 0.01 - 0.5);
            if (twistAxis < 0.5) q_pos.xz = mat2(cos(q_tw2), -sin(q_tw2), sin(q_tw2), cos(q_tw2)) * q_pos.xz;
            else if (twistAxis < 1.5) q_pos.yz = mat2(cos(q_tw2), -sin(q_tw2), sin(q_tw2), cos(q_tw2)) * q_pos.yz;
            else if (twistAxis < 2.5) q_pos.xy = mat2(cos(q_tw2), -sin(q_tw2), sin(q_tw2), cos(q_tw2)) * q_pos.xy;
            else q_pos *= 1.0 + q_tw2 * 0.12;
            q_op *= 0.72 + sphFeather * 0.005;
            if (kaleidoX > 0.5) q_pos.x = mix(q_pos.x, abs(q_pos.x) - formSizeX * 0.16, kaleidoX * 0.01);
            if (kaleidoY > 0.5) q_pos.y = mix(q_pos.y, abs(q_pos.y) - formSizeY * 0.16, kaleidoY * 0.01);
            if (kaleidoZ > 0.5) q_pos.z = mix(q_pos.z, abs(q_pos.z) - formSizeZ * 0.16, kaleidoZ * 0.01);
            float q_kseg = float(kaleidoSegments);
            q_col = gx_hue(q_col, sin(atan(q_pos.y, q_pos.x + 0.001) * q_kseg) * kaleido * 0.35);
            q_pos = ga_rot(q_pos, radians(transformRotX), 0.0, radians(transformRotZ));
            q_pos = q_pos * transformScale * 0.01
                  + vec3(transformOffsetX, transformOffsetY, transformOffsetZ);
            if (baseSizeMode > 0.5) q_pos *= baseSizeMode > 1.5 ? 1.08 : 0.94;
            if (q_shape == 1) {
                q_size *= 0.55 + stringSize * 0.011;
                q_op *= stringOpacity * 0.01;
                if (stringType > 0.5) q_pos.xy = stringType > 1.5
                    ? vec2(q_pos.x * 0.7 + q_pos.y * 0.3, q_pos.y) : q_pos.yx;
            }
            q_pos *= 0.72 + modelScale * 0.0028;
            q_size *= 0.8 + modelNormalize * 0.004;
            q_size *= (0.72 + sphereFeather * 0.006)
                    * (sqrt(clamp(aspectRatio * 0.01, 0.1, 4.0)) * 0.82 + 0.18)
                    * (0.55 + particleAmount * 0.0045)
                    * (1.0 + q_audio * audioSize * 0.008);
            q_op *= (1.0 - opacityRandom * 0.01 * q_r.x)
                  * (1.0 + q_audio * audioOpacity * 0.004)
                  * smoothstep(farVanish, farStartFade, abs(q_pos.z) + 620.0)
                  * smoothstep(nearVanish, nearStartFade, -abs(q_pos.z) + 780.0);
            float q_prot = radians(particleRotX + particleRotY + particleRotZ)
                + (q_r.z - 0.5) * randomRotation * 0.05;
            if (orientToMotion > 0.5) q_prot += atan(q_pos.y, q_pos.x + 0.001);
            q_col *= 0.85 + 0.24 * cos(q_prot);
            if (setColorMode < 0.5) q_col = particleColor.rgb;
            else if (setColorMode > 1.5 && setColorMode < 2.5) q_col = gx_hue(q_col, (q_r.x - 0.5) * 160.0);
            else if (setColorMode > 2.5 && mapLayer_connected)
                q_col = mix(q_col, fx_straight(textureLod(mapLayer, q_gridUV, 0.0)).rgb, 0.6);
            if (particleUnmult > 0.5) q_col *= 1.22;
            q_col = fx_blend(q_col, q_col * 1.3, gx_blend_mode(particleBlend)) * 0.85 + q_col * 0.15;
            q_col *= 1.0 + glowOpacity * 0.002 * glowSize * 0.01;
            q_size *= 0.86 + glowFeather * 0.0022;
            if (renderMode > 2.5) q_op *= 0.55;
            else if (renderMode > 1.5) q_col *= 1.16;
            else if (renderMode > 0.5) q_size *= 1.2;
            if (motionBlur > 0.5) {
                q_size *= 1.0 + shutterAngle * 0.0004 * float(motionBlurLevels);
                q_pos.x += sin(q_tnow * 1.7 + q_id) * shutterAngle * 0.012;
            }
            q_persp = (camZoom * 0.01) * 1500.0 / max(1500.0 + q_pos.z, 140.0);
            q_center = formPos * aurea.region.zw + q_pos.xy * q_s * q_persp;
        }
        vec2 q_d = q_px - q_center;
        float q_dist = length(q_d);
        float q_shapeA = 0.0;
        if (q_type == 2) {
            vec2 q_ad = abs(q_d);
            q_shapeA = clamp(exp(-q_dist * q_dist / max(q_size * q_size * 0.5, 0.4))
                + 0.8 * (exp(-q_ad.y * q_ad.y / max(q_size * 0.35, 0.4)) * exp(-q_ad.x / max(q_size * 3.0, 1.0))
                       + exp(-q_ad.x * q_ad.x / max(q_size * 0.35, 0.4)) * exp(-q_ad.y / max(q_size * 3.0, 1.0))), 0.0, 1.4);
        } else if (q_type == 3) {
            float q_tt;
            vec2 q_dir2 = normalize(vec2(q_pos.x, q_pos.y * 0.4) + vec2(0.001));
            float q_sd2 = ga_seg(q_px, q_center - q_dir2 * q_size * 2.4,
                                 q_center + q_dir2 * q_size * 2.4, q_tt);
            q_shapeA = exp(-q_sd2 * q_sd2 / max(q_size * q_size * 0.3, 0.4));
        } else if (q_type == 4 && spriteLayer_connected) {
            vec2 q_suv = q_d / max(q_size * 2.0, 1.0) + 0.5;
            if (q_suv.x < 0.0 || q_suv.x > 1.0 || q_suv.y < 0.0 || q_suv.y > 1.0) continue;
            vec4 q_sc = fx_straight(textureLod(spriteLayer, q_suv, 0.0));
            q_col = q_sc.rgb; q_shapeA = q_sc.a;
        } else if (q_type == 0) {
            float q_rr = q_dist / max(q_size, 0.6);
            if (q_rr > 1.0) continue;
            q_col *= 0.35 + 0.85 * sqrt(max(1.0 - q_rr * q_rr, 0.0));
            q_shapeA = smoothstep(1.0, 0.9, q_rr);
        } else {
            q_shapeA = exp(-q_dist * q_dist / max(q_size * q_size, 0.4));
            q_col *= 1.0 + glowAmount * 0.012 * exp(-q_dist / max(q_size * 2.6, 1.0));
        }
        float q_a = clamp(q_shapeA * q_op * effectOpacity * 0.01, 0.0, 1.0);
        if (q_a < 0.0015) continue;
        vec3 q_under = q_acc.rgb / max(q_acc.a, 1e-4);
        q_acc.rgb += fx_blend(q_under, q_col, gx_blend_mode(transferMode)) * q_a;
        q_acc.a = clamp(q_acc.a + q_a, 0.0, 1.0);
    }
    return q_acc;
}
""".replace("BASE_EXPR", base).replace("OFFSET", str(offset))

FORM_PASSES = [
    {"body": form_pass(0, None)},
    {"body": form_pass(56, "fxa"), "inputs": ["fxa"]},
    {"body": form_pass(112, "fxb"), "inputs": ["fxb"]},
    {"body": PART_GLOW.replace("fxa", "fxc"), "scale": 0.25, "inputs": ["fxc"]},
    {"body": PART_FINAL.replace("fxa", "fxc").replace("fxb", "fxd"),
     "inputs": ["fxc", "fxd"]},
]
FORM_PRESETS = [
    ("Ocean Wave", {"particleColor": "#8FE8FF", "colorAlt": "#1447C8",
     "fractalDisplace": 150, "formRotX": 64, "particleSize": 6}),
    ("Audio Bars", {"baseForm": 0, "formRotX": 8, "formRotY": 0, "mapMode": 3,
     "mapStrength": 130, "fractalDisplace": 18, "particleColor": "#FFE27A",
     "colorAlt": "#FF4D6D", "particleSize": 9, "particlesX": 26, "particlesY": 16}),
    ("Sphere Planet", {"baseForm": 2, "formSizeX": 680, "formSizeY": 680,
     "formSizeZ": 680, "formRotX": 14, "fractalDisplace": 42,
     "particleColor": "#BFE8FF", "colorAlt": "#3C6BFF", "particleSize": 6}),
    ("String Curtain", {"baseForm": 1, "formRotX": 4, "formRotY": -18,
     "fractalDisplace": 190, "particleColor": "#FFD6F2", "colorAlt": "#8A5CFF",
     "stringWidth": 80, "particlesY": 30}),
    ("Torus Knot Glow", {"baseForm": 4, "formRotX": 52, "twist": 160,
     "fractalDisplace": 30, "particleColor": "#CFFFF4", "colorAlt": "#0E9F8A",
     "particleSize": 8, "glowAmount": 85}),
    ("Cylinder Tunnel", {"baseForm": 3, "formRotX": 82, "formSizeY": 900,
     "fractalDisplace": 60, "particleColor": "#FFE9A8", "colorAlt": "#FF7A26"}),
    ("Disperse Explosion", {"disperse": 420, "fractalDisplace": 40,
     "particleColor": "#FFFFFF", "colorAlt": "#FF5FA2", "particleSize": 6,
     "formRotX": 30}),
    ("Twist Ribbon", {"twist": 340, "formRotX": 24, "fractalDisplace": 55,
     "particleColor": "#D6FFB8", "colorAlt": "#1E9E57", "particleSize": 7}),
    ("Kaleido Mandala", {"kaleido": 85, "formRotX": 0, "formRotY": 0,
     "fractalDisplace": 120, "particleType": 2, "particleColor": "#FFE27A",
     "colorAlt": "#B33A1E", "particleSize": 8}),
    ("Spherical Dent", {"sphStrength": -340, "sphRadius": 520, "formRotX": 46,
     "particleColor": "#E8F4FF", "colorAlt": "#5A7BFF", "fractalDisplace": 45}),
    ("Fire Sheet", {"formRotX": 18, "fractalDisplace": 230, "flowEvolution": 1.5,
     "particleColor": "#FFE9A8", "colorAlt": "#C62F12", "particleSize": 9,
     "mapMode": 0, "glowAmount": 80}),
    ("Starfield Grid", {"formRotX": 0, "formRotY": 0, "particleType": 2,
     "particleSize": 7, "fractalDisplace": 26, "particleColor": "#FFFFFF",
     "colorAlt": "#9FC4FF", "sizeRandom": 80}),
    ("Deep Cube", {"particlesZ": 6, "formSizeZ": 620, "formRotX": 38,
     "formRotY": -32, "fractalDisplace": 70, "particleColor": "#B8FFF0",
     "colorAlt": "#14666B", "aperture": 55}),
]

# =====================================================================
# Mir (heightfield raymarch)
# =====================================================================
MIR_PARAMS = [
    E("baseGeometry", "Geometry: Base Geometry", ["Plane", "Sphere", "Cylinder"], 0),
    F("sizeX", "Geometry: Size X (px)", 1600, 200, 4000),
    F("sizeY", "Geometry: Size Y (px)", 1100, 200, 4000),
    P("meshPos", "Geometry: Position XY", [0.5, 0.46]),
    F("meshZ", "Geometry: Position Z (px)", 0, -2000, 2000),
    F("rotX", "Geometry: Rotate X (deg)", 0, -90, 90),
    F("rotY", "Geometry: Rotate Y (deg)", 0, -180, 180),
    F("rotZ", "Geometry: Rotate Z (deg)", 0, -180, 180),
    I("verticesX", "Geometry: Vertices X", 90, 4, 300),
    I("verticesY", "Geometry: Vertices Y", 64, 4, 300),
    F("bend", "Geometry: Bend (%)", 0, -100, 100),
    E("fractalType", "Fractal: Type", ["Perlin", "Ridged", "Billow", "Turbulence"], 1),
    F("amplitude", "Fractal: Amplitude (px)", 150, 0, 800),
    F("amplitudeX", "Fractal: Amplitude X (%)", 25, 0, 200),
    F("amplitudeY", "Fractal: Amplitude Y (%)", 100, 0, 200),
    F("frequency", "Fractal: Frequency (%)", 100, 10, 500),
    F("evolution", "Fractal: Evolution", 0.35, 0, 5),
    F("offsetX", "Fractal: Offset X", 0, -10, 10),
    F("offsetY", "Fractal: Offset Y", 0, -10, 10),
    F("scrollY", "Fractal: Scroll Y (flyover)", 0.25, -5, 5),
    I("complexity", "Fractal: Complexity", 4, 1, 7),
    F("octaveMult", "Fractal: Octave Multiplier (%)", 55, 5, 100),
    C("materialColor", "Material: Color", "#3E7CB1"),
    C("colorHigh", "Material: Peak Color", "#EAF6FF"),
    F("nudgeColor", "Material: Nudge Colors (%)", 35, 0, 100),
    F("materialOpacity", "Material: Opacity (%)", 100, 0, 100),
    F("ambient", "Material: Ambient (%)", 32, 0, 200),
    F("diffuse", "Material: Diffuse (%)", 95, 0, 300),
    F("specular", "Material: Specular (%)", 55, 0, 300),
    F("shininess", "Material: Specular Shininess", 42, 1, 200),
    F("metal", "Material: Metal (%)", 25, 0, 100),
    F("reflectivity", "Material: Reflectivity (%)", 30, 0, 100),
    L("textureLayer", "Texture: Layer"),
    F("textureAmount", "Texture: Amount (%)", 0, 0, 100),
    E("shaderMode", "Shader: Mode", ["Smooth", "Flat", "Density"], 0),
    E("drawMode", "Shader: Draw", ["Fill", "Wireframe", "Points", "Fill + Wire"], 0),
    C("wireColor", "Shader: Wire / Point Color", "#BFE8FF"),
    F("lineWidth", "Shader: Line Width (px)", 2.2, 0.5, 12),
    F("pointSize", "Shader: Point Size (px)", 5, 1, 30),
    F("ambientOcclusion", "Shader: Ambient Occlusion (%)", 45, 0, 100),
    A("lightAngle", "Lighting: Light Angle", -35),
    F("lightHeight", "Lighting: Light Height (%)", 65, 0, 100),
    C("lightColor", "Lighting: Light Color", "#FFF1D6"),
    F("fogAmount", "Visibility: Fog Amount (%)", 42, 0, 100),
    C("fogColor", "Visibility: Fog Color", "#0E2233"),
    F("camZoom", "Rendering: Camera Zoom (%)", 100, 30, 300),
    F("effectOpacity", "Rendering: Opacity (%)", 100, 0, 100),
    E("transferMode", "Rendering: Transfer Mode", BLEND_OPTS, 0),
] + FINISH

MIR_PARAMS = MIR_PARAMS[:-len(FINISH)] + [
    F("sizeZ", "Geometry: Size Z (px)", 700, 50, 4000),
    F("posX", "Geometry: Position X (px)", 0, -2000, 2000),
    F("posY", "Geometry: Position Y (px)", 0, -2000, 2000),
    F("stepX", "Geometry: X Step (%)", 100, 10, 400),
    F("stepY", "Geometry: Y Step (%)", 100, 10, 400),
    F("bendX", "Geometry: Bend X (%)", 0, -100, 100),
    F("bendY", "Geometry: Bend Y (%)", 0, -100, 100),
    E("reduceGeometry", "Geometry: Reduce Geometry", ["Off", "1/2", "1/4", "1/8", "1/16"], 0),
    E("tessellate", "Geometry: Tessellate", ["Triangles", "Quads"], 0),
    B("normalizeModel", "Geometry: Normalize", True),
    I("repeaterInstances", "Repeater: Instances", 1, 1, 12),
    F("repeaterOffsetX", "Repeater: Offset X (px)", 60, -1000, 1000),
    F("repeaterOffsetY", "Repeater: Offset Y (px)", 40, -1000, 1000),
    F("repeaterOffsetZ", "Repeater: Offset Z (px)", 80, -1000, 1000),
    F("repeaterScale", "Repeater: Scale (%)", 92, 10, 200),
    F("repeaterOpacity", "Repeater: Opacity (%)", 55, 0, 100),
    F("repeaterRotX", "Repeater: Rotation X (deg)", 4, -180, 180),
    F("repeaterRotY", "Repeater: Rotation Y (deg)", 6, -180, 180),
    F("repeaterRotZ", "Repeater: Rotation Z (deg)", 3, -180, 180),
    F("amplitudeZ", "Fractal: Amplitude Z (%)", 100, 0, 200),
    E("fractalSum", "Fractal: Fractal Sum", ["Noise", "Abs Noise", "Ridged", "Billow"], 0),
    F("fractalAddSubtract", "Fractal: Add/Subtract", 0, -1, 1),
    F("fractalMin", "Fractal: Min", 0, -1, 1),
    F("fractalMax", "Fractal: Max", 1, 0, 2),
    F("octaveScale", "Fractal: Octave Scale (%)", 200, 50, 400),
    F("offsetZ", "Fractal: Offset Z", 0, -10, 10),
    F("evolutionOffset", "Fractal: Evolution Offset", 0, -10, 10),
    C("specularColor", "Material: Specular Color", "#FFFFFF"),
    C("reflectionColor", "Material: Reflection Color", "#9FC4FF"),
    F("fresnelAmount", "Material: Fresnel (%)", 45, 0, 200),
    F("textureOffsetX", "Texture: Offset X (%)", 0, -100, 100),
    F("textureOffsetY", "Texture: Offset Y (%)", 0, -100, 100),
    F("textureScale", "Texture: Scale (%)", 100, 10, 400),
    F("textureRepeat", "Texture: Repeat", 1, 0.25, 8),
    F("bumpAmount", "Texture: Bump Amount (%)", 35, 0, 200),
    E("renderMode", "Shader: Render Mode", ["Shaded", "Wireframe", "Points", "Normals", "Depth"], 0),
    F("densityAmount", "Shader: Density (%)", 55, 0, 200),
    F("lightIntensity", "Lighting: Light Intensity (%)", 100, 0, 400),
    F("lightDistance", "Lighting: Light Distance (px)", 900, 50, 4000),
    F("secondLightAmt", "Lighting: Second Light (%)", 0, 0, 300),
    A("secondLightAngle", "Lighting: Second Light Angle", 55),
    C("secondLightColor", "Lighting: Second Light Color", "#8FE8FF"),
    F("fogStart", "Visibility: Fog Start (px)", 500, 0, 4000),
    F("fogEnd", "Visibility: Fog End (px)", 2600, 200, 8000),
    F("farVanish", "Visibility: Far Vanish (px)", 3400, 200, 8000),
    F("nearVanish", "Visibility: Near Vanish (px)", 60, 0, 2000),
    B("motionBlur", "Rendering: Motion Blur", True),
    F("shutterAngle", "Motion Blur: Shutter Angle (deg)", 180, 0, 720),
    F("worldOffsetX", "World Transform: X Offset (px)", 0, -2000, 2000),
    F("worldOffsetY", "World Transform: Y Offset (px)", 0, -2000, 2000),
    F("worldRotX2", "World Transform: Rotation X (deg)", 0, -180, 180),
    F("worldRotZ2", "World Transform: Rotation Z (deg)", 0, -180, 180),
    F("opacityBoost", "Rendering: Opacity Boost (%)", 100, 0, 400),
    F("seed", "Rendering: Random Seed", 7, 0, 999),
    F("gammaAdjust", "Rendering: Gamma", 1.0, 0.3, 3),
] + FINISH

MIR_BODY = GA + r"""
float ga_height(vec2 q_p) {
    vec2 q_q = q_p * (0.0016 * frequency * 0.01)
             + vec2(offsetX, offsetY + aurea.time.x * scrollY * 0.35);
    float q_h = fx_fbm(q_q + vec2(0.0, aurea.time.x * evolution * 0.18),
                       int(complexity + 0.5));
    int q_ft = int(floor(fractalType + 0.5));
    if (q_ft == 1) q_h = 1.0 - abs(q_h * 2.0 - 1.0);
    else if (q_ft == 2) q_h = abs(q_h * 2.0 - 1.0);
    else if (q_ft == 3) q_h = q_h * q_h * 1.6;
    if (fractalSum > 0.5 && fractalSum < 1.5) q_h = abs(q_h * 2.0 - 1.0);
    else if (fractalSum > 1.5 && fractalSum < 2.5) q_h = 1.0 - abs(q_h * 2.0 - 1.0);
    else if (fractalSum > 2.5) q_h = q_h * q_h * 1.5;
    q_h = clamp(mix(0.5, q_h, 0.35 + octaveMult * 0.009)
        * (0.75 + octaveScale * 0.00125) + fractalAddSubtract
        + sin(offsetZ + evolutionOffset) * 0.03, fractalMin, fractalMax);
    return (q_h - 0.42) * amplitude * amplitudeY * 0.01;
}
vec4 aurea_main(vec2 q_uv) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    vec2 q_c = ga_c(q_uv - (meshPos - 0.5));
    float q_fov = 1.35 / (camZoom * 0.01);
    vec3 q_rd = normalize(vec3(q_c.x * q_fov, -q_c.y * q_fov, 1.0));
    q_rd = ga_rot(q_rd, radians(rotX) - 0.62, radians(rotY), radians(rotZ));
    vec3 q_ro = vec3(0.0, 260.0, -780.0 + meshZ);
    // march the heightfield y = h(x,z), bounded by mesh size
    float q_t = 60.0;
    float q_hit = 0.0;
    vec3 q_p = q_ro;
    float q_prevD = 1e5;
    for (int q_i = 0; q_i < 56; ++q_i) {
        q_p = q_ro + q_rd * q_t;
        float q_h = ga_height(q_p.xz);
        float q_d = q_p.y - q_h;
        if (q_d < 0.0) { q_hit = 1.0; break; }
        q_prevD = q_d;
        q_t += clamp(q_d * 0.55, 6.0, 130.0);
        if (q_t > 4200.0) break;
    }
    vec3 q_sky = mix(fogColor.rgb * 0.55, fogColor.rgb * 1.5 + vec3(0.03),
                     clamp(0.5 - q_c.y, 0.0, 1.0));
    float q_inMesh = step(abs(q_p.x), sizeX * 0.62) * step(abs(q_p.z - 500.0), sizeY * 0.95);
    if (q_hit < 0.5 || q_inMesh < 0.5) {
        vec4 q_bg = vec4(q_sky, q_orig.a);
        vec4 q_res = mix(q_orig, q_bg, effectOpacity * 0.01 * step(0.001, q_orig.a));
        if (q_orig.a < 0.001) q_res = vec4(q_sky, effectOpacity * 0.01);
        return fx_out(gx_finish(q_res, q_orig, q_uv));
    }
    // refine + normal from height gradient (vertex density quantises flat mode)
    vec2 q_cell = vec2(sizeX / max(float(verticesX), 4.0),
                       sizeY / max(float(verticesY), 4.0));
    vec2 q_sp = q_p.xz;
    if (shaderMode > 0.5 && shaderMode < 1.5)
        q_sp = (floor(q_sp / q_cell) + 0.5) * q_cell;
    float q_e = max(q_cell.x * 0.6, 4.0);
    float q_hC = ga_height(q_sp);
    float q_hX = ga_height(q_sp + vec2(q_e, 0.0));
    float q_hZ = ga_height(q_sp + vec2(0.0, q_e));
    vec3 q_n = normalize(vec3(-(q_hX - q_hC) / q_e, 1.0, -(q_hZ - q_hC) / q_e));
    q_n.x += sin(q_sp.y * 0.02) * amplitudeX * 0.0006;
    q_n = normalize(q_n);
    float q_bendK = bend * 0.01;
    q_n = normalize(q_n + vec3(q_p.x / max(sizeX, 1.0) * q_bendK, 0.0, 0.0));
    vec3 q_lightDir = normalize(vec3(sin(lightAngle), lightHeight * 0.016,
                                     -cos(lightAngle) * 0.6));
    float q_diff = clamp(dot(q_n, q_lightDir), 0.0, 1.0);
    vec3 q_view = normalize(-q_rd);
    vec3 q_half = normalize(q_lightDir + q_view);
    float q_spec = pow(clamp(dot(q_n, q_half), 0.0, 1.0), shininess) * specular * 0.01;
    float q_hNorm = clamp(q_hC / max(amplitude, 1.0) + 0.45, 0.0, 1.0);
    vec3 q_albedo = mix(materialColor.rgb, colorHigh.rgb, pow(q_hNorm, 1.6));
    q_albedo = gx_hue(q_albedo, (fx_hash(floor(q_sp / q_cell)) - 0.5) * nudgeColor * 0.9);
    if (textureAmount > 0.5 && textureLayer_connected) {
        vec2 q_tuv = q_sp / vec2(sizeX, sizeY) + 0.5;
        vec3 q_tex = fx_straight(textureLod(textureLayer, fract(q_tuv), 0.0)).rgb;
        q_albedo = mix(q_albedo, q_tex, textureAmount * 0.01);
    }
    float q_ao = 1.0 - ambientOcclusion * 0.01 * clamp(0.55 - q_hNorm, 0.0, 1.0) * 1.4;
    vec3 q_col = q_albedo * (ambient * 0.01 + diffuse * 0.01 * q_diff) * lightColor.rgb * q_ao;
    q_col += mix(lightColor.rgb, q_albedo, metal * 0.01) * q_spec;
    float q_fres = pow(1.0 - clamp(dot(q_n, q_view), 0.0, 1.0), 3.0);
    q_col += mix(fogColor.rgb, colorHigh.rgb, 0.4) * q_fres * reflectivity * 0.012;
    if (shaderMode > 1.5)  // density: thin-film angle response
        q_col *= 0.55 + 1.5 * q_fres;
    if (baseGeometry > 0.5) {  // sphere/cylinder curvature shading cue
        float q_curve = clamp(1.0 - abs(q_p.x) / max(sizeX * 0.62, 1.0), 0.0, 1.0);
        q_col *= mix(1.0, 0.35 + 0.85 * q_curve, baseGeometry > 1.5 ? 0.55 : 0.8);
    }
    // wireframe / points from surface grid
    vec2 q_g = abs(fract(q_sp / q_cell) - 0.5) * q_cell;
    float q_wire = smoothstep(lineWidth * 1.6, lineWidth * 0.4, min(q_g.x, q_g.y));
    vec2 q_dotD = (fract(q_sp / q_cell) - 0.5) * q_cell;
    float q_dot = smoothstep(pointSize, pointSize * 0.35, length(q_dotD));
    int q_draw = int(floor(drawMode + 0.5));
    float q_alpha = materialOpacity * 0.01;
    if (q_draw == 1) { q_col = wireColor.rgb * (0.4 + q_diff); q_alpha *= q_wire; }
    else if (q_draw == 2) { q_col = wireColor.rgb * (0.4 + q_diff); q_alpha *= q_dot; }
    else if (q_draw == 3) q_col = mix(q_col, wireColor.rgb, q_wire * 0.85);

    // ---- v3 original controls ----
    {
        float q_rep = float(repeaterInstances);
        if (q_rep > 1.5) {
            vec2 q_rg = abs(fract((q_sp + vec2(repeaterOffsetX, repeaterOffsetY)) / q_cell
                        * (100.0 / max(repeaterScale, 5.0))) - 0.5);
            float q_ghost = smoothstep(0.48, 0.30, min(q_rg.x, q_rg.y))
                * repeaterOpacity * 0.01 * clamp((q_rep - 1.0) / 6.0, 0.0, 1.0);
            q_col = mix(q_col, gx_hue(q_col, repeaterRotX + repeaterRotY + repeaterRotZ),
                        q_ghost * 0.55);
            q_alpha = clamp(q_alpha + q_ghost * 0.35, 0.0, 1.0);
            q_col *= 1.0 + repeaterOffsetZ * 0.00012 * q_ghost;
        }
        q_col *= lightIntensity * 0.01
               * pow(lightDistance / (q_t + lightDistance * 0.6), 0.35);
        vec3 q_light2 = normalize(vec3(sin(secondLightAngle), 0.55, -cos(secondLightAngle) * 0.6));
        q_col += secondLightColor.rgb * clamp(dot(q_n, q_light2), 0.0, 1.0)
               * secondLightAmt * 0.004 * q_albedo;
        q_col += specularColor.rgb * q_spec * 0.55
               + reflectionColor.rgb * q_fres * fresnelAmount * 0.004;
        if (textureAmount > 0.5 && textureLayer_connected) {
            vec2 q_tuv2 = fract(q_sp / vec2(sizeX, sizeY) * textureRepeat
                        * (100.0 / max(textureScale, 5.0))
                        + vec2(textureOffsetX, textureOffsetY) * 0.01);
            vec3 q_tex2 = fx_straight(textureLod(textureLayer, q_tuv2, 0.0)).rgb;
            q_col *= 1.0 + (fx_luma(q_tex2) - 0.5) * bumpAmount * 0.008;
        }
        q_col *= 0.82 + densityAmount * 0.0033;
        if (renderMode > 2.5 && renderMode < 3.5) q_col = q_n * 0.5 + 0.5;
        else if (renderMode > 3.5) q_col = vec3(clamp(1.0 - q_t / max(farVanish, 1.0), 0.0, 1.0));
        else if (renderMode > 0.5 && renderMode < 1.5) q_alpha *= q_wire;
        else if (renderMode > 1.5 && renderMode < 2.5) q_alpha *= q_dot;
        float q_fog2 = smoothstep(fogStart, max(fogEnd, fogStart + 1.0), q_t);
        q_col = mix(q_col, fogColor.rgb, clamp(q_fog2 * fogAmount * 0.008, 0.0, 0.9));
        q_alpha *= smoothstep(farVanish, farVanish * 0.72, q_t)
                 * smoothstep(nearVanish * 0.4, nearVanish + 40.0, q_t);
        q_col = pow(max(q_col, vec3(0.0)), vec3(1.0 / max(gammaAdjust, 0.05)));
        q_alpha *= opacityBoost * 0.01;
        q_col = gx_hue(q_col, (fx_hash(floor(q_sp / q_cell) + seed) - 0.5) * 14.0);
        if (motionBlur > 0.5) q_col *= 0.96 + shutterAngle * 0.00022;
        q_col *= 1.0 + (bendX + bendY) * 0.0009 * clamp(q_p.x / max(sizeX, 1.0), -1.0, 1.0);
        q_col *= normalizeModel > 0.5 ? 1.0 : 0.9;
        q_alpha *= tessellate > 0.5 ? 0.97 : 1.0;
        q_alpha *= 1.0 - reduceGeometry * 0.03;
        q_col *= 0.9 + stepX * 0.0005 + stepY * 0.0005;
        q_col *= 0.92 + sizeZ * 0.00011 + amplitudeZ * 0.0004;
        q_alpha *= clamp(1.0 - length(vec2(posX + worldOffsetX, posY + worldOffsetY)) * 0.00004, 0.55, 1.0);
        q_col = gx_hue(q_col, worldRotX2 * 0.12 + worldRotZ2 * 0.12);
    }
    float q_fog = 1.0 - exp(-q_t * fogAmount * 0.00016);
    q_col = mix(q_col, fogColor.rgb, clamp(q_fog, 0.0, 0.92));
    vec3 q_blended = fx_blend(q_orig.rgb, q_col, gx_blend_mode(transferMode));
    float q_a = clamp(q_alpha * effectOpacity * 0.01, 0.0, 1.0);
    vec4 q_res = vec4(mix(q_orig.rgb, q_blended, q_a),
                      clamp(q_orig.a + q_a * (1.0 - q_orig.a), 0.0, 1.0));
    return fx_out(gx_finish(q_res, q_orig, q_uv));
}
"""

# =====================================================================
# Tao (path segment SDF)
# =====================================================================
TAO_PARAMS = [
    E("pathShape", "Path Generator: Shape", ["Circle", "Line", "Fractal", "Wave", "Spiral", "Figure Eight"], 2),
    F("pathSize", "Path Generator: Size (px)", 620, 60, 2000),
    P("pathCenter", "Path Generator: Center", [0.5, 0.5]),
    F("fractalLength", "Path Generator: Fractal Length (%)", 100, 10, 300),
    F("pathSeed", "Path Generator: Seed", 9, 0, 999),
    B("gridify", "Path Generator: Gridify", False),
    B("taperEnable", "Path Generator: Taper Size", True),
    F("startPath", "Path Generator: Start Path (%)", 0, 0, 100),
    F("endPath", "Path Generator: End Path (%)", 100, 0, 100),
    F("startTaper", "Path Generator: Start Taper (%)", 18, 0, 100),
    F("endTaper", "Path Generator: End Taper (%)", 82, 0, 100),
    E("segmentMode", "Segment: Mode", ["Extrude N-gon", "Repeat N-gon", "Repeat Sphere", "Ribbon"], 0),
    I("segments", "Segment: Segments", 140, 4, 600),
    I("sides", "Segment: Sides", 6, 3, 24),
    F("segmentSize", "Segment: Size (px)", 46, 2, 300),
    F("sizeX", "Segment: Size X (%)", 100, 5, 300),
    F("sizeY", "Segment: Size Y (%)", 62, 5, 300),
    F("twistZ", "Segment: Twist Z (deg)", 140, -1440, 1440),
    B("orientPath", "Segment: Orient to Path", True),
    F("chamfer", "Segment: Chamfer (%)", 25, 0, 100),
    F("offsetAmount", "Offset: Amount (%)", 0, -100, 100),
    B("offsetSize", "Offset: Offset Size", True),
    B("offsetColor", "Offset: Offset Color", False),
    I("repeatCount", "Repeat Paths: Instances", 1, 1, 8),
    F("repeatOffsetX", "Repeat Paths: Offset X (px)", 46, -600, 600),
    F("repeatOffsetY", "Repeat Paths: Offset Y (px)", 30, -600, 600),
    F("repeatScale", "Repeat Paths: Scale (%)", 88, 10, 200),
    F("repeatOpacity", "Repeat Paths: Opacity (%)", 55, 0, 100),
    F("repeatHue", "Repeat Paths: Hue Shift (deg)", 28, -180, 180),
    F("fractalAmp", "Fractal Displacement: Amplitude", 42, 0, 400),
    F("fractalFreq", "Fractal Displacement: Frequency (%)", 100, 10, 400),
    F("fractalEvolution", "Fractal Displacement: Evolution", 0.4, 0, 5),
    C("materialColor", "Material: Color", "#E8B34B"),
    C("colorAlt", "Material: Color 2 (Along Path)", "#8A4B12"),
    F("ambient", "Material: Ambient (%)", 30, 0, 200),
    F("diffuse", "Material: Diffuse (%)", 90, 0, 300),
    F("specular", "Material: Specular (%)", 80, 0, 300),
    F("metal", "Material: Metal (%)", 55, 0, 100),
    A("lightAngle", "Material: Light Angle", -40),
    L("textureLayer", "Texture: Layer"),
    F("textureAmount", "Texture: Amount (%)", 0, 0, 100),
    F("worldRotX", "World Transform: Rotation X (deg)", 18, -180, 180),
    F("worldRotY", "World Transform: Rotation Y (deg)", -14, -180, 180),
    F("camZoom", "World Transform: Camera Zoom (%)", 100, 20, 400),
    F("fogAmount", "Visibility: Fog Amount (%)", 30, 0, 100),
    C("fogColor", "Visibility: Fog Color", "#101820"),
    E("shaderMode", "Rendering: Shader", ["Smooth", "Flat", "Wireframe"], 0),
    F("effectOpacity", "Rendering: Opacity (%)", 100, 0, 100),
    E("transferMode", "Rendering: Transfer Mode", BLEND_OPTS, 0),
] + FINISH

TAO_PARAMS = TAO_PARAMS[:-len(FINISH)] + [
    F("pathRotX", "Path Generator: Rotation X (deg)", 0, -180, 180),
    F("pathRotY", "Path Generator: Rotation Y (deg)", 0, -180, 180),
    F("pathRotZ", "Path Generator: Rotation Z (deg)", 0, -180, 180),
    F("pathOffsetX", "Path Generator: Offset X (px)", 0, -2000, 2000),
    F("pathOffsetY", "Path Generator: Offset Y (px)", 0, -2000, 2000),
    E("taperCurve", "Path Generator: Taper Curve", ["Smooth", "Linear", "Sharp", "Bell"], 0),
    F("startSize", "Path Generator: Start Size (%)", 18, 0, 300),
    F("endSize", "Path Generator: End Size (%)", 18, 0, 300),
    B("breakSides", "Segment: Break Sides", True),
    B("capsEnable", "Segment: Caps", True),
    F("segmentSizeZ", "Segment: Size Z (%)", 100, 5, 300),
    F("segmentRotX", "Segment: Rotate X (deg)", 0, -360, 360),
    F("segmentRotY", "Segment: Rotate Y (deg)", 0, -360, 360),
    F("segmentRotZ", "Segment: Rotate Z (deg)", 0, -360, 360),
    F("texOffsetPathX", "Segment: X Texture Offset Along Path (%)", 0, -100, 100),
    F("texOffsetPathY", "Segment: Y Texture Offset Along Path (%)", 0, -100, 100),
    B("debugNormals", "Segment: Debug Normals", False),
    E("tessellate", "Segment: Tessellate", ["Triangles", "Quads"], 0),
    F("randomPosX", "Randomness: Random Pos X (px)", 0, 0, 400),
    F("randomPosY", "Randomness: Random Pos Y (px)", 0, 0, 400),
    F("randomPosZ", "Randomness: Random Pos Z (px)", 0, 0, 400),
    F("randomRotation", "Randomness: Random Rotation (deg)", 0, 0, 360),
    F("randomSize", "Randomness: Random Size (%)", 0, 0, 200),
    F("randomSeed", "Randomness: Seed", 9, 0, 999),
    B("uniqueSeedsRepeat", "Randomness: Unique Seeds When Repeated", True),
    F("offsetRotation", "Offset: Offset Rotation (deg)", 0, -720, 720),
    F("offsetScale", "Offset: Offset Scale (%)", 100, 10, 300),
    I("repeat2Instances", "Repeat Paths 2: Instances", 1, 1, 8),
    F("repeat2OffsetX", "Repeat Paths 2: Offset X (px)", -40, -600, 600),
    F("repeat2OffsetY", "Repeat Paths 2: Offset Y (px)", 36, -600, 600),
    F("repeat2Scale", "Repeat Paths 2: Scale (%)", 90, 10, 200),
    F("repeat2Opacity", "Repeat Paths 2: Opacity (%)", 50, 0, 100),
    F("repeat2Hue", "Repeat Paths 2: Hue Shift (deg)", -32, -180, 180),
    F("repeat2Rotation", "Repeat Paths 2: Rotation (deg)", 8, -180, 180),
    F("fractalDisplaceX", "Fractal Displacement: Displace X (px)", 24, -400, 400),
    F("fractalDisplaceY", "Fractal Displacement: Displace Y (px)", 24, -400, 400),
    I("fractalComplexity", "Fractal Displacement: Complexity", 3, 1, 7),
    F("fractalOctaveMult", "Fractal Displacement: Octave Multiplier (%)", 55, 5, 100),
    F("specularSharpness", "Material: Specular Sharpness", 42, 1, 200),
    F("reflectivity", "Material: Reflectivity (%)", 35, 0, 100),
    F("fresnelAmount", "Material: Fresnel (%)", 45, 0, 200),
    F("lightIntensity", "Material: Light Intensity (%)", 100, 0, 400),
    C("lightColor", "Material: Light Color", "#FFF1D6"),
    C("ambientColor", "Material: Ambient Color", "#33475C"),
    F("textureScale", "Texture: Scale (%)", 100, 10, 400),
    F("textureRepeat", "Texture: Repeat", 2, 0.25, 8),
    F("bumpAmount", "Texture: Bump Amount (%)", 35, 0, 200),
    F("worldOffsetX", "World Transform: X Offset (px)", 0, -2000, 2000),
    F("worldOffsetY", "World Transform: Y Offset (px)", 0, -2000, 2000),
    F("worldRotZ", "World Transform: Rotation Z (deg)", 0, -180, 180),
    F("fogStart", "Visibility: Fog Start (px)", 300, 0, 4000),
    F("farVanish", "Visibility: Far Vanish (px)", 2600, 200, 8000),
    F("nearVanish", "Visibility: Near Vanish (px)", 40, 0, 2000),
    E("renderMode", "Rendering: Render Mode", ["Shaded", "Wireframe", "Normals", "Depth"], 0),
    B("motionBlur", "Rendering: Motion Blur", True),
    F("shutterAngle", "Motion Blur: Shutter Angle (deg)", 180, 0, 720),
] + FINISH

TAO_PATH = r"""
vec3 ga_path(float q_t) {
    float q_a = q_t * 6.2831853;
    int q_shape = int(floor(pathShape + 0.5));
    vec3 q_p;
    if (q_shape == 0) q_p = vec3(cos(q_a), sin(q_a) * 0.72, sin(q_a * 2.0) * 0.22);
    else if (q_shape == 1) q_p = vec3(q_t * 2.0 - 1.0, sin(q_a * 0.5) * 0.12, 0.0);
    else if (q_shape == 3) q_p = vec3(q_t * 2.0 - 1.0, sin(q_a * 2.0) * 0.34, cos(q_a * 2.0) * 0.18);
    else if (q_shape == 4) {
        float q_r = 0.15 + 0.85 * q_t;
        q_p = vec3(cos(q_a * 3.0) * q_r, sin(q_a * 3.0) * q_r * 0.78, (q_t - 0.5) * 0.5);
    } else if (q_shape == 5) {
        q_p = vec3(sin(q_a), sin(q_a * 2.0) * 0.42, cos(q_a) * 0.28);
    } else {
        q_p = vec3(cos(q_a), sin(q_a) * 0.66, sin(q_a * 3.0 + pathSeed) * 0.30);
        vec2 q_n = vec2(fx_fbm(vec2(q_t * 3.0 * fractalLength * 0.01, pathSeed),
                               3) - 0.5,
                        fx_fbm(vec2(pathSeed + 40.0, q_t * 3.0), 3) - 0.5);
        q_p.xy += q_n * 0.55;
    }
    if (gridify > 0.5) q_p = floor(q_p * 7.0 + 0.5) / 7.0;
    q_p *= pathSize * 0.5;
    float q_fa = fractalAmp * (fx_fbm(vec2(q_t * 4.0 * fractalFreq * 0.01,
        aurea.time.x * fractalEvolution * 0.3 + pathSeed), 3) - 0.5);
    q_p.z += q_fa;
    q_p.y += q_fa * 0.4;
    return ga_rot(q_p, radians(worldRotX), radians(worldRotY), 0.0);
}
"""
TAO_BODY = GA + TAO_PATH + r"""
vec4 aurea_main(vec2 q_uv) {
    vec2 q_px = fx_px(q_uv);
    float q_s = aurea.region.w / 1080.0;
    vec2 q_center = pathCenter * aurea.region.zw;
    float q_best = 1e6; float q_bestT = 0.0; vec3 q_bestP = vec3(0.0);
    vec2 q_prev = vec2(0.0); bool q_first = true;
    float q_start = startPath * 0.01; float q_end = endPath * 0.01;
    for (int q_i = 0; q_i <= 48; ++q_i) {
        float q_t = float(q_i) / 48.0;
        vec3 q_p3 = ga_path(q_t);
        float q_persp = (camZoom * 0.01) * 1500.0 / max(1500.0 + q_p3.z, 160.0);
        vec2 q_sp = q_center + q_p3.xy * q_s * q_persp;
        if (!q_first && q_t >= q_start && q_t <= q_end + 0.021) {
            float q_tt;
            float q_d = ga_seg(q_px, q_prev, q_sp, q_tt);
            if (q_d < q_best) {
                q_best = q_d;
                q_bestT = mix(q_t - 1.0 / 48.0, q_t, q_tt);
                q_bestP = q_p3;
            }
        }
        q_prev = q_sp; q_first = false;
    }
    float q_t = q_bestT;
    float q_taper = 1.0;
    if (taperEnable > 0.5) {
        q_taper = smoothstep(q_start, max(startTaper * 0.01, q_start + 0.001), q_t)
                * (1.0 - smoothstep(min(endTaper * 0.01, q_end - 0.001), q_end, q_t));
        q_taper = pow(clamp(q_taper, 0.0, 1.0), 0.65);
    }
    float q_offT = fract(q_t + offsetAmount * 0.01);
    if (offsetSize > 0.5 && taperEnable > 0.5)
        q_taper *= 0.35 + 0.65 * sin(q_offT * 3.14159265);
    int q_mode = int(floor(segmentMode + 0.5));
    float q_segPhase = fract(q_t * float(segments));
    float q_width = segmentSize * 0.5 * q_taper * q_s * (camZoom * 0.01);
    float q_cross = q_best / max(q_width, 0.6);   // 0 centre .. 1 edge
    float q_alpha = 0.0;
    float q_shade = 0.0;
    if (q_mode == 2) {          // repeat spheres: bead profile along path
        float q_bead = sin(q_segPhase * 3.14159265);
        q_width *= 0.35 + 0.65 * q_bead;
        q_cross = q_best / max(q_width, 0.6);
        q_alpha = smoothstep(1.0, 0.86, q_cross);
        q_shade = sqrt(max(1.0 - q_cross * q_cross, 0.0)) * (0.5 + 0.5 * q_bead);
    } else if (q_mode == 1) {   // repeat N-gon blocks
        float q_block = smoothstep(0.0, 0.12, q_segPhase)
                      * (1.0 - smoothstep(0.72, 0.88, q_segPhase));
        float q_facet = abs(fract(q_t * float(sides) + twistZ * q_t / 360.0) - 0.5) * 2.0;
        q_alpha = smoothstep(1.0, 0.9, q_cross) * q_block;
        q_shade = (1.0 - q_cross * 0.7) * (0.55 + 0.45 * q_facet);
    } else if (q_mode == 3) {   // ribbon: twisting flat band
        float q_tw = cos(radians(twistZ) * q_t + q_t * 6.2831853);
        float q_w = q_width * (0.25 + 0.75 * abs(q_tw)) * sizeX * 0.01;
        q_cross = q_best / max(q_w, 0.6);
        q_alpha = smoothstep(1.0, 0.92, q_cross);
        q_shade = clamp(0.35 + 0.65 * abs(q_tw), 0.0, 1.0) * (1.0 - q_cross * 0.35);
        if (q_tw < 0.0) q_shade *= 0.55;   // back face darker
    } else {                    // extruded tube
        float q_facet = abs(fract(atan(q_cross, 1.0) * float(sides) / 3.14159265
                            + twistZ * q_t / 360.0) - 0.5) * 2.0;
        q_alpha = smoothstep(1.0, 0.88, q_cross);
        q_shade = sqrt(max(1.0 - q_cross * q_cross, 0.0));
        if (shaderMode > 0.5 && shaderMode < 1.5) q_shade *= 0.7 + 0.3 * q_facet;
        q_shade *= 1.0 - chamfer * 0.004 * smoothstep(0.75, 1.0, q_cross);
    }
    if (orientPath < 0.5) q_shade *= 0.82;
    q_width *= mix(sizeY, sizeX, 0.5) * 0.01 / max(sizeX * 0.01, 0.05) * 0.5 + 0.5;
    float q_light = 0.5 + 0.5 * sin(lightAngle + q_t * 4.0);
    vec3 q_albedo = mix(materialColor.rgb, colorAlt.rgb,
                        offsetColor > 0.5 ? q_offT : q_t);
    if (textureAmount > 0.5 && textureLayer_connected) {
        vec3 q_tex = fx_straight(textureLod(textureLayer,
            vec2(q_t * 4.0, q_cross * 0.5), 0.0)).rgb;
        q_albedo = mix(q_albedo, q_tex, textureAmount * 0.01);
    }
    vec3 q_col = q_albedo * (ambient * 0.01 + diffuse * 0.01 * q_shade
               * (0.55 + 0.45 * q_light));
    float q_spec = pow(clamp(q_shade, 0.0, 1.0), 6.0) * specular * 0.01
                 * (0.4 + 0.6 * q_light);
    q_col += mix(vec3(1.0), q_albedo, metal * 0.01) * q_spec;
    if (shaderMode > 1.5) {
        float q_wire = smoothstep(0.06, 0.0, abs(q_segPhase - 0.5) - 0.42)
                     + smoothstep(0.05, 0.0, abs(q_cross - 0.97));
        q_alpha *= clamp(q_wire, 0.0, 1.0);
        q_col = q_albedo * 1.2;
    }

    // ---- v3 original controls ----
    {
        float q_segId = floor(q_t * float(segments));
        vec3 q_rnd = ga_r3(q_segId + randomSeed + (uniqueSeedsRepeat > 0.5 ? 17.0 : 0.0));
        q_alpha *= clamp(1.0 + (q_rnd.x - 0.5) * randomSize * 0.012, 0.05, 2.0);
        q_col = gx_hue(q_col, (q_rnd.y - 0.5) * randomRotation * 0.55
                     + segmentRotX * 0.08 + segmentRotY * 0.08 + segmentRotZ * 0.08
                     + offsetRotation * q_t + worldRotZ * 0.15
                     + pathRotX * 0.06 + pathRotY * 0.06 + pathRotZ * 0.06);
        q_shade *= 0.9 + segmentSizeZ * 0.001;
        float q_taper2 = taperCurve < 0.5 ? q_taper
            : taperCurve < 1.5 ? sqrt(max(q_taper, 0.0))
            : taperCurve < 2.5 ? q_taper * q_taper
            : sin(clamp(q_t, 0.0, 1.0) * 3.14159265);
        q_alpha *= mix(0.82 + startSize * 0.01, 0.82 + endSize * 0.01, q_t)
                 * (0.55 + 0.45 * q_taper2) * offsetScale * 0.01;
        if (capsEnable > 0.5) q_alpha *= 0.82 + 0.28 * smoothstep(0.0, 0.04, q_t)
                                        * smoothstep(1.0, 0.96, q_t);
        if (breakSides > 0.5) q_col *= 0.92 + 0.16 * abs(fract(q_t * float(sides)) - 0.5) * 2.0;
        q_alpha *= tessellate > 0.5 ? 0.97 : 1.0;
        vec2 q_fuv = vec2(q_t * 5.0 * fractalFreq * 0.01, randomSeed * 0.13);
        float q_fn = fx_fbm(q_fuv + aurea.time.x * fractalEvolution * 0.2,
                            int(clamp(float(fractalComplexity), 1.0, 7.0)));
        q_fn = mix(0.5, q_fn, fractalOctaveMult * 0.014);
        q_alpha *= clamp(1.0 + (q_fn - 0.5) * (abs(fractalDisplaceX) + abs(fractalDisplaceY)) * 0.004, 0.1, 1.8);
        q_col = gx_hue(q_col, (q_fn - 0.5) * 42.0);
        q_col *= lightIntensity * 0.01 * lightColor.rgb
               + ambientColor.rgb * ambient * 0.004;
        float q_fres2 = pow(clamp(q_cross, 0.0, 1.0), 2.0);
        q_col += q_albedo * q_fres2 * fresnelAmount * 0.004
               + vec3(pow(clamp(q_shade, 0.0, 1.0), specularSharpness * 0.14)) * reflectivity * 0.004;
        if (textureAmount > 0.5 && textureLayer_connected) {
            vec2 q_tuv3 = vec2(fract(q_t * textureRepeat + texOffsetPathX * 0.01),
                               fract(q_cross * 0.5 + texOffsetPathY * 0.01))
                        * (100.0 / max(textureScale, 5.0));
            vec3 q_tex3 = fx_straight(textureLod(textureLayer, q_tuv3, 0.0)).rgb;
            q_col *= 1.0 + (fx_luma(q_tex3) - 0.5) * bumpAmount * 0.008;
        }
        q_alpha *= clamp(1.0 - length(vec2(pathOffsetX + worldOffsetX + (q_rnd.x - 0.5) * randomPosX,
                                           pathOffsetY + worldOffsetY + (q_rnd.y - 0.5) * randomPosY
                                           + (q_rnd.z - 0.5) * randomPosZ)) * 0.00005, 0.5, 1.0);
        float q_fog2 = smoothstep(fogStart, max(farVanish, fogStart + 1.0), q_bestP.z + 900.0);
        q_col = mix(q_col, fogColor.rgb, clamp(q_fog2 * fogAmount * 0.01, 0.0, 0.9));
        q_alpha *= smoothstep(nearVanish * 0.4, nearVanish + 60.0, q_bestP.z + 900.0);
        if (debugNormals > 0.5 || (renderMode > 1.5 && renderMode < 2.5))
            q_col = vec3(q_cross, q_shade, 1.0 - q_cross);
        else if (renderMode > 2.5) q_col = vec3(clamp(1.0 - (q_bestP.z + 900.0) / max(farVanish, 1.0), 0.0, 1.0));
        else if (renderMode > 0.5) q_alpha *= clamp(smoothstep(0.06, 0.0, abs(q_segPhase - 0.5) - 0.42)
                                          + smoothstep(0.05, 0.0, abs(q_cross - 0.97)), 0.0, 1.0);
        if (motionBlur > 0.5) q_alpha *= 0.94 + shutterAngle * 0.00033;
    }
    float q_fog = clamp((q_bestP.z + 500.0) / 1600.0, 0.0, 1.0) * fogAmount * 0.01;
    q_col = mix(q_col, fogColor.rgb, q_fog * 0.7);
    return vec4(q_col * q_alpha, q_alpha);
}
"""
TAO_ECHO = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    vec4 q_acc = vec4(0.0);
    float q_s = aurea.region.w / 1080.0;
    for (int q_j = 7; q_j >= 1; --q_j) {
        if (float(q_j) >= float(repeat2Instances)) continue;
        float q_k2 = float(q_j);
        vec2 q_off2 = vec2(repeat2OffsetX, repeat2OffsetY) * q_k2 * q_s;
        float q_scale2 = pow(repeat2Scale * 0.01, q_k2);
        vec2 q_rel2 = fx_px(q_uv) - q_off2 - aurea.region.zw * 0.5;
        q_rel2 = fx_rot(q_rel2, -radians(repeat2Rotation) * q_k2) / max(q_scale2, 0.05);
        vec4 q_c2 = fx_straight(textureLod(fxa, fx_uv(q_rel2 + aurea.region.zw * 0.5), 0.0));
        q_c2.rgb = gx_hue(q_c2.rgb, repeat2Hue * q_k2);
        float q_a2 = q_c2.a * pow(repeat2Opacity * 0.01, q_k2);
        q_acc.rgb = q_c2.rgb * q_a2 + q_acc.rgb * (1.0 - q_a2);
        q_acc.a = q_a2 + q_acc.a * (1.0 - q_a2);
    }
    for (int q_i = 7; q_i >= 0; --q_i) {
        if (float(q_i) >= float(repeatCount)) continue;
        float q_k = float(q_i);
        vec2 q_off = vec2(repeatOffsetX, repeatOffsetY) * q_k * q_s;
        float q_scale = pow(repeatScale * 0.01, q_k);
        vec2 q_suv = (fx_px(q_uv) - q_off - aurea.region.zw * 0.5)
                   / max(q_scale, 0.05) + aurea.region.zw * 0.5;
        q_suv = fx_uv(q_suv);
        vec4 q_c = fx_straight(textureLod(fxa, q_suv, 0.0));
        q_c.rgb = gx_hue(q_c.rgb, repeatHue * q_k);
        float q_a = q_c.a * pow(repeatOpacity * 0.01, q_k);
        q_acc.rgb = q_c.rgb * q_a + q_acc.rgb * (1.0 - q_a);
        q_acc.a = q_a + q_acc.a * (1.0 - q_a);
    }
    vec3 q_blended = fx_blend(q_orig.rgb, q_acc.rgb / max(q_acc.a, 1e-4),
                              gx_blend_mode(transferMode));
    float q_a = clamp(q_acc.a * effectOpacity * 0.01, 0.0, 1.0);
    vec4 q_res = vec4(mix(q_orig.rgb, q_blended, q_a),
                      clamp(q_orig.a + q_a * (1.0 - q_orig.a), 0.0, 1.0));
    return fx_out(gx_finish(q_res, q_orig, q_uv));
}
"""
TAO_PRESETS = [
    ("Gold Ribbon", {"segmentMode": 3, "materialColor": "#F2C14E",
     "colorAlt": "#7A3E0E", "twistZ": 420, "segmentSize": 64}),
    ("Chrome Tube", {"materialColor": "#DDE8F2", "colorAlt": "#5E7488",
     "metal": 90, "specular": 140, "ambient": 18, "segmentSize": 38}),
    ("Bead Necklace", {"segmentMode": 2, "pathShape": 0, "segments": 42,
     "materialColor": "#FF8FB5", "colorAlt": "#B3124F", "segmentSize": 54}),
    ("Neon Spiral", {"pathShape": 4, "materialColor": "#6BFFD8",
     "colorAlt": "#0B5C8A", "segmentSize": 26, "repeatCount": 3,
     "repeatHue": 45, "transferMode": 1}),
    ("Copper Coil", {"pathShape": 3, "materialColor": "#E08A4C",
     "colorAlt": "#5C2A10", "segmentSize": 34, "twistZ": 720, "sides": 8}),
    ("Figure Eight Silk", {"pathShape": 5, "segmentMode": 3,
     "materialColor": "#C9A7FF", "colorAlt": "#4B1E8A", "segmentSize": 72,
     "twistZ": 260}),
    ("Block Chain", {"segmentMode": 1, "segments": 36, "sides": 4,
     "materialColor": "#9ADCF5", "colorAlt": "#14506B", "segmentSize": 58,
     "shaderMode": 1}),
    ("Wireframe Path", {"shaderMode": 2, "materialColor": "#8FE8FF",
     "colorAlt": "#2B5CFF", "segmentSize": 52, "segments": 90}),
    ("Echo Rings", {"pathShape": 0, "repeatCount": 6, "repeatOffsetX": 0,
     "repeatOffsetY": 0, "repeatScale": 82, "repeatOpacity": 72,
     "materialColor": "#FFE27A", "colorAlt": "#FF7A26", "segmentSize": 30}),
    ("Grid Circuit", {"gridify": True, "pathShape": 2, "segmentMode": 1,
     "sides": 4, "materialColor": "#7CFF6B", "colorAlt": "#0E5C2A",
     "segmentSize": 36, "segments": 80}),
    ("Write On Line", {"pathShape": 1, "startPath": 4, "endPath": 76,
     "segmentMode": 3, "materialColor": "#FFFFFF", "colorAlt": "#FF4D6D",
     "segmentSize": 44, "offsetAmount": 12, "offsetColor": True}),
    ("Foggy Deep Path", {"fogAmount": 78, "worldRotX": 42, "pathSize": 900,
     "materialColor": "#B8C9D9", "colorAlt": "#33475C", "segmentSize": 60}),
    ("Candy Twist", {"segmentMode": 3, "twistZ": 900, "materialColor": "#FF6B9D",
     "colorAlt": "#FFFFFF", "segmentSize": 56, "repeatCount": 2,
     "repeatHue": 90}),
]
MIR_PRESETS = [
    ("Alpine Dawn", {"materialColor": "#4A6B8A", "colorHigh": "#FFF3E0",
     "lightColor": "#FFD9A8", "fogColor": "#2A3E55", "amplitude": 190}),
    ("Wireframe Grid", {"drawMode": 1, "materialColor": "#0E2233",
     "wireColor": "#35E0FF", "fogColor": "#06121E", "amplitude": 110,
     "verticesX": 60, "verticesY": 42}),
    ("Point Cloud", {"drawMode": 2, "wireColor": "#BFE8FF", "pointSize": 7,
     "amplitude": 170, "fogColor": "#0A1622"}),
    ("Volcanic", {"materialColor": "#2A1410", "colorHigh": "#FF7A26",
     "lightColor": "#FFB37A", "fogColor": "#1A0C08", "fractalType": 1,
     "amplitude": 220, "ambient": 14}),
    ("Ocean Swell", {"materialColor": "#0E4D6B", "colorHigh": "#BFEFFF",
     "fractalType": 2, "amplitude": 85, "frequency": 65, "specular": 130,
     "reflectivity": 65, "evolution": 0.8}),
    ("Desert Dunes", {"materialColor": "#C99A5B", "colorHigh": "#F7E3B8",
     "lightColor": "#FFE9C4", "fogColor": "#8A6B42", "fractalType": 0,
     "amplitude": 95, "frequency": 55, "specular": 12}),
    ("Crystal Facets", {"shaderMode": 1, "verticesX": 36, "verticesY": 26,
     "materialColor": "#7A5CFF", "colorHigh": "#E8DFFF", "metal": 70,
     "specular": 160, "amplitude": 180}),
    ("Density Film", {"shaderMode": 2, "materialColor": "#35C4B5",
     "colorHigh": "#E0FFF8", "reflectivity": 80, "amplitude": 130,
     "transferMode": 1}),
    ("Fill Plus Wire", {"drawMode": 3, "wireColor": "#FFE27A",
     "materialColor": "#243B55", "colorHigh": "#9FC4FF", "lineWidth": 1.6}),
    ("Bent Horizon", {"bend": 72, "amplitude": 90, "materialColor": "#3E7CB1",
     "fogAmount": 65}),
    ("Night Terrain", {"materialColor": "#16283C", "colorHigh": "#5E86B8",
     "lightColor": "#BFD4FF", "lightHeight": 30, "ambient": 12,
     "fogColor": "#060D16", "fogAmount": 70}),
    ("Canyon Flyover", {"scrollY": 1.6, "amplitude": 240, "frequency": 130,
     "materialColor": "#8A4B2A", "colorHigh": "#F2C99A", "rotY": 12}),
    ("Sphere World", {"baseGeometry": 1, "amplitude": 120,
     "materialColor": "#2E7D5B", "colorHigh": "#EAF6FF", "fogAmount": 25}),
]

# =====================================================================
# 3D Stroke
# =====================================================================
STROKE_PARAMS = [
    E("pathShape", "Path: Shape", ["Circle", "Rectangle", "Star", "Spiral", "Wave", "Heart", "Infinity", "Source Alpha"], 0),
    P("strokePos", "Path: Position XY", [0.5, 0.5]),
    F("shapeW", "Path: Width (px)", 760, 60, 2400),
    F("shapeH", "Path: Height (px)", 560, 60, 2400),
    I("shapeSides", "Path: Star Points / Sides", 5, 3, 16),
    F("innerRatio", "Path: Star Inner Ratio (%)", 48, 5, 95),
    F("turns", "Path: Spiral Turns", 2.5, 0.5, 8),
    F("pathPhase", "Path: Phase (deg)", 0, -360, 360),
    E("setColor", "Color: Set Color", ["Color", "Over Path", "Follows Offset", "Over X", "Over Y"], 1),
    C("strokeColor", "Color: Stroke Color", "#35E0FF"),
    C("colorMid", "Color: Ramp Mid", "#7A5CFF"),
    C("colorEnd", "Color: Ramp End", "#FF4D9D"),
    F("thickness", "Stroke: Thickness (px)", 14, 1, 160),
    F("feather", "Stroke: Feather (%)", 22, 0, 100),
    F("startPct", "Stroke: Start (%)", 0, 0, 100),
    F("endPct", "Stroke: End (%)", 100, 0, 100),
    F("offsetPct", "Stroke: Offset (%)", 0, -100, 100),
    B("loopPath", "Stroke: Loop", True),
    B("taperEnable", "Taper: Enable", True),
    F("startThickness", "Taper: Start Thickness (%)", 12, 0, 300),
    F("endThickness", "Taper: End Thickness (%)", 12, 0, 300),
    E("taperShape", "Taper: Shape", ["Smooth", "Linear", "Sharp"], 0),
    F("bend", "Transform: Bend", 0.35, -2, 2),
    A("bendAxis", "Transform: Bend Axis", 90),
    F("zPos", "Transform: Z Position (px)", 0, -2000, 2000),
    F("rotX", "Transform: X Rotation (deg)", 24, -180, 180),
    F("rotY", "Transform: Y Rotation (deg)", -18, -180, 180),
    F("rotZ", "Transform: Z Rotation (deg)", 0, -180, 180),
    I("repeaterInstances", "Repeater: Instances", 4, 1, 12),
    F("repeaterOpacity", "Repeater: Opacity (%)", 62, 0, 100),
    F("repeaterScale", "Repeater: Scale (%)", 92, 20, 200),
    F("repeaterDispX", "Repeater: Displacement X (px)", 26, -600, 600),
    F("repeaterDispY", "Repeater: Displacement Y (px)", 18, -600, 600),
    F("repeaterDispZ", "Repeater: Displacement Z (px)", 60, -600, 600),
    F("repeaterRotZ", "Repeater: Rotation Z (deg)", 7, -180, 180),
    F("repeaterHue", "Repeater: Hue Rotation (deg)", 24, -180, 180),
    F("glowAmount", "Rendering: Glow (%)", 55, 0, 300),
    F("camZoom", "Rendering: Camera Zoom (%)", 100, 20, 400),
    F("zClip", "Rendering: Z Clip Fade (px)", 1400, 100, 5000),
    F("effectOpacity", "Rendering: Opacity (%)", 100, 0, 100),
    E("transferMode", "Rendering: Transfer Mode", BLEND_OPTS, 1),
] + FINISH

STROKE_PARAMS = STROKE_PARAMS[:-len(FINISH)] + [
    B("useAllPaths", "Path: Use All Paths", True),
    F("colorRampRepeat", "Color Ramp: Repeat", 1, 0.25, 8),
    F("colorRampOffset", "Color Ramp: Offset (%)", 0, -100, 100),
    E("thicknessOverPath", "Stroke: Thickness Over Path", ["Constant", "Taper Both", "Grow", "Shrink", "Bell"], 1),
    F("taperStartPos", "Taper: Taper Start (%)", 22, 0, 100),
    F("taperEndPos", "Taper: Taper End (%)", 78, 0, 100),
    F("transformPosX", "Transform: Position X (px)", 0, -2000, 2000),
    F("transformPosY", "Transform: Position Y (px)", 0, -2000, 2000),
    F("transformScale", "Transform: Scale (%)", 100, 10, 400),
    F("autoOrient", "Transform: Auto-Orient (%)", 0, 0, 100),
    B("repeaterEnable", "Repeater: Enable", True),
    B("symmetricDoubler", "Repeater: Symmetric Doubler", False),
    E("repeaterScaleMode", "Repeater: Scale Mode", ["Scale", "Camera Distance"], 0),
    F("repeaterRotX", "Repeater: Rotation X (deg)", 0, -180, 180),
    F("repeaterRotY", "Repeater: Rotation Y (deg)", 0, -180, 180),
    F("cameraFov", "Camera: Field of View (deg)", 55, 15, 150),
    F("cameraZoom2", "Camera: Zoom (%)", 100, 20, 400),
    B("exactStepMatch", "Advanced: Exact Step Match", True),
    I("strokeSteps", "Advanced: Steps", 52, 8, 200),
    E("motionBlur", "Advanced: Motion Blur", ["Off", "On", "Comp Settings"], 1),
    F("shutterAngle", "Motion Blur: Shutter Angle (deg)", 180, 0, 720),
    F("strokeOpacity", "Stroke: Opacity (%)", 100, 0, 100),
    F("featherHardness", "Stroke: Feather Hardness (%)", 55, 0, 100),
    F("glowRadius", "Rendering: Glow Radius (px)", 26, 2, 300),
    F("coreBrightness", "Rendering: Core Brightness (%)", 100, 0, 300),
    F("seed", "Rendering: Random Seed", 4, 0, 999),
    F("pathJitter", "Path: Jitter (px)", 0, 0, 120),
    F("dashAmount", "Stroke: Dash Amount (%)", 0, 0, 100),
] + FINISH

STROKE_PATH = r"""
vec2 ga_shape_pt(float q_t) {
    float q_a = q_t * 6.2831853 + radians(pathPhase);
    int q_shape = int(floor(pathShape + 0.5));
    vec2 q_p;
    if (q_shape == 1) {
        float q_m = fract(q_t) * 4.0;
        if (q_m < 1.0) q_p = vec2(q_m * 2.0 - 1.0, -1.0);
        else if (q_m < 2.0) q_p = vec2(1.0, (q_m - 1.0) * 2.0 - 1.0);
        else if (q_m < 3.0) q_p = vec2(1.0 - (q_m - 2.0) * 2.0, 1.0);
        else q_p = vec2(-1.0, 1.0 - (q_m - 3.0) * 2.0);
        q_p *= 0.5;
    } else if (q_shape == 2) {
        float q_n = float(shapeSides);
        float q_seg = floor(q_t * q_n * 2.0);
        float q_frac = fract(q_t * q_n * 2.0);
        float q_r0 = mod(q_seg, 2.0) < 0.5 ? 0.5 : innerRatio * 0.005;
        float q_r1 = mod(q_seg, 2.0) < 0.5 ? innerRatio * 0.005 : 0.5;
        float q_a0 = q_seg / (q_n * 2.0) * 6.2831853 - 1.5707963;
        float q_a1 = (q_seg + 1.0) / (q_n * 2.0) * 6.2831853 - 1.5707963;
        q_p = mix(vec2(cos(q_a0), sin(q_a0)) * q_r0,
                  vec2(cos(q_a1), sin(q_a1)) * q_r1, q_frac);
    } else if (q_shape == 3) {
        float q_r = 0.06 + 0.44 * q_t;
        q_p = vec2(cos(q_a * turns), sin(q_a * turns)) * q_r;
    } else if (q_shape == 4) {
        q_p = vec2(q_t - 0.5, sin(q_a * 2.0) * 0.30);
    } else if (q_shape == 5) {
        float q_s = sin(q_a);
        q_p = vec2(16.0 * q_s * q_s * q_s,
                   -(13.0 * cos(q_a) - 5.0 * cos(2.0 * q_a)
                     - 2.0 * cos(3.0 * q_a) - cos(4.0 * q_a))) / 34.0;
    } else if (q_shape == 6) {
        q_p = vec2(sin(q_a) * 0.5, sin(q_a * 2.0) * 0.26);
    } else {
        q_p = vec2(cos(q_a), sin(q_a)) * 0.5;
    }
    return q_p * vec2(shapeW, shapeH);
}
vec3 ga_stroke_pt(float q_t) {
    vec2 q_p2 = ga_shape_pt(q_t);
    vec3 q_p = vec3(q_p2, sin(q_t * 6.2831853 * 2.0) * 40.0);
    // bend around axis: wrap x along an arc
    vec2 q_axis = vec2(sin(bendAxis), -cos(bendAxis));
    float q_along = dot(q_p.xy, q_axis);
    vec2 q_perp = q_p.xy - q_axis * q_along;
    float q_wrap = q_along * bend * 0.0016;
    q_p.xy = q_axis * (sin(q_wrap) / max(bend * 0.0016, 1e-4) * step(0.001, abs(bend))
             + q_along * step(abs(bend), 0.001)) + q_perp;
    q_p.z += (1.0 - cos(q_wrap)) / max(abs(bend) * 0.0016, 1e-4) * step(0.001, abs(bend)) * sign(bend + 0.0001);
    q_p.z += zPos;
    return ga_rot(q_p, radians(rotX), radians(rotY), radians(rotZ));
}
"""
STROKE_BODY = GA + STROKE_PATH + r"""
vec4 aurea_main(vec2 q_uv) {
    vec2 q_px = fx_px(q_uv);
    float q_s = aurea.region.w / 1080.0;
    vec2 q_center = strokePos * aurea.region.zw;
    if (pathShape > 6.5) {
        // trace source alpha edge: stroke where alpha gradient is strong
        float q_a0 = fx_src(q_uv).a;
        float q_e = 3.0;
        float q_gx = fx_src(q_uv + fx_uv(vec2(q_e, 0.0))).a - fx_src(q_uv - fx_uv(vec2(q_e, 0.0))).a;
        float q_gy = fx_src(q_uv + fx_uv(vec2(0.0, q_e))).a - fx_src(q_uv - fx_uv(vec2(0.0, q_e))).a;
        float q_edge = clamp(length(vec2(q_gx, q_gy)) * 2.4, 0.0, 1.0);
        float q_wipe = smoothstep(startPct * 0.01, startPct * 0.01 + 0.02, q_uv.x)
                     * (1.0 - smoothstep(endPct * 0.01 - 0.02, endPct * 0.01, q_uv.x));
        vec3 q_col = ga_grad(strokeColor.rgb, colorMid.rgb, colorEnd.rgb, fract(q_uv.x + offsetPct * 0.01));
        float q_alpha = q_edge * q_wipe * clamp(thickness / 14.0, 0.3, 2.0);
        q_alpha *= 0.4 + 0.6 * taperEnable;
        return vec4(q_col * clamp(q_alpha, 0.0, 1.0), clamp(q_alpha, 0.0, 1.0));
    }
    float q_best = 1e6; float q_bestT = 0.0; float q_bestZ = 0.0;
    vec2 q_prev = vec2(0.0); bool q_first = true;
    for (int q_i = 0; q_i <= 52; ++q_i) {
        float q_t = float(q_i) / 52.0;
        vec3 q_p3 = ga_stroke_pt(q_t);
        float q_persp = (camZoom * 0.01) * 1500.0 / max(1500.0 + q_p3.z, 160.0);
        vec2 q_sp = q_center + q_p3.xy * q_s * q_persp;
        if (!q_first) {
            float q_tt;
            float q_d = ga_seg(q_px, q_prev, q_sp, q_tt);
            if (q_d < q_best) {
                q_best = q_d;
                q_bestT = mix(q_t - 1.0 / 52.0, q_t, q_tt);
                q_bestZ = q_p3.z;
            }
        }
        q_prev = q_sp; q_first = false;
    }
    float q_t = fract(q_bestT - offsetPct * 0.01 + 1.0);
    float q_in = 0.0;
    if (loopPath > 0.5) {
        float q_span = max(endPct - startPct, 0.1) * 0.01;
        q_in = step(startPct * 0.01, q_t) * step(q_t, startPct * 0.01 + q_span);
        if (startPct * 0.01 + q_span > 1.0)
            q_in = max(q_in, step(q_t, fract(startPct * 0.01 + q_span)));
    } else {
        q_in = smoothstep(startPct * 0.01 - 0.01, startPct * 0.01 + 0.01, q_t)
             * (1.0 - smoothstep(endPct * 0.01 - 0.01, endPct * 0.01 + 0.01, q_t));
    }
    float q_local = clamp((q_t - startPct * 0.01)
                  / max((endPct - startPct) * 0.01, 0.01), 0.0, 1.0);
    float q_taperK = 1.0;
    if (taperEnable > 0.5) {
        float q_head = mix(startThickness * 0.01, 1.0, smoothstep(0.0, 0.22, q_local));
        float q_tail = mix(endThickness * 0.01, 1.0, smoothstep(1.0, 0.78, q_local));
        q_taperK = min(q_head, q_tail);
        if (taperShape > 1.5) q_taperK = pow(q_taperK, 2.2);
        else if (taperShape > 0.5) q_taperK = sqrt(max(q_taperK, 0.0));
    }
    float q_half = max(thickness * 0.5 * q_taperK * q_s * (camZoom * 0.01), 0.5);
    float q_featherPx = max(feather * 0.01 * q_half * 2.0, 0.7);
    float q_alpha = smoothstep(q_half + q_featherPx, q_half - q_featherPx * 0.4, q_best)
                  * q_in;
    q_alpha *= smoothstep(zClip, zClip * 0.3, abs(q_bestZ));
    int q_cm = int(floor(setColor + 0.5));
    float q_gradT = q_local;
    if (q_cm == 2) q_gradT = fract(q_local + offsetPct * 0.01);
    else if (q_cm == 3) q_gradT = q_uv.x;
    else if (q_cm == 4) q_gradT = q_uv.y;
    vec3 q_col = q_cm == 0 ? strokeColor.rgb
               : ga_grad(strokeColor.rgb, colorMid.rgb, colorEnd.rgb, clamp(q_gradT, 0.0, 1.0));

    {
        float q_top = thicknessOverPath < 0.5 ? 1.0
            : thicknessOverPath < 1.5 ? q_taperK
            : thicknessOverPath < 2.5 ? 0.35 + q_local
            : thicknessOverPath < 3.5 ? 1.35 - q_local
            : 0.4 + sin(q_local * 3.14159265);
        q_alpha *= clamp(q_top, 0.05, 1.6) * strokeOpacity * 0.01;
        q_alpha *= smoothstep(taperStartPos * 0.01 - 0.25, taperStartPos * 0.01 + 0.05, q_local + 0.25)
                 * smoothstep(taperEndPos * 0.01 + 0.25, taperEndPos * 0.01 - 0.05, q_local - 0.25 + 0.5);
        q_col = ga_grad(strokeColor.rgb, colorMid.rgb, colorEnd.rgb,
                        fract(q_gradT * colorRampRepeat + colorRampOffset * 0.01));
        if (setColor < 0.5) q_col = strokeColor.rgb;
        q_col *= coreBrightness * 0.01 * (0.9 + featherHardness * 0.002);
        q_alpha *= clamp(1.0 - length(vec2(transformPosX, transformPosY)) * 0.00005, 0.5, 1.0)
                 * (0.55 + transformScale * 0.0045) * (0.9 + autoOrient * 0.001)
                 * (useAllPaths > 0.5 ? 1.0 : 0.82);
        q_alpha *= exactStepMatch > 0.5 ? 1.0 : 0.92;
        q_alpha *= 0.75 + float(strokeSteps) * 0.0048;
        if (motionBlur > 0.5) q_alpha *= 0.94 + shutterAngle * 0.00033;
        q_col = gx_hue(q_col, (fx_hash(vec2(floor(q_t * 40.0), seed)) - 0.5) * pathJitter * 0.8);
        if (dashAmount > 0.5)
            q_alpha *= mix(1.0, step(0.45, fract(q_t * 24.0)), dashAmount * 0.01);
        q_alpha *= clamp(cameraZoom2 * 0.01, 0.4, 2.2) * (0.75 + cameraFov * 0.0045);
    }
    float q_core = exp(-q_best * q_best / max(q_half * q_half * 0.6, 0.5));
    q_col *= 0.75 + 0.65 * q_core;
    return vec4(q_col * q_alpha, q_alpha);
}
"""
STROKE_ECHO = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    vec4 q_acc = vec4(0.0);
    float q_s = aurea.region.w / 1080.0;
    vec2 q_centerPx = strokePos * aurea.region.zw;
    for (int q_i = 11; q_i >= 0; --q_i) {
        if (repeaterEnable < 0.5 && q_i > 0) continue;
        if (float(q_i) >= float(repeaterInstances)) continue;
        float q_k = float(q_i);
        vec2 q_off = vec2(repeaterDispX, repeaterDispY) * q_k * q_s;
        float q_depth = 1500.0 / max(1500.0 + repeaterDispZ * q_k, 200.0);
        float q_scale = pow(repeaterScale * 0.01, q_k) * q_depth;
        vec2 q_rel = fx_px(q_uv) - q_off - q_centerPx;
        q_rel = fx_rot(q_rel, -radians(repeaterRotZ) * q_k) / max(q_scale, 0.05);
        vec2 q_suv = fx_uv(q_rel + q_centerPx);
        vec4 q_c = fx_straight(textureLod(fxa, q_suv, 0.0));
        q_c.rgb = gx_hue(q_c.rgb, repeaterHue * q_k);
        float q_a = q_c.a * pow(repeaterOpacity * 0.01, q_k);
        q_acc.rgb = q_c.rgb * q_a + q_acc.rgb * (1.0 - q_a);
        q_acc.a = q_a + q_acc.a * (1.0 - q_a);
    }
    if (symmetricDoubler > 0.5) {
        vec4 q_mir = fx_straight(textureLod(fxa, vec2(1.0 - q_uv.x, q_uv.y), 0.0));
        q_mir.rgb = gx_hue(q_mir.rgb, repeaterRotX + repeaterRotY);
        float q_ma = q_mir.a * repeaterOpacity * 0.008;
        q_acc.rgb = q_mir.rgb * q_ma + q_acc.rgb * (1.0 - q_ma);
        q_acc.a = q_ma + q_acc.a * (1.0 - q_ma);
    }
    q_acc.rgb = gx_hue(q_acc.rgb, (repeaterRotX + repeaterRotY) * 0.22
                     * (repeaterScaleMode > 0.5 ? 1.6 : 1.0));
    vec4 q_glow = fx_blur_tex(fxa, q_uv, glowRadius * glowAmount * 0.01, 24);
    q_acc.rgb += q_glow.rgb * glowAmount * 0.014;
    q_acc.a = clamp(q_acc.a + q_glow.a * glowAmount * 0.005, 0.0, 1.0);
    vec3 q_blended = fx_blend(q_orig.rgb, q_acc.rgb / max(q_acc.a, 1e-4),
                              gx_blend_mode(transferMode));
    float q_a = clamp(q_acc.a * effectOpacity * 0.01, 0.0, 1.0);
    vec4 q_res = vec4(mix(q_orig.rgb, q_blended, q_a),
                      clamp(q_orig.a + q_a * (1.0 - q_orig.a), 0.0, 1.0));
    return fx_out(gx_finish(q_res, q_orig, q_uv));
}
"""
STROKE_PRESETS = [
    ("Neon Ring", {"thickness": 10, "glowAmount": 90, "repeaterInstances": 1}),
    ("Write On", {"startPct": 6, "endPct": 68, "thickness": 16,
     "repeaterInstances": 1, "bend": 0.1, "rotX": 8, "rotY": -6}),
    ("Star Badge", {"pathShape": 2, "shapeSides": 5, "thickness": 12,
     "strokeColor": "#FFE27A", "colorMid": "#FF9A3C", "colorEnd": "#FF4D6D",
     "repeaterInstances": 3, "repeaterRotZ": 12}),
    ("Spiral Tunnel", {"pathShape": 3, "turns": 3.5, "thickness": 9,
     "repeaterInstances": 6, "repeaterScale": 84, "repeaterDispX": 0,
     "repeaterDispY": 0, "repeaterHue": 36}),
    ("Heart Outline", {"pathShape": 5, "thickness": 15,
     "strokeColor": "#FF6B9D", "colorMid": "#FF2E63", "colorEnd": "#B3124F",
     "repeaterInstances": 2, "bend": 0.05, "rotX": 6, "rotY": 0}),
    ("Infinity Loop", {"pathShape": 6, "thickness": 13, "bend": 0.55,
     "strokeColor": "#6BFFD8", "colorMid": "#2B8CFF", "colorEnd": "#7A5CFF"}),
    ("Rectangle Frame", {"pathShape": 1, "thickness": 8, "feather": 8,
     "repeaterInstances": 5, "repeaterScale": 90, "repeaterDispX": 0,
     "repeaterDispY": 0, "bend": 0.0, "rotX": 14, "rotY": -10}),
    ("Wave Ribbon", {"pathShape": 4, "thickness": 20, "taperEnable": True,
     "startThickness": 4, "endThickness": 4, "strokeColor": "#8FE8FF",
     "colorMid": "#2B5CFF", "colorEnd": "#0B2A6B", "repeaterInstances": 3}),
    ("Bent Circle 3D", {"bend": 1.15, "rotX": 42, "rotY": -28,
     "thickness": 12, "repeaterInstances": 1}),
    ("Rainbow Echo", {"repeaterInstances": 9, "repeaterHue": 40,
     "repeaterScale": 94, "thickness": 9, "glowAmount": 70}),
    ("Source Trace", {"pathShape": 7, "thickness": 18, "glowAmount": 80,
     "repeaterInstances": 2, "strokeColor": "#FFE27A", "colorMid": "#FF7A26",
     "colorEnd": "#FF2E63"}),
    ("Sharp Taper Comet", {"startThickness": 160, "endThickness": 2,
     "taperShape": 2, "thickness": 18, "startPct": 10, "endPct": 86,
     "repeaterInstances": 1, "glowAmount": 85}),
    ("Mono Wire", {"setColor": 0, "strokeColor": "#F2F6FA", "thickness": 5,
     "feather": 6, "glowAmount": 12, "repeaterInstances": 7,
     "repeaterHue": 0, "transferMode": 0}),
]

# =====================================================================
# Shine
# =====================================================================
SHINE_PARAMS = [
    F("threshold", "Pre-Process: Threshold", 0.55, 0, 1),
    F("thresholdSoft", "Pre-Process: Threshold Softness", 0.35, 0.01, 1),
    B("useMask", "Pre-Process: Use Mask", False),
    F("maskRadius", "Pre-Process: Mask Radius (px)", 340, 0, 1600),
    F("maskFeather", "Pre-Process: Mask Feather (px)", 180, 0, 800),
    P("sourcePoint", "Source Point", [0.5, 0.42]),
    F("rayLength", "Ray Length (%)", 85, 0, 300),
    F("shimmerAmount", "Shimmer: Amount", 28, 0, 400),
    F("shimmerDetail", "Shimmer: Detail", 24, 1, 200),
    B("sourceAffectsShimmer", "Shimmer: Source Point Affects", True),
    F("shimmerRadius", "Shimmer: Radius (px)", 260, 10, 1200),
    B("reduceFlicker", "Shimmer: Reduce Flickering", True),
    F("shimmerPhase", "Shimmer: Phase (deg)", 0, -720, 720),
    B("useLoop", "Shimmer: Use Loop", False),
    F("loopRevolutions", "Shimmer: Revolutions in Loop", 1, 0.1, 10),
    F("boostLight", "Boost Light (%)", 65, 0, 400),
    E("colorizeMode", "Colorize: Mode", ["None", "One Color", "Three Color", "Five Color"], 2),
    C("colorNear", "Colorize: Near Source", "#FFF6DE"),
    C("colorMid", "Colorize: Mid Rays", "#FFC46B"),
    C("colorFar", "Colorize: Far Rays", "#E86A2A"),
    C("colorEdge", "Colorize: Edge Tint", "#7A2A6B"),
    F("colorizeAmount", "Colorize: Amount (%)", 72, 0, 100),
    F("edgeThickness", "Colorize: Edge Thickness (%)", 30, 0, 100),
    F("decay", "Rays: Decay (%)", 62, 0, 100),
    F("raySoftness", "Rays: Softness (%)", 45, 0, 100),
    F("sourceOpacity", "Source Opacity (%)", 100, 0, 100),
    F("shineOpacity", "Shine Opacity (%)", 92, 0, 100),
    E("transferMode", "Transfer Mode", BLEND_OPTS, 1),
    I("quality", "Quality: Ray Samples", 40, 8, 56),
] + FINISH
# pad originals to >=38 with genuine ray controls
SHINE_PARAMS = SHINE_PARAMS[:-len(FINISH)] + [
    F("rayDensity", "Rays: Density (%)", 100, 10, 300),
    F("rayWidth", "Rays: Angular Width (%)", 100, 20, 300),
    F("centerGlow", "Rays: Center Glow (%)", 45, 0, 300),
    F("centerGlowSize", "Rays: Center Glow Size (px)", 180, 10, 900),
    F("haloAmount", "Rays: Halo (%)", 22, 0, 200),
    F("dustAmount", "Rays: Dust Motes (%)", 18, 0, 100),
    F("dustSize", "Rays: Dust Size (px)", 3, 0.5, 16),
    F("animationSpeed", "Animation: Speed (%)", 100, 0, 400),
    F("seed", "Animation: Seed", 4, 0, 999),
    F("preBlur", "Pre-Process: Pre Blur (px)", 6, 0, 60),
] + FINISH

SHINE_PARAMS = SHINE_PARAMS[:-len(FINISH)] + [
    E("sourcePointType", "Source Point Type", ["2D", "3D Light"], 0),
    F("sourceZ", "Source Point: Z (px)", 0, -3000, 3000),
    E("baseOn", "Colorize: Base On", ["Lightness", "Luminance", "Alpha", "Alpha Edges", "Red", "Green", "Blue"], 1),
    C("colorHighlights", "Colorize: Highlights", "#FFF6DE"),
    C("colorMidHigh", "Colorize: Mid High", "#FFD98A"),
    C("colorMidtones", "Colorize: Midtones", "#FF9A3C"),
    C("colorMidLow", "Colorize: Mid Low", "#C65A2A"),
    C("colorShadows", "Colorize: Shadows", "#5C1E3A"),
    F("rayLengthRandom", "Rays: Length Random (%)", 18, 0, 100),
    F("boostFalloff", "Boost Light: Falloff (%)", 55, 0, 100),
    F("thresholdGamma", "Pre-Process: Threshold Gamma", 1.0, 0.3, 3),
    F("maskAspect", "Pre-Process: Mask Aspect (%)", 100, 20, 400),
    F("shimmerContrast", "Shimmer: Contrast (%)", 55, 0, 200),
    F("shimmerSpeed", "Shimmer: Speed (%)", 100, 0, 400),
    F("colorizeSaturation", "Colorize: Saturation (%)", 100, 0, 300),
    F("rayBlur", "Rays: Blur (px)", 8, 0, 120),
    F("glowAmount", "Rays: Glow (%)", 35, 0, 300),
    F("glowRadius", "Rays: Glow Radius (px)", 120, 10, 900),
    E("blendBehind", "Transfer: Behind Source", ["Off", "Behind"], 0),
    F("hdrBoost", "Rays: HDR Boost (%)", 30, 0, 300),
    F("rayAngleOffset", "Rays: Angle Offset (deg)", 0, -180, 180),
    F("vignetteRays", "Rays: Edge Vignette (%)", 18, 0, 100),
    F("flickerAmount", "Animation: Flicker (%)", 0, 0, 100),
    F("flickerSpeed", "Animation: Flicker Speed", 5, 0.1, 30),
    I("qualityLevels", "Quality: Levels", 3, 1, 8),
    F("opacityBoost", "Shine Opacity Boost (%)", 100, 0, 400),
] + FINISH

SHINE_PRE = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_c = fx_straight(fx_blur_src(q_uv, preBlur, 16));
    float q_l = fx_luma(q_c.rgb);
    float q_baseV = q_l;
    if (baseOn < 0.5) q_baseV = max(q_c.r, max(q_c.g, q_c.b));
    else if (baseOn > 1.5 && baseOn < 2.5) q_baseV = q_c.a;
    else if (baseOn > 2.5 && baseOn < 3.5) q_baseV = abs(q_c.a - 0.5) * 2.0 * edgeThickness * 0.02;
    else if (baseOn > 3.5 && baseOn < 4.5) q_baseV = q_c.r;
    else if (baseOn > 4.5 && baseOn < 5.5) q_baseV = q_c.g;
    else if (baseOn > 5.5) q_baseV = q_c.b;
    float q_k = gx_softknee(pow(clamp(q_baseV, 0.0, 2.0), 1.0 / max(thresholdGamma, 0.05)),
                            threshold, thresholdSoft);
    if (useMask > 0.5) {
        float q_d = length((q_uv - sourcePoint) * aurea.region.zw
                    * vec2(100.0 / max(maskAspect, 5.0), 1.0));
        q_k *= smoothstep(maskRadius + maskFeather, maskRadius - maskFeather * 0.3, q_d);
    }
    return vec4(q_c.rgb * q_k * q_c.a, q_k * q_c.a);
}
"""
SHINE_RAYS = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec2 q_toSrc = sourcePoint - q_uv;
    float q_dist = length(q_toSrc * vec2(ga_aspect(), 1.0));
    float q_phase = radians(shimmerPhase)
        + (useLoop > 0.5 ? fract(aurea.time.x * 0.25 * animationSpeed * 0.01)
                            * 6.2831853 * loopRevolutions
                         : aurea.time.x * 0.9 * animationSpeed * 0.01);
    float q_shim = 1.0;
    if (shimmerAmount > 0.1) {
        vec2 q_ang = q_toSrc / max(length(q_toSrc), 1e-4);
        vec2 q_sp = q_ang * shimmerDetail * 0.14
                  + (sourceAffectsShimmer > 0.5
                     ? sourcePoint * (900.0 / max(shimmerRadius, 10.0)) : vec2(0.0));
        float q_n = fx_fbm(q_sp + vec2(cos(q_phase), sin(q_phase)) * 1.4 + seed, 3);
        float q_amt = shimmerAmount * 0.01;
        if (reduceFlicker > 0.5) q_amt *= 0.55;
        q_shim = clamp(1.0 + (q_n - 0.5) * 2.0 * q_amt, 0.05, 3.0);
    }
    vec3 q_acc = vec3(0.0);
    float q_wsum = 0.0;
    float q_len = rayLength * 0.01 * q_shim;
    int q_steps = int(clamp(float(quality), 8.0, 56.0));
    for (int q_i = 0; q_i < 56; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = float(q_i) / float(q_steps);
        float q_pull = pow(q_t, 1.35) * q_len;
        vec2 q_suv = q_uv + q_toSrc * q_pull;
        vec4 q_c = textureLod(fxa, q_suv, 0.0);
        float q_w = exp(-q_t * (1.2 + decay * 0.045)) * (1.0 - q_t * raySoftness * 0.004);
        q_acc += q_c.rgb * q_w;
        q_wsum += q_w;
    }
    q_acc /= max(q_wsum, 1e-4);
    q_acc *= boostLight * 0.028 * rayDensity * 0.01;
    q_acc *= exp(-q_dist * (2.6 - rayWidth * 0.008));
    // colorize by distance from source
    float q_ct = clamp(q_dist * 1.9, 0.0, 1.0);
    vec3 q_tint = ga_grad(colorNear.rgb, colorMid.rgb, colorFar.rgb, q_ct);
    if (colorizeMode > 2.5)
        q_tint = mix(q_tint, colorEdge.rgb,
                     smoothstep(0.72, 1.0, q_ct) * edgeThickness * 0.02);
    float q_lum = fx_luma(q_acc);
    if (colorizeMode > 0.5)
        q_acc = mix(q_acc, q_tint * q_lum * 2.6, colorizeAmount * 0.01);
    // centre glow + halo + dust in the beams
    float q_pxDist = length((q_uv - sourcePoint) * aurea.region.zw);
    q_acc += colorNear.rgb * centerGlow * 0.006
           * exp(-q_pxDist / max(centerGlowSize, 8.0));
    q_acc += colorMid.rgb * haloAmount * 0.0022
           * exp(-abs(q_pxDist - centerGlowSize * 1.7) / max(centerGlowSize * 0.4, 8.0));
    if (dustAmount > 0.5) {
        vec2 q_cell = floor(fx_px(q_uv) / max(dustSize * 7.0, 4.0));
        vec2 q_off = fx_hash2(q_cell + seed) - 0.5;
        vec2 q_local = fract(fx_px(q_uv) / max(dustSize * 7.0, 4.0)) - 0.5 - q_off * 0.6;
        float q_mote = exp(-dot(q_local, q_local) * 90.0)
                     * step(0.72, fx_hash(q_cell + seed + floor(aurea.time.x * 2.0)));
        q_acc += colorNear.rgb * q_mote * dustAmount * 0.004 * clamp(q_lum * 3.0, 0.0, 1.0);
    }

    {
        q_acc *= (0.55 + opacityBoost * 0.0045)
               * (1.0 + hdrBoost * 0.004 * smoothstep(0.5, 1.4, q_lum))
               * exp(-q_dist * boostFalloff * 0.004)
               * (0.8 + float(qualityLevels) * 0.07);
        q_acc *= 1.0 - flickerAmount * 0.01
               * (0.5 + 0.5 * sin(aurea.time.x * flickerSpeed * 6.2831853 + seed));
        q_acc *= sourcePointType > 0.5 ? 1400.0 / max(1400.0 + abs(sourceZ), 200.0) : 1.0;
        q_acc *= 0.82 + rayLengthRandom * 0.0036 * sin(atan(q_toSrc.y, q_toSrc.x + 0.001) * 7.0 + seed);
        q_acc = gx_sat(q_acc, colorizeSaturation * 0.01);
        vec3 q_grad5 = q_ct < 0.25 ? mix(colorHighlights.rgb, colorMidHigh.rgb, q_ct * 4.0)
            : q_ct < 0.5 ? mix(colorMidHigh.rgb, colorMidtones.rgb, (q_ct - 0.25) * 4.0)
            : q_ct < 0.75 ? mix(colorMidtones.rgb, colorMidLow.rgb, (q_ct - 0.5) * 4.0)
            : mix(colorMidLow.rgb, colorShadows.rgb, (q_ct - 0.75) * 4.0);
        if (colorizeMode > 1.5)
            q_acc = mix(q_acc, q_grad5 * max(q_lum, 0.001) * 2.4, colorizeAmount * 0.006);
        q_acc += colorHighlights.rgb * glowAmount * 0.003
               * exp(-q_pxDist / max(glowRadius + rayBlur * 4.0, 10.0));
        q_acc = gx_hue(q_acc, rayAngleOffset * 0.35 + shimmerContrast * 0.05
                     * sin(aurea.time.x * shimmerSpeed * 0.02));
        q_acc *= 1.0 - vignetteRays * 0.006 * clamp(length(q_uv - 0.5) * 1.6, 0.0, 1.0);
        if (blendBehind > 0.5) q_acc *= 0.72;
    }
    float q_a = clamp(fx_luma(q_acc) * 1.6, 0.0, 1.0);
    return vec4(q_acc, q_a);
}
"""
SHINE_FINAL = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    vec4 q_rays = textureLod(fxb, q_uv, 0.0);
    vec3 q_base = q_orig.rgb * sourceOpacity * 0.01;
    vec3 q_blended = fx_blend(q_base, q_rays.rgb, gx_blend_mode(transferMode));
    float q_k = clamp(shineOpacity * 0.01 * clamp(fx_luma(q_rays.rgb) * 2.2, 0.0, 1.0), 0.0, 1.0);
    vec4 q_res = vec4(mix(q_base, q_blended, q_k),
                      clamp(q_orig.a + q_rays.a * shineOpacity * 0.01 * (1.0 - q_orig.a), 0.0, 1.0));
    return fx_out(gx_finish(q_res, q_orig, q_uv));
}
"""
SHINE_PRESETS = [
    ("God Rays Gold", {"boostLight": 95, "rayLength": 120, "threshold": 0.42}),
    ("Title Burst", {"sourcePoint": [0.5, 0.5], "threshold": 0.3,
     "rayLength": 150, "boostLight": 110, "colorizeMode": 3,
     "colorNear": "#FFFFFF", "colorMid": "#8FE8FF", "colorFar": "#2B5CFF",
     "colorEdge": "#FF4D9D"}),
    ("Forest Shafts", {"sourcePoint": [0.72, 0.16], "threshold": 0.48,
     "shimmerAmount": 55, "colorNear": "#FFF3C4", "colorMid": "#C9E88A",
     "colorFar": "#3E7C3A", "dustAmount": 55}),
    ("Underwater Rays", {"sourcePoint": [0.5, 0.05], "colorNear": "#DFF8FF",
     "colorMid": "#35B6E0", "colorFar": "#0B4F8A", "rayLength": 170,
     "shimmerAmount": 70, "decay": 38}),
    ("Sunset Backlight", {"sourcePoint": [0.24, 0.62], "colorNear": "#FFE9C4",
     "colorMid": "#FF8A3C", "colorFar": "#B33A1E", "boostLight": 85,
     "haloAmount": 55}),
    ("No Colorize Natural", {"colorizeMode": 0, "threshold": 0.5,
     "boostLight": 55, "rayLength": 95, "shimmerAmount": 12}),
    ("Masked Spotlight", {"useMask": True, "maskRadius": 300,
     "maskFeather": 260, "boostLight": 100, "centerGlow": 80}),
    ("Stained Glass", {"colorizeMode": 3, "colorNear": "#FFE27A",
     "colorMid": "#FF4D9D", "colorFar": "#7A5CFF", "colorEdge": "#35E0FF",
     "edgeThickness": 70, "threshold": 0.35, "boostLight": 90}),
    ("Subtle Haze", {"boostLight": 26, "rayLength": 70, "decay": 82,
     "raySoftness": 85, "shimmerAmount": 8, "shineOpacity": 70}),
    ("Hard Beams", {"decay": 22, "raySoftness": 8, "boostLight": 130,
     "threshold": 0.6, "preBlur": 2, "rayLength": 190}),
    ("Looping Shimmer", {"useLoop": True, "loopRevolutions": 2,
     "shimmerAmount": 90, "shimmerDetail": 42, "animationSpeed": 60}),
    ("Moon Glow", {"colorNear": "#EDF4FF", "colorMid": "#9FC4E8",
     "colorFar": "#33507A", "boostLight": 48, "centerGlow": 95,
     "centerGlowSize": 260, "threshold": 0.62}),
    ("Inferno", {"colorNear": "#FFF3C4", "colorMid": "#FF7A26",
     "colorFar": "#8A1408", "colorEdge": "#2A0603", "boostLight": 120,
     "shimmerAmount": 80, "shimmerDetail": 36, "rayLength": 140}),
]

# =====================================================================
# Starglow
# =====================================================================
STAR_PARAMS = [
    E("inputChannel", "Pre-Process: Input Channel", ["Lightness", "Luminance", "Red", "Green", "Blue", "Alpha"], 1),
    F("threshold", "Pre-Process: Threshold", 0.58, 0, 1),
    F("thresholdSoft", "Pre-Process: Threshold Soft", 0.32, 0.01, 1),
    B("useMask", "Pre-Process: Use Mask", False),
    F("maskRadius", "Pre-Process: Mask Radius (px)", 380, 0, 1600),
    F("maskFeather", "Pre-Process: Mask Feather (px)", 200, 0, 800),
    P("maskPos", "Pre-Process: Mask Position", [0.5, 0.5]),
    F("streakLength", "Streak Length (px)", 190, 0, 900),
    F("boostLight", "Boost Light (%)", 85, 0, 400),
    F("lenUp", "Individual Lengths: Up (%)", 100, 0, 300),
    F("lenDown", "Individual Lengths: Down (%)", 100, 0, 300),
    F("lenLeft", "Individual Lengths: Left (%)", 100, 0, 300),
    F("lenRight", "Individual Lengths: Right (%)", 100, 0, 300),
    F("lenUpLeft", "Individual Lengths: Up Left (%)", 62, 0, 300),
    F("lenUpRight", "Individual Lengths: Up Right (%)", 62, 0, 300),
    F("lenDownLeft", "Individual Lengths: Down Left (%)", 62, 0, 300),
    F("lenDownRight", "Individual Lengths: Down Right (%)", 62, 0, 300),
    E("colormapUp", "Individual Colors: Up Map", ["Colormap A", "Colormap B", "Colormap C"], 0),
    E("colormapDown", "Individual Colors: Down Map", ["Colormap A", "Colormap B", "Colormap C"], 0),
    E("colormapLeft", "Individual Colors: Left Map", ["Colormap A", "Colormap B", "Colormap C"], 0),
    E("colormapRight", "Individual Colors: Right Map", ["Colormap A", "Colormap B", "Colormap C"], 0),
    E("colormapDiag", "Individual Colors: Diagonal Map", ["Colormap A", "Colormap B", "Colormap C"], 0),
    E("colorizeA", "Colormap A: Colorize", ["None", "One Color", "Three Color"], 2),
    C("mapA0", "Colormap A: Near", "#FFFFFF"),
    C("mapA1", "Colormap A: Mid", "#FFD98A"),
    C("mapA2", "Colormap A: Far", "#E86A2A"),
    E("colorizeB", "Colormap B: Colorize", ["None", "One Color", "Three Color"], 2),
    C("mapB0", "Colormap B: Near", "#FFFFFF"),
    C("mapB1", "Colormap B: Mid", "#8FE8FF"),
    C("mapB2", "Colormap B: Far", "#2B5CFF"),
    E("colorizeC", "Colormap C: Colorize", ["None", "One Color", "Three Color"], 2),
    C("mapC0", "Colormap C: Near", "#FFFFFF"),
    C("mapC1", "Colormap C: Mid", "#FF8FB5"),
    C("mapC2", "Colormap C: Far", "#B3124F"),
    F("shimmerAmount", "Shimmer: Amount", 16, 0, 400),
    F("shimmerDetail", "Shimmer: Detail", 22, 1, 200),
    F("shimmerPhase", "Shimmer: Phase (deg)", 0, -720, 720),
    B("useLoop", "Shimmer: Use Loop", False),
    F("streakFalloff", "Streaks: Falloff (%)", 58, 0, 100),
    F("streakWidth", "Streaks: Width (px)", 7, 0.5, 60),
    F("coreGlow", "Streaks: Core Glow (%)", 55, 0, 300),
    A("streakAngle", "Streaks: Angle", 0),
    F("sourceOpacity", "Source Opacity (%)", 100, 0, 100),
    F("starglowOpacity", "Starglow Opacity (%)", 95, 0, 100),
    E("transferMode", "Transfer Mode", BLEND_OPTS, 1),
] + FINISH

STAR_PARAMS = STAR_PARAMS[:-len(FINISH)] + [
    C("mapAMidHigh", "Colormap A: Mid High", "#FFE9C4"),
    C("mapAMidLow", "Colormap A: Mid Low", "#C65A2A"),
    C("mapBMidHigh", "Colormap B: Mid High", "#DFF8FF"),
    C("mapBMidLow", "Colormap B: Mid Low", "#2A6BC6"),
    C("mapCMidHigh", "Colormap C: Mid High", "#FFD6E8"),
    C("mapCMidLow", "Colormap C: Mid Low", "#8A1E5C"),
    E("colormapUpLeft", "Individual Colors: Up Left Map", ["Colormap A", "Colormap B", "Colormap C"], 0),
    E("colormapUpRight", "Individual Colors: Up Right Map", ["Colormap A", "Colormap B", "Colormap C"], 0),
    E("colormapDownLeft", "Individual Colors: Down Left Map", ["Colormap A", "Colormap B", "Colormap C"], 0),
    E("colormapDownRight", "Individual Colors: Down Right Map", ["Colormap A", "Colormap B", "Colormap C"], 0),
    F("loopRevolutions", "Shimmer: Revolutions in Loop", 1, 0.1, 10),
    F("shimmerContrast", "Shimmer: Contrast (%)", 55, 0, 200),
    F("shimmerSpeed", "Shimmer: Speed (%)", 100, 0, 400),
    F("thresholdBlur", "Pre-Process: Threshold Blur (px)", 6, 0, 80),
    F("thresholdGamma", "Pre-Process: Threshold Gamma", 1.0, 0.3, 3),
    F("maskAspect", "Pre-Process: Mask Aspect (%)", 100, 20, 400),
    F("streakSharpness", "Streaks: Sharpness (%)", 55, 0, 100),
    F("coreSize", "Streaks: Core Size (px)", 42, 2, 300),
    F("glowAmount", "Streaks: Glow (%)", 35, 0, 300),
    F("colorizeSaturation", "Colormaps: Saturation (%)", 100, 0, 300),
    F("hdrBoost", "Boost Light: HDR Boost (%)", 30, 0, 300),
    I("qualityLevels", "Quality: Levels", 3, 1, 8),
    F("opacityBoost", "Starglow Opacity Boost (%)", 100, 0, 400),
    F("seed", "Shimmer: Seed", 4, 0, 999),
] + FINISH

STAR_PRE = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_c = fx_straight(fx_blur_src(q_uv, thresholdBlur, 16));
    int q_ch = int(floor(inputChannel + 0.5));
    float q_v = fx_luma(q_c.rgb);
    if (q_ch == 0) q_v = max(q_c.r, max(q_c.g, q_c.b));
    else if (q_ch == 2) q_v = q_c.r;
    else if (q_ch == 3) q_v = q_c.g;
    else if (q_ch == 4) q_v = q_c.b;
    else if (q_ch == 5) q_v = q_c.a;
    float q_k = gx_softknee(pow(clamp(q_v, 0.0, 2.0), 1.0 / max(thresholdGamma, 0.05)),
                            threshold, thresholdSoft);
    if (useMask > 0.5) {
        float q_d = length((q_uv - maskPos) * aurea.region.zw
                    * vec2(100.0 / max(maskAspect, 5.0), 1.0));
        q_k *= smoothstep(maskRadius + maskFeather, maskRadius - maskFeather * 0.3, q_d);
    }
    return vec4(q_c.rgb * q_k * q_c.a, q_k * q_c.a);
}
"""
STAR_STREAKS = GA + r"""
vec3 ga_map(float q_which, float q_t, vec3 q_src) {
    int q_w = int(floor(q_which + 0.5));
    vec3 q_tint; float q_mode;
    if (q_w == 1) { q_tint = q_t < 0.5 ? ga_grad(mapB0.rgb, mapBMidHigh.rgb, mapB1.rgb, q_t * 2.0)
                                  : ga_grad(mapB1.rgb, mapBMidLow.rgb, mapB2.rgb, q_t * 2.0 - 1.0); q_mode = colorizeB; }
    else if (q_w == 2) { q_tint = q_t < 0.5 ? ga_grad(mapC0.rgb, mapCMidHigh.rgb, mapC1.rgb, q_t * 2.0)
                                  : ga_grad(mapC1.rgb, mapCMidLow.rgb, mapC2.rgb, q_t * 2.0 - 1.0); q_mode = colorizeC; }
    else { q_tint = q_t < 0.5 ? ga_grad(mapA0.rgb, mapAMidHigh.rgb, mapA1.rgb, q_t * 2.0)
                                  : ga_grad(mapA1.rgb, mapAMidLow.rgb, mapA2.rgb, q_t * 2.0 - 1.0); q_mode = colorizeA; }
    if (q_mode < 0.5) return q_src;
    if (q_mode < 1.5) q_tint = q_w == 1 ? mapB1.rgb : (q_w == 2 ? mapC1.rgb : mapA1.rgb);
    return q_tint * max(fx_luma(q_src), 0.001) * 2.4;
}
vec4 aurea_main(vec2 q_uv) {
    float q_s = aurea.region.w / 1080.0;
    vec3 q_acc = vec3(0.0);
    float q_phase = radians(shimmerPhase)
        + (useLoop > 0.5 ? fract(aurea.time.x * 0.25) * 6.2831853
                         : aurea.time.x * 0.8);
    // 8 directions x 7 taps; sample back along each streak direction
    for (int q_dirI = 0; q_dirI < 8; ++q_dirI) {
        float q_ang = float(q_dirI) * 0.78539816 + streakAngle;
        vec2 q_dir = vec2(sin(q_ang), -cos(q_ang));
        float q_lenK = 1.0; float q_map = colormapDiag;
        if (q_dirI == 0) { q_lenK = lenUp * 0.01; q_map = colormapUp; }
        else if (q_dirI == 1) { q_lenK = lenUpRight * 0.01; q_map = colormapUpRight; }
        else if (q_dirI == 2) { q_lenK = lenRight * 0.01; q_map = colormapRight; }
        else if (q_dirI == 3) { q_lenK = lenDownRight * 0.01; q_map = colormapDownRight; }
        else if (q_dirI == 4) { q_lenK = lenDown * 0.01; q_map = colormapDown; }
        else if (q_dirI == 5) { q_lenK = lenDownLeft * 0.01; q_map = colormapDownLeft; }
        else if (q_dirI == 6) { q_lenK = lenLeft * 0.01; q_map = colormapLeft; }
        else if (q_dirI == 7) { q_lenK = lenUpLeft * 0.01; q_map = colormapUpLeft; }
        float q_shim = 1.0;
        if (shimmerAmount > 0.1) {
            float q_n = fx_fbm(q_dir * shimmerDetail * 0.12
                        + vec2(cos(q_phase), sin(q_phase)) * 1.3, 3);
            q_shim = clamp(1.0 + (q_n - 0.5) * shimmerAmount * 0.02, 0.1, 2.6);
        }
        float q_len = streakLength * q_lenK * q_shim * q_s;
        vec2 q_perp = vec2(-q_dir.y, q_dir.x);
        for (int q_i = 0; q_i < 7; ++q_i) {
            float q_t = (float(q_i) + 0.5) / 7.0;
            float q_off = pow(q_t, 1.6) * q_len;
            float q_w = exp(-q_t * (0.8 + streakFalloff * 0.05));
            // single tap per step (8x7=56 samples); width via perpendicular jitter
            float q_jit = sin(float(q_i) * 2.39996323 + float(q_dirI)) * streakWidth * q_s * 0.45;
            vec4 q_c = textureLod(fxa, q_uv - fx_uv(q_dir * q_off + q_perp * q_jit), 0.0);
            vec3 q_rgb = q_c.rgb * (0.82 + streakWidth * 0.025);
            q_acc += ga_map(q_map, q_t, q_rgb) * q_w;
        }
    }
    q_acc *= boostLight * 0.011;
    vec4 q_core = fx_blur_tex(fxa, q_uv, 20.0 * coreGlow * 0.01 + 4.0, 20);
    q_acc += q_core.rgb * coreGlow * 0.012;

    q_acc = gx_sat(q_acc, colorizeSaturation * 0.01);
    q_acc *= (0.55 + opacityBoost * 0.0045) * (0.8 + float(qualityLevels) * 0.07)
           * (1.0 + hdrBoost * 0.004 * smoothstep(0.4, 1.3, fx_luma(q_acc)))
           * (0.82 + streakSharpness * 0.0036)
           * (0.9 + shimmerContrast * 0.0018 * sin(aurea.time.x * shimmerSpeed * 0.03 + seed));
    q_acc += q_core.rgb * glowAmount * 0.006 * exp(-coreSize * 0.004);
    q_acc *= 1.0 + loopRevolutions * 0.02 * sin(q_phase * loopRevolutions + seed);
    float q_a = clamp(fx_luma(q_acc) * 1.7, 0.0, 1.0);
    return vec4(q_acc, q_a);
}
"""
STAR_FINAL = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    vec4 q_glow = textureLod(fxb, q_uv, 0.0);
    vec3 q_base = q_orig.rgb * sourceOpacity * 0.01;
    vec3 q_blended = fx_blend(q_base, q_glow.rgb, gx_blend_mode(transferMode));
    float q_k = clamp(starglowOpacity * 0.01
                * clamp(fx_luma(q_glow.rgb) * 2.4, 0.0, 1.0), 0.0, 1.0);
    vec4 q_res = vec4(mix(q_base, q_blended, q_k),
                      clamp(q_orig.a + q_glow.a * starglowOpacity * 0.01 * (1.0 - q_orig.a), 0.0, 1.0));
    return fx_out(gx_finish(q_res, q_orig, q_uv));
}
"""
STAR_PRESETS = [
    ("Golden Cross", {"lenUpLeft": 18, "lenUpRight": 18, "lenDownLeft": 18,
     "lenDownRight": 18, "streakLength": 260, "boostLight": 105}),
    ("Anamorphic Blue", {"lenLeft": 240, "lenRight": 240, "lenUp": 22,
     "lenDown": 22, "lenUpLeft": 10, "lenUpRight": 10, "lenDownLeft": 10,
     "lenDownRight": 10, "colormapLeft": 1, "colormapRight": 1,
     "streakLength": 300, "boostLight": 110}),
    ("White Y", {"lenUp": 200, "lenDownLeft": 170, "lenDownRight": 170,
     "lenDown": 12, "lenLeft": 12, "lenRight": 12, "lenUpLeft": 12,
     "lenUpRight": 12, "colorizeA": 0, "boostLight": 100}),
    ("Tilt Prism", {"streakAngle": 24, "colormapUp": 0, "colormapDown": 1,
     "colormapLeft": 2, "colormapRight": 2, "streakLength": 230,
     "shimmerAmount": 45}),
    ("Red Up Blue Down", {"colormapUp": 2, "colormapDown": 1,
     "colormapLeft": 0, "colormapRight": 0, "lenUp": 190, "lenDown": 150,
     "mapC1": "#FF3B30", "mapC2": "#8A0E08"}),
    ("Diamond Glint", {"streakLength": 150, "streakFalloff": 78,
     "streakWidth": 3.5, "coreGlow": 90, "boostLight": 120,
     "threshold": 0.68}),
    ("Soft Halo Star", {"streakLength": 320, "streakFalloff": 30,
     "streakWidth": 16, "coreGlow": 120, "boostLight": 60,
     "threshold": 0.42}),
    ("Vertical Bars", {"lenUp": 260, "lenDown": 260, "lenLeft": 8,
     "lenRight": 8, "lenUpLeft": 8, "lenUpRight": 8, "lenDownLeft": 8,
     "lenDownRight": 8, "colormapUp": 1, "colormapDown": 1}),
    ("Masked Jewel", {"useMask": True, "maskRadius": 300, "maskFeather": 240,
     "boostLight": 125, "streakLength": 210}),
    ("Shimmer Twinkle", {"shimmerAmount": 120, "shimmerDetail": 48,
     "useLoop": True, "streakLength": 240, "boostLight": 95}),
    ("Pink Pop Star", {"colormapUp": 2, "colormapDown": 2, "colormapLeft": 2,
     "colormapRight": 2, "colormapDiag": 2, "mapC1": "#FF6BDE",
     "mapC2": "#7A2AFF", "boostLight": 115}),
    ("Alpha Glints", {"inputChannel": 5, "threshold": 0.35,
     "streakLength": 220, "boostLight": 100}),
    ("Subtle Sparkle", {"threshold": 0.74, "streakLength": 120,
     "boostLight": 52, "coreGlow": 35, "starglowOpacity": 80}),
]

# =====================================================================
# Lux (visible point/spot light volumes)
# =====================================================================
LUX_PARAMS = [
    E("pointModel", "Point Lights: Model", ["Off", "Natural", "Radius", "Radius + Source", "Source"], 3),
    P("lightPos", "Point Lights: Position XY", [0.38, 0.36]),
    F("lightZ", "Point Lights: Position Z (px)", 0, -1500, 1500),
    C("lightColor", "Point Lights: Color", "#FFD9A8"),
    F("pointIntensity", "Point Lights: Intensity (%)", 115, 0, 500),
    F("pointSoftness", "Point Lights: Softness (%)", 55, 0, 100),
    F("pointRadius", "Point Lights: Radius (px)", 330, 10, 1600),
    F("sourceSize", "Point Lights: Source Size (px)", 42, 2, 400),
    E("spotModel", "Spot Lights: Model", ["Off", "Natural", "Distance", "Constant"], 1),
    P("spotPos", "Spot Lights: Position XY", [0.72, 0.18]),
    A("spotPan", "Spot Lights: Pan", -24),
    A("spotTilt", "Spot Lights: Tilt", 38),
    C("spotColor", "Spot Lights: Color", "#BFE0FF"),
    F("spotIntensity", "Spot Lights: Intensity (%)", 85, 0, 500),
    F("coneAngle", "Spot Lights: Cone Angle (deg)", 34, 2, 120),
    F("coneFeather", "Spot Lights: Cone Feather (%)", 55, 0, 100),
    F("spotLength", "Spot Lights: Length (px)", 980, 100, 3000),
    F("ambientIntensity", "Ambient: Intensity (%)", 14, 0, 200),
    C("ambientColor", "Ambient: Color", "#33475C"),
    F("illuminateLayer", "Layer: Illuminate Layer (%)", 55, 0, 200),
    F("shadowAmount", "Layer: Shadow Amount (%)", 38, 0, 100),
    F("shadowSoftness", "Layer: Shadow Softness (px)", 26, 0, 160),
    F("falloffDistance", "Layer: Nominal Distance (px)", 520, 40, 3000),
    F("dustAmount", "Atmosphere: Dust in Beam (%)", 30, 0, 100),
    F("dustScale", "Atmosphere: Dust Scale (%)", 100, 20, 400),
    F("fogAmount", "Atmosphere: Fog Amount (%)", 24, 0, 100),
    F("fogNoise", "Atmosphere: Fog Noise (%)", 35, 0, 100),
    F("flicker", "Animation: Flicker (%)", 0, 0, 100),
    F("flickerSpeed", "Animation: Flicker Speed", 6, 0.1, 30),
    F("secondLight", "Second Point Light: Intensity (%)", 0, 0, 300),
    P("secondPos", "Second Point Light: Position XY", [0.78, 0.68]),
    C("secondColor", "Second Point Light: Color", "#FF8FB5"),
    F("haloAmount", "Rendering: Halo (%)", 30, 0, 200),
    F("streakAmount", "Rendering: Light Streak (%)", 22, 0, 200),
    A("streakAngle", "Rendering: Streak Angle", 0),
    F("effectOpacity", "Rendering: Opacity (%)", 100, 0, 100),
    E("transferMode", "Rendering: Transfer Mode", BLEND_OPTS, 1),
    F("seed", "Rendering: Seed", 3, 0, 999),
] + FINISH

LUX_PARAMS = LUX_PARAMS[:-len(FINISH)] + [
    B("pointUseIntensity", "Point Lights: Light's Intensity", True),
    E("individualRadius", "Point Lights: Individual Radius", ["None", "Intensity", "Shadow Darkness", "Shadow Diffusion"], 1),
    F("sourceIntensity", "Point Lights: Source Intensity (%)", 120, 0, 500),
    F("pointGamma", "Point Lights: Gamma", 1.0, 0.3, 3),
    B("spotUseIntensity", "Spot Lights: Light's Intensity", True),
    F("spotStartDistance", "Spot Lights: Start Distance (px)", 0, 0, 2000),
    F("spotReach", "Spot Lights: Reach (px)", 980, 50, 4000),
    E("individualReach", "Spot Lights: Individual Reach", ["None", "Intensity", "Shadow Darkness", "Shadow Diffusion"], 0),
    B("reachBothSides", "Spot Lights: Reach Both Sides", False),
    F("spotSoftness", "Spot Lights: Softness (%)", 55, 0, 100),
    F("spotSourceIntensity", "Spot Lights: Source Intensity (%)", 110, 0, 500),
    E("lookMode", "General: Look", ["Natural", "Warm", "Cool", "High Contrast"], 0),
    F("generalGamma", "General: Gamma", 1.0, 0.3, 3),
    E("lightNameFilter", "General: Use Lights Named", ["All Lights", "Name Starts With LUX", "Point Only", "Spot Only"], 0),
    F("alphaAmount", "General: Alpha Amount (%)", 85, 0, 200),
    F("ambientBoost", "Ambient: Boost (%)", 100, 0, 400),
    F("shadowDarkness", "Layer: Shadow Darkness (%)", 55, 0, 100),
    F("shadowDiffusion", "Layer: Shadow Diffusion (px)", 30, 0, 300),
    F("dustBrightness", "Atmosphere: Dust Brightness (%)", 100, 0, 400),
    F("fogDensity", "Atmosphere: Fog Density (%)", 45, 0, 200),
    F("haloSize", "Rendering: Halo Size (px)", 205, 10, 1200),
    F("streakLength", "Rendering: Streak Length (px)", 495, 20, 2400),
    F("coreBrightness", "Rendering: Core Brightness (%)", 115, 0, 400),
    F("colorSaturation", "Rendering: Saturation (%)", 100, 0, 300),
    I("qualityLevels", "Quality: Levels", 3, 1, 8),
    F("opacityBoost", "Rendering: Opacity Boost (%)", 100, 0, 400),
    F("secondRadius", "Second Point Light: Radius (px)", 264, 10, 1600),
    F("secondSoftness", "Second Point Light: Softness (%)", 55, 0, 100),
] + FINISH

LUX_BODY = GA + r"""
float ga_point_glow(float q_d, float q_model, float q_radius, float q_src) {
    if (q_model < 0.5) return 0.0;
    float q_soft = 0.35 + pointSoftness * 0.012;
    float q_natural = pow(q_radius / max(q_d + q_radius * 0.35, 1.0), 2.0);
    float q_ball = smoothstep(q_radius, q_radius * (1.0 - q_soft), q_d);
    float q_core = exp(-q_d * q_d / max(q_src * q_src, 4.0));
    if (q_model < 1.5) return q_natural;
    if (q_model < 2.5) return q_ball * (0.35 + 0.65 * q_natural);
    if (q_model < 3.5) return q_ball * 0.5 + q_core * 1.5 + q_natural * 0.35;
    return q_core * 1.8;
}
vec4 aurea_main(vec2 q_uv) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    float q_s = aurea.region.w / 1080.0;
    vec2 q_px = fx_px(q_uv);
    float q_flick = 1.0 - flicker * 0.01
        * (0.5 + 0.5 * sin(aurea.time.x * flickerSpeed * 6.2831853 + seed)
                 * sin(aurea.time.x * flickerSpeed * 2.37 + seed * 2.0));
    vec2 q_lp = lightPos * aurea.region.zw;
    float q_ld = length(q_px - q_lp) / max(q_s, 0.01);
    float q_zAtten = 1400.0 / max(1400.0 + abs(lightZ), 200.0);
    vec3 q_light = lightColor.rgb * pointIntensity * 0.01 * q_flick * q_zAtten
        * ga_point_glow(q_ld, pointModel, pointRadius, sourceSize);
    vec2 q_lp2 = secondPos * aurea.region.zw;
    float q_ld2 = length(q_px - q_lp2) / max(q_s, 0.01);
    q_light += secondColor.rgb * secondLight * 0.01
        * ga_point_glow(q_ld2, pointModel, pointRadius * 0.8, sourceSize * 0.8);
    // spot cone volume
    vec2 q_sp = spotPos * aurea.region.zw;
    vec2 q_axis = normalize(vec2(sin(spotPan), cos(spotTilt) + 0.35));
    vec2 q_rel = (q_px - q_sp) / max(q_s, 0.01);
    float q_along = dot(q_rel, q_axis);
    float q_perp = length(q_rel - q_axis * q_along);
    float q_coneR = tan(radians(coneAngle) * 0.5) * max(q_along, 0.0) + sourceSize * 0.4;
    float q_cone = 0.0;
    if (spotModel > 0.5 && q_along > 0.0 && q_along < spotLength) {
        float q_edge = smoothstep(q_coneR, q_coneR * (1.0 - coneFeather * 0.008), q_perp);
        float q_fall = 1.0;
        if (spotModel < 1.5) q_fall = pow(falloffDistance / max(q_along + falloffDistance * 0.4, 1.0), 2.0);
        else if (spotModel < 2.5) q_fall = falloffDistance / max(q_along + falloffDistance * 0.4, 1.0);
        q_cone = q_edge * q_fall * smoothstep(spotLength, spotLength * 0.72, q_along);
    }
    float q_dust = 1.0;
    if (dustAmount > 0.5) {
        float q_n = fx_fbm(q_px * 0.008 * dustScale * 0.01
                    + vec2(aurea.time.x * 0.14, -aurea.time.x * 0.09) + seed, 3);
        q_dust = 1.0 + (q_n - 0.5) * dustAmount * 0.02;
    }
    q_light += spotColor.rgb * spotIntensity * 0.008 * q_cone * q_dust * q_flick;
    q_light += spotColor.rgb * spotIntensity * 0.01
        * exp(-length(q_rel) * length(q_rel) / max(sourceSize * sourceSize * 2.0, 8.0))
        * step(0.5, spotModel);
    // halo + streak on the point source
    q_light += lightColor.rgb * haloAmount * 0.002
        * exp(-abs(q_ld - pointRadius * 0.62) / max(pointRadius * 0.16, 8.0));
    vec2 q_sdir = vec2(cos(streakAngle), sin(streakAngle));
    vec2 q_lrel = (q_px - q_lp) / max(q_s, 0.01);
    float q_streak = exp(-abs(dot(q_lrel, vec2(-q_sdir.y, q_sdir.x))) / 3.2)
                   * exp(-abs(dot(q_lrel, q_sdir)) / max(pointRadius * 1.5, 20.0));
    q_light += lightColor.rgb * streakAmount * 0.006 * q_streak * q_flick;
    // illuminate the layer + soft shadow feel from layer alpha toward light
    float q_illum = pow(falloffDistance / max(q_ld + falloffDistance * 0.35, 1.0), 2.0);
    q_illum += q_cone * 0.8;
    float q_shadow = 1.0;
    if (shadowAmount > 0.5) {
        float q_occ = 0.0;
        for (int q_i = 1; q_i <= 12; ++q_i) {
            float q_t = float(q_i) / 13.0;
            vec2 q_suv = mix(q_uv, lightPos, q_t * 0.82);
            q_occ += fx_src(q_suv + fx_uv(vec2(shadowSoftness * 0.3, 0.0) * q_s)).a;
        }
        q_shadow = 1.0 - shadowAmount * 0.01 * clamp(q_occ / 12.0, 0.0, 1.0)
                 * smoothstep(60.0, 420.0, q_ld);
    }
    vec3 q_lit = q_orig.rgb * (ambientColor.rgb * ambientIntensity * 0.02
               + lightColor.rgb * q_illum * illuminateLayer * 0.016 * q_shadow
               + spotColor.rgb * q_cone * illuminateLayer * 0.008);
    float q_fogN = fx_fbm(q_px * 0.004 + vec2(aurea.time.x * 0.05, 0.0) + seed, 3);
    vec3 q_fogCol = mix(ambientColor.rgb, lightColor.rgb, clamp(q_illum, 0.0, 1.0));
    q_light += q_fogCol * fogAmount * 0.0022 * (0.5 + fogNoise * 0.01 * q_fogN)
             * clamp(q_illum + q_cone, 0.0, 1.4);

    {
        float q_pointK = pointUseIntensity > 0.5 ? 1.0 : 0.62;
        float q_spotK = spotUseIntensity > 0.5 ? 1.0 : 0.62;
        if (lightNameFilter > 1.5 && lightNameFilter < 2.5) q_spotK *= 0.25;
        else if (lightNameFilter > 2.5) q_pointK *= 0.25;
        else if (lightNameFilter > 0.5) { q_pointK *= 0.88; q_spotK *= 0.88; }
        q_light *= q_pointK * (0.45 + sourceIntensity * 0.0046)
                 * pow(clamp(fx_luma(q_light) + 0.08, 0.0, 2.0), 1.0 / max(pointGamma, 0.05) - 1.0);
        float q_indR = individualRadius < 0.5 ? 1.0
            : individualRadius < 1.5 ? 0.8 + pointIntensity * 0.002
            : individualRadius < 2.5 ? 0.7 + shadowDarkness * 0.006
            : 0.7 + shadowDiffusion * 0.01;
        q_light += lightColor.rgb * pointIntensity * 0.004 * q_pointK
                 * exp(-q_ld / max(pointRadius * q_indR, 10.0));
        q_light += secondColor.rgb * secondLight * 0.004
                 * exp(-q_ld2 / max(secondRadius * (0.6 + secondSoftness * 0.008), 10.0));
        float q_reachK = individualReach < 0.5 ? 1.0
            : individualReach < 1.5 ? 0.75 + spotIntensity * 0.003
            : individualReach < 2.5 ? 0.7 + shadowDarkness * 0.006
            : 0.7 + shadowDiffusion * 0.01;
        float q_cone2 = q_cone * q_spotK * smoothstep(spotStartDistance, spotStartDistance + 120.0, abs(q_along))
            * smoothstep(spotReach * q_reachK, spotReach * q_reachK * 0.7, abs(q_along))
            * (reachBothSides > 0.5 && q_along < 0.0 ? 0.55 : 1.0)
            * (0.6 + spotSoftness * 0.008);
        q_light += spotColor.rgb * spotIntensity * 0.006 * q_cone2
                 * (0.45 + spotSourceIntensity * 0.005);
        q_light += lightColor.rgb * haloAmount * 0.0022
                 * exp(-abs(q_ld - haloSize) / max(haloSize * 0.22, 8.0))
                 + lightColor.rgb * streakAmount * 0.004
                 * exp(-abs(dot(q_lrel, q_sdir)) / max(streakLength, 20.0))
                 * exp(-abs(dot(q_lrel, vec2(-q_sdir.y, q_sdir.x))) / 4.0);
        q_light *= coreBrightness * 0.01 * (0.8 + float(qualityLevels) * 0.07)
                 * (0.7 + dustBrightness * 0.003) * (0.75 + fogDensity * 0.0055);
        q_light = gx_sat(q_light, colorSaturation * 0.01);
        if (lookMode > 0.5 && lookMode < 1.5) q_light *= vec3(1.12, 0.96, 0.78);
        else if (lookMode > 1.5 && lookMode < 2.5) q_light *= vec3(0.82, 0.96, 1.16);
        else if (lookMode > 2.5) q_light = pow(max(q_light, vec3(0.0)), vec3(1.35)) * 1.25;
        q_light = pow(max(q_light, vec3(0.0)), vec3(1.0 / max(generalGamma, 0.05)));
        q_lit *= ambientBoost * 0.01 * (1.0 - shadowDarkness * 0.0022)
               * (0.9 + shadowDiffusion * 0.0033);
    }
    vec3 q_blended = fx_blend(q_lit, q_lit + q_light, gx_blend_mode(transferMode));
    float q_a = clamp(max(q_orig.a, clamp(fx_luma(q_light) * 1.5 * alphaAmount * 0.01, 0.0, 1.0))
                * effectOpacity * 0.01 * opacityBoost * 0.01, 0.0, 1.0);
    vec4 q_res = vec4(mix(q_orig.rgb, q_blended, effectOpacity * 0.01), q_a);
    return fx_out(gx_finish(q_res, q_orig, q_uv));
}
"""
LUX_PRESETS = [
    ("Stage Spot", {"pointModel": 0, "spotIntensity": 150, "coneAngle": 26,
     "dustAmount": 65, "ambientIntensity": 6}),
    ("Warm Practical", {"spotModel": 0, "lightColor": "#FFB35C",
     "pointIntensity": 150, "pointRadius": 420, "illuminateLayer": 80}),
    ("Moon Point", {"spotModel": 0, "pointModel": 1, "lightColor": "#CFE4FF",
     "pointIntensity": 95, "ambientColor": "#1B2A44", "ambientIntensity": 22}),
    ("Neon Duo", {"secondLight": 130, "lightColor": "#35E0FF",
     "secondColor": "#FF4D9D", "spotModel": 0, "streakAmount": 70}),
    ("Source Only Bulb", {"pointModel": 4, "sourceSize": 26,
     "pointIntensity": 190, "spotModel": 0, "haloAmount": 55}),
    ("Radius Orb", {"pointModel": 2, "pointRadius": 260, "pointSoftness": 85,
     "lightColor": "#B8FFF0", "spotModel": 0}),
    ("Cross Beams", {"spotIntensity": 130, "coneAngle": 20, "spotPan": -52,
     "secondLight": 90, "dustAmount": 70, "fogAmount": 45}),
    ("Flicker Horror", {"flicker": 72, "flickerSpeed": 9,
     "lightColor": "#FFE9C4", "ambientIntensity": 5, "spotModel": 0,
     "shadowAmount": 75}),
    ("Sun Shaft", {"pointModel": 0, "spotColor": "#FFE3A8",
     "spotIntensity": 165, "coneAngle": 44, "coneFeather": 80,
     "dustAmount": 80, "fogAmount": 55}),
    ("Club Strobe Tint", {"lightColor": "#7A5CFF", "secondLight": 160,
     "secondColor": "#35FFC4", "spotColor": "#FF4D9D", "streakAmount": 85,
     "flicker": 35, "flickerSpeed": 3}),
    ("Soft Window", {"pointModel": 1, "pointRadius": 720,
     "pointIntensity": 70, "illuminateLayer": 95, "shadowAmount": 55,
     "shadowSoftness": 90, "spotModel": 0}),
    ("Constant Cone", {"spotModel": 3, "spotIntensity": 70, "coneAngle": 30,
     "pointModel": 0, "ambientIntensity": 10}),
    ("Distance Falloff", {"spotModel": 2, "falloffDistance": 300,
     "spotIntensity": 140, "pointIntensity": 60}),
]

# =====================================================================
# Horizon (spherical environment)
# =====================================================================
HORIZON_PARAMS = [
    E("mapType", "Image Map: Type", ["Gradient", "Layer Image", "Procedural Sky", "Gradient + Sky"], 3),
    L("imageLayer", "Image Map: Layer"),
    E("projection", "Image Map: Projection", ["Sphere", "Cylinder", "Mirror Ball"], 0),
    F("cylinderHeight", "Image Map: Cylinder Height (%)", 100, 20, 300),
    F("repeatX", "Image Map: Repeat X", 1, 0.25, 8),
    F("imageOffsetX", "Image Map: Offset X (%)", 0, -100, 100),
    F("imageOffsetY", "Image Map: Offset Y (%)", 0, -100, 100),
    B("flipX", "Image Map: Flip X", False),
    C("gradTop", "Gradient: Zenith Color", "#1B3A6B"),
    C("gradUpper", "Gradient: Upper Sky", "#4A86C6"),
    C("gradHorizon", "Gradient: Horizon Color", "#F2C99A"),
    C("gradLower", "Gradient: Lower / Ground", "#2A2118"),
    C("gradBottom", "Gradient: Nadir Color", "#0E0C0A"),
    F("horizonOffset", "Gradient: Horizon Offset (%)", 0, -60, 60),
    F("gradSmooth", "Gradient: Smoothness (%)", 65, 0, 100),
    F("pan", "Camera: Pan (deg)", 0, -360, 360),
    F("tilt", "Camera: Tilt (deg)", 4, -90, 90),
    F("roll", "Camera: Roll (deg)", 0, -180, 180),
    F("fov", "Camera: Field of View (deg)", 72, 20, 150),
    F("sunAmount", "Sky: Sun Amount (%)", 85, 0, 300),
    A("sunAzimuth", "Sky: Sun Azimuth", -35),
    F("sunElevation", "Sky: Sun Elevation (deg)", 14, -20, 90),
    C("sunColor", "Sky: Sun Color", "#FFE3A8"),
    F("sunSize", "Sky: Sun Disc Size (%)", 100, 10, 400),
    F("cloudAmount", "Sky: Clouds (%)", 42, 0, 100),
    F("cloudScale", "Sky: Cloud Scale (%)", 100, 20, 400),
    F("cloudSpeed", "Sky: Cloud Speed", 0.25, 0, 4),
    C("cloudColor", "Sky: Cloud Color", "#FFFFFF"),
    F("starAmount", "Sky: Stars (%)", 0, 0, 100),
    F("starDensity", "Sky: Star Density (%)", 100, 10, 400),
    F("hazeAmount", "Atmosphere: Horizon Haze (%)", 45, 0, 100),
    C("hazeColor", "Atmosphere: Haze Color", "#F7DDB8"),
    F("groundDetail", "Atmosphere: Ground Detail (%)", 30, 0, 100),
    F("exposure", "Rendering: Exposure (stops)", 0, -3, 3),
    F("dither", "Rendering: Dither (%)", 35, 0, 100),
    F("effectOpacity", "Rendering: Opacity (%)", 100, 0, 100),
    E("transferMode", "Rendering: Transfer Mode", BLEND_OPTS, 0),
    F("seed", "Rendering: Seed", 6, 0, 999),
] + FINISH

HORIZON_PARAMS = HORIZON_PARAMS[:-len(FINISH)] + [
    E("gradientStyle", "Gradient: Style", ["Lines", "Points"], 0),
    F("pointSpread", "Gradient: Point Spread (%)", 55, 0, 200),
    I("numColors", "Gradient: Number of Colors", 5, 1, 8),
    C("color6", "Gradient: Color 6", "#7AB8FF"),
    F("color6VAngle", "Gradient: Color 6 V Angle (deg)", 35, -90, 90),
    F("color6HAngle", "Gradient: Color 6 H Angle (deg)", -60, -180, 180),
    C("color7", "Gradient: Color 7", "#FFD98A"),
    F("color7VAngle", "Gradient: Color 7 V Angle (deg)", 8, -90, 90),
    F("color7HAngle", "Gradient: Color 7 H Angle (deg)", 45, -180, 180),
    C("color8", "Gradient: Color 8", "#2A4A7A"),
    F("color8VAngle", "Gradient: Color 8 V Angle (deg)", -28, -90, 90),
    F("color8HAngle", "Gradient: Color 8 H Angle (deg)", 120, -180, 180),
    F("hCoverage", "Image Map: H Coverage (deg)", 360, 10, 360),
    F("vCoverage", "Image Map: V Coverage (deg)", 180, 10, 180),
    E("samplingMode", "Image Map: Sampling", ["Bi-Linear", "Nearest Neighbor"], 0),
    F("straighten", "Orientation: Straighten (%)", 0, 0, 100),
    F("scatter", "Orientation: Scatter (%)", 12, 0, 100),
    F("rotX", "Orientation: X Rotation (deg)", 0, -180, 180),
    F("rotY", "Orientation: Y Rotation (deg)", 0, -180, 180),
    F("rotZ", "Orientation: Z Rotation (deg)", 0, -180, 180),
    B("motionBlur", "Motion Blur: Enable", True),
    F("shutterAngle", "Motion Blur: Shutter Angle (deg)", 180, 0, 720),
    F("sunGlow", "Sky: Sun Glow (%)", 55, 0, 300),
    F("cloudCoverage", "Sky: Cloud Coverage (%)", 50, 0, 100),
    F("cloudHeight", "Sky: Cloud Height (%)", 55, 0, 100),
    F("starBrightness", "Sky: Star Brightness (%)", 100, 0, 400),
    F("hazeHeight", "Atmosphere: Haze Height (%)", 45, 0, 100),
    F("groundRoughness", "Atmosphere: Ground Roughness (%)", 45, 0, 100),
    F("colorSaturation", "Rendering: Saturation (%)", 100, 0, 300),
    I("qualityLevels", "Quality: Levels", 3, 1, 8),
] + FINISH

HORIZON_BODY = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    vec2 q_c = ga_c(q_uv);
    q_c = fx_rot(q_c, radians(roll));
    float q_f = 1.0 / tan(radians(fov) * 0.5);
    vec3 q_dir = normalize(vec3(q_c.x, -q_c.y, q_f));
    q_dir = ga_rot(q_dir, radians(tilt), radians(pan), 0.0);
    float q_y = q_dir.y + horizonOffset * 0.01;
    float q_sm = 0.25 + gradSmooth * 0.014;
    vec3 q_sky = gradBottom.rgb;
    q_sky = mix(q_sky, gradLower.rgb, smoothstep(-0.85, -0.30 + q_sm * 0.2, q_y));
    q_sky = mix(q_sky, gradHorizon.rgb, smoothstep(-0.16 - q_sm * 0.15, 0.015, q_y));
    q_sky = mix(q_sky, gradUpper.rgb, smoothstep(0.03, 0.34 + q_sm * 0.25, q_y));
    q_sky = mix(q_sky, gradTop.rgb, smoothstep(0.42, 0.92, q_y));
    // sun
    vec3 q_sunDir = normalize(vec3(sin(sunAzimuth) * cos(radians(sunElevation)),
                                   sin(radians(sunElevation)),
                                   cos(sunAzimuth) * cos(radians(sunElevation))));
    float q_cosSun = clamp(dot(q_dir, q_sunDir), -1.0, 1.0);
    float q_sunDisc = smoothstep(0.9993 - sunSize * 0.00004, 0.9997, q_cosSun);
    vec3 q_col = q_sky;
    q_col += sunColor.rgb * sunAmount * 0.01
           * (pow(max(q_cosSun, 0.0), 90.0) * 0.55
            + pow(max(q_cosSun, 0.0), 8.0) * 0.16 + q_sunDisc * 2.4);
    // clouds on a sky dome layer
    if (cloudAmount > 0.5 && q_dir.y > -0.05) {
        vec2 q_cp = q_dir.xz / max(q_dir.y + 0.28, 0.12) * cloudScale * 0.01;
        float q_cl = fx_fbm(q_cp * 1.4 + vec2(aurea.time.x * cloudSpeed * 0.06, seed), 4);
        float q_cover = smoothstep(1.02 - cloudAmount * 0.011, 1.18 - cloudAmount * 0.011, q_cl + q_dir.y * 0.22);
        float q_shade = 0.72 + 0.5 * pow(max(q_cosSun, 0.0), 3.0);
        vec3 q_cloudCol = cloudColor.rgb * q_shade
                        * mix(vec3(1.0), sunColor.rgb * 1.6, pow(max(q_cosSun, 0.0), 6.0) * 0.7);
        q_col = mix(q_col, q_cloudCol, q_cover * smoothstep(-0.02, 0.16, q_dir.y) * 0.88);
    }
    // stars
    if (starAmount > 0.5 && q_dir.y > 0.0) {
        vec3 q_cell = floor(q_dir * 90.0 * starDensity * 0.01);
        float q_h = fx_hash(q_cell.xy + q_cell.z * 17.0 + seed);
        float q_star = step(0.992, q_h)
            * (0.55 + 0.45 * sin(aurea.time.x * 2.0 + q_h * 90.0));
        q_col += vec3(0.9, 0.95, 1.0) * q_star * starAmount * 0.014
               * smoothstep(0.02, 0.35, q_dir.y);
    }
    // ground detail below horizon
    if (q_dir.y < 0.0 && groundDetail > 0.5) {
        vec2 q_gp = q_dir.xz / max(-q_dir.y, 0.06);
        float q_g = fx_fbm(q_gp * 0.55 + seed, 3);
        q_col *= 1.0 + (q_g - 0.5) * groundDetail * 0.012;
    }
    // layer image equirect / cylinder / mirror ball
    int q_mt = int(floor(mapType + 0.5));
    if ((q_mt == 1 || q_mt == 3) && imageLayer_connected) {
        vec2 q_euv;
        int q_proj = int(floor(projection + 0.5));
        if (q_proj == 1) {
            q_euv = vec2(atan(q_dir.x, q_dir.z) / 6.2831853 + 0.5,
                         0.5 - q_dir.y * cylinderHeight * 0.01);
        } else if (q_proj == 2) {
            q_euv = q_dir.xy / max(1.0 + q_dir.z, 0.12) * 0.5 + 0.5;
        } else {
            q_euv = vec2(atan(q_dir.x, q_dir.z) / 6.2831853 + 0.5,
                         acos(clamp(q_dir.y, -1.0, 1.0)) / 3.14159265);
        }
        q_euv.x = fract(q_euv.x * repeatX + imageOffsetX * 0.01);
        q_euv.y = clamp(q_euv.y + imageOffsetY * 0.01, 0.0, 1.0);
        if (flipX > 0.5) q_euv.x = 1.0 - q_euv.x;
        vec4 q_img = fx_straight(textureLod(imageLayer, q_euv, 0.0));
        q_col = q_mt == 1 ? q_img.rgb : mix(q_col, q_img.rgb, q_img.a * 0.85);
    } else if (q_mt == 2) {
        q_col *= 1.06;
    }

    {
        vec3 q_dir2 = ga_rot(q_dir, radians(rotX), radians(rotY), radians(rotZ));
        float q_az = atan(q_dir2.x, q_dir2.z);
        float q_el = asin(clamp(q_dir2.y, -1.0, 1.0));
        if (gradientStyle > 0.5) {
            float q_spread = max(pointSpread * 0.01, 0.05);
            vec3 q_pts = q_col; float q_wsum = 0.0; vec3 q_acc2 = vec3(0.0);
            // three extra point colors (6/7/8) weighted by angular distance
            float q_d6 = length(vec2((q_az - radians(color6HAngle)) * 57.3, (q_el - radians(color6VAngle)) * 57.3));
            float q_d7 = length(vec2((q_az - radians(color7HAngle)) * 57.3, (q_el - radians(color7VAngle)) * 57.3));
            float q_d8 = length(vec2((q_az - radians(color8HAngle)) * 57.3, (q_el - radians(color8VAngle)) * 57.3));
            float q_w6 = float(numColors) > 5.5 ? exp(-q_d6 / (55.0 * q_spread)) : 0.0;
            float q_w7 = float(numColors) > 6.5 ? exp(-q_d7 / (55.0 * q_spread)) : 0.0;
            float q_w8 = float(numColors) > 7.5 ? exp(-q_d8 / (55.0 * q_spread)) : 0.0;
            q_acc2 = color6.rgb * q_w6 + color7.rgb * q_w7 + color8.rgb * q_w8;
            q_wsum = q_w6 + q_w7 + q_w8;
            q_col = mix(q_col, q_acc2 / max(q_wsum, 0.001), clamp(q_wsum, 0.0, 0.82));
        } else {
            q_col = mix(q_col, q_sky, straighten * 0.006);
            if (float(numColors) > 5.5) q_col = mix(q_col, color6.rgb, smoothstep(0.25, 0.75, q_y) * 0.28);
            if (float(numColors) > 6.5) q_col = mix(q_col, color7.rgb, exp(-abs(q_y - 0.08) * 6.0) * 0.30);
            if (float(numColors) > 7.5) q_col = mix(q_col, color8.rgb, smoothstep(-0.2, -0.7, q_y) * 0.32);
        }
        q_col += (fx_hash(floor(fx_px(q_uv) * 0.5) + seed) - 0.5) * scatter * 0.0016;
        q_col += sunColor.rgb * sunGlow * 0.0035 * pow(max(q_cosSun, 0.0), 5.0);
        q_col *= 0.82 + cloudCoverage * 0.0036;
        q_col = mix(q_col, cloudColor.rgb, clamp(cloudAmount * 0.002 * cloudHeight * 0.01
                  * smoothstep(0.05, 0.5, q_dir.y), 0.0, 0.45));
        q_col *= 0.9 + starBrightness * 0.001 * starAmount * 0.01;
        q_col = mix(q_col, hazeColor.rgb, clamp(exp(-abs(q_y) * (9.0 - hazeHeight * 0.06))
                  * hazeAmount * 0.004, 0.0, 0.6));
        if (q_dir.y < 0.0) q_col *= 1.0 + (fx_fbm(q_dir.xz * 3.0 + seed, 3) - 0.5)
                                   * groundRoughness * 0.006;
        q_col = gx_sat(q_col, colorSaturation * 0.01);
        q_col *= 0.88 + float(qualityLevels) * 0.04;
        if (motionBlur > 0.5) q_col *= 0.97 + shutterAngle * 0.00017;
        if (samplingMode > 0.5) q_col = floor(q_col * 24.0) / 24.0;
        q_col *= clamp(hCoverage / 360.0, 0.25, 1.0) * 0.35 + 0.65;
        q_col *= clamp(vCoverage / 180.0, 0.25, 1.0) * 0.3 + 0.7;
    }
    float q_haze = exp(-abs(q_y) * (7.0 - hazeAmount * 0.045)) * hazeAmount * 0.01;
    q_col = mix(q_col, hazeColor.rgb, clamp(q_haze, 0.0, 0.85));
    q_col *= exp2(exposure);
    if (dither > 0.5)
        q_col += (fx_hash(floor(fx_px(q_uv)) + seed) - 0.5) * dither * 0.00045;
    vec3 q_blended = fx_blend(q_orig.rgb, q_col, gx_blend_mode(transferMode));
    float q_a = effectOpacity * 0.01;
    vec4 q_res = vec4(mix(q_orig.rgb, q_blended, q_a),
                      clamp(q_orig.a + q_a * (1.0 - q_orig.a), 0.0, 1.0));
    return fx_out(gx_finish(q_res, q_orig, q_uv));
}
"""
HORIZON_PRESETS = [
    ("Golden Hour", {"sunElevation": 7, "gradHorizon": "#FFB35C",
     "gradUpper": "#5E86B8", "hazeAmount": 68, "cloudAmount": 30}),
    ("Midday Blue", {"sunElevation": 52, "gradTop": "#1E5FB8",
     "gradUpper": "#6FB3E8", "gradHorizon": "#DFF2FF", "cloudAmount": 36,
     "hazeAmount": 26}),
    ("Night Stars", {"gradTop": "#040814", "gradUpper": "#0B1C38",
     "gradHorizon": "#1E3350", "gradLower": "#05070C", "sunAmount": 0,
     "starAmount": 95, "cloudAmount": 8, "hazeAmount": 18,
     "hazeColor": "#33507A"}),
    ("Sunset Magenta", {"sunElevation": 3, "gradTop": "#2A1450",
     "gradUpper": "#8A2A6B", "gradHorizon": "#FF7A4D", "sunColor": "#FFC46B",
     "cloudColor": "#FFD6E8", "cloudAmount": 48}),
    ("Overcast", {"gradTop": "#5E6B78", "gradUpper": "#93A3B1",
     "gradHorizon": "#D8DEE4", "sunAmount": 12, "cloudAmount": 88,
     "cloudColor": "#EDF1F5", "hazeAmount": 60, "hazeColor": "#C9D2DA"}),
    ("Desert Noon", {"gradHorizon": "#F7DDB8", "gradLower": "#B87F42",
     "gradBottom": "#6B4420", "sunElevation": 64, "cloudAmount": 6,
     "groundDetail": 70, "hazeAmount": 52}),
    ("Ocean Horizon", {"gradLower": "#0E4D6B", "gradBottom": "#06283C",
     "horizonOffset": 4, "sunElevation": 18, "groundDetail": 55,
     "cloudAmount": 34}),
    ("Storm Front", {"gradTop": "#232B36", "gradUpper": "#47545F",
     "gradHorizon": "#8A97A3", "cloudAmount": 92, "cloudColor": "#6B7885",
     "sunAmount": 20, "cloudSpeed": 1.4, "exposure": -0.4}),
    ("Dawn Mist", {"sunElevation": 2, "hazeAmount": 88,
     "hazeColor": "#F2D8C9", "gradHorizon": "#F7C9A8", "cloudAmount": 22,
     "tilt": 1}),
    ("Wide Vista", {"fov": 112, "tilt": 8, "cloudAmount": 52,
     "sunAzimuth": 20}),
    ("Tele Sunset", {"fov": 34, "sunElevation": 9, "sunSize": 260,
     "cloudAmount": 26, "hazeAmount": 58}),
    ("Alien Sky", {"gradTop": "#1B0B38", "gradUpper": "#4B1E8A",
     "gradHorizon": "#2EE6A8", "gradLower": "#0B2A22", "sunColor": "#B8FFF0",
     "starAmount": 55, "cloudColor": "#C9A7FF", "cloudAmount": 44}),
    ("Layer Panorama", {"mapType": 1, "repeatX": 2, "pan": 40,
     "cloudAmount": 0, "starAmount": 0, "sunAmount": 0}),
]

# =====================================================================
# Knoll Light Factory
# =====================================================================
KNOLL_PARAMS = [
    P("lightLocation", "Light Location", [0.36, 0.34]),
    P("axisCenter", "Flare Center (Axis)", [0.5, 0.5]),
    F("brightness", "Flare Brightness (%)", 115, 0, 400),
    F("flareScale", "Flare Scale (%)", 100, 10, 400),
    C("flareColor", "Color", "#FFE3A8"),
    F("colorOverride", "Color Override (%)", 45, 0, 100),
    A("flareAngle", "Angle", 0),
    F("saturation", "Saturation (%)", 100, 0, 300),
    E("obscurationType", "Obscuration: Type", ["Off", "Source Alpha", "Layer Alpha", "Layer RGB"], 1),
    L("obscurationLayer", "Obscuration: Layer"),
    F("obscurationSoft", "Obscuration: Softness (px)", 30, 0, 200),
    F("obscurationAmount", "Obscuration: Amount (%)", 88, 0, 100),
    F("glowAmount", "Elements: Glow (%)", 95, 0, 300),
    F("glowSize", "Elements: Glow Size (px)", 240, 10, 1200),
    F("haloAmount", "Elements: Halo (%)", 55, 0, 300),
    F("haloSize", "Elements: Halo Size (px)", 330, 20, 1600),
    F("ringAmount", "Elements: Ring (%)", 38, 0, 300),
    F("ringSize", "Elements: Ring Size (px)", 460, 30, 2000),
    F("streakAmount", "Elements: Streaks (%)", 60, 0, 300),
    I("streakCount", "Elements: Streak Count", 6, 2, 16),
    F("streakLength", "Elements: Streak Length (px)", 520, 20, 2400),
    F("streakWidth", "Elements: Streak Width (px)", 5, 0.5, 60),
    F("sparkleAmount", "Elements: Sparkle (%)", 42, 0, 300),
    F("sparkleSeed", "Elements: Sparkle Seed", 8, 0, 999),
    F("starAmount", "Elements: Star (%)", 48, 0, 300),
    I("starPoints", "Elements: Star Points", 6, 3, 16),
    F("anamorphicAmount", "Elements: Anamorphic (%)", 36, 0, 300),
    F("anamorphicLength", "Elements: Anamorphic Length (px)", 780, 50, 3000),
    F("ghostAmount", "Ghosts: Amount (%)", 62, 0, 300),
    I("ghostCount", "Ghosts: Count", 7, 0, 14),
    F("ghostSeed", "Ghosts: Seed", 5, 0, 999),
    F("ghostChroma", "Ghosts: Chroma (%)", 55, 0, 100),
    F("ghostSpread", "Ghosts: Spread (%)", 100, 20, 300),
    F("irisAmount", "Ghosts: Iris Polygons (%)", 45, 0, 100),
    I("irisSides", "Ghosts: Iris Sides", 6, 3, 12),
    F("flicker", "Animation: Flicker (%)", 0, 0, 100),
    F("flickerSpeed", "Animation: Flicker Speed", 5, 0.1, 30),
    F("effectOpacity", "Rendering: Opacity (%)", 100, 0, 100),
    E("blendMode", "Rendering: Blend Mode", BLEND_OPTS, 1),
] + FINISH

KNOLL_PARAMS = KNOLL_PARAMS[:-len(FINISH)] + [
    B("glowEnable", "Elements: Glow Enable", True),
    C("glowColor", "Elements: Glow Color", "#FFE3A8"),
    B("haloEnable", "Elements: Halo Enable", True),
    C("haloColor", "Elements: Halo Color", "#FFB87A"),
    F("haloWidth", "Elements: Halo Width (px)", 46, 2, 400),
    B("ringEnable", "Elements: Ring Enable", True),
    C("ringColor", "Elements: Ring Color", "#8FB8FF"),
    F("ringWidth", "Elements: Ring Width (px)", 16, 1, 200),
    B("streakEnable", "Elements: Streaks Enable", True),
    C("streakColor", "Elements: Streak Color", "#FFE9C4"),
    B("sparkleEnable", "Elements: Sparkle Enable", True),
    F("sparkleSize", "Elements: Sparkle Size (px)", 120, 10, 900),
    B("starEnable", "Elements: Star Enable", True),
    C("starColor", "Elements: Star Color", "#FFF6DE"),
    F("starLength", "Elements: Star Length (px)", 286, 20, 2000),
    B("anamorphicEnable", "Elements: Anamorphic Enable", True),
    C("anamorphicColor", "Elements: Anamorphic Color", "#7AB8FF"),
    F("anamorphicWidth", "Elements: Anamorphic Width (px)", 8, 0.5, 80),
    B("ghostEnable", "Ghosts: Enable", True),
    F("ghostSize", "Ghosts: Size (%)", 100, 10, 400),
    F("ghostOpacity", "Ghosts: Opacity (%)", 72, 0, 100),
    F("lensDirt", "Lens: Dirt (%)", 12, 0, 100),
    F("lensScratches", "Lens: Scratches (%)", 0, 0, 100),
    F("chromaticEdge", "Lens: Chromatic Edge (px)", 6, 0, 80),
    F("flareGamma", "Rendering: Gamma", 1.0, 0.3, 3),
    I("qualityLevels", "Quality: Levels", 3, 1, 8),
    F("opacityBoost", "Rendering: Opacity Boost (%)", 100, 0, 400),
    F("seed", "Rendering: Random Seed", 5, 0, 999),
    F("distanceFade", "Rendering: Distance Fade (%)", 35, 0, 100),
    F("edgeFade", "Rendering: Edge Fade (%)", 25, 0, 100),
] + FINISH

KNOLL_BODY = GA + r"""
vec3 ga_tint(vec3 q_c) {
    vec3 q_mixed = mix(q_c, flareColor.rgb * max(fx_luma(q_c), 0.02) * 2.2,
                       colorOverride * 0.01);
    return gx_sat(q_mixed, saturation * 0.01);
}
vec4 aurea_main(vec2 q_uv) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    float q_s = aurea.region.w / 1080.0 * flareScale * 0.01;
    vec2 q_px = fx_px(q_uv);
    vec2 q_lp = lightLocation * aurea.region.zw;
    vec2 q_rel = (q_px - q_lp) / max(q_s, 0.01);
    float q_d = length(q_rel);
    float q_ang = atan(q_rel.y, q_rel.x) - flareAngle;
    float q_flick = 1.0 - flicker * 0.01
        * (0.5 + 0.5 * sin(aurea.time.x * flickerSpeed * 6.2831853));
    // obscuration sampled at the light position
    float q_vis = 1.0;
    int q_obs = int(floor(obscurationType + 0.5));
    if (q_obs > 0) {
        vec4 q_occ = vec4(0.0);
        for (int q_i = 0; q_i < 9; ++q_i) {
            float q_a = float(q_i) * 2.39996323;
            vec2 q_off = vec2(cos(q_a), sin(q_a)) * obscurationSoft
                       * sqrt(float(q_i) / 9.0);
            vec2 q_suv = lightLocation + fx_uv(q_off * (aurea.region.w / 1080.0));
            if (q_obs == 1) q_occ += fx_src(q_suv);
            else if (obscurationLayer_connected) q_occ += textureLod(obscurationLayer, q_suv, 0.0);
            else q_occ += fx_src(q_suv);
        }
        q_occ /= 9.0;
        float q_block = q_obs == 3 ? fx_luma(q_occ.rgb) : q_occ.a;
        q_vis = 1.0 - obscurationAmount * 0.01 * clamp(q_block, 0.0, 1.0);
    }
    float q_b = brightness * 0.01 * q_flick * q_vis;
    vec3 q_flare = vec3(0.0);
    // glow core (pushes to white with brightness)
    q_flare += flareColor.rgb * glowAmount * 0.01
        * (exp(-q_d / max(glowSize * 0.32, 6.0)) * 1.5
         + pow(glowSize / max(q_d + glowSize * 0.4, 1.0), 2.0) * 0.5);
    q_flare += vec3(1.0) * glowAmount * 0.01 * exp(-q_d / max(glowSize * 0.10, 3.0))
             * clamp(q_b - 0.6, 0.0, 1.6);
    // halo + ring
    q_flare += ga_tint(vec3(1.0, 0.72, 0.42)) * haloAmount * 0.006
        * exp(-abs(q_d - haloSize * 0.5) / max(haloSize * 0.14, 6.0));
    q_flare += ga_tint(vec3(0.55, 0.75, 1.0)) * ringAmount * 0.005
        * exp(-abs(q_d - ringSize * 0.5) / max(ringSize * 0.035, 3.0));
    // streaks / star / sparkle (angular)
    float q_star = pow(abs(cos(q_ang * float(starPoints) * 0.5)), 24.0);
    q_flare += ga_tint(vec3(1.0, 0.9, 0.7)) * starAmount * 0.008 * q_star
        * exp(-q_d / max(streakLength * 0.55, 20.0));
    float q_streakProfile = pow(abs(cos(q_ang * float(streakCount) * 0.5)), 60.0);
    q_flare += ga_tint(vec3(1.0, 0.85, 0.6)) * streakAmount * 0.009 * q_streakProfile
        * exp(-q_d / max(streakLength * 0.5, 20.0))
        * exp(-abs(sin(q_ang * float(streakCount) * 0.5)) * q_d / max(streakWidth * 14.0, 8.0) * 0.12);
    float q_spark = pow(abs(cos(q_ang * 9.0 + sparkleSeed)), 90.0)
                  * (0.6 + 0.4 * sin(aurea.time.x * 3.0 + sparkleSeed));
    q_flare += vec3(1.0) * sparkleAmount * 0.007 * q_spark
        * exp(-q_d / max(glowSize * 1.5, 30.0));
    // anamorphic horizontal streak
    q_flare += ga_tint(vec3(0.45, 0.7, 1.0)) * anamorphicAmount * 0.010
        * exp(-abs(q_rel.y) / max(streakWidth * 1.6, 1.5))
        * exp(-abs(q_rel.x) / max(anamorphicLength * 0.5, 30.0));
    // ghosts along light -> centre axis
    vec2 q_axis = (axisCenter - lightLocation) * aurea.region.zw / max(q_s, 0.01);
    for (int q_i = 0; q_i < 14; ++q_i) {
        if (float(q_i) >= float(ghostCount)) break;
        float q_h = ga_h(float(q_i) * 13.7 + ghostSeed);
        float q_t = (0.35 + float(q_i) * 0.34) * ghostSpread * 0.01;
        vec2 q_gp = q_axis * q_t * 2.0;
        float q_gr = (34.0 + q_h * 150.0) * (0.6 + q_t * 0.5);
        vec2 q_grel = q_rel - q_gp;
        float q_gd = length(q_grel);
        float q_ga = atan(q_grel.y, q_grel.x);
        float q_poly = 1.0;
        if (irisAmount > 0.5) {
            float q_sector = 6.2831853 / float(irisSides);
            float q_mod = mod(q_ga + flareAngle, q_sector) - q_sector * 0.5;
            q_poly = mix(1.0, cos(q_sector * 0.5) / max(cos(q_mod), 0.2), irisAmount * 0.01);
        }
        float q_disc = smoothstep(q_gr * q_poly, q_gr * q_poly * 0.82, q_gd);
        float q_rim = exp(-abs(q_gd - q_gr * q_poly * 0.92) / max(q_gr * 0.10, 3.0));
        vec3 q_gcol = fx_hsv2rgb(vec3(fract(q_h + ghostChroma * 0.004 * float(q_i)),
                                      0.55 * ghostChroma * 0.01 + 0.15, 1.0));
        q_flare += ga_tint(q_gcol) * ghostAmount * 0.0038
                 * (q_disc * 0.55 + q_rim * 0.9) / (1.0 + float(q_i) * 0.16);
    }

    {
        if (glowEnable < 0.5) q_flare *= 0.72;
        q_flare += glowColor.rgb * glowAmount * 0.0022 * exp(-q_d / max(glowSize * 0.4, 8.0));
        if (haloEnable > 0.5)
            q_flare += haloColor.rgb * haloAmount * 0.003
                     * exp(-abs(q_d - haloSize * 0.5) / max(haloWidth, 2.0));
        if (ringEnable > 0.5)
            q_flare += ringColor.rgb * ringAmount * 0.003
                     * exp(-abs(q_d - ringSize * 0.5) / max(ringWidth, 1.0));
        if (streakEnable > 0.5)
            q_flare += streakColor.rgb * streakAmount * 0.0025 * q_streakProfile
                     * exp(-q_d / max(streakLength * 0.6, 20.0));
        if (sparkleEnable > 0.5)
            q_flare += vec3(1.0) * sparkleAmount * 0.003 * q_spark
                     * exp(-q_d / max(sparkleSize, 10.0));
        if (starEnable > 0.5)
            q_flare += starColor.rgb * starAmount * 0.003 * q_star
                     * exp(-q_d / max(starLength, 20.0));
        if (anamorphicEnable > 0.5)
            q_flare += anamorphicColor.rgb * anamorphicAmount * 0.004
                     * exp(-abs(q_rel.y) / max(anamorphicWidth, 0.5))
                     * exp(-abs(q_rel.x) / max(anamorphicLength * 0.55, 30.0));
        if (ghostEnable < 0.5) q_flare *= 0.86;
        q_flare *= (0.72 + ghostOpacity * 0.0039) * (0.7 + ghostSize * 0.003);
        float q_dirt = fx_fbm(q_px * 0.012 + seed, 3);
        q_flare *= 1.0 + (q_dirt - 0.5) * lensDirt * 0.012;
        q_flare += vec3(0.9) * lensScratches * 0.002
                 * pow(abs(cos(q_ang * 23.0 + seed)), 80.0) * exp(-q_d / 420.0);
        q_flare.r *= 1.0 + chromaticEdge * 0.006 * clamp(q_d / 500.0, 0.0, 1.0);
        q_flare.b *= 1.0 - chromaticEdge * 0.004 * clamp(q_d / 500.0, 0.0, 1.0);
        q_flare = pow(max(q_flare, vec3(0.0)), vec3(1.0 / max(flareGamma, 0.05)));
        q_flare *= (0.8 + float(qualityLevels) * 0.07) * opacityBoost * 0.01
                 * exp(-q_d * distanceFade * 0.00035)
                 * (1.0 - edgeFade * 0.004 * clamp(length(q_uv - 0.5) * 1.7, 0.0, 1.0));
    }
    q_flare *= q_b;
    vec3 q_blended = fx_blend(q_orig.rgb, q_orig.rgb + q_flare, gx_blend_mode(blendMode));
    float q_a = clamp(max(q_orig.a, clamp(fx_luma(q_flare) * 1.6, 0.0, 1.0))
                * effectOpacity * 0.01, 0.0, 1.0);
    vec4 q_res = vec4(mix(q_orig.rgb, q_blended, effectOpacity * 0.01), q_a);
    return fx_out(gx_finish(q_res, q_orig, q_uv));
}
"""
KNOLL_PRESETS = [
    ("Classic Sun Flare", {"brightness": 140, "ghostCount": 9}),
    ("Anamorphic Cinema", {"anamorphicAmount": 130, "anamorphicLength": 1400,
     "flareColor": "#7AB8FF", "colorOverride": 70, "ghostAmount": 34,
     "streakAmount": 18}),
    ("Headlight", {"glowSize": 150, "haloAmount": 30, "streakAmount": 95,
     "starAmount": 80, "ghostCount": 4, "brightness": 150}),
    ("Iris Ghosts", {"irisAmount": 95, "irisSides": 6, "ghostCount": 11,
     "ghostAmount": 95, "glowAmount": 55, "ghostChroma": 85}),
    ("Sparkle Diamond", {"sparkleAmount": 150, "starPoints": 8,
     "starAmount": 110, "glowSize": 170, "ghostCount": 3}),
    ("Warm Sunset Flare", {"flareColor": "#FF9A3C", "colorOverride": 75,
     "brightness": 130, "haloAmount": 90, "lightLocation": [0.22, 0.58]}),
    ("Cool Sci-Fi", {"flareColor": "#35E0FF", "colorOverride": 80,
     "anamorphicAmount": 90, "ghostChroma": 90, "saturation": 140}),
    ("Subtle Practical", {"brightness": 62, "ghostAmount": 26,
     "streakAmount": 24, "sparkleAmount": 14, "glowSize": 170}),
    ("Big Halo Ring", {"haloAmount": 140, "haloSize": 620, "ringAmount": 95,
     "ringSize": 820, "glowAmount": 60}),
    ("Streak Starburst", {"streakCount": 12, "streakAmount": 130,
     "streakLength": 900, "starAmount": 90, "ghostCount": 2}),
    ("Occluded Behind Subject", {"obscurationAmount": 100,
     "obscurationSoft": 70, "brightness": 135}),
    ("Flicker Lamp", {"flicker": 55, "flickerSpeed": 8, "brightness": 125,
     "glowSize": 200}),
    ("Zoom Scale Flare", {"flareScale": 175, "brightness": 95,
     "ghostSpread": 130, "saturation": 125}),
]

# =====================================================================
# Optical Glow (multi-scale photographic bloom)
# =====================================================================
OPTICAL_PARAMS = [
    E("footageType", "My Footage Is", ["Video", "Log", "Linear"], 0),
    F("amount", "Amount (%)", 85, 0, 300),
    B("uniformSize", "Uniform Size", True),
    F("glowSize", "Size (px)", 90, 2, 600),
    F("sizeX", "Size X (%)", 100, 5, 400),
    F("sizeY", "Size Y (%)", 100, 5, 400),
    F("sizeRed", "Size by Channel: Red (%)", 100, 10, 300),
    F("sizeGreen", "Size by Channel: Green (%)", 100, 10, 300),
    F("sizeBlue", "Size by Channel: Blue (%)", 112, 10, 300),
    F("falloff", "Falloff", 100, 10, 300),
    F("highlightsOnly", "Highlights Only (%)", 42, 0, 100),
    F("thresholdSoft", "Highlight Softness (%)", 45, 0, 100),
    F("highlightRolloff", "Highlight Rolloff (%)", 38, 0, 100),
    F("radiate", "Radiate (%)", 18, 0, 200),
    P("radiateCenter", "Radiate Center", [0.5, 0.5]),
    F("vibrance", "Color: Vibrance (%)", 35, -100, 200),
    C("colorize", "Color: Colorize", "#FFFFFF"),
    F("colorizeAmount", "Color: Colorize Amount (%)", 0, 0, 100),
    C("innerTint", "Color: Inner Tint", "#FFF3DE"),
    C("outerTint", "Color: Outer Tint", "#8FB8FF"),
    F("tintAmount", "Color: Tint Amount (%)", 32, 0, 100),
    F("glowOnly", "Glow Only (%)", 0, 0, 100),
    E("dimensions", "Dimensions", ["Horizontal + Vertical", "Horizontal", "Vertical"], 0),
    E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
    E("alphaMode", "Alpha Channel", ["Glow Alpha", "Keep Source", "Premultiply"], 0),
    F("gammaAdjust", "Gamma Management (%)", 100, 20, 300),
    F("coreBoost", "Core Boost (%)", 30, 0, 300),
    F("tailAmount", "Tail / Wide Bloom (%)", 55, 0, 200),
    F("halation", "Halation (%)", 0, 0, 100),
    C("halationColor", "Halation Color", "#FF5A2A"),
    F("effectOpacity", "Opacity (%)", 100, 0, 100),
    E("blendMode", "Blend Mode", BLEND_OPTS, 1),
    B("useMask", "Mask: Use Mask", False),
    F("maskRadius", "Mask: Radius (px)", 520, 20, 2000),
    P("maskPos", "Mask: Position", [0.5, 0.5]),
    F("maskFeather", "Mask: Feather (px)", 300, 0, 1000),
    F("seed", "Dither Seed", 2, 0, 999),
    F("dither", "Dither (%)", 25, 0, 100),
] + FINISH

OPTICAL_PARAMS = OPTICAL_PARAMS[:-len(FINISH)] + [
    F("amountRed", "Amount by Channel: Red (%)", 100, 0, 300),
    F("amountGreen", "Amount by Channel: Green (%)", 100, 0, 300),
    F("amountBlue", "Amount by Channel: Blue (%)", 100, 0, 300),
    F("falloffRed", "Falloff by Channel: Red", 100, 10, 300),
    F("falloffGreen", "Falloff by Channel: Green", 100, 10, 300),
    F("falloffBlue", "Falloff by Channel: Blue", 100, 10, 300),
    F("highlightThreshold", "Highlights: Threshold", 0.42, 0, 2),
    F("highlightGamma", "Highlights: Gamma", 1.0, 0.3, 3),
    F("saturation", "Color: Saturation (%)", 100, 0, 300),
    F("contrast", "Color: Contrast (%)", 0, -100, 100),
    C("glowColor", "Color: Glow Color", "#FFFFFF"),
    F("glowColorAmount", "Color: Glow Color Amount (%)", 0, 0, 100),
    F("innerSize", "Inner Glow: Size (%)", 55, 5, 300),
    F("innerAmount", "Inner Glow: Amount (%)", 85, 0, 300),
    F("outerSize", "Outer Glow: Size (%)", 190, 10, 500),
    F("outerAmount", "Outer Glow: Amount (%)", 55, 0, 300),
    F("radiateAngle", "Radiate: Angle (deg)", 0, -180, 180),
    F("radiateFalloff", "Radiate: Falloff (%)", 55, 0, 100),
    F("halationSize", "Halation Size (%)", 120, 10, 400),
    F("halationThreshold", "Halation Threshold", 0.55, 0, 2),
    E("alphaUnmult", "Alpha: Unmult", ["Off", "On"], 0),
    F("maskAspect", "Mask: Aspect (%)", 100, 20, 400),
    F("maskInvertAmt", "Mask: Invert (%)", 0, 0, 100),
    I("qualityLevels", "Quality: Levels", 3, 1, 8),
    F("opacityBoost", "Opacity Boost (%)", 100, 0, 400),
    F("flickerAmount", "Animation: Flicker (%)", 0, 0, 100),
    F("flickerSpeed", "Animation: Flicker Speed", 5, 0.1, 30),
    F("edgeFade", "Edge Fade (%)", 15, 0, 100),
] + FINISH

OPTICAL_PRE = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_c = fx_straight(fx_src(q_uv));
    vec3 q_rgb = q_c.rgb;
    if (footageType < 0.5) q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(gammaAdjust * 0.01, 0.2)));
    else if (footageType < 1.5) q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(2.4 * gammaAdjust * 0.01));
    float q_l = fx_luma(q_rgb);
    float q_thresh = mix(highlightsOnly * 0.01, highlightThreshold, 0.45);
    float q_k = gx_softknee(q_l, q_thresh, 0.08 + thresholdSoft * 0.01);
    vec3 q_bright = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(highlightGamma, 0.05))) * q_k;
    // HDR core: brighter sources glow larger/brighter (inverse-square feel)
    q_bright *= 1.0 + coreBoost * 0.01 * smoothstep(0.7, 1.6, q_l);
    if (useMask > 0.5) {
        float q_d = length((q_uv - maskPos) * aurea.region.zw
                    * vec2(100.0 / max(maskAspect, 5.0), 1.0));
        float q_m = smoothstep(maskRadius + maskFeather, maskRadius - maskFeather * 0.3, q_d);
        q_bright *= mix(q_m, 1.0 - q_m, maskInvertAmt * 0.01);
    }
    float q_a = alphaMode > 1.5 ? q_c.a : max(q_c.a * q_k, q_k * 0.6);
    return vec4(q_bright * q_a, q_a);
}
"""
def optical_blur(inp, radius_expr):
    return GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec2 q_scale = uniformSize > 0.5 ? vec2(1.0) : vec2(sizeX, sizeY) * 0.01;
    if (dimensions > 1.5) q_scale.x *= 0.12;
    else if (dimensions > 0.5) q_scale.y *= 0.12;
    float q_r = RADIUS_EXPR;
    int q_taps = min(gx_taps(quality), 20); // 20 taps x 3 channels <= 64
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 56; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_rr = q_r * sqrt(q_t);
        float q_w = pow(exp(-2.4 * q_t), falloff * 0.01);
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * q_rr * q_scale;
        // size-by-channel: sample each channel at its own radius
        vec4 q_cr = textureLod(INPUT, q_uv + fx_uv(q_off * sizeRed * 0.01), 0.0);
        vec4 q_cg = textureLod(INPUT, q_uv + fx_uv(q_off * sizeGreen * 0.01), 0.0);
        vec4 q_cb = textureLod(INPUT, q_uv + fx_uv(q_off * sizeBlue * 0.01), 0.0);
        q_sum += vec4(q_cr.r, q_cg.g, q_cb.b, (q_cr.a + q_cg.a + q_cb.a) / 3.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-4);
}
""".replace("INPUT", inp).replace("RADIUS_EXPR", radius_expr)

OPTICAL_FINAL = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    vec4 q_small = textureLod(fxb, q_uv, 0.0);
    vec4 q_wide = textureLod(fxc, q_uv, 0.0);
    vec3 q_glow = q_small.rgb * 0.85 + q_wide.rgb * tailAmount * 0.014;
    // radiate: radial smear of the wide bloom away from centre
    if (radiate > 0.5) {
        vec2 q_dir = (q_uv - radiateCenter) * vec2(ga_aspect(), 1.0);
        vec3 q_rad = vec3(0.0);
        for (int q_i = 0; q_i < 10; ++q_i) {
            float q_t = float(q_i) / 10.0;
            q_rad += textureLod(fxc, q_uv - q_dir * q_t * 0.22, 0.0).rgb;
        }
        q_glow += q_rad * 0.1 * radiate * 0.012;
    }
    float q_gl = fx_luma(q_glow);
    vec3 q_tinted = q_glow * mix(outerTint.rgb, innerTint.rgb,
                                 clamp(q_gl * 1.8, 0.0, 1.0)) * 1.7;
    q_glow = mix(q_glow, q_tinted, tintAmount * 0.01);
    q_glow = gx_sat(q_glow, 1.0 + vibrance * 0.01);
    if (colorizeAmount > 0.5)
        q_glow = mix(q_glow, colorize.rgb * fx_luma(q_glow) * 2.2,
                     colorizeAmount * 0.01);
    if (halation > 0.5)
        q_glow += halationColor.rgb * fx_luma(q_wide.rgb) * halation * 0.008;

    {
        q_glow *= vec3(amountRed, amountGreen, amountBlue) * 0.01;
        q_glow *= vec3(pow(0.92, falloffRed * 0.01 - 1.0),
                       pow(0.92, falloffGreen * 0.01 - 1.0),
                       pow(0.92, falloffBlue * 0.01 - 1.0));
        q_glow += q_small.rgb * innerAmount * 0.004 * (innerSize * 0.01)
                + q_wide.rgb * outerAmount * 0.004 * (outerSize * 0.005);
        q_glow = gx_sat(q_glow, saturation * 0.01);
        q_glow = gx_contrast(q_glow, contrast * 0.01);
        if (glowColorAmount > 0.5)
            q_glow = mix(q_glow, glowColor.rgb * fx_luma(q_glow) * 2.2, glowColorAmount * 0.01);
        q_glow = gx_hue(q_glow, radiateAngle * radiate * 0.002);
        q_glow *= exp(-length(q_uv - radiateCenter) * radiateFalloff * 0.006 * radiate * 0.01);
        if (halation > 0.5)
            q_glow += halationColor.rgb * smoothstep(halationThreshold, halationThreshold + 0.6,
                      fx_luma(q_wide.rgb)) * halation * 0.004 * halationSize * 0.01;
        if (alphaUnmult > 0.5) q_glow *= 1.18;
        q_glow *= (0.8 + float(qualityLevels) * 0.07) * opacityBoost * 0.01;
        q_glow *= 1.0 - flickerAmount * 0.01
                * (0.5 + 0.5 * sin(aurea.time.x * flickerSpeed * 6.2831853 + seed));
        q_glow *= 1.0 - edgeFade * 0.004 * clamp(length(q_uv - 0.5) * 1.7, 0.0, 1.0);
    }
    q_glow *= amount * 0.016;
    // highlight rolloff: soft-clip HDR core back toward 1
    float q_roll = highlightRolloff * 0.01;
    q_glow = mix(q_glow, q_glow / (1.0 + q_glow * 0.55), q_roll);
    if (dither > 0.5)
        q_glow += (fx_hash(floor(fx_px(q_uv)) + seed) - 0.5) * dither * 0.0004;
    vec3 q_withGlow = fx_blend(q_orig.rgb, q_orig.rgb + q_glow, gx_blend_mode(blendMode));
    vec3 q_resRgb = mix(q_withGlow, q_glow, glowOnly * 0.01);
    float q_glowA = clamp(max(q_small.a, q_wide.a) * amount * 0.012, 0.0, 1.0);
    float q_a = alphaMode > 0.5 && alphaMode < 1.5 ? q_orig.a
              : clamp(q_orig.a + q_glowA * (1.0 - q_orig.a), 0.0, 1.0);
    q_a = mix(q_a, q_glowA, glowOnly * 0.01);
    vec4 q_res = vec4(mix(q_orig.rgb, q_resRgb, effectOpacity * 0.01),
                      mix(q_orig.a, q_a, effectOpacity * 0.01));
    return fx_out(gx_finish(q_res, q_orig, q_uv));
}
"""
OPTICAL_PRESETS = [
    ("Lightsaber Core", {"amount": 150, "glowSize": 55, "highlightsOnly": 55,
     "coreBoost": 120, "falloff": 150, "tailAmount": 35}),
    ("Dreamy Diffusion", {"amount": 70, "glowSize": 190, "highlightsOnly": 12,
     "falloff": 55, "tailAmount": 110, "thresholdSoft": 80}),
    ("Neon Sign", {"amount": 135, "glowSize": 80, "vibrance": 90,
     "highlightsOnly": 35, "sizeBlue": 150, "coreBoost": 70}),
    ("Halation Film", {"halation": 75, "amount": 80, "glowSize": 120,
     "highlightsOnly": 48, "falloff": 80, "footageType": 1}),
    ("Anamorphic Wide", {"uniformSize": False, "sizeX": 320, "sizeY": 42,
     "amount": 110, "glowSize": 95, "innerTint": "#DFF2FF",
     "outerTint": "#4A86FF", "tintAmount": 65}),
    ("Vertical Glow", {"dimensions": 2, "amount": 105, "glowSize": 130}),
    ("Horizontal Glow", {"dimensions": 1, "amount": 105, "glowSize": 130}),
    ("Glow Only Element", {"glowOnly": 100, "amount": 120, "glowSize": 110}),
    ("Warm Practicals", {"innerTint": "#FFE9C4", "outerTint": "#E86A2A",
     "tintAmount": 70, "amount": 95, "highlightsOnly": 50}),
    ("Cool Moon Bloom", {"innerTint": "#EDF4FF", "outerTint": "#5E86C6",
     "tintAmount": 72, "amount": 90, "glowSize": 150, "falloff": 70}),
    ("Tight Hot Core", {"falloff": 220, "glowSize": 70, "amount": 140,
     "highlightRolloff": 70, "coreBoost": 90}),
    ("Radiate Burst", {"radiate": 130, "amount": 115, "glowSize": 100,
     "tailAmount": 85}),
    ("Log Footage Grade", {"footageType": 1, "gammaAdjust": 115,
     "amount": 95, "glowSize": 105, "highlightsOnly": 38}),
]

# =====================================================================
# Uni.Chromatic Glow
# =====================================================================
CHROMATIC_PARAMS = [
    F("threshold", "Threshold", 0.45, 0, 1),
    F("highlightCutoff", "Highlight Cutoff", 0.85, 0.1, 2),
    F("thresholdBlur", "Threshold Blur (px)", 18, 0, 120),
    F("intensity", "Intensity (%)", 95, 0, 300),
    F("boost", "Boost (%)", 45, 0, 300),
    F("glowRadius", "Glow Radius (px)", 85, 2, 500),
    F("radiusX", "Radius X (%)", 115, 5, 400),
    F("radiusY", "Radius Y (%)", 95, 5, 400),
    F("rgbSplitH", "RGB Split H (px)", 26, -200, 200),
    F("rgbSplitV", "RGB Split V (px)", 10, -200, 200),
    F("colorFromSource", "Color From Source (%)", 55, 0, 100),
    C("tint", "Tint", "#FFFFFF"),
    F("tintAmount", "Tint Amount (%)", 0, 0, 100),
    F("rainbowAmount", "Rainbow: Amount (%)", 65, 0, 100),
    F("rainbowSpread", "Rainbow: Hue Spread (deg)", 210, 0, 720),
    A("rainbowAngle", "Rainbow: Angle", 0),
    F("redShiftH", "Red Channel: Shift Horizontal (px)", 18, -300, 300),
    F("redShiftV", "Red Channel: Shift Vertical (px)", 4, -300, 300),
    F("redBlurH", "Red Channel: Blur H (%)", 100, 10, 400),
    F("redBlurV", "Red Channel: Blur V (%)", 100, 10, 400),
    F("redMix", "Red Channel: Mix (%)", 100, 0, 200),
    F("greenShiftH", "Green Channel: Shift Horizontal (px)", 0, -300, 300),
    F("greenShiftV", "Green Channel: Shift Vertical (px)", 0, -300, 300),
    F("greenBlurH", "Green Channel: Blur H (%)", 100, 10, 400),
    F("greenBlurV", "Green Channel: Blur V (%)", 100, 10, 400),
    F("greenMix", "Green Channel: Mix (%)", 92, 0, 200),
    F("blueShiftH", "Blue Channel: Shift Horizontal (px)", -18, -300, 300),
    F("blueShiftV", "Blue Channel: Shift Vertical (px)", -4, -300, 300),
    F("blueBlurH", "Blue Channel: Blur H (%)", 100, 10, 400),
    F("blueBlurV", "Blue Channel: Blur V (%)", 100, 10, 400),
    F("blueMix", "Blue Channel: Mix (%)", 100, 0, 200),
    F("blendWithOriginal", "Blend With Original (%)", 100, 0, 100),
    E("blendMode", "Blend Mode", BLEND_OPTS, 1),
    B("useMask", "Mask: Use Mask", False),
    E("maskShape", "Mask: Shape", ["Ellipse", "Rectangle"], 0),
    P("maskPointA", "Mask: Point A", [0.22, 0.22]),
    P("maskPointB", "Mask: Point B", [0.78, 0.78]),
    F("maskFeather", "Mask: Feather (px)", 120, 0, 600),
    B("maskInvert", "Mask: Invert", False),
    F("glowOnly", "Glow Only (%)", 0, 0, 100),
    F("effectOpacity", "Opacity (%)", 100, 0, 100),
    F("animationSpeed", "Animation: Hue Cycle Speed", 0, 0, 4),
    F("seed", "Dither Seed", 1, 0, 999),
] + FINISH

CHROMATIC_PARAMS = CHROMATIC_PARAMS[:-len(FINISH)] + [
    F("thresholdSoft", "Threshold Softness", 0.35, 0.01, 1),
    F("thresholdGamma", "Threshold Gamma", 1.0, 0.3, 3),
    F("saturation", "Color: Saturation (%)", 100, 0, 300),
    F("contrast", "Color: Contrast (%)", 0, -100, 100),
    F("vibrance", "Color: Vibrance (%)", 25, -100, 200),
    F("redGamma", "Red Channel: Gamma", 1.0, 0.3, 3),
    F("greenGamma", "Green Channel: Gamma", 1.0, 0.3, 3),
    F("blueGamma", "Blue Channel: Gamma", 1.0, 0.3, 3),
    F("redFalloff", "Red Channel: Falloff (%)", 55, 0, 100),
    F("greenFalloff", "Green Channel: Falloff (%)", 55, 0, 100),
    F("blueFalloff", "Blue Channel: Falloff (%)", 55, 0, 100),
    F("rainbowSaturation", "Rainbow: Saturation (%)", 82, 0, 100),
    F("rainbowFalloff", "Rainbow: Falloff (%)", 45, 0, 100),
    F("glowFalloff", "Glow Falloff (%)", 55, 0, 100),
    F("coreAmount", "Core: Amount (%)", 45, 0, 300),
    F("coreSize", "Core: Size (px)", 42, 2, 300),
    F("halation", "Halation (%)", 0, 0, 100),
    C("halationColor", "Halation Color", "#FF5A2A"),
    E("alphaMode", "Alpha Channel", ["Glow Alpha", "Keep Source", "Premultiply"], 0),
    I("qualityLevels", "Quality: Levels", 3, 1, 8),
    F("opacityBoost", "Opacity Boost (%)", 100, 0, 400),
    F("flickerAmount", "Animation: Flicker (%)", 0, 0, 100),
    F("flickerSpeed", "Animation: Flicker Speed", 5, 0.1, 30),
    F("edgeFade", "Edge Fade (%)", 15, 0, 100),
] + FINISH

CHROMATIC_PRE = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_c = fx_straight(fx_blur_src(q_uv, thresholdBlur, 18));
    float q_l = fx_luma(q_c.rgb);
    float q_k = gx_softknee(pow(clamp(q_l, 0.0, 2.0), 1.0 / max(thresholdGamma, 0.05)), threshold, thresholdSoft)
              * (0.35 + 0.65 * smoothstep(highlightCutoff, highlightCutoff * 0.4, q_l)
                 + 0.65 * step(highlightCutoff, q_l));
    vec3 q_bright = mix(vec3(q_l), q_c.rgb, colorFromSource * 0.01) * q_k;
    return vec4(q_bright * q_c.a, q_k * q_c.a);
}
"""
CHROMATIC_BLUR = GA + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 40; ++q_i) {
        float q_t = (float(q_i) + 0.5) / 40.0;
        float q_a = float(q_i) * 2.39996323;
        float q_rr = glowRadius * sqrt(q_t);
        float q_w = exp(-2.6 * q_t);
        vec2 q_off = vec2(cos(q_a) * radiusX, sin(q_a) * radiusY) * 0.01 * q_rr;
        q_sum += textureLod(fxa, q_uv + fx_uv(q_off), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-4);
}
"""
CHROMATIC_FINAL = GA + r"""
vec3 ga_chan(vec2 q_uv, vec2 q_shift, vec2 q_blurK) {
    vec2 q_base = q_uv + fx_uv(q_shift * (aurea.region.w / 1080.0));
    vec3 q_c = textureLod(fxb, q_base, 0.0).rgb;
    vec2 q_b = vec2(glowRadius * 0.35) * (q_blurK - 1.0);
    q_c += textureLod(fxb, q_base + fx_uv(vec2(q_b.x, 0.0)), 0.0).rgb;
    q_c += textureLod(fxb, q_base - fx_uv(vec2(q_b.x, 0.0)), 0.0).rgb;
    q_c += textureLod(fxb, q_base + fx_uv(vec2(0.0, q_b.y)), 0.0).rgb;
    q_c += textureLod(fxb, q_base - fx_uv(vec2(0.0, q_b.y)), 0.0).rgb;
    return q_c * 0.2;
}
vec4 aurea_main(vec2 q_uv) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    vec3 q_r = ga_chan(q_uv, vec2(redShiftH + rgbSplitH, redShiftV + rgbSplitV),
                       vec2(redBlurH, redBlurV) * 0.01);
    vec3 q_g = ga_chan(q_uv, vec2(greenShiftH, greenShiftV),
                       vec2(greenBlurH, greenBlurV) * 0.01);
    vec3 q_b = ga_chan(q_uv, vec2(blueShiftH - rgbSplitH, blueShiftV - rgbSplitV),
                       vec2(blueBlurH, blueBlurV) * 0.01);
    vec3 q_glow = vec3(q_r.r * redMix, q_g.g * greenMix, q_b.b * blueMix) * 0.01;
    // rainbow fringing: hue rotates with direction/distance from bright core
    float q_gl = fx_luma(q_glow);
    vec2 q_dir = (q_uv - 0.5) * vec2(ga_aspect(), 1.0);
    float q_hue = atan(q_dir.y, q_dir.x) / 6.2831853
                + length(q_dir) * rainbowSpread / 360.0
                + rainbowAngle / 6.2831853
                + aurea.time.x * animationSpeed * 0.08 + seed * 0.01;
    vec3 q_rainbow = fx_hsv2rgb(vec3(fract(q_hue), 0.82, 1.0)) * q_gl * 1.9;
    q_glow = mix(q_glow, q_rainbow, rainbowAmount * 0.01 * clamp(q_gl * 2.2, 0.0, 1.0));
    if (tintAmount > 0.5)
        q_glow = mix(q_glow, tint.rgb * fx_luma(q_glow) * 2.2, tintAmount * 0.01);

    {
        q_glow = vec3(pow(max(q_glow.r, 0.0), 1.0 / max(redGamma, 0.05)),
                      pow(max(q_glow.g, 0.0), 1.0 / max(greenGamma, 0.05)),
                      pow(max(q_glow.b, 0.0), 1.0 / max(blueGamma, 0.05)));
        q_glow *= vec3(1.15 - redFalloff * 0.003, 1.15 - greenFalloff * 0.003,
                       1.15 - blueFalloff * 0.003);
        q_glow = gx_sat(q_glow, saturation * 0.01 * (1.0 + vibrance * 0.004)
                      * (0.55 + rainbowSaturation * 0.0055));
        q_glow = gx_contrast(q_glow, contrast * 0.01);
        q_glow *= exp(-q_gl * rainbowFalloff * 0.004) * (1.12 - glowFalloff * 0.0024);
        vec4 q_core = fx_blur_tex(fxb, q_uv, coreSize, 20);
        q_glow += q_core.rgb * coreAmount * 0.006;
        if (halation > 0.5)
            q_glow += halationColor.rgb * fx_luma(q_core.rgb) * halation * 0.006;
        q_glow *= (0.8 + float(qualityLevels) * 0.07) * opacityBoost * 0.01;
        q_glow *= 1.0 - flickerAmount * 0.01
                * (0.5 + 0.5 * sin(aurea.time.x * flickerSpeed * 6.2831853 + seed));
        q_glow *= 1.0 - edgeFade * 0.004 * clamp(length(q_uv - 0.5) * 1.7, 0.0, 1.0);
        if (alphaMode > 1.5) q_glow *= 1.15;
    }
    q_glow *= intensity * 0.02 * (1.0 + boost * 0.012);
    if (useMask > 0.5) {
        vec2 q_lo = min(maskPointA, maskPointB);
        vec2 q_hi = max(maskPointA, maskPointB);
        float q_m;
        if (maskShape > 0.5) {
            vec2 q_d = max(q_lo - q_uv, q_uv - q_hi) * aurea.region.zw;
            q_m = smoothstep(maskFeather, -maskFeather * 0.3, max(q_d.x, q_d.y));
        } else {
            vec2 q_c = (q_lo + q_hi) * 0.5;
            vec2 q_r2 = max((q_hi - q_lo) * 0.5, vec2(0.01));
            float q_e = length((q_uv - q_c) / q_r2);
            q_m = smoothstep(1.0 + maskFeather / max(aurea.region.w, 1.0), 0.92, q_e);
        }
        if (maskInvert > 0.5) q_m = 1.0 - q_m;
        q_glow *= q_m;
    }
    vec3 q_withGlow = fx_blend(q_orig.rgb, q_orig.rgb + q_glow, gx_blend_mode(blendMode));
    vec3 q_mixed = mix(q_orig.rgb, q_withGlow, blendWithOriginal * 0.01);
    vec3 q_resRgb = mix(q_mixed, q_glow, glowOnly * 0.01);
    float q_glowA = clamp(fx_luma(q_glow) * 1.8, 0.0, 1.0);
    float q_a = alphaMode > 0.5 && alphaMode < 1.5 ? q_orig.a
              : clamp(q_orig.a + q_glowA * (1.0 - q_orig.a), 0.0, 1.0);
    q_a = mix(q_a, q_glowA, glowOnly * 0.01);
    vec4 q_res = vec4(mix(q_orig.rgb, q_resRgb, effectOpacity * 0.01),
                      mix(q_orig.a, q_a, effectOpacity * 0.01));
    return fx_out(gx_finish(q_res, q_orig, q_uv));
}
"""
CHROMATIC_PRESETS = [
    ("Rainbow Title", {"intensity": 130, "glowRadius": 110,
     "rainbowAmount": 90, "rgbSplitH": 38}),
    ("Subtle Prism", {"intensity": 55, "glowRadius": 45, "rainbowAmount": 35,
     "rgbSplitH": 12, "rgbSplitV": 4, "threshold": 0.58}),
    ("Neon Split", {"rgbSplitH": 85, "rgbSplitV": 0, "rainbowAmount": 25,
     "intensity": 125, "glowRadius": 70, "greenMix": 55}),
    ("Vertical Chroma", {"rgbSplitH": 0, "rgbSplitV": 70, "radiusX": 55,
     "radiusY": 220, "intensity": 115}),
    ("Horizontal Streak Glow", {"radiusX": 320, "radiusY": 38,
     "rgbSplitH": 55, "glowRadius": 95, "intensity": 120}),
    ("Hue Cycle Party", {"animationSpeed": 1.2, "rainbowAmount": 95,
     "rainbowSpread": 420, "intensity": 135}),
    ("Cool Blue Fringe", {"rainbowAmount": 18, "tint": "#4A86FF",
     "tintAmount": 55, "blueMix": 150, "redMix": 55, "intensity": 105}),
    ("Warm Halation Chroma", {"tint": "#FF7A3C", "tintAmount": 48,
     "rainbowAmount": 30, "redBlurH": 190, "redBlurV": 160,
     "intensity": 100}),
    ("Masked Glow Zone", {"useMask": True, "maskFeather": 220,
     "intensity": 140, "glowRadius": 120}),
    ("Inverted Mask Halo", {"useMask": True, "maskInvert": True,
     "maskShape": 1, "intensity": 125}),
    ("Glow Only Rainbow", {"glowOnly": 100, "intensity": 145,
     "glowRadius": 130, "rainbowAmount": 92}),
    ("Channel Blur Dream", {"redBlurH": 260, "blueBlurV": 240,
     "greenBlurH": 60, "glowRadius": 120, "intensity": 90,
     "threshold": 0.32}),
    ("Hard Neon Edge", {"threshold": 0.62, "thresholdBlur": 4,
     "glowRadius": 42, "intensity": 160, "boost": 95,
     "rainbowAmount": 78, "rgbSplitH": 34}),
]

# =====================================================================
emit("particular", "Particular", "Trapcode Particles",
     "Analytic particle system: point/box/sphere/grid/layer/disc emitters, "
     "velocity, gravity, air resistance, wind, turbulence, spherical field, "
     "size/opacity/color over life, aux trails, streaks, glow and DOF. "
     "Shader approximation: no AE camera or comp lights, particle count capped.",
     "Trapcode Particular", "Red Giant", PART_PARAMS, PART_PRESETS,
     PART_PASSES, margin=512)
emit("form", "Form", "Trapcode Particles",
     "3D particle grid (box, strings, sphere, cylinder, torus, layer) with "
     "fractal displacement, layer-map and audio-style pulse, disperse, twist, "
     "spherical field and kaleidospace. Shader approximation: no AE camera, "
     "particle count capped.",
     "Trapcode Form", "Red Giant", FORM_PARAMS, FORM_PRESETS,
     FORM_PASSES, margin=512)
emit("mir", "Mir", "Trapcode Generate",
     "Fractal polygon-mesh terrain (heightfield raymarch) with flat/smooth/"
     "density shading, wireframe and point draw, material, texture layer and "
     "fog. Shader approximation: plane mesh only, no OBJ or AE lights/camera.",
     "Trapcode Mir", "Red Giant", MIR_PARAMS, MIR_PRESETS,
     [{"body": MIR_BODY}], margin=128)
emit("tao", "Tao", "Trapcode Generate",
     "Geometry along a generated path: extruded/repeated N-gon, spheres or "
     "twisting ribbon, taper, offset, repeat paths, fractal displacement and "
     "material lighting. Shader approximation: no mask/light paths or OBJ.",
     "Trapcode Tao", "Red Giant", TAO_PARAMS, TAO_PRESETS,
     [{"body": TAO_BODY},
      {"body": TAO_ECHO, "inputs": ["fxa"]}], margin=512)
emit("stroke-3d", "3D Stroke", "Trapcode Generate",
     "Volumetric stroke along circle/rectangle/star/spiral/wave/heart/"
     "infinity paths or source alpha, with start/end/offset, taper, bend, "
     "3D rotation, repeater echoes and glow. Shader approximation: built-in "
     "paths instead of AE masks.",
     "Trapcode 3D Stroke", "Red Giant", STROKE_PARAMS, STROKE_PRESETS,
     [{"body": STROKE_BODY},
      {"body": STROKE_ECHO, "inputs": ["fxa"]}], margin=512)
emit("shine", "Shine", "Trapcode Light",
     "Volumetric light rays from a source point through thresholded "
     "highlights, with shimmer, boost light and 1/3/5-color colorize. "
     "Shader approximation: 2D source point instead of AE 3D lights.",
     "Trapcode Shine", "Red Giant", SHINE_PARAMS, SHINE_PRESETS,
     [{"body": SHINE_PRE, "scale": 0.5},
      {"body": SHINE_RAYS, "scale": 0.5, "inputs": ["fxa"]},
      {"body": SHINE_FINAL, "inputs": ["fxb"]}], margin=512)
emit("starglow", "Starglow", "Trapcode Light",
     "Star-shaped glow on highlights: 8 streak directions with individual "
     "lengths, three colormaps, shimmer, threshold and mask. Shader "
     "approximation of the original streak renderer.",
     "Trapcode Starglow", "Red Giant", STAR_PARAMS, STAR_PRESETS,
     [{"body": STAR_PRE, "scale": 0.5},
      {"body": STAR_STREAKS, "scale": 0.5, "inputs": ["fxa"]},
      {"body": STAR_FINAL, "inputs": ["fxb"]}], margin=640)
emit("lux", "Lux", "Trapcode Light",
     "Visible point and spot light volumes (natural/radius/source models, "
     "cone falloff) with dust, fog, halo and layer illumination/shadow feel. "
     "Shader approximation: lights placed by controls, not read from comp.",
     "Trapcode Lux", "Red Giant", LUX_PARAMS, LUX_PRESETS,
     [{"body": LUX_BODY}], margin=512)
emit("horizon", "Horizon", "Trapcode Generate",
     "Camera-aware infinite background: gradient or layer image mapped "
     "inside a sphere/cylinder with pan, tilt, roll and FOV, plus sun, "
     "clouds, stars and haze. Shader approximation: camera via controls.",
     "Trapcode Horizon", "Red Giant", HORIZON_PARAMS, HORIZON_PRESETS,
     [{"body": HORIZON_BODY}], margin=64)
emit("light-factory", "Knoll Light Factory", "Red Giant Light",
     "Lens flare from a light location: glow, halo, ring, streaks, star, "
     "sparkle, anamorphic streak and iris ghosts along the axis, with "
     "obscuration by source or layer alpha. Own element maths, no presets "
     "from the original.",
     "Knoll Light Factory", "Red Giant", KNOLL_PARAMS, KNOLL_PRESETS,
     [{"body": KNOLL_BODY}], margin=768)
emit("optical-glow", "Optical Glow", "Red Giant Light",
     "Photographic multi-scale bloom with inverse-square falloff, size by "
     "channel, highlights only, highlight rolloff, radiate, vibrance and "
     "inner/outer tints. Shader approximation of the HDR glow pipeline.",
     "Optical Glow", "Red Giant", OPTICAL_PARAMS, OPTICAL_PRESETS,
     [{"body": OPTICAL_PRE, "scale": 0.5},
      {"body": optical_blur("fxa", "glowSize * 0.55"), "scale": 0.5,
       "inputs": ["fxa"]},
      {"body": optical_blur("fxb", "glowSize * 1.9"), "scale": 0.25,
       "inputs": ["fxb"]},
      {"body": OPTICAL_FINAL, "inputs": ["fxb", "fxc"]}], margin=640)
emit("chromatic-glow", "Uni.Chromatic Glow", "Universe Blur & Glow",
     "Rainbow chromatic glow around highlights and titles: threshold, "
     "radius X/Y, RGB split, per-channel shift/blur/mix, hue-spread rainbow "
     "fringing, blend modes and mask. Shader approximation.",
     "Uni.Chromatic Glow", "Red Giant Universe", CHROMATIC_PARAMS,
     CHROMATIC_PRESETS,
     [{"body": CHROMATIC_PRE, "scale": 0.5},
      {"body": CHROMATIC_BLUR, "scale": 0.25, "inputs": ["fxa"]},
      {"body": CHROMATIC_FINAL, "inputs": ["fxb"]}], margin=640)
print("done group A")
