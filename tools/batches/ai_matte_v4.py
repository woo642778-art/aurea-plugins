#!/usr/bin/env python3
"""AI-matte / relight quality rebuild (v3.2.0) for 8 model-like effects.

Classical-CV replacement cores, own maths, no AI model anywhere:
  saliency (centre + contrast + colour uniqueness + skin/face-tone prior),
  GrabCut-style iteration across passes (multi-component FG/BG colour
  models in CIE Lab from prompt/border/saliency seeds, one EM re-fit pass
  at quarter res, then bilateral Potts mean-field propagation passes),
  guided-filter matte refinement + local-background decontamination,
  relight from pseudo-depth normals + Retinex albedo separation,
  colour match by Lab moment/covariance matching + per-channel CDF,
  detection HUD fitted to saliency-blob moments (blobCentre + covariance).

Param ids, defaults, presets and the v3 finishing wrapper are preserved:
only pass shaders, the pass list, version (minor bump) and the honest
description change.  Run:  python3 tools/batches/ai_matte_v4.py
Then validate / pack-check / install as usual.  Note: regenerating from
baskl.py / blace_filmconvert.py would revert these cores; re-run this
script afterwards.
"""
import json
import os
import re

ROOT = os.path.expanduser("~/workspace/aurea-plugins")

# ---------------------------------------------------------------- CV lib
CV_LIB = r"""
// ---- Classical CV core (own maths; no AI model runs) ----
// CIE Lab (D65) scaled: L 0..1, a/b roughly +-0.5.
float cv_f(float t) {
    return t > 0.008856 ? pow(t, 0.3333333) : 7.787 * t + 0.137931;
}
float cv_finv(float t) {
    float t3 = t * t * t;
    return t3 > 0.008856 ? t3 : (t - 0.137931) / 7.787;
}
vec3 cv_lab(vec3 lin) {
    vec3 xyz = mat3(0.4124, 0.2126, 0.0193,
                    0.3576, 0.7152, 0.1192,
                    0.1805, 0.0722, 0.9505) * max(lin, vec3(0.0));
    vec3 f = vec3(cv_f(xyz.x / 0.95047), cv_f(xyz.y),
                  cv_f(xyz.z / 1.08883));
    return vec3((116.0 * f.y - 16.0) * 0.01,
                5.0 * (f.x - f.y), 2.0 * (f.y - f.z));
}
vec3 cv_lab2rgb(vec3 lab) {
    float fy = (lab.x * 100.0 + 16.0) / 116.0;
    float fx = fy + lab.y * 0.2;
    float fz = fy - lab.z * 0.5;
    vec3 xyz = vec3(cv_finv(fx) * 0.95047, cv_finv(fy),
                    cv_finv(fz) * 1.08883);
    return mat3(3.2406, -0.9689, 0.0557,
                -1.5372, 1.8758, -0.2040,
                -0.4986, 0.0415, 1.0570) * xyz;
}
float cv_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
float cv_sigmoid(float x) { return 1.0 / (1.0 + exp(-clamp(x, -18.0, 18.0))); }
float cv_logit(float m) {
    float c = clamp(m, 0.001, 0.999);
    return log(c / (1.0 - c));
}
vec3 cv_src_lab(vec2 uv) {
    return cv_lab(fx_straight(fx_src(uv)).rgb);
}
// Skin / face-tone prior: YCbCr skin-locus Gaussian (own fit).
float cv_skin(vec3 lin) {
    vec3 s = fx_srgb(clamp(lin, vec3(0.0), vec3(1.0)));
    float y = dot(s, vec3(0.299, 0.587, 0.114));
    vec2 cbcr = vec2((s.b - y) * 0.564, (s.r - y) * 0.713);
    vec2 dd = cbcr - vec2(-0.075, 0.095);
    vec2 ax = vec2(-0.6, 0.8);
    vec2 qq = vec2(dot(dd, ax), dot(dd, vec2(-ax.y, ax.x)))
            / vec2(0.085, 0.036);
    return clamp(exp(-dot(qq, qq) * 1.2)
                 * smoothstep(0.03, 0.16, y)
                 * (1.0 - smoothstep(0.92, 1.02, y)), 0.0, 1.0);
}
// Robust seed colour: centre-weighted Lab average over a small cross.
vec3 cv_seed_lab(vec2 uv, float rPx) {
    vec3 sum = cv_src_lab(uv) * 2.0;
    sum += cv_src_lab(uv + fx_uv(vec2(rPx, 0.0)));
    sum += cv_src_lab(uv - fx_uv(vec2(rPx, 0.0)));
    sum += cv_src_lab(uv + fx_uv(vec2(0.0, rPx)));
    sum += cv_src_lab(uv - fx_uv(vec2(0.0, rPx)));
    return sum / 6.0;
}
// Multi-component Gaussian colour model.  comps[i].xyz = Lab mean,
// comps[i].w = isotropic variance (weighted-Lab space); wts = priors.
float cv_gmm(vec3 lab, mat4 comps, vec4 wts, vec3 axisW) {
    float mx = -1e9;
    float terms[4];
    for (int i = 0; i < 4; ++i) {
        vec3 d = (lab - comps[i].xyz) * axisW;
        float variance = max(comps[i].w, 0.0008);
        float t = log(max(wts[i], 1e-5))
                - 0.5 * (dot(d, d) / variance + 3.0 * log(variance));
        terms[i] = t;
        mx = max(mx, t);
    }
    float s = 0.0;
    for (int i = 0; i < 4; ++i) s += exp(terms[i] - mx);
    return mx + log(max(s, 1e-9));
}
// Border background model: 4 side components, trimmed so a subject
// touching one edge does not poison that side's mean.
void cv_border_model(out mat4 comps, out vec4 wts, float inset) {
    for (int side = 0; side < 4; ++side) {
        vec3 mean = vec3(0.0);
        vec3 samples[4];
        for (int i = 0; i < 4; ++i) {
            float t = 0.14 + float(i) * 0.24;
            vec2 p;
            if (side == 0) p = vec2(t, inset);
            else if (side == 1) p = vec2(t, 1.0 - inset);
            else if (side == 2) p = vec2(inset, t);
            else p = vec2(1.0 - inset, t);
            samples[i] = cv_src_lab(p);
            mean += samples[i];
        }
        mean *= 0.25;
        vec3 sum = vec3(0.0); float wsum = 0.0; float variance = 0.0;
        for (int i = 0; i < 4; ++i) {
            vec3 d = (samples[i] - mean) * vec3(1.0, 1.6, 1.6);
            float w = exp(-dot(d, d) * 22.0) + 0.05;
            sum += samples[i] * w; wsum += w;
            variance += dot(d, d) * w;
        }
        comps[side] = vec4(sum / max(wsum, 1e-5),
                           clamp(variance / max(wsum, 1e-5) * 0.7 + 0.004,
                                 0.004, 0.09));
        wts[side] = 0.25;
    }
}
// Saliency: centre prior + multi-scale centre-surround contrast +
// colour uniqueness vs the frame mean + skin prior.  Returns 0..1 and
// (via out) the surround Lab for reuse.
float cv_saliency(vec2 uv, vec3 lab, vec3 lin, out vec3 surround) {
    vec3 nearS = vec3(0.0); vec3 farS = vec3(0.0);
    for (int i = 0; i < 8; ++i) {
        float a = float(i) * 0.78539816;
        vec2 dir = vec2(cos(a), sin(a));
        nearS += cv_src_lab(uv + fx_uv(dir * 20.0));
        farS += cv_src_lab(uv + fx_uv(dir * 64.0));
    }
    nearS *= 0.125; farS *= 0.125;
    surround = farS;
    vec3 axisW = vec3(1.0, 1.6, 1.6);
    float csContrast = length((lab - nearS) * axisW) * 1.5
                   + length((nearS - farS) * axisW) * 1.1;
    // Colour uniqueness: distance from the frame-average colour,
    // sampled on a coarse grid (rarer colour = more salient).
    vec3 gMean = vec3(0.0);
    for (int gy = 0; gy < 4; ++gy) {
        for (int gx = 0; gx < 4; ++gx) {
            vec2 g = (vec2(float(gx), float(gy)) + 0.5) * 0.25;
            gMean += cv_src_lab(g);
        }
    }
    gMean *= 0.0625;
    float uniq = length((lab - gMean) * axisW);
    vec2 rp = (uv - vec2(0.5, 0.52)) * vec2(cv_aspect(), 1.0);
    float centre = exp(-dot(rp, rp) * 2.4);
    float skin = cv_skin(lin);
    float sal = csContrast * 0.85 + uniq * 0.55 + skin * 0.38;
    sal = sal * (0.45 + 0.85 * centre) + centre * 0.16 + skin * 0.10;
    return clamp(sal, 0.0, 1.0);
}
// GrabCut EM re-fit: one soft-assignment step over a grid, FG/BG
// component means/variances/priors re-estimated from the current
// matte, then this pixel's log-likelihood ratio is returned.
// fg0/bg0 are the seed models (kept as pseudo-counts against drift).
float cv_refit_logit(vec2 uv, sampler2D field, mat4 fg0, vec4 fgW0,
                     mat4 bg0, vec4 bgW0, vec3 axisW, int gridN) {
    vec3 fgMean[4]; vec3 bgMean[4];
    float fgVar[4]; float bgVar[4];
    float fgW[4]; float bgW[4];
    for (int i = 0; i < 4; ++i) {
        fgMean[i] = fg0[i].xyz * 3.0; fgVar[i] = fg0[i].w * 3.0;
        fgW[i] = 3.0 * fgW0[i] * 4.0;
        bgMean[i] = bg0[i].xyz * 3.0; bgVar[i] = bg0[i].w * 3.0;
        bgW[i] = 3.0 * bgW0[i] * 4.0;
    }
    for (int gy = 0; gy < 9; ++gy) {
        if (gy >= gridN) break;
        for (int gx = 0; gx < 9; ++gx) {
            if (gx >= gridN) break;
            vec2 g = (vec2(float(gx), float(gy)) + 0.5) / float(gridN);
            float m = textureLod(field, g, 0.0).r;
            vec3 lab = cv_src_lab(g);
            float respF[4]; float respB[4];
            float sumF = 0.0; float sumB = 0.0;
            for (int i = 0; i < 4; ++i) {
                vec3 dF = (lab - fg0[i].xyz) * axisW;
                respF[i] = fgW0[i]
                    * exp(-dot(dF, dF) / (2.0 * max(fg0[i].w, 0.001)));
                sumF += respF[i];
                vec3 dB = (lab - bg0[i].xyz) * axisW;
                respB[i] = bgW0[i]
                    * exp(-dot(dB, dB) / (2.0 * max(bg0[i].w, 0.001)));
                sumB += respB[i];
            }
            for (int i = 0; i < 4; ++i) {
                float wf = m * respF[i] / max(sumF, 1e-9);
                float wb = (1.0 - m) * respB[i] / max(sumB, 1e-9);
                vec3 dF = (lab - fg0[i].xyz) * axisW;
                vec3 dB = (lab - bg0[i].xyz) * axisW;
                fgMean[i] += lab * wf; fgVar[i] += dot(dF, dF) * wf;
                fgW[i] += wf;
                bgMean[i] += lab * wb; bgVar[i] += dot(dB, dB) * wb;
                bgW[i] += wb;
            }
        }
    }
    mat4 fg; mat4 bg; vec4 fw; vec4 bw;
    float totF = 0.0; float totB = 0.0;
    for (int i = 0; i < 4; ++i) { totF += fgW[i]; totB += bgW[i]; }
    for (int i = 0; i < 4; ++i) {
        fg[i] = vec4(fgMean[i] / max(fgW[i], 1e-5),
                     clamp(fgVar[i] / max(fgW[i], 1e-5) * 0.55 + 0.003,
                           0.003, 0.09));
        bg[i] = vec4(bgMean[i] / max(bgW[i], 1e-5),
                     clamp(bgVar[i] / max(bgW[i], 1e-5) * 0.55 + 0.003,
                           0.003, 0.09));
        fw[i] = fgW[i] / max(totF, 1e-5);
        bw[i] = bgW[i] / max(totB, 1e-5);
    }
    vec3 lab = cv_src_lab(uv);
    return cv_gmm(lab, fg, fw, axisW) - cv_gmm(lab, bg, bw, axisW);
}
// Potts mean-field propagation step (graph-cut smoothness term,
// approximated): neighbours vote with bilateral colour weights, so
// labels flood along similar-colour regions and stop at real edges.
// Field layout: R matte, G unary logit encoded logit/9+0.5, B saliency.
vec4 cv_propagate(vec2 uv, sampler2D field, float radiusPx,
                  float lambda, float unaryScale, float patchK) {
    vec4 centre = textureLod(field, uv, 0.0);
    float unary = (centre.g - 0.5) * 9.0;
    vec3 lab0 = cv_src_lab(uv);
    float msg = 0.0; float wsum = 0.0;
    for (int i = 0; i < 12; ++i) {
        float t = (float(i) + 0.5) / 12.0;
        float a = float(i) * 2.39996323;
        vec2 off = vec2(cos(a), sin(a)) * radiusPx * sqrt(t);
        vec2 suv = uv + fx_uv(off);
        float m = textureLod(field, suv, 0.0).r;
        vec3 d = (cv_src_lab(suv) - lab0) * vec3(1.0, 1.6, 1.6);
        float w = exp(-2.0 * t) * exp(-dot(d, d) / 0.018);
        msg += w * (2.0 * m - 1.0); wsum += w;
    }
    msg /= max(wsum, 1e-5);
    float uncertain = 1.0 - abs(2.0 * centre.r - 1.0);
    float lam = lambda * mix(1.0, 0.3 + 1.4 * uncertain, patchK);
    float logit = unary * unaryScale + lam * msg;
    return vec4(cv_sigmoid(logit), centre.g, centre.b, 1.0);
}
// Guided-filter matte refinement at full res + local FG/BG colours
// (for decontamination with the *local* background, not frame corners).
float cv_guided_matte(vec2 uv, sampler2D field, float radiusPx,
                      float eps, int taps, out vec3 fgCol,
                      out vec3 bgCol) {
    vec4 orig = fx_straight(fx_src(uv));
    float guide0 = fx_luma(orig.rgb);
    float matte0 = textureLod(field, uv, 0.0).r;
    float sumM = matte0 * 2.0; float sumG = guide0 * 2.0;
    float sumGG = guide0 * guide0 * 2.0;
    float sumGM = guide0 * matte0 * 2.0; float wsum = 2.0;
    vec3 fgSum = orig.rgb * matte0; float fgW = matte0;
    vec3 bgSum = orig.rgb * (1.0 - matte0); float bgW = 1.0 - matte0;
    for (int i = 0; i < 40; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323;
        vec2 suv = uv + fx_uv(vec2(cos(a), sin(a)) * radiusPx * sqrt(t));
        vec4 s = fx_straight(fx_src(suv));
        float sm = textureLod(field, suv, 0.0).r;
        float dc = length(fx_srgb(s.rgb) - fx_srgb(orig.rgb));
        float w = exp(-2.2 * t) * exp(-dc * dc / 0.014);
        float g = fx_luma(s.rgb);
        sumM += sm * w; sumG += g * w;
        sumGG += g * g * w; sumGM += g * sm * w; wsum += w;
        fgSum += s.rgb * sm * w; fgW += sm * w;
        bgSum += s.rgb * (1.0 - sm) * w; bgW += (1.0 - sm) * w;
    }
    float meanM = sumM / wsum; float meanG = sumG / wsum;
    float varG = max(sumGG / wsum - meanG * meanG, 0.0);
    float covGM = sumGM / wsum - meanG * meanM;
    float slope = covGM / (varG + eps);
    fgCol = fgSum / max(fgW, 1e-5);
    bgCol = bgSum / max(bgW, 1e-5);
    return clamp(meanM + slope * (guide0 - meanG), 0.0, 1.0);
}
// Decontaminate + despill edge pixels against the local background.
vec3 cv_decontaminate(vec3 rgb, float matte, vec3 bgCol,
                      float decontamK, float despillK) {
    vec3 fg = rgb;
    if (decontamK > 0.003 && matte > 0.02) {
        vec3 unmixed = (rgb - bgCol * (1.0 - matte)) / max(matte, 0.08);
        fg = mix(rgb, clamp(unmixed, vec3(0.0), vec3(1.6)),
                 decontamK * smoothstep(0.92, 0.25, matte));
    }
    float edgeK = smoothstep(0.92, 0.3, matte) * despillK;
    if (bgCol.g >= bgCol.b && bgCol.g >= bgCol.r)
        fg.g = min(fg.g, mix(fg.g, (fg.r + fg.b) * 0.5, edgeK));
    else if (bgCol.b >= bgCol.r)
        fg.b = min(fg.b, mix(fg.b, (fg.r + fg.g) * 0.5, edgeK));
    else if (bgCol.r >= bgCol.g)
        fg.r = min(fg.r, mix(fg.r, (fg.g + fg.b) * 0.5, edgeK));
    return fg;
}
"""


# ------------------------------------------------------------ Mask Prompter
MP_COMMON = r"""
float mp_concept(float concept, vec2 uv, vec3 rgb, vec3 lab) {
    int c = int(floor(concept + 0.5));
    if (c == 0) return 0.0;
    if (c == 1) {
        vec2 rp = (uv - vec2(0.5, 0.52)) * vec2(cv_aspect(), 1.0);
        return clamp(1.0 - length(rp) * 1.7, 0.0, 1.0) * 2.0 - 0.7;
    }
    if (c == 2) return cv_skin(rgb) * 2.4 - 0.7;
    if (c == 3)  // sky: blue (negative b), upper frame, bright
        return (smoothstep(0.02, 0.16, -lab.z)
                * smoothstep(0.85, 0.25, uv.y)
                + smoothstep(0.55, 0.9, lab.x) * 0.35) * 2.0 - 0.7;
    if (c == 4)  // vegetation: green (negative a)
        return smoothstep(0.0, 0.14, -lab.y) * 2.2 - 0.7;
    if (c == 5)  // warm object
        return smoothstep(0.0, 0.16, lab.y - lab.z * 0.5) * 2.2 - 0.7;
    if (c == 6) return smoothstep(0.45, 0.85, lab.x) * 2.2 - 0.7;
    return smoothstep(0.45, 0.08, lab.x) * 2.2 - 0.7;
}
float mp_box(vec2 uv, vec2 a, vec2 b, float isActive) {
    if (isActive < 0.5) return 0.0;
    vec2 lo = min(a, b); vec2 hi = max(a, b);
    vec2 centre = (lo + hi) * 0.5;
    vec2 halfSize = (hi - lo) * 0.5 * scaleRectangles * 0.01;
    vec2 d = abs(uv - centre) - halfSize;
    float outside = length(max(d, vec2(0.0)));
    float inside = min(max(d.x, d.y), 0.0);
    return clamp(-(outside + inside) * 6.0, -1.2, 1.2);
}
// FG model: one Gaussian per prompt (points, then boxes, then the
// colour blobCentre of each concept's high-scoring region).  BG model:
// trimmed border sides, pulled toward negative-point colours.
void mp_models(out mat4 fg, out vec4 fgW, out mat4 bg, out vec4 bgW) {
    vec3 seeds[8]; float seedW[8]; int nSeed = 0;
    if (nSeed < 8 && point1Mode > 0.5) { seeds[nSeed] = cv_seed_lab(point1, 6.0); seedW[nSeed] = 1.0; nSeed++; }
    if (nSeed < 8 && point2Mode > 0.5) { seeds[nSeed] = cv_seed_lab(point2, 6.0); seedW[nSeed] = 1.0; nSeed++; }
    if (nSeed < 8 && point3Mode > 0.5) { seeds[nSeed] = cv_seed_lab(point3, 6.0); seedW[nSeed] = 1.0; nSeed++; }
    if (nSeed < 8 && point4Mode > 0.5) { seeds[nSeed] = cv_seed_lab(point4, 6.0); seedW[nSeed] = 1.0; nSeed++; }
    if (nSeed < 8 && point5Mode > 0.5) { seeds[nSeed] = cv_seed_lab(point5, 6.0); seedW[nSeed] = 1.0; nSeed++; }
    if (nSeed < 8 && box1Active > 0.5) { seeds[nSeed] = cv_seed_lab((box1A + box1B) * 0.5, 10.0); seedW[nSeed] = 0.85; nSeed++; }
    if (nSeed < 8 && box2Active > 0.5) { seeds[nSeed] = cv_seed_lab((box2A + box2B) * 0.5, 10.0); seedW[nSeed] = 0.85; nSeed++; }
    if (nSeed < 8 && box3Active > 0.5) { seeds[nSeed] = cv_seed_lab((box3A + box3B) * 0.5, 10.0); seedW[nSeed] = 0.85; nSeed++; }
    if (nSeed < 8 && box4Active > 0.5) { seeds[nSeed] = cv_seed_lab((box4A + box4B) * 0.5, 10.0); seedW[nSeed] = 0.85; nSeed++; }
    if (nSeed < 8 && box5Active > 0.5) { seeds[nSeed] = cv_seed_lab((box5A + box5B) * 0.5, 10.0); seedW[nSeed] = 0.85; nSeed++; }
    // Concept colour centroids (first two active concepts with a slot).
    float concepts[5];
    concepts[0] = textPrompt1; concepts[1] = textPrompt2;
    concepts[2] = textPrompt3; concepts[3] = textPrompt4;
    concepts[4] = textPrompt5;
    int conceptSeeds = 0;
    for (int ci = 0; ci < 5; ++ci) {
        if (concepts[ci] < 0.5 || nSeed >= 7 || conceptSeeds >= 2) continue;
        vec3 sum = vec3(0.0); float wsum = 0.0;
        for (int gy = 0; gy < 5; ++gy) {
            for (int gx = 0; gx < 5; ++gx) {
                vec2 g = (vec2(float(gx), float(gy)) + 0.5) * 0.2;
                vec4 s = fx_straight(fx_src(g));
                float w = max(mp_concept(concepts[ci], g, s.rgb,
                                         cv_lab(s.rgb)), 0.0);
                w *= w;
                sum += cv_lab(s.rgb) * w; wsum += w;
            }
        }
        if (wsum > 0.02) {
            seeds[nSeed] = sum / wsum; seedW[nSeed] = 0.7;
            nSeed++; conceptSeeds++;
        }
    }
    if (nSeed == 0) {
        seeds[0] = cv_seed_lab(vec2(0.5, 0.5), 8.0);
        seedW[0] = 1.0; nSeed = 1;
    }
    // Merge seeds into 4 components (extras join their nearest slot).
    vec3 compMean[4]; float compW[4];
    for (int i = 0; i < 4; ++i) { compMean[i] = vec3(0.0); compW[i] = 0.0; }
    for (int s = 0; s < 8; ++s) {
        if (s >= nSeed) break;
        int slot = s;
        if (s >= 4) {
            float best = 1e9; slot = 0;
            for (int i = 0; i < 4; ++i) {
                vec3 d = (seeds[s] - compMean[i] / max(compW[i], 1e-5))
                       * vec3(1.0, 1.6, 1.6);
                float dd = dot(d, d);
                if (dd < best) { best = dd; slot = i; }
            }
        }
        compMean[slot] += seeds[s] * seedW[s];
        compW[slot] += seedW[s];
    }
    float totW = 0.0;
    for (int i = 0; i < 4; ++i) totW += compW[i];
    for (int i = 0; i < 4; ++i) {
        if (compW[i] > 0.001) {
            fg[i] = vec4(compMean[i] / compW[i], 0.012);
            fgW[i] = compW[i] / max(totW, 1e-5);
        } else {
            fg[i] = fg[0]; fgW[i] = 0.001;
        }
    }
    cv_border_model(bg, bgW, 0.035);
    // Negative points pull the nearest BG component to their colour.
    for (int n = 0; n < 2; ++n) {
        float negActive = n == 0 ? negative1Active : negative2Active;
        if (negActive < 0.5) continue;
        vec2 np = n == 0 ? negative1 : negative2;
        vec3 nLab = cv_seed_lab(np, 6.0);
        int best = 0; float bestD = 1e9;
        for (int i = 0; i < 4; ++i) {
            vec3 d = (nLab - bg[i].xyz) * vec3(1.0, 1.6, 1.6);
            if (dot(d, d) < bestD) { bestD = dot(d, d); best = i; }
        }
        bg[best].xyz = mix(bg[best].xyz, nLab, 0.65);
        bgW[best] *= 1.8;
    }
    float totB = bgW.x + bgW.y + bgW.z + bgW.w;
    bgW /= max(totB, 1e-5);
}
float mp_logit_scale() {
    float tolK = mix(1.7, 0.45, clamp(tolerance * 0.01, 0.0, 1.0));
    float softK = mix(1.5, 0.55, clamp(softness * 0.01, 0.0, 1.0));
    return tolK * softK;
}
"""

MP_PASS1 = MP_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec3 lab = cv_lab(orig.rgb);
    vec3 surround;
    float sal = cv_saliency(uv, lab, orig.rgb, surround);
    mat4 fg; vec4 fgW; mat4 bg; vec4 bgW;
    mp_models(fg, fgW, bg, bgW);
    vec3 axisW = vec3(1.0, 1.6, 1.6);
    float llr = cv_gmm(lab, fg, fgW, axisW)
              - cv_gmm(lab, bg, bgW, axisW);
    float logit = llr * mp_logit_scale();
    float nearest = 10.0;
    if (point1Mode > 0.5) nearest = min(nearest, length(uv - point1));
    if (point2Mode > 0.5) nearest = min(nearest, length(uv - point2));
    if (point3Mode > 0.5) nearest = min(nearest, length(uv - point3));
    if (point4Mode > 0.5) nearest = min(nearest, length(uv - point4));
    if (point5Mode > 0.5) nearest = min(nearest, length(uv - point5));
    if (box1Active > 0.5) nearest = min(nearest, length(uv - (box1A + box1B) * 0.5));
    if (box2Active > 0.5) nearest = min(nearest, length(uv - (box2A + box2B) * 0.5));
    if (box3Active > 0.5) nearest = min(nearest, length(uv - (box3A + box3B) * 0.5));
    if (box4Active > 0.5) nearest = min(nearest, length(uv - (box4A + box4B) * 0.5));
    if (box5Active > 0.5) nearest = min(nearest, length(uv - (box5A + box5B) * 0.5));
    float spatial = exp(-nearest * nearest
        / max(0.02 + (1.0 - spatialFalloff * 0.01) * 0.35, 0.01));
    logit += (spatial - 0.45) * spatialFalloff * 0.045;
    if (multiple < 0.5) logit += (spatial - 0.5) * 2.2;
    logit += mp_box(uv, box1A, box1B, box1Active) * 1.6;
    logit += mp_box(uv, box2A, box2B, box2Active) * 1.6;
    logit += mp_box(uv, box3A, box3B, box3Active) * 1.6;
    logit += mp_box(uv, box4A, box4B, box4Active) * 1.6;
    logit += mp_box(uv, box5A, box5B, box5Active) * 1.6;
    logit += mp_concept(textPrompt1, uv, orig.rgb, lab) * textStrength1 * 0.022;
    logit += mp_concept(textPrompt2, uv, orig.rgb, lab) * textStrength2 * 0.022;
    logit += mp_concept(textPrompt3, uv, orig.rgb, lab) * textStrength3 * 0.022;
    logit += mp_concept(textPrompt4, uv, orig.rgb, lab) * textStrength4 * 0.022;
    logit += mp_concept(textPrompt5, uv, orig.rgb, lab) * textStrength5 * 0.022;
    logit += (sal - 0.45) * 0.55;
    float detail = abs(lab.x - surround.x);
    logit -= detail * textureWeight * 0.05;
    // Negative points: local colour-similar repulsion.
    if (negative1Active > 0.5) {
        vec3 d = (lab - cv_seed_lab(negative1, 6.0)) * axisW;
        logit -= exp(-dot(d, d) / 0.02)
               * exp(-dot(uv - negative1, uv - negative1) / 0.08) * 2.4;
    }
    if (negative2Active > 0.5) {
        vec3 d = (lab - cv_seed_lab(negative2, 6.0)) * axisW;
        logit -= exp(-dot(d, d) / 0.02)
               * exp(-dot(uv - negative2, uv - negative2) / 0.08) * 2.4;
    }
    logit -= (detectionThreshold - 25.0) * 0.045;
    logit = clamp(logit, -4.5, 4.5);
    return vec4(cv_sigmoid(logit), logit / 9.0 + 0.5, sal, 1.0);
}
"""

MP_PASS2 = MP_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 field = textureLod(fxa, uv, 0.0);
    float unary = (field.g - 0.5) * 9.0;
    mat4 fg; vec4 fgW; mat4 bg; vec4 bgW;
    mp_models(fg, fgW, bg, bgW);
    float refit = cv_refit_logit(uv, fxa, fg, fgW, bg, bgW,
                                 vec3(1.0, 1.6, 1.6), 9)
                * mp_logit_scale();
    float logit = unary * 0.35 + refit * 0.65;
    logit -= (detectionThreshold - 25.0) * 0.02;
    logit = clamp(logit, -4.5, 4.5);
    return vec4(cv_sigmoid(logit), logit / 9.0 + 0.5, field.b, 1.0);
}
"""

MP_PROP = r"""
vec4 aurea_main(vec2 uv) {
    float refineK = matteRefinement < 0.5 ? 0.45
                  : (matteRefinement < 1.5 ? 1.0 : 1.3);
    float rK = highResolution > 0.5 ? 0.65 : 1.0;
    return cv_propagate(uv, FIELD, RADIUS * rK, LAMBDA * refineK,
                        0.95, 0.0);
}
"""

MP_FINAL = r"""
float mp_hint(vec2 uv, vec2 pt, float isActive) {
    if (isActive < 0.5) return 0.0;
    vec2 d = abs(fx_px(uv - pt));
    float ring = step(abs(max(d.x, d.y) - promptDotSize), 1.6);
    float dotMark = step(length(d), 3.0);
    return max(ring, dotMark);
}
float mp_box_outline(vec2 uv, vec2 a, vec2 b, float isActive) {
    if (isActive < 0.5) return 0.0;
    vec2 lo = min(a, b); vec2 hi = max(a, b);
    vec2 p = fx_px(uv);
    vec2 plo = fx_px(lo); vec2 phi = fx_px(hi);
    float dEdge = min(min(abs(p.x - plo.x), abs(p.x - phi.x)),
                      min(abs(p.y - plo.y), abs(p.y - phi.y)));
    float inRange = step(plo.x - 2.0, p.x) * step(p.x, phi.x + 2.0)
                  * step(plo.y - 2.0, p.y) * step(p.y, phi.y + 2.0);
    return step(dEdge, 1.4) * inRange;
}
vec4 v3_core(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    int refine = int(floor(matteRefinement + 0.5));
    int taps = refine == 0 ? 16 : (refine == 1 ? 28 : 40);
    if (highResolution > 0.5) taps = min(taps + 8, 40);
    float radius = filterWidth * (refine == 0 ? 0.6 : 1.0);
    float eps = refine == 2 ? 0.0006 : (refine == 1 ? 0.002 : 0.01);
    vec3 fgLocal; vec3 bgLocal;
    float guided = cv_guided_matte(uv, fxd, radius, eps, taps,
                                   fgLocal, bgLocal);
    float matte = mix(textureLod(fxd, uv, 0.0).r, guided,
                      refine == 0 ? 0.55 : 0.9);
    // Feather / choke from a ring of field samples.
    float featherSum = matte; float mn = matte; float mx = matte;
    for (int i = 0; i < 8; ++i) {
        float a = float(i) * 0.78539816;
        vec2 dir = vec2(cos(a), sin(a));
        featherSum += textureLod(fxd,
            uv + fx_uv(dir * max(feather * 2.0, 0.5)), 0.0).r;
        float sm = textureLod(fxd,
            uv + fx_uv(dir * max(abs(edgeChoke) * 1.5, 1.0)), 0.0).r;
        mn = min(mn, sm); mx = max(mx, sm);
    }
    matte = mix(matte, featherSum / 9.0, clamp(feather * 0.06, 0.0, 0.65));
    if (edgeChoke > 0.1) matte = mix(matte, mn, clamp(edgeChoke / 8.0, 0.0, 0.9));
    else if (edgeChoke < -0.1) matte = mix(matte, mx, clamp(-edgeChoke / 8.0, 0.0, 0.9));
    matte = clamp((matte - blackClip * 0.01)
                  / max(whiteClip * 0.01 - blackClip * 0.01, 0.05),
                  0.0, 1.0);
    matte = pow(matte, max(matteGamma, 0.05));
    matte = clamp((matte - 0.5) * (1.0 + matteContrast * 0.01) + 0.5,
                  0.0, 1.0);
    if (invertMatte > 0.5) matte = 1.0 - matte;
    vec3 fgCol = cv_decontaminate(orig.rgb, matte, bgLocal,
                                  decontaminate * 0.01,
                                  spillSuppression * 0.01);
    float edgeBand = matte * (1.0 - matte) * 4.0;
    fgCol = mix(fgCol, spillReplaceColor.rgb * (0.25 + fx_luma(fgCol) * 1.4),
                spillReplaceAmt * 0.01 * edgeBand * 0.7);
    int outMode = int(floor(output + 0.5));
    vec3 rgb; float alpha;
    if (outMode == 1) {
        rgb = vec3(matte); alpha = 1.0;
    } else if (outMode == 2) {
        rgb = fgCol; alpha = orig.a * matte;
    } else {
        vec3 bgTreated = bf_sat(orig.rgb, 1.0 - backgroundDesat * 0.01)
                       * (1.0 - backgroundDim * 0.008);
        bgTreated = mix(bgTreated, backgroundTint.rgb,
                        backgroundTintAmount * 0.01);
        rgb = mix(bgTreated, fgCol, matte);
        rgb = mix(rgb, vec3(1.0), matte * overlayStrength * 0.006);
        alpha = orig.a;
    }
    rgb += edgeGlowColor.rgb * edgeBand * edgeGlow * 0.01;
    if (overlayHints > 0.5 && outMode != 1) {
        float hint = 0.0;
        hint = max(hint, mp_hint(uv, point1, point1Mode));
        hint = max(hint, mp_hint(uv, point2, point2Mode));
        hint = max(hint, mp_hint(uv, point3, point3Mode));
        hint = max(hint, mp_hint(uv, point4, point4Mode));
        hint = max(hint, mp_hint(uv, point5, point5Mode));
        hint = max(hint, mp_box_outline(uv, box1A, box1B, box1Active));
        hint = max(hint, mp_box_outline(uv, box2A, box2B, box2Active));
        hint = max(hint, mp_box_outline(uv, box3A, box3B, box3Active));
        hint = max(hint, mp_box_outline(uv, box4A, box4B, box4Active));
        hint = max(hint, mp_box_outline(uv, box5A, box5B, box5Active));
        rgb = mix(rgb, vec3(0.1, 0.95, 0.35), hint * 0.9);
        float neg = max(mp_hint(uv, negative1, negative1Active),
                        mp_hint(uv, negative2, negative2Active));
        rgb = mix(rgb, vec3(0.98, 0.2, 0.15), neg * 0.9);
        if (outMode == 2) alpha = max(alpha, max(hint, neg));
    }
    if (uv.x > splitPosition * 0.01) { rgb = orig.rgb; alpha = orig.a; }
    float dith = (fx_hash(fx_px(uv)) - 0.5) * ditherAmount * 0.002;
    return bf_finish(orig, bf_grade(rgb + vec3(dith)), alpha);
}
"""

# ------------------------------------------------------------ Quick Matte
QM_COMMON = r"""
// FG seed model: saliency/centre/skin-weighted grid samples binned
// into dark / mid / bright / skin components.
void qm_models(out mat4 fg, out vec4 fgW, out mat4 bg, out vec4 bgW,
               out vec3 bgMean) {
    cv_border_model(bg, bgW, 0.035);
    bgMean = (bg[0].xyz + bg[1].xyz + bg[2].xyz + bg[3].xyz) * 0.25;
    vec3 binMean[4]; float binVar[4]; float binW[4];
    for (int i = 0; i < 4; ++i) {
        binMean[i] = vec3(0.0); binVar[i] = 0.0; binW[i] = 0.0;
    }
    float centreK = mix(0.6, 3.2, clamp(centerPrior * 0.01, 0.0, 1.0));
    for (int gy = 0; gy < 6; ++gy) {
        for (int gx = 0; gx < 6; ++gx) {
            vec2 g = (vec2(float(gx), float(gy)) + 0.5) / 6.0;
            vec4 s = fx_straight(fx_src(g));
            vec3 lab = cv_lab(s.rgb);
            vec2 rp = (g - vec2(0.5, 0.52)) * vec2(cv_aspect(), 1.0);
            float wCentre = exp(-dot(rp, rp) * centreK);
            float skin = cv_skin(s.rgb);
            vec3 dBg = (lab - bgMean) * vec3(1.0, 1.6, 1.6);
            float w = wCentre * (0.2 + skin * 1.4)
                    * (0.25 + clamp(length(dBg) * 1.8, 0.0, 1.0))
                    * s.a;
            int bin = skin > 0.4 ? 3
                    : (lab.x < 0.34 ? 0 : (lab.x < 0.62 ? 1 : 2));
            binMean[bin] += lab * w;
            binVar[bin] += dot(dBg, dBg) * w * 0.25;
            binW[bin] += w;
        }
    }
    float totW = 0.0;
    for (int i = 0; i < 4; ++i) totW += binW[i];
    for (int i = 0; i < 4; ++i) {
        if (binW[i] > 0.01) {
            fg[i] = vec4(binMean[i] / binW[i],
                         clamp(binVar[i] / binW[i] + 0.008, 0.006, 0.08));
            fgW[i] = binW[i] / max(totW, 1e-5);
        } else {
            fg[i] = vec4(cv_seed_lab(vec2(0.5, 0.5), 8.0), 0.02);
            fgW[i] = 0.02;
        }
    }
    float totF = fgW.x + fgW.y + fgW.z + fgW.w;
    fgW /= max(totF, 1e-5);
}
float qm_logit_scale() {
    float tolK = mix(1.8, 0.5, clamp(bgTolerance * 0.01, 0.0, 1.0));
    float colK = mix(0.55, 1.45, clamp(colorSensitivity * 0.01, 0.0, 1.0));
    return tolK * colK;
}
"""

QM_PASS1 = QM_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec3 lab = cv_lab(orig.rgb);
    vec3 surround;
    float sal = cv_saliency(uv, lab, orig.rgb, surround);
    mat4 fg; vec4 fgW; mat4 bg; vec4 bgW; vec3 bgMean;
    qm_models(fg, fgW, bg, bgW, bgMean);
    vec3 axisW = vec3(1.0, 1.6, 1.6);
    float llr = cv_gmm(lab, fg, fgW, axisW)
              - cv_gmm(lab, bg, bgW, axisW);
    float resK = analysisResolution < 0.5 ? 0.8
               : (analysisResolution < 1.5 ? 1.0
               : (analysisResolution < 2.5 ? 1.12 : 1.25));
    if (preview256 > 0.5) resK = 0.75;
    float logit = llr * qm_logit_scale() * resK;
    vec2 rp = (uv - vec2(0.5, 0.52)) * vec2(cv_aspect(), 1.0);
    float centre = exp(-dot(rp, rp)
                       * mix(0.5, 3.4, centerPrior * 0.01));
    logit += (sal - 0.42) * (1.1 + subjectBias * 0.02);
    logit += (centre - 0.4) * centerPrior * 0.03;
    logit += cv_skin(orig.rgb) * 0.7;
    float detail = clamp(abs(lab.x - surround.x) * 4.0, 0.0, 1.0);
    logit += detail * detailRecovery * 0.012;
    logit += (subjectBias - 52.0) * 0.035;
    float edgeK = mix(0.7, 1.5, clamp(edgeContrast * 0.01, 0.0, 1.0));
    logit = clamp(logit * edgeK, -4.5, 4.5);
    return vec4(cv_sigmoid(logit) * orig.a, logit / 9.0 + 0.5, sal, 1.0);
}
"""

QM_PASS2 = QM_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 field = textureLod(fxa, uv, 0.0);
    float unary = (field.g - 0.5) * 9.0;
    if (refineEdges < 0.5)
        return vec4(field.r, field.g, field.b, 1.0);
    mat4 fg; vec4 fgW; mat4 bg; vec4 bgW; vec3 bgMean;
    qm_models(fg, fgW, bg, bgW, bgMean);
    float refit = cv_refit_logit(uv, fxa, fg, fgW, bg, bgW,
                                 vec3(1.0, 1.6, 1.6), 9)
                * qm_logit_scale();
    float logit = clamp(unary * 0.35 + refit * 0.75
                        + (field.b - 0.42) * 0.5, -4.5, 4.5);
    return vec4(cv_sigmoid(logit), logit / 9.0 + 0.5, field.b, 1.0);
}
"""

QM_PROP = r"""
vec4 aurea_main(vec2 uv) {
    float refineK = refineEdges < 0.5 ? 0.25
                  : (refineEdges < 1.5 ? 1.0 : 1.15);
    float patchK = refineEdges > 1.5 ? 1.0 : 0.0;
    return cv_propagate(uv, FIELD, RADIUS, LAMBDA * refineK, 0.95,
                        patchK);
}
"""

QM_FINAL = QM_COMMON + r"""
vec4 v3_core(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    int refine = int(floor(refineEdges + 0.5));
    int taps = refine == 0 ? 14 : (refine == 1 ? 28 : 36);
    float eps = refine == 2 ? 0.0008 : 0.0025;
    vec3 fgLocal; vec3 bgLocal;
    float guided = cv_guided_matte(uv, fxd, max(guidedRadius, 1.0),
                                   eps, taps, fgLocal, bgLocal);
    float raw = textureLod(fxd, uv, 0.0).r;
    float matte = mix(raw, guided,
                      clamp(0.35 + matteSmooth * 0.01, 0.0, 1.0)
                      * (refine > 0 ? 1.0 : 0.5));
    // Hair / fine detail: local luma detail pushes mid-matte pixels
    // toward the side their texture belongs to.
    float localMean = 0.0;
    for (int i = 0; i < 4; ++i) {
        float a = float(i) * 1.5707963 + 0.78539816;
        localMean += fx_luma(fx_straight(fx_src(
            uv + fx_uv(vec2(cos(a), sin(a)) * 2.5))).rgb);
    }
    localMean *= 0.25;
    float detail = fx_luma(orig.rgb) - localMean;
    float edgeBand = matte * (1.0 - matte) * 4.0;
    matte = clamp(matte + detail * hairDetail * 0.02 * edgeBand
                        + abs(detail) * detailRecovery * 0.004 * edgeBand,
                  0.0, 1.0);
    float featherSum = matte; float mn = matte; float mx = matte;
    for (int i = 0; i < 8; ++i) {
        float a = float(i) * 0.78539816;
        vec2 dir = vec2(cos(a), sin(a));
        featherSum += textureLod(fxd,
            uv + fx_uv(dir * max(feather * 2.0, 0.5)), 0.0).r;
        float sm = textureLod(fxd,
            uv + fx_uv(dir * max(abs(choke) * 1.5, 1.0)), 0.0).r;
        mn = min(mn, sm); mx = max(mx, sm);
    }
    if (feather > 0.5)
        matte = mix(matte, featherSum / 9.0,
                    clamp(feather / 40.0, 0.0, 0.8));
    if (choke > 0.5) matte = mix(matte, mn, clamp(choke / 8.0, 0.0, 0.9));
    else if (choke < -0.5) matte = mix(matte, mx, clamp(-choke / 8.0, 0.0, 0.9));
    matte = clamp((matte - blackClip * 0.01)
                  / max(whiteClip * 0.01 - blackClip * 0.01, 0.05),
                  0.0, 1.0);
    matte = pow(matte, max(matteGamma, 0.05));
    matte = clamp(matte + (threshold - 0.5) * 0.9
                        * (0.35 + edgeBand * 0.65), 0.0, 1.0);
    if (garbageAmt > 0.1) {
        vec2 gd = (uv - garbageCenter) * vec2(bk_aspect(), 1.0);
        float gm = 1.0 - smoothstep(garbageSize * 0.005,
            garbageSize * 0.005 + max(garbageFeather * 0.005, 0.02),
            length(gd));
        matte *= mix(1.0, gm, garbageAmt * 0.01);
    }
    if (temporalMatte > 0.5) {
        vec4 hist = fx_straight(textureLod(aurea_history, uv, 0.0));
        if (hist.a > 0.01) {
            float similar = exp(-length(hist.rgb - orig.rgb) * 6.0);
            float prevApprox = clamp(raw
                + (fx_luma(hist.rgb) - fx_luma(orig.rgb)) * 0.5,
                0.0, 1.0);
            matte = mix(matte, prevApprox,
                        temporalMatte * 0.01 * 0.55 * similar);
        }
    }
    if (invertMatte > 0.5) matte = 1.0 - matte;
    matte *= orig.a;
    vec3 fg = orig.rgb;
    float fgLum = fx_luma(fg);
    fg = mix(vec3(fgLum), fg, fgSaturation * 0.01);
    fg *= 1.0 + fgBrightness * 0.01;
    fg = cv_decontaminate(fg, matte, bgLocal,
                          despillStrength * 0.85, despillStrength);
    int spill = int(floor(spillMode + 0.5));
    bool greenSpill = spill == 1
        || (spill == 0 && bgLocal.g >= bgLocal.b);
    if (despillStrength > 0.001) {
        if (greenSpill) {
            float excess = max(fg.g - (fg.r + fg.b) * 0.5, 0.0);
            fg = mix(fg, spillColor.rgb * (0.35 + fgLum),
                     excess * spillReplace * 0.01
                     * despillStrength * 2.0);
        } else {
            float excess = max(fg.b - (fg.r + fg.g) * 0.5, 0.0);
            fg = mix(fg, spillColor.rgb * (0.35 + fgLum),
                     excess * spillReplace * 0.01
                     * despillStrength * 2.0);
        }
    }
    fg = mix(fg, wrapColor.rgb,
             edgeBand * lightWrap * 0.006
             * (0.4 + fx_luma(bgLocal)));
    int view = int(floor(outputMode + 0.5));
    vec3 rgb = fg;
    float alpha = matte;
    if (view == 1) {
        rgb = vec3(matte); alpha = 1.0;
    } else if (view == 2 || view == 3) {
        vec3 bgCol = bgColor.rgb
                   * (1.0 - bgGradient * 0.01 * (uv.y - 0.5));
        vec2 shUv = uv - fx_uv(vec2(shadowOffsetX, shadowOffsetY));
        float shMatte = textureLod(fxd, shUv, 0.0).r;
        float shBlur = 0.0;
        for (int i = 0; i < 8; ++i) {
            float a = float(i) * 0.78539816;
            shBlur += textureLod(fxd, shUv + fx_uv(
                vec2(cos(a), sin(a)) * max(shadowBlur, 1.0)), 0.0).r;
        }
        shMatte = mix(shMatte, shBlur * 0.125,
                      clamp(shadowBlur / 40.0, 0.0, 0.9));
        bgCol = mix(bgCol, shadowColor.rgb,
                    shMatte * shadowAmount * 0.01 * (1.0 - matte));
        rgb = mix(bgCol, fg, matte);
        alpha = 1.0;
        if (view == 3 && uv.x > splitPosition * 0.01) rgb = orig.rgb;
    }
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, alpha);
}
"""

# Generic subject/depth field (no plugin params): border BG model vs
# centre/skin/saliency-weighted FG bins, GrabCut-style unary.
SUBJECT_LIB = r"""
vec4 cv_subject_field(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec3 lab = cv_lab(orig.rgb);
    vec3 surround;
    float sal = cv_saliency(uv, lab, orig.rgb, surround);
    mat4 bg; vec4 bgW;
    cv_border_model(bg, bgW, 0.035);
    vec3 bgMean = (bg[0].xyz + bg[1].xyz + bg[2].xyz + bg[3].xyz) * 0.25;
    vec3 binMean[4]; float binW[4];
    for (int i = 0; i < 4; ++i) { binMean[i] = vec3(0.0); binW[i] = 0.0; }
    for (int gy = 0; gy < 6; ++gy) {
        for (int gx = 0; gx < 6; ++gx) {
            vec2 g = (vec2(float(gx), float(gy)) + 0.5) / 6.0;
            vec4 s = fx_straight(fx_src(g));
            vec3 gl = cv_lab(s.rgb);
            vec2 rp = (g - vec2(0.5, 0.52)) * vec2(cv_aspect(), 1.0);
            float skin = cv_skin(s.rgb);
            vec3 dBg = (gl - bgMean) * vec3(1.0, 1.6, 1.6);
            float w = exp(-dot(rp, rp) * 1.7) * (0.2 + skin * 1.4)
                    * (0.25 + clamp(length(dBg) * 1.8, 0.0, 1.0)) * s.a;
            int bin = skin > 0.4 ? 3
                    : (gl.x < 0.34 ? 0 : (gl.x < 0.62 ? 1 : 2));
            binMean[bin] += gl * w; binW[bin] += w;
        }
    }
    mat4 fg; vec4 fgW;
    float totW = 0.0;
    for (int i = 0; i < 4; ++i) totW += binW[i];
    for (int i = 0; i < 4; ++i) {
        if (binW[i] > 0.01) {
            fg[i] = vec4(binMean[i] / binW[i], 0.016);
            fgW[i] = binW[i] / max(totW, 1e-5);
        } else {
            fg[i] = vec4(cv_seed_lab(vec2(0.5, 0.5), 8.0), 0.02);
            fgW[i] = 0.02;
        }
    }
    float totF = fgW.x + fgW.y + fgW.z + fgW.w;
    fgW /= max(totF, 1e-5);
    vec3 axisW = vec3(1.0, 1.6, 1.6);
    float llr = cv_gmm(lab, fg, fgW, axisW)
              - cv_gmm(lab, bg, bgW, axisW);
    vec2 rp = (uv - vec2(0.5, 0.52)) * vec2(cv_aspect(), 1.0);
    float centre = exp(-dot(rp, rp) * 2.4);
    float logit = clamp(llr * 0.95 + (sal - 0.42) * 1.5
                        + (centre - 0.4) * 0.9
                        + cv_skin(orig.rgb) * 0.7, -4.5, 4.5);
    float matte = cv_sigmoid(logit) * orig.a;
    float detail = clamp(abs(lab.x - surround.x) * 4.0, 0.0, 1.0);
    float depth = clamp(matte * 0.52 + sal * 0.20 + uv.y * 0.14
                        + detail * 0.16 + centre * 0.10 - 0.04,
                        0.0, 1.0);
    depth = mix(depth, 0.0, (1.0 - orig.a) * 0.85);
    // R matte, G depth (propagation passes keep G/B), B saliency.
    // Unary logit is recoverable from R for cv_propagate-style steps
    // only via G in matte fields; here G carries depth, so store the
    // logit in R's sigmoid and let propagation use logit(R).
    return vec4(matte, depth, sal, 1.0);
}
vec4 cv_subject_propagate(vec2 uv, sampler2D field, float radiusPx,
                          float lambda) {
    vec4 centre = textureLod(field, uv, 0.0);
    float unary = cv_logit(centre.r);
    vec3 lab0 = cv_src_lab(uv);
    float msg = 0.0; float wsum = 0.0;
    float depthSum = centre.g * 2.0; float depthW = 2.0;
    for (int i = 0; i < 12; ++i) {
        float t = (float(i) + 0.5) / 12.0;
        float a = float(i) * 2.39996323;
        vec2 suv = uv + fx_uv(vec2(cos(a), sin(a)) * radiusPx * sqrt(t));
        vec4 f = textureLod(field, suv, 0.0);
        vec3 d = (cv_src_lab(suv) - lab0) * vec3(1.0, 1.6, 1.6);
        float w = exp(-2.0 * t) * exp(-dot(d, d) / 0.018);
        msg += w * (2.0 * f.r - 1.0); wsum += w;
        depthSum += f.g * w; depthW += w;
    }
    msg /= max(wsum, 1e-5);
    float matte = cv_sigmoid(unary * 0.92 + lambda * msg);
    float depth = clamp(mix(centre.g, depthSum / depthW, 0.65)
                        + (matte - centre.r) * 0.35, 0.0, 1.0);
    return vec4(matte, depth, centre.b, 1.0);
}
"""

# Lab covariance matching helpers (Cholesky whitening / colouring).
COLOR_LIB = r"""
mat3 cv_chol(mat3 c) {
    float l00 = sqrt(max(c[0][0], 1e-6));
    float l10 = c[0][1] / l00;
    float l20 = c[0][2] / l00;
    float l11 = sqrt(max(c[1][1] - l10 * l10, 1e-6));
    float l21 = (c[1][2] - l20 * l10) / l11;
    float l22 = sqrt(max(c[2][2] - l20 * l20 - l21 * l21, 1e-6));
    return mat3(l00, l10, l20,
                0.0, l11, l21,
                0.0, 0.0, l22);
}
vec3 cv_solve_lower(mat3 l, vec3 b) {
    float x0 = b.x / max(l[0][0], 1e-6);
    float x1 = (b.y - l[0][1] * x0) / max(l[1][1], 1e-6);
    float x2 = (b.z - l[0][2] * x0 - l[1][2] * x1)
             / max(l[2][2], 1e-6);
    return vec3(x0, x1, x2);
}
float cv_bin12(vec4 b0, vec4 b1, vec4 b2, int i) {
    if (i < 4) return b0[i];
    if (i < 8) return b1[i - 4];
    return b2[i - 8];
}
float cv_hist_cdf(float x, vec4 b0, vec4 b1, vec4 b2) {
    float tot = 0.0;
    for (int i = 0; i < 12; ++i) tot += cv_bin12(b0, b1, b2, i);
    float cdf = 0.0;
    float fx = clamp(x, 0.0, 0.9999) * 12.0;
    for (int i = 0; i < 12; ++i) {
        cdf += cv_bin12(b0, b1, b2, i)
             * clamp(fx - float(i), 0.0, 1.0);
    }
    return cdf / max(tot, 1e-9);
}
float cv_hist_inv(float q, vec4 b0, vec4 b1, vec4 b2) {
    float tot = 0.0;
    for (int i = 0; i < 12; ++i) tot += cv_bin12(b0, b1, b2, i);
    float acc = 0.0;
    float outV = q;
    for (int i = 0; i < 12; ++i) {
        float w = cv_bin12(b0, b1, b2, i) / max(tot, 1e-9);
        if (w > 1e-6 && q >= acc && q <= acc + w)
            outV = (float(i) + (q - acc) / w) / 12.0;
        acc += w;
    }
    return clamp(outV, 0.0, 1.0);
}
"""

# ------------------------------------------------------------------ Vision
VS_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec3 lab = cv_lab(orig.rgb);
    vec3 surround;
    float sal = cv_saliency(uv, lab, orig.rgb, surround);
    int sm = int(floor(saliencyModel + 0.5));
    vec3 axisW = vec3(1.0, 1.6, 1.6);
    float contrastFar = clamp(length((lab - surround) * axisW) * 1.9,
                              0.0, 1.0);
    if (sm == 1) sal = contrastFar;
    else if (sm == 2) {
        vec3 nearS = cv_src_lab(uv + fx_uv(vec2(6.0, 0.0)))
                   + cv_src_lab(uv - fx_uv(vec2(6.0, 0.0)))
                   + cv_src_lab(uv + fx_uv(vec2(0.0, 6.0)))
                   + cv_src_lab(uv - fx_uv(vec2(0.0, 6.0)));
        sal = clamp(length((lab - nearS * 0.25) * axisW) * 3.2,
                    0.0, 1.0);
    }
    if (blurRadius > 0.5)
        sal = mix(sal, contrastFar, clamp(blurRadius / 50.0, 0.0, 0.8));
    int st = int(floor(searchTarget + 0.5));
    float skin = cv_skin(orig.rgb);
    if (st > 0) {
        float gate = 0.30;
        if (st == 1) gate += 0.70 * max(skin,
            clamp((orig.r - orig.b) * 3.0, 0.0, 1.0)
            * smoothstep(0.04, 0.3, fx_luma(orig.rgb)));
        else if (st == 2) gate += 0.70
            * (1.0 - clamp(abs(orig.r - orig.b) * 4.0, 0.0, 1.0))
            * (1.0 - smoothstep(0.55, 0.95, uv.y));
        else if (st == 3) gate += 0.70 * clamp(
            (orig.g - max(orig.r, orig.b)) * 3.5, 0.0, 1.0);
        else if (st == 4) gate += 0.70 * clamp(
            abs(lab.x - surround.x) * 5.0, 0.0, 1.0);
        else gate += 0.70 * smoothstep(0.5, 0.95, lab.x);
        sal *= gate;
    }
    if (tileCount > 1.5) {
        float steps = clamp(tileCount, 2.0, 24.0);
        sal = mix(sal, floor(sal * steps + 0.5) / steps, 0.45);
    }
    if (attentionHead > -0.5)
        sal = pow(clamp(sal, 0.0, 1.0),
                  0.75 + 0.12 * mod(attentionHead, 5.0));
    if (targetClass > -0.5)
        sal = clamp(sal * (0.85 + 0.06 * mod(targetClass, 6.0)),
                    0.0, 1.0);
    float texDetail = clamp(abs(lab.x - surround.x) * 4.0, 0.0, 1.0);
    return vec4(clamp(sal, 0.0, 1.0) * orig.a, skin, texDetail, 1.0);
}
"""

VS_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 centre = textureLod(fxa, uv, 0.0);
    vec4 sum = centre * 2.0; float wsum = 2.0;
    float peak = centre.r;
    for (int i = 0; i < 16; ++i) {
        float t = (float(i) + 0.5) / 16.0;
        float a = float(i) * 2.39996323;
        vec2 suv = uv + fx_uv(vec2(cos(a), sin(a)) * 34.0 * sqrt(t));
        vec4 f = textureLod(fxa, suv, 0.0);
        float w = exp(-2.0 * t);
        sum += f * w; wsum += w;
        peak = max(peak, f.r * (1.0 - t * 0.35));
    }
    vec4 avg = sum / wsum;
    return vec4(mix(avg.r, peak, 0.38), avg.g, avg.b, 1.0);
}
"""

VS_FINAL = r"""
vec3 vs_palette_color(float cellHash) {
    int p = int(floor(colorPalette + 0.5));
    float h = fract(cellHash * 7.31);
    vec3 col;
    if (p == 1) col = fx_hsv2rgb(vec3(0.02 + h * 0.12, 0.85, 1.0));
    else if (p == 2) col = fx_hsv2rgb(vec3(0.22 + h * 0.14, 0.65, 0.85));
    else if (p == 3) col = fx_hsv2rgb(vec3(h, 0.35, 1.0));
    else if (p == 4) col = fx_srgb(bk_colormap(h, 6.0));
    else if (p == 5) col = fx_hsv2rgb(vec3(0.0 + h * 0.04, 0.9, 1.0));
    else if (p == 6) col = fx_hsv2rgb(vec3(0.45 + h * 0.5, 0.95, 1.0));
    else if (p == 7) col = fx_hsv2rgb(vec3(0.02 + h * 0.16, 0.8, 1.0));
    else if (p == 8) col = fx_hsv2rgb(vec3(h, 0.55, 0.9));
    else col = fx_hsv2rgb(vec3(h, 0.78, 1.0));
    return fx_lin(col);
}
// Saliency-blob moments over a window: fitted centre, covariance,
// peak and mass.  This is what makes boxes track the actual salient
// region instead of sitting on a fixed grid cell.
void vs_fit(vec2 centreUv, vec2 winUv, float thresh, float skinBoost,
            out vec2 blobCentre, out vec2 sigma, out float angle,
            out float peak, out float mass) {
    vec2 m1 = vec2(0.0); vec2 m2 = vec2(0.0); float mxy = 0.0;
    float wsum = 0.0; peak = 0.0;
    for (int gy = 0; gy < 5; ++gy) {
        for (int gx = 0; gx < 5; ++gx) {
            vec2 off = (vec2(float(gx), float(gy)) - 2.0) * 0.5;
            vec2 p = centreUv + off * winUv;
            vec4 f = textureLod(fxb, clamp(p, 0.0, 1.0), 0.0);
            float s = f.r * mix(1.0, 0.2 + f.g * 1.8, skinBoost);
            peak = max(peak, s);
            float w = pow(max(s - thresh * 0.65, 0.0), 2.0);
            vec2 rel = off * winUv;
            m1 += rel * w; m2 += rel * rel * w; mxy += rel.x * rel.y * w;
            wsum += w;
        }
    }
    mass = wsum;
    if (wsum < 1e-6) {
        blobCentre = centreUv; sigma = winUv * 0.35; angle = 0.0;
        return;
    }
    vec2 mean = m1 / wsum;
    blobCentre = centreUv + mean;
    vec2 variance = max(m2 / wsum - mean * mean, vec2(1e-6));
    float cov = mxy / wsum - mean.x * mean.y;
    sigma = sqrt(variance);
    angle = 0.5 * atan(2.0 * cov, variance.x - variance.y);
}
float vs_seg(vec2 p, vec2 a, vec2 b, float lw) {
    return 1.0 - smoothstep(lw * 0.5, lw * 0.5 + 1.5,
                            bk_seg_dist(p, a, b));
}
vec4 v3_core(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 field = textureLod(fxb, uv, 0.0);
    int md = int(floor(visionMode + 0.5));
    float hudT = animateHud > 0.5 ? aurea.time.x * hudSpeed : 0.0;
    vec3 rgb = orig.rgb;
    float alpha = orig.a;
    float sal = field.r;
    if (md == 3) {
        float g = sal;
        if (gridResolution > 0.5) {
            vec2 cells = vec2(gridResolution * bk_aspect(),
                              gridResolution);
            vec2 guv = (floor(uv * cells) + 0.5) / cells;
            g = textureLod(fxb, guv, 0.0).r;
        }
        g = clamp((g - saliencyThreshold)
                  / max(1.0 - saliencyThreshold, 0.05), 0.0, 1.0);
        vec3 heat = bk_colormap(g, colormap);
        int so = int(floor(saliencyOutput + 0.5));
        if (so == 0) rgb = mix(orig.rgb, heat, overlayOpacity);
        else if (so == 1) rgb = heat;
        else if (so == 2) rgb = vec3(g);
        else rgb = orig.rgb * smoothstep(0.08, 0.55, g);
        if (so == 1 || so == 2) alpha = 1.0;
    } else {
        float cols = clamp(imageSize / 95.0, 4.0, 14.0);
        if (modelSize > 1.5) cols *= 1.3;
        else if (modelSize < 0.5) cols *= 0.85;
        if (md == 4) cols *= 0.8;
        float rows = max(cols / bk_aspect(), 3.0);
        vec2 grid = vec2(cols, rows);
        vec2 cellId = floor(uv * grid);
        vec2 cellCentre = (cellId + 0.5) / grid;
        vec2 cellUvSize = 1.0 / grid;
        float thresh = confidenceThreshold * 0.01;
        float skinBoost = md == 4 ? 1.0 : 0.0;
        vec2 blobCentre; vec2 sigma; float angle; float peak; float mass;
        vs_fit(cellCentre, cellUvSize * 1.7, thresh, skinBoost,
               blobCentre, sigma, angle, peak, mass);
        if (enableTracking > 0.5)
            blobCentre = mix(blobCentre, cellCentre, 0.18);
        blobCentre = clamp(blobCentre,
                           cellCentre - cellUvSize * 0.42,
                           cellCentre + cellUvSize * 0.42);
        float conf = clamp(peak * 0.72 + clamp(mass * 2.6, 0.0, 1.0) * 0.38,
                           0.0, 1.0);
        if (md == 1) conf *= 0.92;
        float jitter = enableTracking > 0.5 ? 0.004 : 0.02;
        conf = clamp(conf + (fx_hash(cellId * 1.37
                     + float(seed) * 0.01) - 0.5) * jitter, 0.0, 1.0);
        // NMS against neighbour peaks.
        float nPeak = 0.0;
        nPeak = max(nPeak, textureLod(fxb,
            cellCentre + vec2(cellUvSize.x, 0.0), 0.0).r);
        nPeak = max(nPeak, textureLod(fxb,
            cellCentre - vec2(cellUvSize.x, 0.0), 0.0).r);
        nPeak = max(nPeak, textureLod(fxb,
            cellCentre + vec2(0.0, cellUvSize.y), 0.0).r);
        nPeak = max(nPeak, textureLod(fxb,
            cellCentre - vec2(0.0, cellUvSize.y), 0.0).r);
        float rank = fx_hash(cellId * 2.91 + 4.7);
        float activeK = step(thresh, conf)
            * step(rank, clamp(maxDetections / 60.0, 0.05, 1.0));
        if (peak < nPeak - overlapTolerance * 0.16) activeK = 0.0;
        vec3 boxCol = vs_palette_color(
            fx_hash(cellId + float(seed) * 0.01));
        vec2 cellPx = aurea.region.zw / grid;
        vec2 centrePx = fx_px(blobCentre);
        vec2 halfPx = clamp(sigma * aurea.region.zw * 2.3,
                            cellPx * 0.22, cellPx * 0.68);
        if (md == 4) halfPx = clamp(halfPx * vec2(0.82, 1.05),
                                    cellPx * 0.2, cellPx * 0.95);
        vec2 localPx = fx_px(uv) - centrePx;
        float corner = min(boxCornerRadius, min(halfPx.x, halfPx.y));
        vec2 q = abs(localPx) - (halfPx - vec2(corner));
        float boxSdf = length(max(q, vec2(0.0)))
                     + min(max(q.x, q.y), 0.0) - corner;
        float lw = max(lineWidth, 0.5);
        float border = (1.0 - smoothstep(lw * 0.5, lw * 0.5 + 1.5,
                                         abs(boxSdf))) * activeK;
        int bs = int(floor(boxStyle + 0.5));
        if (bs == 1) {
            vec2 nd = abs(localPx) / max(halfPx, vec2(1.0));
            border *= smoothstep(0.55, 0.8, max(nd.x, nd.y));
        } else if (bs == 2) {
            border *= step(0.45, fract((uv.x + uv.y)
                                       * aurea.region.z * 0.035));
        }
        float inside = step(boxSdf, 0.0) * activeK;
        if (pixelate > 0.5 && inside > 0.5) {
            vec2 cells = aurea.region.zw / max(pixelate, 1.0);
            vec2 puv = (floor(uv * cells) + 0.5) / cells;
            rgb = fx_straight(fx_src(puv)).rgb;
        }
        int rm = int(floor(renderMode + 0.5));
        if (rm == 1) { rgb = vec3(0.0); alpha = 1.0; }
        else if (rm == 2) { rgb = vec3(0.0); alpha = 0.0; }
        if (md == 2) {
            // Pose skeleton along the blob's principal axis.
            vec2 axis = vec2(cos(angle), sin(angle));
            if (abs(axis.y) < 0.35) axis = normalize(
                vec2(axis.x * 0.4, axis.y >= 0.0 ? 1.0 : -1.0));
            vec2 perp = vec2(-axis.y, axis.x);
            float major = max(length(sigma * aurea.region.zw), 12.0);
            vec2 nodes[7];
            nodes[0] = centrePx - axis * major * 1.5;
            nodes[1] = centrePx - axis * major * 0.8;
            nodes[2] = centrePx - axis * major * 0.1;
            nodes[3] = centrePx + axis * major * 0.7;
            nodes[4] = nodes[1] + perp * major * 0.85
                     + axis * major * 0.35;
            nodes[5] = nodes[1] - perp * major * 0.85
                     + axis * major * 0.35;
            nodes[6] = centrePx + axis * major * 1.45
                     + perp * major * 0.3;
            vec2 pPx = fx_px(uv);
            float skel = 0.0;
            skel = max(skel, vs_seg(pPx, nodes[0], nodes[1], lw));
            skel = max(skel, vs_seg(pPx, nodes[1], nodes[2], lw));
            skel = max(skel, vs_seg(pPx, nodes[2], nodes[3], lw));
            skel = max(skel, vs_seg(pPx, nodes[3], nodes[6], lw));
            if (networkConnections >= 2.0) {
                skel = max(skel, vs_seg(pPx, nodes[1], nodes[4], lw));
                skel = max(skel, vs_seg(pPx, nodes[1], nodes[5], lw));
            }
            float node = 0.0;
            for (int i = 0; i < 7; ++i) {
                if (i >= 4 && networkConnections < 2.0) continue;
                node = max(node, 1.0 - smoothstep(3.0, 5.0,
                                                  length(pPx - nodes[i])));
            }
            skel *= activeK; node *= activeK;
            rgb = mix(rgb, boxCol, clamp(skel, 0.0, 1.0) * 0.85);
            rgb = mix(rgb, vec3(1.0), node);
            alpha = max(alpha, max(node, skel));
        } else if (md == 4) {
            vec2 oval = localPx / max(halfPx, vec2(1.0));
            float ring = (1.0 - smoothstep(0.05, 0.11,
                          abs(length(oval) - 0.92))) * activeK;
            rgb = mix(rgb, boxCol, ring);
            rgb = mix(rgb, boxCol, inside * fillOpacity * 0.01);
            alpha = max(alpha, max(ring, inside * fillOpacity * 0.01));
        } else {
            if (showBoxes > 0.5) {
                rgb = mix(rgb, boxCol, inside * fillOpacity * 0.01);
                rgb = mix(rgb, boxCol, border);
                alpha = max(alpha, max(border,
                                       inside * fillOpacity * 0.01));
            }
            if (networkLines > 0.5 && activeK > 0.5) {
                vec2 pPx = fx_px(uv);
                float net = 0.0;
                vec2 offs[4];
                offs[0] = vec2(cellUvSize.x, 0.0);
                offs[1] = vec2(0.0, cellUvSize.y);
                offs[2] = vec2(cellUvSize.x, cellUvSize.y);
                offs[3] = vec2(-cellUvSize.x, cellUvSize.y);
                for (int i = 0; i < 4; ++i) {
                    if (float(i) >= networkConnections) break;
                    vec2 nc; vec2 ns; float na; float npk; float nm;
                    vs_fit(cellCentre + offs[i], cellUvSize * 1.2,
                           thresh, skinBoost, nc, ns, na, npk, nm);
                    if (npk < thresh) continue;
                    vec2 target = fx_px(nc);
                    float d;
                    if (networkType > 0.5) {
                        vec2 mid = (centrePx + target) * 0.5
                                 + vec2(0.0, -cellPx.y * 0.22);
                        d = min(bk_seg_dist(pPx, centrePx, mid),
                                bk_seg_dist(pPx, mid, target));
                    } else {
                        d = bk_seg_dist(pPx, centrePx, target);
                    }
                    net = max(net, 1.0 - smoothstep(
                        lw * 0.5, lw * 0.5 + 1.5, d));
                }
                rgb = mix(rgb, boxCol, net * 0.8);
                alpha = max(alpha, net * 0.8);
            }
            if (showLabels > 0.5 && activeK > 0.5) {
                float labelH = fontSize * 1.15;
                vec2 lp = localPx + halfPx;
                float labelW = halfPx.x * 2.0 * (0.38 + 0.45 * conf);
                float inLabel = step(0.0, lp.x) * step(lp.x, labelW)
                              * step(0.0, lp.y) * step(lp.y, labelH);
                rgb = mix(rgb, boxCol, inLabel * textBgOpacity * 0.01);
                float tickRow = step(labelH * 0.32, lp.y)
                              * step(lp.y, labelH * 0.68);
                float tick = step(0.35, fract(lp.x
                    / max(fontSize * 0.42, 2.0)
                    + fx_hash(cellId + floor(lp.x
                        / max(fontSize * 0.42, 2.0))) * 0.4));
                float textMask = inLabel * tickRow * tick
                               * step(lp.x, labelW * 0.92);
                rgb = mix(rgb, vec3(0.02), textMask * 0.9);
                alpha = max(alpha, inLabel * textBgOpacity * 0.01);
                if (showConfidence > 0.5) {
                    float barY = labelH + 3.0;
                    float inBar = step(0.0, lp.x)
                        * step(lp.x, halfPx.x * 2.0 * conf)
                        * step(barY, lp.y) * step(lp.y, barY + 4.0);
                    float pctTicks = showPercentage > 0.5
                        ? step(0.4, fract(lp.x / 7.0)) : 1.0;
                    rgb = mix(rgb, boxCol, inBar * pctTicks);
                    alpha = max(alpha, inBar);
                }
            }
        }
        if (md == 5) {
            float capH = fontSize * 2.1 * captionAmount * 0.01;
            vec2 pPx = fx_px(uv);
            float inCap = step(aurea.region.w - capH - 18.0, pPx.y)
                        * step(pPx.y, aurea.region.w - 18.0)
                        * step(18.0, pPx.x)
                        * step(pPx.x, aurea.region.z * 0.78);
            rgb = mix(rgb, vec3(0.0), inCap * textBgOpacity * 0.01);
            float line = floor((pPx.y
                - (aurea.region.w - capH - 18.0))
                / max(fontSize * 0.95, 4.0));
            float tick = step(0.32, fract(pPx.x
                / max(fontSize * 0.45, 2.0)
                + fx_hash(vec2(line, 5.0)) * 0.5));
            float rowF = fract((pPx.y
                - (aurea.region.w - capH - 18.0))
                / max(fontSize * 0.95, 4.0));
            float rowMask = step(0.25, rowF) * step(rowF, 0.72);
            rgb = mix(rgb, vec3(0.92), inCap * tick * rowMask);
            alpha = max(alpha, inCap);
        }
    }
    float scan = sin(fx_px(uv).y * 3.14159) * 0.5 + 0.5;
    rgb *= 1.0 - scan * scanlineAmount * 0.004;
    rgb += vec3(field.r) * hudGlow * 0.0022
         * smoothstep(0.3, 0.9, field.r);
    float pulse = 0.97 + 0.03 * sin(hudT * 2.4);
    rgb *= mix(1.0, pulse, clamp(hudGlow * 0.01, 0.0, 1.0));
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, alpha);
}
"""

KUWAHARA = r"""
vec3 cv_kuwahara(sampler2D tex, vec2 uv, vec3 centre, float r,
                 float orient, float stretch) {
    // Generalised Kuwahara: 8 sectors x 3 taps, per-sector variance,
    // soft inverse-variance weighting, sectors stretched along the
    // edge tangent so strokes follow form.
    vec3 sum = vec3(0.0); float wsum = 0.0;
    vec2 along = vec2(cos(orient), sin(orient));
    for (int i = 0; i < 8; ++i) {
        float a = float(i) * 0.78539816;
        vec2 dir = vec2(cos(a), sin(a));
        float align = abs(dot(dir, along));
        float rr = r * mix(1.0, stretch, align)
                 * mix(1.0, 0.6, (1.0 - align)
                                 * clamp(stretch - 1.0, 0.0, 1.0));
        vec3 s1 = fx_straight(textureLod(tex,
                      uv + fx_uv(dir * rr * 0.38), 0.0)).rgb;
        vec3 s2 = fx_straight(textureLod(tex,
                      uv + fx_uv(dir * rr * 0.72), 0.0)).rgb;
        vec3 s3 = fx_straight(textureLod(tex,
                      uv + fx_uv(dir * rr), 0.0)).rgb;
        vec3 mean = (s1 + s2 + s3) / 3.0;
        float variance = (dot(s1 - mean, s1 - mean)
                   + dot(s2 - mean, s2 - mean)
                   + dot(s3 - mean, s3 - mean)) / 3.0
                  + dot(mean - centre, mean - centre) * 0.35;
        float w = 1.0 / (1.0 + variance * 260.0);
        w *= w;
        sum += mean * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
"""

# ------------------------------------------------------------ Concept Buddy
CB_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    float sizeK = modelSize < 0.5 ? 0.8
                : (modelSize < 1.5 ? 1.0 : 1.35);
    return bk_bilateral_src(uv, brushSize * 1.2 * sizeK, 28, 13.0);
}
"""
CB_PASS2 = r"""
vec4 aurea_main(vec2 uv) { return fx_blur_src(uv, 42.0, 28); }
"""
SUBJECT_PASS = r"""
vec4 aurea_main(vec2 uv) { return cv_subject_field(uv); }
"""
SUBJECT_PROP = r"""
vec4 aurea_main(vec2 uv) {
    return cv_subject_propagate(uv, fxc, 26.0, 1.9);
}
"""

CB_FINAL = KUWAHARA + r"""
vec4 v3_core(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 wide = fx_straight(textureLod(fxb, uv, 0.0));
    vec4 field = textureLod(fxd, uv, 0.0);
    float matte = field.r; float depth = field.g; float sal = field.b;
    int wf = int(floor(workflowMode + 0.5));
    float seedVal = generationSeed < -0.5
        ? floor(aurea.time.y) : generationSeed;
    float animT = (realtimeAnimate > 0.5 || wf == 3)
        ? aurea.time.x * animationSpeed : 0.0;
    vec2 wuv = uv;
    if (wf == 3) {
        wuv.x += sin(animT * 1.7 + uv.y * 5.0) * loopAmount * 0.00045;
        wuv.y += cos(animT * 1.3 + uv.x * 4.0) * loopAmount * 0.0003;
    }
    float e = max(edgeWidth, 1.0);
    float hl = fx_luma(fx_straight(textureLod(fxa,
               wuv + fx_uv(vec2(-e, 0.0)), 0.0)).rgb);
    float hr = fx_luma(fx_straight(textureLod(fxa,
               wuv + fx_uv(vec2(e, 0.0)), 0.0)).rgb);
    float hu = fx_luma(fx_straight(textureLod(fxa,
               wuv + fx_uv(vec2(0.0, -e)), 0.0)).rgb);
    float hd = fx_luma(fx_straight(textureLod(fxa,
               wuv + fx_uv(vec2(0.0, e)), 0.0)).rgb);
    vec2 grad = vec2(hr - hl, hd - hu);
    float edge = clamp(length(grad) * 4.5, 0.0, 1.0);
    float orient = atan(grad.y, grad.x) + 1.5707963;
    vec3 painted = cv_kuwahara(fxa, wuv, blurred.rgb,
                               max(brushSize, 1.0), orient,
                               1.0 + brushStretch * 0.022);
    float paintK = painterlyAmount * 0.01
                 * mix(1.15, 0.55, structurePreserve * 0.01);
    // Subject stays readable, background paints harder (matte /
    // environment / character workflows); packshot stays cleaner.
    if (wf == 1) paintK *= mix(0.85, 0.4, matte);
    else if (wf == 0 || wf == 4 || wf == 5)
        paintK *= mix(1.3, 0.72, matte);
    vec3 rgb = mix(blurred.rgb, painted, clamp(paintK, 0.0, 1.0));
    // Palette quantisation in Lab: luma bands + soft a/b snapping.
    float bands = max(paletteBands, 2.0);
    vec3 lab = cv_lab(rgb);
    float qL = (floor(lab.x * bands) + 0.5) / bands;
    lab.x = mix(lab.x, qL, paletteAmount * 0.01);
    float qAB = max(bands * 0.9, 3.0);
    vec2 abQ = (floor(lab.yz * qAB + 0.5)) / qAB;
    lab.yz = mix(lab.yz, abQ, paletteAmount * 0.005);
    rgb = max(cv_lab2rgb(lab), vec3(0.0));
    float lum2 = clamp(fx_luma(rgb), 0.0, 1.0);
    vec3 tri = mix(shadowColor.rgb, midtoneColor.rgb,
                   smoothstep(0.05, 0.55, lum2));
    tri = mix(tri, highlightColor.rgb, smoothstep(0.5, 0.95, lum2));
    rgb = mix(rgb, tri * (0.3 + lum2 * 1.25),
              triToneAmount * 0.006
              * clamp(promptStrength * 0.01, 0.0, 1.8));
    int ps = int(floor(promptStyle + 0.5));
    float pSat = 1.08; float pHue = 0.0; float pFlat = 0.25;
    float pLift = 0.0; float pContrast = 1.06;
    vec3 pShadow = vec3(0.03, 0.07, 0.11);
    vec3 pHigh = vec3(1.0, 0.78, 0.52);
    if (ps == 1) { pSat = 1.32; pFlat = 0.85; pContrast = 1.12;
                   pShadow = vec3(0.10, 0.12, 0.34);
                   pHigh = vec3(1.0, 0.93, 0.86); }
    else if (ps == 2) { pSat = 1.20; pHue = 0.018; pFlat = 0.55;
                        pShadow = vec3(0.11, 0.07, 0.04);
                        pHigh = vec3(0.99, 0.86, 0.62); }
    else if (ps == 3) { pSat = 1.48; pHue = -0.045; pFlat = 0.5;
                         pContrast = 1.18;
                         pShadow = vec3(0.02, 0.05, 0.20);
                         pHigh = vec3(1.0, 0.36, 0.86); }
    else if (ps == 4) { pSat = 0.88; pFlat = 0.65; pLift = 0.10;
                         pContrast = 0.92;
                         pShadow = vec3(0.34, 0.40, 0.52);
                         pHigh = vec3(0.99, 0.97, 0.91); }
    else if (ps == 5) { pSat = 1.24; pHue = 0.028; pFlat = 0.6;
                         pShadow = vec3(0.06, 0.11, 0.17);
                         pHigh = vec3(1.0, 0.79, 0.45); }
    else if (ps == 6) { pSat = 1.34; pFlat = 0.92; pContrast = 1.16;
                         pShadow = vec3(0.03, 0.03, 0.07);
                         pHigh = vec3(1.0, 0.96, 0.81); }
    else if (ps == 7) { pSat = 1.26; pHue = 0.04; pFlat = 0.58;
                         pShadow = vec3(0.17, 0.08, 0.10);
                         pHigh = vec3(1.0, 0.73, 0.32); }
    else if (ps == 8) { pSat = 0.58; pFlat = 0.55; pContrast = 1.14;
                         pShadow = vec3(0.015, 0.025, 0.045);
                         pHigh = vec3(0.74, 0.77, 0.85); }
    else if (ps == 9) { pSat = 0.82; pFlat = 0.68; pLift = 0.14;
                         pContrast = 0.88;
                         pShadow = vec3(0.40, 0.36, 0.50);
                         pHigh = vec3(1.0, 0.89, 0.93); }
    float pK = clamp(promptStrength * 0.01, 0.0, 1.6);
    vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
    hsv.x = fract(hsv.x + pHue * pK
                  + (ps == 3 ? sin(animT * 0.7) * 0.02
                               * loopAmount * 0.01 : 0.0));
    hsv.y = clamp(hsv.y * mix(1.0, pSat, clamp(pK, 0.0, 1.0)),
                  0.0, 1.0);
    rgb = fx_lin(fx_hsv2rgb(hsv));
    float pLum = clamp(fx_luma(rgb), 0.0, 1.0);
    vec3 split = mix(fx_lin(pShadow), fx_lin(pHigh),
                     pow(pLum, 0.62)) * (0.22 + pLum * 1.2);
    rgb = mix(rgb, split, pFlat * 0.34 * pK);
    rgb = (rgb - 0.18) * mix(1.0, pContrast, clamp(pK, 0.0, 1.0))
        + 0.18 + pLift * pK * 0.12;
    rgb = max(rgb, vec3(0.0));
    vec2 tang2 = vec2(cos(orient), sin(orient));
    vec2 norm2 = vec2(-tang2.y, tang2.x);
    vec2 np = vec2(dot(fx_px(uv), tang2) * 0.018,
                   dot(fx_px(uv), norm2) * 0.09)
            + seedVal * 0.613 + animT * 0.9;
    float detailNoise = fx_fbm(np, 4);
    rgb *= 1.0 + (detailNoise - 0.5) * detailAmount * 0.008
           * (0.35 + edge + sal * 0.5);
    // Atmosphere by pseudo-depth, stronger off-subject.
    rgb = mix(rgb, atmosphereColor.rgb,
              clamp((1.0 - depth) * washAmount * 0.008
                    * mix(1.25, 0.45, matte), 0.0, 0.8));
    float hatchLine = sin((fx_px(uv).x + fx_px(uv).y) * 6.2831
                          / max(hatchSpacing, 1.0)) * 0.5 + 0.5;
    float hatchK = hatchAmount * 0.01 * (1.0 - lum2)
                 * (wf == 2 ? 1.5 : 0.8);
    rgb *= 1.0 - smoothstep(0.72, 0.95, hatchLine) * hatchK * 0.55;
    float matteEdge = matte * (1.0 - matte) * 4.0;
    float inkK = inkAmount * 0.01 * (wf == 2 || wf == 5 ? 1.45 : 1.0);
    rgb = mix(rgb, inkColor.rgb,
              clamp(edge * inkK + matteEdge * inkK * 0.35, 0.0, 0.92));
    if (wf == 5)  // character rim from the matte edge
        rgb += atmosphereColor.rgb * matteEdge * glowAmount * 0.012;
    float paperNoise = fx_noise(fx_px(uv) * 0.35 + seedVal);
    vec3 paper = paperColor.rgb * (0.92 + paperNoise * 0.14);
    float paperK = paperAmount * 0.01 * (wf == 2 ? 1.5 : 0.75);
    rgb = mix(rgb, paper * (0.35 + lum2 * 1.1),
              clamp(paperK * (0.35 + (1.0 - lum2) * 0.65), 0.0, 0.85));
    if (wf == 2) rgb = mix(paper, rgb, clamp(0.25 + lum2 * 0.95, 0.0, 1.0));
    rgb += wide.rgb * glowAmount * 0.004
         * smoothstep(0.35, 0.9, fx_luma(wide.rgb));
    float alpha = orig.a;
    float backdropK = backdropAmount * 0.01 * (wf == 1 ? 1.0 : 0.55);
    if (backdropK > 0.01) {
        vec3 backdrop = backdropColor.rgb * (1.12 - uv.y * 0.45);
        float floorLine = smoothstep(0.78, 0.80, uv.y);
        // Contact shadow shaped by the subject matte itself,
        // cast down and softened.
        float shadow = 0.0;
        for (int i = 0; i < 8; ++i) {
            float a = float(i) * 0.78539816;
            shadow += textureLod(fxd, uv + fx_uv(
                vec2(cos(a) * 14.0, sin(a) * 6.0 - 26.0)), 0.0).r;
        }
        shadow *= 0.125 * smoothstep(0.55, 0.9, uv.y);
        backdrop *= 1.0 - shadow * floorShadow * 0.011
                  - floorLine * 0.08;
        rgb = mix(rgb, backdrop, backdropK * (1.0 - matte));
        alpha = mix(alpha, 1.0, backdropK);
    }
    rgb = mix(orig.rgb, rgb, clamp(creativity * 0.01, 0.0, 1.0));
    if (splitCompare > 0.5 && uv.x > splitPosition * 0.01)
        rgb = orig.rgb;
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, alpha);
}
"""

# ---------------------------------------------------------------- Diffusae
DF_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    return bk_bilateral_src(uv, brushSize * 1.15, 28, 14.0);
}
"""
DF_FINAL = KUWAHARA + r"""
void df_style(float style, out float hue, out float sat,
              out vec3 shadowTint, out vec3 highTint, out float flatAmt) {
    int s = int(floor(style + 0.5));
    hue = 0.0; sat = 1.08; flatAmt = 0.4;
    shadowTint = vec3(0.03, 0.07, 0.11);
    highTint = vec3(1.0, 0.78, 0.52);
    if (s == 1) { sat = 1.28; flatAmt = 0.85;
                  shadowTint = vec3(0.10, 0.12, 0.34);
                  highTint = vec3(1.0, 0.93, 0.86); }
    else if (s == 2) { hue = 6.0; sat = 1.18; flatAmt = 0.65;
                       shadowTint = vec3(0.11, 0.07, 0.04);
                       highTint = vec3(0.99, 0.86, 0.62); }
    else if (s == 3) { hue = -18.0; sat = 1.45; flatAmt = 0.55;
                       shadowTint = vec3(0.02, 0.05, 0.20);
                       highTint = vec3(1.0, 0.36, 0.86); }
    else if (s == 4) { sat = 0.92; flatAmt = 0.7;
                       shadowTint = vec3(0.34, 0.40, 0.52);
                       highTint = vec3(0.99, 0.97, 0.91); }
    else if (s == 5) { hue = 10.0; sat = 1.22; flatAmt = 0.6;
                       shadowTint = vec3(0.06, 0.11, 0.17);
                       highTint = vec3(1.0, 0.79, 0.45); }
    else if (s == 6) { sat = 1.3; flatAmt = 0.9;
                       shadowTint = vec3(0.03, 0.03, 0.07);
                       highTint = vec3(1.0, 0.96, 0.81); }
    else if (s == 7) { hue = 14.0; sat = 1.25; flatAmt = 0.62;
                       shadowTint = vec3(0.17, 0.08, 0.10);
                       highTint = vec3(1.0, 0.73, 0.32); }
    else if (s == 8) { sat = 0.62; flatAmt = 0.58;
                       shadowTint = vec3(0.015, 0.025, 0.045);
                       highTint = vec3(0.74, 0.77, 0.85); }
    else if (s == 9) { sat = 0.85; flatAmt = 0.66;
                       shadowTint = vec3(0.38, 0.34, 0.48);
                       highTint = vec3(1.0, 0.88, 0.92); }
    shadowTint = fx_lin(shadowTint);
    highTint = fx_lin(highTint);
}
vec4 v3_core(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 wide = fx_straight(textureLod(fxb, uv, 0.0));
    vec4 field = textureLod(fxd, uv, 0.0);
    float matte = field.r; float depth = field.g; float sal = field.b;
    int mdl = int(floor(model + 0.5));
    float steps = qualitySteps < 0.5 ? 14.0
        : (qualitySteps < 1.5 ? 22.0
        : (qualitySteps < 2.5 ? 32.0 : customSteps));
    float stepK = clamp(steps / 22.0, 0.5, 1.6);
    vec2 auv = uv;
    float block = internalRenderSize < 0.5 ? 0.0
        : (internalRenderSize < 1.5 ? 512.0
        : (internalRenderSize < 2.5 ? 768.0
        : (internalRenderSize < 3.5 ? 1024.0
        : (internalRenderSize < 4.5 ? 1536.0 : 0.0))));
    if (block > 1.0) {
        vec2 cells = vec2(block * bk_aspect(), block);
        if (resizeMethod > 2.5) cells = vec2(block, block / bk_aspect());
        else if (resizeMethod > 0.5 && resizeMethod < 1.5)
            cells = vec2(block, block);
        auv = (floor(uv * cells) + 0.5) / cells;
    }
    float ge = max(brushSize * 0.5, 1.5);
    float gl = fx_luma(fx_straight(textureLod(fxa,
               auv + fx_uv(vec2(-ge, 0.0)), 0.0)).rgb);
    float gr = fx_luma(fx_straight(textureLod(fxa,
               auv + fx_uv(vec2(ge, 0.0)), 0.0)).rgb);
    float gu = fx_luma(fx_straight(textureLod(fxa,
               auv + fx_uv(vec2(0.0, -ge)), 0.0)).rgb);
    float gd = fx_luma(fx_straight(textureLod(fxa,
               auv + fx_uv(vec2(0.0, ge)), 0.0)).rgb);
    vec2 ggrad = vec2(gr - gl, gd - gu);
    float gmag = length(ggrad);
    float orient = atan(ggrad.y, ggrad.x) + 1.5707963;
    vec3 base = cv_kuwahara(fxa, auv, blurred.rgb,
                            max(brushSize, 1.0), orient, 1.7);
    float abstractK = abstractionAmount * 0.01 * stepK;
    if (mdl == 5) abstractK *= clamp(1.6 - imageGuidance * 0.45, 0.25, 1.2);
    if (mdl == 0 || mdl == 1) abstractK *= 0.88;
    if (mdl == 10) abstractK *= 1.08;
    abstractK *= mix(1.2, 0.8, matte);  // subject redrawn less
    vec3 rgb = mix(blurred.rgb, base, clamp(abstractK, 0.0, 1.0));
    float bands = max(paletteBands, 2.0);
    vec3 lab = cv_lab(rgb);
    float qL = (floor(lab.x * bands) + 0.5) / bands;
    lab.x = mix(lab.x, qL, paletteAmount * 0.01);
    float qAB = max(bands * 0.9, 3.0);
    lab.yz = mix(lab.yz, floor(lab.yz * qAB + 0.5) / qAB,
                 paletteAmount * 0.005);
    rgb = max(cv_lab2rgb(lab), vec3(0.0));
    float hue1; float sat1; vec3 sh1; vec3 hi1; float flat1;
    float hue2; float sat2; vec3 sh2; vec3 hi2; float flat2;
    df_style(promptStyle, hue1, sat1, sh1, hi1, flat1);
    df_style(promptStyle2, hue2, sat2, sh2, hi2, flat2);
    float w2 = promptStrength2 / max(promptStrength + promptStrength2, 1.0);
    float styleHue = mix(hue1, hue2, w2) + styleHueShift;
    float styleSat = mix(sat1, sat2, w2) * styleSaturation * 0.01;
    vec3 shadowTint = mix(sh1, sh2, w2);
    vec3 highTint = mix(hi1, hi2, w2);
    float flatK = mix(flat1, flat2, w2);
    float guideK = clamp(guidanceScale / 7.5, 0.15, 2.4);
    float lum2 = clamp(fx_luma(rgb), 0.0, 1.0);
    vec3 tinted = mix(shadowTint, highTint, pow(lum2, 0.6))
                * (0.25 + lum2 * 1.15);
    rgb = mix(rgb, tinted, flatK * 0.34 * guideK
              * clamp(promptStrength * 0.01, 0.0, 1.6));
    vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
    hsv.x = fract(hsv.x + styleHue / 360.0);
    hsv.y = clamp(hsv.y * styleSat, 0.0, 1.0);
    rgb = fx_lin(fx_hsv2rgb(hsv));
    float seedVal = generationSeed < -0.5
        ? floor(aurea.time.y) : generationSeed;
    float timeK = animateDetail > 0.5
        ? aurea.time.x * (1.0 - temporalAmount * 0.008) : 0.0;
    vec2 gpx = fx_px(uv);
    vec2 gnorm = gmag > 0.001 ? ggrad / gmag : vec2(1.0, 0.0);
    vec2 gtang = vec2(-gnorm.y, gnorm.x);
    vec2 strokeP = vec2(dot(gpx, gtang) * 0.016,
                        dot(gpx, gnorm) * 0.085);
    vec2 np = mix(gpx * 0.045, strokeP, clamp(gmag * 7.0, 0.25, 0.92))
            + seedVal * 0.731 + timeK * 1.7;
    float detailNoise;
    if (scheduler > 0.5 && scheduler < 1.5) detailNoise = fx_fbm(np * 1.6, 4);
    else if (scheduler > 1.5 && scheduler < 2.5) detailNoise = fx_noise(np * 3.0);
    else if (scheduler > 2.5 && scheduler < 3.5) detailNoise = fx_fbm(np * 0.8, 3);
    else if (scheduler > 3.5 && scheduler < 4.5) detailNoise = fx_hash(floor(np * 6.0));
    else if (scheduler > 4.5) detailNoise = fx_fbm(np * 2.4, 5);
    else detailNoise = fx_fbm(np, 4);
    if (temporalAmount > 1.0) {
        vec4 hist = fx_straight(textureLod(aurea_history, uv, 0.0));
        if (hist.a > 0.01) {
            float similar = exp(-length(hist.rgb - orig.rgb) * 5.0);
            detailNoise = mix(detailNoise, 0.5,
                              similar * temporalAmount * 0.004);
        }
    }
    // Canny-style edge: gradient magnitude with non-maximum
    // suppression along the gradient direction.
    float gPlus = abs(fx_luma(fx_straight(textureLod(fxa,
        uv + fx_uv(gnorm * ge), 0.0)).rgb)
        - fx_luma(fx_straight(textureLod(fxa,
        uv + fx_uv(gnorm * ge * 2.0), 0.0)).rgb));
    float gMinus = abs(fx_luma(fx_straight(textureLod(fxa,
        uv - fx_uv(gnorm * ge), 0.0)).rgb)
        - fx_luma(fx_straight(textureLod(fxa,
        uv - fx_uv(gnorm * ge * 2.0), 0.0)).rgb));
    float edge = clamp(gmag * 5.2, 0.0, 1.0);
    float nms = smoothstep(0.6, 1.0,
        gmag / max(max(gPlus, gMinus) * 2.0, 1e-5));
    edge *= mix(0.55, 1.0, nms);
    float guideWindow = smoothstep(guidanceStart * 0.01,
                                   guidanceStart * 0.01 + 0.25, lum2)
        * (1.0 - smoothstep(guidanceEnd * 0.01 - 0.25,
                            guidanceEnd * 0.01, lum2)
                 * step(guidanceEnd, 99.0));
    float negK = guidanceScale > 1.0
        ? 1.0 - negativeStrength * 0.004 : 1.0;
    rgb *= 1.0 + (detailNoise - 0.5) * detailSynthesis * 0.01 * stepK
           * guideWindow * negK * (0.3 + edge * 0.9 + sal * 0.55);
    float depthK = depthShading * 0.01 * (mdl == 4 ? 1.8 : 0.7);
    rgb *= 0.82 + depth * 0.36 * depthK + (1.0 - depthK) * 0.18;
    if (mdl == 6) {
        float pat = sin((uv.x * bk_aspect() + uv.y)
                        * illusionScale * 6.2831) * 0.5 + 0.5;
        float layoutVal = clamp(fx_luma(wide.rgb) * 1.6, 0.0, 1.0);
        float ill = mix(pat, layoutVal,
                        clamp(controlNetStrength * 0.005, 0.0, 1.0));
        rgb = mix(rgb, rgb * (0.55 + ill * 0.9),
                  0.55 * (1.0 - matte * 0.55));
        rgb = mix(rgb, orig.rgb, matte * 0.22);
    }
    if (mdl == 7) {
        float hatch = sin((fx_px(uv).x + fx_px(uv).y) * 0.55
                          + detailNoise * 6.0) * 0.5 + 0.5;
        rgb *= 1.0 - (1.0 - hatch) * scribbleAmount * 0.006
               * (1.0 - lum2) * (0.5 + edge);
    }
    float lineK = edgeLines * 0.01 * (mdl == 8 ? 1.9 : 1.0)
                * clamp(controlNetStrength * 0.008, 0.3, 1.6);
    rgb = mix(rgb, edgeColor.rgb, clamp(edge * lineK, 0.0, 0.92));
    rgb += wide.rgb * glowAmount * 0.004
         * smoothstep(0.35, 0.9, fx_luma(wide.rgb));
    float strengthK = strength * 0.01;
    if (mdl == 5) strengthK *= clamp(1.5 - imageGuidance * 0.35, 0.4, 1.2);
    if (mdl == 9) strengthK *= 0.92;
    rgb = mix(orig.rgb, rgb, clamp(strengthK, 0.0, 1.0));
    if (splitCompare > 0.5 && uv.x > splitPosition * 0.01)
        rgb = orig.rgb;
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, orig.a);
}
"""

# --------------------------------------------------------------- AI Relight
RL_PASS1 = r"""
int rl_taps() {
    int q = int(floor(quality + 0.5));
    if (q <= 1) return 16;
    if (q <= 3) return 28;
    if (q <= 5) return 40;
    return 52;
}
vec4 aurea_main(vec2 uv) {
    float detailScale = quality > 7.5
        ? clamp(customResolution / 768.0, 0.5, 2.0) : 1.0;
    return bk_bilateral_src(uv, normalDetail * 2.2 * detailScale,
                            rl_taps(), 18.0);
}
"""

RL_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 subj = cv_subject_field(uv);
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    float lum = clamp(fx_luma(orig.rgb), 0.0, 1.0);
    float blum = clamp(fx_luma(blurred.rgb), 0.0, 1.0);
    float detail = clamp(abs(lum - blum) * 5.0, 0.0, 1.0);
    float sat = clamp(length(orig.rgb - vec3(lum)) * 2.2, 0.0, 1.0);
    vec2 rp = (uv - vec2(0.5)) * vec2(cv_aspect(), 1.0);
    float radial = exp(-dot(rp, rp) * 2.2);
    int src = int(floor(depthSource + 0.5));
    float depth = subj.g;
    if (src == 1) depth = lum;
    else if (src == 2) depth = clamp(blum * 0.55 + detail * 0.6, 0.0, 1.0);
    else if (src == 3) depth = radial;
    else if (src == 4) depth = clamp(uv.y, 0.0, 1.0);
    else if (src == 5) depth = sat;
    else if (src == 6) depth = orig.a;
    if (modelType > 2.5) depth = floor(depth * 24.0 + 0.5) / 24.0;
    if (temporalEnable > 0.5) {
        float steady = clamp((temporalFrames - 2.0) / 8.0, 0.0, 1.0);
        depth = mix(depth, subj.r * 0.7 + uv.y * 0.2, steady * 0.6);
    }
    if (invertDepth > 0.5) depth = 1.0 - depth;
    return vec4(subj.r, depth, subj.b, 1.0);
}
"""

RL_PASS3 = r"""
vec4 aurea_main(vec2 uv) {
    return cv_subject_propagate(uv, fxb, 22.0, 1.2);
}
"""

RL_FINAL = r"""
float rl_depth(vec2 uv) { return textureLod(fxc, uv, 0.0).g; }
vec3 rl_normal(vec2 uv, vec4 orig) {
    float e = max(normalDetail, 1.0);
    float tl = rl_depth(uv + fx_uv(vec2(-e, -e)));
    float tc = rl_depth(uv + fx_uv(vec2(0.0, -e)));
    float tr = rl_depth(uv + fx_uv(vec2(e, -e)));
    float ml = rl_depth(uv + fx_uv(vec2(-e, 0.0)));
    float mr = rl_depth(uv + fx_uv(vec2(e, 0.0)));
    float bl = rl_depth(uv + fx_uv(vec2(-e, e)));
    float bc = rl_depth(uv + fx_uv(vec2(0.0, e)));
    float br = rl_depth(uv + fx_uv(vec2(e, e)));
    vec2 grad = vec2((tr + 2.0 * mr + br) - (tl + 2.0 * ml + bl),
                     (bl + 2.0 * bc + br) - (tl + 2.0 * tc + tr));
    // Fine relief from the albedo residual (detail the bilateral
    // pass removed), gated so printed texture stays mostly flat.
    float fe = 2.0;
    float dl = fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(-fe, 0.0)))).rgb)
             - fx_luma(fx_straight(textureLod(fxa, uv + fx_uv(vec2(-fe, 0.0)), 0.0)).rgb);
    float dr = fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(fe, 0.0)))).rgb)
             - fx_luma(fx_straight(textureLod(fxa, uv + fx_uv(vec2(fe, 0.0)), 0.0)).rgb);
    float du = fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(0.0, -fe)))).rgb)
             - fx_luma(fx_straight(textureLod(fxa, uv + fx_uv(vec2(0.0, -fe)), 0.0)).rgb);
    float dd = fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(0.0, fe)))).rgb)
             - fx_luma(fx_straight(textureLod(fxa, uv + fx_uv(vec2(0.0, fe)), 0.0)).rgb);
    grad += vec2(dr - dl, dd - du) * 0.35;
    float aspectFix = modelType > 1.5 && modelType < 2.5
        ? 1.0 : bk_aspect();
    grad = vec2(grad.x, grad.y * aspectFix) * normalStrength * 0.016;
    grad /= 1.0 + length(grad) * 0.85;
    return normalize(vec3(-grad.x, -grad.y, 1.0));
}
float rl_shadow(vec2 uv, vec2 lightPos, float depthHere) {
    vec2 delta = lightPos - uv;
    float dist = length(delta * vec2(bk_aspect(), 1.0));
    if (dist < 0.02) return 1.0;
    int steps = quality < 1.5 ? 6 : (quality < 4.5 ? 10 : 14);
    float occ = 0.0;
    for (int i = 1; i <= 14; ++i) {
        if (i > steps) break;
        float t = float(i) / float(steps + 1);
        float h = rl_depth(uv + delta * t);
        float rayH = depthHere + t * dist * 0.85;
        float soft = mix(0.01, 0.10, shadowSoftness * 0.01);
        occ = max(occ, smoothstep(soft, -soft, rayH - h)
                  * (1.0 - t * 0.5));
    }
    return clamp(1.0 - occ * shadowAmount * 0.01, 0.0, 1.0);
}
vec3 rl_light(vec2 uv, vec2 pos, float zPct, vec3 col, float inten,
              float gamma, vec3 nrm, float depthHere, float depthMask,
              vec3 albedo, out float specOut) {
    vec2 delta = (pos - uv) * vec2(bk_aspect(), 1.0);
    float z = max(zPct * 0.01, 0.03);
    vec3 ldir = normalize(vec3(delta.x, delta.y, z));
    float dist = length(vec3(delta.x, delta.y, z));
    float range = max(falloffDistance * 0.01, 0.1);
    float atten = 1.0 / (1.0 + pow(dist / range, 2.0) * 2.2);
    float wrap = wrapAmount * 0.01;
    float ndl = dot(nrm, ldir);
    float diff = pow(clamp((ndl + wrap) / (1.0 + wrap), 0.0, 1.0),
                     max(gamma, 0.02));
    float shadow = rl_shadow(uv, pos, depthHere);
    vec3 halfVec = normalize(ldir + vec3(0.0, 0.0, 1.0));
    float ndh = clamp(dot(nrm, halfVec), 0.0, 1.0);
    float rough = clamp(roughness * 0.01, 0.05, 1.0);
    float a2 = rough * rough * rough * rough;
    float denom = ndh * ndh * (a2 - 1.0) + 1.0;
    float ggx = a2 / max(3.14159265 * denom * denom, 1e-5);
    float fres = 0.04 + 0.96 * pow(1.0 - ndh, 5.0);
    specOut = ggx * fres * atten * shadow * depthMask * inten * 0.01;
    float skinGate = cv_skin(albedo);
    vec3 sss = vec3(1.0, 0.42, 0.26)
             * pow(clamp(1.0 - abs(ndl), 0.0, 1.0), 3.0)
             * wrap * 0.7 * skinGate;
    return (col * diff + sss * col) * atten * shadow * depthMask
         * inten * 0.01;
}
vec4 v3_core(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 field = textureLod(fxc, uv, 0.0);
    float depth = field.g;
    vec3 nrm = rl_normal(uv, orig);
    float depthMask = 1.0;
    if (depthCutEnabled > 0.5) {
        float hiD = clamp(1.0 - depthNear * 0.01, 0.0, 1.0);
        float loD = clamp(1.0 - depthFar * 0.01, 0.0, 1.0);
        float sm = max(depthSmooth * 0.01, 0.005);
        depthMask = smoothstep(loD - sm, loD + sm, depth)
                  * (1.0 - smoothstep(hiD - sm, hiD + sm, depth));
        if (loD > hiD) depthMask = 1.0 - depthMask;
    }
    // Albedo separation (Retinex): divide out the large-scale
    // illumination estimated by the bilateral pass, so the virtual
    // lights replace the original shading instead of adding to it.
    float illum = max(fx_luma(blurred.rgb), 0.015);
    vec3 albedo = orig.rgb / pow(illum / 0.18, 0.55);
    albedo = mix(orig.rgb, clamp(albedo, vec3(0.0), vec3(1.4)), 0.68);
    vec3 lightSum = vec3(0.0);
    float specSum = 0.0; float sp = 0.0;
    if (light1Enabled > 0.5) {
        lightSum += rl_light(uv, light1Position, light1Z,
                             light1Color.rgb, light1Intensity,
                             light1Gamma, nrm, depth, depthMask,
                             albedo, sp);
        specSum += sp;
    }
    if (light2Enabled > 0.5 || useCompLights > 0.5) {
        float k = light2Enabled > 0.5 ? 1.0 : 0.55;
        lightSum += rl_light(uv, light2Position, light2Z,
                             light2Color.rgb, light2Intensity * k,
                             light2Gamma, nrm, depth, depthMask,
                             albedo, sp);
        specSum += sp;
    }
    if (light3Enabled > 0.5 || useCompLights > 0.5) {
        float k = light3Enabled > 0.5 ? 1.0 : 0.55;
        lightSum += rl_light(uv, light3Position, light3Z,
                             light3Color.rgb, light3Intensity * k,
                             light3Gamma, nrm, depth, depthMask,
                             albedo, sp);
        specSum += sp;
    }
    vec3 hemi = mix(bounceColor.rgb * bounceAmount * 0.01,
                    ambientColor.rgb * ambientAmount * 0.01,
                    nrm.y * 0.5 + 0.5);
    float depthAvg = 0.25 * (rl_depth(uv + fx_uv(vec2(14.0, 0.0)))
        + rl_depth(uv - fx_uv(vec2(14.0, 0.0)))
        + rl_depth(uv + fx_uv(vec2(0.0, 14.0)))
        + rl_depth(uv - fx_uv(vec2(0.0, 14.0))));
    float ao = clamp(1.0 - (depthAvg - depth) * 1.6, 0.6, 1.12);
    vec3 added = albedo * (lightSum * 1.55 + hemi) * ao
               + vec3(specSum) * specularAmount * 0.012;
    float rim = pow(1.0 - clamp(nrm.z, 0.0, 1.0), 2.4);
    added += albedo * rim * rimAmount * 0.01
           * (lightSum + vec3(0.25));
    vec3 rgb = orig.rgb * 0.34 + added;
    int view = int(floor(outputMode + 0.5));
    float alpha = orig.a;
    if (view == 1) { rgb = added * 1.6; alpha = 1.0; }
    else if (view == 2) { rgb = nrm * 0.5 + 0.5; alpha = 1.0; }
    else if (view == 3) { rgb = vec3(depth); alpha = 1.0; }
    else if (view == 4 && uv.x > splitPosition * 0.01) rgb = orig.rgb;
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, alpha);
}
"""

# ------------------------------------------------------- AI Color Match Pro
CM_PASS1 = r"""
vec4 aurea_main(vec2 uv) { return fx_blur_src(uv, 10.0, 24); }
"""
CM_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    if (reference_connected) {
        vec4 sum = vec4(0.0); float wsum = 0.0;
        for (int i = 0; i < 24; ++i) {
            float t = (float(i) + 0.5) / 24.0;
            float a = float(i) * 2.39996323;
            float r = 10.0 * sqrt(t);
            float w = exp(-2.2 * t);
            sum += textureLod(reference,
                              uv + fx_uv(vec2(cos(a), sin(a)) * r),
                              0.0) * w;
            wsum += w;
        }
        return sum / max(wsum, 1e-5);
    }
    return fx_blur_src(uv, 10.0, 24);
}
"""

CM_FINAL = COLOR_LIB + r"""
void cm_style_target(out vec3 mean, out vec3 std, out vec3 sh,
                     out vec3 mid, out vec3 hi) {
    int s = int(floor(styleTarget + 0.5));
    if (s == 1) {
        mean = vec3(0.30, 0.28, 0.25); std = vec3(0.20, 0.19, 0.18);
        sh = vec3(0.10, 0.11, 0.12); mid = vec3(0.32, 0.30, 0.27);
        hi = vec3(0.72, 0.68, 0.60);
    } else if (s == 2) {
        mean = vec3(0.38, 0.26, 0.16); std = vec3(0.26, 0.20, 0.15);
        sh = vec3(0.12, 0.07, 0.08); mid = vec3(0.42, 0.27, 0.16);
        hi = vec3(0.95, 0.66, 0.38);
    } else if (s == 3) {
        mean = vec3(0.24, 0.30, 0.36); std = vec3(0.18, 0.20, 0.22);
        sh = vec3(0.05, 0.09, 0.13); mid = vec3(0.24, 0.32, 0.40);
        hi = vec3(0.72, 0.82, 0.92);
    } else if (s == 4) {
        mean = vec3(0.32, 0.30, 0.28); std = vec3(0.30, 0.28, 0.27);
        sh = vec3(0.03, 0.04, 0.06); mid = vec3(0.34, 0.31, 0.27);
        hi = vec3(0.92, 0.88, 0.80);
    } else if (s == 5) {
        mean = vec3(0.42, 0.38, 0.40); std = vec3(0.17, 0.16, 0.17);
        sh = vec3(0.20, 0.19, 0.24); mid = vec3(0.46, 0.40, 0.44);
        hi = vec3(0.88, 0.84, 0.86);
    } else if (s == 6) {
        mean = vec3(0.30); std = vec3(0.26);
        sh = vec3(0.04); mid = vec3(0.32); hi = vec3(0.85);
    } else {
        mean = vec3(0.28, 0.30, 0.30); std = vec3(0.24, 0.22, 0.23);
        sh = vec3(0.04, 0.10, 0.13); mid = vec3(0.30, 0.31, 0.28);
        hi = vec3(0.92, 0.72, 0.48);
    }
    mean = fx_lin(mean); std = std * 0.55;
    sh = fx_lin(sh); mid = fx_lin(mid); hi = fx_lin(hi);
}
vec4 v3_core(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurredSrc = fx_straight(textureLod(fxa, uv, 0.0));
    int grid = quality < 0.5 ? 4
             : (quality < 1.5 ? 6 : (quality < 2.5 ? 8 : 10));
    vec3 srcMean = vec3(0.0); vec3 refMean = vec3(0.0);
    mat3 srcCov = mat3(0.0); mat3 refCov = mat3(0.0);
    vec3 srcSh = vec3(0.0); vec3 refSh = vec3(0.0);
    vec3 srcMid = vec3(0.0); vec3 refMid = vec3(0.0);
    vec3 srcHi = vec3(0.0); vec3 refHi = vec3(0.0);
    float wSh = 0.0; float wMid = 0.0; float wHi = 0.0;
    float wShR = 0.0; float wMidR = 0.0; float wHiR = 0.0;
    float wSum = 0.0; float wSumR = 0.0;
    float srcHistL[12]; float refHistL[12];
    float srcHistA[12]; float refHistA[12];
    float srcHistB[12]; float refHistB[12];
    vec3 srcPal[6]; vec3 refPal[6]; float palW[6]; float palWR[6];
    for (int i = 0; i < 12; ++i) {
        srcHistL[i] = 0.0; refHistL[i] = 0.0;
        srcHistA[i] = 0.0; refHistA[i] = 0.0;
        srcHistB[i] = 0.0; refHistB[i] = 0.0;
    }
    for (int i = 0; i < 6; ++i) {
        srcPal[i] = vec3(0.0); refPal[i] = vec3(0.0);
        palW[i] = 0.0; palWR[i] = 0.0;
    }
    float area = sampleArea * 0.01;
    for (int gy = 0; gy < 10; ++gy) {
        if (gy >= grid) break;
        for (int gx = 0; gx < 10; ++gx) {
            if (gx >= grid) break;
            vec2 g = (vec2(float(gx), float(gy)) + 0.5) / float(grid);
            vec2 guv = vec2(0.5) + (g - 0.5) * area;
            float w = 1.0 - sampleCenterBias * 0.01
                    * clamp(length(g - 0.5) * 1.6, 0.0, 1.0);
            vec4 s = fx_straight(textureLod(fxa, guv, 0.0));
            vec4 r = fx_straight(textureLod(fxb, guv, 0.0));
            r.rgb *= 1.0 + referenceExposure * 0.01;
            float rl0 = fx_luma(r.rgb);
            r.rgb = mix(vec3(rl0), r.rgb, referenceSaturation * 0.01);
            vec3 sl = cv_lab(s.rgb); vec3 rl = cv_lab(r.rgb);
            float wS = w * s.a; float wR = w * r.a;
            srcMean += sl * wS; refMean += rl * wR;
            srcCov[0] += vec3(sl.x * sl.x, sl.x * sl.y, sl.x * sl.z) * wS;
            srcCov[1] += vec3(sl.y * sl.x, sl.y * sl.y, sl.y * sl.z) * wS;
            srcCov[2] += vec3(sl.z * sl.x, sl.z * sl.y, sl.z * sl.z) * wS;
            refCov[0] += vec3(rl.x * rl.x, rl.x * rl.y, rl.x * rl.z) * wR;
            refCov[1] += vec3(rl.y * rl.x, rl.y * rl.y, rl.y * rl.z) * wR;
            refCov[2] += vec3(rl.z * rl.x, rl.z * rl.y, rl.z * rl.z) * wR;
            int sbL = int(clamp(floor(sl.x * 12.0), 0.0, 11.0));
            int rbL = int(clamp(floor(rl.x * 12.0), 0.0, 11.0));
            int sbA = int(clamp(floor((sl.y + 0.5) * 12.0), 0.0, 11.0));
            int rbA = int(clamp(floor((rl.y + 0.5) * 12.0), 0.0, 11.0));
            int sbB = int(clamp(floor((sl.z + 0.5) * 12.0), 0.0, 11.0));
            int rbB = int(clamp(floor((rl.z + 0.5) * 12.0), 0.0, 11.0));
            srcHistL[sbL] += wS; refHistL[rbL] += wR;
            srcHistA[sbA] += wS; refHistA[rbA] += wR;
            srcHistB[sbB] += wS; refHistB[rbB] += wR;
            float soft = max(zoneSoftness * 0.01, 0.05);
            float zSh = (1.0 - smoothstep(0.10, 0.10 + soft * 0.5, sl.x)) * wS;
            float zHi = smoothstep(0.55 - soft * 0.3, 0.85, sl.x) * wS;
            float zMid = max(wS - zSh - zHi, 0.0);
            float zShR = (1.0 - smoothstep(0.10, 0.10 + soft * 0.5, rl.x)) * wR;
            float zHiR = smoothstep(0.55 - soft * 0.3, 0.85, rl.x) * wR;
            float zMidR = max(wR - zShR - zHiR, 0.0);
            srcSh += s.rgb * zSh; refSh += r.rgb * zShR;
            wSh += zSh; wShR += zShR;
            srcMid += s.rgb * zMid; refMid += r.rgb * zMidR;
            wMid += zMid; wMidR += zMidR;
            srcHi += s.rgb * zHi; refHi += r.rgb * zHiR;
            wHi += zHi; wHiR += zHiR;
            float hueS = atan(sl.z, sl.y) / 6.28318 + 0.5;
            float hueR = atan(rl.z, rl.y) / 6.28318 + 0.5;
            float hb = hueS * 6.0;
            int h0 = int(floor(hb)) % 6; int h1 = (h0 + 1) % 6;
            float hf = fract(hb);
            float pw = wS * smoothstep(0.02, 0.10, length(sl.yz));
            srcPal[h0] += s.rgb * pw * (1.0 - hf);
            srcPal[h1] += s.rgb * pw * hf;
            palW[h0] += pw * (1.0 - hf); palW[h1] += pw * hf;
            float hbR = hueR * 6.0;
            int hr0 = int(floor(hbR)) % 6; int hr1 = (hr0 + 1) % 6;
            float hfR = fract(hbR);
            float pwR = wR * smoothstep(0.02, 0.10, length(rl.yz));
            refPal[hr0] += r.rgb * pwR * (1.0 - hfR);
            refPal[hr1] += r.rgb * pwR * hfR;
            palWR[hr0] += pwR * (1.0 - hfR);
            palWR[hr1] += pwR * hfR;
            wSum += wS; wSumR += wR;
        }
    }
    srcMean /= max(wSum, 1e-4); refMean /= max(wSumR, 1e-4);
    for (int i = 0; i < 3; ++i) {
        srcCov[i] = srcCov[i] / max(wSum, 1e-4)
                  - srcMean[i] * srcMean;
        refCov[i] = refCov[i] / max(wSumR, 1e-4)
                  - refMean[i] * refMean;
    }
    srcSh /= max(wSh, 0.001); refSh /= max(wShR, 0.001);
    srcMid /= max(wMid, 0.001); refMid /= max(wMidR, 0.001);
    srcHi /= max(wHi, 0.001); refHi /= max(wHiR, 0.001);
    if (!reference_connected) {
        vec3 m; vec3 sd; vec3 sh; vec3 mid; vec3 hi;
        cm_style_target(m, sd, sh, mid, hi);
        refMean = cv_lab(m);
        refCov = mat3(sd.x * sd.x * 2.2, 0.0, 0.0,
                      0.0, 0.012, 0.0,
                      0.0, 0.0, 0.012);
        refSh = sh; refMid = mid; refHi = hi;
        for (int i = 0; i < 6; ++i)
            refPal[i] = mix(sh, hi, float(i) / 5.0)
                      * max(palWR[i], 0.001);
        for (int i = 0; i < 12; ++i) {
            float c = (float(i) + 0.5) / 12.0;
            refHistL[i] = exp(-pow((c - refMean.x) * 2.6, 2.0));
            refHistA[i] = exp(-pow((c - 0.5 - refMean.y) * 3.2, 2.0));
            refHistB[i] = exp(-pow((c - 0.5 - refMean.z) * 3.2, 2.0));
        }
    }
    // Regularise covariances (flat source/reference must not explode).
    srcCov[0][0] += 0.0012; srcCov[1][1] += 0.0006; srcCov[2][2] += 0.0006;
    refCov[0][0] += 0.0012; refCov[1][1] += 0.0006; refCov[2][2] += 0.0006;
    float ts = 1.0 - temporalSmooth * 0.006;
    int mode = int(floor(matchMode + 0.5));
    vec3 lab = cv_lab(orig.rgb);
    float lum0 = clamp(lab.x, 0.0, 1.0);
    vec3 rgb = orig.rgb;
    if (mode == 0 || mode == 1 || mode == 2) {
        mat3 ls = cv_chol(srcCov);
        mat3 lr = cv_chol(refCov);
        // Contrast amount interpolates the colouring transform.
        mat3 lrMix = mat3(mix(ls[0], lr[0], contrastAmount * 0.01),
                          mix(ls[1], lr[1], contrastAmount * 0.01),
                          mix(ls[2], lr[2], contrastAmount * 0.01));
        vec3 white = cv_solve_lower(ls, lab - srcMean);
        vec3 covMatched = refMean + lrMix * white;
        vec3 cdfMatched = vec3(
            cv_hist_inv(cv_hist_cdf(lab.x, vec4(srcHistL[0], srcHistL[1], srcHistL[2], srcHistL[3]), vec4(srcHistL[4], srcHistL[5], srcHistL[6], srcHistL[7]), vec4(srcHistL[8], srcHistL[9], srcHistL[10], srcHistL[11])), vec4(refHistL[0], refHistL[1], refHistL[2], refHistL[3]), vec4(refHistL[4], refHistL[5], refHistL[6], refHistL[7]), vec4(refHistL[8], refHistL[9], refHistL[10], refHistL[11])),
            cv_hist_inv(cv_hist_cdf(lab.y + 0.5, vec4(srcHistA[0], srcHistA[1], srcHistA[2], srcHistA[3]), vec4(srcHistA[4], srcHistA[5], srcHistA[6], srcHistA[7]), vec4(srcHistA[8], srcHistA[9], srcHistA[10], srcHistA[11])), vec4(refHistA[0], refHistA[1], refHistA[2], refHistA[3]), vec4(refHistA[4], refHistA[5], refHistA[6], refHistA[7]), vec4(refHistA[8], refHistA[9], refHistA[10], refHistA[11])) - 0.5,
            cv_hist_inv(cv_hist_cdf(lab.z + 0.5, vec4(srcHistB[0], srcHistB[1], srcHistB[2], srcHistB[3]), vec4(srcHistB[4], srcHistB[5], srcHistB[6], srcHistB[7]), vec4(srcHistB[8], srcHistB[9], srcHistB[10], srcHistB[11])), vec4(refHistB[0], refHistB[1], refHistB[2], refHistB[3]), vec4(refHistB[4], refHistB[5], refHistB[6], refHistB[7]), vec4(refHistB[8], refHistB[9], refHistB[10], refHistB[11])) - 0.5);
        vec3 matched = mode == 2 ? cdfMatched
                     : (mode == 1 ? covMatched
                                  : mix(covMatched, cdfMatched, 0.35));
        vec3 delta = matched - lab;
        delta.x *= exposureAmount * 0.01 * (0.4 + lumaAmount * 0.006);
        delta.yz *= whiteBalanceAmount * 0.01
                  * (0.35 + saturationAmount * 0.0065);
        vec3 matchedRgb = max(cv_lab2rgb(lab + delta * ts), vec3(0.0));
        rgb = mix(rgb, matchedRgb, colorAmount * 0.01);
    }
    if (mode == 0 || mode == 3) {
        float soft = max(zoneSoftness * 0.01, 0.05);
        float zSh = 1.0 - smoothstep(0.10, 0.10 + soft * 0.5, lum0);
        float zHi = smoothstep(0.55 - soft * 0.3, 0.85, lum0);
        float zMid = clamp(1.0 - zSh - zHi, 0.0, 1.0);
        vec3 shift = (refSh - srcSh) * zSh * shadowZoneAmount
                   + (refMid - srcMid) * zMid * midtoneZoneAmount
                   + (refHi - srcHi) * zHi * highlightZoneAmount;
        rgb += shift * 0.0075 * ts;
    }
    if (mode == 0 || mode == 4) {
        float hue = atan(lab.z, lab.y) / 6.28318 + 0.5;
        float hb = hue * 6.0;
        int h0 = int(floor(hb)) % 6; int h1 = (h0 + 1) % 6;
        float hf = fract(hb);
        vec3 palSrc = mix(srcPal[h0] / max(palW[h0], 0.001),
                          srcPal[h1] / max(palW[h1], 0.001), hf);
        vec3 palRef = mix(refPal[h0] / max(palWR[h0], 0.001),
                          refPal[h1] / max(palWR[h1], 0.001), hf);
        float pw = paletteAmount * 0.01
                 * mix(1.0, 0.5, paletteSoftness * 0.01)
                 * smoothstep(0.02, 0.10, length(lab.yz)) * ts;
        rgb += (palRef - palSrc) * pw * (mode == 4 ? 1.4 : 0.8);
    }
    rgb = mix(rgb, rgb + (refSh - srcSh),
              blackPointMatch * 0.005 * (1.0 - lum0));
    rgb = mix(rgb, rgb + (refHi - srcHi),
              whitePointMatch * 0.005 * lum0);
    if (skinProtect > 0.5) {
        vec3 sS = fx_srgb(clamp(orig.rgb, 0.0, 1.0));
        float sY = dot(sS, vec3(0.299, 0.587, 0.114));
        vec2 cbcr = vec2((sS.b - sY) * 0.564, (sS.r - sY) * 0.713);
        float rot = radians(skinHueCenter - 28.0) * 0.6;
        vec2 ax = vec2(cos(rot - 2.214), sin(rot - 2.214));
        vec2 dd = cbcr - vec2(-0.075, 0.095);
        vec2 qq = vec2(dot(dd, ax), dot(dd, vec2(-ax.y, ax.x)))
                / (vec2(0.082, 0.034)
                   * clamp(skinHueWidth / 36.0, 0.4, 2.5));
        float skinW = exp(-dot(qq, qq) * 1.25)
                    * smoothstep(0.035, 0.15, sY)
                    * (1.0 - smoothstep(0.93, 1.02, sY));
        rgb = mix(rgb, orig.rgb,
                  clamp(skinW, 0.0, 1.0) * skinAmount * 0.01);
    }
    rgb = mix(rgb, orig.rgb,
              highlightProtect * 0.01 * smoothstep(0.7, 1.0, lum0));
    rgb = mix(rgb, orig.rgb,
              shadowProtect * 0.01 * (1.0 - smoothstep(0.0, 0.22, lum0)));
    rgb += (orig.rgb - blurredSrc.rgb) * detailProtect * 0.006;
    float curveLum = matchCurve(clamp(fx_luma(rgb), 0.0, 1.0));
    rgb = mix(rgb, rgb * curveLum / max(fx_luma(rgb), 0.01),
              curveAmount * 0.01);
    float eff = intensity <= 100.0 ? intensity * 0.01
                : 1.0 + (intensity - 100.0) * 0.005;
    rgb = orig.rgb + (rgb - orig.rgb) * eff;
    // Gamut handling in Lab: pull chroma toward the L axis instead
    // of hard-clamping channels (keeps hue, avoids clipping casts).
    vec3 outLab = cv_lab(max(rgb, vec3(0.0)));
    float over = max(max(rgb.r, rgb.g), rgb.b) - 1.0;
    float under = -min(min(rgb.r, rgb.g), rgb.b);
    float gamutK = clamp(max(over, under) * 2.2, 0.0, 0.85)
                 * gamutProtect * 0.01;
    if (gamutK > 0.003) {
        outLab.yz *= 1.0 - gamutK;
        outLab.x = clamp(outLab.x, 0.0, 1.0);
        rgb = max(cv_lab2rgb(outLab), vec3(0.0));
    }
    rgb = max(rgb, vec3(0.0));
    int view = int(floor(viewMode + 0.5));
    float alpha = orig.a;
    if (view == 1 || (view == 2 && uv.x > splitPosition * 0.01)) {
        vec4 ref = reference_connected
            ? fx_straight(textureLod(reference, uv, 0.0)) : orig;
        rgb = mix(orig.rgb, ref.rgb, referenceOpacity * 0.01);
        alpha = mix(orig.a, ref.a, referenceOpacity * 0.01);
    } else if (view == 3) {
        float band = clamp(floor(uv.x * 6.0) / 5.0, 0.0, 1.0);
        vec3 palRef = mix(refSh, refMid, smoothstep(0.0, 0.55, band));
        palRef = mix(palRef, refHi, smoothstep(0.5, 1.0, band));
        vec3 palSrc = mix(srcSh, srcMid, smoothstep(0.0, 0.55, band));
        palSrc = mix(palSrc, srcHi, smoothstep(0.5, 1.0, band));
        rgb = uv.y < 0.5 ? palSrc : palRef;
        alpha = 1.0;
    } else if (view == 4) {
        rgb = abs(rgb - orig.rgb) * 3.0;
        alpha = 1.0;
    }
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, alpha);
}
"""

# ---------------------------------------------------------------- Cinematch
CN_PASS1 = r"""
vec4 aurea_main(vec2 uv) { return fx_blur_src(uv, 10.0, 24); }
"""
CN_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    if (reference_connected) {
        vec4 sum = vec4(0.0); float wsum = 0.0;
        for (int i = 0; i < 24; ++i) {
            float t = (float(i) + 0.5) / 24.0;
            float a = float(i) * 2.39996323;
            float r = 10.0 * sqrt(t);
            float w = exp(-2.2 * t);
            sum += textureLod(reference,
                              uv + fx_uv(vec2(cos(a), sin(a)) * r),
                              0.0) * w;
            wsum += w;
        }
        return sum / max(wsum, 1e-5);
    }
    return fx_blur_src(uv, 10.0, 24);
}
"""

CN_FINAL = COLOR_LIB + r"""
vec3 cm_profile(vec3 lin, float profile, float decode) {
    int p = int(floor(profile + 0.5));
    if (p == 0) return lin;
    float lift = 0.10; float gain = 0.78; float gam = 1.55;
    vec3 warm = vec3(1.0);
    if (p == 1) { lift = 0.09; gain = 0.80; gam = 1.65;
                  warm = vec3(1.03, 1.0, 0.97); }
    else if (p == 2) { lift = 0.12; gain = 0.74; gam = 1.45;
                       warm = vec3(0.98, 1.0, 1.04); }
    else if (p == 3) { lift = 0.10; gain = 0.76; gam = 1.50;
                       warm = vec3(1.05, 1.0, 0.95); }
    else if (p == 4) { lift = 0.11; gain = 0.75; gam = 1.48;
                       warm = vec3(1.0, 1.02, 0.99); }
    else if (p == 5) { lift = 0.08; gain = 0.82; gam = 1.70;
                       warm = vec3(1.02, 1.0, 0.98); }
    else if (p == 6) { lift = 0.05; gain = 0.88; gam = 1.25;
                       warm = vec3(0.99, 1.0, 1.02); }
    else { lift = 0.11; gain = 0.75; gam = 1.50;
           warm = vec3(1.01, 1.0, 0.99); }
    if (decode > 0.5) {
        vec3 s = fx_srgb(lin);
        vec3 d = pow(clamp((s - lift) / gain, 0.0, 1.0), vec3(gam));
        return fx_lin(d) * warm;
    }
    vec3 s = pow(fx_srgb(lin / warm), vec3(1.0 / gam));
    return fx_lin(clamp(s * gain + lift, 0.0, 1.0));
}
vec4 v3_core(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec3 lin = orig.rgb;
    if (dataRange > 0.5 && dataRange < 1.5)
        lin = clamp((lin - 0.0625) / 0.859, 0.0, 1.0);
    lin = cm_profile(lin, sourceProfile, 1.0);
    lin *= exp2(exposure);
    lin = bf_wb(lin, temperature, tint);
    if (matchStrength > 0.5) {
        // Lab statistics over the downscaled source/reference
        // plates (fxa/fxb), alpha-weighted, centre-weighted.
        vec3 srcMean = vec3(0.0); vec3 refMean = vec3(0.0);
        mat3 srcCov = mat3(0.0); mat3 refCov = mat3(0.0);
        float wSum = 0.0; float wSumR = 0.0;
        float srcHistL[12]; float refHistL[12];
        float srcHistA[12]; float refHistA[12];
        float srcHistB[12]; float refHistB[12];
        for (int i = 0; i < 12; ++i) {
            srcHistL[i] = 0.0; refHistL[i] = 0.0;
            srcHistA[i] = 0.0; refHistA[i] = 0.0;
            srcHistB[i] = 0.0; refHistB[i] = 0.0;
        }
        float inset = sampleInset * 0.01;
        for (int gy = 0; gy < 8; ++gy) {
            for (int gx = 0; gx < 8; ++gx) {
                vec2 guv = inset + (vec2(float(gx), float(gy)) + 0.5)
                         / 8.0 * (1.0 - 2.0 * inset);
                float cw = 1.0 + centreWeight * 0.04
                         * (1.0 - length(guv - 0.5) * 1.4);
                vec4 sPx = fx_straight(textureLod(fxa, guv, 0.0));
                vec4 rPx = fx_straight(textureLod(fxb, guv, 0.0));
                vec3 sl = cv_lab(cm_profile(sPx.rgb, sourceProfile, 1.0)
                                 * exp2(exposure));
                vec3 rl = cv_lab(rPx.rgb);
                float sw = cw * sPx.a; float rw = cw * rPx.a;
                srcMean += sl * sw; refMean += rl * rw;
                srcCov[0] += vec3(sl.x * sl.x, sl.x * sl.y, sl.x * sl.z) * sw;
                srcCov[1] += vec3(sl.y * sl.x, sl.y * sl.y, sl.y * sl.z) * sw;
                srcCov[2] += vec3(sl.z * sl.x, sl.z * sl.y, sl.z * sl.z) * sw;
                refCov[0] += vec3(rl.x * rl.x, rl.x * rl.y, rl.x * rl.z) * rw;
                refCov[1] += vec3(rl.y * rl.x, rl.y * rl.y, rl.y * rl.z) * rw;
                refCov[2] += vec3(rl.z * rl.x, rl.z * rl.y, rl.z * rl.z) * rw;
                int sbL = int(clamp(floor(sl.x * 12.0), 0.0, 11.0));
                int rbL = int(clamp(floor(rl.x * 12.0), 0.0, 11.0));
                int sbA = int(clamp(floor((sl.y + 0.5) * 12.0), 0.0, 11.0));
                int rbA = int(clamp(floor((rl.y + 0.5) * 12.0), 0.0, 11.0));
                int sbB = int(clamp(floor((sl.z + 0.5) * 12.0), 0.0, 11.0));
                int rbB = int(clamp(floor((rl.z + 0.5) * 12.0), 0.0, 11.0));
                srcHistL[sbL] += sw; refHistL[rbL] += rw;
                srcHistA[sbA] += sw; refHistA[rbA] += rw;
                srcHistB[sbB] += sw; refHistB[rbB] += rw;
                wSum += sw; wSumR += rw;
            }
        }
        srcMean /= max(wSum, 1e-4); refMean /= max(wSumR, 1e-4);
        for (int i = 0; i < 3; ++i) {
            srcCov[i] = srcCov[i] / max(wSum, 1e-4)
                      - srcMean[i] * srcMean;
            refCov[i] = refCov[i] / max(wSumR, 1e-4)
                      - refMean[i] * refMean;
        }
        if (!reference_connected) {
            // Built-in target: warm, contrasty camera look, or a
            // neutral blank target when Target Blank is on.
            if (targetBlank > 0.5) {
                refMean = vec3(0.46, 0.0, 0.0);
                refCov = mat3(0.045, 0.0, 0.0,
                              0.0, 0.010, 0.0,
                              0.0, 0.0, 0.010);
            } else {
                refMean = vec3(0.49, 0.035, 0.012);
                refCov = mat3(0.062, 0.004, 0.0,
                              0.004, 0.016, 0.002,
                              0.0, 0.002, 0.014);
            }
            for (int i = 0; i < 12; ++i) {
                float c = (float(i) + 0.5) / 12.0;
                refHistL[i] = exp(-pow((c - refMean.x) * 2.4, 2.0));
                refHistA[i] = exp(-pow((c - 0.5 - refMean.y) * 3.0, 2.0));
                refHistB[i] = exp(-pow((c - 0.5 - refMean.z) * 3.0, 2.0));
            }
        }
        srcCov[0][0] += 0.0012; srcCov[1][1] += 0.0006; srcCov[2][2] += 0.0006;
        refCov[0][0] += 0.0012; refCov[1][1] += 0.0006; refCov[2][2] += 0.0006;
        vec3 lab = cv_lab(lin);
        mat3 ls = cv_chol(srcCov);
        mat3 lr = cv_chol(refCov);
        mat3 lrMix = mat3(mix(ls[0], lr[0], contrastMatch * 0.01),
                          mix(ls[1], lr[1], contrastMatch * 0.01),
                          mix(ls[2], lr[2], contrastMatch * 0.01));
        vec3 covMatched = refMean
                        + lrMix * cv_solve_lower(ls, lab - srcMean);
        vec3 cdfMatched = vec3(
            cv_hist_inv(cv_hist_cdf(lab.x, vec4(srcHistL[0], srcHistL[1], srcHistL[2], srcHistL[3]), vec4(srcHistL[4], srcHistL[5], srcHistL[6], srcHistL[7]), vec4(srcHistL[8], srcHistL[9], srcHistL[10], srcHistL[11])), vec4(refHistL[0], refHistL[1], refHistL[2], refHistL[3]), vec4(refHistL[4], refHistL[5], refHistL[6], refHistL[7]), vec4(refHistL[8], refHistL[9], refHistL[10], refHistL[11])),
            cv_hist_inv(cv_hist_cdf(lab.y + 0.5, vec4(srcHistA[0], srcHistA[1], srcHistA[2], srcHistA[3]), vec4(srcHistA[4], srcHistA[5], srcHistA[6], srcHistA[7]), vec4(srcHistA[8], srcHistA[9], srcHistA[10], srcHistA[11])), vec4(refHistA[0], refHistA[1], refHistA[2], refHistA[3]), vec4(refHistA[4], refHistA[5], refHistA[6], refHistA[7]), vec4(refHistA[8], refHistA[9], refHistA[10], refHistA[11])) - 0.5,
            cv_hist_inv(cv_hist_cdf(lab.z + 0.5, vec4(srcHistB[0], srcHistB[1], srcHistB[2], srcHistB[3]), vec4(srcHistB[4], srcHistB[5], srcHistB[6], srcHistB[7]), vec4(srcHistB[8], srcHistB[9], srcHistB[10], srcHistB[11])), vec4(refHistB[0], refHistB[1], refHistB[2], refHistB[3]), vec4(refHistB[4], refHistB[5], refHistB[6], refHistB[7]), vec4(refHistB[8], refHistB[9], refHistB[10], refHistB[11])) - 0.5);
        int mm = int(floor(matchMode + 0.5));
        vec3 matched = mix(covMatched, cdfMatched, 0.4);
        if (mm == 1) matched = covMatched;
        else if (mm == 2) matched = cdfMatched;
        else if (mm == 3)
            matched = lab + vec3(0.0, refMean.y - srcMean.y,
                                 refMean.z - srcMean.z);
        else if (mm == 4) matched = vec3(matched.x, lab.y, lab.z);
        float lumNow = clamp(lab.x, 0.0, 1.0);
        float protect = 1.0
            - shadowProtect * 0.006 * pow(1.0 - lumNow, 3.0)
            - highlightProtect * 0.006 * pow(lumNow, 3.0);
        protect *= 1.0 - cv_skin(orig.rgb) * skinProtect * 0.006;
        vec3 delta = matched - lab;
        delta.x *= lumaMatch * 0.01 * (0.35 + exposureMatch * 0.0065);
        delta.yz *= colourMatch * 0.01
                  * (0.3 + whiteBalanceMatch * 0.007);
        vec3 blended = lab + delta
                     * clamp(matchStrength * 0.01 * protect, 0.0, 1.0);
        float srcSdL = sqrt(max(srcCov[0][0], 1e-5));
        float refSdL = sqrt(max(refCov[0][0], 1e-5));
        float blackPt = refMean.x - refSdL * 2.2;
        float whitePt = refMean.x + refSdL * 2.2;
        float bpK = blackMatch * 0.01 * (1.0 - lumNow);
        float wpK = whiteMatch * 0.01 * lumNow;
        blended.x = mix(blended.x,
                        blended.x + (blackPt
                            - (srcMean.x - srcSdL * 2.2)), bpK * 0.5);
        blended.x = mix(blended.x,
                        blended.x + (whitePt
                            - (srcMean.x + srcSdL * 2.2)), wpK * 0.5);
        lin = max(cv_lab2rgb(blended), vec3(0.0));
    }
    if (applyRec709 < 0.5 && targetProfile > 0.5)
        lin = cm_profile(lin, targetProfile, 0.0);
    lin *= vec3(1.0 + redTrim * 0.01, 1.0 + greenTrim * 0.01,
                1.0 + blueTrim * 0.01);
    lin = bf_sat(lin, saturation * 0.01);
    vec3 disp = fx_srgb(lin);
    vec3 hsv = fx_rgb2hsv(disp);
    if (hslAmount > 0.5) {
        vec3 srcHsv = fx_rgb2hsv(fx_srgb(hslSource.rgb));
        vec3 tgtHsv = fx_rgb2hsv(fx_srgb(hslTarget.rgb));
        float hueD = abs(hsv.x - srcHsv.x);
        hueD = min(hueD, 1.0 - hueD) * 360.0;
        float w = smoothstep(hslRange, hslRange * 0.25, hueD)
                * hslAmount * 0.01 * smoothstep(0.05, 0.25, hsv.y);
        float hueDelta = tgtHsv.x - srcHsv.x;
        if (hueDelta > 0.5) hueDelta -= 1.0;
        if (hueDelta < -0.5) hueDelta += 1.0;
        hsv.x = fract(hsv.x + (hueDelta + hslHue / 360.0) * w);
        hsv.y = clamp(hsv.y * (1.0 + (tgtHsv.y - srcHsv.y) * w)
                      * (1.0 + hslSaturation * 0.01 * w), 0.0, 1.0);
        hsv.z = clamp(hsv.z * (1.0 + (tgtHsv.z - srcHsv.z) * w)
                      * (1.0 + hslLightness * 0.01 * w), 0.0, 1.0);
        disp = fx_hsv2rgb(hsv);
    }
    vec3 curved = vec3(rgbCurve(clamp(disp.r, 0.0, 1.0)),
                       rgbCurve(clamp(disp.g, 0.0, 1.0)),
                       rgbCurve(clamp(disp.b, 0.0, 1.0)));
    disp = mix(disp, clamp(curved, 0.0, 1.0), curveAmount * 0.01);
    float lumY = dot(disp, vec3(0.299, 0.587, 0.114));
    float wShadow = pow(1.0 - clamp(lumY, 0.0, 1.0), 2.0);
    float wHigh = pow(clamp(lumY, 0.0, 1.0), 2.0);
    float wMid = clamp(1.0 - wShadow - wHigh, 0.0, 1.0);
    disp += (fx_srgb(shadowWheel.rgb) - 0.25)
          * shadowWheelAmount * 0.004 * wShadow;
    disp += (fx_srgb(midtoneWheel.rgb) - 0.25)
          * midtoneWheelAmount * 0.004 * wMid;
    disp += (fx_srgb(highlightWheel.rgb) - 0.75)
          * highlightWheelAmount * 0.004 * wHigh;
    float clipAmt = gamutSoftClip * 0.01;
    disp = mix(disp, disp / (1.0 + max(disp - 0.85, 0.0) * 2.0),
               clipAmt);
    vec3 rgb = fx_lin(clamp(disp, 0.0, 1.0));
    int fc = int(floor(falseColor + 0.5));
    if (fc > 0) {
        float lum = clamp(dot(disp, vec3(0.299, 0.587, 0.114)),
                          0.0, 1.0);
        vec3 grey = vec3(lum);
        if (fc == 1) {
            float band = smoothstep(0.10, 0.03, abs(lum - 0.46));
            rgb = fx_lin(mix(grey, vec3(0.1, 0.9, 0.25), band));
        } else if (fc == 2) {
            float skinBand = cv_skin(rgb)
                * smoothstep(0.18, 0.05, abs(lum - 0.62));
            rgb = fx_lin(mix(grey, vec3(0.98, 0.55, 0.15), skinBand));
        } else if (fc == 3) {
            float warm = clamp((disp.r - disp.b) * 2.4, -1.0, 1.0);
            vec3 tinted = warm > 0.0
                ? mix(grey, vec3(0.98, 0.55, 0.15), warm)
                : mix(grey, vec3(0.15, 0.45, 0.98), -warm);
            float neutral = smoothstep(0.08, 0.02, abs(warm));
            rgb = fx_lin(mix(tinted, grey, neutral));
        } else {
            float tintAmt = clamp((disp.g
                - 0.5 * (disp.r + disp.b)) * 2.4, -1.0, 1.0);
            vec3 tinted = tintAmt > 0.0
                ? mix(grey, vec3(0.15, 0.9, 0.3), tintAmt)
                : mix(grey, vec3(0.9, 0.2, 0.85), -tintAmt);
            float neutral = smoothstep(0.08, 0.02, abs(tintAmt));
            rgb = fx_lin(mix(tinted, grey, neutral));
        }
    }
    if (viewReference > 0.5 && reference_connected)
        rgb = fx_straight(textureLod(reference, uv, 0.0)).rgb;
    if (uv.x > splitPosition * 0.01) rgb = orig.rgb;
    float dith = (fx_hash(fx_px(uv) + float(seed)) - 0.5)
               * ditherAmount * 0.002;
    return bf_finish(orig, rgb + vec3(dith), orig.a);
}
"""

# ---------------------------------------------------------------- assembly
def head_of(text):
    """Shared + bf/bk helper header of an existing pass file."""
    markers = ["\n// ---- Classical CV", "\nvec3 mp_", "\nfloat mp_",
               "\nvec3 qm_", "\nfloat qm_", "\nvoid qm_",
               "\nfloat vs_", "\nvec3 vs_", "\nvoid vs_",
               "\nvec3 cb_", "\nvec3 b3_", "\nvec3 cv_kuwahara",
               "\nvoid df_", "\nvec3 df_", "\nfloat rl_", "\nvec3 rl_",
               "\nint rl_", "\nvec3 cm_", "\nvoid cm_", "\nfloat cm_",
               "\nvec4 v3_core", "\nvec4 aurea_main"]
    cut = len(text)
    for m in markers:
        i = text.find(m)
        if i != -1:
            cut = min(cut, i)
    return text[:cut].rstrip() + "\n"


def tail_of(text):
    i = text.find("\n// ---- V3 extension")
    assert i != -1, "v3 wrapper not found"
    return text[i:]


def prop(template, field, radius, lam):
    return (template.replace("FIELD", field)
                    .replace("RADIUS", radius)
                    .replace("LAMBDA", lam))


PLUGINS = {
    "mask-prompter": {
        "desc": ("Point, box and concept prompts build a soft matte with "
                 "GrabCut-style classical CV: multi-component Lab colour "
                 "models from the prompts, an EM re-fit pass and bilateral "
                 "label propagation, then guided-filter refinement, "
                 "decontamination and despill. No AI model runs in AUREA. "
                 "Independent counterpart of the Blace Plugins tool "
                 "\"Mask Prompter\", written from scratch. Not affiliated "
                 "with or endorsed by Blace Plugins."),
        "passes": [
            ("pass1.frag", 0.5, None, MP_PASS1),
            ("pass2.frag", 0.25, {"fxa": "fxa"}, MP_PASS2),
            ("pass3.frag", 0.5, {"fxb": "fxb"},
             prop(MP_PROP, "fxb", "9.0", "2.4")),
            ("pass4.frag", 0.5, {"fxc": "fxc"},
             prop(MP_PROP, "fxc", "20.0", "1.5")),
            ("pass5.frag", None, {"fxd": "fxd"}, MP_FINAL),
        ],
        "targets": ["fxa", "fxb", "fxc", "fxd", None],
    },
    "quick-matte": {
        "desc": ("Cuts out the main subject with GrabCut-style classical "
                 "CV: saliency (centre, contrast, colour uniqueness, skin "
                 "prior) seeds foreground/background Lab colour models, an "
                 "EM re-fit and bilateral label propagation build the "
                 "matte, guided refinement and decontamination finish the "
                 "edges. No AI model. Independent counterpart of the BASKl "
                 "tool \"Quick Matte\", written from scratch. Not "
                 "affiliated with or endorsed by BASKl."),
        "passes": [
            ("pass1.frag", 0.5, None, QM_PASS1),
            ("pass2.frag", 0.25, {"fxa": "fxa"}, QM_PASS2),
            ("pass3.frag", 0.5, {"fxb": "fxb"},
             prop(QM_PROP, "fxb", "8.0", "2.4")),
            ("pass4.frag", 0.5, {"fxc": "fxc"},
             prop(QM_PROP, "fxc", "18.0", "1.5")),
            ("pass5.frag", None, {"fxd": "fxd"}, QM_FINAL),
        ],
        "targets": ["fxa", "fxb", "fxc", "fxd", None],
    },
    "vision": {
        "desc": ("Vision-model HUD look from classical CV: a saliency "
                 "field (centre-surround contrast, colour uniqueness, "
                 "skin prior) is fitted per region by blob moments, so "
                 "boxes, labels, pose skeleton and face rings track the "
                 "salient subject. Stylised overlay only - no AI model, "
                 "no real object or face detection. Independent "
                 "counterpart of the BASKl tool \"Vision\", written from "
                 "scratch. Not affiliated with or endorsed by BASKl."),
        "passes": [
            ("pass1.frag", 0.5, None, VS_PASS1),
            ("pass2.frag", 0.25, {"fxa": "fxa"}, VS_PASS2),
            ("pass3.frag", None, {"fxb": "fxb"}, VS_FINAL),
        ],
        "targets": ["fxa", "fxb", None],
    },
    "concept-buddy": {
        "desc": ("Realtime concept-render look with classical CV: a "
                 "GrabCut-style subject matte and pseudo-depth field "
                 "drive packshot backdrop and contact shadow, character "
                 "rim, matte-painting atmosphere and sketch/VJ workflows "
                 "over anisotropic Kuwahara paint and Lab palette "
                 "quantisation. No AI model; prompt styles are preset "
                 "looks. Independent counterpart of the BASKl tool "
                 "\"Concept Buddy\", written from scratch. Not affiliated "
                 "with or endorsed by BASKl."),
        "passes": [
            ("pass1.frag", 0.5, None, CB_PASS1),
            ("pass2.frag", 0.25, None, CB_PASS2),
            ("pass3.frag", 0.25, None, SUBJECT_LIB + SUBJECT_PASS),
            ("pass4.frag", 0.25, {"fxc": "fxc"},
             SUBJECT_LIB + SUBJECT_PROP),
            ("pass5.frag", None,
             {"fxa": "fxa", "fxb": "fxb", "fxd": "fxd"}, CB_FINAL),
        ],
        "targets": ["fxa", "fxb", "fxc", "fxd", None],
    },
    "diffusae": {
        "desc": ("Redraws the layer in a chosen prompt-look style with "
                 "classical CV conditioning: subject matte, pseudo-depth "
                 "and Canny-style edge fields guide anisotropic Kuwahara "
                 "abstraction, Lab palette quantisation and "
                 "structure-following detail, per model mode (depth, "
                 "scribble, canny, illusion, temporal). No AI model; "
                 "prompts are preset looks. Independent counterpart of "
                 "the BASKl tool \"Diffusae\", written from scratch. Not "
                 "affiliated with or endorsed by BASKl."),
        "passes": [
            ("pass1.frag", 0.5, None, DF_PASS1),
            ("pass2.frag", 0.25, None, CB_PASS2),
            ("pass3.frag", 0.25, None, SUBJECT_LIB + SUBJECT_PASS),
            ("pass4.frag", 0.25, {"fxc": "fxc"},
             SUBJECT_LIB + SUBJECT_PROP),
            ("pass5.frag", None,
             {"fxa": "fxa", "fxb": "fxb", "fxd": "fxd"}, DF_FINAL),
        ],
        "targets": ["fxa", "fxb", "fxc", "fxd", None],
    },
    "ai-relight": {
        "desc": ("Adds up to three virtual 3D lights using classical CV: "
                 "a subject-aware pseudo-depth field (matte, saliency, "
                 "focus and position cues, bilaterally propagated) gives "
                 "surface normals, Retinex albedo separation removes the "
                 "original shading, and GGX specular, depth-ray shadows "
                 "and skin subsurface wrap rebuild the light. No AI "
                 "model. Independent counterpart of the BASKl tool "
                 "\"AI Relight\", written from scratch. Not affiliated "
                 "with or endorsed by BASKl."),
        "passes": [
            ("pass1.frag", 0.5, None, RL_PASS1),
            ("pass2.frag", 0.25, {"fxa": "fxa"},
             SUBJECT_LIB + RL_PASS2),
            ("pass3.frag", 0.5, {"fxb": "fxb"},
             SUBJECT_LIB + RL_PASS3),
            ("pass4.frag", None, {"fxa": "fxa", "fxc": "fxc"}, RL_FINAL),
        ],
        "targets": ["fxa", "fxb", "fxc", None],
    },
    "ai-color-match-pro": {
        "desc": ("Matches this layer to a reference layer with classical "
                 "colour statistics in CIE Lab: full covariance "
                 "(whitening/colouring) moment matching plus per-channel "
                 "histogram CDF, zone and palette matching, skin "
                 "protection and Lab gamut handling; built-in style "
                 "targets when no reference is connected. No AI model. "
                 "Independent counterpart of the BASKl tool \"AI Color "
                 "Match Pro\", written from scratch. Not affiliated with "
                 "or endorsed by BASKl."),
        "passes": [
            ("pass1.frag", 0.25, None, CM_PASS1),
            ("pass2.frag", 0.25, None, CM_PASS2),
            ("pass3.frag", None, {"fxa": "fxa", "fxb": "fxb"}, CM_FINAL),
        ],
        "targets": ["fxa", "fxb", None],
    },
    "cinematch": {
        "desc": ("Matches footage to a target camera profile or reference "
                 "layer with classical colour statistics in CIE Lab: "
                 "full covariance moment matching plus per-channel "
                 "histogram CDF from the reference (built-in target when "
                 "none is connected), source/target profiles, exposure "
                 "and white balance, false-colour guides and HSL "
                 "refinement. Approximation - no sensor profiles or AI "
                 "model. Independent counterpart of the FilmConvert tool "
                 "\"Cinematch\", written from scratch. Not affiliated "
                 "with or endorsed by FilmConvert."),
        "passes": [
            ("pass1.frag", 0.25, None, CN_PASS1),
            ("pass2.frag", 0.25, None, CN_PASS2),
            ("pass3.frag", None, {"fxa": "fxa", "fxb": "fxb"}, CN_FINAL),
        ],
        "targets": ["fxa", "fxb", None],
    },
}


def main():
    for slug, spec in PLUGINS.items():
        folder = os.path.join(ROOT, "plugins", slug)
        manifest_path = os.path.join(folder, "plugin.json")
        manifest = json.load(open(manifest_path))
        old_passes = manifest["passes"]
        # Header/tail come from the current final pass (shared + bf/bk
        # helpers, v3 finishing wrapper).  Intermediate heads come from
        # the current first pass.
        final_text = open(os.path.join(
            folder, old_passes[-1]["shader"])).read()
        first_text = open(os.path.join(
            folder, old_passes[0]["shader"])).read()
        head_final = head_of(final_text)
        head_mid = head_of(first_text)
        tail = tail_of(final_text)
        new_passes = []
        for idx, (fname, scale, inputs, code) in enumerate(spec["passes"]):
            last = idx == len(spec["passes"]) - 1
            head = head_final if last else head_mid
            body = head + CV_LIB + code
            if last:
                body += tail
            with open(os.path.join(folder, fname), "w") as fh:
                fh.write(body)
            entry = {"shader": fname}
            target = spec["targets"][idx]
            if target:
                entry["target"] = target
            if scale:
                entry["scale"] = scale
            if inputs:
                entry["inputs"] = inputs
            new_passes.append(entry)
        manifest["passes"] = new_passes
        if slug == "diffusae":
            manifest["uses"] = ["history"]
        manifest["version"] = "3.2.0"
        desc = spec["desc"]
        assert len(desc) <= 512, (slug, len(desc))
        manifest["description"]["en"] = desc
        manifest["description"]["pt-BR"] = desc
        with open(manifest_path, "w") as fh:
            json.dump(manifest, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        print(slug, "passes", len(new_passes), "desc", len(desc))


if __name__ == "__main__":
    main()
