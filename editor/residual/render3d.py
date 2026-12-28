"""Element scene renderer + R32F depth + linear F16 + Metal compute
particles (residual slice D, item 4).

Reference implementation of the scene-pass contract fixed in
``shared/cpp/scene_pass.h`` (patch 0010): colour RGBA16F linear
premultiplied, depth R32F linear distance (sky = +inf), normal
RGBA16F (view normal + roughness).  The host implementation is
``shared/cpp/scene_pass.cpp`` (patch 0039), a CPU rasteriser over
the same triangle soup DrawModel consumes, wired into the
``aurea_depth_map`` child so sceneDepth effects sample a real depth
producer instead of an 8-bit layer image.  This module mirrors the
maths (projection, barycentric depth, per-material PBR) so golden
vectors pin both.

Metal compute particles: ``METAL_PARTICLE_KERNEL`` is the MSL
source the iOS shell compiles at runtime (patch 0039,
``ios/native/metal_particles.mm``) and registers as the SimBackend;
``step_bodies_cpu`` mirrors simulation.h StepBodies, which the
kernel transcribes statement for statement.  The kernel cannot be
compiled or run here (no Metal toolchain/device): that is not-run,
and the CPU step remains the fallback everywhere.
"""
from __future__ import annotations

import math
import struct

INF = float("inf")


# ------------------------------------------------------------ F16 linear

def f16_encode(value):
    """float -> IEEE half bits (round-to-nearest-even via struct)."""
    return struct.unpack("<H", struct.pack("<e", float(value)))[0]


def f16_decode(bits):
    return struct.unpack("<e", struct.pack("<H", bits & 0xFFFF))[0]


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(c):
    c = max(c, 0.0)
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def tonemap_shoulder(x):
    """color_lut.h TonemapShoulder: identity <=1, asymptote 1.5."""
    if x <= 1.0:
        return x
    return 1.0 + 0.5 * (1.0 - math.exp(-(x - 1.0) / 1.5))


def linear_surface_pixel(rgba8):
    """sRGB8 premultiplied -> linear F16 premultiplied (entry), and
    the exit transform back.  Returns (f16_bits[4], roundtrip8[4])
    where roundtrip applies tonemap shoulder + sRGB encode, the
    exact pair the F16 surface switch in engine.cpp performs."""
    r, g, b, a = (v / 255.0 for v in rgba8)
    lin = [srgb_to_linear(c) for c in (r, g, b)] + [a]
    bits = [f16_encode(c) for c in lin]
    back = [linear_to_srgb(tonemap_shoulder(f16_decode(bits[i])))
            for i in range(3)] + [f16_decode(bits[3])]
    return bits, [max(0, min(255, round(c * 255))) for c in back]


# ------------------------------------------------------------ PBR (pbr.h)

def pbr_specular(n, l, v, roughness, metallic, base):
    """GGX specular * NdotL per channel; mirrors am::pbr::Specular."""
    def dot(a, b):
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    r = min(1.0, max(0.01, roughness)) if math.isfinite(roughness) else 1.0
    m = min(1.0, max(0.0, metallic)) if math.isfinite(metallic) else 0.0
    ndl = max(0.0, dot(n, l))
    if ndl <= 0:
        return [0.0, 0.0, 0.0]
    ndv = max(1e-6, dot(n, v))
    h = [v[i] + l[i] for i in range(3)]
    hl = math.sqrt(dot(h, h))
    if not hl > 0 or not math.isfinite(hl):
        return [0.0, 0.0, 0.0]
    h = [x / hl for x in h]
    ndh = max(0.0, dot(n, h))
    vdh = max(0.0, dot(v, h))
    a = r * r
    a2 = a * a
    denom = ndh * ndh * (a2 - 1.0) + 1.0
    d_ggx = a2 / (math.pi * denom * denom) if denom else 0.0
    k = (r + 1.0) ** 2 / 8.0
    g = (ndl / (ndl * (1 - k) + k)) * (ndv / (ndv * (1 - k) + k))
    fres_pow = (1.0 - vdh) ** 5
    out = []
    for i in range(3):
        base_c = min(1.0, max(0.0, base[i]))
        f0 = 0.04 * (1 - m) + base_c * m
        fres = f0 + (1 - f0) * fres_pow
        out.append(d_ggx * g * fres / max(4.0 * ndv * ndl, 1e-9) * ndl)
    return out


# ------------------------------------------------------------ scene pass

def project(point, camera, width, height):
    """Shader-world point -> (px, py, linearDepth) or None if behind.

    Camera: {pos, right, down, forward, focal} in shader world
    (pixels, x right, y down, z toward viewer; forward points into
    the scene).  Depth is distance along forward from the camera
    plane, in composition pixels -- the R32F contract.
    """
    rel = [point[i] - camera["pos"][i] for i in range(3)]
    def dot(a, b):
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    depth = dot(rel, camera["forward"])
    if depth <= 1e-6:
        return None
    x = width / 2 + dot(rel, camera["right"]) / depth * camera["focal"]
    y = height / 2 + dot(rel, camera["down"]) / depth * camera["focal"]
    return x, y, depth


def render_scene(instances, camera, width, height, light=None):
    """Software Element scene pass.

    instances: [{triangles: [(p0,p1,p2)], normals: [(n0,n1,n2)] or
    None, material: {baseColor:[r,g,b,a] linear, metallic,
    roughness, emissive:[r,g,b]}}] with points in shader world.
    Returns {color: [(r,g,b,a) linear premul], depth: [float],
    normal: [(nx,ny,nz,roughness)], width, height} row-major.
    Sky depth is +inf, sky colour transparent black.
    """
    light = light or {"dir": [0.0, 0.0, 1.0], "color": [1, 1, 1],
                      "intensity": 1.0, "ambient": 0.35}
    color = [(0.0, 0.0, 0.0, 0.0)] * (width * height)
    depth = [INF] * (width * height)
    normal = [(0.0, 0.0, 0.0, 1.0)] * (width * height)
    view = [0.0, 0.0, 1.0]  # toward viewer in shader world
    for inst in instances:
        mat = inst.get("material") or {}
        base = mat.get("baseColor") or [1, 1, 1, 1]
        metallic = mat.get("metallic", 0.0)
        roughness = mat.get("roughness", 0.5)
        emissive = mat.get("emissive") or [0, 0, 0]
        tris = inst["triangles"]
        norms = inst.get("normals")
        for ti, tri in enumerate(tris):
            proj = [project(p, camera, width, height) for p in tri]
            if any(p is None for p in proj):
                continue  # near-plane clip is host-side; reference drops
            (x0, y0, d0), (x1, y1, d1), (x2, y2, d2) = proj
            area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
            if area == 0:
                continue
            if norms and norms[ti]:
                ns = norms[ti]
            else:
                u = [tri[1][i] - tri[0][i] for i in range(3)]
                v = [tri[2][i] - tri[0][i] for i in range(3)]
                n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2],
                     u[0] * v[1] - u[1] * v[0]]
                ln = math.sqrt(sum(c * c for c in n)) or 1.0
                ns = [[c / ln for c in n]] * 3
            min_x = max(0, int(math.floor(min(x0, x1, x2))))
            max_x = min(width - 1, int(math.ceil(max(x0, x1, x2))))
            min_y = max(0, int(math.floor(min(y0, y1, y2))))
            max_y = min(height - 1, int(math.ceil(max(y0, y1, y2))))
            for py in range(min_y, max_y + 1):
                for px in range(min_x, max_x + 1):
                    cx, cy = px + 0.5, py + 0.5
                    w0 = ((x1 - cx) * (y2 - cy) - (y1 - cy) * (x2 - cx)) / area
                    w1 = ((x2 - cx) * (y0 - cy) - (y2 - cy) * (x0 - cx)) / area
                    w2 = 1.0 - w0 - w1
                    if w0 < 0 or w1 < 0 or w2 < 0:
                        continue
                    # Perspective-correct depth via 1/d interpolation.
                    inv = w0 / d0 + w1 / d1 + w2 / d2
                    d = 1.0 / inv if inv > 0 else INF
                    idx = py * width + px
                    if d >= depth[idx]:
                        continue
                    n = [w0 * ns[0][i] + w1 * ns[1][i] + w2 * ns[2][i]
                         for i in range(3)]
                    ln = math.sqrt(sum(c * c for c in n)) or 1.0
                    n = [c / ln for c in n]
                    if n[2] < 0:
                        n = [-c for c in n]
                    ndl = max(0.0, sum(n[i] * light["dir"][i]
                                       for i in range(3)))
                    diffuse = (light["ambient"] + light["intensity"] * ndl
                               * (1.0 - metallic))
                    spec = pbr_specular(n, light["dir"], view, roughness,
                                        metallic, base[:3])
                    a = base[3] if len(base) > 3 else 1.0
                    rgb = [(base[i] * diffuse + spec[i] * light["intensity"]
                            + emissive[i]) * a for i in range(3)]
                    depth[idx] = d
                    color[idx] = (rgb[0], rgb[1], rgb[2], a)
                    normal[idx] = (n[0], n[1], n[2], roughness)
    return {"color": color, "depth": depth, "normal": normal,
            "width": width, "height": height}


def box_instance(center, size, material):
    """Axis-aligned box as 12 triangles (Element cloner primitive)."""
    cx, cy, cz = center
    hx, hy, hz = (s / 2 for s in size)
    c = [(cx + dx, cy + dy, cz + dz)
         for dz in (-hz, hz) for dy in (-hy, hy) for dx in (-hx, hx)]
    # c index: z*4 + y*2 + x ; faces wound outward.
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1),
             (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    tris = []
    for a, b, cc, d in faces:
        tris.append((c[a], c[b], c[cc]))
        tris.append((c[a], c[cc], c[d]))
    return {"triangles": tris, "material": material}


def depth_to_r32f_bytes(depth):
    """R32F target bytes: little-endian float32 per texel."""
    return struct.pack("<%df" % len(depth), *depth)


# ------------------------------------------------------------ Metal sim

# MSL transcription of simulation.h StepBodies (integration half;
# pair collisions run as a second kernel over the same buffers so
# the i<j snapshot semantics hold).  Compiled at runtime by the iOS
# shell; NOT compiled or executed in this environment (not-run).
METAL_PARTICLE_KERNEL = r"""
#include <metal_stdlib>
using namespace metal;

struct BodyParams {
    int count;
    float gravity, gravityAngle, gravityScale, ground;
    float restitution, friction, linearDamping, angularDamping;
    float spawnStagger, timeDivider;
};

// buffers: bodies pos.xy vel.xy | spin rot omega squash alpha |
//          aux radius kind shape seedv | force radius kind alpha invMass
kernel void step_bodies(device float4* bodies [[buffer(0)]],
                        device float4* spin   [[buffer(1)]],
                        device float4* aux    [[buffer(2)]],
                        device float4* force  [[buffer(3)]],
                        constant BodyParams& p [[buffer(4)]],
                        constant float& dtIn  [[buffer(5)]],
                        constant float& time  [[buffer(6)]],
                        uint i [[thread_position_in_grid]]) {
    if ((int)i >= p.count) return;
    float dt = clamp(isfinite(dtIn) ? dtIn : 1.0f / 30.0f,
                     0.0001f, 0.05f) / max(p.timeDivider, 0.1f);
    float ax = sin(p.gravityAngle) * p.gravity * p.gravityScale / 1080.0f;
    float ay = -cos(p.gravityAngle) * p.gravity * p.gravityScale / 1080.0f;
    float damp = exp(-p.linearDamping * 0.016f * dt);
    float angDamp = exp(-p.angularDamping * 0.022f * dt);
    float4 body = bodies[i];
    float4 sp = spin[i];
    float rad = aux[i].x;
    float delay = float(i) * p.spawnStagger;
    float alpha = clamp((time - delay) / 0.12f, 0.0f, 1.0f);
    alpha = alpha * alpha * (3.0f - 2.0f * alpha);
    sp.w = alpha;
    force[i].z = alpha;
    if (time > delay) {
        body.z = (body.z + ax * dt) * damp;
        body.w = (body.w + ay * dt) * damp;
        body.x += body.z * dt;
        body.y += body.w * dt;
        sp.y *= angDamp;
        sp.x += sp.y * dt;
        sp.z *= exp(-9.0f * dt);
        float rest = clamp(p.restitution, 0.0f, 0.98f);
        float fric = clamp(p.friction, 0.0f, 1.0f);
        if (body.y > p.ground - rad) {
            float impact = body.w;
            body.y = p.ground - rad;
            if (impact > 0.055f && rest > 0.03f) {
                body.w = -impact * rest;
                body.z *= 1.0f - fric * 0.35f;
                sp.z = clamp(impact * 1.2f, 0.0f, 1.0f) * 0.5f;
            } else {
                body.w = 0.0f;
                body.z *= exp(-fric * 7.0f * dt);
                float roll = body.z / max(rad, 0.004f);
                sp.y += (roll - sp.y) * clamp(fric * 9.0f * dt, 0.0f, 1.0f);
                if (fabs(body.z) < 0.004f) body.z = 0.0f;
            }
        }
        if (body.x < rad) { body.x = rad; if (body.z < 0) body.z = -body.z * rest; }
        if (body.x > 1.7778f - rad) {
            body.x = 1.7778f - rad;
            if (body.z > 0) body.z = -body.z * rest;
        }
        if (!isfinite(body.x)) body.x = 0.8889f;
        if (!isfinite(body.y)) body.y = 0.5f;
        if (!isfinite(body.z)) body.z = 0.0f;
        if (!isfinite(body.w)) body.w = 0.0f;
    }
    bodies[i] = body;
    spin[i] = sp;
}
"""


def step_bodies_cpu(state, params, dt, time):
    """Mirror of simulation.h StepBodies integration (no pair
    collisions; golden vectors use non-overlapping bodies, and the
    collision half is already covered by particle_sim_check)."""
    bodies = state["bodies"]
    spin = state["spin"]
    aux = state["aux"]
    force = state["force"]
    count = min(params.get("count", 16), len(bodies) // 4)
    dt = min(0.05, max(0.0001, dt if math.isfinite(dt) else 1 / 30)) \
        / max(params.get("timeDivider", 1.0), 0.1)
    ax = math.sin(params["gravityAngle"]) * params["gravity"] \
        * params.get("gravityScale", 1) / 1080.0
    ay = -math.cos(params["gravityAngle"]) * params["gravity"] \
        * params.get("gravityScale", 1) / 1080.0
    damp = math.exp(-params.get("linearDamping", 0) * 0.016 * dt)
    ang_damp = math.exp(-params.get("angularDamping", 0) * 0.022 * dt)
    for i in range(count):
        x, y, vx, vy = bodies[i * 4:i * 4 + 4]
        rad = aux[i * 4]
        delay = i * params.get("spawnStagger", 0.06)
        alpha = min(1.0, max(0.0, (time - delay) / 0.12))
        alpha = alpha * alpha * (3 - 2 * alpha)
        spin[i * 4 + 3] = alpha
        force[i * 4 + 2] = alpha
        if time <= delay:
            continue
        vx = (vx + ax * dt) * damp
        vy = (vy + ay * dt) * damp
        x += vx * dt
        y += vy * dt
        spin[i * 4 + 1] *= ang_damp
        spin[i * 4] += spin[i * 4 + 1] * dt
        spin[i * 4 + 2] *= math.exp(-9.0 * dt)
        rest = min(0.98, max(0.0, params.get("restitution", 0.58)))
        fric = min(1.0, max(0.0, params.get("friction", 0.45)))
        if y > params.get("ground", 0.88) - rad:
            impact = vy
            y = params.get("ground", 0.88) - rad
            if impact > 0.055 and rest > 0.03:
                vy = -impact * rest
                vx *= 1.0 - fric * 0.35
                spin[i * 4 + 2] = min(1.0, max(0.0, impact * 1.2)) * 0.5
            else:
                vy = 0.0
                vx *= math.exp(-fric * 7.0 * dt)
                roll = vx / max(rad, 0.004)
                spin[i * 4 + 1] += (roll - spin[i * 4 + 1]) * \
                    min(1.0, max(0.0, fric * 9.0 * dt))
                if abs(vx) < 0.004:
                    vx = 0.0
        if x < rad:
            x = rad
            if vx < 0:
                vx = -vx * rest
        if x > 1.7778 - rad:
            x = 1.7778 - rad
            if vx > 0:
                vx = -vx * rest
        bodies[i * 4:i * 4 + 4] = [
            x if math.isfinite(x) else 0.8889,
            y if math.isfinite(y) else 0.5,
            vx if math.isfinite(vx) else 0.0,
            vy if math.isfinite(vy) else 0.0]
    return state
