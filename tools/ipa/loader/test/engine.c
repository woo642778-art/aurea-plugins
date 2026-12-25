// Drives PyCore.c with the Linux builds of Python and JavaScriptCore: engine REQUEST.json...
#include "../PyCore.h"
#include <unistd.h>
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t c = PTHREAD_COND_INITIALIZER;
static int done, seen;
static void result(const char *j) { printf("RESULT %s\n", j); pthread_mutex_lock(&m); done = 1; pthread_cond_signal(&c); pthread_mutex_unlock(&m); }
static void progress(double p, const char *w) { if (++seen % 20 == 1) printf("progress %.2f %s\n", p, w); if (getenv("CANCEL")) ABPyStop(); }
static void line(const char *s) { printf("log %.200s\n", s); }
static void failed(const char *s) { printf("FAILED %s\n", s); exit(1); }
int main(int n, char **a) {
    setvbuf(stdout, 0, _IOLBF, 0);
    char *b = getenv("BUNDLE"), p[4][400];
    snprintf(p[0], 400, "%s/PythonLib", b); snprintf(p[1], 400, "%s/PythonApp", b); snprintf(p[2], 400, "%s/PythonApp/cacert.pem", b);
    snprintf(p[3], 400, "%s/engine.zip", getenv("WORK"));
    ABPySetup s = {getenv("LIBPYTHON"), p[0], getenv("MODULES"), p[1], p[3], p[2], getenv("WORK"), getenv("LIBJSC"), result, progress, line, failed};
    ABPyStart(&s);
    for (int i = 1; i < n; i++) {
        done = 0;
        ABPyAsk(a[i]);
        pthread_mutex_lock(&m);
        while (!done) pthread_cond_wait(&c, &m);
        pthread_mutex_unlock(&m);
    }
    return 0;
}
