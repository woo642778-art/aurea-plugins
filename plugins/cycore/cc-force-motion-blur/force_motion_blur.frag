// CC Force Motion Blur (original reimplementation).
// The previous output is a running average of past frames; the weight is the
// fraction of the frame interval the shutter stays open, so a 180 deg shutter
// smears about half a frame of motion. More samples give a smoother tail.
vec4 aurea_main(vec2 uv) {
    vec4 cur = texture(aurea_source, uv);
    if (aurea.time.y < 0.5) return cur;
    vec4 prev = texture(aurea_history, uv);
    float shutter = overrideShutter > 0.5 ? shutterAngle : 180.0;
    float open = clamp(shutter / 360.0, 0.0, 1.0);
    float n = max(samples, 2.0);
    float w = open * (1.0 - 1.0 / n);
    return mix(cur, prev, w * 0.85);
}
