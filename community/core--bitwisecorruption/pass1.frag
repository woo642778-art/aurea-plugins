// Bitwise Corruption - ported to AUREA GLSL from SkSL.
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
float time;
float operation;
float blockSize;
float amount;
float bits;
float coordXor;
float quantize;
float chromaShift;
float rate;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }













float hash12(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

vec2 xorCoord6(vec2 v, vec2 m) {
    vec2 res = vec2(0.0);
    float p = 1.0;
    for (int i = 0; i < 6; i++) {
        vec2 bv = floor(mod(floor(v / p + 0.0005), 2.0));
        vec2 bm = floor(mod(floor(m / p + 0.0005), 2.0));
        res += abs(bv - bm) * p;
        p *= 2.0;
    }
    return res;
}

vec3 bitOp3(vec3 a, vec3 m, float op, float shiftAmt) {
    if (op > 2.5) {
        float sh = clamp(floor(shiftAmt + 0.5), 1.0, 7.0);
        float p = exp2(sh);
        float q = exp2(8.0 - sh);
        return mod(floor(a * p + 0.001) + floor(a / q + 0.001), 256.0);
    }
    vec3 res = vec3(0.0);
    float p = 1.0;
    for (int i = 0; i < 8; i++) {
        vec3 ba = floor(mod(floor(a / p + 0.0005), 2.0));
        vec3 bm = floor(mod(floor(m / p + 0.0005), 2.0));
        vec3 br = op < 0.5 ? abs(ba - bm) : (op < 1.5 ? ba * bm : min(ba + bm, 1.0));
        res += br * p;
        p *= 2.0;
    }
    return res;
}

vec4 sk_main(vec2 coord) {
    if (amount <= 0.0005) return sk_image(coord);
    vec2 sz = max(size, vec2(1.0));
    float tStep = rate > 0.01 ? floor(time * rate) : 0.0;
    float bSz = clamp(floor(blockSize + 0.5), 4.0, 64.0);
    vec2 blk = floor(coord / bSz);
    vec2 inBlk = coord - blk * bSz;
    float hBlk = hash12(blk + vec2(tStep * 13.7 + 1.0, seed * 3.17 + 5.0));
    if (hBlk >= amount) return sk_image(coord);
    float hMode = hash12(blk * 1.9 + vec2(tStep * 7.3 + 11.0, seed + 17.0));
    vec2 q = coord;
    if (hMode < 0.20) {
        q = (blk + 0.5) * bSz;
    } else if (hMode < 0.44) {
        float nx = floor(hash12(blk + vec2(tStep * 3.1 + 2.0, seed + 29.0)) * 5.0) - 2.0;
        float ny = floor(hash12(blk + vec2(tStep * 5.3 + 9.0, seed + 47.0)) * 3.0) - 1.0;
        q = (blk + vec2(nx, ny)) * bSz + inBlk;
    } else {
        float nXor = clamp(floor(coordXor + 0.5), 0.0, 6.0);
        if (nXor >= 1.0) {
            float tile = exp2(nXor);
            vec2 ip = floor(coord);
            vec2 base = floor(ip / tile) * tile;
            vec2 rem = ip - base;
            vec2 xm = floor(vec2(hash12(blk + vec2(tStep + 3.0, seed + 61.0)), hash12(blk + vec2(tStep + 8.0, seed + 79.0))) * tile);
            xm.x = max(xm.x, 1.0);
            q = base + xorCoord6(rem, xm) + 0.5;
        }
        if (hMode > 0.65) {
            float rowShift = floor(hash12(vec2(blk.x * 7.1 + blk.y * 19.3, floor(inBlk.y * 0.5) + tStep * 5.3 + seed)) * bSz);
            vec2 qBlk = floor(q / bSz);
            vec2 qIn = q - qBlk * bSz;
            q = qBlk * bSz + vec2(mod(qIn.x + rowShift, bSz), qIn.y);
        }
    }
    if (all(greaterThanEqual(coord, vec2(0.0))) && all(lessThan(coord, sz))) {
        q = clamp(q, vec2(0.5), max(sz - 0.5, vec2(0.5)));
    }
    vec4 src = sk_image(q);
    float alpha = float(src.a);
    if (alpha < 0.002) return vec4(0.0);
    vec3 rgb = clamp(vec3(src.rgb) / alpha, 0.0, 1.0);
    float nb = clamp(floor(bits + 0.5), 0.0, 8.0);
    if (nb >= 1.0) {
        float loBit = min(clamp(4.0 - floor(nb * 0.5), 0.0, 4.0), 8.0 - nb);
        float span = exp2(nb) - 1.0;
        float scaleBit = exp2(loBit);
        vec3 rHash = vec3(
            hash12(blk + vec2(tStep * 4.1 + 1.0, seed + 13.0)),
            hash12(blk + vec2(tStep * 4.1 + 29.0, seed + 37.0)),
            hash12(blk + vec2(tStep * 4.1 + 53.0, seed + 71.0))
        );
        vec3 rawMask = min(floor(rHash * span + 0.5) * scaleBit, vec3(255.0));
        vec3 mask = (operation > 0.5 && operation < 1.5) ? (255.0 - rawMask) : rawMask;
        vec3 bytes = floor(rgb * 255.0 + 0.5);
        vec3 corBytes = bitOp3(bytes, mask, operation, max(floor(nb * 0.6 + 0.5), 1.0));
        rgb = clamp(corBytes / 255.0, 0.0, 1.0);
    }
    float qLevels = clamp(floor(quantize + 0.5), 2.0, 64.0);
    if (qLevels < 63.5) {
        rgb = floor(rgb * (qLevels - 1.0) + 0.5) / (qLevels - 1.0);
    }
    if (chromaShift > 0.005) {
        float chRand = hash12(blk + vec2(tStep * 9.7 + 15.0, seed + 93.0));
        vec2 cCoord = q + vec2((chRand - 0.5) * chromaShift * bSz * 4.0, 0.0);
        if (all(greaterThanEqual(coord, vec2(0.0))) && all(lessThan(coord, sz))) {
            cCoord = clamp(cCoord, vec2(0.5), max(sz - 0.5, vec2(0.5)));
        }
        vec4 cTap = sk_image(cCoord);
        vec3 cRgb = cTap.a > 0.001 ? clamp(vec3(cTap.rgb / cTap.a), 0.0, 1.0) : rgb;
        float y = dot(rgb, vec3(0.299, 0.587, 0.114));
        float cw = sk_smoothstep(0.005, 0.35, chromaShift);
        vec3 cMix = mix(rgb, cRgb, cw);
        float cb = -0.168736 * cMix.r - 0.331264 * cMix.g + 0.5 * cMix.b;
        float cr = 0.5 * cMix.r - 0.418688 * cMix.g - 0.081312 * cMix.b;
        if (chRand < chromaShift * 0.85) {
            float swapTmp = cb;
            cb = mix(cb, -cr, chromaShift);
            cr = mix(cr, swapTmp, chromaShift);
        }
        rgb = clamp(vec3(y + 1.402 * cr, y - 0.344136 * cb - 0.714136 * cr, y + 1.772 * cb), 0.0, 1.0);
    }
    return vec4(vec3(rgb * alpha), float(alpha));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    operation = p_operation;
    blockSize = p_blockSize;
    amount = p_amount;
    bits = p_bits;
    coordXor = p_coordXor;
    quantize = p_quantize;
    chromaShift = p_chromaShift;
    rate = p_rate;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
