// Channel Math - ported to AUREA GLSL from SkSL.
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
float operation;
float inputScale;
float inputOffset;
float inputSat;
float secondOffset;
float outputScale;
float outputOffset;
float outputSat;
float mixAmt;
float swap;
vec3 saturateColor(vec3 rgb, float s) { return mix(vec3(dot(rgb,vec3(.2126,.7152,.0722))),rgb,s); }
vec4 sk_main(vec2 p) {
    vec4 src = sk_image(p);
    if (src.a <= .0001) return src;
    vec3 original = src.rgb / src.a;
    vec3 a = saturateColor(original,inputSat)*inputScale+inputOffset, b = vec3(secondOffset);
    if (swap > .5) { vec3 old=a; a=b; b=old; }
    vec3 value = a+b;
    if (operation >= .5 && operation < 1.5) value = a-b;
    else if (operation >= 1.5 && operation < 2.5) value = a*b;
    else if (operation >= 2.5 && operation < 3.5) value = 1.0 - (1.0-a)*(1.0-b);
    else if (operation >= 3.5 && operation < 4.5) value = abs(a-b);
    else if (operation >= 4.5 && operation < 5.5) value = min(a,b);
    else if (operation >= 5.5) value = max(a,b);
    value = saturateColor(value,outputSat)*outputScale+outputOffset;
    return vec4(clamp(mix(original,value,mixAmt),0.0,1.0)*src.a,src.a);
}

vec4 aurea_main(vec2 uv) {
    operation = p_operation;
    inputScale = p_inputScale;
    inputOffset = p_inputOffset;
    inputSat = p_inputSat;
    secondOffset = p_secondOffset;
    outputScale = p_outputScale;
    outputOffset = p_outputOffset;
    outputSat = p_outputSat;
    mixAmt = p_mixAmt;
    swap = p_swap;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
