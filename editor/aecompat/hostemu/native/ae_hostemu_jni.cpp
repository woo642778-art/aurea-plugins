// ae_hostemu_jni.cpp -- JNI bridge: AeNativePlugin (Kotlin) -> native
// x86-64 interpreter + PE loader + PF host (x86_64.cpp / pe_pf.cpp).
// Built as its own libaehostemu.so with exceptions enabled (amengine
// is -fno-exceptions, so this cannot live inside it).
//
// iOS W^X: pure interpreter, guest bytes are data only; no JIT, no
// writable+executable pages.  See README-native.md.
#include <jni.h>
#include "ae_hostemu/pe_pf.h"
#include "ae_native_effect.h"
#include <cstdio>
#include <cstring>
#include <map>
#include <memory>
#include <mutex>

namespace {
std::vector<uint8_t> bytes_of(JNIEnv* env, jbyteArray arr) {
    jsize n = env->GetArrayLength(arr);
    std::vector<uint8_t> v(n);
    env->GetByteArrayRegion(arr, 0, n, (jbyte*)v.data());
    return v;
}
std::string json_escape(const std::string& s) {
    std::string out;
    for (char c : s) {
        if (c == '"' || c == '\\') { out += '\\'; out += c; }
        else if (c == '\n') out += "\\n";
        else if ((unsigned char)c < 0x20) {
            char buf[8];
            snprintf(buf, sizeof(buf), "\\u%04x", c);
            out += buf;
        } else out += c;
    }
    return out;
}
struct Session {
    hostemu::PeRuntime rt;
    hostemu::NativeAeHost* host = nullptr;
    hostemu::PeReport report;
    ~Session() { delete host; }
};
Session* open_session(const std::vector<uint8_t>& data) {
    auto* s = new Session();
    s->report = s->rt.load_pe(data);
    auto em = s->rt.resolve_export("EffectMain");
    if (!em) {
        delete s;
        throw std::runtime_error("no EffectMain export");
    }
    s->host = new hostemu::NativeAeHost(s->rt, *em);
    return s;
}
}  // namespace

// ---- Scene-resident effect sessions (patch 0042) ----
// Kotlin registers each imported plug-in once under its effect id;
// the renderer installed into amengine's registry (ae_native_effect.h)
// then runs the guest from chain() on every frame the layer renders.
// Sessions persist across frames so GLOBAL/sequence data and the
// interpreter state behave like a resident AE effect; a per-session
// mutex serialises renders (the guest is single-threaded state).
namespace {
struct RegisteredEffect {
    std::unique_ptr<Session> session;
    std::mutex lock;
    bool sequence_started = false;
};
std::mutex gRegistryLock;
std::map<std::string, std::shared_ptr<RegisteredEffect>> gRegistry;

bool render_registered(const std::string& effectId, int width, int height,
                       float* argb,
                       const std::vector<am::AeNativeParamValue>& params,
                       double timeSeconds) {
    std::shared_ptr<RegisteredEffect> entry;
    {
        std::lock_guard<std::mutex> lock(gRegistryLock);
        auto it = gRegistry.find(effectId);
        if (it == gRegistry.end()) return false;
        entry = it->second;
    }
    std::lock_guard<std::mutex> lock(entry->lock);
    try {
        auto* host = entry->session->host;
        if (!entry->sequence_started) {
            host->send("SEQUENCE_SETUP");
            entry->sequence_started = true;
        }
        host->time_seconds = timeSeconds;
        for (const auto& p : params) host->set_param_at(p.index, p.v.data());
        std::vector<float> in(argb, argb + (size_t)width * height * 4);
        std::vector<float> out = host->render(in, width, height);
        if (out.size() != in.size()) return false;
        std::memcpy(argb, out.data(), out.size() * sizeof(float));
        return true;
    } catch (const std::exception&) {
        return false;
    }
}

bool known_registered(const std::string& effectId) {
    std::lock_guard<std::mutex> lock(gRegistryLock);
    return gRegistry.count(effectId) != 0;
}
}  // namespace

extern "C" {

// Probe: load + ABOUT/GLOBAL_SETUP/PARAMS_SETUP, return JSON report.
JNIEXPORT jstring JNICALL
Java_app_absentmotion_aecompat_AeNativePlugin_nativeProbe(
    JNIEnv* env, jobject, jbyteArray plugin) {
    try {
        Session* s = open_session(bytes_of(env, plugin));
        std::string about = s->host->about();
        auto gs = s->host->global_setup();
        auto params = s->host->params_setup();
        std::string out = "{\"about\":\"" + json_escape(about) +
                          "\",\"myVersion\":" + std::to_string(gs.my_version) +
                          ",\"outFlags\":" + std::to_string(gs.out_flags) +
                          ",\"imports\":" + std::to_string(s->report.imports) +
                          ",\"params\":[";
        for (size_t i = 0; i < params.size(); ++i) {
            if (i) out += ",";
            // Patch 0042: full parameter schema so the host can
            // build a real parameter UI (defaults, ranges, popup
            // choices, colour/point components) for the scene
            // effect stack. Additive fields; older readers ignore.
            const auto& p = params[i];
            char buf[512];
            snprintf(buf, sizeof(buf),
                     "%g,\"default\":%g,\"min\":%g,\"max\":%g,"
                     "\"sliderMin\":%g,\"sliderMax\":%g,"
                     "\"value2\":%g,\"value3\":%g,\"value4\":%g,"
                     "\"default2\":%g,\"default3\":%g,\"default4\":%g,"
                     "\"paramId\":%d,\"numChoices\":%d",
                     p.value, p.dephault, p.valid_min, p.valid_max,
                     p.slider_min, p.slider_max, p.value2, p.value3,
                     p.value4, p.dephault2, p.dephault3, p.dephault4,
                     p.param_id, p.num_choices);
            out += "{\"name\":\"" + json_escape(p.name) +
                   "\",\"type\":\"" + p.type_name() +
                   "\",\"value\":" + buf + ",\"names\":\"" +
                   json_escape(p.names) + "\"}";
        }
        out += "],\"missingImports\":[";
        for (size_t i = 0; i < s->rt.missing_imports.size(); ++i) {
            if (i) out += ",";
            out += "\"" + json_escape(s->rt.missing_imports[i]) + "\"";
        }
        out += "],\"missingSuites\":[";
        for (size_t i = 0; i < s->host->missing_suites.size(); ++i) {
            if (i) out += ",";
            out += "\"" + json_escape(s->host->missing_suites[i]) + "\"";
        }
        out += "]}";
        delete s;
        return env->NewStringUTF(out.c_str());
    } catch (const std::exception& e) {
        std::string out = "{\"error\":\"" + json_escape(e.what()) + "\"}";
        return env->NewStringUTF(out.c_str());
    }
}

// Render float ARGB pixels.  paramValues: value per param index
// (index 0 = input layer, ignored); NaN keeps the plug-in default.
JNIEXPORT jfloatArray JNICALL
Java_app_absentmotion_aecompat_AeNativePlugin_nativeRender(
    JNIEnv* env, jobject, jbyteArray plugin, jint width, jint height,
    jfloatArray pixels, jdoubleArray param_values) {
    try {
        Session* s = open_session(bytes_of(env, plugin));
        s->host->about();
        s->host->global_setup();
        auto params = s->host->params_setup();
        s->host->send("SEQUENCE_SETUP");
        if (param_values) {
            jsize n = env->GetArrayLength(param_values);
            std::vector<double> vals(n);
            env->GetDoubleArrayRegion(param_values, 0, n, vals.data());
            for (size_t i = 1; i < params.size() && i < (size_t)n; ++i) {
                if (vals[i] == vals[i])  // not NaN
                    s->host->set_param(params[i].name, vals[i]);
            }
        }
        std::vector<float> in(width * height * 4);
        env->GetFloatArrayRegion(pixels, 0, (jsize)in.size(), in.data());
        auto out = s->host->render(in, width, height);
        s->host->shutdown();
        delete s;
        jfloatArray result = env->NewFloatArray((jsize)out.size());
        env->SetFloatArrayRegion(result, 0, (jsize)out.size(), out.data());
        return result;
    } catch (const std::exception&) {
        return nullptr;
    }
}


// Register (or replace) a plug-in binary under `effectId` and make
// sure the chain() renderer is installed. Returns false when the
// binary does not load / has no EffectMain; the previous session
// for the id is kept in that case.
JNIEXPORT jboolean JNICALL
Java_app_absentmotion_aecompat_AeNativePlugin_nativeRegisterEffect(
    JNIEnv* env, jobject, jstring effectId, jbyteArray plugin) {
    try {
        const char* idChars = env->GetStringUTFChars(effectId, nullptr);
        if (!idChars) return JNI_FALSE;
        std::string id(idChars);
        env->ReleaseStringUTFChars(effectId, idChars);
        auto entry = std::make_shared<RegisteredEffect>();
        entry->session.reset(open_session(bytes_of(env, plugin)));
        entry->session->host->about();
        entry->session->host->global_setup();
        entry->session->host->params_setup();
        {
            std::lock_guard<std::mutex> lock(gRegistryLock);
            gRegistry[id] = entry;
        }
        am::RegisterAeNativeRenderer(render_registered);
        am::RegisterAeNativeKnown(known_registered);
        return JNI_TRUE;
    } catch (const std::exception&) {
        return JNI_FALSE;
    }
}

JNIEXPORT jboolean JNICALL
Java_app_absentmotion_aecompat_AeNativePlugin_nativeEffectRegistered(
    JNIEnv* env, jobject, jstring effectId) {
    const char* idChars = env->GetStringUTFChars(effectId, nullptr);
    if (!idChars) return JNI_FALSE;
    std::string id(idChars);
    env->ReleaseStringUTFChars(effectId, idChars);
    return known_registered(id) ? JNI_TRUE : JNI_FALSE;
}

}  // extern "C"
