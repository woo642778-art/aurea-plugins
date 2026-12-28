/* C++ exception / CRT startup / TLS sample plugin (own code) for
   hostemu tests.  _CxxThrowException, __CxxFrameHandler3, _initterm,
   atexit and the thread-init guard helpers are imports served by the
   PE runtime; operator new/delete and type_info plumbing are defined
   locally (static-CRT style) so no real CRT is needed. */

typedef unsigned long long size_t_;
extern "C" __declspec(dllimport) void *malloc(size_t_);
extern "C" __declspec(dllimport) void free(void *);
extern "C" __declspec(dllimport) void *memcpy(void *, const void *,
                                               size_t_);
extern "C" __declspec(dllimport) void *memset(void *, int, size_t_);
extern "C" __declspec(dllimport) void _initterm(void (**)(void),
                                                void (**)(void));
extern "C" __declspec(dllimport) int atexit(void (*)(void));

void *operator new(size_t_ n) { return malloc(n ? n : 1); }
void *operator new[](size_t_ n) { return malloc(n ? n : 1); }
void operator delete(void *p) noexcept { free(p); }
void operator delete(void *p, size_t_) noexcept { free(p); }
void operator delete[](void *p) noexcept { free(p); }

class type_info {
  public:
    virtual ~type_info();
    const char *name_;
};
type_info::~type_info() {}
/* clang does not emit the vftable for this shim class; the RTTI type
   descriptors only need the symbol to exist */
extern "C" void *__type_info_vftable[]
    __asm__("??_7type_info@@6B@") = {nullptr};
namespace std {
using ::type_info;
}

extern "C" {
int _fltused = 0;
unsigned long _tls_index = 0;
int _Init_thread_epoch = -1;
}

/* ---------------- C++ exceptions ---------------- */
int g_cxx_order[8];
int g_cxx_order_len;
static void note(int v) { g_cxx_order[g_cxx_order_len++] = v; }

struct Base {
    int v;
    Base(int x) : v(x) {}
    virtual ~Base() { note(30); }
};
struct Derived : Base {
    Derived() : Base(41) {}
    ~Derived() override { note(31); }
};
struct Guard {
    int id;
    Guard(int i) : id(i) {}
    ~Guard() { note(id); }
};

static void throw_derived()
{
    Guard inner(11);
    throw Derived();
}

extern "C" __declspec(dllexport) int cxx_polymorphic_test()
{
    g_cxx_order_len = 0;
    try {
        Guard outer(12);
        throw_derived();
        return -1;
    } catch (Base &b) {
        note(13);
        return b.v + 1;   /* 42; dtors: 11,12 then catch, then 31,30 */
    }
}

extern "C" __declspec(dllexport) int cxx_value_test()
{
    try {
        throw 42;
    } catch (int x) {
        return x;
    }
}

extern "C" __declspec(dllexport) int cxx_ellipsis_test()
{
    try {
        throw 3.5;
    } catch (...) {
        return 9;
    }
}

extern "C" __declspec(dllexport) int cxx_rethrow_test()
{
    try {
        try {
            throw 17;
        } catch (int) {
            throw;
        }
    } catch (int x) {
        return x;
    }
    return -2;
}

/* ---------------- static initialization / CRT startup ---------------- */
int g_static_value;
int g_atexit_ran;
static void at_exit_fn() { g_atexit_ran = 1; }

struct StaticInit {
    StaticInit()
    {
        g_static_value = 123;
        atexit(at_exit_fn);
    }
};
static StaticInit g_static_init;

extern "C" __declspec(dllexport) int get_static_value()
{
    return g_static_value;
}
extern "C" __declspec(dllexport) int get_atexit_ran()
{
    return g_atexit_ran;
}

/* .CRT$XCA / .CRT$XCZ bounds, as in the MSVC CRT */
extern "C" {
__declspec(allocate(".CRT$XCA")) void (*__xc_a)(void) = nullptr;
__declspec(allocate(".CRT$XCZ")) void (*__xc_z)(void) = nullptr;
}

int g_dllmain_reason = -1;
extern "C" int DllMain(void *, unsigned long reason, void *)
{
    g_dllmain_reason = (int)reason;
    return 1;
}
extern "C" __declspec(dllexport) int get_dllmain_reason()
{
    return g_dllmain_reason;
}
extern "C" __declspec(dllexport) int
_DllMainCRTStartup(void *h, unsigned long reason, void *reserved)
{
    if (reason == 1)   /* DLL_PROCESS_ATTACH */
        _initterm(&__xc_a, &__xc_z);
    return DllMain(h, reason, reserved);
}

/* ---------------- function-local static ---------------- */
int g_local_static_calls;
static int compute_local()
{
    g_local_static_calls++;
    return 77;
}
extern "C" __declspec(dllexport) int local_static_test()
{
    static int value = compute_local();
    return value;
}

/* ---------------- TLS ---------------- */
__declspec(thread) int g_tls_value = 55;
extern "C" __declspec(dllexport) int tls_test()
{
    int before = g_tls_value;
    g_tls_value = before + 1;
    return before;
}

/* _tls_used so the linker emits a TLS directory; the runtime
   allocates the TLS index and writes it through the directory. */
extern "C" {
__declspec(allocate(".tls")) char _tls_start = 0;
__declspec(allocate(".tls$ZZZ")) char _tls_end = 0;
typedef void (*tls_callback)(void *, unsigned long, void *);
__declspec(allocate(".CRT$XLA")) tls_callback __xl_a = nullptr;
__declspec(allocate(".CRT$XLZ")) tls_callback __xl_z = nullptr;
struct TlsDirectory {
    const void *start;
    const void *end;
    unsigned long *index;
    tls_callback *callbacks;
    unsigned long zero_fill;
    unsigned long characteristics;
};
extern const TlsDirectory _tls_used;
const TlsDirectory _tls_used = {&_tls_start, &_tls_end, &_tls_index,
                                &__xl_a, 0, 0};
}
