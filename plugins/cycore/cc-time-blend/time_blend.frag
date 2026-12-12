// CC Time Blend (original reimplementation): feedback through the previous frame.
vec4 tbMix(vec4 cur, vec4 prev, int m) {
    float a = max(cur.a, prev.a);
    if (m == 0) return cur + prev * (1.0 - cur.a);
    if (m == 1) return vec4(cur.rgb + prev.rgb, a);
    if (m == 2) return vec4(cur.rgb + prev.rgb - cur.rgb * prev.rgb, a);
    if (m == 3) return vec4(cur.rgb * mix(vec3(1.0), prev.rgb / max(prev.a, 1e-5), prev.a), cur.a);
    if (m == 4) return vec4(max(cur.rgb, prev.rgb), a);
    if (m == 5) return vec4(min(cur.rgb + (1.0 - cur.a), prev.rgb + (1.0 - prev.a)) * a, a);
    return vec4(abs(cur.rgb - prev.rgb), a);
}
vec4 aurea_main(vec2 uv) {
    vec4 cur = texture(aurea_source, uv);
    vec4 prev = texture(aurea_history, uv);
    int ct = int(clearTo + 0.5);
    if (aurea.time.y < 0.5 || clear > 0.5) {
        prev = ct == 0 ? vec4(0.0) : (ct == 1 ? cur : vec4(0.0, 0.0, 0.0, 1.0));
    }
    prev *= accumulation / 100.0;
    return tbMix(cur, prev, int(transferMode + 0.5));
}
