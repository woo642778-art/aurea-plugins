#pragma once

// Added 2026-12-28 (aurea-plugins editor, patch 0042). AbsentMotion
// is Apache-2.0; LICENSE/NOTICE are preserved and this file is an
// addition by the aurea-plugins editor project.
//
// Scene-resident AE native effects: a guest .aex binary imported by
// the user becomes a real entry in a layer's effect stack (effect id
// "ae.native.<sha256-prefix>"), so chain() in effects.cpp runs it on
// every render -- preview, scrub and export -- with the layer's
// animated property values, exactly like a built-in or compat
// effect. There is no matchName catalog substitution: the guest
// binary itself executes in the x86-64 interpreter
// (shared/cpp/ae_hostemu/).
//
// This header is the boundary between the two libraries that cannot
// link each other directly on Android: amengine (effects.cpp,
// -fno-exceptions) owns this registry; libaehostemu (exceptions,
// interpreter + PF host) installs the renderer function pointer and
// the per-plugin sessions behind it. On iOS/PC both halves live in
// one library and the same registration runs. With no renderer
// registered (plug-in file missing, library unavailable) chain()
// leaves the layer input untouched and reports the effect inactive
// through AeNativeEffectAvailable -- never a fake substitute.

#include <array>
#include <cstdint>
#include <functional>
#include <string>
#include <vector>

namespace am {

// One animated parameter value at frame time. `index` is the guest
// PF parameter index (0 is the input layer and is never sent).
// Components follow the host property encoding: scalar/choice/
// checkbox/angle in v[0]; point in v[0..1] (layer pixels); colour in
// v[0..3] as a,r,g,b in 0..1.
struct AeNativeParamValue {
    int index = 0;
    std::array<double, 4> v{0, 0, 0, 0};
};

// Render `effectId` over tightly packed float ARGB pixels
// (width*height*4, unpremultiplied, top-left origin) in place.
// Returns false when the plug-in is not registered or the guest
// failed; the caller then keeps the unmodified input. Called on the
// render thread; implementations serialise guest sessions
// internally. `timeSeconds` is the layer-local time so time-aware
// guests see the frame being rendered.
using AeNativeRenderer = std::function<bool(
    const std::string& effectId, int width, int height, float* argb,
    const std::vector<AeNativeParamValue>& params, double timeSeconds)>;

// Install (or clear with nullptr) the renderer. Exported with
// default visibility so libaehostemu can register across the
// Android library boundary; thread-safe.
#if defined(_WIN32)
#define AM_AE_NATIVE_EXPORT __declspec(dllexport)
#else
#define AM_AE_NATIVE_EXPORT __attribute__((visibility("default")))
#endif
AM_AE_NATIVE_EXPORT void RegisterAeNativeRenderer(AeNativeRenderer renderer);

// True when `id` names a scene-resident native effect, whether or
// not its binary is currently registered.
bool IsAeNativeEffectId(const std::string& id);

// True when a renderer is installed and reports `id` registered.
// The renderer answers through AeNativeRendererKnown below; a null
// known-check means "assume registered" so single-library builds
// that register sessions lazily still render.
using AeNativeKnown = std::function<bool(const std::string& effectId)>;
AM_AE_NATIVE_EXPORT void RegisterAeNativeKnown(AeNativeKnown known);
bool AeNativeEffectAvailable(const std::string& id);

// Run the registered renderer; false when none is installed.
bool RenderAeNativeEffect(const std::string& effectId, int width, int height,
                          float* argb,
                          const std::vector<AeNativeParamValue>& params,
                          double timeSeconds);

}  // namespace am
