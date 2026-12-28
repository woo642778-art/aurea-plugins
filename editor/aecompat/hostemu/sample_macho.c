/* sample_macho.c -- original Mach-O/ARM64 probe functions linked
 * alongside sample_plugin.c by build_sample_macho.py.  Each probe
 * exercises a runtime surface a real .plugin touches: Darwin TLS
 * (TLV descriptors), NEON vector code, PAC instructions (arm64e
 * build), atomics, stack canary, and module initialisers. */
#include <stddef.h>
#include <string.h>
#include <stdlib.h>

/* ---- TLS: _Thread_local compiles to __thread_vars descriptors +
 * __tlv_bootstrap calls on Darwin. */
static _Thread_local int tls_counter = 41;
static _Thread_local long tls_zero;

int SampleTLSProbe(int add) {
    tls_counter += add;
    tls_zero += 1;
    return tls_counter * 100 + (int)tls_zero;
}

int SampleTLSAddrDiff(void) {
    return (int)((char *)&tls_zero - (char *)&tls_counter);
}

/* ---- NEON via vector types (compiler emits ld4/fmla/st4 etc.) */
typedef float float4 __attribute__((vector_size(16)));

void SampleNeonProbe(const float *in, float *out, float gain) {
    float4 v = *(const float4 *)in;
    float4 g = {gain, gain, gain, gain};
    float4 one = {1.0f, 1.0f, 1.0f, 1.0f};
    float4 r = one - v;          /* invert */
    r = r * g + v;               /* fmla-shaped */
    *(float4 *)out = r;
}

int SampleNeonReduce(const int *in) {
    typedef int int4 __attribute__((vector_size(16)));
    int4 v = *(const int4 *)in;
    return v[0] + v[1] + v[2] + v[3];
}

/* ---- atomics: emits LSE ldadd / cas on arm64 */
static int atomic_counter;

int SampleAtomicProbe(int add) {
    int old = __atomic_fetch_add(&atomic_counter, add,
                                 __ATOMIC_SEQ_CST);
    int expected = old + add;
    __atomic_compare_exchange_n(&atomic_counter, &expected,
                                expected + 1, 0,
                                __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST);
    return __atomic_load_n(&atomic_counter, __ATOMIC_SEQ_CST);
}

/* ---- PAC: only meaningful in the arm64e build; the instructions
 * are hint-space / identity under the interpreter policy, and the
 * probe verifies the pointer survives sign+authenticate. */
long SamplePACProbe(long value) {
#if defined(__aarch64__)
    long *ptr = &value;
    __asm__ volatile("pacia %0, %1" : "+r"(ptr) : "r"(0L));
    __asm__ volatile("autia %0, %1" : "+r"(ptr) : "r"(0L));
    return *ptr;
#else
    return value;
#endif
}

/* ---- stack canary + libc surface (built with stack protector) */
int SampleCanaryProbe(const char *text) {
    char buffer[32];
    size_t len = strlen(text);
    if (len >= sizeof(buffer))
        return -1;
    memcpy(buffer, text, len + 1);
    return (int)len + buffer[0];
}

/* ---- module initialiser (__mod_init_func) */
static volatile int init_value;

__attribute__((constructor)) static void SampleInit(void) {
    init_value = 1234;
}

int SampleInitProbe(void) {
    return init_value;
}

/* ---- heap + string round trip through imports */
int SampleHeapProbe(int n) {
    int *values = (int *)malloc(sizeof(int) * (size_t)n);
    if (!values)
        return -1;
    for (int i = 0; i < n; i++)
        values[i] = i * i;
    int total = 0;
    for (int i = 0; i < n; i++)
        total += values[i];
    free(values);
    return total;
}
