// Added 2026-12-28 (aurea-plugins editor, patch 0042): scene-resident
// AE native effect registry. See ae_native_effect.h. AbsentMotion is
// Apache-2.0; LICENSE/NOTICE preserved.
#include "ae_native_effect.h"

#include <mutex>
#include <utility>

namespace am {
namespace {
std::mutex gLock;
AeNativeRenderer gRenderer;
AeNativeKnown gKnown;
}  // namespace

void RegisterAeNativeRenderer(AeNativeRenderer renderer) {
    std::lock_guard<std::mutex> lock(gLock);
    gRenderer = std::move(renderer);
}

void RegisterAeNativeKnown(AeNativeKnown known) {
    std::lock_guard<std::mutex> lock(gLock);
    gKnown = std::move(known);
}

bool IsAeNativeEffectId(const std::string& id) {
    static const std::string kPrefix = "ae.native.";
    return id.size() > kPrefix.size() &&
           id.compare(0, kPrefix.size(), kPrefix) == 0;
}

bool AeNativeEffectAvailable(const std::string& id) {
    if (!IsAeNativeEffectId(id)) return false;
    AeNativeRenderer renderer;
    AeNativeKnown known;
    {
        std::lock_guard<std::mutex> lock(gLock);
        renderer = gRenderer;
        known = gKnown;
    }
    if (!renderer) return false;
    return !known || known(id);
}

bool RenderAeNativeEffect(const std::string& effectId, int width, int height,
                          float* argb,
                          const std::vector<AeNativeParamValue>& params,
                          double timeSeconds) {
    AeNativeRenderer renderer;
    {
        std::lock_guard<std::mutex> lock(gLock);
        renderer = gRenderer;
    }
    if (!renderer || !argb || width <= 0 || height <= 0) return false;
    return renderer(effectId, width, height, argb, params, timeSeconds);
}

}  // namespace am
