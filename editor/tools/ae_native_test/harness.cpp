// End-to-end check driver for patch 0042 (ae_native_cep_check.py):
// registers sample .aex binaries through the same JNI entry Kotlin
// calls, then renders through amengine's scene-effect registry
// exactly as effects.cpp chain() does. argv: sample.aex color.aex
#include <jni.h>
#include "ae_native_effect.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>

extern "C" {
static AmJniEnv gEnv;
JNIEnv* am_jni_env(void) { return &gEnv; }
AmJni* am_jni_new(int32_t length, int32_t elementSize) {
    auto* r = (AmJni*)std::calloc(1, sizeof(AmJni));
    r->length = length < 0 ? 0 : length;
    r->data = std::calloc((size_t)r->length + 1,
                          (size_t)(elementSize < 1 ? 1 : elementSize));
    r->owned = 1;
    return r;
}
void am_jni_free(AmJni* v) {
    if (!v) return;
    if (v->owned) std::free(v->data);
    std::free(v);
}
jboolean Java_app_absentmotion_aecompat_AeNativePlugin_nativeRegisterEffect(
    JNIEnv*, jobject, jstring, jbyteArray);
jstring Java_app_absentmotion_aecompat_AeNativePlugin_nativeProbe(
    JNIEnv*, jobject, jbyteArray);
}

static int failures = 0;
static void check(bool ok, const char* name) {
    std::printf("%s %s\n", ok ? "PASS" : "FAIL", name);
    if (!ok) failures++;
}
static bool near(float a, float b) { return std::fabs(a - b) < 1e-4f; }
static jbyteArray load_plugin(JNIEnv* env, const char* path) {
    std::ifstream in(path, std::ios::binary);
    std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(in)),
                               std::istreambuf_iterator<char>());
    jbyteArray plugin = env->NewByteArray((jsize)bytes.size());
    env->SetByteArrayRegion(plugin, 0, (jsize)bytes.size(),
                            (const jbyte*)bytes.data());
    return plugin;
}
static std::string probe(JNIEnv* env, jbyteArray plugin) {
    jstring result =
        Java_app_absentmotion_aecompat_AeNativePlugin_nativeProbe(
            env, nullptr, plugin);
    return std::string((const char*)result->data, result->length);
}

int main(int argc, char** argv) {
    if (argc < 3) return 2;
    JNIEnv* env = am_jni_env();

    // Sample 1: GainInvert (float slider / checkbox / popup).
    jbyteArray sample = load_plugin(env, argv[1]);
    std::string report = probe(env, sample);
    check(report.find("\"name\":\"Gain\"") != std::string::npos,
          "probe-gain-param");
    check(report.find("\"sliderMax\":4") != std::string::npos,
          "probe-slider-range");
    check(report.find("\"names\":\"All|Red|Green|Blue\"") !=
              std::string::npos,
          "probe-popup-names");
    const std::string id = "ae.native.test0123456789abcdef";
    check(!am::AeNativeEffectAvailable(id), "unregistered-unavailable");
    check(Java_app_absentmotion_aecompat_AeNativePlugin_nativeRegisterEffect(
              env, nullptr, env->NewStringUTF(id.c_str()), sample) ==
              JNI_TRUE,
          "register-effect");
    check(am::AeNativeEffectAvailable(id), "registered-available");
    std::vector<float> px = {1, 0.25f, 0.5f, 0.75f, 1, 0, 0, 0};
    std::vector<am::AeNativeParamValue> params = {
        {1, {2, 0, 0, 0}}, {2, {1, 0, 0, 0}}, {3, {1, 0, 0, 0}}};
    check(am::RenderAeNativeEffect(id, 2, 1, px.data(), params, 0.5),
          "registry-render");
    // Popup host value 1 = Red (guest 2): red inverted then gained.
    check(near(px[1], 1.5f) && near(px[2], 1.0f) && near(px[3], 1.5f),
          "gain-invert-red-channel");
    std::vector<float> px2 = {1, 0.25f, 0.5f, 0.75f};
    std::vector<am::AeNativeParamValue> plain = {
        {1, {1, 0, 0, 0}}, {2, {0, 0, 0, 0}}, {3, {0, 0, 0, 0}}};
    check(am::RenderAeNativeEffect(id, 1, 1, px2.data(), plain, 1.0) &&
              near(px2[1], 0.25f) && near(px2[3], 0.75f),
          "resident-second-frame");
    std::vector<float> px3 = {1, 0.1f, 0.2f, 0.3f};
    check(!am::RenderAeNativeEffect("ae.native.missing", 1, 1, px3.data(),
                                    plain, 0) &&
              near(px3[1], 0.1f),
          "unknown-id-passthrough");

    // Sample 2: COLOR / POINT / SLIDER / ANGLE / FIXED parameters.
    jbyteArray color = load_plugin(env, argv[2]);
    std::string report2 = probe(env, color);
    check(report2.find("\"type\":\"COLOR\"") != std::string::npos,
          "probe-color");
    check(report2.find("\"default2\":255") != std::string::npos,
          "probe-color-default");
    check(report2.find("\"default\":960") != std::string::npos,
          "probe-point-default");
    check(report2.find("\"default\":3,\"min\":0,\"max\":10") !=
              std::string::npos,
          "probe-slider-default-range");
    check(report2.find("\"default\":45") != std::string::npos,
          "probe-angle-default");
    check(report2.find("\"default\":0.5") != std::string::npos,
          "probe-fixed-default");
    const std::string id2 = "ae.native.colorpoint0123456789";
    check(Java_app_absentmotion_aecompat_AeNativePlugin_nativeRegisterEffect(
              env, nullptr, env->NewStringUTF(id2.c_str()), color) ==
              JNI_TRUE,
          "register-color-effect");
    std::vector<float> px4 = {1, 0, 0, 0};
    std::vector<am::AeNativeParamValue> params2 = {
        {1, {1, 0, 1, 0}}, {2, {100, 200, 0, 0}}, {3, {7, 0, 0, 0}},
        {4, {90, 0, 0, 0}}, {5, {0.25, 0, 0, 0}}};
    check(am::RenderAeNativeEffect(id2, 1, 1, px4.data(), params2, 0),
          "color-render");
    check(near(px4[0], 1) && near(px4[1], 0.01f) &&
              near(px4[2], 1.02f) && near(px4[3], 0.16f),
          "color-point-slider-angle-fixed-values");

    std::printf(failures ? "FAILURES %d\n" : "ALL PASS\n", failures);
    return failures ? 1 : 0;
}
