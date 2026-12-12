// CC Rainfall (original reimplementation): 5 depth layers of streaks on
// scrolling grids aligned with the fall direction.
float h1(float n) { return fract(sin(n * 12.9898 + randomSeed * 78.233) * 43758.5453); }
float h2(vec2 c) { return h1(dot(c, vec2(1.0, 157.0))); }

vec4 aurea_main(vec2 uv) {
    vec4 base = texture(aurea_source, uv);
    vec2 p = aurea_uv_to_px(uv);
    vec2 S = aurea.layer.xy;
    float scale = S.y / 1080.0;
    float t = aurea.time.x;
    float bgLum = aurea_luma(aurea_unpremultiply(base).rgb);
    float rain = 0.0;
    const int LAYERS = 5;
    for (int l = 0; l < LAYERS; l++) {
        float fl = float(l);
        float z = mix(1.0, 1.0 - 0.8 * sceneDepth / 10000.0, fl / float(LAYERS - 1));   // 1 = near
        float spd = speed * scale * z;
        float wnd = wind * scale * z * (1.0 + windVariation / 100.0 * (h1(fl + 9.0) - 0.5));
        vec2 vel = vec2(wnd, spd);
        float vlen = max(length(vel), 1.0);
        vec2 fd = vel / vlen;                         // fall direction
        vec2 sd = vec2(fd.y, -fd.x);                  // across
        // grid in (across, along) space, scrolling along the fall direction
        vec2 q = vec2(dot(p, sd), dot(p, fd) - t * vlen);
        float density = max(drops, 1.0) / float(LAYERS);
        float cw = sqrt(S.x * S.y / density) * 0.6;
        float ch = cw * 6.0;
        float len = clamp(vlen / 30.0, 4.0, ch * 0.9);   // motion-blurred streak (about 1/30 s)
        float wid = max(dropSize * 0.35 * z * scale * 1.5, 0.35);
        vec2 cellQ = vec2(q.x / cw, q.y / ch);
        vec2 c0 = floor(cellQ);
        for (int j = 0; j <= 1; j++) {
            vec2 id = vec2(c0.x, c0.y - float(j)) + fl * 131.0;
            if (h2(id + 0.5) > 0.85) continue;
            float jx = h2(id + 1.3) * (1.0 + spread / 100.0) - spread / 200.0;
            float jy = h2(id + 2.1);
            vec2 head = vec2((c0.x + jx) * cw, (c0.y - float(j) + jy) * ch);
            float along = q.y - head.y;
            if (along < -len || along > 0.0) continue;
            float dx = abs(q.x - head.x);
            float s = clamp(wid - dx + 0.5, 0.0, 1.0) * (1.0 + along / len) ;
            rain += s * (0.35 + 0.65 * z);
        }
    }
    rain = clamp(rain, 0.0, 1.0);
    float a = rain * opacity / 100.0 * (1.0 + reflInfluence / 100.0 * (bgLum * 2.0 - 0.5));
    a = clamp(a, 0.0, 1.0);
    vec3 dropCol = color.rgb * mix(1.0, 0.5 + bgLum * 1.5, reflInfluence / 100.0);
    vec4 drop = vec4(dropCol * a, a);
    if (compositeOriginal < 0.5) return drop;
    if (int(transferMode + 0.5) == 1) return vec4(max(base.rgb, dropCol * a + base.rgb * (1.0 - a)), max(base.a, a));
    return drop + base * (1.0 - a);
}
