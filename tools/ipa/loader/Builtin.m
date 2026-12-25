// The plugins shipped in Aurea.app/BuiltInPlugins, ready to load: nothing is compiled or installed on the device.
// AUREA reads Documents/Plugins when it starts. Before that, the plugins are unpacked and get a symbolic link there.
// Included by AureaBundle.m; host test in test/run.sh.
#ifdef AB_HOST_TEST
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#else
extern void *malloc(unsigned long), *memcpy(void *, const void *, unsigned long);
extern unsigned long strlen(const char *);
extern int strcmp(const char *, const char *), memcmp(const void *, const void *, unsigned long);
extern int symlink(const char *, const char *), unlink(const char *), rename(const char *, const char *), access(const char *, int);
extern long readlink(const char *, char *, unsigned long);
extern int snprintf(char *, unsigned long, const char *, ...) __attribute__((format(printf, 3, 4)));
extern unsigned _dyld_image_count(void);
extern const unsigned *_dyld_get_image_header(unsigned);
#define F_OK 0
#endif

enum { kMaxPacks = 64 };
typedef struct {
    const char *pid, *version;
    int group;    // of AUREA's effect browser, see groups.py
    unsigned kb;  // of memory once loaded
    int pack;     // the pack its files are in
} ABShipped;
static ABShipped *gShipped;
static int gShippedCount, gPacks, gOwn;  // gOwn: shipped plugins the user has as a folder of their own
static NSString *gBuild;

static NSString *const kShipped = @"BuiltInPlugins";

// index.tsv: the build on the first line, then id, version, group, memory and pack of every plugin.
static void ABReadShipped(NSString *folder) {
    if (gShipped) return;
    NSData *d = [NSData dataWithContentsOfFile:[folder stringByAppendingPathComponent:@"index.tsv"]];
    if (![d length]) return;
    char *s = malloc([d length] + 1), *end = s + [d length];
    memcpy(s, [d bytes], [d length]);
    *end = 0;
    int lines = 0;
    for (char *p = s; p < end; p++) lines += *p == '\n';
    gShipped = malloc((lines + 1) * sizeof *gShipped);
    for (char *p = s; p < end;) {
        char *f[5] = {p, NULL, NULL, NULL, NULL};
        int n = 1;
        for (; p < end && *p != '\n'; p++)
            if (*p == '\t') { *p = 0; if (n < 5) f[n++] = p + 1; }
        *p++ = 0;
        if (!gBuild) { gBuild = [[NSString alloc] initWithBytes:f[0] length:strlen(f[0]) encoding:NSUTF8StringEncoding]; continue; }
        if (n < 5) continue;
        ABShipped *e = &gShipped[gShippedCount++];
        e->pid = f[0];
        e->version = f[1];
        e->group = 0;
        e->kb = 0;
        e->pack = 0;
        for (const char *c = f[2]; *c >= '0' && *c <= '9'; c++) e->group = e->group * 10 + *c - '0';
        for (const char *c = f[3]; *c >= '0' && *c <= '9'; c++) e->kb = e->kb * 10 + *c - '0';
        for (const char *c = f[4]; *c >= '0' && *c <= '9'; c++) e->pack = e->pack * 10 + *c - '0';
        if (e->pack >= kMaxPacks) gShippedCount--;
        else if (e->pack >= gPacks) gPacks = e->pack + 1;
    }
}

// -1, 0 or 1 for two versions such as 1.0.10 and 1.0.9.
static int ABCompare(const char *a, const char *b) {
    for (;;) {
        long x = 0, y = 0;
        for (; *a >= '0' && *a <= '9'; a++) x = x * 10 + *a - '0';
        for (; *b >= '0' && *b <= '9'; b++) y = y * 10 + *b - '0';
        if (x != y) return x < y ? -1 : 1;
        if (*a != '.' && *b != '.') return 0;
        if (*a == '.') a++;
        if (*b == '.') b++;
    }
}

static BOOL ABNewerInstalled(NSString *folder, const char *shipped) {
    NSData *d = [NSData dataWithContentsOfFile:[folder stringByAppendingPathComponent:@"plugin.json"]];
    NSDictionary *m = d ? [NSJSONSerialization JSONObjectWithData:d options:0 error:NULL] : nil;
    NSString *v = [m isKindOfClass:[NSDictionary class]] ? [m objectForKey:@"version"] : nil;
    return [v isKindOfClass:[NSString class]] && ABCompare([v UTF8String], shipped) > 0;
}

// ---- unpacking ----
// The files of the plugins are in packs/0.zst, 1.zst, ... (Unpack.c) because that is a quarter of the size. The first
// start of a build writes them to a folder of its own; a pack is finished when its mark, a file ".0", is there.
int ABUnpack(const char *pack, const char *to), ABWriteFile(const char *path, const void *data, unsigned long size);
static volatile int gPackState[kMaxPacks];  // 1: all files are there, 2: failed
static int gNextPack;

static void ABPackPath(char *out, unsigned long n, const char *folder, const char *before, int i, const char *after) { snprintf(out, n, "%s/%s%d%s", folder, before, i, after); }

@interface ABUnpacker : NSObject
@end
@implementation ABUnpacker
+ (void)run:(NSArray *)paths {
    @autoreleasepool {
        const char *from = [[paths objectAtIndex:0] UTF8String], *to = [[paths objectAtIndex:1] UTF8String];
        for (int i; (i = __sync_fetch_and_add(&gNextPack, 1)) < gPacks;) {
            if (gPackState[i]) continue;
            char pack[1024], mark[1024];
            ABPackPath(pack, sizeof pack, from, "packs/", i, ".zst");
            ABPackPath(mark, sizeof mark, to, ".", i, "");
            int ok = ABUnpack(pack, to) && ABWriteFile(mark, "", 0);
            __sync_synchronize();
            gPackState[i] = ok ? 1 : 2;
        }
    }
}
@end

static int ABPacksIn(int state) {
    int n = 0;
    for (int i = 0; i < gPacks; i++) n += gPackState[i] == state;
    return n;
}

// Starts writing what is missing and waits for it up to the given time; the rest goes on in the background.
static void ABUnpackAll(NSString *from, NSString *to, int threads, double seconds) {
    [[NSFileManager defaultManager] createDirectoryAtPath:to withIntermediateDirectories:YES attributes:nil error:NULL];
    for (int i = 0; i < gPacks; i++) {
        char mark[1024];
        ABPackPath(mark, sizeof mark, [to UTF8String], ".", i, "");
        gPackState[i] = !access(mark, F_OK);
    }
    if (ABPacksIn(1) == gPacks) return;
    for (int i = 0; i < threads; i++)
        [NSThread detachNewThreadSelector:@selector(run:) toTarget:[ABUnpacker class] withObject:[NSArray arrayWithObjects:from, to, nil]];
    for (NSTimeInterval end = [NSDate timeIntervalSinceReferenceDate] + seconds; ABPacksIn(0) && [NSDate timeIntervalSinceReferenceDate] < end;)
        [NSThread sleepForTimeInterval:0.02];
}

// shared.tsv: plugin id, file, path in Aurea.app. Pictures stay in the app, once each; the plugins get links to them.
static void ABPictures(NSString *app, NSString *from, NSString *to) {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSArray *lines = [[NSString stringWithContentsOfFile:[from stringByAppendingPathComponent:@"shared.tsv"] encoding:NSUTF8StringEncoding error:NULL] componentsSeparatedByString:@"\n"];
    for (NSUInteger i = 0; i < [lines count]; i++) {
        NSArray *f = [[lines objectAtIndex:i] componentsSeparatedByString:@"\t"];
        if ([f count] != 3) continue;
        NSString *link = [[to stringByAppendingPathComponent:[f objectAtIndex:0]] stringByAppendingPathComponent:[f objectAtIndex:1]];
        NSString *target = [app stringByAppendingPathComponent:[f objectAtIndex:2]];
        char has[1024];
        long n = readlink([link UTF8String], has, sizeof has - 1);
        if (n >= 0) {
            has[n] = 0;
            if (!strcmp(has, [target UTF8String])) continue;
            unlink([link UTF8String]);
        }
        if (!symlink([target UTF8String], [link UTF8String])) continue;
        [fm createDirectoryAtPath:[link stringByDeletingLastPathComponent] withIntermediateDirectories:YES attributes:nil error:NULL];
        symlink([target UTF8String], [link UTF8String]);
    }
}

// Makes Documents/Plugins (to) hold a link for each shipped plugin and returns how many there are.
// state: "linked" ids of the last run, "removed" ids the user removed in AUREA, "done" ids an older version of this
// loader installed as folders, "limit" the most plugins to load. Folders the user installed are left alone.
static int ABLink(NSString *from, NSString *to, NSString *old, NSMutableDictionary *state, unsigned long long memoryKB) {
    NSFileManager *fm = [NSFileManager defaultManager];
    [fm createDirectoryAtPath:to withIntermediateDirectories:YES attributes:nil error:NULL];
    NSArray *was = [state objectForKey:@"linked"];
    NSSet *linked = [NSSet setWithArray:[was isKindOfClass:[NSArray class]] ? was : [NSArray array]];
    NSDictionary *removedOld = [state objectForKey:@"removed"], *done = [state objectForKey:@"done"];
    NSMutableDictionary *removed = [NSMutableDictionary dictionary], *now = [NSMutableDictionary dictionary];
    if ([removedOld isKindOfClass:[NSDictionary class]]) removed = [NSMutableDictionary dictionaryWithDictionary:removedOld];
    if (![done isKindOfClass:[NSDictionary class]]) done = nil;
    gOwn = 0;
    int limit = [state objectForKey:@"limit"] ? [[state objectForKey:@"limit"] intValue] : gShippedCount, count = 0;
    unsigned long long used = 0;
    NSMutableArray *list = [NSMutableArray array];
    const char *src = [from UTF8String], *dst = [to UTF8String];
    BOOL moved = NO;
    for (int i = 0; i < gShippedCount; i++) {
        ABShipped *e = &gShipped[i];
        char link[1024], target[1024], has[1024];
        if (snprintf(link, sizeof link, "%s/%s", dst, e->pid) >= (int)sizeof link || snprintf(target, sizeof target, "%s/%s", src, e->pid) >= (int)sizeof target) continue;
        NSString *pid = [NSString stringWithUTF8String:e->pid];
        [now setObject:pid forKey:pid];
        long n = readlink(link, has, sizeof has - 1);
        BOOL real = n < 0 && !access(link, F_OK);
        if (real && [[done objectForKey:pid] isEqual:@"installed"] && !ABNewerInstalled([to stringByAppendingPathComponent:pid], e->version)) {
            if (!moved) [fm createDirectoryAtPath:old withIntermediateDirectories:YES attributes:nil error:NULL];
            moved = YES;
            char away[1024];
            if (snprintf(away, sizeof away, "%s/%s", [old UTF8String], e->pid) < (int)sizeof away && !rename(link, away)) real = NO;
        }
        if (real) {
            gOwn++;
            continue;
        }
        if (n < 0 && [linked containsObject:pid]) [removed setObject:@"1" forKey:pid];
        BOOL want = gPackState[e->pack] == 1 && ![removed objectForKey:pid] && count < limit && used + e->kb <= memoryKB;
        if (n >= 0) {
            has[n] = 0;
            if (want && !strcmp(has, target)) n = -2;  // still right
            else unlink(link);
        }
        if (!want) continue;
        if (n != -2 && symlink(target, link)) continue;
        count++;
        used += e->kb;
        [list addObject:pid];
    }
    // links to plugins this version no longer has
    for (NSUInteger i = 0; i < [was count] && linked; i++) {
        NSString *pid = [was objectAtIndex:i];
        char has[1024];
        if (![now objectForKey:pid] && readlink([[to stringByAppendingPathComponent:pid] UTF8String], has, sizeof has) >= 0)
            unlink([[to stringByAppendingPathComponent:pid] UTF8String]);
    }
    [state setObject:list forKey:@"linked"];
    [state setObject:removed forKey:@"removed"];
    [state setObject:[NSMutableDictionary dictionary] forKey:@"done"];
    return count;
}

// Devices with 2 or 3 GB of memory cannot hold everything.
static unsigned long long ABMemoryKB(unsigned long long physical) {
    return physical < 2500000000ULL ? 500000 : physical < 3500000000ULL ? 850000 : ~0ULL;
}

#ifndef AB_HOST_TEST
// AUREA's effect browser looks an effect's group up by its type id first, then by the name of its category, and an
// installed plugin always has the category "Plugins". Adding the shipped plugins to the first table puts each one
// next to AUREA's own effects of that kind. Main thread only.
enum { kGroupOf = 0xFBEBDC, kInsert = 0x10088E8, kGroupsInit = 0xFC23BC, kOnce = 0x285AEEC, kUnique = 0x285AED4, kGroupsToken = 0xCEBAC58, kGroups = 0xCEBAC60 };
typedef __attribute__((swiftcall)) void (*InsertFn)(int group, unsigned type, int unique, __attribute__((swift_context)) void **table);

static BOOL ABGroups(void) {
    char *base = NULL;
    for (unsigned i = 0; i < _dyld_image_count() && !base; i++)
        if (_dyld_get_image_header(i)[3] == 2) base = (char *)_dyld_get_image_header(i);
    static const unsigned want[][5] = {
        {kGroupOf, 0xa9bd57f6, 0xa9014ff4, 0xa9027bfd, 0x910083fd}, {kInsert, 0xa9bc5ff8, 0xa90157f6, 0xa9024ff4, 0xa9037bfd},
        {kGroupsInit, 0xd10183ff, 0xa90167fa, 0xa9025ff8, 0xa90357f6}, {kOnce, 0xb0050330, 0xf9470e10, 0xd61f0200, 0xb0050330},
        {kUnique, 0xb0050330, 0xf9470210, 0xd61f0200, 0xb0050330}};
    for (unsigned i = 0; base && i < sizeof want / sizeof *want; i++)
        if (memcmp(base + want[i][0], want[i] + 1, 16)) return NO;
    if (!base) return NO;
    long *token = (long *)(base + kGroupsToken);
    void **table = (void **)(base + kGroups);
    if (*token != -1) ((void (*)(long *, void *, void *))(base + kOnce))(token, base + kGroupsInit, NULL);
    if (*token != -1 || !*table) return NO;
    for (int i = 0; i < gShippedCount; i++) {
        unsigned h = 2166136261u;
        for (const char *p = "plugin."; *p; p++) h = (h ^ (unsigned char)*p) * 16777619u;
        for (const char *p = gShipped[i].pid; *p; p++) h = (h ^ (unsigned char)*p) * 16777619u;
        ((InsertFn)(base + kInsert))(gShipped[i].group, h, ((BOOL (*)(void *))(base + kUnique))(*table), table);
    }
    return YES;
}
#endif
