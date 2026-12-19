#!/usr/bin/env python3
"""CC part F: Cylinder, Environment, Force Motion Blur, Sphere, Spotlight,
Tiler, Time Blend, Time Blend FX, Vector Blur, Vignette, Wide Time.
Research: docs/research/cc_part_f.md. Original controls first, extensions
next, common finishing appended by claude_cycore_common.plug()."""
from claude_cycore_common import plug, preset, F, I, B, E, C, P, A  # noqa: F401


def L(i, label):
    return {"id": i, "type": "layerImage", "label": label}


ROT3 = r"""
vec3 f_rotx(vec3 v, float a) { float c = cos(a); float s = sin(a);
    return vec3(v.x, c * v.y - s * v.z, s * v.y + c * v.z); }
vec3 f_roty(vec3 v, float a) { float c = cos(a); float s = sin(a);
    return vec3(c * v.x + s * v.z, v.y, -s * v.x + c * v.z); }
vec3 f_rotz(vec3 v, float a) { float c = cos(a); float s = sin(a);
    return vec3(c * v.x - s * v.y, s * v.x + c * v.y, v.z); }
vec3 f_euler(vec3 v, vec3 a) {
    return f_rotz(f_roty(f_rotx(v, a.x), a.y), a.z); }
vec3 f_euler_inv(vec3 v, vec3 a) {
    return f_rotx(f_roty(f_rotz(v, -a.z), -a.y), -a.x); }
float f_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 f_ndc(vec2 uv) {
    return vec2((uv.x - 0.5) * 2.0, (0.5 - uv.y) * 2.0 / max(f_aspect(), 0.05));
}
"""

# Blinn-Phong with the original CC light/shading param ids.
SHADE = r"""
vec3 f_light_dir() {
    return normalize(vec3(sin(lightDirection), lightHeight * 0.01,
                          cos(lightDirection)) + vec3(0.0, 0.0, 0.001));
}
vec3 f_shade(vec3 albedo, vec3 n, vec3 viewDir, float termSoft) {
    vec3 ld = f_light_dir();
    float diff = pow(max(dot(n, ld), 0.0), mix(1.6, 0.55, termSoft));
    vec3 hv = normalize(ld + viewDir);
    float shin = exp2(mix(7.5, 1.0, clamp(roughness * 0.01, 0.0, 1.0)));
    float spec = pow(max(dot(n, hv), 0.0), shin);
    vec3 specCol = mix(lightColor.rgb, albedo, clamp(metal * 0.01, 0.0, 1.0));
    float li = lightIntensity * 0.01;
    return albedo * (ambient * 0.01
                     + diffuse * 0.01 * diff * li * lightColor.rgb)
         + specCol * (specular * 0.01 * spec * li);
}
float f_bump_luma(vec2 tuv) { return fx_luma(fx_src(tuv).rgb); }
"""

# ---------------------------------------------------------------- Cylinder
CYL_PARAMS = [
    F("radius", "Radius (%)", 30, 1, 400),
    F("positionX", "Position X", 0, -10000, 10000),
    F("positionY", "Position Y", 0, -10000, 10000),
    F("positionZ", "Position Z", 0, -10000, 10000),
    A("rotationX", "Rotation X", 0), A("rotationY", "Rotation Y", 0),
    A("rotationZ", "Rotation Z", 0),
    E("renderMode", "Render", ["Full", "Outside", "Inside"], 0),
    F("lightIntensity", "Light Intensity", 100, 0, 200),
    C("lightColor", "Light Color", "#FFFFFF"),
    F("lightHeight", "Light Height", 35, -100, 100),
    A("lightDirection", "Light Direction", -45),
    F("ambient", "Ambient", 40, 0, 200),
    F("diffuse", "Diffuse", 60, 0, 200),
    F("specular", "Specular", 60, 0, 200),
    F("roughness", "Roughness", 8, 0, 100),
    F("metal", "Metal", 100, 0, 100),
    # extensions: own camera (was shader3d comp camera) + material/detail
    F("cameraFov", "Camera FOV (deg)", 40, 5, 120),
    F("cameraDistance", "Camera Distance (%)", 320, 60, 1200),
    A("cameraOrbitX", "Camera Orbit X", 0), A("cameraOrbitY", "Camera Orbit Y", 0),
    F("heightScale", "Height Scale (%)", 100, 5, 400),
    F("wrapRepeat", "Wrap Repeat X", 1, 0.1, 12),
    F("textureOffsetX", "Texture Offset X (%)", 0, -200, 200),
    F("textureOffsetY", "Texture Offset Y (%)", 0, -200, 200),
    B("capsVisible", "End Caps", False),
    C("capColor", "Cap Color", "#808080"),
    F("insideBrightness", "Inside Brightness (%)", 70, 0, 300),
    F("rimAmount", "Rim Light (%)", 18, 0, 200),
    C("rimColor", "Rim Color", "#BFD9FF"),
    F("fresnelAmount", "Fresnel Reflection (%)", 12, 0, 100),
    F("bumpAmount", "Bump From Luma (%)", 0, 0, 200),
    F("spinSpeed", "Spin Speed (deg/s)", 0, -360, 360),
    F("shadowAmount", "Ground Shadow (%)", 25, 0, 100),
    F("edgeSoftness", "Edge AA (px)", 1, 0, 4),
    E("backgroundMode", "Background", ["Transparent", "Color", "Layer"], 0),
    C("backgroundColor", "Background Color", "#101018"),
    E("viewMode", "View", ["Result", "Normals", "UV", "Lighting"], 0),
    I("seed", "Random Seed", 1, 0, 9999),
]

CYL_BODY = ROT3 + SHADE + r"""
vec4 f_cyl_ray(vec2 uv) {
    float asp = f_aspect();
    float tanH = tan(radians(cameraFov) * 0.5);
    vec2 ndc = f_ndc(uv);
    vec3 ro = vec3(0.0, 0.0, cameraDistance * 0.01);
    vec3 rd = normalize(vec3(ndc.x * tanH, ndc.y * tanH * asp, -1.0));
    vec3 orb = vec3(cameraOrbitX, cameraOrbitY, 0.0);
    ro = f_euler(ro, orb); rd = f_euler(rd, orb);
    vec3 pos = vec3(positionX / max(aurea.region.z, 1.0) * 2.0,
                    -positionY / max(aurea.region.z, 1.0) * 2.0,
                    -positionZ / max(aurea.region.z, 1.0) * 2.0);
    float spin = radians(spinSpeed) * aurea.time.x;
    vec3 rot = vec3(rotationX, rotationY + spin, rotationZ);
    vec3 lo = f_euler_inv(ro - pos, rot);
    vec3 ld = f_euler_inv(rd, rot);
    float R = max(radius * 0.02, 0.005);
    float halfH = (1.0 / max(asp, 0.05)) * heightScale * 0.01;
    float a = dot(ld.xz, ld.xz);
    float b = dot(lo.xz, ld.xz);
    float c = dot(lo.xz, lo.xz) - R * R;
    float disc = b * b - a * c;
    vec4 bg = vec4(0.0);
    if (backgroundMode > 0.5 && backgroundMode < 1.5)
        bg = vec4(backgroundColor.rgb, 1.0);
    else if (backgroundMode > 1.5) bg = fx_straight(fx_src(uv));
    if (disc < 0.0 || a < 1e-6) {
        // soft ground shadow ellipse under the cylinder
        vec2 sp = vec2(ndc.x - pos.x, (ndc.y + halfH * 0.92) * 2.6);
        float sh = exp(-dot(sp, sp) * 2.2) * shadowAmount * 0.01;
        vec4 outc = bg;
        outc.rgb *= 1.0 - sh * 0.7;
        outc.a = max(outc.a, sh * 0.75);
        if (bg.a < 0.01) outc.rgb = vec3(0.0);
        return outc;
    }
    float sq = sqrt(disc);
    float tNear = (-b - sq) / a;
    float tFar = (-b + sq) / a;
    int mode = int(floor(renderMode + 0.5));
    vec4 result = bg;
    // far (inside) first for Full, then near (outside) composited over
    for (int k = 0; k < 2; ++k) {
        bool farSide = (k == 0);
        if (mode == 1 && farSide) continue;
        if (mode == 2 && !farSide) continue;
        float t = farSide ? tFar : tNear;
        if (t < 0.01) continue;
        vec3 hit = lo + ld * t;
        bool cap = false;
        if (abs(hit.y) > halfH) {
            if (capsVisible < 0.5 || farSide) continue;
            float tc = ((hit.y > 0.0 ? halfH : -halfH) - lo.y)
                       / (abs(ld.y) < 1e-5 ? 1e-5 : ld.y);
            if (tc < 0.01 || tc > t) continue;
            vec3 ch = lo + ld * tc;
            if (dot(ch.xz, ch.xz) > R * R) continue;
            hit = ch; t = tc; cap = true;
        }
        vec3 nObj = cap ? vec3(0.0, sign(hit.y), 0.0)
                        : normalize(vec3(hit.x, 0.0, hit.z));
        if (farSide && !cap) nObj = -nObj;
        vec3 n = f_euler(nObj, rot);
        float theta = atan(hit.x, hit.z);
        vec2 tuv = vec2(0.5 + theta / 6.2831853 * wrapRepeat
                        + textureOffsetX * 0.01,
                        0.5 - hit.y / max(halfH * 2.0, 0.001)
                        + textureOffsetY * 0.01);
        tuv.x = fract(tuv.x);
        vec4 tex = cap ? vec4(capColor.rgb, 1.0) : fx_straight(fx_src(tuv));
        if (bumpAmount > 0.5 && !cap) {
            float e = 0.004;
            float gx = f_bump_luma(tuv + vec2(e, 0.0))
                     - f_bump_luma(tuv - vec2(e, 0.0));
            float gy = f_bump_luma(tuv + vec2(0.0, e))
                     - f_bump_luma(tuv - vec2(0.0, e));
            vec3 tang = f_euler(normalize(vec3(hit.z, 0.0, -hit.x)), rot);
            n = normalize(n + (tang * gx + vec3(0.0, 1.0, 0.0) * gy)
                          * bumpAmount * 0.02);
        }
        vec3 viewDir = normalize(ro - (pos + f_euler(hit, rot)));
        vec3 col = f_shade(tex.rgb, n, viewDir, 0.35);
        if (farSide) col *= insideBrightness * 0.01;
        float fres = pow(1.0 - max(dot(n, viewDir), 0.0), 3.0);
        col += rimColor.rgb * fres * rimAmount * 0.01;
        vec3 refl = reflect(-viewDir, n);
        vec2 ruv = vec2(0.5 + refl.x * 0.5, 0.5 - refl.y * 0.5);
        col += fx_straight(fx_src(ruv)).rgb * fres * fresnelAmount * 0.01;
        int vm = int(floor(viewMode + 0.5));
        if (vm == 1) col = n * 0.5 + 0.5;
        else if (vm == 2) col = vec3(tuv, 0.5);
        else if (vm == 3) col = f_shade(vec3(0.6), n, viewDir, 0.35);
        float alpha = tex.a;
        result = vec4(mix(result.rgb, col, alpha),
                      alpha + result.a * (1.0 - alpha));
        if (!farSide && alpha > 0.99) break;
    }
    return result;
}
vec4 aurea_main(vec2 uv) {
    vec2 px = fx_uv(vec2(max(edgeSoftness, 0.0)));
    float j = fx_hash1(seed) * 6.2831853;
    vec2 o1 = vec2(cos(j), sin(j)) * px * 0.35;
    vec4 sum = f_cyl_ray(uv + o1) + f_cyl_ray(uv - o1)
             + f_cyl_ray(uv + vec2(-o1.y, o1.x))
             + f_cyl_ray(uv - vec2(-o1.y, o1.x));
    vec4 c = sum * 0.25;
    return fx_out(vec4(c.rgb, clamp(c.a, 0.0, 1.0)));
}
"""

CYL_PRESETS = [
    preset("Default"),
    preset("Rotating Label", rotationY=35, spinSpeed=45, renderMode=1, radius=32),
    preset("Chrome Tube", metal=100, specular=160, roughness=2, ambient=15,
           diffuse=35, fresnelAmount=55, rimAmount=40),
    preset("Matte Paper Roll", roughness=85, specular=8, ambient=55,
           diffuse=75, metal=0, radius=38),
    preset("Tunnel Inside", renderMode=2, radius=85, rotationX=90,
           insideBrightness=130),
    preset("Glass Cylinder", ambient=70, diffuse=30, specular=180,
           roughness=3, fresnelAmount=80, rimAmount=70),
    preset("Wide Billboard", radius=160, cameraFov=28, wrapRepeat=0.5),
    preset("Thin Rod", radius=8, heightScale=160, spinSpeed=90),
    preset("Tilted Display", rotationX=-22, rotationZ=14, cameraOrbitY=18,
           shadowAmount=55),
    preset("Warm Stage Light", lightColor="#FFB36B", lightDirection=40,
           lightHeight=70, ambient=18, diffuse=95),
    preset("Cool Rim Product", backgroundMode=1, backgroundColor="#0A1420",
           rimColor="#7FD4FF", rimAmount=85, ambient=25),
    preset("Capped Can", capsVisible=True, capColor="#C8CCD2", radius=34,
           rotationX=18),
    preset("Embossed Wrap", bumpAmount=120, roughness=45, specular=70,
           lightDirection=-70),
    preset("Repeating Pattern", wrapRepeat=4, radius=42, spinSpeed=-30,
           textureOffsetX=25),
]

# ------------------------------------------------------------------ Sphere
SPH_PARAMS = [
    A("rotationX", "Rotation X", 0), A("rotationY", "Rotation Y", 0),
    A("rotationZ", "Rotation Z", 0),
    F("radius", "Radius", 200, 1, 10000),
    P("offsetPoint", "Offset", [0.5, 0.5]),
    E("renderMode", "Render", ["Full", "Outside", "Inside"], 0),
    F("lightIntensity", "Light Intensity", 100, 0, 200),
    C("lightColor", "Light Color", "#FFFFFF"),
    F("lightHeight", "Light Height", 35, -100, 100),
    A("lightDirection", "Light Direction", -45),
    F("ambient", "Ambient", 40, 0, 200),
    F("diffuse", "Diffuse", 60, 0, 200),
    F("specular", "Specular", 60, 0, 200),
    F("roughness", "Roughness", 8, 0, 100),
    F("metal", "Metal", 100, 0, 100),
    F("reflective", "Reflective", 0, 0, 100),
    L("reflectionMap", "Reflection Map"),
    B("internalShadows", "Internal Shadows", False),
    B("transparencyFalloff", "Transparency Falloff", False),
    F("cameraFov", "Camera FOV (deg)", 40, 5, 120),
    F("cameraDistance", "Camera Distance (%)", 340, 60, 1200),
    A("cameraOrbitX", "Camera Orbit X", 0), A("cameraOrbitY", "Camera Orbit Y", 0),
    F("wrapRepeat", "Wrap Repeat X", 1, 0.1, 12),
    F("polePinch", "Pole Pinch (%)", 0, -100, 100),
    F("insideBrightness", "Inside Brightness (%)", 70, 0, 300),
    F("rimAmount", "Rim Light (%)", 15, 0, 200),
    C("rimColor", "Rim Color", "#BFD9FF"),
    F("atmosphereAmount", "Atmosphere Glow (%)", 0, 0, 200),
    C("atmosphereColor", "Atmosphere Color", "#5FA8FF"),
    F("terminatorSoftness", "Terminator Softness (%)", 35, 0, 100),
    F("bumpAmount", "Bump From Luma (%)", 0, 0, 200),
    F("spinSpeed", "Spin Speed (deg/s)", 0, -360, 360),
    F("shadowAmount", "Ground Shadow (%)", 25, 0, 100),
    F("edgeSoftness", "Edge AA (px)", 1, 0, 4),
    E("backgroundMode", "Background", ["Transparent", "Color", "Layer"], 0),
    C("backgroundColor", "Background Color", "#05070F"),
    E("viewMode", "View", ["Result", "Normals", "UV", "Lighting"], 0),
    I("seed", "Random Seed", 1, 0, 9999),
]

SPH_BODY = ROT3 + SHADE + r"""
vec4 f_sph_ray(vec2 uv) {
    float asp = f_aspect();
    float tanH = tan(radians(cameraFov) * 0.5);
    vec2 ndc = f_ndc(uv);
    vec3 ro = vec3(0.0, 0.0, cameraDistance * 0.01);
    vec3 rd = normalize(vec3(ndc.x * tanH, ndc.y * tanH * asp, -1.0));
    vec3 orb = vec3(cameraOrbitX, cameraOrbitY, 0.0);
    ro = f_euler(ro, orb); rd = f_euler(rd, orb);
    vec3 centre = vec3((offsetPoint.x - 0.5) * 2.0,
                       (0.5 - offsetPoint.y) * 2.0 / max(asp, 0.05), 0.0);
    float R = max(radius / max(aurea.region.z, 1.0) * 2.0, 0.005);
    vec3 oc = ro - centre;
    float b = dot(oc, rd);
    float c = dot(oc, oc) - R * R;
    float disc = b * b - c;
    vec4 bg = vec4(0.0);
    if (backgroundMode > 0.5 && backgroundMode < 1.5)
        bg = vec4(backgroundColor.rgb, 1.0);
    else if (backgroundMode > 1.5) bg = fx_straight(fx_src(uv));
    if (disc < 0.0) {
        vec2 sp = vec2(ndc.x - centre.x,
                       (ndc.y - centre.y + R * 0.95) * 2.8);
        float sh = exp(-dot(sp, sp) / max(R * R, 0.01)) * shadowAmount * 0.01;
        float glow = atmosphereAmount * 0.01
                   * exp(-max(length(ndc - centre.xy) - R, 0.0) * 6.0);
        vec4 outc = bg;
        outc.rgb = outc.rgb * (1.0 - sh * 0.7) + atmosphereColor.rgb * glow;
        outc.a = max(outc.a, max(sh * 0.75, clamp(glow, 0.0, 1.0)));
        if (bg.a < 0.01 && glow < 0.01) outc.rgb = vec3(0.0);
        return outc;
    }
    float sq = sqrt(disc);
    float spin = radians(spinSpeed) * aurea.time.x;
    vec3 rot = vec3(rotationX, rotationY + spin, rotationZ);
    int mode = int(floor(renderMode + 0.5));
    vec4 result = bg;
    for (int k = 0; k < 2; ++k) {
        bool farSide = (k == 0);
        if (mode == 1 && farSide) continue;
        if (mode == 2 && !farSide) continue;
        float t = farSide ? (-b + sq) : (-b - sq);
        if (t < 0.01) continue;
        vec3 hit = ro + rd * t;
        vec3 n = normalize(hit - centre);
        vec3 nObj = f_euler_inv(n, rot);
        if (farSide) nObj = -nObj;
        float theta = atan(nObj.x, nObj.z);
        float phi = acos(clamp(nObj.y, -1.0, 1.0));
        vec2 tuv = vec2(fract(0.5 + theta / 6.2831853 * wrapRepeat),
                        phi / 3.14159265);
        tuv.y = clamp(0.5 + (tuv.y - 0.5)
                      * (1.0 + polePinch * 0.004), 0.0, 1.0);
        vec4 tex = fx_straight(fx_src(tuv));
        vec3 nn = farSide ? -n : n;
        if (bumpAmount > 0.5 && !farSide) {
            float e = 0.004;
            float gx = f_bump_luma(tuv + vec2(e, 0.0))
                     - f_bump_luma(tuv - vec2(e, 0.0));
            float gy = f_bump_luma(tuv + vec2(0.0, e))
                     - f_bump_luma(tuv - vec2(0.0, e));
            vec3 tang = normalize(cross(vec3(0.0, 1.0, 0.0), nn)
                                  + vec3(0.001, 0.0, 0.0));
            nn = normalize(nn + (tang * gx
                           + cross(nn, tang) * gy) * bumpAmount * 0.02);
        }
        vec3 viewDir = normalize(ro - hit);
        vec3 col = f_shade(tex.rgb, nn, viewDir,
                           terminatorSoftness * 0.01);
        if (farSide) {
            col *= insideBrightness * 0.01;
            if (internalShadows > 0.5)
                col *= 0.35 + 0.65 * max(dot(nn, f_light_dir()), 0.0);
        }
        float fres = pow(1.0 - max(dot(nn, viewDir), 0.0), 3.0);
        col += rimColor.rgb * fres * rimAmount * 0.01;
        col += atmosphereColor.rgb * fres * atmosphereAmount * 0.006;
        if (reflective > 0.5) {
            vec3 refl = reflect(-viewDir, nn);
            vec2 ruv = vec2(0.5 + atan(refl.x, refl.z) / 6.2831853,
                            acos(clamp(refl.y, -1.0, 1.0)) / 3.14159265);
            vec4 rtex = reflectionMap_connected
                ? fx_straight(textureLod(reflectionMap, fract(ruv), 0.0))
                : fx_straight(fx_src(fract(ruv)));
            col = mix(col, rtex.rgb * (0.4 + 0.6 * fres),
                      reflective * 0.01 * (0.25 + 0.75 * fres));
        }
        int vm = int(floor(viewMode + 0.5));
        if (vm == 1) col = nn * 0.5 + 0.5;
        else if (vm == 2) col = vec3(tuv, 0.5);
        else if (vm == 3) col = f_shade(vec3(0.6), nn, viewDir, 0.35);
        float alpha = tex.a;
        if (transparencyFalloff > 0.5 && !farSide)
            alpha *= 0.25 + 0.75 * max(dot(nn, viewDir), 0.0);
        result = vec4(mix(result.rgb, col, alpha),
                      alpha + result.a * (1.0 - alpha));
        if (!farSide && alpha > 0.99) break;
    }
    return result;
}
vec4 aurea_main(vec2 uv) {
    vec2 px = fx_uv(vec2(max(edgeSoftness, 0.0)));
    float j = fx_hash1(seed + 7.0) * 6.2831853;
    vec2 o1 = vec2(cos(j), sin(j)) * px * 0.35;
    vec4 sum = f_sph_ray(uv + o1) + f_sph_ray(uv - o1)
             + f_sph_ray(uv + vec2(-o1.y, o1.x))
             + f_sph_ray(uv - vec2(-o1.y, o1.x));
    vec4 c = sum * 0.25;
    return fx_out(vec4(c.rgb, clamp(c.a, 0.0, 1.0)));
}
"""

SPH_PRESETS = [
    preset("Default"),
    preset("Planet", rotationX=-15, rotationY=40, ambient=15, diffuse=90,
           specular=20, roughness=40, atmosphereAmount=45, spinSpeed=6),
    preset("Glass Ball", reflective=45, transparencyFalloff=True,
           internalShadows=True, specular=90, roughness=5, ambient=55),
    preset("Chrome Orb", reflective=85, metal=100, specular=170,
           roughness=2, ambient=12, diffuse=30),
    preset("Matte Globe", roughness=80, specular=10, metal=0, ambient=50,
           diffuse=80),
    preset("Moon Phase", ambient=4, diffuse=110, lightDirection=75,
           terminatorSoftness=12, backgroundMode=1),
    preset("Inside Dome", renderMode=2, radius=520, insideBrightness=125,
           cameraFov=65),
    preset("Small Product Ball", radius=110, shadowAmount=60,
           backgroundMode=1, backgroundColor="#14181F", rimAmount=45),
    preset("Embossed Planet", bumpAmount=130, roughness=50, specular=65,
           lightDirection=-70),
    preset("Warm Sunset Globe", lightColor="#FF9A4D", lightHeight=8,
           ambient=20, rimColor="#FFC38A", rimAmount=60),
    preset("Repeating Ornament", wrapRepeat=6, radius=170, spinSpeed=25,
           reflective=25),
    preset("Pole Pinch Art", polePinch=80, rotationX=55, wrapRepeat=2),
    preset("Backlit Halo", lightDirection=170, ambient=22, rimAmount=110,
           atmosphereAmount=80),
    preset("Tilted Axis Spin", rotationZ=23, spinSpeed=40, rotationX=-10,
           shadowAmount=40),
]

# ------------------------------------------------------------- Environment
ENV_PARAMS = [
    L("environment", "Environment"),
    E("mapping", "Mapping", ["Spherical", "Probe", "Vertical Cross"], 0),
    A("horizontalPan", "Horizontal Pan", 0),
    B("filterEnvironment", "Filter Environment", True),
    F("cameraFov", "Camera FOV (deg)", 55, 5, 170),
    A("cameraYaw", "Camera Yaw", 0), A("cameraPitch", "Camera Pitch", 0),
    A("cameraRoll", "Camera Roll", 0),
    A("verticalPan", "Vertical Pan", 0),
    F("zoom", "Zoom (%)", 100, 10, 400),
    F("exposure", "Exposure (%)", 100, 0, 400),
    F("envBlur", "Environment Blur (px)", 0, 0, 60),
    F("horizonLevel", "Horizon Level (%)", 50, 0, 100),
    F("horizonHaze", "Horizon Haze (%)", 12, 0, 100),
    C("hazeColor", "Haze Color", "#C7D6E8"),
    F("skyTintAmount", "Sky Tint (%)", 0, 0, 100),
    C("skyTintColor", "Sky Tint Color", "#7FB2E8"),
    F("groundTintAmount", "Ground Tint (%)", 0, 0, 100),
    C("groundTintColor", "Ground Tint Color", "#5A4A38"),
    F("sunAmount", "Sun Disc (%)", 0, 0, 200),
    A("sunDirection", "Sun Direction", -45),
    F("sunHeight", "Sun Height (%)", 45, -100, 100),
    C("sunColor", "Sun Color", "#FFF2D8"),
    F("sunSize", "Sun Size (deg)", 4, 0.2, 40),
    F("starAmount", "Stars (%)", 0, 0, 100),
    F("polePinch", "Pole Pinch (%)", 0, -100, 100),
    F("seamBlend", "Seam Blend (%)", 35, 0, 100),
    F("chromaticAmount", "Chromatic Aberration (px)", 0, 0, 30),
    F("panSpeed", "Pan Speed (deg/s)", 0, -180, 180),
    F("reflectionFloor", "Reflective Floor (%)", 0, 0, 100),
    E("viewMode", "View", ["Result", "Direction", "Map UV"], 0),
    I("seed", "Random Seed", 1, 0, 9999),
]

ENV_BODY = ROT3 + r"""
vec2 f_env_uv(vec3 d) {
    int m = int(floor(mapping + 0.5));
    if (m == 1) {  // angular probe: radius = angle from -Z axis
        float ang = acos(clamp(-d.z, -1.0, 1.0)) / 3.14159265;
        vec2 xy = length(d.xy) > 1e-5 ? normalize(d.xy) : vec2(0.0, 1.0);
        return vec2(0.5, 0.5) + xy * ang * 0.5 * vec2(1.0, -1.0);
    }
    if (m == 2) {  // vertical cross: 3 wide x 4 tall cube faces
        vec3 ad = abs(d);
        vec2 face; vec2 cell;
        if (ad.y >= ad.x && ad.y >= ad.z) {
            face = d.xz / max(ad.y, 1e-5);
            cell = d.y > 0.0 ? vec2(1.0, 0.0) : vec2(1.0, 2.0);
            if (d.y < 0.0) face.y = -face.y;
        } else if (ad.z >= ad.x) {
            face = vec2(d.x, -d.y) / max(ad.z, 1e-5);
            cell = d.z > 0.0 ? vec2(1.0, 1.0) : vec2(1.0, 3.0);
            if (d.z < 0.0) face.x = -face.x;
        } else {
            face = vec2(d.z, -d.y) / max(ad.x, 1e-5);
            cell = d.x > 0.0 ? vec2(2.0, 1.0) : vec2(0.0, 1.0);
            if (d.x < 0.0) face.x = -face.x;
        }
        return (cell + face * 0.5 + 0.5) / vec2(3.0, 4.0);
    }
    float theta = atan(d.x, -d.z);
    float phi = acos(clamp(d.y, -1.0, 1.0));
    vec2 euv = vec2(0.5 + theta / 6.2831853, phi / 3.14159265);
    euv.y = clamp(0.5 + (euv.y - 0.5) * (1.0 + polePinch * 0.004), 0.0, 1.0);
    return euv;
}
vec4 f_env_sample(vec2 euv) {
    int m = int(floor(mapping + 0.5));
    vec2 suv = euv;
    if (m == 0) suv = vec2(fract(euv.x), clamp(euv.y, 0.001, 0.999));
    else suv = clamp(euv, vec2(0.001), vec2(0.999));
    vec4 c = environment_connected
        ? fx_straight(textureLod(environment, suv, 0.0))
        : fx_straight(fx_src(suv));
    if (m == 0 && seamBlend > 0.5) {
        float edge = smoothstep(0.06, 0.0, min(euv.x, 1.0 - euv.x));
        vec2 alt = vec2(fract(euv.x + 0.5), suv.y);
        vec4 c2 = environment_connected
            ? fx_straight(textureLod(environment, alt, 0.0))
            : fx_straight(fx_src(alt));
        c = mix(c, c2, edge * seamBlend * 0.005);
    }
    return c;
}
vec4 aurea_main(vec2 uv) {
    float asp = f_aspect();
    float tanH = tan(radians(cameraFov) * 0.5) / max(zoom * 0.01, 0.05);
    vec2 ndc = f_ndc(uv);
    vec3 rd = normalize(vec3(ndc.x * tanH, ndc.y * tanH * asp, -1.0));
    rd = f_rotz(rd, cameraRoll);
    rd = f_rotx(rd, cameraPitch);
    float pan = horizontalPan + radians(panSpeed) * aurea.time.x;
    rd = f_roty(rd, cameraYaw + pan);
    rd = f_rotx(rd, verticalPan);
    vec3 d = rd;
    if (reflectionFloor > 0.5 && d.y < 0.0) {
        vec3 refl = vec3(d.x, -d.y, d.z);
        vec4 rc = f_env_sample(f_env_uv(refl));
        vec4 dc = f_env_sample(f_env_uv(d));
        vec4 mixed = mix(dc, rc, reflectionFloor * 0.01
                         * smoothstep(0.0, -0.35, d.y));
        dc = mixed;
        vec3 col0 = dc.rgb * exposure * 0.01;
        return fx_out(vec4(col0, max(dc.a, 0.0)));
    }
    vec2 euv = f_env_uv(d);
    vec4 c = f_env_sample(euv);
    float blurPx = envBlur + (filterEnvironment > 0.5 ? 1.5 : 0.0);
    if (blurPx > 0.5) {
        vec4 sum = c; float wsum = 1.0;
        for (int i = 0; i < 16; ++i) {
            float t = (float(i) + 0.5) / 16.0;
            float ang = float(i) * 2.39996323 + fx_hash1(seed);
            vec2 off = vec2(cos(ang), sin(ang)) * sqrt(t)
                       * blurPx / max(aurea.region.z, 1.0);
            sum += f_env_sample(euv + off) * (1.0 - t * 0.6);
            wsum += 1.0 - t * 0.6;
        }
        c = sum / wsum;
    }
    if (chromaticAmount > 0.1) {
        vec2 off = (uv - 0.5) * chromaticAmount
                   / max(aurea.region.z, 1.0) * 2.0;
        c.r = f_env_sample(euv + off).r;
        c.b = f_env_sample(euv - off).b;
    }
    vec3 col = c.rgb * exposure * 0.01;
    float horizon = horizonLevel * 0.01;
    float haze = exp(-abs(d.y - (0.5 - horizon)) * 7.0)
                 * horizonHaze * 0.01;
    col = mix(col, hazeColor.rgb, clamp(haze, 0.0, 0.9));
    col = mix(col, skyTintColor.rgb,
              skyTintAmount * 0.01 * smoothstep(0.0, 0.7, d.y));
    col = mix(col, groundTintColor.rgb,
              groundTintAmount * 0.01 * smoothstep(0.0, -0.7, d.y));
    if (sunAmount > 0.5) {
        vec3 sd = normalize(vec3(sin(sunDirection), sunHeight * 0.01,
                                 -cos(sunDirection)));
        float cosang = dot(d, sd);
        float disc = smoothstep(cos(radians(sunSize)),
                                cos(radians(sunSize) * 0.7), cosang);
        float halo = pow(max(cosang, 0.0), 24.0) * 0.35;
        col += sunColor.rgb * (disc + halo) * sunAmount * 0.01;
    }
    if (starAmount > 0.5) {
        vec2 cell = floor(euv * vec2(320.0, 160.0));
        float h = fx_hash(cell + seed);
        float star = step(0.997, h) * smoothstep(0.02, 0.3, d.y);
        col += vec3(star) * starAmount * 0.01;
    }
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = d * 0.5 + 0.5;
    else if (vm == 2) col = vec3(euv, 0.5);
    return fx_out(vec4(col, max(c.a, 0.85)));
}
"""

ENV_PRESETS = [
    preset("Default"),
    preset("Wide Vista", cameraFov=95, horizonHaze=25, exposure=115),
    preset("Telephoto Pan", cameraFov=24, zoom=160, panSpeed=8),
    preset("Probe Room", mapping=1, cameraFov=70, cameraYaw=35),
    preset("Cube Cross", mapping=2, cameraFov=60, cameraPitch=-12),
    preset("Sunset Sky", sunAmount=130, sunHeight=12, skyTintAmount=35,
           skyTintColor="#FF9A5C", hazeColor="#FFC9A0", horizonHaze=35),
    preset("Night Stars", exposure=45, starAmount=90, skyTintAmount=40,
           skyTintColor="#0A1830", sunAmount=0),
    preset("Mirror Floor", reflectionFloor=85, cameraPitch=-18,
           horizonHaze=20),
    preset("Soft Dream Env", envBlur=22, exposure=120, chromaticAmount=4),
    preset("Looking Up", cameraPitch=65, cameraFov=100, polePinch=40),
    preset("Ground Level", cameraPitch=-35, groundTintAmount=30,
           horizonLevel=62),
    preset("Rolling Horizon", cameraRoll=18, panSpeed=-12, cameraFov=75),
    preset("Crisp Filtered", filterEnvironment=True, envBlur=2,
           seamBlend=80, exposure=105),
    preset("Unfiltered Raw", filterEnvironment=False, seamBlend=0,
           cameraFov=80),
]


# --------------------------------------------------------------- Spotlight
SPOT_PARAMS = [
    P("fromPoint", "From", [0.25, 0.2]),
    P("toPoint", "To", [0.55, 0.6]),
    F("spotHeight", "Height", 30, 0, 200),
    A("coneAngle", "Cone Angle", 25),
    F("edgeSoftness", "Edge Softness", 50, 0, 100),
    C("spotColor", "Color", "#FFFFFF"),
    F("intensity", "Intensity", 100, 0, 400),
    E("renderMode", "Render",
      ["Light Only", "Light Add", "Light Add+", "Light Shadow",
       "Gel Only", "Gel Add", "Gel Add+", "Gel Shadow"], 3),
    L("gelLayer", "Gel Layer"),
    F("ambientLevel", "Ambient Level (%)", 12, 0, 100),
    F("falloffExponent", "Distance Falloff", 2, 0, 4),
    F("penumbraCurve", "Penumbra Curve", 1, 0.2, 4),
    F("hotspotAmount", "Hotspot (%)", 25, 0, 100),
    F("shadowDarkness", "Shadow Darkness (%)", 85, 0, 100),
    F("gelScale", "Gel Scale (%)", 100, 10, 400),
    A("gelRotation", "Gel Rotation", 0),
    F("gelOffsetX", "Gel Offset X (%)", 0, -100, 100),
    F("gelOffsetY", "Gel Offset Y (%)", 0, -100, 100),
    F("gelBlur", "Gel Blur (px)", 0, 0, 60),
    F("gelAmount", "Gel Amount (%)", 100, 0, 200),
    F("flickerAmount", "Flicker (%)", 0, 0, 100),
    F("flickerSpeed", "Flicker Speed (Hz)", 9, 0, 60),
    F("goboAmount", "Gobo Pattern (%)", 0, 0, 100),
    F("goboScale", "Gobo Scale (%)", 100, 10, 400),
    F("beamHaze", "Beam Haze (%)", 0, 0, 100),
    F("barnDoorAmount", "Barn Doors (%)", 0, 0, 100),
    A("barnDoorAngle", "Barn Door Angle", 0),
    F("irisShape", "Iris Rectangular (%)", 0, 0, 100),
    F("edgeFringe", "Edge Color Fringe (%)", 0, 0, 100),
    C("fringeColor", "Fringe Color", "#FFB36B"),
    F("centerBoost", "Center Boost (%)", 0, 0, 200),
    F("dustAmount", "Dust Motes (%)", 0, 0, 100),
    E("viewMode", "View", ["Result", "Cone Mask", "Gel UV"], 0),
    I("seed", "Random Seed", 1, 0, 9999),
]

SPOT_BODY = r"""
vec4 f_gel_sample(vec2 guv) {
    vec4 c = gelLayer_connected
        ? fx_straight(textureLod(gelLayer, guv, 0.0))
        : fx_straight(fx_src(guv));
    if (gelBlur > 0.5) {
        vec4 sum = c;
        for (int i = 0; i < 8; ++i) {
            float ang = float(i) * 2.39996323 + fx_hash1(seed);
            vec2 off = vec2(cos(ang), sin(ang)) * gelBlur
                       / max(aurea.region.z, 1.0);
            vec2 suv = clamp(guv + off, vec2(0.001), vec2(0.999));
            sum += gelLayer_connected
                ? fx_straight(textureLod(gelLayer, suv, 0.0))
                : fx_straight(fx_src(suv));
        }
        c = sum / 9.0;
    }
    return c;
}
vec4 aurea_main(vec2 uv) {
    float asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 aspv = vec2(asp, 1.0);
    vec3 lightPos = vec3(fromPoint * aspv, spotHeight * 0.01);
    vec3 target = vec3(toPoint * aspv, 0.0);
    vec3 pix = vec3(uv * aspv, 0.0);
    vec3 axis = normalize(target - lightPos + vec3(0.0, 0.0, 0.001));
    vec3 toPix = pix - lightPos;
    float dist = length(toPix);
    vec3 dir = toPix / max(dist, 1e-5);
    float cosang = dot(dir, axis);
    float cone = clamp(abs(coneAngle), 0.01, 1.55);
    float soft = edgeSoftness * 0.01;
    float inner = cos(cone * (1.0 - soft * 0.85));
    float outer = cos(cone);
    float coneMask = smoothstep(outer, inner, cosang);
    coneMask = pow(coneMask, penumbraCurve);
    if (irisShape > 0.5) {
        vec2 rel = (uv - toPoint) * aspv;
        float rect = 1.0 - smoothstep(0.5, 0.72,
                     max(abs(rel.x), abs(rel.y) * 1.4)
                     / max(tan(cone), 0.02) * 0.5);
        coneMask = mix(coneMask, rect * coneMask, irisShape * 0.01);
    }
    if (barnDoorAmount > 0.5) {
        vec2 rel = fx_rot((uv - toPoint) * aspv, barnDoorAngle);
        float door = smoothstep(0.0, 0.25,
                     abs(rel.x) / max(tan(cone), 0.02)
                     + barnDoorAmount * 0.004);
        coneMask *= mix(1.0, door, barnDoorAmount * 0.01);
    }
    float targetDist = length(target - lightPos);
    float atten = pow(targetDist / max(dist, 1e-4), falloffExponent);
    float incidence = clamp(lightPos.z / max(dist, 1e-4), 0.0, 1.0);
    float hot = 1.0 + hotspotAmount * 0.01
                * pow(max(cosang, 0.0), 18.0);
    float flick = 1.0 + flickerAmount * 0.01 * 0.5
        * (fx_noise(vec2(aurea.time.x * flickerSpeed, seed)) - 0.5) * 2.0;
    float lightAmt = coneMask * atten * incidence * hot * flick
                     * intensity * 0.01;
    lightAmt *= 1.0 + centerBoost * 0.01
                * exp(-dot(uv - toPoint, uv - toPoint) * 9.0);
    // gel projection: coordinates in the plane through To, facing the light
    vec3 side = normalize(cross(axis, vec3(0.0, 1.0, 0.0))
                          + vec3(0.001, 0.0, 0.0));
    vec3 upv = cross(side, axis);
    vec3 rel3 = pix - target;
    vec2 guv = vec2(dot(rel3, side), dot(rel3, upv))
               / max(tan(cone) * targetDist, 0.01) * 0.5
               / max(gelScale * 0.01, 0.05) + 0.5;
    guv = fx_rot(guv - 0.5, gelRotation) + 0.5
          + vec2(gelOffsetX, gelOffsetY) * 0.01;
    vec4 gel = f_gel_sample(clamp(guv, vec2(0.001), vec2(0.999)));
    float gelIn = step(0.0, guv.x) * step(guv.x, 1.0)
                * step(0.0, guv.y) * step(guv.y, 1.0);
    if (goboAmount > 0.5) {
        float g = fx_fbm(guv * 6.0 * goboScale * 0.01 + seed, 4);
        lightAmt *= mix(1.0, smoothstep(0.25, 0.75, g),
                        goboAmount * 0.01);
    }
    vec4 src = fx_straight(fx_src(uv));
    vec3 lightCol = spotColor.rgb * lightAmt;
    float fringe = edgeFringe * 0.01 * coneMask * (1.0 - coneMask) * 4.0;
    lightCol += fringeColor.rgb * fringe;
    vec3 gelCol = gel.rgb * gelAmount * 0.01 * lightAmt * gelIn;
    int mode = int(floor(renderMode + 0.5));
    vec3 col; float alpha = src.a;
    float amb = ambientLevel * 0.01;
    if (mode == 0) col = src.rgb * (amb + lightCol);
    else if (mode == 1) col = src.rgb + lightCol * src.a;
    else if (mode == 2) col = src.rgb + lightCol * (0.6 + src.rgb);
    else if (mode == 3) {
        float keep = mix(1.0 - shadowDarkness * 0.01, 1.0,
                         clamp(lightAmt, 0.0, 1.0));
        col = src.rgb * keep * (0.35 + 0.65 * spotColor.rgb)
            + src.rgb * lightCol * 0.6;
    }
    else if (mode == 4) { col = gelCol; alpha = max(src.a, gel.a * coneMask); }
    else if (mode == 5) col = src.rgb + gelCol;
    else if (mode == 6) col = src.rgb + gelCol * (0.6 + src.rgb);
    else {
        float keep = mix(1.0 - shadowDarkness * 0.01, 1.0,
                         clamp(lightAmt, 0.0, 1.0));
        col = src.rgb * keep + gelCol * 0.8;
    }
    if (beamHaze > 0.5) {
        float beam = coneMask * exp(-dist * 0.8) * beamHaze * 0.01;
        col += spotColor.rgb * beam * 0.35;
        alpha = max(alpha, clamp(beam, 0.0, 1.0));
    }
    if (dustAmount > 0.5) {
        vec2 cell = floor(uv * vec2(220.0, 140.0)
                          + aurea.time.x * vec2(3.0, -7.0));
        float mote = step(0.996, fx_hash(cell + seed)) * coneMask;
        col += spotColor.rgb * mote * dustAmount * 0.01;
    }
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = vec3(coneMask);
    else if (vm == 2) col = vec3(guv, gelIn * 0.7);
    return fx_out(vec4(col, alpha));
}
"""

SPOT_PRESETS = [
    preset("Default"),
    preset("Stage Spot", renderMode=3, coneAngle=18, edgeSoftness=30,
           intensity=150, ambientLevel=4, shadowDarkness=92),
    preset("Slide Projector", renderMode=5, coneAngle=30, edgeSoftness=10,
           gelScale=85, intensity=130),
    preset("Gel Shadow Play", renderMode=7, coneAngle=34, edgeSoftness=45,
           gelBlur=6),
    preset("Flashlight Beam", renderMode=1, coneAngle=12, edgeSoftness=55,
           hotspotAmount=70, beamHaze=45, dustAmount=35),
    preset("Warm Theatre", spotColor="#FFB36B", intensity=170,
           ambientLevel=8, fringeColor="#FF7A3C", edgeFringe=45),
    preset("Cool Follow Spot", spotColor="#BFD9FF", coneAngle=16,
           edgeSoftness=70, centerBoost=60),
    preset("Gobo Window", goboAmount=85, goboScale=130, coneAngle=38,
           edgeSoftness=25, renderMode=3),
    preset("Flickering Bulb", flickerAmount=65, flickerSpeed=13,
           intensity=140, spotColor="#FFD9A0"),
    preset("Barn Door Slit", barnDoorAmount=80, barnDoorAngle=25,
           coneAngle=40, renderMode=0),
    preset("Rectangular Iris", irisShape=90, coneAngle=32,
           edgeSoftness=35, renderMode=3),
    preset("High Noon Pool", spotHeight=160, coneAngle=22, intensity=180,
           falloffExponent=1.2, ambientLevel=25),
    preset("Low Raking Light", spotHeight=6, coneAngle=28,
           falloffExponent=3, hotspotAmount=55, renderMode=2),
    preset("Gel Kaleidoscope", renderMode=6, gelScale=45, gelRotation=30,
           coneAngle=42, gelAmount=140),
]

# ------------------------------------------------------------------- Tiler
TILER_PARAMS = [
    F("tileScale", "Scale", 50, 1, 100),
    P("centerPoint", "Center", [0.5, 0.5]),
    F("blendWithOriginal", "Blend w. Original", 0, 0, 100),
    F("tileScaleY", "Scale Y (%)", 100, 10, 400),
    F("offsetX", "Offset X (%)", 0, -100, 100),
    F("offsetY", "Offset Y (%)", 0, -100, 100),
    E("mirrorMode", "Mirror Tiles",
      ["None", "Mirror X", "Mirror Y", "Mirror Both", "Alternate Rotate"], 0),
    F("gapAmount", "Tile Gap (%)", 0, 0, 60),
    C("gapColor", "Gap Color", "#000000"),
    F("cornerRound", "Corner Round (%)", 0, 0, 50),
    F("tileRotation", "Tile Rotation (deg)", 0, -180, 180),
    F("rotationVariation", "Rotation Variation (deg)", 0, 0, 90),
    F("scaleVariation", "Scale Variation (%)", 0, 0, 80),
    F("hueVariation", "Hue Variation (deg)", 0, 0, 360),
    F("brightnessVariation", "Brightness Variation (%)", 0, 0, 100),
    F("unfoldAmount", "Unfold (%)", 0, 0, 100),
    F("unfoldSpread", "Unfold Spread (%)", 60, 0, 300),
    F("unfoldRotation", "Unfold Rotation (deg)", 0, -180, 180),
    F("waveAmount", "Wave Offset (%)", 0, 0, 100),
    F("waveSpeed", "Wave Speed (Hz)", 0.5, 0, 10),
    F("zoomAmount", "Zoom Animation (%)", 0, 0, 100),
    F("zoomSpeed", "Zoom Speed (Hz)", 0.25, 0, 5),
    F("seamSoftness", "Seam Softness (px)", 1, 0, 20),
    F("tileShadow", "Tile Shadow (%)", 0, 0, 100),
    F("checkerTint", "Checker Tint (%)", 0, 0, 100),
    C("checkerColor", "Checker Color", "#FFFFFF"),
    F("radialFade", "Radial Fade (%)", 0, 0, 100),
    E("edgeMode", "Tile Edge", ["Repeat", "Clamp", "Transparent"], 0),
    E("viewMode", "View", ["Result", "Tile ID", "Tile UV"], 0),
    I("seed", "Random Seed", 1, 0, 9999),
]

TILER_BODY = r"""
vec4 aurea_main(vec2 uv) {
    float zoomAnim = 1.0 + zoomAmount * 0.01 * 0.5
        * sin(aurea.time.x * zoomSpeed * 6.2831853);
    vec2 tileSize = vec2(tileScale * 0.01,
                         tileScale * 0.01 * tileScaleY * 0.01)
                    * zoomAnim;
    tileSize = max(tileSize, vec2(0.005));
    vec2 rel = uv - centerPoint + vec2(offsetX, offsetY) * 0.01;
    vec2 grid = rel / tileSize;
    vec2 tileId = floor(grid + 0.5);
    float distC = length(tileId);
    vec2 unfoldOff = tileId * unfoldSpread * 0.01 * unfoldAmount * 0.01
                     * tileSize;
    vec2 local = grid - tileId - unfoldOff / tileSize;
    float wave = sin(aurea.time.x * waveSpeed * 6.2831853
                     + (tileId.x + tileId.y) * 1.7) * waveAmount * 0.002;
    local.y += wave;
    float h1 = fx_hash(tileId + seed);
    float h2 = fx_hash(tileId * 1.37 + seed + 19.0);
    float rot = radians(tileRotation + unfoldRotation * unfoldAmount * 0.01
                * clamp(distC, 0.0, 3.0)
                + (h1 - 0.5) * 2.0 * rotationVariation);
    local = fx_rot(local, rot);
    float sv = 1.0 + (h2 - 0.5) * 2.0 * scaleVariation * 0.01;
    local /= max(sv, 0.1);
    vec2 tuv = local + 0.5;
    int mm = int(floor(mirrorMode + 0.5));
    bool oddX = mod(abs(tileId.x), 2.0) > 0.5;
    bool oddY = mod(abs(tileId.y), 2.0) > 0.5;
    if ((mm == 1 || mm == 3) && oddX) tuv.x = 1.0 - tuv.x;
    if ((mm == 2 || mm == 3) && oddY) tuv.y = 1.0 - tuv.y;
    if (mm == 4 && oddX != oddY) tuv = vec2(tuv.y, 1.0 - tuv.x);
    vec2 edgeUv = tuv;
    int em = int(floor(edgeMode + 0.5));
    if (em == 0) edgeUv = fract(tuv);
    else if (em == 1) edgeUv = clamp(tuv, vec2(0.001), vec2(0.999));
    vec4 c = fx_straight(fx_src(edgeUv));
    if (em == 2) {
        float inside = step(0.0, tuv.x) * step(tuv.x, 1.0)
                     * step(0.0, tuv.y) * step(tuv.y, 1.0);
        c.a *= inside;
    }
    if (seamSoftness > 0.5) {
        vec2 px = fx_uv(vec2(seamSoftness));
        vec4 c2 = fx_straight(fx_src(clamp(edgeUv + px, 0.0, 1.0)));
        vec4 c3 = fx_straight(fx_src(clamp(edgeUv - px, 0.0, 1.0)));
        float nearSeam = 1.0 - smoothstep(0.0, 0.06,
                         min(min(tuv.x, 1.0 - tuv.x),
                             min(tuv.y, 1.0 - tuv.y)));
        c = mix(c, (c + c2 + c3) / 3.0, nearSeam * 0.7);
    }
    vec2 centred = abs(local) * 2.0;
    float gap = gapAmount * 0.01;
    float inTile = 1.0 - smoothstep(1.0 - gap - 0.02, 1.0 - gap,
                                    max(centred.x, centred.y));
    if (cornerRound > 0.5) {
        vec2 q = centred - (1.0 - cornerRound * 0.02);
        float rd = length(max(q, vec2(0.0)));
        inTile *= 1.0 - smoothstep(cornerRound * 0.02 - 0.02,
                                   cornerRound * 0.02, rd);
    }
    float shadow = tileShadow * 0.01
        * smoothstep(0.75, 1.0, centred.y) * inTile;
    vec3 col = c.rgb;
    col *= 1.0 + (h1 - 0.5) * 2.0 * brightnessVariation * 0.01;
    if (hueVariation > 0.5) {
        vec3 hsv = fx_rgb2hsv(max(col, vec3(0.0)));
        hsv.x = fract(hsv.x + (h2 - 0.5) * hueVariation / 360.0);
        col = fx_hsv2rgb(hsv);
    }
    if (checkerTint > 0.5 && oddX != oddY)
        col = mix(col, checkerColor.rgb, checkerTint * 0.01);
    col *= 1.0 - shadow * 0.6;
    col = mix(gapColor.rgb, col, inTile);
    float alpha = mix(1.0, c.a, inTile);
    if (gapAmount < 0.5 && cornerRound < 0.5) alpha = c.a;
    float fade = 1.0 - radialFade * 0.01
                 * smoothstep(0.4, 2.2, distC);
    col *= fade;
    vec4 orig = fx_straight(fx_src(uv));
    float bw = blendWithOriginal * 0.01;
    col = mix(col, orig.rgb, bw);
    alpha = mix(alpha, orig.a, bw);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = vec3(h1, h2, fract(tileId.x * 0.31 + tileId.y * 0.17));
    else if (vm == 2) col = vec3(fract(tuv), inTile);
    return fx_out(vec4(col, alpha));
}
"""

TILER_PRESETS = [
    preset("Default"),
    preset("Four Up", tileScale=50),
    preset("Nine Grid", tileScale=34, gapAmount=4, cornerRound=8),
    preset("Dense Pattern", tileScale=14, mirrorMode=3, seamSoftness=2),
    preset("Mirror Kaleidoscope", tileScale=38, mirrorMode=3,
           hueVariation=40),
    preset("Photo Wall", tileScale=26, gapAmount=10, gapColor="#F2EFE8",
           tileShadow=45, brightnessVariation=12),
    preset("Unfolding Tiles", tileScale=30, unfoldAmount=70,
           unfoldSpread=90, unfoldRotation=24, gapAmount=6),
    preset("Scattered Cards", tileScale=32, rotationVariation=26,
           scaleVariation=25, gapAmount=14, tileShadow=55),
    preset("Checker Pop", tileScale=25, checkerTint=45,
           checkerColor="#FFD23C", mirrorMode=1),
    preset("Rainbow Grid", tileScale=22, hueVariation=300,
           brightnessVariation=20),
    preset("Wave Wall", tileScale=28, waveAmount=70, waveSpeed=1.2,
           gapAmount=5),
    preset("Breathing Zoom", tileScale=40, zoomAmount=55, zoomSpeed=0.4,
           mirrorMode=3),
    preset("Blend Ghost Tiles", tileScale=36, blendWithOriginal=55,
           radialFade=60),
    preset("Rotated Mosaic", tileScale=30, mirrorMode=4,
           tileRotation=12, gapAmount=8, cornerRound=20),
]

# ---------------------------------------------------------------- Vignette
VIG_PARAMS = [
    F("amount", "Amount", 50, -100, 200),
    A("angleOfView", "Angle of View", 90),
    P("centerPoint", "Center", [0.5, 0.5]),
    F("pinHighlights", "Pin Highlights", 0, 0, 100),
    F("feather", "Feather (%)", 55, 0, 100),
    F("sizeAmount", "Size (%)", 100, 10, 300),
    F("roundness", "Roundness (%)", 100, 10, 300),
    A("shapeRotation", "Shape Rotation", 0),
    E("shapeMode", "Shape",
      ["Lens (cos4)", "Ellipse", "Rectangle", "Diamond"], 0),
    F("falloffCurve", "Falloff Curve", 1, 0.2, 4),
    C("vigColor", "Vignette Color", "#000000"),
    F("colorAmount", "Color Amount (%)", 100, 0, 100),
    E("blendMode", "Blend",
      ["Multiply", "Normal", "Screen", "Overlay", "Soft Light"], 0),
    F("highlightThreshold", "Highlight Threshold (%)", 65, 0, 100),
    F("highlightSoftness", "Highlight Softness (%)", 30, 0, 100),
    F("shadowTintAmount", "Shadow Tint (%)", 0, 0, 100),
    C("shadowTintColor", "Shadow Tint Color", "#1A2438"),
    F("centerBrighten", "Center Brighten (%)", 0, -100, 200),
    F("edgeSaturation", "Edge Saturation (%)", 100, 0, 300),
    F("edgeBlur", "Edge Blur (px)", 0, 0, 60),
    F("anamorphic", "Anamorphic Stretch (%)", 100, 25, 400),
    F("ditherAmount", "Dither (%)", 18, 0, 100),
    B("invertShape", "Invert (Bright Edges)", False),
    F("pulseRate", "Pulse Rate (Hz)", 0, 0, 10),
    F("pulseDepth", "Pulse Depth (%)", 0, 0, 100),
    F("offsetX", "Offset X (%)", 0, -50, 50),
    F("offsetY", "Offset Y (%)", 0, -50, 50),
    F("edgeGlow", "Edge Glow (%)", 0, 0, 200),
    C("edgeGlowColor", "Edge Glow Color", "#FFD9A0"),
    F("cornerBoost", "Corner Boost (%)", 0, 0, 200),
    E("viewMode", "View", ["Result", "Mask", "Falloff"], 0),
    I("seed", "Random Seed", 1, 0, 9999),
]

VIG_BODY = r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    float asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 centre = centerPoint + vec2(offsetX, offsetY) * 0.01;
    vec2 rel = (uv - centre) * vec2(asp, 1.0);
    rel = fx_rot(rel, shapeRotation);
    rel.x *= 100.0 / max(anamorphic, 1.0);
    rel.y *= 100.0 / max(roundness, 1.0);
    float r = length(rel) * 2.0 / max(sizeAmount * 0.01, 0.05);
    int sm = int(floor(shapeMode + 0.5));
    float shapeR = r;
    if (sm == 2) shapeR = max(abs(rel.x), abs(rel.y)) * 2.0
                          / max(sizeAmount * 0.01, 0.05);
    else if (sm == 3) shapeR = (abs(rel.x) + abs(rel.y)) * 1.5
                               / max(sizeAmount * 0.01, 0.05);
    float aov = clamp(abs(angleOfView), 0.05, 3.05);
    float theta = atan(shapeR * tan(aov * 0.5));
    float cos4 = pow(cos(theta), 4.0);
    float lensMask = 1.0 - cos4;
    float featherMask = smoothstep(1.0 - feather * 0.012,
                                   1.15 + feather * 0.006, shapeR);
    float mask = sm == 0 ? lensMask : featherMask;
    mask = pow(clamp(mask, 0.0, 1.0), falloffCurve);
    if (invertShape > 0.5) mask = 1.0 - mask;
    float pulse = 1.0 + pulseDepth * 0.01
        * sin(aurea.time.x * pulseRate * 6.2831853 + fx_hash1(seed) * 6.28);
    float amt = amount * 0.01 * pulse;
    float luma = fx_luma(src.rgb);
    float pin = pinHighlights * 0.01 * smoothstep(
        highlightThreshold * 0.01,
        highlightThreshold * 0.01 + max(highlightSoftness * 0.01, 0.01),
        luma);
    float effMask = mask * (1.0 - pin);
    vec3 col = src.rgb;
    if (edgeBlur > 0.5 && effMask > 0.02) {
        vec4 blurred = fx_blur_src(uv, edgeBlur * effMask, 24);
        col = mix(col, fx_straight(blurred).rgb, effMask * 0.85);
    }
    float grey = fx_luma(col);
    col = mix(vec3(grey), col,
              mix(1.0, edgeSaturation * 0.01, effMask));
    vec3 vigCol = mix(col, vigColor.rgb, colorAmount * 0.01);
    int bm = int(floor(blendMode + 0.5));
    float fxMode = bm == 1 ? 0.0 : bm == 2 ? 3.0 : bm == 3 ? 4.0
                 : bm == 4 ? 5.0 : 2.0;
    vec3 blended = fx_blend(col, vigCol, fxMode);
    float k = clamp(abs(amt), 0.0, 2.0) * effMask;
    if (amt >= 0.0) {
        col = mix(col, blended, clamp(k, 0.0, 1.0));
        if (k > 1.0) col *= max(2.0 - k, 0.0);
    } else {
        col = col * (1.0 + abs(amt) * effMask * 1.6)
            + vigColor.rgb * abs(amt) * effMask * 0.25;
    }
    col = mix(col, shadowTintColor.rgb,
              shadowTintAmount * 0.01 * effMask
              * (1.0 - smoothstep(0.0, 0.45, luma)));
    float corner = pow(abs(rel.x * rel.y) * 4.0, 1.5);
    col *= 1.0 - cornerBoost * 0.01 * clamp(corner, 0.0, 1.0) * effMask;
    col += edgeGlowColor.rgb * edgeGlow * 0.01 * effMask
           * smoothstep(0.35, 1.0, luma);
    float centreGlow = exp(-r * r * 2.2) * centerBrighten * 0.01;
    col *= 1.0 + centreGlow;
    if (ditherAmount > 0.5) {
        float d = fx_hash(floor(fx_px(uv)) + seed) - 0.5;
        col += d * ditherAmount * 0.01 * 0.02 * effMask;
    }
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = vec3(effMask);
    else if (vm == 2) col = vec3(cos4);
    return fx_out(vec4(col, src.a));
}
"""

VIG_PRESETS = [
    preset("Default"),
    preset("Wide Lens", amount=85, angleOfView=120, feather=45),
    preset("Remove Vignetting", amount=-45, angleOfView=100),
    preset("Cinematic Focus", amount=95, angleOfView=75, feather=70,
           pinHighlights=55, centerBrighten=18),
    preset("Portrait Glow", amount=60, sizeAmount=80, centerBrighten=35,
           feather=85, pinHighlights=70),
    preset("Hard Tunnel", amount=130, feather=12, shapeMode=1,
           sizeAmount=75),
    preset("Rectangular Frame", shapeMode=2, amount=90, feather=35,
           roundness=75),
    preset("Diamond Spotlight", shapeMode=3, amount=100, feather=50,
           centerBrighten=25),
    preset("Warm Corners", vigColor="#2A1408", colorAmount=85,
           blendMode=1, amount=80),
    preset("Blue Shadow Tint", shadowTintAmount=55, amount=75,
           angleOfView=95),
    preset("Dreamy Edge Blur", edgeBlur=26, amount=55, feather=80,
           edgeSaturation=70),
    preset("Anamorphic Oval", anamorphic=210, amount=85, feather=60),
    preset("Bright Edges", invertShape=True, amount=70, feather=65),
    preset("Breathing Vignette", amount=80, pulseRate=0.4, pulseDepth=45,
           feather=70),
]

# ------------------------------------------------- shared optical-flow pass
# Half-res velocity estimate from current vs history (normal-flow /
# Lucas-Kanade style, averaged over a neighbourhood). Encoded in fxa:
# rg = velocity / maxVelocity * 0.5 + 0.5, b = confidence, a = 1.
FLOW_PASS = r"""
vec2 f_vel_at(vec2 uv, vec2 step) {
    float cC = fx_luma(fx_src(uv).rgb);
    float cX = fx_luma(fx_src(uv + vec2(step.x, 0.0)).rgb);
    float cY = fx_luma(fx_src(uv + vec2(0.0, step.y)).rgb);
    float hC = fx_luma(textureLod(aurea_history, uv, 0.0).rgb);
    vec2 grad = vec2(cX - cC, cY - cC) / max(step.x, 1e-5);
    float dt = cC - hC;
    float denom = dot(grad, grad) + 0.08;
    vec2 vel = -dt * grad / denom;
    return vel / max(aurea.region.z, 1.0) * flowStrength;
}
vec4 aurea_main(vec2 uv) {
    vec2 px = fx_uv(vec2(1.0));
    vec2 step = px * max(flowDetail, 1.0);
    vec2 sum = vec2(0.0); float wsum = 0.0;
    float rad = max(flowSmoothing, 0.0);
    for (int i = 0; i < 9; ++i) {
        vec2 off = vec2(float(i % 3) - 1.0, float(i / 3) - 1.0)
                   * px * rad;
        float w = i == 4 ? 2.0 : 1.0;
        sum += f_vel_at(uv + off, step) * w;
        wsum += w;
    }
    vec2 vel = sum / max(wsum, 1.0);
    vel += vec2(manualVelocityX, manualVelocityY);
    float speed = length(vel);
    if (speed < velocityThreshold) vel = vec2(0.0);
    vel = vel * min(1.0, maxVelocity / max(speed, 1e-4));
    float conf = clamp(speed / max(maxVelocity, 1.0), 0.0, 1.0);
    return vec4(vel / max(maxVelocity, 1.0) * 0.5 + 0.5, conf, 1.0);
}
"""

FLOW_PARAMS = [
    F("manualVelocityX", "Manual Velocity X (px/f)", 0, -200, 200),
    F("manualVelocityY", "Manual Velocity Y (px/f)", 0, -200, 200),
    F("flowStrength", "Flow Strength (%)", 100, 0, 400),
    F("flowSmoothing", "Flow Smoothing (px)", 6, 0, 40),
    F("flowDetail", "Flow Detail (px)", 2, 1, 16),
    F("maxVelocity", "Max Velocity (px/f)", 120, 4, 600),
    F("velocityThreshold", "Velocity Threshold (px/f)", 0.4, 0, 20),
]

# -------------------------------------------------------- Force Motion Blur
FMB_PARAMS = [
    I("motionBlurSamples", "Motion Blur Samples", 8, 2, 64),
    B("overrideShutterAngle", "Override Shutter Angle", True),
    F("shutterAngle", "Shutter Angle", 180, 0, 720),
    F("shutterPhase", "Shutter Phase", -90, -360, 360),
] + FLOW_PARAMS + [
    E("shutterCurve", "Shutter Curve",
      ["Linear", "Ease In", "Ease Out", "Ease In-Out", "Gaussian"], 0),
    F("sampleJitter", "Sample Jitter (%)", 35, 0, 100),
    F("directionBias", "Direction Bias (%)", 0, -100, 100),
    F("chromaTrail", "Chroma Trail (%)", 0, 0, 100),
    F("highlightBoost", "Highlight Boost (%)", 15, 0, 200),
    F("edgeProtection", "Edge Protection (%)", 40, 0, 100),
    F("backgroundHold", "Background Hold (%)", 60, 0, 100),
    F("temporalBlend", "Temporal Blend (%)", 0, 0, 100),
    F("trailFade", "Trail Fade (%)", 0, 0, 100),
    F("sharpenAmount", "Sharpen After Blur (%)", 0, 0, 200),
    F("occlusionFill", "Occlusion Fill (%)", 35, 0, 100),
    F("motionContrast", "Motion Contrast (%)", 100, 0, 300),
    F("blurLimit", "Blur Limit (px)", 240, 4, 800),
    F("alphaBlurAmount", "Alpha Blur (%)", 100, 0, 100),
    F("shutterEdgeSoftness", "Shutter Edge Softness (%)", 25, 0, 100),
    F("sampleGamma", "Sample Weight Gamma", 1, 0.2, 3),
    F("confidenceBoost", "Confidence Boost (%)", 0, 0, 200),
    F("velocityDampen", "Velocity Dampen (%)", 0, 0, 95),
    E("viewMode", "View", ["Result", "Velocity", "Confidence"], 0),
    I("seed", "Random Seed", 1, 0, 9999),
]

FMB_BODY = r"""
vec4 aurea_main(vec2 uv) {
    vec4 flow = textureLod(fxa, uv, 0.0);
    vec2 vel = (flow.rg - 0.5) * 2.0 * maxVelocity;
    float speed = length(vel);
    vel *= min(1.0, blurLimit / max(speed, 1e-4));
    float conf = clamp(flow.b * (1.0 + confidenceBoost * 0.01), 0.0, 1.0);
    vel *= 1.0 - velocityDampen * 0.01;
    vec4 sharp = fx_src(uv);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) return fx_out(vec4(flow.rg, conf, 1.0));
    if (vm == 2) return fx_out(vec4(vec3(conf), 1.0));
    float frac = overrideShutterAngle > 0.5 ? shutterAngle / 360.0 : 0.5;
    float phase = shutterPhase / 360.0;
    int n = int(clamp(float(motionBlurSamples), 2.0, 32.0));
    vec4 sum = vec4(0.0); float wsum = 0.0;
    int curve = int(floor(shutterCurve + 0.5));
    for (int i = 0; i < 32; ++i) {
        if (i >= n) break;
        float t01 = (float(i) + 0.5) / float(n);
        float jit = (fx_hash(vec2(float(i), seed)) - 0.5)
                    * sampleJitter * 0.01 / float(n);
        float tt = clamp(t01 + jit, 0.0, 1.0);
        float shaped = tt;
        if (curve == 1) shaped = tt * tt;
        else if (curve == 2) shaped = 1.0 - (1.0 - tt) * (1.0 - tt);
        else if (curve == 3) shaped = tt * tt * (3.0 - 2.0 * tt);
        float sub = phase + shaped * frac + directionBias * 0.002;
        vec2 off = fx_uv(vel * sub);
        vec4 s = sub < -0.5
            ? textureLod(aurea_history, uv - off, 0.0)
            : fx_src(uv - off);
        float w = 1.0;
        if (curve == 4) w = exp(-pow((tt - 0.5) * 2.4, 2.0));
        w *= 1.0 - trailFade * 0.01 * abs(tt - 0.5) * 2.0;
        w *= mix(1.0, sin(tt * 3.14159265), shutterEdgeSoftness * 0.01);
        w = pow(max(w, 0.0), sampleGamma);
        w *= 1.0 + highlightBoost * 0.01
             * smoothstep(0.55, 1.0, fx_luma(s.rgb));
        vec3 tint = vec3(1.0 + chromaTrail * 0.004 * (tt - 0.5) * 2.0,
                         1.0,
                         1.0 - chromaTrail * 0.004 * (tt - 0.5) * 2.0);
        sum += vec4(s.rgb * tint, s.a) * w;
        wsum += w;
    }
    vec4 blurred = sum / max(wsum, 1e-4);
    float motionAmt = clamp(speed / 18.0, 0.0, 1.0)
                      * motionContrast * 0.01;
    motionAmt *= mix(1.0, conf, edgeProtection * 0.01);
    float hold = backgroundHold * 0.01 * (1.0 - clamp(speed / 6.0, 0.0, 1.0));
    vec4 col = mix(sharp, blurred, clamp(motionAmt, 0.0, 1.0));
    col = mix(col, sharp, hold * 0.85);
    col = mix(col, blurred, occlusionFill * 0.01 * conf * 0.4);
    col.a = mix(sharp.a, col.a, alphaBlurAmount * 0.01);
    if (temporalBlend > 0.5)
        col = mix(col, textureLod(aurea_history, uv, 0.0),
                  temporalBlend * 0.01 * 0.6);
    if (sharpenAmount > 0.5)
        col.rgb += (sharp.rgb - blurred.rgb) * sharpenAmount * 0.01;
    return col;
}
"""

FMB_PRESETS = [
    preset("Default"),
    preset("Film 180", motionBlurSamples=16, shutterAngle=180,
           shutterPhase=-90),
    preset("Crisp 90", motionBlurSamples=12, shutterAngle=90,
           shutterPhase=-45, sharpenAmount=35),
    preset("Long Exposure", motionBlurSamples=32, shutterAngle=540,
           shutterPhase=-270, sampleJitter=60),
    preset("Manual Pan Blur", manualVelocityX=42, shutterAngle=270,
           motionBlurSamples=24),
    preset("Vertical Drop Blur", manualVelocityY=55, shutterAngle=360,
           motionBlurSamples=24, trailFade=30),
    preset("Light Streaks", manualVelocityX=70, shutterAngle=720,
           highlightBoost=140, chromaTrail=45, motionBlurSamples=32),
    preset("Gaussian Shutter", shutterCurve=4, shutterAngle=300,
           manualVelocityX=30, motionBlurSamples=24),
    preset("Trailing Ghost", shutterPhase=0, shutterAngle=360,
           directionBias=-60, manualVelocityX=36),
    preset("Leading Ghost", shutterPhase=-360, shutterAngle=360,
           directionBias=60, manualVelocityX=36),
    preset("Soft Background Hold", backgroundHold=95, edgeProtection=85,
           flowSmoothing=14, shutterAngle=240),
    preset("Raw Flow", edgeProtection=0, backgroundHold=0,
           flowStrength=180, shutterAngle=300),
    preset("Chroma Smear", chromaTrail=90, manualVelocityX=48,
           shutterAngle=420, motionBlurSamples=28),
    preset("Strobe Steps", motionBlurSamples=4, sampleJitter=0,
           shutterAngle=540, manualVelocityX=40, trailFade=0),
]

# ---------------------------------------------------------------- Wide Time
WIDE_PARAMS = [
    I("forwardSteps", "Forward Steps", 3, 0, 32),
    I("backwardSteps", "Backward Steps", 3, 0, 32),
    E("nativeMotionBlur", "Native Motion Blur", ["On", "Off"], 0),
] + FLOW_PARAMS + [
    F("stepScale", "Step Scale (%)", 100, 10, 400),
    F("stepDecay", "Step Decay (%)", 72, 0, 100),
    F("echoOpacity", "Echo Opacity (%)", 85, 0, 100),
    E("echoBlend", "Echo Blend",
      ["Average", "Add", "Screen", "Lighten", "Darken"], 0),
    E("spacingCurve", "Spacing Curve",
      ["Linear", "Ease Out", "Ease In", "Exponential"], 0),
    F("forwardTintAmount", "Forward Tint (%)", 0, 0, 100),
    C("forwardTintColor", "Forward Tint Color", "#7FD4FF"),
    F("backwardTintAmount", "Backward Tint (%)", 0, 0, 100),
    C("backwardTintColor", "Backward Tint Color", "#FF9A5C"),
    F("ghostThreshold", "Ghost Threshold (%)", 0, 0, 100),
    F("sampleJitter", "Sample Jitter (%)", 15, 0, 100),
    F("highlightBoost", "Highlight Boost (%)", 10, 0, 200),
    F("chromaTrail", "Chroma Trail (%)", 0, 0, 100),
    F("edgeProtection", "Edge Protection (%)", 35, 0, 100),
    F("centerWeight", "Center Weight (%)", 100, 0, 300),
    F("temporalBlend", "Temporal Blend (%)", 0, 0, 100),
    F("sharpenAmount", "Sharpen Center (%)", 0, 0, 200),
    F("echoGamma", "Echo Weight Gamma", 1, 0.2, 3),
    F("velocityDampen", "Velocity Dampen (%)", 0, 0, 95),
    F("echoSoftness", "Echo Softness (%)", 20, 0, 100),
    E("viewMode", "View", ["Result", "Velocity", "Confidence"], 0),
    I("seed", "Random Seed", 1, 0, 9999),
]

WIDE_BODY = r"""
vec4 aurea_main(vec2 uv) {
    vec4 flow = textureLod(fxa, uv, 0.0);
    vec2 vel = (flow.rg - 0.5) * 2.0 * maxVelocity * stepScale * 0.01;
    if (nativeMotionBlur > 0.5) vel *= 0.55;
    vel *= 1.0 - velocityDampen * 0.01;
    float conf = flow.b;
    vec4 sharp = fx_src(uv);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) return fx_out(vec4(flow.rg, conf, 1.0));
    if (vm == 2) return fx_out(vec4(vec3(conf), 1.0));
    int blend = int(floor(echoBlend + 0.5));
    int curve = int(floor(spacingCurve + 0.5));
    vec4 sum = sharp * (centerWeight * 0.01);
    float wsum = centerWeight * 0.01;
    vec3 accum = sharp.rgb * (centerWeight * 0.01);
    float alphaAcc = sharp.a;
    for (int k = -16; k <= 16; ++k) {
        if (k == 0) continue;
        float fk = float(k);
        if (k > 0 && fk > float(forwardSteps)) continue;
        if (k < 0 && -fk > float(backwardSteps)) continue;
        float t01 = abs(fk) / 16.0;
        float spaced = fk;
        if (curve == 1) spaced = sign(fk) * pow(abs(fk), 0.72) * 1.9;
        else if (curve == 2) spaced = fk * abs(fk) * 0.16;
        else if (curve == 3) spaced = sign(fk) * (exp(abs(fk) * 0.28) - 1.0);
        float jit = (fx_hash(vec2(fk, seed)) - 0.5)
                    * sampleJitter * 0.01;
        vec2 off = fx_uv(vel * (spaced + jit));
        vec4 s = k < 0 ? textureLod(aurea_history, uv - off, 0.0)
                       : fx_src(uv - off);
        float w = pow(stepDecay * 0.01, abs(fk)) * echoOpacity * 0.01;
        w = pow(max(w, 0.0), echoGamma)
            * mix(1.0, exp(-abs(fk) * 0.12), echoSoftness * 0.01);
        w *= mix(1.0, conf, edgeProtection * 0.01);
        w *= 1.0 + highlightBoost * 0.01
             * smoothstep(0.55, 1.0, fx_luma(s.rgb));
        if (ghostThreshold > 0.5)
            w *= smoothstep(ghostThreshold * 0.01,
                            ghostThreshold * 0.01 + 0.25,
                            fx_luma(s.rgb) + s.a * 0.2);
        vec3 tint = vec3(1.0);
        if (k > 0) tint = mix(vec3(1.0), forwardTintColor.rgb * 1.6,
                              forwardTintAmount * 0.01);
        else tint = mix(vec3(1.0), backwardTintColor.rgb * 1.6,
                        backwardTintAmount * 0.01);
        tint *= vec3(1.0 + chromaTrail * 0.003 * fk, 1.0,
                     1.0 - chromaTrail * 0.003 * fk);
        if (blend == 0) { sum += vec4(s.rgb * tint, s.a) * w; wsum += w; }
        else {
            vec3 add = s.rgb * tint * w;
            if (blend == 1) accum += add;
            else if (blend == 2) accum += add * (1.0 - clamp(accum, 0.0, 1.0));
            else if (blend == 3) accum = max(accum, s.rgb * tint * min(w * 1.6, 1.0));
            else accum = min(accum + (1.0 - w) * 0.0,
                             mix(accum, s.rgb * tint, w));
            alphaAcc = max(alphaAcc, s.a * w);
        }
    }
    vec4 col;
    if (blend == 0) col = sum / max(wsum, 1e-4);
    else col = vec4(accum, alphaAcc);
    if (temporalBlend > 0.5)
        col = mix(col, textureLod(aurea_history, uv, 0.0),
                  temporalBlend * 0.01 * 0.6);
    if (sharpenAmount > 0.5)
        col.rgb += (sharp.rgb - col.rgb) * sharpenAmount * 0.01 * 0.5;
    return col;
}
"""

WIDE_PRESETS = [
    preset("Default"),
    preset("Trailing Echo", forwardSteps=0, backwardSteps=8,
           manualVelocityX=26, stepDecay=78),
    preset("Wide Smear", forwardSteps=6, backwardSteps=6,
           manualVelocityX=30, echoBlend=0),
    preset("Low Shutter Drag", forwardSteps=10, backwardSteps=10,
           stepScale=55, stepDecay=88, echoOpacity=95),
    preset("Light Trails Add", forwardSteps=8, backwardSteps=8,
           echoBlend=1, highlightBoost=120, manualVelocityX=34),
    preset("Screen Ghosts", forwardSteps=5, backwardSteps=5,
           echoBlend=2, stepDecay=65),
    preset("Forward Rush", forwardSteps=12, backwardSteps=0,
           spacingCurve=1, manualVelocityX=-30),
    preset("Backward Memory", forwardSteps=0, backwardSteps=12,
           spacingCurve=3, backwardTintAmount=45),
    preset("Two Tone Time", forwardSteps=6, backwardSteps=6,
           forwardTintAmount=55, backwardTintAmount=55,
           manualVelocityX=28),
    preset("Strobe Echoes", forwardSteps=4, backwardSteps=4,
           stepScale=220, stepDecay=92, sampleJitter=0,
           manualVelocityX=22),
    preset("Chroma Echo", chromaTrail=85, forwardSteps=7,
           backwardSteps=7, manualVelocityX=30),
    preset("Threshold Ghosts", ghostThreshold=45, echoBlend=1,
           forwardSteps=9, backwardSteps=9, highlightBoost=80),
    preset("Native Off Raw", nativeMotionBlur=1, forwardSteps=8,
           backwardSteps=8, edgeProtection=0),
    preset("Sharp Center Trail", centerWeight=220, sharpenAmount=70,
           forwardSteps=6, backwardSteps=6, manualVelocityX=32),
]

# --------------------------------------------------------------- Time Blend
TRANSFER_OPTS = ["Blend", "Composite Over", "Composite Under", "Screen",
                 "Add", "Soft Light", "Hard Light", "Lighten", "Darken",
                 "Multiply", "Difference", "Color", "Overlay",
                 "Luminosity", "Blend Classic", "Composite Over Classic",
                 "Composite Under Classic"]

TB_EXT = [
    F("decayCurve", "Decay Curve", 1, 0.2, 4),
    F("alphaAccumulation", "Alpha Accumulation (%)", 90, 0, 100),
    F("driftX", "Feedback Drift X (px)", 0, -60, 60),
    F("driftY", "Feedback Drift Y (px)", 0, -60, 60),
    F("feedbackZoom", "Feedback Zoom (%)", 100, 80, 125),
    F("feedbackRotate", "Feedback Rotate (deg)", 0, -30, 30),
    F("feedbackBlur", "Feedback Blur (px)", 0, 0, 40),
    F("trailHueShift", "Trail Hue Shift (deg)", 0, -360, 360),
    F("trailSaturation", "Trail Saturation (%)", 100, 0, 300),
    F("motionThreshold", "Motion Threshold (%)", 0, 0, 100),
    F("lumaKeyAmount", "Luma Key Trails (%)", 0, 0, 100),
    F("colorizeAmount", "Colorize Trails (%)", 0, 0, 100),
    C("colorizeColor", "Colorize Color", "#7FD4FF"),
    F("chromaTrail", "Chroma Trail (%)", 0, 0, 100),
    F("freezeAmount", "Freeze Frame (%)", 0, 0, 100),
    F("strobeRate", "Strobe Rate (Hz)", 0, 0, 30),
    F("breakupAmount", "Trail Breakup (%)", 0, 0, 100),
    F("breakupScale", "Breakup Scale (%)", 100, 10, 400),
    F("highlightTrails", "Highlight Trails (%)", 0, 0, 200),
    F("edgeTrails", "Edge Trails (%)", 0, 0, 100),
    F("historyBrightness", "History Brightness (%)", 100, 0, 300),
    F("historyContrast", "History Contrast (%)", 100, 0, 300),
    F("trailGlowAmount", "Trail Glow (%)", 0, 0, 200),
    F("feedbackSharpen", "Feedback Sharpen (%)", 0, 0, 200),
    F("alphaFloor", "Alpha Floor (%)", 0, 0, 100),
    E("viewMode", "View", ["Result", "History", "Difference"], 0),
    I("seed", "Random Seed", 1, 0, 9999),
]

TB_BODY = r"""
vec4 f_history_sample(vec2 uv) {
    vec2 huv = uv - 0.5;
    huv = fx_rot(huv, radians(feedbackRotate));
    huv /= max(feedbackZoom * 0.01, 0.2);
    huv += 0.5 + fx_uv(vec2(driftX, driftY));
    vec4 h = textureLod(aurea_history, huv, 0.0);
    if (feedbackBlur > 0.5) {
        vec4 sum = h;
        for (int i = 0; i < 8; ++i) {
            float ang = float(i) * 2.39996323 + fx_hash1(seed);
            vec2 off = vec2(cos(ang), sin(ang)) * feedbackBlur
                       / max(aurea.region.z, 1.0);
            sum += textureLod(aurea_history, huv + off, 0.0);
        }
        h = sum / 9.0;
    }
    return h;
}
vec4 f_transfer(vec4 cur, vec4 hist, float acc) {
    int mode = int(floor(transferMode + 0.5));
    vec4 cs = fx_straight(cur);
    vec4 hs = fx_straight(hist);
    vec3 hcol = hs.rgb * historyBrightness * 0.01;
    hcol = (hcol - vec3(0.18)) * (historyContrast * 0.01) + vec3(0.18);
    hcol += hcol * trailGlowAmount * 0.01
            * smoothstep(0.45, 1.0, fx_luma(hcol));
    if (abs(trailHueShift) > 0.5 || abs(trailSaturation - 100.0) > 0.5) {
        vec3 hsv = fx_rgb2hsv(max(hcol, vec3(0.0)));
        hsv.x = fract(hsv.x + trailHueShift / 360.0);
        hsv.y = clamp(hsv.y * trailSaturation * 0.01, 0.0, 1.0);
        hcol = fx_hsv2rgb(hsv);
    }
    hcol = mix(hcol, colorizeColor.rgb * fx_luma(hcol) * 1.6,
               colorizeAmount * 0.01);
    float ha = hs.a * alphaAccumulation * 0.01;
    vec3 col; float alpha;
    if (mode == 0 || mode == 14) {
        float k = mode == 14 ? acc : pow(acc, decayCurve);
        col = mix(cs.rgb, hcol, k * ha);
        alpha = mix(cs.a, ha, k);
        if (mode == 0) alpha = max(cs.a, ha * k);
    } else if (mode == 1 || mode == 15) {
        float a = ha * acc;
        col = hcol * a + cs.rgb * cs.a * (1.0 - a);
        alpha = a + cs.a * (1.0 - a);
        col /= max(alpha, 1e-4);
    } else if (mode == 2 || mode == 16) {
        float a = ha * acc;
        col = cs.rgb * cs.a + hcol * a * (1.0 - cs.a);
        alpha = cs.a + a * (1.0 - cs.a);
        col /= max(alpha, 1e-4);
    } else {
        float fxMode = mode == 3 ? 3.0 : mode == 4 ? 1.0
                     : mode == 5 ? 5.0 : mode == 6 ? 6.0
                     : mode == 7 ? 8.0 : mode == 8 ? 7.0
                     : mode == 9 ? 2.0 : mode == 10 ? 9.0
                     : mode == 12 ? 4.0 : 0.0;
        vec3 blended;
        if (mode == 11) {  // Color: hue/sat of history, luma of current
            vec3 hsv = fx_rgb2hsv(max(hcol, vec3(0.0)));
            hsv.z = fx_luma(cs.rgb) * 1.4;
            blended = fx_hsv2rgb(hsv);
        } else if (mode == 13) {  // Luminosity
            float l = fx_luma(hcol);
            blended = cs.rgb + vec3(l - fx_luma(cs.rgb));
        } else blended = fx_blend(cs.rgb, hcol, fxMode);
        float k = acc * ha;
        col = mix(cs.rgb, blended, clamp(k, 0.0, 1.0));
        alpha = max(cs.a, ha * acc);
    }
    return fx_out(vec4(col, alpha));
}
vec4 aurea_main(vec2 uv) {
    vec4 cur = fx_src(uv);
    if (clearBuffer > 0.5) {
        return clearTo > 0.5 ? cur : vec4(0.0);
    }
    vec4 hist = f_history_sample(uv);
    float acc = pow(accumulation * 0.01, decayCurve);
    vec4 cs = fx_straight(cur);
    vec4 hs = fx_straight(hist);
    float diff = length(cs.rgb - hs.rgb) + abs(cs.a - hs.a);
    if (motionThreshold > 0.5)
        acc *= smoothstep(motionThreshold * 0.004,
                          motionThreshold * 0.004 + 0.18, diff + 0.02);
    if (lumaKeyAmount > 0.5)
        acc *= mix(1.0, smoothstep(0.08, 0.6, fx_luma(hs.rgb)),
                   lumaKeyAmount * 0.01);
    if (highlightTrails > 0.5)
        acc = clamp(acc * (1.0 + highlightTrails * 0.01
                    * smoothstep(0.5, 1.0, fx_luma(hs.rgb))), 0.0, 1.2);
    if (edgeTrails > 0.5) {
        float e = fx_luma(fx_src(uv + fx_uv(vec2(2.0, 0.0))).rgb)
                - fx_luma(fx_src(uv - fx_uv(vec2(2.0, 0.0))).rgb);
        acc = clamp(acc + abs(e) * edgeTrails * 0.01, 0.0, 1.2);
    }
    if (breakupAmount > 0.5) {
        float n = fx_fbm(uv * 14.0 * breakupScale * 0.01 + seed, 4);
        acc *= mix(1.0, smoothstep(0.3, 0.72, n), breakupAmount * 0.01);
    }
    if (strobeRate > 0.1) {
        float phase = fract(aurea.time.x * strobeRate);
        if (phase > 0.5) acc *= 0.25;
    }
    vec4 outc = f_transfer(cur, hist, clamp(acc, 0.0, 1.15));
    if (chromaTrail > 0.5) {
        vec4 h2 = textureLod(aurea_history,
                             uv + fx_uv(vec2(chromaTrail * 0.12, 0.0)), 0.0);
        outc.r = mix(outc.r, h2.r, chromaTrail * 0.004);
        outc.b = mix(outc.b, hist.b, chromaTrail * 0.004);
    }
    if (feedbackSharpen > 0.5)
        outc.rgb += (cur.rgb - hist.rgb) * feedbackSharpen * 0.01 * 0.4;
    outc.a = max(outc.a, alphaFloor * 0.01 * hs.a);
    if (freezeAmount > 0.5)
        outc = mix(outc, hist, freezeAmount * 0.01);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) return hist;
    if (vm == 2) return fx_out(vec4(vec3(diff), 1.0));
    return outc;
}
"""

TB_PARAMS = [
    B("clearBuffer", "Clear", False),
    E("transferMode", "Transfer", TRANSFER_OPTS, 0),
    F("accumulation", "Accumulation", 90, 0, 100),
    E("clearTo", "Clear To", ["Transparent", "Current Frame"], 0),
] + TB_EXT

TB_PRESETS = [
    preset("Default"),
    preset("Light Painting", transferMode=4, accumulation=97,
           highlightTrails=80, lumaKeyAmount=40),
    preset("Ghost Trail", transferMode=1, accumulation=85, driftX=3),
    preset("Screen Echo", transferMode=3, accumulation=92),
    preset("Zoom Tunnel", transferMode=3, accumulation=94,
           feedbackZoom=103, feedbackRotate=1.5),
    preset("Spiral Trails", transferMode=4, accumulation=95,
           feedbackRotate=6, trailHueShift=24),
    preset("Drifting Smoke", transferMode=0, accumulation=93,
           driftY=-4, feedbackBlur=14),
    preset("Rainbow Echo", transferMode=3, accumulation=92,
           trailHueShift=55, trailSaturation=160),
    preset("Difference Art", transferMode=10, accumulation=88,
           motionThreshold=25),
    preset("Multiply Ink", transferMode=9, accumulation=90,
           feedbackBlur=6),
    preset("Strobe Freeze", strobeRate=6, accumulation=96,
           freezeAmount=35, transferMode=1),
    preset("Broken Signal Trails", breakupAmount=75, accumulation=94,
           chromaTrail=65, driftX=6),
    preset("Edge Only Trails", edgeTrails=90, accumulation=91,
           transferMode=4, motionThreshold=35),
    preset("Colorized Ghost", colorizeAmount=70, colorizeColor="#FF5C8A",
           accumulation=89, transferMode=1),
]

# ------------------------------------------------------------ Time Blend FX
TBFX_PARAMS = [
    B("clearBuffer", "Clear", False),
    E("instanceMode", "Instance", ["Paste", "Copy"], 0),
    E("transferMode", "Transfer", TRANSFER_OPTS, 0),
    F("accumulation", "Accumulation", 90, 0, 100),
    E("clearTo", "Clear To", ["Transparent", "Current Frame"], 0),
    E("accumProperty", "Accumulation Property",
      ["Uniform", "Luminance", "Red", "Green", "Blue", "Alpha",
       "Saturation", "Motion"], 0),
    F("propertyAmount", "Property Amount (%)", 70, 0, 100),
    F("propertyThreshold", "Property Threshold (%)", 25, 0, 100),
    F("instanceMix", "Instance Mix (%)", 100, 0, 100),
] + TB_EXT

TBFX_BODY = TB_BODY.replace(
    "    vec4 outc = f_transfer(cur, hist, clamp(acc, 0.0, 1.15));",
    """    int prop = int(floor(accumProperty + 0.5));
    float pv = 1.0;
    if (prop == 1) pv = fx_luma(hs.rgb);
    else if (prop == 2) pv = hs.r;
    else if (prop == 3) pv = hs.g;
    else if (prop == 4) pv = hs.b;
    else if (prop == 5) pv = hs.a;
    else if (prop == 6) pv = fx_rgb2hsv(max(hs.rgb, vec3(0.0))).y;
    else if (prop == 7) pv = clamp(diff, 0.0, 1.0);
    float pk = smoothstep(propertyThreshold * 0.01,
                          propertyThreshold * 0.01 + 0.3, pv);
    acc *= mix(1.0, pk, propertyAmount * 0.01);
    vec4 outc = f_transfer(cur, hist, clamp(acc, 0.0, 1.15));
    float imix = instanceMix * 0.01
                 * (instanceMode > 0.5 ? 0.85 : 1.0);
    outc = mix(cur, outc, clamp(imix, 0.0, 1.0));""")

TBFX_PRESETS = [
    preset("Default"),
    preset("Copy Instance Trails", instanceMode=1, transferMode=4,
           accumulation=96, highlightTrails=70),
    preset("Luma Gated Echo", accumProperty=1, propertyThreshold=35,
           transferMode=3, accumulation=94),
    preset("Red Channel Memory", accumProperty=2, propertyAmount=90,
           transferMode=1, accumulation=92),
    preset("Alpha Ghosts", accumProperty=5, propertyThreshold=10,
           transferMode=1, accumulation=88, alphaAccumulation=95),
    preset("Saturation Trails", accumProperty=6, trailSaturation=180,
           transferMode=3, accumulation=93),
    preset("Motion Only FX", accumProperty=7, motionThreshold=20,
           transferMode=4, accumulation=95),
    preset("Zoom FX Tunnel", feedbackZoom=104, feedbackRotate=-2,
           transferMode=3, accumulation=95),
    preset("Hue Cycle FX", trailHueShift=70, transferMode=3,
           accumulation=94, instanceMix=90),
    preset("Soft Composite FX", transferMode=15, accumulation=90,
           feedbackBlur=10),
    preset("Classic Blend FX", transferMode=14, accumulation=92,
           driftX=-3),
    preset("Color Property FX", transferMode=11, accumProperty=1,
           accumulation=90),
    preset("Luminosity FX", transferMode=13, accumulation=91,
           feedbackBlur=5),
    preset("Broken FX Signal", breakupAmount=80, chromaTrail=75,
           transferMode=4, accumulation=96, strobeRate=4),
]

# -------------------------------------------------------------- Vector Blur
VB_PARAMS = [
    E("blurType", "Type",
      ["Natural", "Constant Length", "Perpendicular",
       "Direction Center", "Direction Fading"], 0),
    F("amount", "Amount", 10, 0, 300),
    A("angleOffset", "Angle Offset", 0),
    F("ridgeSmoothness", "Ridge Smoothness/Revolutions", 1, 0, 100),
    L("vectorMap", "Vector Map"),
    E("mapProperty", "Property",
      ["Red", "Green", "Blue", "Alpha", "Luminance", "Lightness",
       "Hue", "Saturation"], 4),
    F("mapSoftness", "Map Softness", 4, 0, 100),
    P("centerPoint", "Center", [0.5, 0.5]),
    I("steps", "Integration Steps", 24, 4, 28),
    F("stepScale", "Step Scale (%)", 100, 10, 400),
    F("curvature", "Curvature (%)", 65, 0, 100),
    F("gradientStrength", "Gradient Strength (%)", 100, 0, 400),
    B("invertProperty", "Invert Property", False),
    F("mapContrast", "Map Contrast (%)", 100, 0, 300),
    F("falloffCurve", "Falloff Curve", 1, 0.2, 4),
    F("noiseFieldMix", "Noise Field Mix (%)", 0, 0, 100),
    F("noiseFieldScale", "Noise Field Scale (%)", 100, 10, 400),
    F("radialMix", "Radial Mix (%)", 0, -100, 100),
    F("tangentialMix", "Tangential Mix (%)", 0, -100, 100),
    F("chromaAmount", "Chroma Separation (%)", 0, 0, 100),
    F("alphaAmount", "Alpha Blur (%)", 100, 0, 100),
    F("highlightBoost", "Highlight Boost (%)", 0, 0, 200),
    F("jitterAmount", "Sample Jitter (%)", 20, 0, 100),
    F("fieldRotationSpeed", "Field Rotation (deg/s)", 0, -180, 180),
    E("edgeMode", "Edge Mode", ["Transparent", "Clamp", "Wrap", "Mirror"], 1),
    F("fieldSmoothing", "Field Smoothing (%)", 35, 0, 100),
    F("stepGamma", "Step Weight Gamma", 1, 0.2, 3),
    F("centerFalloff", "Center Falloff (%)", 0, 0, 100),
    F("propertyOffset", "Property Offset (%)", 0, -100, 100),
    E("viewMode", "View", ["Result", "Vector Field", "Property Map"], 0),
    I("seed", "Random Seed", 1, 0, 9999),
]

VB_FIELD = r"""
float f_property(vec2 uv) {
    vec4 c = vectorMap_connected
        ? fx_straight(textureLod(vectorMap, uv, 0.0))
        : fx_straight(fx_src(uv));
    int p = int(floor(mapProperty + 0.5));
    float v;
    if (p == 0) v = c.r;
    else if (p == 1) v = c.g;
    else if (p == 2) v = c.b;
    else if (p == 3) v = c.a;
    else if (p == 4) v = fx_luma(c.rgb);
    else if (p == 5) v = (max(max(c.r, c.g), c.b)
                          + min(min(c.r, c.g), c.b)) * 0.5;
    else if (p == 6) v = fx_rgb2hsv(max(c.rgb, vec3(0.0))).x;
    else v = fx_rgb2hsv(max(c.rgb, vec3(0.0))).y;
    v = (v - 0.5) * mapContrast * 0.01 + 0.5 + propertyOffset * 0.01;
    if (invertProperty > 0.5) v = 1.0 - v;
    return clamp(v, 0.0, 1.5);
}
vec2 f_gradient(vec2 uv, float e) {
    float gx = f_property(uv + vec2(e, 0.0))
             - f_property(uv - vec2(e, 0.0));
    float gy = f_property(uv + vec2(0.0, e))
             - f_property(uv - vec2(0.0, e));
    return vec2(gx, gy);
}
vec4 aurea_main(vec2 uv) {
    float e = max(mapSoftness, 0.5) / max(aurea.region.z, 1.0);
    vec2 grad = f_gradient(uv, e);
    float smoothAmt = clamp(ridgeSmoothness / 25.0, 0.0, 2.0);
    if (smoothAmt > 0.05 || fieldSmoothing > 1.0) {
        vec2 g2 = f_gradient(uv + vec2(e * 2.0, 0.0), e)
                + f_gradient(uv - vec2(e * 2.0, 0.0), e)
                + f_gradient(uv + vec2(0.0, e * 2.0), e)
                + f_gradient(uv - vec2(0.0, e * 2.0), e);
        grad = mix(grad, g2 * 0.25,
                   clamp(smoothAmt * 0.4 + fieldSmoothing * 0.004, 0.0, 0.9));
    }
    float mag = length(grad);
    vec2 contour = mag > 1e-5 ? vec2(-grad.y, grad.x) / mag : vec2(1.0, 0.0);
    vec2 gradDir = mag > 1e-5 ? grad / mag : vec2(0.0, 1.0);
    int type = int(floor(blurType + 0.5));
    vec2 dir; float strength;
    vec2 radial = uv - centerPoint;
    float rlen = max(length(radial), 1e-4);
    vec2 radialDir = radial / rlen;
    if (type == 0) { dir = contour; strength = clamp(mag * 6.0, 0.0, 1.5); }
    else if (type == 1) { dir = contour; strength = 1.0; }
    else if (type == 2) { dir = gradDir; strength = clamp(mag * 6.0, 0.0, 1.5); }
    else if (type == 3) { dir = radialDir; strength = clamp(rlen * 2.2, 0.0, 1.5); }
    else { dir = radialDir; strength = clamp(1.2 - rlen * 1.6, 0.0, 1.5); }
    dir = normalize(dir + radialDir * radialMix * 0.01
                    + vec2(-radialDir.y, radialDir.x)
                      * tangentialMix * 0.01 + vec2(1e-5, 0.0));
    if (noiseFieldMix > 0.5) {
        float n = fx_fbm(uv * 7.0 * noiseFieldScale * 0.01 + seed, 4);
        vec2 ndir = vec2(cos(n * 12.566), sin(n * 12.566));
        dir = normalize(mix(dir, ndir, noiseFieldMix * 0.01)
                        + vec2(1e-5, 0.0));
    }
    float rot = angleOffset + radians(fieldRotationSpeed) * aurea.time.x;
    dir = fx_rot(dir, rot);
    strength *= gradientStrength * 0.01;
    return vec4(dir * clamp(strength, 0.0, 1.5) * 0.5 + 0.5,
                clamp(strength, 0.0, 1.0), f_property(uv));
}
"""

VB_BODY = r"""
vec2 f_field(vec2 uv) {
    vec4 f = textureLod(fxa, uv, 0.0);
    return (f.rg - 0.5) * 2.0;
}
vec4 aurea_main(vec2 uv) {
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) {
        vec4 f = textureLod(fxa, uv, 0.0);
        return fx_out(vec4(f.rg, f.b, 1.0));
    }
    if (vm == 2) {
        float p = textureLod(fxa, uv, 0.0).a;
        return fx_out(vec4(vec3(p), 1.0));
    }
    vec4 sharp = fx_src(uv);
    int n = int(clamp(float(steps), 4.0, 28.0));
    float totalLen = amount * stepScale * 0.01;
    float rev = (blurType > 2.5) ? ridgeSmoothness : 0.0;
    vec4 sum = vec4(0.0); float wsum = 0.0;
    for (int s = 0; s < 2; ++s) {
        float signDir = s == 0 ? 1.0 : -1.0;
        vec2 pos = uv;
        vec2 prevDir = f_field(uv);
        for (int i = 0; i < 28; ++i) {
            if (i >= n) break;
            float t01 = float(i) / float(n);
            vec2 dir = f_field(pos);
            dir = mix(prevDir, dir, curvature * 0.01 + 0.001);
            float dl = length(dir);
            if (dl < 1e-4) dir = prevDir;
            else dir = dir / dl * min(dl, 1.5);
            prevDir = dir;
            float twist = rev * t01 * 1.2 * signDir;
            vec2 stepDir = fx_rot(dir, twist);
            float jit = 1.0 + (fx_hash(vec2(float(i), seed + float(s)))
                               - 0.5) * jitterAmount * 0.01;
            pos += fx_uv(stepDir * (totalLen / float(n)) * signDir * jit);
            vec2 suv = ob_edge_uv(pos, edgeMode);
            vec4 c = fx_src(suv);
            float w = pow(pow(1.0 - t01 * 0.85, falloffCurve), stepGamma);
            w *= 1.0 - centerFalloff * 0.01
                 * exp(-dot(uv - centerPoint, uv - centerPoint) * 6.0);
            w *= 1.0 + highlightBoost * 0.01
                 * smoothstep(0.55, 1.0, fx_luma(c.rgb));
            vec3 tint = vec3(1.0 + chromaAmount * 0.004 * t01 * signDir,
                             1.0,
                             1.0 - chromaAmount * 0.004 * t01 * signDir);
            sum += vec4(c.rgb * tint, c.a) * w;
            wsum += w;
        }
    }
    vec4 col = sum / max(wsum, 1e-4);
    col.a = mix(sharp.a, col.a, alphaAmount * 0.01);
    if (amount < 0.05) col = sharp;
    return col;
}
"""

VB_PRESETS = [
    preset("Default"),
    preset("Painterly Flow", blurType=0, amount=55, mapSoftness=14,
           ridgeSmoothness=8),
    preset("Constant Strokes", blurType=1, amount=80, mapSoftness=20,
           ridgeSmoothness=14, curvature=85),
    preset("Perpendicular Melt", blurType=2, amount=65, mapSoftness=10),
    preset("Direction Burst", blurType=3, amount=120,
           ridgeSmoothness=2, mapSoftness=30),
    preset("Direction Fade Dissolve", blurType=4, amount=140,
           ridgeSmoothness=1.5),
    preset("Logo Swirl", blurType=3, amount=180, ridgeSmoothness=2.5,
           angleOffset=35, mapSoftness=45),
    preset("Hue Field", mapProperty=6, amount=70, mapSoftness=18,
           gradientStrength=160),
    preset("Alpha Edge Flow", mapProperty=3, amount=60, mapSoftness=8,
           alphaAmount=60),
    preset("Noise Currents", noiseFieldMix=75, amount=90,
           noiseFieldScale=140, blurType=1),
    preset("Radial Streaks", radialMix=80, amount=110, blurType=1,
           mapSoftness=25),
    preset("Tangential Spin Blur", tangentialMix=90, amount=95,
           blurType=1, fieldRotationSpeed=12),
    preset("Chroma Flow", chromaAmount=80, amount=85, blurType=0,
           mapSoftness=16),
    preset("Silky Long LIC", amount=150, steps=28, curvature=92,
           mapSoftness=28, ridgeSmoothness=18, jitterAmount=45),
]

PLUGINS = [
    plug("cylinder", "CC Cylinder", "CC Perspective",
         "Wraps the layer around a lit 3D cylinder with rotation, radius and Blinn-Phong shading.",
         CYL_PARAMS, CYL_PRESETS, [(1.0, CYL_BODY)], 600),
    plug("environment", "CC Environment", "CC Perspective",
         "Shows a spherical, probe or vertical-cross environment map through a movable camera.",
         ENV_PARAMS, ENV_PRESETS, [(1.0, ENV_BODY)], 0),
    plug("force-motion-blur", "CC Force Motion Blur", "CC Time",
         "Forces shutter-angle motion blur by accumulating samples along the estimated frame-to-frame motion.",
         FMB_PARAMS, FMB_PRESETS, [(0.5, FLOW_PASS), (1.0, FMB_BODY)], 320,
         uses=["history"]),
    plug("sphere", "CC Sphere", "CC Perspective",
         "Wraps the layer onto a lit 3D sphere with reflection, rim light and inside/outside rendering.",
         SPH_PARAMS, SPH_PRESETS, [(1.0, SPH_BODY)], 600),
    plug("spotlight", "CC Spotlight", "CC Perspective",
         "Casts a physical 3D spotlight cone with falloff, gel projection and shadow render modes.",
         SPOT_PARAMS, SPOT_PRESETS, [(1.0, SPOT_BODY)], 0),
    plug("tiler", "CC Tiler", "CC Distort",
         "Repeats the layer as a grid of scaled tiles around a center point.",
         TILER_PARAMS, TILER_PRESETS, [(1.0, TILER_BODY)], 0),
    plug("time-blend", "CC Time Blend", "CC Time",
         "Blends each frame with an accumulated echo of previous frames using transfer modes.",
         TB_PARAMS, TB_PRESETS, [(1.0, TB_BODY)], 0, uses=["history"]),
    plug("time-blend-fx", "CC Time Blend FX", "CC Time",
         "Accumulates frame echoes with transfer modes and property-driven accumulation for shared instances.",
         TBFX_PARAMS, TBFX_PRESETS, [(1.0, TBFX_BODY)], 0,
         uses=["history"]),
    plug("vector-blur", "CC Vector Blur", "CC Blur & Sharpen",
         "Blurs along the contours or gradient of a property map using streamline integration.",
         VB_PARAMS, VB_PRESETS, [(0.5, VB_FIELD), (1.0, VB_BODY)], 320),
    plug("vignette", "CC Vignette", "CC Stylize",
         "Darkens or brightens the frame edges with a natural lens cos^4 vignette.",
         VIG_PARAMS, VIG_PRESETS, [(1.0, VIG_BODY)], 0),
    plug("wide-time", "CC Wide Time", "CC Time",
         "Smears motion over time by blending echo steps from frames before and after the current one.",
         WIDE_PARAMS, WIDE_PRESETS, [(0.5, FLOW_PASS), (1.0, WIDE_BODY)],
         320, uses=["history"]),
]
