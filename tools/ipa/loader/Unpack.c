// Writes the files of one pack of BuiltInPlugins/packs: a zstd stream of "path\tsize\n" followed by that many bytes.
#include <stddef.h>
#ifdef AB_HOST_TEST
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>
#else
#include "ios/compat/stdlib.h"
#include "ios/compat/string.h"
#include "ios/compat/stdio.h"
extern int open(const char *, int, ...), close(int), mkdir(const char *, unsigned short);
extern long read(int, void *, unsigned long), write(int, const void *, unsigned long);
extern long long lseek(int, long long, int);
#define O_RDONLY 0
#define O_WRONLY 1
#define O_CREAT 0x200
#define O_TRUNC 0x400
#define SEEK_END 2
#define SEEK_SET 0
#endif
size_t ZSTD_decompress(void *, size_t, const void *, size_t);
unsigned long long ZSTD_getFrameContentSize(const void *, size_t);
unsigned ZSTD_isError(size_t);

static void parents(char *path) {
    for (char *p = path + 1; *p; p++)
        if (*p == '/') { *p = 0; mkdir(path, 0755); *p = '/'; }
}

int ABWriteFile(const char *path, const void *data, size_t size) {
    char p[1024];
    if (strlen(path) >= sizeof p) return 0;
    strcpy(p, path);
    int f = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (f < 0) { parents(p); f = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0644); }
    if (f < 0) return 0;
    size_t done = 0;
    while (done < size) {
        long n = write(f, (const char *)data + done, size - done);
        if (n <= 0) break;
        done += n;
    }
    return !close(f) && done == size;
}

static int unpack(const char *d, const char *end, const char *to) {
    char path[1024];
    size_t root = strlen(to);
    if (root + 2 > sizeof path) return 0;
    memcpy(path, to, root);
    path[root++] = '/';
    while (d < end) {
        size_t n = root, size = 0;
        while (d < end && *d != '\t' && n < sizeof path - 1) path[n++] = *d++;
        path[n] = 0;
        if (d == end || *d++ != '\t') return 0;
        while (d < end && *d >= '0' && *d <= '9') size = size * 10 + *d++ - '0';
        if (d == end || *d++ != '\n' || size > (size_t)(end - d) || !ABWriteFile(path, d, size)) return 0;
        d += size;
    }
    return 1;
}

// 1 when every file of the pack is in the folder to.
int ABUnpack(const char *pack, const char *to) {
    int f = open(pack, O_RDONLY), ok = 0;
    if (f < 0) return 0;
    long long size = lseek(f, 0, SEEK_END);
    lseek(f, 0, SEEK_SET);
    char *in = size > 0 ? malloc(size) : NULL, *out = NULL;
    long long got = 0;
    while (in && got < size) {
        long n = read(f, in + got, size - got);
        if (n <= 0) break;
        got += n;
    }
    close(f);
    unsigned long long full = in && got == size ? ZSTD_getFrameContentSize(in, size) : 0;
    if (full && full < 1ULL << 30 && (out = malloc(full))) {
        size_t n = ZSTD_decompress(out, full, in, size);
        ok = !ZSTD_isError(n) && n == full && unpack(out, out + n, to);
    }
    free(in);
    free(out);
    return ok;
}
