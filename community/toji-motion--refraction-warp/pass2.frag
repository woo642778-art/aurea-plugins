// Refraction Warp - ported to AUREA GLSL from SkSL.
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
float autop_on;
float PROGRESS;
float SPEEED;
float scale;
vec2 position;
float intensity;
float frequency;
float emboss;
float steps;
float angle;
float delta;
float gain;
float reflectionCutOff;
float reflectionIntensity;
float speed;
float speed_x;
float speed_y;
float alpha;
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
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    autop_on = p_autop_on;
    PROGRESS = p_PROGRESS;
    SPEEED = p_SPEEED;
    scale = p_scale;
    position = p_position;
    intensity = p_intensity;
    frequency = p_frequency;
    emboss = p_emboss;
    steps = p_steps;
    angle = p_angle;
    delta = p_delta;
    gain = p_gain;
    reflectionCutOff = p_reflectionCutOff;
    reflectionIntensity = p_reflectionIntensity;
    speed = p_speed;
    speed_x = p_speed_x;
    speed_y = p_speed_y;
    alpha = p_alpha;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
