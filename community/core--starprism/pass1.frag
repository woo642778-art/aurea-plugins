// Star Prism - ported to AUREA GLSL from SkSL.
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
float alight;
float alZ;
vec2 alLight;
float alElev;
mat3 orient;
float rotX;
float rotY;
float rotZ;
float points;
float radius;
float inner;
float depth;
float smoothing;
vec2 position;
float scale;
float style;
float perspective;
float shading;
float light;
float shine;
float lighting;
float ambient;
float lightHeight;
vec4 lightColor;
float glossiness;
float texMode;
float texRepeatX;
float texRepeatY;
float texMirror;
float texAngle;
vec2 texOffset;
float texCrop;
float texAnchor;
float starStyle;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }








































float unitPx() { return sqrt(abs(fromLayer[0][0] * fromLayer[1][1] - fromLayer[1][0] * fromLayer[0][1])); }
vec2 frame() { return layer * unitPx(); }
vec4 look(vec2 p) { return sk_image((fromLayer * vec3(p / unitPx(), 1.0)).xy); }

const float PI = 3.14159265;

mat3 turn() {
    vec3 a = radians(vec3(rotX, rotY, rotZ));
    float cx = cos(a.x), sx = sin(a.x), cy = cos(a.y), sy = sin(a.y), cz = cos(a.z), sz = sin(a.z);
    return mat3(cz, -sz, 0.0, sz, cz, 0.0, 0.0, 0.0, 1.0) * mat3(cy, 0.0, sy, 0.0, 1.0, 0.0, -sy, 0.0, cy) *
        mat3(1.0, 0.0, 0.0, 0.0, cx, -sx, 0.0, sx, cx);
}

vec4 pic(vec2 uv) {
    return vec4(look(clamp(uv * frame(), vec2(0.5), max(frame() - 0.5, vec2(0.5)))));
}

vec2 cover(vec2 uv, vec2 face) {
    float r = (face.x / max(face.y, 0.0001)) / (frame().x / max(frame().y, 0.0001));
    return (uv - 0.5) * (r > 1.0 ? vec2(1.0, 1.0 / r) : vec2(r, 1.0)) + 0.5;
}

vec4 shade(vec4 c, vec3 n, vec3 v) {
    float a = radians(light);
    if (lighting > 0.5) {
        float d = max(dot(n, normalize(vec3(cos(a), -sin(a), -lightHeight))), 0.0);
        vec3 lit = c.rgb * ((lighting > 1.5 ? 0.0 : 0.38) + (ambient + shading * d) * vec3(lightColor.rgb));
        float g = shine * sk_pow(d, glossiness);
        return vec4(min(lit + g * (c.a - lit), vec3(c.a)), c.a);
    }
    vec3 l = normalize(vec3(cos(a), -sin(a), -1.2));
    float k = 1.0 - shading + shading * (0.3 + 0.85 * max(dot(n, l), 0.0));
    float s = shine * sk_pow(max(dot(n, normalize(l + v)), 0.0), 40.0);
    return vec4(min(c.rgb * k + s * c.a, vec3(c.a)), c.a);
}

vec4 tiled(vec2 uv, vec2 face) {
    vec2 q = uv - 0.5;
    if (texMode < 1.5) q *= face / max(min(face.x, face.y), 0.0001);
    float t = radians(texAngle);
    q = vec2(cos(t) * q.x + sin(t) * q.y, cos(t) * q.y - sin(t) * q.x) * vec2(texRepeatX, texRepeatY) + 0.5 - texOffset - texAnchor * (0.5 * vec2(texRepeatX, texRepeatY) + 0.5);
    vec2 f = fract(q);
    if (texAnchor > 0.5) {
        if (texRepeatX <= 0.0 && texOffset.x == 0.0) f.x = 1.0;
        if (texRepeatY <= 0.0 && texOffset.y == 0.0) f.y = 1.0;
    }
    if (texMirror > 0.5) f = mix(f, 1.0 - f, mod(floor(q), 2.0));
    f = (f - 0.5) * texCrop + 0.5;
    if (f.x < 0.0 || f.y < 0.0 || f.x > 1.0 || f.y > 1.0) return vec4(0.0);
    return pic(f);
}

vec4 tex(vec2 uv, vec2 face) { return texMode < 0.5 ? pic(cover(uv, face)) : tiled(uv, face); }

vec4 wrap(vec2 uv) { return texMode < 0.5 ? pic(uv) : tiled(uv, vec2(1.0)); }

float sdBox(vec3 p, vec3 h) {
    vec3 q = abs(p) - h;
    return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0);
}

float sdRoundBox(vec3 p, vec3 h, float r) {
    return sdBox(p, h - r) - r;
}

float extrude(float d, float z, float h, float r) {
    vec2 w = vec2(d + r, abs(z) - h + r);
    return min(max(w.x, w.y), 0.0) + length(max(w, 0.0)) - r;
}

vec4 boxFace(vec3 p, vec3 n, vec3 h) {
    vec3 a = abs(n);
    vec2 uv = vec2(0);
    vec2 face = vec2(0);
    if (a.z >= a.x && a.z >= a.y) {
        uv = vec2(n.z < 0.0 ? p.x : -p.x, p.y) / h.xy;
        face = h.xy;
    } else if (a.x >= a.y) {
        uv = vec2(n.x > 0.0 ? p.z : -p.z, p.y) / h.zy;
        face = h.zy;
    } else {
        uv = vec2(p.x, n.y < 0.0 ? -p.z : p.z) / h.xz;
        face = h.xz;
    }
    return tex(uv * 0.5 + 0.5, face);
}

vec4 front(vec3 p, vec3 n, float r) {
    return tex(vec2(n.z > 0.0 ? -p.x : p.x, p.y) / r * 0.5 + 0.5, vec2(1.0));
}

vec4 facet(vec3 p, vec3 n, float r) {
    vec3 f = normalize(sign(n));
    vec3 w = vec3(-f.z, 0.0, f.x);
    vec3 u = dot(w, w) > 0.0 ? normalize(w) : vec3(1.0, 0.0, 0.0);
    return tex(vec2(dot(p, u), dot(p, cross(u, f))) / r * 0.5 + 0.5, vec2(1.0));
}

float star(vec2 p, float outer, float inner, float n) {
    float an = PI / n;
    float b = mod(atan(p.x, -p.y), 2.0 * an);
    b = b > an ? 2.0 * an - b : b;
    vec2 q = length(p) * vec2(cos(b), sin(b));
    vec2 a = vec2(outer, 0.0);
    vec2 e = inner * vec2(cos(an), sin(an)) - a;
    vec2 w = q - a;
    float d = length(w - e * clamp(dot(w, e) / dot(e, e), 0.0, 1.0));
    return e.x * w.y - e.y * w.x > 0.0 ? -d : d;
}
float pointed(vec3 p, float outer, float low, float n, float h) {
    float an = PI / n;
    float b = mod(atan(p.x, -p.y), 2.0 * an);
    b = b > an ? 2.0 * an - b : b;
    vec3 q = vec3(length(p.xy) * vec2(cos(b), sin(b)), abs(p.z));
    vec3 a = vec3(0.0, 0.0, h);
    vec3 f = normalize(cross(vec3(outer, 0.0, -h), vec3(low * cos(an), low * sin(an), -h)));
    return dot(q - a, f.z < 0.0 ? -f : f);
}
float bound() { return length(vec2(radius, depth)); }
float map(vec3 p) {
    if (alight > 0.5) { float k = floor(points + 0.0001); return extrude(star(p.xy, radius, radius * 0.4985 / sin(PI / k + 0.5231), k), p.z, depth, 0.0); }
    if (starStyle > 0.5) return pointed(p, radius, radius * inner, floor(points + 0.5), depth);
    float r = smoothing * min(radius * inner, depth) * 0.5;
    return extrude(star(p.xy, radius, radius * inner, floor(points + 0.5)), p.z, depth, r);
}
vec4 surface(vec3 p, vec3 n) {
    if (alight > 0.5) {
        vec2 f = vec2(0.45 + 0.5607 * p.x / radius, 0.5496 + 0.5607 * p.y / radius);
        float d = 0.3735 * p.z / max(depth, 0.0001);
        if (abs(n.z) < 0.5 && abs(n.x) * 1.1 > abs(n.y)) f.x = 0.45 + sign(n.x) * d;
        if (abs(n.z) < 0.5 && abs(n.x) * 1.1 <= abs(n.y)) f.y = 0.5496 + sign(n.y) * d;
        return wrap(f);
    }
    return front(p, n, radius);
}

vec3 normal(vec3 p, float e) {
    vec2 k = vec2(1.0, -1.0);
    return normalize(k.xyy * map(p + k.xyy * e) + k.yyx * map(p + k.yyx * e) + k.yxy * map(p + k.yxy * e) + k.xxx * map(p + k.xxx * e));
}

vec4 paint(vec3 p, vec3 n, mat3 m, vec3 rw) {
    return shade(surface(p, n), normalize(m * n), -rw);
}


vec4 alShade(vec4 c, vec3 n) {
    vec3 l = normalize(vec3(alLight, -4.1 * alElev));
    float d = max(dot(n, l), 0.0);
    float g = shine * sk_pow(d, max(glossiness, 0.0001));
    vec3 lc = vec3(lightColor.rgb);
    return vec4(c.rgb * (shading * mix(d, 1.0, ambient) * (1.0 - 0.1 * shine) * (1.0 - g)) * lc + g * lc * c.a, c.a);
}

vec4 alMain(vec2 coord) {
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

vec4 sk_main(vec2 xy) {
    vec2 coord = (toLayer * vec3(xy, 1.0)).xy * unitPx();
    if (alight > 0.5) return alMain(coord);
    float unit = max(min(frame().x, frame().y) * 0.5 * scale, 0.5);
    float rb = bound();
    float dist = max(2.0 + 40.0 * sk_pow(1.0 - clamp(perspective, 0.0, 1.0), 3.0), rb + 0.5);
    vec3 rw = normalize(vec3((coord - frame() * 0.5 - position * (style > 0.5 ? scale : 1.0)) / unit, dist));
    vec3 ow = vec3(0.0, 0.0, -dist);
    float reach = rb + 2.0 * dist / (unit * max(dist - rb, 0.1));
    float b = dot(ow, rw);
    float disc = b * b - dot(ow, ow) + reach * reach;
    if (disc <= 0.0) return vec4(0.0);
    mat3 m = orient * turn();
    vec3 ro = ow * m;
    vec3 rd = rw * m;
    float far = -b + sqrt(disc);
    float t = max(-b - sqrt(disc), 0.0);
    float px = unit * dist / rw.z;
    float best = 1e9;
    float tb = t;
    bool hit = false;
    for (int i = 0; i < 112; i++) {
        float h = map(ro + rd * t);
        float g = h * px / max(t, 0.0001);
        if (g < best) { best = g; tb = t; }
        if (g < 0.2) { hit = true; break; }
        t += h * 0.9;
        if (t > far) break;
    }
    if (!hit && best >= 1.0) return vec4(0.0);
    if (!hit) t = tb;
    float e = max(0.5 * t / px, 0.0005);
    vec3 p = ro + rd * t;
    vec3 n = normal(p, e);
    if (!hit) p -= n * map(p);
    vec4 c = paint(p, n, m, rw);
    if (hit && c.a < 0.996 && lighting < 0.5) {
        float s = far;
        bool back = false;
        for (int i = 0; i < 64; i++) {
            float h = map(ro + rd * s);
            if (h * px / max(s, 0.0001) < 0.2) { back = true; break; }
            s -= h * 0.9;
            if (s < t) break;
        }
        if (back) {
            vec3 q = ro + rd * s;
            c += paint(q, -normal(q, e), m, rw) * (1.0 - c.a);
        }
    }
    return vec4(hit ? c : c * (1.0 - best));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    layer = aurea.layer.xy;
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    time = aurea.time.x;
    alight = p_alight;
    alZ = p_alZ;
    alLight = vec2(p_alLightX, p_alLightY);
    alElev = p_alElev;
    orient = mat3(1.0);
    rotX = degrees(p_rotX);
    rotY = degrees(p_rotY);
    rotZ = degrees(p_rotZ);
    points = p_points;
    radius = p_radius;
    inner = p_inner;
    depth = p_depth;
    smoothing = p_smoothing;
    position = vec2(p_positionX, p_positionY);
    scale = p_scale;
    style = p_style;
    perspective = p_perspective;
    shading = p_shading;
    light = degrees(p_light);
    shine = p_shine;
    lighting = p_lighting;
    ambient = p_ambient;
    lightHeight = p_lightHeight;
    lightColor = p_lightColor;
    glossiness = p_glossiness;
    texMode = p_texMode;
    texRepeatX = p_texRepeatX;
    texRepeatY = p_texRepeatY;
    texMirror = p_texMirror;
    texAngle = degrees(p_texAngle);
    texOffset = vec2(p_texOffsetX, p_texOffsetY);
    texCrop = p_texCrop;
    texAnchor = p_texAnchor;
    starStyle = p_starStyle;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
