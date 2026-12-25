#ifdef AB_HOST_TEST
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#else
#include "ios/libc_min.h"
#endif

typedef struct {
    const char *python;        // the Python library
    const char *stdlib;        // folder with the standard library
    const char *modules;       // folder with py_<name>.dylib, "" when they are built in
    const char *app;           // folder with ab.zip and yt-dlp.zip
    const char *engine;        // a newer yt-dlp put there by "update"
    const char *certificates;  // cacert.pem
    const char *home;          // writable folder, gets error.txt
    const char *jscore;        // JavaScriptCore library
    // called on the Python thread
    void (*result)(const char *json);
    void (*progress)(double part, const char *phase);
    void (*log)(const char *line);
    void (*failed)(const char *why);
} ABPySetup;

void ABPyStart(const ABPySetup *s);  // the strings have to stay valid
int ABPyAsk(const char *json);       // 0: the engine is not running
void ABPyStop(void);                 // cancels the running request
