// ae_hostemu_jni.cpp -- JNI bridge: AeNativePlugin (Kotlin) -> native
// x86-64 interpreter + PE loader + PF host (x86_64.cpp / pe_pf.cpp).
// Built as its own libaehostemu.so with exceptions enabled (amengine
// is -fno-exceptions, so this cannot live inside it).
//
// iOS W^X: pure interpreter, guest bytes are data only; no JIT, no
// writable+executable pages.  See README-native.md.
#include <jni.h>
#include "ae_hostemu/pe_pf.h"
#include <cstdio>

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
            char buf[64];
            snprintf(buf, sizeof(buf), "%g", params[i].value);
            out += "{\"name\":\"" + json_escape(params[i].name) +
                   "\",\"type\":\"" + params[i].type_name() +
                   "\",\"value\":" + buf + ",\"names\":\"" +
                   json_escape(params[i].names) + "\"}";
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

}  // extern "C"
