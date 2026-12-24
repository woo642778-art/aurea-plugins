/* Compiles an effect when a layer first uses it.
 *
 * AbsentMotion hands every built-in effect to the engine at start, and the engine keeps the compiled program of each. That is fine for the 253 it
 * ships with; 5,000 more would hold about 900 MB. The two functions below stand in front of EffectRuntime::load and the lookup behind
 * EffectRuntime::find:
 *
 *   load  an effect whose shader starts with the mark is not compiled. Its definition is kept as text and the answer is "ok".
 *   find  when the engine does not know an effect whose text is kept, the text goes to the real load, then the lookup runs again.
 *
 * Effects without the mark, all of AbsentMotion's own among them, take the original path.
 * The same file builds for the app (arm64, no library, see patch_engine.py) and for the Linux engine (preload, for tests).
 */
typedef unsigned long u64;
typedef unsigned int u32;
typedef unsigned char u8;

#define MARK "/*lazy*/"
#ifndef BUCKETS
#define BUCKETS 1024
#endif
#define RUNTIMES 32

#ifdef __aarch64__
/* Apple's libc++: short text inside the object, its length in the last byte; long text when the top bit of that byte is set. */
typedef struct { char *p; u64 n, cap; } Str;
static const char *text(const Str *s) { return ((const u8 *)s)[23] >> 7 ? s->p : (const char *)s; }
static u64 length(const Str *s) { u8 k = ((const u8 *)s)[23]; return k >> 7 ? s->n : k; }
static void answer_ok(Str *s) { s->p = 0; s->n = 0; s->cap = (u64)2 << 56; ((char *)s)[0] = 'o'; ((char *)s)[1] = 'k'; }
static int is_ok(const Str *s) { const char *t = text(s); return length(s) >= 2 && t[0] == 'o' && t[1] == 'k'; }
static void wrap(Str *s, char *t, u64 n) { s->p = t; s->n = n; s->cap = (n + 1) | (u64)1 << 63; }
extern void *cxx_new(u64);
extern void cxx_delete(void *);
extern void *copy(void *, const void *, u64);
extern int compare(const void *, const void *, u64);
static void drop(Str *s) { if (((u8 *)s)[23] >> 7) cxx_delete(s->p); }
extern void real_load(Str *result, void *runtime, const Str *xml);   /* a small bridge: the result goes in x8 */
extern void *real_find(void *runtime, const Str *id);
#else
#include "lazy_linux.h"
#endif

typedef struct Entry {
    struct Entry *next;
    char *xml;
    u64 size;
    u32 hash, idSize;
    int broken;
    char id[];
} Entry;

typedef struct {
    int lock;
    u32 count;
    void *runtime[RUNTIMES];
    Entry *bucket[BUCKETS];
} State;

#ifdef __aarch64__
extern State state;                    /* unused zero bytes at the end of the engine's data */
#else
static State state;
#endif

static u32 hash(const char *s, u64 n) {
    u32 h = 2166136261u;
    for (u64 i = 0; i < n; i++) h = (h ^ (u8)s[i]) * 16777619u;
    return h;
}

static int same(const char *a, const char *b, u64 n) {
    for (u64 i = 0; i < n; i++) if (a[i] != b[i]) return 0;
    return 1;
}

static Entry *look(const char *id, u64 n, u32 h) {
    for (Entry *e = __atomic_load_n(&state.bucket[h % BUCKETS], __ATOMIC_ACQUIRE); e; e = e->next)
        if (e->hash == h && e->idSize == n && same(e->id, id, n)) return e;
    return 0;
}

static int known(void *runtime) {
    for (u32 i = 0; i < RUNTIMES; i++) if (__atomic_load_n(&state.runtime[i], __ATOMIC_ACQUIRE) == runtime) return 1;
    return 0;
}

static void lock(void) { while (__atomic_exchange_n(&state.lock, 1, __ATOMIC_ACQUIRE)) {} }
static void unlock(void) { __atomic_store_n(&state.lock, 0, __ATOMIC_RELEASE); }

/* Finds `<effect id="ID" sksl="MARK` near the start; 0 when it is anything else. */
static const char *marked(const char *s, u64 n, u64 *idSize) {
    static const char open[] = "<effect id=\"", then[] = "\" sksl=\"" MARK;
    const u64 a = sizeof open - 1, b = sizeof then - 1;
    for (u64 i = 0; i < 160 && i + a < n; i++) {
        if (s[i] != '<' || !same(s + i, open, a)) continue;
        const char *id = s + i + a;
        u64 left = n - i - a, k = 0;
        while (k < left && k < 200 && id[k] != '"') k++;
        if (k + b > left || !same(id + k, then, b)) return 0;
        *idSize = k;
        return id;
    }
    return 0;
}

void lazy_load(Str *result, void *runtime, const Str *xml) {
    const char *s = text(xml);
    const u64 n = length(xml);
    u64 k;
    const char *id = marked(s, n, &k);
    if (!id) {
        real_load(result, runtime, xml);
        return;
    }
    const u32 h = hash(id, k);
    lock();
    Entry *old = look(id, k, h);
    if (!old || old->size != n || compare(old->xml, s, n)) {
        Entry *e = cxx_new(sizeof(Entry) + k);
        e->xml = cxx_new(n + 1);
        copy(e->xml, s, n);
        e->xml[n] = 0;
        e->size = n, e->hash = h, e->idSize = (u32)k, e->broken = 0;
        copy(e->id, id, k);
        e->next = state.bucket[h % BUCKETS];
        __atomic_store_n(&state.bucket[h % BUCKETS], e, __ATOMIC_RELEASE);
    }
    if (!known(runtime)) {
        __atomic_store_n(&state.runtime[state.count % RUNTIMES], runtime, __ATOMIC_RELEASE);
        state.count++;
    }
    unlock();
    answer_ok(result);
}

void *lazy_find(void *runtime, const Str *id) {
    void *r = real_find(runtime, id);
    if (r) return r;
    const u64 k = length(id);
    const char *s = text(id);
    Entry *e = look(s, k, hash(s, k));
    if (!e || e->broken || !known(runtime)) return 0;
    Str xml, result;
    wrap(&xml, e->xml, e->size);
    real_load(&result, runtime, &xml);
    if (!is_ok(&result)) e->broken = 1;
    drop(&result);
    return e->broken ? 0 : real_find(runtime, id);
}
