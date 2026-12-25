// The C library parts PyCore.c uses, for arm64 iOS.
#include <stddef.h>
typedef struct { long sig; char opaque[56]; } pthread_mutex_t;
typedef struct { long sig; char opaque[40]; } pthread_cond_t;
#ifndef AB_OBJC_MIN
typedef struct { long sig; char opaque[56]; } pthread_attr_t;
typedef struct _opaque_pthread_t *pthread_t;
#endif
#define PTHREAD_MUTEX_INITIALIZER {0x32AAABA7, {0}}
#define PTHREAD_COND_INITIALIZER {0x3CB0B1BB, {0}}
#define RTLD_GLOBAL 0x8
extern int pthread_mutex_lock(pthread_mutex_t *), pthread_mutex_unlock(pthread_mutex_t *);
extern int pthread_cond_wait(pthread_cond_t *, pthread_mutex_t *), pthread_cond_signal(pthread_cond_t *);
extern int pthread_attr_init(pthread_attr_t *), pthread_attr_destroy(pthread_attr_t *);
extern int pthread_attr_setstacksize(pthread_attr_t *, unsigned long);
extern int pthread_create(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
extern void *dlopen(const char *, int), *dlsym(void *, const char *);
extern char *dlerror(void);
extern void *malloc(unsigned long);
extern void free(void *);
extern void *memcpy(void *, const void *, unsigned long);
extern unsigned long strlen(const char *);
extern int sprintf(char *, const char *, ...) __attribute__((format(printf, 2, 3)));
extern int snprintf(char *, unsigned long, const char *, ...) __attribute__((format(printf, 3, 4)));
