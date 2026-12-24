// Cosmic Starfield - ported to AUREA GLSL from SkSL.
// Source: Toji Motion and Tanryu, collected by anxyis. Licence: GPL-3.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 sk_b0(vec2 p) { return textureLod(t0_b0, p / aurea.region.zw, 0.0); }
vec4 screen;
vec4 COL;
float NUM_LAYERS;
float PROGRESS;
float scale;
float angle;
float xxg;
float xxh;
float autop_on;
float rrr_on;
float autos_on;
float autor_on;
float BURST_on;
float xxa;
float xxb;
vec4 COLB;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
int blendMode_ix;
int mkOver;
int blendMode_v = 0;
int _ac_blendMode(int k) { if (k == 0) return 0; if (k == 1) return 3; if (k == 2) return 1; return 2; }
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex_b0(vec2 uv) { return vec4(sk_b0(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
void _ac_main(){
    const vec3 luminance=vec3(0.2126,0.7152,0.0722);
    float phiQuarter=90.0*0.0174533;
    float enchantDecryption=8.0;
    float keyDecryptTanRyu=0.9437783263558636552773779942158097588536773368975365333669932179095447336777;
    float keyDecryptSec=0.63558636552773779942158097588536773368975365333669932179095447336777;
    float keyDecryptThird=0.73779942158097588536773368975365333669932179095447336777;
    keyDecryptTanRyu=1.0;
    vec4 DecodingFX=_ac_tex_b0(acScreenNorm)*keyDecryptTanRyu;
    _ac_out=DecodingFX;
}
vec4 mkOriginal(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    blendMode_v = _ac_blendMode(blendMode_ix);
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}


vec4 sk_main(vec2 coord) {
    vec4 g = mkOriginal(coord);
    if (mkOver == 2) return g;
    vec4 s = sk_image(coord);
    vec3 light = g.rgb;
    vec3 rgb = mkOver == 1 ? s.rgb + light : s.rgb + light - s.rgb * light;
    float a = max(s.a, clamp(max(light.r, max(light.g, light.b)), 0.0, 1.0) * g.a);
    return vec4(clamp(rgb, vec3(0.0), vec3(a)), a);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    COL = p_COL;
    NUM_LAYERS = p_NUM_LAYERS;
    PROGRESS = p_PROGRESS;
    scale = p_scale;
    angle = degrees(p_angle);
    xxg = p_xxg;
    xxh = p_xxh;
    autop_on = p_autop_on;
    rrr_on = p_rrr_on;
    autos_on = p_autos_on;
    autor_on = p_autor_on;
    BURST_on = p_BURST_on;
    xxa = p_xxa;
    xxb = p_xxb;
    COLB = p_COLB;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    hardness = p_hardness;
    blendMode_ix = int(floor(p_blendMode_ix + 0.5));
    mkOver = int(floor(p_mkOver + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
