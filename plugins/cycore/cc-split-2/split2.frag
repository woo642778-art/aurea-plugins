// CC Split 2 (original reimplementation): asymmetric opening along A-B.
vec4 aurea_main(vec2 uv) {
    vec2 p  = aurea_uv_to_px(uv);
    vec2 a  = aurea_uv_to_px(pointA);
    vec2 b  = aurea_uv_to_px(pointB);
    vec2 ab = b - a;
    float len = max(length(ab), 1.0);
    vec2 dir = ab / len;
    vec2 nrm = vec2(-dir.y, dir.x);
    float s = dot(p - a, dir) / len;           // 0 at A, 1 at B
    float d = dot(p - a, nrm);                 // signed distance to the line (px)
    if (s <= 0.0 || s >= 1.0) return texture(aurea_source, uv);
    float w = mix(split1, split2, s) * sin(AUREA_PI * s) * 0.5;
    float ad = abs(d);
    if (ad < w) return vec4(0.0);
    float L = len * 0.5;
    float dd = sign(d) * (ad - w * exp(-(ad - w) / L));
    vec2 src = a + dir * (s * len) + nrm * dd;
    return texture(aurea_source, aurea_px_to_uv(src - p) + uv);
}
