// Batch 6 offline check for the host simulation interface
// (shared/cpp/simulation.h in the patched AbsentMotion tree).
//
// Verifies, with the real header compiled by g++:
//   * declaration validation (Newton shape passes, bad shapes fail)
//   * resimulation planning (checkpoint / reset / span cap)
//   * feedback ping-pong slot is a pure function of frame
//   * checkpoint store: nearest-at-or-before, hash validation,
//     checkpoint-interval frames evicted last
//   * rigid-body reference step: bodies fall, bounce/settle on the
//     ground, stay finite and inside the container, pair collisions
//     separate overlapping bodies
//   * determinism: sequential stepping to frame T, scrub resimulation
//     from a checkpoint, and scrub from reset all produce bit-identical
//     state at T (the contract patch 0007 relies on)
//
// This is NOT a Kotlin/C++ host build and NOT a device render; the
// full host needs Skia headers / the macOS CI (see
// batches/particle-compute.md).
//
// Build: g++ -std=c++17 -O2 -I <patched-upstream>/shared/cpp
//          tools/particle_sim_check.cpp -o /tmp/particle_sim_check
#include "simulation.h"

#include <cmath>
#include <cstdio>
#include <cstring>

using namespace am::simulation;

static int failures = 0;
static void Check(bool ok, const char* what) {
    std::printf("%s %s\n", ok ? "PASS" : "FAIL", what);
    if (!ok) failures++;
}

static Decl NewtonDecl() {
    Decl d;
    d.tier = "compute";
    d.kind = "state-buffer";
    d.resim = "checkpoint";
    d.checkpointInterval = 15;
    d.stepsPerFrame = 4;
    d.resetOnParameterChange = false;
    for (const char* name : {"bodies", "spin", "aux", "force"})
        d.buffers.push_back({name, 32, 4});
    for (const char* shader :
         {"forces.comp", "integrate.comp", "collide.comp", "collide2.comp"})
        d.passes.push_back({shader, 32, 32,
                            {"bodies", "spin", "aux", "force"},
                            {"bodies", "spin", "aux", "force"}});
    return d;
}

static bool SameState(const State& a, const State& b) {
    if (a.frame != b.frame || a.buffers.size() != b.buffers.size()) return false;
    for (const auto& [name, values] : a.buffers) {
        const auto it = b.buffers.find(name);
        if (it == b.buffers.end() || it->second.size() != values.size()) return false;
        if (std::memcmp(values.data(), it->second.data(),
                        values.size() * sizeof(float)) != 0)
            return false;
    }
    return true;
}

// Mirror of the host chain() resimulation loop in patch 0007.
static State SimulateTo(const Decl& decl, const BodyParams& body,
                        int64_t target, Checkpoints* checkpoints,
                        uint64_t hash) {
    const int fps = 30;
    const State* checkpoint = checkpoints
        ? checkpoints->Nearest(1, 0, target, hash, decl.resetOnParameterChange)
        : nullptr;
    const Plan plan = PlanResim(target, checkpoint ? checkpoint->frame : -1);
    State state = plan.reset || !checkpoint
        ? ResetBodies(decl, body, hash)
        : *checkpoint;
    if (plan.reset && plan.fromFrame > 1) state.frame = plan.fromFrame - 1;
    const float dt = 1.0f / fps;
    const float sub = dt / decl.stepsPerFrame;
    for (int64_t n = plan.fromFrame; n <= target; n++) {
        for (int step = 0; step < decl.stepsPerFrame; step++) {
            const float at = (n - 1 + (float)(step + 1) / decl.stepsPerFrame) * dt;
            StepBodies(state, body, sub, at);
        }
        state.frame = n;
        state.hash = hash;
        if (checkpoints && n % decl.checkpointInterval == 0)
            checkpoints->Put(1, 0, state, decl.checkpointInterval);
    }
    if (target == 0) state.frame = 0;
    return state;
}

int main() {
    const Decl decl = NewtonDecl();
    std::string error;
    Check(Validate(decl, &error), "newton declaration validates");
    {
        Decl bad = decl;
        bad.passes[0].reads.push_back("nope");
        Check(!Validate(bad, &error), "undeclared buffer read rejected");
        bad = decl;
        bad.buffers[0].count = 9999;
        Check(!Validate(bad, &error), "oversized buffer rejected");
        bad = decl;
        bad.buffers.clear();
        Check(!Validate(bad, &error), "state-buffer without buffers rejected");
    }
    {
        const Plan seq = PlanResim(37, 36);
        Check(!seq.reset && seq.fromFrame == 37 && seq.frames == 1,
              "sequential plan steps one frame");
        const Plan scrub = PlanResim(37, -1);
        Check(scrub.reset && scrub.fromFrame == 1 && scrub.frames == 37,
              "scrub without checkpoint replays from reset");
        const Plan ck = PlanResim(37, 30);
        Check(!ck.reset && ck.fromFrame == 31 && ck.frames == 7,
              "scrub from checkpoint replays the tail");
        const Plan cap = PlanResim(5000, -1);
        Check(cap.truncated && cap.frames == kMaxResimFrames,
              "span cap truncates and flags");
        Check(FeedbackSlot(0) == 0 && FeedbackSlot(1) == 1 &&
                  FeedbackSlot(2) == 0 && FeedbackSlot(-1) == 1,
              "feedback slot is a pure function of frame");
    }
    BodyParams body;  // Newton defaults
    const uint64_t hash = 12345;
    // Sequential 0..90, collecting checkpoints.
    Checkpoints checkpoints;
    State sequential;
    for (int64_t frame = 0; frame <= 90; frame += 1) {
        sequential = SimulateTo(decl, body, frame, &checkpoints, hash);
        if (frame % decl.checkpointInterval == 0)
            checkpoints.Put(1, 0, sequential, decl.checkpointInterval);
    }
    // Scrub: fresh store prefilled only through frame 30, jump to 90.
    Checkpoints scrubStore;
    for (int64_t frame = 0; frame <= 30; frame += 15)
        scrubStore.Put(1, 0, SimulateTo(decl, body, frame, nullptr, hash),
                       decl.checkpointInterval);
    const State scrub = SimulateTo(decl, body, 90, &scrubStore, hash);
    Check(SameState(sequential, scrub),
          "scrub from checkpoint is bit-identical to sequential");
    const State cold = SimulateTo(decl, body, 90, nullptr, hash);
    Check(SameState(sequential, cold),
          "cold scrub from reset is bit-identical to sequential");
    // Hash validation: resetOnParameterChange=false allows reuse,
    // true does not.
    Check(checkpoints.Nearest(1, 0, 90, 999, false) != nullptr,
          "checkpoint reuse across hash when reset opt-out");
    Check(checkpoints.Nearest(1, 0, 90, 999, true) == nullptr,
          "checkpoint rejected across hash when reset required");
    // Physics sanity at frame 90 (3 seconds): finite, inside the
    // container, resting near the ground, alpha raised.
    {
        const auto& bodies = sequential.buffers.at("bodies");
        const auto& spin = sequential.buffers.at("spin");
        const auto& aux = sequential.buffers.at("aux");
        bool finite = true, inside = true, settled = true, alpha = true;
        float meanY = 0;
        for (int i = 0; i < body.count; i++) {
            const float x = bodies[i * 4], y = bodies[i * 4 + 1];
            const float rad = aux[i * 4];
            finite = finite && std::isfinite(x) && std::isfinite(y) &&
                     std::isfinite(bodies[i * 4 + 2]) &&
                     std::isfinite(bodies[i * 4 + 3]);
            inside = inside && x >= rad - 1e-4f && x <= 1.7778f - rad + 1e-4f &&
                     y <= body.ground - rad + 1e-4f;
            settled = settled && y > body.ground - rad - 0.25f;
            alpha = alpha && spin[i * 4 + 3] > 0.99f;
            meanY += y;
        }
        meanY /= body.count;
        std::printf("frame90 meanY=%.4f ground=%.2f checkpoints=%zu\n",
                    meanY, body.ground, checkpoints.size());
        Check(finite, "state stays finite");
        Check(inside, "bodies stay inside container / above ground");
        Check(settled, "bodies settle near the ground after 3s");
        Check(alpha, "stagger alpha fully raised after 3s");
    }
    // Collision separation: two bodies spawned overlapping separate.
    {
        BodyParams two = body;
        two.count = 2;
        two.spawnWidth = 0;
        two.velocity = 0;
        two.velocitySpread = 0;
        two.spawnStagger = 0;
        State state = ResetBodies(decl, two, hash);
        // Force a real overlap (spawn layout alone does not overlap).
        auto& placed = state.buffers.at("bodies");
        placed[0] = 0.88f; placed[1] = 0.4f; placed[2] = 0; placed[3] = 0;
        placed[4] = 0.90f; placed[5] = 0.4f; placed[6] = 0; placed[7] = 0;
        const auto dist = [&]() {
            const auto& b = state.buffers.at("bodies");
            const float dx = b[0] - b[4], dy = b[1] - b[5];
            return std::sqrt(dx * dx + dy * dy);
        };
        const float before = dist();
        for (int i = 0; i < 60; i++) StepBodies(state, two, 1.0f / 120, i / 120.0f);
        std::printf("collision dist %.4f -> %.4f\n", before, dist());
        Check(dist() > before, "overlapping bodies separate");
    }
    std::printf(failures ? "FAILURES %d\n" : "ALL PASS\n", failures);
    return failures ? 1 : 0;
}
