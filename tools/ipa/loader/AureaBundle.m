// AureaBundle: makes the plugins shipped in Aurea.app/BuiltInPlugins part of AUREA from the first start, in the groups
// of its effect browser they belong to (Builtin.m), and lets the plugin import of AUREA read packs and other shader
// formats (Import.m).
//
// Written without ARC and without blocks so the same file also builds against
// GNUstep for the host test (test/run.sh).
#import "platform.h"

static NSString *const kFolder = @"BundledPlugins";
static NSString *const kInbox = @"PluginInbox";  // in Documents, seen in the Files app
enum { kProgress, kMessage, kPackPrompt, kInboxPrompt, kFewerPrompt };
#ifdef AB_HOST_TEST
static const double kFirstCardDelay = 0.05;
#define kUnpackWait atof(getenv("UNPACK_WAIT") ?: "6")
#else
static const double kFirstCardDelay = 4.0, kUnpackWait = 6;
#endif

typedef BOOL (*StartIMP)(id, SEL, id, double, BOOL, NSError **);
static StartIMP gOriginalStart;
typedef NSString *(*PathIMP)(id, SEL, NSString *);
static PathIMP gOriginalInstall, gOriginalInspect;

static BOOL Korean(void) {
    NSArray *l = [[NSUserDefaults standardUserDefaults] objectForKey:@"AppleLanguages"];
    return [l isKindOfClass:[NSArray class]] && [l count] && [[l objectAtIndex:0] hasPrefix:@"ko"];
}
#define TR(ko, en) (Korean() ? ko : en)
#ifndef AB_HOST_TEST
BOOL ABKorean(void) { return Korean(); }
void ABToolsEngine(id engine, id model);  // Tools.m
__attribute__((used)) id gStarter;
#endif
#include "Import.m"
#include "Builtin.m"

// The unpacked files can be written again any time, so they stay out of the iCloud backup.
static void ABNoBackup(NSString *path) {
    id u = [objc_getClass("NSURL") fileURLWithPath:path];
    if ([u respondsToSelector:@selector(setResourceValue:forKey:error:)]) [u setResourceValue:[NSNumber numberWithBool:YES] forKey:@"NSURLIsExcludedFromBackupKey" error:NULL];
}

static NSString *Install(id engine, NSString *path) { return gOriginalInstall(engine, @selector(installPlugin:), path); }

@interface ABInstaller : NSObject {
    id engine;
    NSMutableDictionary *state;
    NSString *installed, *statePath, *markerPath, *startPath, *oldPath, *packsPath;
    UIWindow *window;
    UILabel *label;
    UIButton *yes, *no;
    NSUInteger doneNow, failedNow, batch;
    int loaded;  // shipped plugins in this start
    BOOL early;  // some were not unpacked yet
    NSMutableArray *queue, *log;  // queue: ABPick, packs waiting for the worker
    NSString *inbox;
    BOOL inboxAsked, readInbox, cardShown;
    volatile BOOL active, paused, running;
    int mode;  // what the card shows
}
+ (ABInstaller *)shared;
- (void)offer:(ABPick *)p;
- (void)tell:(NSString *)text;
- (void)beforeStart;
- (void)engineStarted:(id)e;
- (void)startEnded;
@end

@implementation ABInstaller

+ (ABInstaller *)shared {
    static ABInstaller *s;
    @synchronized(self) {
        if (!s) s = [[self alloc] init];
    }
    return s;
}

- (id)init {
    if ((self = [super init])) {
        active = YES;
        NSFileManager *fm = [NSFileManager defaultManager];
        NSString *docs = [NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES) objectAtIndex:0];
        NSString *lib = [NSSearchPathForDirectoriesInDomains(NSLibraryDirectory, NSUserDomainMask, YES) objectAtIndex:0];
        NSString *dir = [[lib stringByAppendingPathComponent:@"Application Support"] stringByAppendingPathComponent:@"AureaBundle"];
        [fm createDirectoryAtPath:dir withIntermediateDirectories:YES attributes:nil error:NULL];
        installed = [[docs stringByAppendingPathComponent:@"Plugins"] retain];
        inbox = [[docs stringByAppendingPathComponent:kInbox] retain];
        queue = [[NSMutableArray alloc] init];
        log = [[NSMutableArray alloc] init];
        [fm removeItemAtPath:ABTemp() error:NULL];
        [self prepareInbox];
        statePath = [[dir stringByAppendingPathComponent:@"state.plist"] retain];
        markerPath = [[dir stringByAppendingPathComponent:@"current.txt"] retain];
        startPath = [[dir stringByAppendingPathComponent:@"starting.txt"] retain];
        packsPath = [[dir stringByAppendingPathComponent:@"packs"] retain];
        oldPath = [[dir stringByAppendingPathComponent:@"old"] retain];
        state = [[NSMutableDictionary alloc] initWithContentsOfFile:statePath];
        if (!state) state = [[NSMutableDictionary alloc] init];
        // A marker left behind means the app died while installing that plugin.
        NSString *stuck = [NSString stringWithContentsOfFile:markerPath encoding:NSUTF8StringEncoding error:NULL];
        if ([stuck length]) {
            if ([stuck hasPrefix:@"inbox/"]) [self file:[stuck substringFromIndex:6] into:@"Failed"];
            [fm removeItemAtPath:markerPath error:NULL];
        }
        NSNotificationCenter *c = [NSNotificationCenter defaultCenter];
        [c addObserver:self selector:@selector(becameActive:) name:@"UIApplicationDidBecomeActiveNotification" object:nil];
        [c addObserver:self selector:@selector(resigned:) name:@"UIApplicationWillResignActiveNotification" object:nil];
        [c addObserver:self selector:@selector(resigned:) name:@"UIApplicationDidEnterBackgroundNotification" object:nil];
    }
    return self;
}

- (void)becameActive:(NSNotification *)n { active = YES; [self checkInbox]; }
- (void)resigned:(NSNotification *)n { active = NO; }

- (void)save { [state writeToFile:statePath atomically:YES]; }

// ---- the shipped plugins ----

- (void)beforeStart {
    if (loaded) return;
    NSString *from = [[[NSBundle mainBundle] bundlePath] stringByAppendingPathComponent:kShipped];
    ABReadShipped(from);
    if (!gShippedCount) return;
    if (![[state objectForKey:@"build"] isEqual:gBuild]) {  // another IPA: forget what the last one could not load
        [state setObject:gBuild forKey:@"build"];
        [state removeObjectForKey:@"limit"];
        [state removeObjectForKey:@"told"];
        [[NSFileManager defaultManager] removeItemAtPath:startPath error:NULL];
    }
    // This file is there only while AUREA loads its plugins. Still there: iOS ended the app meanwhile, so load half.
    NSString *last = [NSString stringWithContentsOfFile:startPath encoding:NSUTF8StringEncoding error:NULL];
    if ([last length]) [state setObject:[NSNumber numberWithInt:[last intValue] / 2] forKey:@"limit"];
    unsigned long long memory = [[NSProcessInfo processInfo] physicalMemory];
    NSString *files = [packsPath stringByAppendingPathComponent:gBuild];
    // iOS ends an app that blocks its first screen for 20 seconds, so the wait has a limit. What is not there by then
    // comes with the next start.
    ABUnpackAll(from, files, memory < 3500000000ULL ? 2 : 4, [NSThread isMainThread] ? kUnpackWait : 60);
    ABNoBackup(packsPath);
    ABPictures([[NSBundle mainBundle] bundlePath], from, files);
    loaded = ABLink(files, installed, oldPath, state, ABMemoryKB(memory));
    early = ABPacksIn(1) < gPacks;
    [self save];
    [[NSString stringWithFormat:@"%d", loaded] writeToFile:startPath atomically:NO encoding:NSUTF8StringEncoding error:NULL];
}

- (void)startEnded { [[NSFileManager defaultManager] removeItemAtPath:startPath error:NULL]; }

- (void)engineStarted:(id)e {
    @synchronized(self) {
        BOOL first = !engine;
        [engine autorelease];
        engine = [e retain];
        if (!first) return;
    }
    [self performSelectorOnMainThread:@selector(schedule) withObject:nil waitUntilDone:NO];
}

- (void)schedule {
#ifndef AB_HOST_TEST
    ABGroups();
#endif
    [NSThread detachNewThreadSelector:@selector(clean) toTarget:self withObject:nil];
    [self performSelector:@selector(plan) withObject:nil afterDelay:kFirstCardDelay];
}

// Folders an older version of this loader had installed, and the unpacked files of another IPA.
- (void)clean {
    @autoreleasepool {
        [NSThread setThreadPriority:0.1];
        NSFileManager *fm = [NSFileManager defaultManager];
        [fm removeItemAtPath:oldPath error:NULL];
        NSArray *builds = [fm contentsOfDirectoryAtPath:packsPath error:NULL];
        for (NSUInteger i = 0; gBuild && i < [builds count]; i++)
            if (![[builds objectAtIndex:i] isEqual:gBuild]) [fm removeItemAtPath:[packsPath stringByAppendingPathComponent:[builds objectAtIndex:i]] error:NULL];
    }
}

// Says once when not everything is loaded.
- (void)plan {
    int all = gShippedCount - (int)[[state objectForKey:@"removed"] count] - gOwn;
    if (early && ![self safeMode] && ![self cardBusy]) {
        if (ABPacksIn(0)) return [self performSelector:@selector(plan) withObject:nil afterDelay:1];  // still at it
        BOOL failed = ABPacksIn(2) > 0;
        return [self show:kMessage text:[NSString stringWithFormat:failed ? TR(@"내장 플러그인 %d개 중 %d개만 풀었습니다. 저장 공간을 1GB 이상 비우고 AUREA를 다시 열어 주세요.",
                                                                               @"Of %d built-in plugins only %d could be unpacked. Free at least 1 GB of storage and open AUREA again.")
                                                                          : TR(@"내장 플러그인 %d개를 모두 준비했습니다. 지금은 %d개가 켜져 있고, AUREA를 완전히 닫았다가 다시 열면 전부 나타납니다.",
                                                                               @"All %d built-in plugins are ready. %d are on now; close AUREA completely and open it again for the rest."), all, loaded]
                      yes:TR(@"확인", @"OK") no:@""];
    }
    NSString *told = [NSString stringWithFormat:@"%d", loaded];
    if ([self safeMode] || !gShippedCount || loaded >= all || [[state objectForKey:@"told"] isEqual:told] || [self cardBusy]) return [self checkInbox];
    [state setObject:told forKey:@"told"];
    [self save];
    if ([state objectForKey:@"limit"])
        [self show:kFewerPrompt text:[NSString stringWithFormat:TR(@"지난번에 AUREA를 여는 도중 앱이 꺼져서 내장 플러그인 %d개 중 %d개만 켰습니다. 다음에 열 때 모두 다시 켤 수 있습니다.",
                                                                    @"AUREA was closed while it was opening last time, so %d built-in plugins were cut to %d. All of them can be turned on again for the next start."), all, loaded]
               yes:TR(@"모두 켜기", @"Turn all on") no:TR(@"그대로", @"Leave it")];
    else
        [self show:kMessage text:[NSString stringWithFormat:TR(@"이 기기의 메모리에 맞춰 내장 플러그인 %d개 중 %d개를 켰습니다.", @"%d built-in plugins were cut to %d to fit the memory of this device."), all, loaded]
               yes:TR(@"확인", @"OK") no:@""];
}

// ---- PluginInbox: many files at once through the Files app ----

- (void)prepareInbox {
    NSFileManager *fm = [NSFileManager defaultManager];
    [fm createDirectoryAtPath:inbox withIntermediateDirectories:YES attributes:nil error:NULL];
    NSString *help = [inbox stringByAppendingPathComponent:TR(@"안내.txt", @"Read me.txt")];
    if (![fm fileExistsAtPath:help])
        [TR(@"이 폴더에 플러그인 파일을 여러 개 넣고 AUREA를 열면 한꺼번에 설치합니다.\n읽는 형식: .aureaplugin, .zip, .fs(ISF), .glsl, .frag, .pbk, .dctl, .cube\n이미지나 다른 파일을 쓰는 셰이더는 폴더나 ZIP 하나로 묶어 주세요.\n설치한 파일은 Installed, 읽지 못한 파일은 Failed로 옮기고 이유는 Result.txt에 적습니다.\n",
            @"Put any number of plugin files here and open AUREA: it installs them together.\nFormats: .aureaplugin, .zip, .fs (ISF), .glsl, .frag, .pbk, .dctl, .cube\nKeep a shader and the images or files it uses in one folder or ZIP.\nInstalled files move to Installed, unreadable ones to Failed, with the reason in Result.txt.\n")
            writeToFile:help atomically:YES encoding:NSUTF8StringEncoding error:NULL];
}

- (NSArray *)inboxFiles {
    NSArray *all = [[NSFileManager defaultManager] contentsOfDirectoryAtPath:inbox error:NULL];
    NSMutableArray *r = [NSMutableArray array];
    for (NSUInteger i = 0; i < [all count]; i++) {
        NSString *n = [all objectAtIndex:i];
        if (ABHidden(n) || [n hasSuffix:@".txt"] || [n isEqualToString:@"Installed"] || [n isEqualToString:@"Failed"]) continue;
        [r addObject:n];
    }
    return r;
}

- (void)file:(NSString *)top into:(NSString *)folder {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *dir = [inbox stringByAppendingPathComponent:folder], *to = [dir stringByAppendingPathComponent:top];
    [fm createDirectoryAtPath:dir withIntermediateDirectories:YES attributes:nil error:NULL];
    for (int k = 2; [fm fileExistsAtPath:to] && k < 1000; k++) to = [dir stringByAppendingPathComponent:[NSString stringWithFormat:@"%d %@", k, top]];
    [fm moveItemAtPath:[inbox stringByAppendingPathComponent:top] toPath:to error:NULL];
}

- (BOOL)safeMode { return [engine respondsToSelector:@selector(pluginsSafeMode)] && [engine pluginsSafeMode]; }
- (BOOL)cardBusy { return running || (window && mode != kProgress && cardShown); }

- (void)checkInbox {
    if (!engine || inboxAsked || [self cardBusy] || [self safeMode]) return;
    NSUInteger n = [[self inboxFiles] count];
    if (!n) return;
    inboxAsked = YES;
    [self show:kInboxPrompt text:[NSString stringWithFormat:TR(@"PluginInbox 폴더에 항목 %lu개가 있습니다. 읽어서 설치합니다. 끝날 때까지 AUREA를 화면에 켜 두세요.",
                                                               @"%lu items in the PluginInbox folder. Read and install them? Keep AUREA on the screen until it ends."), (unsigned long)n]
           yes:TR(@"설치", @"Install") no:TR(@"나중에", @"Later")];
}

// ---- the other plugins of a picked pack ----

- (void)offer:(ABPick *)p {
    @synchronized(queue) { [queue addObject:p]; }
    [self performSelectorOnMainThread:@selector(offerNow) withObject:nil waitUntilDone:NO];
}

- (void)offerNow {
    NSUInteger n = 0;
    @synchronized(queue) { for (NSUInteger i = 0; i < [queue count]; i++) n += [((ABPick *)[queue objectAtIndex:i])->rest count]; }
    if (!n || running) return;  // a running worker takes it by itself
    [self show:kPackPrompt text:[NSString stringWithFormat:TR(@"이 묶음에 플러그인 파일이 %lu개 더 있습니다. 모두 설치합니다. 끝날 때까지 AUREA를 화면에 켜 두세요.",
                                                              @"This pack holds %lu more plugin files. Install them all? Keep AUREA on the screen until it ends."), (unsigned long)n]
           yes:TR(@"모두 설치", @"Install all") no:TR(@"하나만", @"Only one")];
}

- (void)showText:(NSString *)t { if (![self cardBusy]) [self show:kMessage text:t yes:TR(@"확인", @"OK") no:@""]; }
- (void)tell:(NSString *)t { [self performSelectorOnMainThread:@selector(showText:) withObject:t waitUntilDone:NO]; }

// ---- small floating card ----

- (UIWindowScene *)scene {
    NSArray *all = [[[UIApplication sharedApplication] connectedScenes] allObjects];
    UIWindowScene *any = nil;
    for (NSUInteger i = 0; i < [all count]; i++) {
        id s = [all objectAtIndex:i];
        if (![s isKindOfClass:[UIWindowScene class]]) continue;
        any = s;
        if ([s activationState] == 0) return s;  // foreground active
    }
    return any;
}

- (void)frame:(BOOL)big {
    CGRect b = [[window screen] bounds];
    CGFloat w = big ? MIN(b.size.width - 32, 340) : 230, h = big ? 190 : 34;
    [window setFrame:CGRectMake((b.size.width - w) / 2, big ? (b.size.height - h) / 2 : 56, w, h)];
    [label setFrame:big ? CGRectMake(16, 10, w - 32, 120) : CGRectMake(10, 0, w - 20, h)];
    [yes setFrame:big ? CGRectMake(w / 2 + 6, 138, w / 2 - 22, 40) : CGRectMake(0, 0, w, h)];
    [no setFrame:CGRectMake(16, 138, w / 2 - 22, 40)];
    // As a pill the button is a clear tap area over the whole label.
    [yes setBackgroundColor:big ? [UIColor colorWithRed:0.20 green:0.45 blue:0.95 alpha:1]
                                : [UIColor colorWithRed:0 green:0 blue:0 alpha:0]];
    [no setHidden:!big || ![[no currentTitle] length]];
    [[window layer] setCornerRadius:big ? 16 : 17];
    [label setFont:[UIFont systemFontOfSize:big ? 15 : 12]];
}

- (void)show:(int)m text:(NSString *)text yes:(NSString *)y no:(NSString *)n {
    if (!window) {
        UIWindowScene *s = [self scene];
        if (!s) {  // no scene yet: try again soon
            if (m == kInboxPrompt) inboxAsked = NO;
            if (m == kPackPrompt) return [self performSelector:@selector(offerNow) withObject:nil afterDelay:1];
            if (m == kMessage) return [self performSelector:@selector(showText:) withObject:text afterDelay:1];
            [state removeObjectForKey:@"told"];
            return [self performSelector:@selector(plan) withObject:nil afterDelay:1];
        }
        window = [[UIWindow alloc] initWithWindowScene:s];
        UIViewController *vc = [[[UIViewController alloc] init] autorelease];
        [window setRootViewController:vc];
        [window setWindowLevel:1500];
        [window setClipsToBounds:YES];
        UIView *v = [vc view];
        UIColor *back = [UIColor colorWithRed:0.11 green:0.11 blue:0.13 alpha:0.96];
        [window setBackgroundColor:back];
        [v setBackgroundColor:back];
        label = [[UILabel alloc] init];
        [label setTextColor:[UIColor whiteColor]];
        [label setNumberOfLines:0];
        [label setTextAlignment:1];
        yes = [[UIButton buttonWithType:0] retain];
        no = [[UIButton buttonWithType:0] retain];
        [yes addTarget:self action:@selector(tapYes) forControlEvents:1 << 6];
        [no addTarget:self action:@selector(tapNo) forControlEvents:1 << 6];
        [no setBackgroundColor:[UIColor colorWithRed:0.25 green:0.25 blue:0.29 alpha:1]];
        [[yes layer] setCornerRadius:10];
        [[no layer] setCornerRadius:10];
        [v addSubview:label];
        [v addSubview:yes];
        [v addSubview:no];
    }
    mode = m;
    [label setText:text];
    [yes setTitle:y forState:0];
    [no setTitle:n forState:0];
    [self frame:YES];
    cardShown = YES;
    [window setHidden:NO];
}

- (void)hide {
    cardShown = NO;
    [window setHidden:YES];
}

- (void)tapNo {
    int m = mode;
    if (m == kPackPrompt) @synchronized(queue) { while ([queue count]) [queue removeObjectAtIndex:0]; }
    [self hide];
    if (m == kFewerPrompt) [self checkInbox];
}

- (void)tapYes {
    if (mode == kProgress) {
        paused = !paused;
        [self progress];
    } else if (mode == kFewerPrompt) {
        [state removeObjectForKey:@"limit"];
        [state removeObjectForKey:@"told"];
        [self save];
        [self hide];
        [self checkInbox];
    } else if (mode != kMessage && !running) {
        doneNow = failedNow = batch = 0;
        [ABInstaller cancelPreviousPerformRequestsWithTarget:self selector:@selector(offerNow) object:nil];
        paused = NO;
        readInbox = mode == kInboxPrompt;
        running = YES;
        mode = kProgress;
        [yes setTitle:@"" forState:0];
        [no setTitle:@"" forState:0];
        [self frame:NO];
        [self progress];
        [[UIApplication sharedApplication] setIdleTimerDisabled:YES];
        [NSThread detachNewThreadSelector:@selector(work) toTarget:self withObject:nil];
    } else {
        [self hide];
    }
}

- (void)progress {
    if (mode != kProgress) return;
    [label setText:[NSString stringWithFormat:paused ? TR(@"일시정지 %lu / %lu (탭: 계속)", @"Paused %lu / %lu (tap: resume)")
                                                     : TR(@"플러그인 설치 %lu / %lu", @"Installing plugins %lu / %lu"),
                                              (unsigned long)(doneNow + failedNow), (unsigned long)batch]];
}

- (void)finished {
    running = NO;
    [[UIApplication sharedApplication] setIdleTimerDisabled:NO];
    NSString *more = @"";
    if ([log count]) {
        NSString *all = @"";
        for (NSUInteger i = 0; i < [log count]; i++) all = [[all stringByAppendingString:[log objectAtIndex:i]] stringByAppendingString:@"\n"];
        [all writeToFile:[inbox stringByAppendingPathComponent:@"Result.txt"] atomically:YES encoding:NSUTF8StringEncoding error:NULL];
        NSString *first = [log objectAtIndex:0];
        if ([first length] > 90) first = [[first substringToIndex:90] stringByAppendingString:@"..."];
        more = [NSString stringWithFormat:TR(@"\n%@\n전체 이유: PluginInbox/Result.txt", @"\n%@\nAll reasons: PluginInbox/Result.txt"), first];
        [log release];
        log = [[NSMutableArray alloc] init];
    }
    @synchronized(queue) { if (![queue count]) ABClean(); }
    [self show:kMessage text:[NSString stringWithFormat:TR(@"설치 완료 %lu개, 실패 %lu개.%@", @"Installed %lu, failed %lu.%@"),
                                          (unsigned long)doneNow, (unsigned long)failedNow, more]
           yes:TR(@"확인", @"OK") no:@""];
    @synchronized(queue) { if ([queue count]) [self performSelector:@selector(offerNow) withObject:nil afterDelay:1]; }
}

// ---- background thread ----

- (void)wait { while (!active || paused) [NSThread sleepForTimeInterval:0.3]; }  // the GPU is off limits in the background

// Installs one package. When it fails because the app left the screen, it runs again.
- (NSString *)put:(NSString *)path marker:(NSString *)mark {
    NSFileManager *fm = [NSFileManager defaultManager];
    for (;;) {
        [self wait];
        NSString *r = nil;
        if (mark) [mark writeToFile:markerPath atomically:YES encoding:NSUTF8StringEncoding error:NULL];
        BOOL wasActive = active;
        @try {
            r = Install(engine, path);
        } @catch (...) {
            r = @"error:exception";
        }
        if (mark) [fm removeItemAtPath:markerPath error:NULL];
        if (![r isKindOfClass:[NSString class]]) r = @"error:no answer";
        if ([r hasPrefix:@"ok"] || (wasActive && active)) return r;
    }
}

- (void)step {
    [self performSelectorOnMainThread:@selector(progress) withObject:nil waitUntilDone:NO];
    [NSThread sleepForTimeInterval:0.02];  // let the editor breathe
}

- (void)workItem:(ABItem *)it of:(ABPick *)p results:(NSMutableDictionary *)tops {
    struct ABJob j = {it, p->taken, nil, nil};
    ABDeep(ABPrepareJob, &j);
    [j.path autorelease];
    [j.error autorelease];
    NSString *error = j.error, *name = [it->name lastPathComponent];
    if (j.path) {
        NSString *r = [self put:j.path marker:tops ? [@"inbox/" stringByAppendingString:it->top] : nil];
        if (![r hasPrefix:@"ok"]) error = [NSString stringWithFormat:@"%@: %@", name, [r hasPrefix:@"error:"] ? [r substringFromIndex:6] : r];
        if (![j.path isEqualToString:ABJoin(it->root, it->name)]) [[NSFileManager defaultManager] removeItemAtPath:[j.path stringByDeletingLastPathComponent] error:NULL];
    }
    if (error) { failedNow++; [log addObject:error]; }
    else if (j.path) doneNow++;
    else batch--;  // not a plugin: a header, a data file
    int was = [[tops objectForKey:it->top] intValue];  // 1: something installed, 2: something failed
    [tops setObject:[NSNumber numberWithInt:was | (error ? 2 : j.path ? 1 : 0)] forKey:it->top ?: @""];
    [self step];
}

- (void)workPack:(ABPick *)p fromInbox:(BOOL)box {
    NSMutableDictionary *tops = box ? [NSMutableDictionary dictionary] : nil;
    [log addObjectsFromArray:p->errors];
    failedNow += [p->errors count];
    batch += [p->rest count] + [p->errors count];
    while ([p->rest count]) {
        @autoreleasepool {
            ABItem *it = [[[p->rest objectAtIndex:0] retain] autorelease];
            [p->rest removeObjectAtIndex:0];
            [self workItem:it of:p results:tops];
        }
    }
    if (!box) return;
    NSArray *files = [self inboxFiles];
    for (NSUInteger i = 0; i < [files count]; i++) {
        NSString *top = [files objectAtIndex:i];
        NSNumber *n = [tops objectForKey:top];
        if (!n || ![n intValue]) [log addObject:[NSString stringWithFormat:@"%@: %@", top, TR(@"플러그인을 찾지 못했습니다", @"No plugin found")]];
        [self file:top into:[n intValue] == 1 ? @"Installed" : @"Failed"];
    }
}

- (void)work {
    @autoreleasepool {
        [NSThread setThreadPriority:0.2];
        for (;;) {
            @autoreleasepool {
                ABPick *p = nil;
                @synchronized(queue) {
                    if ([queue count]) {
                        p = [[[queue objectAtIndex:0] retain] autorelease];
                        [queue removeObjectAtIndex:0];
                    }
                }
                if (p) [self workPack:p fromInbox:NO];
                else if (readInbox) {
                    readInbox = NO;
                    p = [[[ABPick alloc] init] autorelease];
                    p->rest = [[NSMutableArray alloc] init];
                    p->taken = [[NSMutableArray alloc] init];
                    ABScan(inbox, p->rest, 0, nil, YES);
                    [self workPack:p fromInbox:YES];
                } else break;
            }
        }
        [self performSelectorOnMainThread:@selector(finished) withObject:nil waitUntilDone:NO];
    }
}

@end

static BOOL StartHook(id self, SEL cmd, id device, double refresh, BOOL debug, NSError **error) {
#ifndef AB_HOST_TEST
    id starter = gStarter;
#endif
    @try { [[ABInstaller shared] beforeStart]; } @catch (...) { }
    BOOL ok = gOriginalStart(self, cmd, device, refresh, debug, error);
    @try { [[ABInstaller shared] startEnded]; } @catch (...) { }
    if (ok) {
        @try {
            [[ABInstaller shared] engineStarted:self];
        } @catch (...) {
        }
#ifndef AB_HOST_TEST
        @try { ABToolsEngine(self, starter); } @catch (...) { }
#endif
    }
    return ok;
}

#ifndef AB_HOST_TEST
// AUREA starts its engine from a method of AureaModel; Swift keeps that object in x20.
__attribute__((naked, used)) static BOOL StartEntry(id self, SEL cmd, id device, double refresh, BOOL debug, NSError **error) {
    __asm__("adrp x16, _gStarter@PAGE\n str x20, [x16, _gStarter@PAGEOFF]\n b %0" :: "S"(StartHook));
}
#else
#define StartEntry StartHook
#endif

static NSString *InspectHook(id self, SEL cmd, NSString *path) {
    @try {
        ABPick *p = ABPicked(path);
        if (p->path) return gOriginalInspect(self, cmd, p->path);
        if (p->error) {
            [[ABInstaller shared] tell:p->error];
            NSMutableDictionary *d = [NSMutableDictionary dictionary];
            [d setObject:[NSNumber numberWithBool:NO] forKey:@"ok"];
            [d setObject:p->error forKey:@"error"];
            NSData *j = [NSJSONSerialization dataWithJSONObject:d options:0 error:NULL];
            return [[[NSString alloc] initWithBytes:[j bytes] length:[j length] encoding:NSUTF8StringEncoding] autorelease];
        }
    } @catch (...) {
    }
    return gOriginalInspect(self, cmd, path);
}

static NSString *InstallHook(id self, SEL cmd, NSString *path) {
    ABPick *p = nil;
    @try { p = ABPicked(path); } @catch (...) { }
    if (p && p->error && !p->path) return [@"error:" stringByAppendingString:p->error];
    NSString *r = gOriginalInstall(self, cmd, p && p->path ? p->path : path);
    if (p && p->path && [r hasPrefix:@"ok"]) {
        @try {
            ABForget();
            ABPick *q = ABTakeRest(p);
            if (q && [q->rest count]) [[ABInstaller shared] offer:q];
            else if (q) [[ABInstaller shared] tell:[q->errors objectAtIndex:0]];
        } @catch (...) {
        }
    }
    return r;
}

__attribute__((constructor)) static void AureaBundleInit(void) {
    Class c = objc_getClass("AureaEngine");
    SEL s = sel_registerName("startWithDevice:refreshRate:debug:error:");
    Method m = c ? class_getInstanceMethod(c, s) : NULL;
    // Hook only when the methods are exactly what this file expects.
    Method in = c ? class_getInstanceMethod(c, sel_registerName("installPlugin:")) : NULL;
    if (!m || !in || method_getNumberOfArguments(m) != 6 || method_getNumberOfArguments(in) != 3) return;
    gOriginalStart = (StartIMP)method_setImplementation(m, (IMP)StartEntry);
    gOriginalInstall = (PathIMP)method_getImplementation(in);
    Method ins = class_getInstanceMethod(c, sel_registerName("inspectPlugin:"));
    if (!ins || method_getNumberOfArguments(ins) != 3) return;
    gOriginalInspect = (PathIMP)method_setImplementation(ins, (IMP)InspectHook);
    method_setImplementation(in, (IMP)InstallHook);
}
