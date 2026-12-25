// The plugins shipped in Aurea.app/BuiltInPlugins, one folder each, ready to load: nothing is installed.
// AUREA reads Documents/Plugins when it starts. Before that, every shipped folder gets a symbolic link there.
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

typedef struct {
    const char *pid, *version;
    int group;    // of AUREA's effect browser, see groups.py
    unsigned kb;  // of memory once loaded
    BOOL shares;  // uses files kept once for several plugins
} ABShipped;
static ABShipped *gShipped;
static int gShippedCount, gOwn;  // gOwn: shipped plugins the user has as a folder of their own
static NSString *gBuild;

static NSString *const kShipped = @"BuiltInPlugins";

// index.tsv: the build on the first line, then id, version, group, memory and shares (1) of every plugin.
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
        if (n < 4) continue;
        ABShipped *e = &gShipped[gShippedCount++];
        e->pid = f[0];
        e->version = f[1];
        e->group = 0;
        e->kb = 0;
        e->shares = f[4] && *f[4] == '1';
        for (const char *c = f[2]; *c >= '0' && *c <= '9'; c++) e->group = e->group * 10 + *c - '0';
        for (const char *c = f[3]; *c >= '0' && *c <= '9'; c++) e->kb = e->kb * 10 + *c - '0';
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

// Makes dir a real folder with a link to everything in src, unless it is one already.
static void ABLinks(NSString *src, NSString *dir) {
    NSFileManager *fm = [NSFileManager defaultManager];
    char has[8];
    if (readlink([dir UTF8String], has, sizeof has) >= 0) unlink([dir UTF8String]);
    else if (!access([dir UTF8String], F_OK)) return;
    [fm createDirectoryAtPath:dir withIntermediateDirectories:YES attributes:nil error:NULL];
    NSArray *in = [fm contentsOfDirectoryAtPath:src error:NULL];
    for (NSUInteger k = 0; k < [in count]; k++)
        symlink([[src stringByAppendingPathComponent:[in objectAtIndex:k]] UTF8String], [[dir stringByAppendingPathComponent:[in objectAtIndex:k]] UTF8String]);
}

// shared.tsv: plugin id, file (at the top or one folder down), path in Aurea.app. Several plugins use the same picture; it is in the app once, and
// each of those plugins gets a folder of links in made. Built again when the app or its place changed.
static void ABMake(NSString *app, NSString *from, NSString *made, NSMutableDictionary *state) {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *now = [NSString stringWithFormat:@"%@ %@", gBuild, from];
    if ([[state objectForKey:@"made"] isEqual:now] && [fm fileExistsAtPath:made]) return;
    [fm removeItemAtPath:made error:NULL];
    [fm createDirectoryAtPath:made withIntermediateDirectories:YES attributes:nil error:NULL];
    NSArray *lines = [[NSString stringWithContentsOfFile:[from stringByAppendingPathComponent:@"shared.tsv"] encoding:NSUTF8StringEncoding error:NULL] componentsSeparatedByString:@"\n"];
    for (NSUInteger i = 0; i < [lines count]; i++) {
        NSArray *f = [[lines objectAtIndex:i] componentsSeparatedByString:@"\t"];
        if ([f count] != 3) continue;
        NSString *pid = [f objectAtIndex:0], *dir = [made stringByAppendingPathComponent:pid], *src = [from stringByAppendingPathComponent:pid];
        NSString *name = [f objectAtIndex:1], *sub = [name stringByDeletingLastPathComponent];
        ABLinks(src, dir);
        if ([sub length]) ABLinks([src stringByAppendingPathComponent:sub], [dir stringByAppendingPathComponent:sub]);
        symlink([[app stringByAppendingPathComponent:[f objectAtIndex:2]] UTF8String], [[dir stringByAppendingPathComponent:name] UTF8String]);
    }
    [state setObject:now forKey:@"made"];
}

// Makes Documents/Plugins (to) hold a link for each shipped plugin and returns how many there are.
// state: "linked" ids of the last run, "removed" ids the user removed in AUREA, "done" ids an older version of this
// loader installed as folders, "limit" the most plugins to load. Folders the user installed are left alone.
static int ABLink(NSString *from, NSString *to, NSString *made, NSString *old, NSMutableDictionary *state, unsigned long long memoryKB) {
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
        if (snprintf(link, sizeof link, "%s/%s", dst, e->pid) >= (int)sizeof link || snprintf(target, sizeof target, "%s/%s", e->shares ? [made UTF8String] : src, e->pid) >= (int)sizeof target) continue;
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
        BOOL want = ![removed objectForKey:pid] && count < limit && used + e->kb <= memoryKB;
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
