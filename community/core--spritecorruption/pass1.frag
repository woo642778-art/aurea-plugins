// Sprite Corruption - ported to AUREA GLSL from SkSL.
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
float slices;
float offsetMin;
float offsetMax;
float density;
float channelSplit;
float blockSize;
float blocks;
float staticAmount;
float rate;
float burst;
float pixelSnap;
float seed;
float hash12(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

float snapVal(float v) {
    return pixelSnap > 0.5 ? floor(v + 0.5) : v;
}

vec4 sk_main(vec2 coord) {
    float stepIdx = floor(time * max(rate, 0.5));
    float win = floor(stepIdx / 4.0);
    float hWin = hash12(vec2(win + 1.0, seed * 3.17 + 11.3));
    float hFrm = hash12(vec2(stepIdx + 1.0, seed * 7.41 + 23.7));
    float bClamped = clamp(burst, 0.0, 1.0);
    float active_k = (bClamped <= 0.001 || (hWin < mix(1.0, 0.36, bClamped * bClamped) && hFrm < mix(1.0, 0.78, bClamped))) ? 1.0 : 0.0;
    if (active_k < 0.5) return sk_image(coord);
    float effStep = hFrm < 0.22 ? max(stepIdx - 1.0, 0.0) : stepIdx;
    vec2 sz = max(size, vec2(1.0));
    float nSlices = clamp(floor(slices + 0.5), 3.0, 40.0);
    float bandH = max(sz.y / nSlices, 1.0);
    float rawB = floor(coord.y / bandH);
    float cutNext = (rawB + 1.0 + (hash12(vec2(rawB + 1.0, effStep * 1.37 + seed)) - 0.5) * 0.72) * bandH;
    float cutPrev = (rawB + (hash12(vec2(rawB, effStep * 1.37 + seed)) - 0.5) * 0.72) * bandH;
    float sId = coord.y >= cutNext ? rawB + 1.0 : (coord.y < cutPrev ? rawB - 1.0 : rawB);
    float hSlice = hash12(vec2(sId * 5.71 + 3.1, effStep * 2.13 + seed));
    vec2 q = coord;
    float torn = 0.0;
    if (hSlice < density) {
        float dx = mix(offsetMin, offsetMax, hash12(vec2(sId * 13.3 + 4.1, effStep * 3.17 + seed)));
        q.x += snapVal(dx);
        torn = 1.0;
    }
    float wfGate = hash12(vec2(effStep * 2.9 + 5.0, seed + 19.1));
    if (density > 0.1 && wfGate < 0.45 + 0.45 * density) {
        float wfY = hash12(vec2(effStep * 4.7 + 2.0, seed + 51.3)) * sz.y;
        float wfH = (0.04 + 0.09 * hash12(vec2(effStep * 6.1 + 7.0, seed + 83.7))) * sz.y;
        if (abs(coord.y - wfY) < wfH) {
            if (hash12(vec2(effStep * 8.3 + 1.0, seed + 97.1)) < 0.5) {
                q.x = sz.x - q.x;
            } else {
                float dy = (hash12(vec2(effStep * 9.7 + 4.0, seed + 12.3)) - 0.5) * 0.45 * sz.y;
                q.y = mod(q.y + snapVal(dy), sz.y);
            }
            torn = 1.0;
        }
    }
    float bSz = clamp(floor(blockSize + 0.5), 4.0, 48.0);
    vec2 blk = floor(coord / bSz);
    float hBlk = hash12(blk + vec2(effStep * 11.3 + 2.0, seed * 5.7 + 3.0));
    float blkHit = 0.0;
    float invertBlk = 0.0;
    float corruptBlk = 0.0;
    if (hBlk < blocks * 0.48) {
        blkHit = 1.0;
        float hSub = hash12(blk * 1.7 + vec2(effStep * 17.1 + 3.0, seed + 8.0));
        if (hSub < 0.56) {
            float sx = (floor(hash12(blk + vec2(effStep + 1.0, seed + 7.1)) * 5.0) - 2.0) * bSz;
            float sy = (floor(hash12(blk + vec2(effStep + 4.0, seed + 19.3)) * 3.0) - 1.0) * bSz;
            q += vec2(sx, sy);
        } else if (hSub < 0.84) {
            invertBlk = 1.0;
        } else {
            corruptBlk = 1.0;
        }
    }
    float splitPx = snapVal(torn > 0.5 ? channelSplit : (blkHit > 0.5 ? channelSplit * 0.65 : 0.0));
    vec2 rCoord = q + vec2(splitPx, 0.0);
    vec2 gCoord = q;
    vec2 bCoord = q - vec2(splitPx, 0.0);
    if (all(greaterThanEqual(coord, vec2(0.0))) && all(lessThan(coord, sz))) {
        vec2 hi = max(sz - 0.5, vec2(0.5));
        rCoord = clamp(rCoord, vec2(0.5), hi);
        gCoord = clamp(gCoord, vec2(0.5), hi);
        bCoord = clamp(bCoord, vec2(0.5), hi);
    }
    vec4 rCol = sk_image(rCoord);
    vec4 gCol = sk_image(gCoord);
    vec4 bCol = sk_image(bCoord);
    float alpha = float(max(max(rCol.a, gCol.a), bCol.a));
    if (alpha < 0.002) return vec4(0.0);
    float r = rCol.a > 0.001 ? float(rCol.r / rCol.a) : 0.0;
    float g = gCol.a > 0.001 ? float(gCol.g / gCol.a) : 0.0;
    float b = bCol.a > 0.001 ? float(bCol.b / bCol.a) : 0.0;
    vec3 rgb = vec3(r, g, b);
    if (invertBlk > 0.5) {
        float lum = max(max(rgb.r, rgb.g), rgb.b);
        if (lum > 0.03 || hash12(blk * 4.7 + vec2(effStep, seed + 61.0)) < 0.25) rgb = 1.0 - rgb;
    } else if (corruptBlk > 0.5) {
        float cPick = hash12(blk * 3.1 + vec2(effStep, seed + 41.0));
        rgb = cPick < 0.33 ? vec3(rgb.g, 0.0, rgb.r) : (cPick < 0.66 ? vec3(1.0, 0.08, 0.85) * (0.25 + 0.75 * rgb.r) : vec3(0.05, 0.95, 0.95) * (0.25 + 0.75 * rgb.b));
    }
    if (staticAmount > 0.001) {
        vec2 gp = pixelSnap > 0.5 ? floor(coord) : floor(coord * 0.5);
        float sn = hash12(gp + vec2(effStep * 31.7 + 1.0, seed * 13.1 + 7.0));
        float rowSnow = hash12(vec2(floor(coord.y * 0.5), effStep * 19.3 + seed));
        float mask = (torn > 0.5 || blkHit > 0.5) ? 0.65 : (rowSnow < staticAmount * 0.25 ? 0.55 : 0.14);
        float mixAmt = clamp(staticAmount * mask, 0.0, 0.92);
        vec3 grain = vec3(sn, hash12(gp + vec2(effStep * 31.7 + 17.0, seed * 13.1)), hash12(gp + vec2(effStep * 31.7 + 43.0, seed * 13.1)));
        rgb = mix(rgb, mix(vec3(sn), grain, 0.35), mixAmt);
    }
    rgb = clamp(rgb, 0.0, 1.0);
    return vec4(vec3(rgb * alpha), float(alpha));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    slices = p_slices;
    offsetMin = p_offsetMin;
    offsetMax = p_offsetMax;
    density = p_density;
    channelSplit = p_channelSplit;
    blockSize = p_blockSize;
    blocks = p_blocks;
    staticAmount = p_staticAmount;
    rate = p_rate;
    burst = p_burst;
    pixelSnap = p_pixelSnap;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
