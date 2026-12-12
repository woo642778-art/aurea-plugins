from lib import F, I, A, PT, C, B, E, LI
from bump import light_params

ROT3 = r"""
mat3 pr_rot(float q_x, float q_y, float q_z) {
    float cx = cos(q_x); float sx = sin(q_x);
    float cy = cos(q_y); float sy = sin(q_y);
    float cz = cos(q_z); float sz = sin(q_z);
    mat3 rx = mat3(1.0, 0.0, 0.0, 0.0, cx, sx, 0.0, -sx, cx);
    mat3 ry = mat3(cy, 0.0, -sy, 0.0, 1.0, 0.0, sy, 0.0, cy);
    mat3 rz = mat3(cz, sz, 0.0, -sz, cz, 0.0, 0.0, 0.0, 1.0);
    return rz * ry * rx;
}
vec4 pr_layer(vec2 q_l) {
    if (q_l.x < 0.0 || q_l.x > 1.0 || q_l.y < 0.0 || q_l.y > 1.0) return vec4(0.0);
    return cc_tex(aurea_uv_from_layer(q_l));
}
vec4 pr_lit(vec4 q_c, vec3 q_n, vec2 q_ppx) {
    vec4 s = aurea_unpremultiply(q_c);
    vec3 N = normalize(vec3(q_n.x, q_n.y, -q_n.z));
    vec3 L = cc_light_vec(lightType, lightDirection, lightHeight, cc_px(lightPosition), q_ppx);
    vec3 rgb = cc_shade(s.rgb, N, L, lightColor.rgb, lightIntensity / 100.0, ambient / 100.0, diffuse / 100.0,
                        specular / 100.0, roughness / 100.0, metal / 100.0);
    return vec4(rgb * s.a, s.a);
}
"""

CYLINDER = ROT3 + r"""
vec4 aurea_main(vec2 uv) {
    vec2 Lsz = aurea.layer.xy;
    vec2 P = aurea_layer_uv(uv) * Lsz - Lsz * 0.5;
    float f = length(Lsz) * 1.5;
    vec3 pos = vec3(aurea_layer_uv(position) * Lsz - Lsz * 0.5, positionZ);
    mat3 R = pr_rot(rotationX, rotationY, rotationZ);
    mat3 Ri = transpose(R);
    vec3 ro = Ri * (vec3(0.0, 0.0, -f) - pos);
    vec3 rd = Ri * normalize(vec3(P, f));
    float rad = max(radius / 100.0 * Lsz.x * 0.5, 1.0);
    float a = dot(rd.xz, rd.xz);
    float b = 2.0 * dot(ro.xz, rd.xz);
    float c = dot(ro.xz, ro.xz) - rad * rad;
    float disc = b * b - 4.0 * a * c;
    if (disc < 0.0 || a < 1e-8) return vec4(0.0);
    float sq = sqrt(disc);
    float tn = (-b - sq) / (2.0 * a);
    float tf = (-b + sq) / (2.0 * a);
    int mode = cc_i(renderMode);
    vec3 hn = ro + rd * tn;
    vec3 hf = ro + rd * tf;
    bool okN = tn > 0.0 && abs(hn.y) <= Lsz.y * 0.5 && mode != 2;
    bool okF = tf > 0.0 && abs(hf.y) <= Lsz.y * 0.5 && mode != 1;
    vec4 colN = vec4(0.0);
    vec4 colF = vec4(0.0);
    if (okN) {
        vec2 l = vec2(atan(hn.x, -hn.z) / (2.0 * AUREA_PI) + 0.5, hn.y / Lsz.y + 0.5);
        colN = pr_lit(pr_layer(l), R * vec3(hn.x, 0.0, hn.z) / rad, cc_px(uv));
    }
    if (okF) {
        vec2 l = vec2(atan(hf.x, -hf.z) / (2.0 * AUREA_PI) + 0.5, hf.y / Lsz.y + 0.5);
        colF = pr_lit(pr_layer(l), -(R * vec3(hf.x, 0.0, hf.z)) / rad, cc_px(uv));
    }
    return cc_over(colN, colF);
}
"""

SPHERE = ROT3 + r"""
vec4 aurea_main(vec2 uv) {
    vec2 Lsz = aurea.layer.xy;
    vec2 P = aurea_layer_uv(uv) * Lsz - Lsz * 0.5;
    float f = length(Lsz) * 1.5;
    vec3 pos = vec3(aurea_layer_uv(offset) * Lsz - Lsz * 0.5, 0.0);
    mat3 R = pr_rot(rotationX, rotationY, rotationZ);
    mat3 Ri = transpose(R);
    vec3 ro = Ri * (vec3(0.0, 0.0, -f) - pos);
    vec3 rd = Ri * normalize(vec3(P, f));
    float rad = max(radius / 100.0 * 0.5 * min(Lsz.x, Lsz.y), 1.0);
    float b = dot(ro, rd);
    float c = dot(ro, ro) - rad * rad;
    float disc = b * b - c;
    if (disc < 0.0) return vec4(0.0);
    float sq = sqrt(disc);
    float tn = -b - sq;
    float tf = -b + sq;
    int mode = cc_i(renderMode);
    vec4 colN = vec4(0.0);
    vec4 colF = vec4(0.0);
    if (tn > 0.0 && mode != 2) {
        vec3 h = (ro + rd * tn) / rad;
        vec2 l = vec2(atan(h.x, -h.z) / (2.0 * AUREA_PI) + 0.5, acos(clamp(-h.y, -1.0, 1.0)) / AUREA_PI);
        colN = pr_lit(pr_layer(l), R * h, cc_px(uv));
    }
    if (tf > 0.0 && mode != 1) {
        vec3 h = (ro + rd * tf) / rad;
        vec2 l = vec2(atan(h.x, -h.z) / (2.0 * AUREA_PI) + 0.5, acos(clamp(-h.y, -1.0, 1.0)) / AUREA_PI);
        colF = pr_lit(pr_layer(l), -(R * h), cc_px(uv));
    }
    return cc_over(colN, colF);
}
"""

SPOTLIGHT = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    float hpx = max(height / 100.0 * length(aurea.layer.xy), 1.0);
    vec3 Lp = vec3(cc_px(fromPoint), -hpx);
    vec3 D = normalize(vec3(cc_px(toPoint), 0.0) - Lp);
    vec3 v = normalize(vec3(P, 0.0) - Lp);
    float outer = clamp(coneAngle, 0.001, 1.55);
    float inner = outer * (1.0 - clamp(edgeSoftness / 100.0, 0.0, 1.0) * 0.95);
    float spot = smoothstep(cos(outer), cos(inner), dot(v, D));
    float lambert = max(v.z, 0.0);
    vec3 light = color.rgb * spot * lambert * (intensity / 100.0);
    vec4 base = cc_tex(uv);
    int m = cc_i(renderMode);
    if (m == 0) return vec4(light, 1.0);
    if (m == 1) return vec4(base.rgb * light, base.a);
    if (m == 2) return vec4(base.rgb + light * base.a, base.a);
    return base * clamp(spot * lambert, 0.0, 1.0);
}
"""

ENVIRONMENT = r"""
vec4 aurea_main(vec2 uv) {
    vec3 ro;
    vec3 rd;
    aurea_ray(uv, ro, rd);
    rd = normalize(rd);
    vec2 m;
    if (cc_i(mapping) == 1) {
        float r = acos(clamp(-rd.z, -1.0, 1.0)) / (AUREA_PI * max(length(rd.xy), 1e-5));
        m = vec2(0.5) + 0.5 * rd.xy * r;
    } else {
        m = vec2(fract(atan(rd.x, rd.z) / (2.0 * AUREA_PI) + 0.5 + horizontalOffset / (2.0 * AUREA_PI)),
                 acos(clamp(-rd.y, -1.0, 1.0)) / AUREA_PI);
    }
    vec4 env = environment_connected ? texture(environment, m) : cc_tex(aurea_uv_from_layer(m));
    vec4 base = cc_tex(uv);
    if (useLayerAlpha > 0.5) return env * base.a;
    return env;
}
"""

EFFECTS = [
    dict(slug="cylinder", name="CC Cylinder", cat="Perspective", libs=["shade"],
         desc="Wraps the layer around a 3D cylinder with rotation, position and lighting.",
         params=[F("radius", "Radius (%)", 30, 1, 400), PT("position", "Position", (0.5, 0.5)),
                 F("positionZ", "Position Z", 0, -5000, 5000),
                 A("rotationX", "Rotation X", 0), A("rotationY", "Rotation Y", 0), A("rotationZ", "Rotation Z", 0),
                 E("renderMode", "Render", ["Full", "Outside", "Inside"])] + light_params(),
         frag=CYLINDER),
    dict(slug="sphere", name="CC Sphere", cat="Perspective", libs=["shade"],
         desc="Maps the layer onto a 3D sphere with rotation and lighting.",
         params=[A("rotationX", "Rotation X", 0), A("rotationY", "Rotation Y", 0), A("rotationZ", "Rotation Z", 0),
                 F("radius", "Radius (%)", 90, 1, 400), PT("offset", "Offset", (0.5, 0.5)),
                 E("renderMode", "Render", ["Full", "Outside", "Inside"])] + light_params(),
         frag=SPHERE),
    dict(slug="environment", name="CC Environment", cat="Perspective", kind="shader3d",
         desc="Shows an environment map (spherical or light-probe) as seen through the composition camera.",
         notes="Apply to a comp-size solid. Without an environment layer the effect uses its own layer as the map.",
         params=[LI("environment", "Environment"), E("mapping", "Mapping", ["Spherical", "Probe"]),
                 A("horizontalOffset", "Horizontal Offset", 0), B("useLayerAlpha", "Use Layer Alpha", False)],
         frag=ENVIRONMENT),
    dict(slug="spotlight", name="CC Spotlight", cat="Perspective",
         desc="A cone of light thrown from a raised light position onto the layer.",
         params=[PT("fromPoint", "From", (0.25, 0.2)), PT("toPoint", "To", (0.55, 0.6)),
                 F("height", "Height", 30, 1, 200), A("coneAngle", "Cone Angle", 25, 0, 89),
                 F("edgeSoftness", "Edge Softness", 50, 0, 100), C("color", "Color", "#FFFFFF"),
                 F("intensity", "Intensity", 100, 0, 400),
                 E("renderMode", "Render", ["Light", "Light * Source", "Light + Source", "Light in Alpha"], 1)],
         frag=SPOTLIGHT),
]
