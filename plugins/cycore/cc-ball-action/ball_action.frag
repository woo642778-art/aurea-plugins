// CC Ball Action (original reimplementation).
float h1(float n) { return fract(sin(n * 12.9898) * 43758.5453); }
float h2(vec2 c) { return h1(dot(c, vec2(1.0, 157.0))); }

mat3 rx(float a) { float c = cos(a), s = sin(a); return mat3(1, 0, 0, 0, c, s, 0, -s, c); }
mat3 ry(float a) { float c = cos(a), s = sin(a); return mat3(c, 0, -s, 0, 1, 0, s, 0, c); }
mat3 rz(float a) { float c = cos(a), s = sin(a); return mat3(c, s, 0, -s, c, 0, 0, 0, 1); }

mat3 rotFor(float a) {
    int ax = int(rotationAxis + 0.5);
    float x = (ax == 0 || ax == 3 || ax == 4 || ax == 6) ? a : 0.0;
    float y = (ax == 1 || ax == 3 || ax == 5 || ax == 6) ? a : 0.0;
    float z = (ax == 2 || ax == 4 || ax == 5 || ax == 6) ? a : 0.0;
    return rz(z) * ry(y) * rx(x);
}

float twistOf(vec2 q, vec2 S, vec2 cellUv) {
    int tp = int(twistProperty + 0.5);
    float v;
    if (tp == 0) v = q.x / S.x + 0.5;
    else if (tp == 1) v = q.y / S.y + 0.5;
    else if (tp == 2) v = abs(q.x) / (S.x * 0.5);
    else if (tp == 3) v = abs(q.y) / (S.y * 0.5);
    else if (tp == 4) v = length(q) / (length(S) * 0.5);
    else v = aurea_luma(aurea_unpremultiply(texture(aurea_source, cellUv)).rgb);
    return twistAngle * v;
}

vec4 aurea_main(vec2 uv) {
    vec2 S = aurea.layer.xy;
    vec2 C = S * 0.5;
    vec2 p = aurea_uv_to_px(uv);
    float scale = max(S.x, S.y) / 1000.0;
    float g = max(gridSpacing * scale * 2.0, 1.0);
    float D = 2.0 * S.y;                                  // camera distance
    vec3 ro = vec3(0.0, 0.0, -D);
    vec3 rd = normalize(vec3(p - C, D));
    // invert the (twisted) plane rotation by fixed-point iteration
    vec2 q = p - C;
    for (int it = 0; it < 3; it++) {
        vec2 cu = uv + aurea_px_to_uv(q + C - p);
        mat3 M = rotFor(rotation + twistOf(q, S, cu));
        vec3 n = M * vec3(0.0, 0.0, 1.0);
        float dn = dot(rd, n);
        if (abs(dn) < 1e-4) break;
        float tt = dot(-ro, n) / dn;
        vec3 X = ro + rd * tt;
        q = (transpose(M) * X).xy;
    }
    vec2 c0 = floor((q + C) / g);
    float R = g * 0.5 * ballSize / 100.0;
    vec4 best = vec4(0.0);
    float bestZ = 1e9;
    for (int j = -2; j <= 2; j++)
    for (int i = -2; i <= 2; i++) {
        vec2 id = c0 + vec2(i, j);
        vec2 rest = (id + 0.5) * g - C;
        vec2 cuv = uv + aurea_px_to_uv(rest + C - p);
        vec4 col = texture(aurea_source, cuv);
        if (col.a < 0.01) continue;
        mat3 M = rotFor(rotation + twistOf(rest, S, cuv));
        vec3 rnd = vec3(h2(id + 0.1), h2(id + 0.5), h2(id + 0.9)) * 2.0 - 1.0;
        rnd = rz(instability * (h2(id + 1.3) - 0.5) * 2.0) * rnd;
        vec3 P = M * vec3(rest, 0.0) + rnd * scatter * scale;
        if (P.z <= -D * 0.9) continue;
        float persp = D / (D + P.z);
        vec2 sc = C + P.xy * persp;
        float r = R * persp;
        vec2 d = p - sc;
        float dd = length(d);
        if (dd > r + 1.0 || P.z > bestZ) continue;
        vec2 nq = d / max(r, 1e-3);
        float nz = sqrt(max(1.0 - dot(nq, nq), 0.0));
        vec3 N = vec3(nq, -nz);
        float diff = max(dot(N, normalize(vec3(-0.4, -0.5, -0.75))), 0.0);
        float spec = pow(max(dot(reflect(normalize(vec3(-0.4, -0.5, -0.75)), N), vec3(0.0, 0.0, 1.0)), 0.0), 24.0);
        vec4 s = aurea_unpremultiply(col);
        vec3 rgb = s.rgb * (0.25 + 0.85 * diff) + spec * 0.35;
        float a = clamp(r - dd + 0.5, 0.0, 1.0) * s.a;
        best = vec4(rgb * a, a);
        bestZ = P.z;
    }
    return best;
}
