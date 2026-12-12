// CC Composite (original reimplementation).
vec4 aurea_main(vec2 uv) {
    vec4 cur = texture(aurea_source, uv);
    vec4 org = original_connected ? texture(original, uv) : cur;
    int m = int(compositeMode + 0.5);
    vec4 res;
    if (m == 0)      res = org + cur * (1.0 - org.a);                    // original in front
    else if (m == 1) res = cur + org * (1.0 - cur.a);                    // original behind
    else if (m == 2) res = vec4(cur.rgb + org.rgb, max(cur.a, org.a));
    else if (m == 3) res = vec4(cur.rgb + org.rgb - cur.rgb * org.rgb, max(cur.a, org.a));
    else if (m == 4) res = vec4(cur.rgb * mix(vec3(1.0), org.rgb / max(org.a, 1e-5), org.a), cur.a);
    else if (m == 5) res = vec4(max(cur.rgb, org.rgb), max(cur.a, org.a));
    else if (m == 6) res = vec4(min(cur.rgb + (1.0 - cur.a), org.rgb + (1.0 - org.a)) * max(cur.a, org.a), max(cur.a, org.a));
    else if (m == 7) res = vec4(abs(cur.rgb - org.rgb), max(cur.a, org.a));
    else if (m == 8) res = cur * org.a;                                  // stencil alpha
    else             res = cur * (1.0 - org.a);                          // silhouette alpha
    res = mix(cur, res, opacity / 100.0);
    if (rgbOnly > 0.5) {
        vec4 s = aurea_unpremultiply(res);
        res = vec4(s.rgb * cur.a, cur.a);
    }
    return res;
}
