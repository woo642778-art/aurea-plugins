#pragma once
// Minimal JNI stand-in for ae_native_cep_check.py only: just enough
// of the AmJni shape (ios/native/jni/jni.h) to compile and drive
// ae_hostemu_jni.cpp on a desktop compiler. Not shipped in the app.
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif
typedef int32_t jint;
typedef int64_t jlong;
typedef uint8_t jboolean;
typedef int8_t jbyte;
typedef uint16_t jchar;
typedef int16_t jshort;
typedef float jfloat;
typedef double jdouble;
typedef jint jsize;
typedef struct AmJni {
    int32_t length;
    int32_t utf8;
    void* data;
    int32_t owned;
} AmJni;
typedef AmJni* jobject;
typedef jobject jstring;
typedef jobject jbyteArray;
typedef jobject jfloatArray;
typedef jobject jdoubleArray;
typedef struct AmJniEnv JNIEnv;
#define JNI_TRUE 1
#define JNI_FALSE 0
#define JNIEXPORT __attribute__((visibility("default")))
#define JNICALL
JNIEnv* am_jni_env(void);
AmJni* am_jni_new(int32_t length, int32_t elementSize);
void am_jni_free(AmJni* value);
#ifdef __cplusplus
}
#include <cstdlib>
#include <cstring>
struct AmJniEnv {
    jsize GetArrayLength(AmJni* a) { return a ? a->length : 0; }
    template <class T> void get(AmJni* a, jsize s, jsize n, T* out) {
        if (a && n > 0) std::memcpy(out, (const T*)a->data + s,
                                    (size_t)n * sizeof(T));
    }
    template <class T> void set(AmJni* a, jsize s, jsize n, const T* in) {
        if (a && n > 0) std::memcpy((T*)a->data + s, in,
                                    (size_t)n * sizeof(T));
    }
    void GetByteArrayRegion(jbyteArray a, jsize s, jsize n, jbyte* b) { get(a, s, n, b); }
    void GetFloatArrayRegion(jfloatArray a, jsize s, jsize n, jfloat* b) { get(a, s, n, b); }
    void GetDoubleArrayRegion(jdoubleArray a, jsize s, jsize n, jdouble* b) { get(a, s, n, b); }
    void SetByteArrayRegion(jbyteArray a, jsize s, jsize n, const jbyte* b) { set(a, s, n, b); }
    void SetFloatArrayRegion(jfloatArray a, jsize s, jsize n, const jfloat* b) { set(a, s, n, b); }
    jbyteArray NewByteArray(jsize n) { return am_jni_new(n, 1); }
    jfloatArray NewFloatArray(jsize n) { return am_jni_new(n, 4); }
    jstring NewStringUTF(const char* s) {
        if (!s) return nullptr;
        const size_t n = std::strlen(s);
        AmJni* r = am_jni_new((int32_t)n + 1, 1);
        if (!r) return nullptr;
        std::memcpy(r->data, s, n + 1);
        r->length = (int32_t)n;
        r->utf8 = 1;
        return r;
    }
    const char* GetStringUTFChars(jstring s, jboolean* copy) {
        if (copy) *copy = 0;
        return s ? (const char*)s->data : nullptr;
    }
    void ReleaseStringUTFChars(jstring, const char*) {}
};
#endif
