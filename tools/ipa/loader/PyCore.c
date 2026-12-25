// CPython and JavaScriptCore behind a small C interface. Plain C, so that the same
// file runs in the host test (test/engine.sh) with the Linux builds of both.
#include "PyCore.h"

static pthread_mutex_t gLock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t gWake = PTHREAD_COND_INITIALIZER;
static char *gRequest;
static volatile int gStop, gDead;
static ABPySetup gSetup;

static char *copy(const char *s) {
    unsigned long n = strlen(s) + 1;
    char *r = malloc(n);
    if (r) memcpy(r, s, n);
    return r;
}

// ---- called from Python (ctypes) ----
static char *next_request(void) {
    pthread_mutex_lock(&gLock);
    while (!gRequest) pthread_cond_wait(&gWake, &gLock);
    char *r = gRequest;
    gRequest = 0;
    gStop = 0;
    pthread_mutex_unlock(&gLock);
    return r;
}
static void result(const char *json) { gSetup.result(json); }
static int progress(double part, const char *phase) {
    gSetup.progress(part, phase);
    return gStop;
}
static void log_line(const char *s) { gSetup.log(s); }
static void free_text(void *p) { free(p); }

// ---- JavaScriptCore: one fresh context per script; "+output" or "-error" ----
typedef void *Ref;
static char *run_js(const char *code) {
    static void *lib;
    if (!lib) lib = dlopen(gSetup.jscore, 1);
    if (!lib) return copy("-no JavaScriptCore");
#define F(ret, name, ...) ret (*name)(__VA_ARGS__) = (ret (*)(__VA_ARGS__))dlsym(lib, #name); if (!name) return copy("-" #name)
    F(Ref, JSGlobalContextCreate, Ref);
    F(void, JSGlobalContextRelease, Ref);
    F(Ref, JSStringCreateWithUTF8CString, const char *);
    F(void, JSStringRelease, Ref);
    F(Ref, JSEvaluateScript, Ref, Ref, Ref, Ref, int, Ref *);
    F(Ref, JSValueToStringCopy, Ref, Ref, Ref *);
    F(unsigned long, JSStringGetMaximumUTF8CStringSize, Ref);
    F(unsigned long, JSStringGetUTF8CString, Ref, char *, unsigned long);
#undef F
    Ref cx = JSGlobalContextCreate(0), err = 0, out = 0;
    const char *steps[3] = {"var __out=[];var console={log:function(x){__out.push(String(x))}};console.info=console.warn=console.error=function(){};", code, "__out.join('\\n')"};
    for (int i = 0; i < 3 && !err; i++) {
        Ref s = JSStringCreateWithUTF8CString(steps[i]);
        out = JSEvaluateScript(cx, s, 0, 0, 1, &err);
        JSStringRelease(s);
    }
    Ref none = 0, text = JSValueToStringCopy(cx, err ? err : out, &none);
    char *r = 0;
    if (text) {
        unsigned long n = JSStringGetMaximumUTF8CStringSize(text);
        r = malloc(n + 1);
        if (r) {
            r[0] = err ? '-' : '+';
            JSStringGetUTF8CString(text, r + 1, n);
        }
        JSStringRelease(text);
    }
    JSGlobalContextRelease(cx);
    return r ? r : copy("-no answer");
}

// ---- the Python thread ----
static const char kBoot[] =
    "import sys, os\n"
    "def _boot(modules, app, engine, certs, a):\n"
    "    from importlib.machinery import ExtensionFileLoader, ModuleSpec\n"
    "    names = {n[3:-6]: os.path.join(modules, n) for n in os.listdir(modules) if n.startswith('py_') and n.endswith('.dylib')} if modules else {}\n"
    "    class Finder:\n"
    "        @staticmethod\n"
    "        def find_spec(name, path=None, target=None):\n"
    "            f = names.get(name)\n"
    "            return ModuleSpec(name, ExtensionFileLoader(name, f), origin=f) if f else None\n"
    "    sys.meta_path.insert(0, Finder)\n"
    "    os.environ['SSL_CERT_FILE'] = certs\n"
    "    for e in ([engine] if os.path.isfile(engine) else []) + [os.path.join(app, 'yt-dlp.zip')]:\n"
    "        sys.path[:0] = [e, os.path.join(app, 'ab.zip')]\n"
    "        try:\n"
    "            import ab_dl\n"
    "            break\n"
    "        except Exception:\n"
    "            if e != engine: raise\n"
    "            os.remove(engine)\n"
    "            del sys.path[:2]\n"
    "            for m in [m for m in sys.modules if m.split('.')[0] in ('yt_dlp', 'yt_dlp_ejs', 'ab_dl', 'containers')]: del sys.modules[m]\n"
    "    ab_dl.bind(next=a[0], result=a[1], progress=a[2], js=a[3], log=a[4], free=a[5])\n"
    "    ab_dl.serve()\n"
    "def _run(*args):\n"
    "    try: _boot(*args)\n"
    "    except BaseException:\n"
    "        import traceback\n"
    "        with open(os.path.join(%s, 'error.txt'), 'w') as f: f.write(traceback.format_exc())\n"
    "        raise SystemExit(3)\n"
    "_run(%s, %s, %s, %s, (%lu, %lu, %lu, %lu, %lu, %lu))\n";

static char *quote(const char *s) {  // a Python bytes literal decoded: any path is safe
    unsigned long n = strlen(s);
    char *r = malloc(4 * n + 16), *p = r;
    p += sprintf(p, "b'");
    for (unsigned long i = 0; i < n; i++) p += sprintf(p, "\\x%02x", (unsigned char)s[i]);
    sprintf(p, "'.decode()");
    return r;
}

static void fail(const char *what, const char *why) {
    char b[700];
    snprintf(b, sizeof b, "%s: %s", what, why ? why : "?");
    gDead = 1;
    gSetup.failed(b);
}

static void *python_thread(void *unused) {
    void *lib = dlopen(gSetup.python, 2 | RTLD_GLOBAL);
    if (!lib) return fail("Python", dlerror()), (void *)0;
#define F(ret, name, ...) ret (*name)(__VA_ARGS__) = (ret (*)(__VA_ARGS__))dlsym(lib, #name); if (!name) return fail("Python", #name), (void *)0
    F(void *, PyInitConfig_Create, void);
    F(int, PyInitConfig_SetInt, void *, const char *, long long);
    F(int, PyInitConfig_SetStr, void *, const char *, const char *);
    F(int, PyInitConfig_SetStrList, void *, const char *, unsigned long, char *const *);
    F(int, PyInitConfig_GetError, void *, const char **);
    F(int, Py_InitializeFromInitConfig, void *);
    F(int, PyRun_SimpleString, const char *);
#undef F
    void *c = PyInitConfig_Create();
    char *paths[1] = {(char *)gSetup.stdlib};
    int bad = PyInitConfig_SetInt(c, "site_import", 0) | PyInitConfig_SetInt(c, "write_bytecode", 0)
            | PyInitConfig_SetInt(c, "install_signal_handlers", 0) | PyInitConfig_SetInt(c, "utf8_mode", 1)
            | PyInitConfig_SetStr(c, "home", gSetup.stdlib) | PyInitConfig_SetStrList(c, "module_search_paths", 1, paths);
    if (bad || Py_InitializeFromInitConfig(c)) {
        const char *why = 0;
        PyInitConfig_GetError(c, &why);
        return fail("Python", why), (void *)0;
    }
    char *q[5] = {quote(gSetup.modules), quote(gSetup.app), quote(gSetup.engine), quote(gSetup.certificates), quote(gSetup.home)};
    unsigned long n = sizeof kBoot + 200;
    for (int i = 0; i < 5; i++) n += strlen(q[i]);
    char *boot = malloc(n);
    snprintf(boot, n, kBoot, q[4], q[0], q[1], q[2], q[3], (unsigned long)next_request, (unsigned long)result, (unsigned long)progress,
             (unsigned long)run_js, (unsigned long)log_line, (unsigned long)free_text);
    // An uncaught SystemExit would end the whole app.
    char *all = quote(boot);
    char *guard = malloc(strlen(all) + 96);
    sprintf(guard, "try:\n exec(%s, {'__name__': 'ab_boot'})\nexcept BaseException: pass\n", all);
    PyRun_SimpleString(guard);
    return fail("Python", "ended"), (void *)0;
}

void ABPyStart(const ABPySetup *s) {
    gSetup = *s;
    pthread_t t;
    pthread_attr_t a;
    pthread_attr_init(&a);
    pthread_attr_setstacksize(&a, 16 << 20);  // the YouTube script nests deeply
    if (pthread_create(&t, &a, python_thread, 0)) fail("thread", 0);
    pthread_attr_destroy(&a);
}

int ABPyAsk(const char *json) {
    if (gDead) return 0;
    pthread_mutex_lock(&gLock);
    free(gRequest);
    gRequest = copy(json);
    pthread_cond_signal(&gWake);
    pthread_mutex_unlock(&gLock);
    return 1;
}

void ABPyStop(void) { gStop = 1; }
