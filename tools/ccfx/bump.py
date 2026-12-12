"""Shared two-pass bump-map builder (CC Blobbylize, CC Glass, CC Plastic)."""
from lib import F, A, PT, C, E, LI, PROPERTY_OPTIONS

HEIGHT_PASS = r"""
vec4 aurea_main(vec2 uv) {
    float soft = max(softness, 0.5);
    vec2 stp = cc_uv(vec2(soft / 2.5));
    float sum = 0.0;
    float wsum = 0.0;
    for (int j = -3; j <= 3; ++j) {
        for (int i = -3; i <= 3; ++i) {
            vec2 o = vec2(float(i), float(j));
            float w = exp(-dot(o, o) / 5.0);
            vec2 q = uv + o * stp;
            vec4 c = MAPNAME_connected ? texture(MAPNAME, q) : cc_tex(q);
            sum += cc_prop(aurea_unpremultiply(c), property) * w;
            wsum += w;
        }
    }
    return vec4(sum / wsum, 0.0, 0.0, 1.0);
}
"""

SHADE_PASS = r"""
float bm_h(vec2 q_uv) { return HEIGHTEXPR; }
vec4 aurea_main(vec2 uv) {
    float offPx = max(2.0, softness * 0.2);
    vec2 ox = cc_uv(vec2(offPx, 0.0));
    vec2 oy = cc_uv(vec2(0.0, offPx));
    float h = bm_h(uv);
    float dhdx = (bm_h(uv + ox) - bm_h(uv - ox)) / (2.0 * offPx);
    float dhdy = (bm_h(uv + oy) - bm_h(uv - oy)) / (2.0 * offPx);
    float bumpZ = BUMPZ;
    vec3 N = normalize(vec3(-dhdx * bumpZ, -dhdy * bumpZ, 1.0));
    vec2 suv = uv DISPLACE;
    vec4 base = cc_tex(suv);
    vec4 s = aurea_unpremultiply(base);
    vec3 L = cc_light_vec(lightType, lightDirection, lightHeight, cc_px(lightPosition), cc_px(uv));
    vec3 lit = cc_shade(s.rgb, N, L, lightColor.rgb, lightIntensity / 100.0, ambient / 100.0, diffuse / 100.0,
                        specular / 100.0, roughness / 100.0, metal / 100.0);
    float a = s.a ALPHAEXPR;
    return vec4(lit * a, a);
}
"""


def light_params():
    return [F("lightIntensity", "Light Intensity", 100, 0, 200), C("lightColor", "Light Color", "#FFFFFF"),
            E("lightType", "Light Type", ["Distant Light", "Point Light"]),
            F("lightHeight", "Light Height", 35, -100, 100), PT("lightPosition", "Light Position", (0.25, 0.25)),
            A("lightDirection", "Light Direction", -45),
            F("ambient", "Ambient", 40, 0, 200), F("diffuse", "Diffuse", 60, 0, 200),
            F("specular", "Specular", 60, 0, 200), F("roughness", "Roughness", 8, 0, 100),
            F("metal", "Metal", 100, 0, 100)]


def make(kind):
    if kind == "blobbylize":
        mapname = "blobLayer"
        params = [LI(mapname, "Blob Layer"), E("property", "Property", PROPERTY_OPTIONS, 3),
                  F("softness", "Softness", 20, 0, 100), F("cutAway", "Cut Away", 0, 0, 100)]
        height = "texture(hmap, q_uv).r"
        bumpz = "30.0"
        displace = "- N.xy * cc_uv(vec2(softness * 0.6))"
        alpha = "* smoothstep(cutAway / 100.0, cutAway / 100.0 + 0.08, h + step(cutAway, 0.0))"
    elif kind == "glass":
        mapname = "bumpMap"
        params = [LI(mapname, "Bump Map"), E("property", "Property", PROPERTY_OPTIONS, 4),
                  F("softness", "Softness", 10, 0, 100), F("height", "Height", 25, -100, 100),
                  F("displacement", "Displacement", 100, -500, 500)]
        height = "texture(hmap, q_uv).r"
        bumpz = "height / 100.0 * 40.0"
        displace = "- N.xy * cc_uv(vec2(displacement * 0.1))"
        alpha = ""
    else:  # plastic
        mapname = "bumpLayer"
        params = [LI(mapname, "Bump Layer"), E("property", "Property", PROPERTY_OPTIONS, 4),
                  F("softness", "Softness", 10, 0, 100), F("height", "Height", 25, -100, 100),
                  F("cutMin", "Cut Min", 0, 0, 100), F("cutMax", "Cut Max", 100, 0, 100)]
        height = ("clamp((texture(hmap, q_uv).r - cutMin / 100.0) / max((cutMax - cutMin) / 100.0, 1e-3), 0.0, 1.0)")
        bumpz = "height / 100.0 * 40.0"
        displace = ""
        alpha = ""
    params += light_params()
    p1 = HEIGHT_PASS.replace("MAPNAME", mapname)
    p2 = (SHADE_PASS.replace("HEIGHTEXPR", height).replace("BUMPZ", bumpz)
          .replace("DISPLACE", displace).replace("ALPHAEXPR", alpha))
    passes = [{"body": p1, "target": "hmap", "scale": 0.5},
              {"body": p2, "inputs": {"hmap": "hmap"}, "libs": ["shade"]}]
    return params, passes
