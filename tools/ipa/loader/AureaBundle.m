// AureaBundle: installs the plugins shipped in Aurea.app/BundledPlugins through
// AUREA's own -[AureaEngine installPlugin:], and lets the plugin import of AUREA
// read packs and other shader formats (Import.m).
//
// Written without ARC and without blocks so the same file also builds against
// GNUstep for the host test (test/run.sh).
#import "platform.h"

static NSString *const kFolder = @"BundledPlugins";
static NSString *const kInbox = @"PluginInbox";  // in Documents, seen in the Files app
enum { kPrompt, kProgress, kMessage, kPackPrompt, kInboxPrompt };
#ifndef AB_BATCH
#define AB_BATCH 2000
#endif
enum { kBatch = AB_BATCH, kMaxCrashes = 2, kMaxErrors = 2, kSaveEvery = 10 };
static const double kSlowStart = 8.0;      // seconds spent starting the engine: from here on the card warns
static const double kTooSlow = 13.0;       // and from here on nothing more is installed (iOS closes an app after about 20 s)
#ifdef AB_HOST_TEST
static const double kFirstPromptDelay = 0.05;
#else
static const double kFirstPromptDelay = 4.0;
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
#include "Import.m"

static NSString *Install(id engine, NSString *path) { return gOriginalInstall(engine, @selector(installPlugin:), path); }

@interface ABInstaller : NSObject {
    id engine;
    NSArray *index;
    NSMutableDictionary *state;
    NSMutableArray *pending;
    NSString *source, *installed, *statePath, *markerPath;
    UIWindow *window;
    UILabel *label;
    UIButton *yes, *no;
    double startSeconds;
    NSUInteger total, doneNow, failedNow, batch;
    NSUInteger next, limit;       // position in pending and how far this run goes
    NSMutableArray *queue, *log;  // queue: ABPick, packs waiting for the worker
    NSString *inbox;
    BOOL inboxAsked, readInbox, cardShown;
    volatile BOOL active, paused, running;
    int mode;  // what the card shows
}
+ (ABInstaller *)shared;
- (void)offer:(ABPick *)p;
- (void)tell:(NSString *)text;
- (void)engineStarted:(id)e seconds:(double)s;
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
        source = [[[[NSBundle mainBundle] bundlePath] stringByAppendingPathComponent:kFolder] retain];
        installed = [[docs stringByAppendingPathComponent:@"Plugins"] retain];
        inbox = [[docs stringByAppendingPathComponent:kInbox] retain];
        queue = [[NSMutableArray alloc] init];
        log = [[NSMutableArray alloc] init];
        [fm removeItemAtPath:ABTemp() error:NULL];
        [self prepareInbox];
        statePath = [[dir stringByAppendingPathComponent:@"state.plist"] retain];
        markerPath = [[dir stringByAppendingPathComponent:@"current.txt"] retain];
        state = [[NSMutableDictionary alloc] initWithContentsOfFile:statePath];
        if (!state) state = [[NSMutableDictionary alloc] init];
        // done: ids handled once (never reinstalled, so removing a plugin sticks).
        // errors / crashes: id -> count.
        NSArray *keys = [NSArray arrayWithObjects:@"done", @"errors", @"crashes", @"messages", nil];
        for (NSUInteger i = 0; i < [keys count]; i++) {
            NSString *k = [keys objectAtIndex:i];
            NSDictionary *old = [state objectForKey:k];
            NSMutableDictionary *d = [old isKindOfClass:[NSDictionary class]]
                ? [NSMutableDictionary dictionaryWithDictionary:old] : [NSMutableDictionary dictionary];
            [state setObject:d forKey:k];
        }
        // A marker left behind means the app died while installing that plugin.
        NSString *stuck = [NSString stringWithContentsOfFile:markerPath encoding:NSUTF8StringEncoding error:NULL];
        if ([stuck length]) {
            if ([stuck hasPrefix:@"inbox/"]) [self file:[stuck substringFromIndex:6] into:@"Failed"];
            else [self bump:@"crashes" id:stuck];
            [fm removeItemAtPath:markerPath error:NULL];
            [self save];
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

- (void)bump:(NSString *)key id:(NSString *)pid {
    NSMutableDictionary *d = [state objectForKey:key];
    [d setObject:[NSNumber numberWithInt:[[d objectForKey:pid] intValue] + 1] forKey:pid];
}
- (int)count:(NSString *)key id:(NSString *)pid { return [[[state objectForKey:key] objectForKey:pid] intValue]; }
- (void)save { [state writeToFile:statePath atomically:YES]; }

- (void)engineStarted:(id)e seconds:(double)s {
    @synchronized(self) {
        [engine autorelease];
        engine = [e retain];
        startSeconds = s;
        if (running || pending) return;
        pending = [[NSMutableArray alloc] init];
    }
    [self performSelectorOnMainThread:@selector(schedule) withObject:nil waitUntilDone:NO];
}

- (void)schedule { [self performSelector:@selector(plan) withObject:nil afterDelay:kFirstPromptDelay]; }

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

- (void)plan {
    NSData *d = [NSData dataWithContentsOfFile:[source stringByAppendingPathComponent:@"index.json"]];
    index = d ? [[NSJSONSerialization JSONObjectWithData:d options:0 error:NULL] retain] : nil;
    if ([self safeMode]) return;
    if (![index isKindOfClass:[NSArray class]]) { [self checkInbox]; return; }
    NSFileManager *fm = [NSFileManager defaultManager];
    NSSet *have = [NSSet setWithArray:[fm contentsOfDirectoryAtPath:installed error:NULL] ?: [NSArray array]];
    NSMutableDictionary *done = [state objectForKey:@"done"];
    for (NSUInteger i = 0; i < [index count]; i++) {
        NSArray *e = [index objectAtIndex:i];  // [id, file]
        NSString *pid = [e objectAtIndex:0];
        if ([done objectForKey:pid]) continue;
        if ([have containsObject:pid]) {
            [done setObject:@"present" forKey:pid];
            continue;
        }
        if ([self count:@"crashes" id:pid] >= kMaxCrashes || [self count:@"errors" id:pid] >= kMaxErrors) continue;
        [pending addObject:e];
    }
    [self save];
    total = [index count];
    if (![pending count]) { [self checkInbox]; return; }
    if ([self cardBusy]) return;  // a pack came first; the next launch asks again

    // Stop before opening AUREA could get slow enough for iOS to close it.
    NSUInteger there = [have count];
    double projected = there > 200 ? startSeconds * (there + [pending count]) / there : startSeconds;
    NSString *msg;
    BOOL stop = startSeconds > kTooSlow;
    if (!stop && startSeconds > kSlowStart) {
        msg = [NSString stringWithFormat:TR(@"플러그인 %lu개가 남았습니다. AUREA 시작에 이미 %.0f초가 걸리며, 더 설치하면 더 느려집니다.",
                                            @"%lu plugins left. AUREA already takes %.0f s to start and gets slower with more."),
                                         (unsigned long)[pending count], startSeconds];
    } else if (stop) {
        msg = [NSString stringWithFormat:TR(@"플러그인 %lu개가 남았지만, AUREA 시작에 %.0f초가 걸립니다. 더 설치하면 앱이 열리지 않을 수 있습니다.",
                                            @"%lu plugins left, but AUREA already takes %.0f s to start. Installing more may stop it from opening."),
                                         (unsigned long)[pending count], startSeconds];
    } else {
        msg = [NSString stringWithFormat:TR(@"내장 플러그인 %lu개를 설치합니다 (이번 실행에서 최대 %lu개). 끝날 때까지 AUREA를 화면에 켜 두세요.%@",
                                            @"Install %lu bundled plugins (up to %lu in this launch). Keep AUREA on the screen until it ends.%@"),
                                         (unsigned long)[pending count], (unsigned long)kBatch,
                                         projected > kSlowStart ? TR(@"\n시작이 느려지면 먼저 묻습니다.", @"\nIt asks first if AUREA starts slowly.") : @""];
    }
    [self show:stop ? kMessage : kPrompt text:msg
           yes:stop ? TR(@"확인", @"OK") : startSeconds > kSlowStart ? TR(@"그래도 설치", @"Install anyway") : TR(@"설치", @"Install")
            no:stop ? @"" : TR(@"나중에", @"Later")];
}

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
            [pending release];
            pending = [[NSMutableArray alloc] init];
            [self schedule];
            return;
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
    if (m == kPrompt) [self checkInbox];
}

- (void)tapYes {
    if (mode == kProgress) {
        paused = !paused;
        [self progress];
    } else if (mode != kMessage && !running) {
        limit = next;
        doneNow = failedNow = batch = 0;
        [ABInstaller cancelPreviousPerformRequestsWithTarget:self selector:@selector(offerNow) object:nil];
        paused = NO;
        if (mode == kPrompt) limit = MIN([pending count], next + (NSUInteger)kBatch);
        readInbox = mode == kInboxPrompt;
        batch = limit - next;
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
    NSUInteger left = limit && limit == next ? [pending count] - next : 0;
    NSString *more = left ? [NSString stringWithFormat:TR(@"\n%lu개가 남았습니다. AUREA를 완전히 닫았다가 다시 열면 이어서 설치합니다.",
                                                          @"\n%lu left. Close AUREA fully and open it again to continue."), (unsigned long)left]
                   : doneNow ? TR(@"\nAUREA를 닫았다가 다시 열면 목록에 모두 나타납니다.", @"\nClose and reopen AUREA to see them all.") : @"";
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

- (void)workBundled {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *tmp = [NSTemporaryDirectory() stringByAppendingPathComponent:@"aurea-bundle.aureaplugin"];
    NSArray *e = [pending objectAtIndex:next];
    NSString *pid = [e objectAtIndex:0], *r = @"error:copy";
    [fm removeItemAtPath:tmp error:NULL];
    if ([fm copyItemAtPath:[source stringByAppendingPathComponent:[e objectAtIndex:1]] toPath:tmp error:NULL]) r = [self put:tmp marker:pid];
    [fm removeItemAtPath:tmp error:NULL];
    if ([r hasPrefix:@"ok"]) {
        [[state objectForKey:@"done"] setObject:@"installed" forKey:pid];
        doneNow++;
    } else {
        [self bump:@"errors" id:pid];
        [[state objectForKey:@"messages"] setObject:r forKey:pid];
        failedNow++;
    }
    if (++next % kSaveEvery == 0) [self save];
    [self step];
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
        if (it->kind != kNative) [[NSFileManager defaultManager] removeItemAtPath:[j.path stringByDeletingLastPathComponent] error:NULL];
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
                } else if (next < limit) [self workBundled];
                else break;
            }
        }
        [self save];
        [self performSelectorOnMainThread:@selector(finished) withObject:nil waitUntilDone:NO];
    }
}

@end

static BOOL StartHook(id self, SEL cmd, id device, double refresh, BOOL debug, NSError **error) {
    NSTimeInterval t = [NSDate timeIntervalSinceReferenceDate];
    BOOL ok = gOriginalStart(self, cmd, device, refresh, debug, error);
    if (ok) {
        @try {
            [[ABInstaller shared] engineStarted:self seconds:[NSDate timeIntervalSinceReferenceDate] - t];
        } @catch (...) {
        }
    }
    return ok;
}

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
    gOriginalStart = (StartIMP)method_setImplementation(m, (IMP)StartHook);
    gOriginalInstall = (PathIMP)method_getImplementation(in);
    Method ins = class_getInstanceMethod(c, sel_registerName("inspectPlugin:"));
    if (!ins || method_getNumberOfArguments(ins) != 3) return;
    gOriginalInspect = (PathIMP)method_setImplementation(ins, (IMP)InspectHook);
    method_setImplementation(in, (IMP)InstallHook);
}
