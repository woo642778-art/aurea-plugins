// Standalone verification for patch 0039 scene-pass rasteriser.
// Build: g++ -std=c++17 -I <host>/shared/cpp test_scene_pass.cpp
#include "scene_pass.h"
#include <cassert>
#include <cmath>
#include <cstdio>
using namespace am::scenepass;
int main() {
    Buffers b = MakeBuffers(8, 8);
    assert(b.valid && std::isinf(b.depth[0]));
    PassVertex tri[3];
    tri[0].x = 1; tri[0].y = 1; tri[1].x = 7; tri[1].y = 1; tri[2].x = 1; tri[2].y = 7;
    for (auto& v : tri) { v.depth = 100; v.color[0] = 2.0f; v.color[3] = 1; v.roughness = 0.25f; }
    RasterizeTriangle(b, tri);
    const size_t at = 2 * 8 + 2;
    assert(std::fabs(b.depth[at] - 100) < 1e-4);
    assert(std::fabs(b.color[at * 4] - 2.0f) < 1e-5);  // HDR survives
    assert(std::fabs(b.normal[at * 4 + 2] + 1) < 1e-5);
    assert(std::fabs(b.normal[at * 4 + 3] - 0.25f) < 1e-5);
    assert(std::isinf(b.depth[7 * 8 + 7]));  // sky
    // Nearer triangle wins the z-buffer; farther does not overwrite.
    for (auto& v : tri) { v.depth = 50; v.color[0] = 0.5f; }
    RasterizeTriangle(b, tri);
    assert(std::fabs(b.depth[at] - 50) < 1e-4);
    for (auto& v : tri) { v.depth = 200; v.color[0] = 9; }
    RasterizeTriangle(b, tri);
    assert(std::fabs(b.depth[at] - 50) < 1e-4 && b.color[at * 4] < 1);
    // Perspective-correct depth: invW-weighted, not screen-linear.
    Buffers c = MakeBuffers(16, 4);
    PassVertex t2[3];
    t2[0].x = 0; t2[0].y = 0; t2[0].depth = 10; t2[0].invW = 0.1f;
    t2[1].x = 16; t2[1].y = 0; t2[1].depth = 20; t2[1].invW = 0.05f;
    t2[2].x = 0; t2[2].y = 4; t2[2].depth = 10; t2[2].invW = 0.1f;
    RasterizeTriangle(c, t2);
    const float mid = c.depth[1 * 16 + 8];
    assert(mid > 10 && mid < 15);  // biased toward near vertex
    // Half encode known values.
    assert(FloatToHalf(0.0f) == 0x0000);
    assert(FloatToHalf(1.0f) == 0x3c00);
    assert(FloatToHalf(0.5f) == 0x3800);
    assert(FloatToHalf(-2.0f) == 0xc000);
    std::printf("scene_pass ok mid=%.3f\n", mid);
    return 0;
}
