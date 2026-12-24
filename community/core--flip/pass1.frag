// Flip Layer - ported to AUREA GLSL from SkSL.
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
float rotX;
float rotY;
float rotZ;
float axis;
float back;
vec4 backColor;
vec2 position;
float scale;
float style;
float alZ;
float sourceInset;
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
vec2 pivot;
float pivotDepth;
float depthTravel;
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

mat3 spin(float d) {
    float a = radians(d);
    return mat3(cos(a), -sin(a), 0.0, sin(a), cos(a), 0.0, 0.0, 0.0, 1.0);
}

vec4 sk_main(vec2 xy) {
    vec2 coord = (toLayer * vec3(xy, 1.0)).xy * unitPx();
    float side = min(frame().x, frame().y);
    float unit = max(side * 0.5 * scale, 0.5);
    vec2 h = frame() / side;
    float dist = max(2.0 + 40.0 * sk_pow(1.0 - clamp(perspective, 0.0, 1.0), 3.0), length(h) + 0.5);
    vec3 rw = normalize(vec3((coord - frame() * 0.5 - position) / unit, dist));
    mat3 m = orient * spin(axis) * turn() * spin(-axis);
    vec3 pv = vec3(pivot / unit, pivotDepth);
    if (style > 0.5) {
        vec3 bh = vec3(h * (1.0 - sourceInset), 0.01);
        vec3 rl = (vec3(0.0, 0.0, -dist - alZ) - pv) * m + pv;
        vec3 rdl = rw * m;
        vec3 inv = 1.0 / max(abs(rdl), vec3(0.000001)) * sign(rdl + 0.0000001);
        vec3 lo = min((-bh - rl) * inv, (bh - rl) * inv);
        vec3 hi = max((-bh - rl) * inv, (bh - rl) * inv);
        float tn = max(max(lo.x, lo.y), lo.z);
        if (tn > min(min(hi.x, hi.y), hi.z) || tn <= 0.0) return vec4(0.0);
        vec3 q = rl + rdl * tn;
        bool face = lo.z >= max(lo.x, lo.y);
        bool horizontalEdge = lo.y > lo.x;
        vec2 uv = face ? q.xy / h : horizontalEdge ? -q.zx / vec2(bh.z, h.x) : vec2(-q.y / h.y, q.z / bh.z);
        vec4 c = tex(uv * 0.5 + 0.5, h);
        if (face && rdl.z < 0.0 && back > 1.5) c = vec4(backColor.rgb * backColor.a, backColor.a);
        else if (face && rdl.z < 0.0 && back > 0.5) c = tex(vec2(0.5 - q.x / h.x * 0.5, 0.5 + q.y / h.y * 0.5), h);
        vec3 normal = face ? vec3(0.0, 0.0, -sign(rdl.z)) : horizontalEdge ? vec3(0.0, sign(q.y), 0.0) : vec3(sign(q.x), 0.0, 0.0);
        return vec4(shade(c, normalize(m * normal), -rw));
    }
    float travel = depthTravel * (1.0 - m[2].z);
    vec3 ro = (vec3(0.0, 0.0, -dist - travel) - pv) * m;
    vec3 rd = rw * m;
    if (abs(rd.z) < 0.000001) return vec4(0.0);
    float t = (-pv.z - ro.z) / rd.z;
    if (t <= 0.0) return vec4(0.0);
    vec2 p = (ro + rd * t).xy + pv.xy;
    float px = unit * dist / (t * rw.z);
    float edge = clamp(min(h.x - abs(p.x), h.y - abs(p.y)) * px + 0.5, 0.0, 1.0);
    if (edge <= 0.0) return vec4(0.0);
    bool seen = rd.z > 0.0;
    vec2 uv = p / h * 0.5 + 0.5;
    vec4 c = tex(uv, h);
    if (!seen && back > 1.5) c = vec4(backColor.rgb * backColor.a, backColor.a);
    else if (!seen && back > 0.5) c = tex(vec2(1.0 - uv.x, uv.y), h);
    return vec4(shade(c, normalize(m * vec3(0.0, 0.0, seen ? -1.0 : 1.0)), -rw) * edge);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    layer = aurea.layer.xy;
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    time = aurea.time.x;
    orient = mat3(1.0);
    rotX = degrees(p_rotX);
    rotY = degrees(p_rotY);
    rotZ = degrees(p_rotZ);
    axis = degrees(p_axis);
    back = p_back;
    backColor = p_backColor;
    position = vec2(p_positionX, p_positionY);
    scale = p_scale;
    style = p_style;
    alZ = p_alZ;
    sourceInset = 0.0;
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
    pivot = vec2(p_pivotX, p_pivotY);
    pivotDepth = p_pivotDepth;
    depthTravel = p_depthTravel;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
