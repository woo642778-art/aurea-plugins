// Simple Grid - ported to AUREA GLSL from SkSL.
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
vec2 position;
float xxa;
float scalex;
float scale;
float xxb;
float xxc;
float xxd;
float hardness;
float angle;
float anglee;
vec2 stretch;
float alpha;
float start;
float end;
float feather;
vec4 color1;
vec4 color2;
float autop_on;
float autor_on;
float SPEED;
int blendMode;
int mkOver;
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
    position = p_position;
    xxa = p_xxa;
    scalex = p_scalex;
    scale = p_scale;
    xxb = p_xxb;
    xxc = p_xxc;
    xxd = p_xxd;
    hardness = p_hardness;
    angle = degrees(p_angle);
    anglee = degrees(p_anglee);
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    start = p_start;
    end = p_end;
    feather = p_feather;
    color1 = p_color1;
    color2 = p_color2;
    autop_on = p_autop_on;
    autor_on = p_autor_on;
    SPEED = p_SPEED;
    blendMode = int(floor(p_blendMode + 0.5));
    mkOver = int(floor(p_mkOver + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
