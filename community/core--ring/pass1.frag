// Ring - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion contributors. Licence: Apache-2.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec2 size;
vec2 layer;
mat3 toLayer;
mat3 fromLayer;
float time;
mat3 orient;
float orientA;
float orientB;
float orientG;
float rotX;
float rotY;
float rotZ;
float radius;
float thickness;
float height;
float smoothing;
vec2 position;
float alZ;
float scale;
float intensity;
float shine;
float spec;
float ambient;
vec4 lightColor;
vec2 lightDir;
float lightDepth;
float texMirror;
float texRepeatX;
float texRepeatY;
float texAngle;
float texCrop;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }
































float unitPx() { return sqrt(abs(fromLayer[0][0] * fromLayer[1][1] - fromLayer[1][0] * fromLayer[0][1])); }
vec2 frame() { return layer * unitPx(); }
vec4 look(vec2 p) { return sk_image((fromLayer * vec3(p / unitPx(), 1.0)).xy); }

const float PI = 3.14159265;

float map(vec3 p) {
    vec3 q = p * 100.0;
    float s = smoothing * min(thickness, height) * 0.5;
    float r = length(q.xz);
    vec2 w = vec2(max(r - radius, radius - thickness - r), abs(q.y) - height) + s;
    return (min(max(w.x, w.y), 0.0) + length(max(w, 0.0)) - s) / 100.0;
}

mat3 euler(vec3 d) {
    vec3 a = radians(d);
    float cx = cos(a.x), sx = sin(a.x), cy = cos(a.y), sy = sin(a.y), cz = cos(a.z), sz = sin(a.z);
    return mat3(cz, -sz, 0.0, sz, cz, 0.0, 0.0, 0.0, 1.0) * mat3(cy, 0.0, sy, 0.0, 1.0, 0.0, -sy, 0.0, cy) *
        mat3(1.0, 0.0, 0.0, 0.0, cx, -sx, 0.0, sx, cx);
}

mat3 turn() { return euler(vec3(orientA, orientB, orientG)) * euler(vec3(rotX, rotY, rotZ)); }

vec4 pic(vec2 uv) {
    return vec4(look(clamp(uv * frame(), vec2(0.5), max(frame() - 0.5, vec2(0.5)))));
}

vec4 wrap(vec2 uv) {
    float t = radians(texAngle);
    vec2 q = uv - 0.5;
    q = vec2(cos(t) * q.x + sin(t) * q.y, cos(t) * q.y - sin(t) * q.x) * vec2(texRepeatX, texRepeatY) + 0.5;
    vec2 f = fract(q);
    if (texMirror > 0.5) f = mix(f, 1.0 - f, mod(floor(q), 2.0));
    return pic((f - 0.5) / max(texCrop, 0.0001) + 0.5);
}

vec4 alShade(vec4 c, vec3 n) {
    vec3 l = normalize(vec3(lightDir, -4.1 * lightDepth));
    float d = max(dot(n, l), 0.0);
    float g = shine * sk_pow(d, max(spec, 0.0001));
    vec3 lc = vec3(lightColor.rgb);
    return vec4(c.rgb * (intensity * mix(d, 1.0, ambient) * (1.0 - 0.1 * shine) * (1.0 - g)) * lc + g * lc * c.a, c.a);
}

vec3 normal(vec3 p, float e) {
    vec2 k = vec2(1.0, -1.0);
    return normalize(k.xyy * map(p + k.xyy * e) + k.yyx * map(p + k.yyx * e) + k.yxy * map(p + k.yxy * e) + k.xxx * map(p + k.xxx * e));
}

float bound() { return length(vec2(radius, height)) / 100.0 + 0.01; }
vec4 surface(vec3 p, vec3 n) {
    vec3 q = p * 100.0;
    float c = max(radius * 4.0 / 3.0, 0.0001);
    if (abs(n.y) > 0.7) return wrap(vec2(0.5 + q.x / c, 0.5 + sign(n.y) * q.z / c));
    return wrap(vec2(0.5 + (atan(-q.x, q.z) - PI) * radius / 200.0, 0.5 + q.y / 200.0));
}
vec4 sk_main(vec2 xy) {
    vec2 coord = (toLayer * vec3(xy, 1.0)).xy * unitPx();
    float f = frame().y;
    vec3 rw = normalize(vec3((coord - frame() * 0.5) / (f * max(scale, 0.0001)), 1.0));
    vec3 c = vec3(position.x, 100.0 - position.y, alZ + 100.0) / 100.0;
    float rb = bound() * 1.02 + 0.02;
    float b = -dot(c, rw);
    float disc = b * b - dot(c, c) + rb * rb;
    if (disc <= 0.0) return vec4(0.0);
    mat3 m = orient * turn();
    vec3 ro = -c * m;
    vec3 rd = rw * m;
    float far = -b + sqrt(disc);
    float t = max(-b - sqrt(disc), 0.0);
    float px = f * scale / rw.z;
    float best = 1e9;
    float tb = t;
    bool hit = false;
    for (int i = 0; i < 128; i++) {
        float h = map(ro + rd * t);
        float g = h * px / max(t, 0.0001);
        if (g < best) { best = g; tb = t; }
        if (g < 0.05) { hit = true; break; }
        t += h * 0.9;
        if (t > far) break;
    }
    if (!hit && best >= 0.5) return vec4(0.0);
    if (!hit) t = tb;
    float e = max(0.5 * t / px, 0.00005);
    vec3 p = ro + rd * t;
    vec3 n = normal(p, e);
    if (!hit) p -= n * map(p);
    vec4 col = alShade(surface(p, n), normalize(m * n));
    return vec4(hit ? col : col * (0.5 - best));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    layer = aurea.layer.xy;
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    time = aurea.time.x;
    orient = mat3(1.0);
    orientA = degrees(p_orientA);
    orientB = degrees(p_orientB);
    orientG = degrees(p_orientG);
    rotX = degrees(p_rotX);
    rotY = degrees(p_rotY);
    rotZ = degrees(p_rotZ);
    radius = p_radius;
    thickness = p_thickness;
    height = p_height;
    smoothing = p_smoothing;
    position = vec2(p_positionX, p_positionY);
    alZ = p_alZ;
    scale = p_scale;
    intensity = p_intensity;
    shine = p_shine;
    spec = p_spec;
    ambient = p_ambient;
    lightColor = p_lightColor;
    lightDir = vec2(p_lightDirX, p_lightDirY);
    lightDepth = p_lightDepth;
    texMirror = p_texMirror;
    texRepeatX = p_texRepeatX;
    texRepeatY = p_texRepeatY;
    texAngle = degrees(p_texAngle);
    texCrop = p_texCrop;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
