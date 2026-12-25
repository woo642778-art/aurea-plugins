// Turns whatever the person picked into packages AUREA can install:
//   - a ZIP with many plugins, plugin folders or shaders, also ZIPs inside ZIPs
//   - ISF, GL Transitions, Shadertoy, GLSL, Pixel Bender (.pbk), DCTL and .cube, through convert.js
// Included by AureaBundle.m. No ARC, no blocks.
enum { kMaxFiles = 60000, kMaxDepth = 3 };
static const uint64_t kMaxEntry = 256ull << 20, kMaxTotal = 1536ull << 20, kMaxText = 24ull << 20;

@interface ABItem : NSObject {
@public
    NSString *root, *name;  // name is relative to root
    int kind;           // kBroken: name is the reason
    NSString *top;  // the entry of the inbox it came from
}
@end
enum { kNative, kUnpacked, kShader, kUnsupported, kBroken };
@implementation ABItem
- (void)dealloc { [root release]; [name release]; [top release]; [super dealloc]; }
@end

static NSString *ABJoin(NSString *a, NSString *b) { return [b length] ? [a stringByAppendingPathComponent:b] : a; }
static uint32_t U16(const uint8_t *p) { return p[0] | (uint32_t)p[1] << 8; }
static uint32_t U32(const uint8_t *p) { return U16(p) | U16(p + 2) << 16; }

static NSString *ABTemp(void) { return [NSTemporaryDirectory() stringByAppendingPathComponent:@"AureaImport"]; }
static NSString *ABNewFolder(void) {
    static unsigned n;
    NSString *d;
    @synchronized([ABItem class]) {
        d = [ABTemp() stringByAppendingPathComponent:[NSString stringWithFormat:@"%u", ++n]];
    }
    [[NSFileManager defaultManager] createDirectoryAtPath:d withIntermediateDirectories:YES attributes:nil error:NULL];
    return d;
}

static NSString *ABText(NSData *d) {
    const uint8_t *b = [d bytes];
    NSUInteger n = [d length];
    if (n >= 3 && b[0] == 0xEF && b[1] == 0xBB && b[2] == 0xBF) b += 3, n -= 3;
    NSString *s = [[[NSString alloc] initWithBytes:b length:n encoding:NSUTF8StringEncoding] autorelease];
#ifndef AB_HOST_TEST
    if (!s) s = [[[NSString alloc] initWithBytes:b length:n encoding:0x80000422] autorelease];  // Korean Windows (CP949)
#endif
    if (!s) s = [[[NSString alloc] initWithBytes:b length:n encoding:NSISOLatin1StringEncoding] autorelease];
    return s;
}

// ---- ZIP ----

static NSData *ABMap(NSString *path) {
#ifdef AB_HOST_TEST
    return [NSData dataWithContentsOfFile:path];
#else
    return [NSData dataWithContentsOfFile:path options:1 error:NULL];  // mapped, not loaded
#endif
}

// The central directory: first entry in *at, number of entries returned; -1 when it is not a ZIP.
static int ABDirectory(NSData *z, uint32_t *at) {
    const uint8_t *b = [z bytes];
    uint64_t n = [z length];
    if (n < 22 || memcmp(b, "PK", 2)) return -1;
    for (uint64_t i = n - 22;; i--) {
        if (U32(b + i) == 0x06054b50) {
            *at = U32(b + i + 16);
            return (int)U16(b + i + 10);
        }
        if (!i || n - i > 65557) return -1;
    }
}

// Reads the entry at *p of the directory and moves on. nil at the end or when damaged.
static NSString *ABEntry(NSData *z, uint32_t *p, const uint8_t **head) {
    const uint8_t *b = [z bytes];
    uint64_t n = [z length], at = *p;
    if (at + 46 > n || U32(b + at) != 0x02014b50) return nil;
    uint32_t l = U16(b + at + 28), skip = 46 + l + U16(b + at + 30) + U16(b + at + 32);
    if (at + 46 + l > n) return nil;
    *head = b + at;
    *p = (uint32_t)(at + skip);
    uint32_t dot = l > 2 && b[at + 46] == '.' && b[at + 47] == '/' ? 2 : 0;
    return ABText([[[NSData alloc] initWithBytes:b + at + 46 + dot length:l - dot] autorelease]);
}

static BOOL ABHidden(NSString *n) {
    NSArray *c = [n componentsSeparatedByString:@"/"];
    for (NSUInteger i = 0; i < [c count]; i++) {
        NSString *x = [c objectAtIndex:i];
        if (([x hasPrefix:@"."] && [x length] > 0) || [x isEqualToString:@"__MACOSX"]) return YES;  // also ".."
    }
    return [n hasPrefix:@"/"];
}

// A package AUREA reads by itself has one plugin.json, at the top or in its only folder.
static BOOL ABIsPackage(NSData *z) {
    uint32_t p = 0;
    int n = ABDirectory(z, &p), found = 0;
    const uint8_t *h;
    NSString *prefix = nil;
    for (int i = 0; i < n; i++) {
        NSString *e = ABEntry(z, &p, &h);
        if (!e || (h[46] == '.' && h[47] == '/')) return NO;  // packed again without the "./"
        if (ABHidden(e)) continue;
        NSArray *c = [e componentsSeparatedByString:@"/"];
        if ([[e lastPathComponent] isEqualToString:@"plugin.json"] && [c count] <= 2) {
            found++;
            prefix = [c count] == 2 ? [[c objectAtIndex:0] stringByAppendingString:@"/"] : @"";
        }
    }
    if (found != 1) return NO;
    uint32_t q = 0;
    ABDirectory(z, &q);
    for (int i = 0; i < n; i++) {
        NSString *e = ABEntry(z, &q, &h);
        if (!ABHidden(e) && ![e hasPrefix:prefix]) return NO;
    }
    return YES;
}

static NSData *ABInflate(const uint8_t *src, uint32_t n, uint32_t size) {
    NSMutableData *o = [NSMutableData dataWithLength:size];
    if (!o) return nil;
    z_stream s;
    for (unsigned i = 0; i < sizeof s; i++) ((volatile char *)&s)[i] = 0;
    if (inflateInit2_(&s, -15, ZLIB_VERSION, (int)sizeof s)) return nil;
    s.next_in = (uint8_t *)src;
    s.avail_in = n;
    s.next_out = [o mutableBytes];
    s.avail_out = size;
    int r = inflate(&s, 4);
    BOOL ok = r == 1 && s.total_out == size;
    inflateEnd(&s);
    return ok ? o : nil;
}

// Unpacks into dir; returns an error text or nil.
static NSString *ABUnzip(NSString *path, NSString *dir) {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSData *z = ABMap(path);
    const uint8_t *b = [z bytes], *h;
    uint64_t len = [z length], total = 0;
    uint32_t p = 0;
    int n = ABDirectory(z, &p);
    if (n < 0) return TR(@"ZIP 파일이 손상되었습니다", @"The ZIP file is damaged");
    if (n > kMaxFiles || n == 0xFFFF) return TR(@"ZIP 안의 파일이 너무 많습니다. 나누어 주세요", @"Too many files in the ZIP; split it");
    NSString *bad = nil;  // retained: it leaves the pool
    for (int i = 0; i < n && !bad; i++) {
        @autoreleasepool {
            NSString *e = ABEntry(z, &p, &h);
            if (!e) { bad = [TR(@"ZIP 파일이 손상되었습니다", @"The ZIP file is damaged") retain]; break; }
            if ([e hasSuffix:@"/"] || ABHidden(e)) continue;
            uint32_t flags = U16(h + 8), method = U16(h + 10), crc = U32(h + 16), packed = U32(h + 20), size = U32(h + 24);
            uint64_t at = U32(h + 42);
            if (flags & 1) { bad = [TR(@"암호가 걸린 ZIP입니다. 암호 없이 다시 압축해 주세요", @"The ZIP has a password; pack it again without one") retain]; break; }
            if (size > kMaxEntry || (total += size) > kMaxTotal) { bad = [TR(@"ZIP을 풀면 너무 큽니다. 나누어 주세요", @"The ZIP is too large once unpacked; split it") retain]; break; }
            if (at + 30 > len || U32(b + at) != 0x04034b50) { bad = [TR(@"ZIP 파일이 손상되었습니다", @"The ZIP file is damaged") retain]; break; }
            at += 30 + U16(b + at + 26) + U16(b + at + 28);
            if (at + packed > len) { bad = [TR(@"ZIP 파일이 손상되었습니다", @"The ZIP file is damaged") retain]; break; }
            NSData *d = method == 0 && packed == size ? [[[NSData alloc] initWithBytes:b + at length:size] autorelease] : method == 8 ? ABInflate(b + at, packed, size) : nil;
            if (!d || crc32(0, [d bytes], (unsigned)[d length]) != crc)
                bad = [[NSString stringWithFormat:TR(@"ZIP에서 읽을 수 없는 파일: %@", @"Cannot read from the ZIP: %@"), e] retain];
            if (bad) break;
            NSString *to = [dir stringByAppendingPathComponent:e];
            [fm createDirectoryAtPath:[to stringByDeletingLastPathComponent] withIntermediateDirectories:YES attributes:nil error:NULL];
            if (![d writeToFile:to atomically:NO]) { bad = [TR(@"저장 공간이 부족합니다", @"Not enough storage") retain]; break; }
        }
    }
    return [bad autorelease];
}

static void Put(NSMutableData *d, uint32_t v, int n) {
    uint8_t b[4] = {(uint8_t)v, (uint8_t)(v >> 8), (uint8_t)(v >> 16), (uint8_t)(v >> 24)};
    [d appendBytes:b length:n];
}

// Writes a ZIP without compression. names and datas are parallel.
static BOOL ABZip(NSString *to, NSArray *names, NSArray *datas) {
    NSMutableData *o = [NSMutableData data], *c = [NSMutableData data];
    for (NSUInteger i = 0; i < [names count]; i++) {
        NSData *n = [[names objectAtIndex:i] dataUsingEncoding:NSUTF8StringEncoding], *d = [datas objectAtIndex:i];
        uint32_t at = (uint32_t)[o length], size = (uint32_t)[d length], crc = (uint32_t)crc32(0, [d bytes], size);
        for (int k = 0; k < 2; k++) {
            NSMutableData *x = k ? c : o;
            Put(x, k ? 0x02014b50 : 0x04034b50, 4);
            if (k) Put(x, 20, 2);
            Put(x, 20, 2); Put(x, 0x800, 2); Put(x, 0, 2); Put(x, 0, 2); Put(x, 0x5821, 2);
            Put(x, crc, 4); Put(x, size, 4); Put(x, size, 4); Put(x, (uint32_t)[n length], 2); Put(x, 0, 2);
            if (k) { Put(x, 0, 2); Put(x, 0, 2); Put(x, 0, 2); Put(x, 0, 4); Put(x, at, 4); }
            [x appendData:n];
        }
        [o appendData:d];
    }
    uint32_t at = (uint32_t)[o length], n = (uint32_t)[names count];
    [o appendData:c];
    Put(o, 0x06054b50, 4); Put(o, 0, 4); Put(o, n, 2); Put(o, n, 2); Put(o, (uint32_t)[c length], 4); Put(o, at, 4); Put(o, 0, 2);
    return [o writeToFile:to atomically:NO];
}

// Why an archive cannot be opened, or nil when it can be (or is no archive).
static NSString *ABArchiveError(NSData *d) {
    const uint8_t *b = [d bytes];
    uint32_t at;
    if ([d length] < 8) return nil;
    if (!memcmp(b, "Rar!", 4) || !memcmp(b, "7z\xBC\xAF", 4)) return TR(@"RAR, 7Z는 읽을 수 없습니다. ZIP으로 압축해 주세요.", @"RAR and 7Z cannot be read. Pack it as a ZIP.");
    return !memcmp(b, "PK", 2) && ABDirectory(d, &at) < 0 ? TR(@"ZIP 파일이 손상되었거나 끝까지 받아지지 않았습니다", @"The ZIP file is damaged or incomplete") : nil;
}

// ---- finding plugins in a folder ----

static BOOL In(NSString *ext, NSString *list) {
    return [ext length] && [[list componentsSeparatedByString:@" "] containsObject:ext];
}
static NSString *Ext(NSString *n) { return [[n pathExtension] lowercaseString]; }
static NSString *const kShaders = @"fs frag glsl isf pbk dctl cube json shadertoy";
static NSString *const kTexts = @"fs vs frag vert glsl isf pbk dctl cube json h inc txt shadertoy";
static NSString *const kImages = @"png jpg jpeg";
static NSString *const kDesktop = @"aex plugin ofx prm 8bf dll dylib dctle jsxbin ffx aep aepx aet jsx mogrt";

static uint64_t ABSize(NSString *path) { return [[[[NSFileManager defaultManager] attributesOfItemAtPath:path error:NULL] objectForKey:@"NSFileSize"] unsignedLongLongValue]; }

static void ABAdd(NSMutableArray *to, NSString *root, NSString *name, int kind, NSString *top) {
    ABItem *i = [[[ABItem alloc] init] autorelease];
    i->root = [root retain];
    i->name = [name retain];
    i->kind = kind;
    i->top = [top retain];
    [to addObject:i];
}

// top: which entry of the inbox the results belong to; nil means the first path component decides.
static void ABScan(NSString *root, NSMutableArray *items, int depth, NSString *top, BOOL inbox) {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSArray *all = [[fm subpathsAtPath:root] sortedArrayUsingSelector:@selector(compare:)];
    NSMutableArray *folders = [NSMutableArray array];
    for (NSUInteger i = 0; i < [all count]; i++) {
        NSString *n = [all objectAtIndex:i];
        if (ABHidden(n) || ![[n lastPathComponent] isEqualToString:@"plugin.json"]) continue;
        NSString *f = [n stringByDeletingLastPathComponent];
        BOOL inside = NO;
        for (NSUInteger k = 0; k < [folders count] && !inside; k++) inside = [f hasPrefix:[[folders objectAtIndex:k] stringByAppendingString:@"/"]] || ![[folders objectAtIndex:k] length];
        if (inside) continue;
        [folders addObject:f];
    }
    // A LUT that a DCTL of the same pack loads is part of that DCTL.
    NSMutableDictionary *used = [NSMutableDictionary dictionary];
    for (NSUInteger i = 0; i < [all count]; i++) {
        NSString *n = [all objectAtIndex:i];
        if (![Ext(n) isEqualToString:@"dctl"] || ABHidden(n) || ABSize(ABJoin(root, n)) > kMaxText) continue;
        @autoreleasepool {
            NSArray *q = [ABText([NSData dataWithContentsOfFile:ABJoin(root, n)]) componentsSeparatedByString:@"DEFINE_LUT"];
            for (NSUInteger k = 1; k < [q count]; k++) {
                NSString *a = [[[q objectAtIndex:k] componentsSeparatedByString:@")"] objectAtIndex:0];
                a = [[[a componentsSeparatedByString:@","] objectAtIndex:[[a componentsSeparatedByString:@","] count] - 1] lastPathComponent];
                a = [[a componentsSeparatedByString:@"\""] objectAtIndex:0];
                while ([a hasPrefix:@" "]) a = [a substringFromIndex:1];
                if ([a length]) [used setObject:@"" forKey:[a lowercaseString]];
            }
        }
    }
    for (NSUInteger i = 0; i < [all count]; i++) {
        NSString *n = [all objectAtIndex:i], *e = Ext(n), *path = ABJoin(root, n);
        NSString *t = top ?: [[n componentsSeparatedByString:@"/"] objectAtIndex:0];
        if (ABHidden(n) || (inbox && ([t isEqualToString:@"Installed"] || [t isEqualToString:@"Failed"]))) continue;
        BOOL dir = NO, inside = NO;
        [fm fileExistsAtPath:path isDirectory:&dir];
        for (NSUInteger k = 0; k < [folders count] && !inside; k++) {
            NSString *f = [folders objectAtIndex:k];
            if ([n isEqualToString:ABJoin(f, @"plugin.json")]) ABAdd(items, root, f, kUnpacked, t);
            inside = ![f length] || [n isEqualToString:f] || [n hasPrefix:[f stringByAppendingString:@"/"]];
        }
        if (inside) continue;
        if (In(e, kDesktop) && !(dir && ![e isEqualToString:@"plugin"])) { ABAdd(items, root, n, kUnsupported, t); continue; }
        if (dir) continue;
        if (In(e, @"aureaplugin zip rar 7z")) {
            NSData *z = ABMap(path);
            uint32_t p;
            NSString *why = ABArchiveError(z);
            if (why) { ABAdd(items, root, [NSString stringWithFormat:@"%@: %@", n, why], kBroken, t); continue; }
            if (ABDirectory(z, &p) < 0 || ABIsPackage(z)) { ABAdd(items, root, n, kNative, t); continue; }
            if (depth >= kMaxDepth) continue;
            NSString *d = ABNewFolder(), *err = ABUnzip(path, d);
            if (err) ABAdd(items, root, [NSString stringWithFormat:@"%@: %@", n, err], kBroken, t);
            else ABScan(d, items, depth + 1, t, NO);
        } else if (In(e, kShaders) && !([e isEqualToString:@"cube"] && [used objectForKey:[[n lastPathComponent] lowercaseString]])) ABAdd(items, root, n, kShader, t);
    }
}

// ---- converting ----

static NSString *ABRunConverter(NSString *json) {
#ifdef AB_HOST_TEST
    return ABTestConvert(json);
#else
    @synchronized([ABItem class]) {
        static id context;
        if (!context) {
            dlopen("/System/Library/Frameworks/JavaScriptCore.framework/JavaScriptCore", 1);
            NSString *js = [NSString stringWithContentsOfFile:[[[[NSBundle mainBundle] bundlePath] stringByAppendingPathComponent:kFolder] stringByAppendingPathComponent:@"convert.js"]
                                                     encoding:NSUTF8StringEncoding error:NULL];
            Class c = objc_getClass("JSContext");
            if (!c || !js) return nil;
            context = [[c alloc] init];
            [context evaluateScript:js];
        }
        id r = [[context objectForKeyedSubscript:@"AX"] invokeMethod:@"convertJson" withArguments:[NSArray arrayWithObjects:json, nil]];
        return [r isString] ? [r toString] : nil;
    }
#endif
}

// Files the text may read: named in it, or with the same name (.vs next to .fs), followed through includes.
static void ABNeighbours(ABItem *it, NSString *text, NSMutableDictionary *files, NSMutableDictionary *images) {
    NSArray *all = [[NSFileManager defaultManager] subpathsAtPath:it->root];
    NSString *stem = [[it->name lastPathComponent] stringByDeletingPathExtension];
    NSMutableArray *open = [NSMutableArray arrayWithObjects:text, nil];
    [files setObject:text forKey:it->name];
    for (NSUInteger q = 0; q < [open count] && q < 64; q++) {
        NSString *t = [open objectAtIndex:q];
        for (NSUInteger i = 0; i < [all count]; i++) {
            NSString *n = [all objectAtIndex:i], *l = [n lastPathComponent], *e = Ext(n);
            BOOL image = In(e, kImages);
            if ((!image && !In(e, kTexts)) || ABHidden(n) || [files objectForKey:n] || [images objectForKey:n]) continue;
            BOOL twin = q == 0 && [e isEqualToString:@"vs"] && [[l stringByDeletingPathExtension] isEqualToString:stem];
            if (!twin && [[t componentsSeparatedByString:l] count] < 2) continue;
            if (image) { [images setObject:[NSNumber numberWithInt:1] forKey:n]; continue; }
            if (ABSize(ABJoin(it->root, n)) > kMaxText) continue;
            NSString *s = ABText([NSData dataWithContentsOfFile:ABJoin(it->root, n)]);
            if (!s) continue;
            [files setObject:s forKey:n];
            [open addObject:s];
        }
    }
}

// Returns the path of a package for AUREA, or nil with *error (nil error: not a plugin at all).
// The plugin.json in a folder, changed where AUREA would refuse the plugin for it; nil when it is fine as it is.
static NSString *ABRepairedManifest(NSString *folder) {
    NSString *text = ABText([NSData dataWithContentsOfFile:[folder stringByAppendingPathComponent:@"plugin.json"]]);
    if (!text) return nil;
    NSMutableDictionary *c = [NSMutableDictionary dictionary];
    [c setObject:text forKey:@"repair"];
    NSData *j = [NSJSONSerialization dataWithJSONObject:c options:0 error:NULL];
    NSString *a = j ? ABRunConverter([[[NSString alloc] initWithBytes:[j bytes] length:[j length] encoding:NSUTF8StringEncoding] autorelease]) : nil;
    NSDictionary *r = a ? [NSJSONSerialization JSONObjectWithData:[a dataUsingEncoding:NSUTF8StringEncoding] options:0 error:NULL] : nil;
    NSString *m = [r isKindOfClass:[NSDictionary class]] ? [r objectForKey:@"manifest"] : nil;
    return [m isKindOfClass:[NSString class]] && [m length] ? m : nil;
}

static NSString *ABPackFolder(NSString *path, NSString *manifest) {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *out = [ABNewFolder() stringByAppendingPathComponent:@"plugin.aureaplugin"];
    NSMutableArray *names = [NSMutableArray array], *datas = [NSMutableArray array];
    NSArray *all = [fm subpathsAtPath:path];
    for (NSUInteger i = 0; i < [all count]; i++) {
        NSString *n = [all objectAtIndex:i];
        BOOL dir = NO;
        if (ABHidden(n) || ![fm fileExistsAtPath:ABJoin(path, n) isDirectory:&dir] || dir) continue;
        NSData *d = manifest && [n isEqualToString:@"plugin.json"] ? [manifest dataUsingEncoding:NSUTF8StringEncoding] : [NSData dataWithContentsOfFile:ABJoin(path, n)];
        if (!d) continue;
        [names addObject:n];
        [datas addObject:d];
    }
    return ABZip(out, names, datas) ? out : nil;
}

// A package AUREA reads by itself: the path of a repaired copy, or nil when nothing had to change.
static NSString *ABRepaired(NSString *path) {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *dir = ABNewFolder(), *root = dir, *out = nil;
    if (!ABUnzip(path, dir)) {
        if (![fm fileExistsAtPath:[dir stringByAppendingPathComponent:@"plugin.json"]]) {
            NSArray *in = [fm contentsOfDirectoryAtPath:dir error:NULL];
            if ([in count]) root = [dir stringByAppendingPathComponent:[in objectAtIndex:0]];
        }
        NSString *m = ABRepairedManifest(root);
        if (m) out = ABPackFolder(root, m);
    }
    [fm removeItemAtPath:dir error:NULL];
    return out;
}

static NSString *ABPrepare(ABItem *it, NSMutableArray *taken, NSString **error) {
    NSString *path = ABJoin(it->root, it->name);
    *error = it->kind == kBroken ? it->name : nil;
    if (it->kind == kBroken) return nil;
    if (it->kind == kNative) return ABRepaired(path) ?: path;
    NSString *out = [ABNewFolder() stringByAppendingPathComponent:@"plugin.aureaplugin"];
    NSMutableArray *names = [NSMutableArray array], *datas = [NSMutableArray array];
    if (it->kind == kUnpacked) return ABPackFolder(path, ABRepairedManifest(path));
    NSMutableDictionary *c = [NSMutableDictionary dictionary], *files = [NSMutableDictionary dictionary], *images = [NSMutableDictionary dictionary];
    NSString *text = @"";
    if (it->kind == kShader) {
        if (ABSize(path) > kMaxText) { *error = TR(@"파일이 너무 큽니다", @"The file is too large"); return nil; }
        text = ABText([NSData dataWithContentsOfFile:path]);
        if (!text) return nil;
        ABNeighbours(it, text, files, images);
    }

    [c setObject:it->name forKey:@"name"];
    [c setObject:text forKey:@"text"];
    [c setObject:files forKey:@"files"];
    [c setObject:images forKey:@"images"];
    [c setObject:taken ?: [NSMutableArray array] forKey:@"taken"];
    [c setObject:Korean() ? @"ko" : @"en" forKey:@"lang"];
    [c setObject:[NSNumber numberWithInt:1] forKey:@"all"];
    NSData *j = [NSJSONSerialization dataWithJSONObject:c options:0 error:NULL];
    NSString *a = j ? ABRunConverter([[[NSString alloc] initWithBytes:[j bytes] length:[j length] encoding:NSUTF8StringEncoding] autorelease]) : nil;
    NSDictionary *r = a ? [NSJSONSerialization JSONObjectWithData:[a dataUsingEncoding:NSUTF8StringEncoding] options:0 error:NULL] : nil;
    if (![r isKindOfClass:[NSDictionary class]]) { *error = TR(@"변환기를 실행할 수 없습니다", @"The converter could not run"); return nil; }
    if (![[r objectForKey:@"ok"] intValue]) {
        if (![[r objectForKey:@"unknown"] intValue]) *error = [r objectForKey:@"error"];
        return nil;
    }
    NSDictionary *f = [r objectForKey:@"files"], *bin = [r objectForKey:@"binary"], *copy = [r objectForKey:@"copy"];
    NSArray *k = [f allKeys];
    for (NSUInteger i = 0; i < [k count]; i++) {
        [names addObject:[k objectAtIndex:i]];
        [datas addObject:[[f objectForKey:[k objectAtIndex:i]] dataUsingEncoding:NSUTF8StringEncoding]];
    }
    k = [bin allKeys];
    for (NSUInteger i = 0; i < [k count]; i++) {
        [names addObject:[k objectAtIndex:i]];
        [datas addObject:[[[NSData alloc] initWithBase64EncodedString:[bin objectForKey:[k objectAtIndex:i]] options:0] autorelease]];
    }
    k = [copy allKeys];
    for (NSUInteger i = 0; i < [k count]; i++) {
        NSData *d = [NSData dataWithContentsOfFile:ABJoin(it->root, [copy objectForKey:[k objectAtIndex:i]])];
        if (!d) { *error = TR(@"이미지를 읽을 수 없습니다", @"Cannot read an image"); return nil; }
        [names addObject:[k objectAtIndex:i]];
        [datas addObject:d];
    }
    [taken addObject:[r objectForKey:@"id"]];
    if (!ABZip(out, names, datas)) { *error = TR(@"저장 공간이 부족합니다", @"Not enough storage"); return nil; }
    return out;
}

// ---- one picked file ----

@interface ABPick : NSObject {
@public
    NSString *key, *path, *error;  // path: package for AUREA; both nil: leave the file as it is
    NSMutableArray *rest, *taken, *errors;  // the other plugins of a pack, ids in use, what could not be read
}
@end
@implementation ABPick
- (void)dealloc { [key release]; [path release]; [error release]; [rest release]; [taken release]; [errors release]; [super dealloc]; }
@end

static NSString *ABFirst(NSMutableArray *items, NSMutableArray *errors, NSMutableArray *taken) {
    while ([items count]) {
        ABItem *it = [[[items objectAtIndex:0] retain] autorelease];
        [items removeObjectAtIndex:0];
        NSString *e = nil, *p = ABPrepare(it, taken, &e);
        if (p) return p;
        if (e) [errors addObject:e];
    }
    return nil;
}

static void ABRead(ABPick *r, NSString *path) {
    NSData *d = ABMap(path);
    const uint8_t *b = [d bytes];
    NSUInteger n = [d length];
    NSString *name = [path lastPathComponent], *err = nil, *p = nil;
    // AUREA adds its own ending to files it does not know.
    if ([name hasSuffix:@".aureaplugin"] && [[[name stringByDeletingPathExtension] pathExtension] length]) name = [name stringByDeletingPathExtension];
    NSMutableArray *errors = r->errors = [[NSMutableArray alloc] init];
    uint32_t at;
    r->taken = [[NSMutableArray alloc] init];
    if (n < 8) return;
    if (ABDirectory(d, &at) >= 0) {
        if (ABIsPackage(d)) {
            r->path = [ABRepaired(path) retain];
            return;
        }
        NSString *dir = ABNewFolder();
        NSMutableArray *items = [NSMutableArray array];
        err = ABUnzip(path, dir);
        if (!err) {
            ABScan(dir, items, 0, nil, NO);
            if (![items count]) return;  // nothing known inside: AUREA explains
            p = ABFirst(items, errors, r->taken);
            r->rest = [items retain];
        }
    } else if (!(err = ABArchiveError(d))) {
        // Alone in its own folder, so that nothing next to it is read.
        NSString *dir = ABNewFolder();
        BOOL exe = !memcmp(b, "MZ", 2) || !memcmp(b, "\xCF\xFA\xED\xFE", 4) || !memcmp(b, "\xCA\xFE\xBA\xBE", 4);
        ABItem *it = [[[ABItem alloc] init] autorelease];
        it->kind = exe || In(Ext(name), kDesktop) ? kUnsupported : kShader;
        if (exe && !In(Ext(name), kDesktop)) name = [name stringByAppendingString:@".aex"];
        it->root = [dir retain];
        it->name = [name retain];
        if (n > kMaxText && !exe) return;
        [[NSFileManager defaultManager] copyItemAtPath:path toPath:[dir stringByAppendingPathComponent:name] error:NULL];
        p = ABPrepare(it, r->taken, &err);
        if (!p && !err) return;
    }
    r->path = [p retain];
    if (!p) r->error = [(err ? err : [errors count] ? [errors objectAtIndex:0] : TR(@"ZIP 안에 AUREA에서 쓸 수 있는 플러그인이 없습니다", @"The ZIP holds no plugin AUREA can use")) retain];
}

struct ABCall { void (*fn)(void *); void *arg; };
static void *ABTrampoline(void *x) {
    struct ABCall *c = x;
    @autoreleasepool {
        @try { c->fn(c->arg); }
#ifdef AB_HOST_TEST
        @catch (NSException *e) { printf("EXCEPTION %s\n", [[e description] UTF8String]); }
#endif
        @catch (...) { }
    }
    return NULL;
}
// The converter is recursive, so it runs on a thread with a large stack while the caller waits.
static void ABDeep(void (*fn)(void *), void *arg) {
    struct ABCall c = {fn, arg};
    pthread_attr_t at;
    pthread_t t;
    pthread_attr_init(&at);
    pthread_attr_setstacksize(&at, 16 << 20);
    if (!pthread_create(&t, &at, ABTrampoline, &c)) pthread_join(t, NULL);
    pthread_attr_destroy(&at);
}

struct ABJob { ABItem *item; NSMutableArray *taken; NSString *path, *error; };  // path and error come back retained
static void ABPrepareJob(void *x) {
    struct ABJob *j = x;
    NSString *e = nil;
    j->path = [ABPrepare(j->item, j->taken, &e) retain];
    j->error = [e retain];
}
static void ABReadJob(void *x) {
    struct ABJob *j = x;
    ABRead((ABPick *)j->item, j->path);
}

// Hands the other plugins of a pack over, once.
static ABPick *ABTakeRest(ABPick *p) {
    if (![p->rest count] && ![p->errors count]) return nil;
    ABPick *q = [[[ABPick alloc] init] autorelease];
    q->rest = p->rest;
    q->taken = [p->taken retain];
    q->errors = p->errors;
    p->rest = p->errors = nil;
    return q;
}

// The same file is inspected first and installed after the person agreed; the work is done once.
static ABPick *gLast;
static ABPick *ABPicked(NSString *path) {
    NSDictionary *a = [[NSFileManager defaultManager] attributesOfItemAtPath:path error:NULL];
    NSString *key = [NSString stringWithFormat:@"%@|%@|%@", path, [a objectForKey:@"NSFileSize"], [a objectForKey:@"NSFileModificationDate"]];
    @synchronized([ABPick class]) {
        if (!gLast || ![gLast->key isEqualToString:key] || (gLast->path && ![[NSFileManager defaultManager] fileExistsAtPath:gLast->path])) {
            ABPick *n = [[ABPick alloc] init];
            n->key = [key retain];
            struct ABJob j = {(ABItem *)n, nil, path, nil};
            ABDeep(ABReadJob, &j);
            [gLast release];
            gLast = n;
        }
        return [[gLast retain] autorelease];
    }
}
static void ABForget(void) {
    @synchronized([ABPick class]) { [gLast release]; gLast = nil; }
}
// Frees the unpacked files unless a picked file is still waiting for the person's answer.
static void ABClean(void) {
    @synchronized([ABPick class]) {
        if (!gLast) [[NSFileManager defaultManager] removeItemAtPath:ABTemp() error:NULL];
    }
}
