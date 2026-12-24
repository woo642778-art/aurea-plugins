/* Linux test build: libstdc++ strings, and the real functions looked up in the engine library. */
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>
typedef struct { char *p; u64 n; union { char s[16]; u64 cap; }; } Str;
static const char *text(const Str *s) { return s->p; }
static u64 length(const Str *s) { return s->n; }
static void answer_ok(Str *s) { s->p = s->s; s->n = 2; memcpy(s->s, "ok", 3); }
static int is_ok(const Str *s) { return s->n >= 2 && s->p[0] == 'o' && s->p[1] == 'k'; }
static void wrap(Str *s, char *t, u64 n) { s->p = t; s->n = n; s->cap = n; }
static void drop(Str *s) { if (s->p != s->s) free(s->p); }
#define cxx_new malloc
#define copy memcpy
#define compare memcmp
#define LOAD "_ZN2am13EffectRuntime4loadERKNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEE"
#define FIND "_ZNK2am13EffectRuntime4findERKNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEE"
static void *engine(const char *name) { return dlsym(dlopen(getenv("AM_ENGINE"), RTLD_LAZY | RTLD_NOLOAD), name); }
static void real_load(Str *r, void *t, const Str *x) {
    static void (*f)(Str *, void *, const Str *);
    if (!f) f = engine(LOAD);
    f(r, t, x);
}
static void *real_find(void *t, const Str *i) {
    static void *(*f)(void *, const Str *);
    if (!f) f = engine(FIND);
    return f(t, i);
}
void lazy_load(Str *, void *, const Str *) __asm__(LOAD);
void *lazy_find(void *, const Str *) __asm__(FIND);
