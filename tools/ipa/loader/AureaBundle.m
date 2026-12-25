// AureaBundle: installs the plugins shipped in Aurea.app/BundledPlugins through
// AUREA's own -[AureaEngine installPlugin:].
//
// Written without ARC and without blocks so the same file also builds against
// GNUstep for the host test (test/run.sh).
#import "platform.h"

static NSString *const kFolder = @"BundledPlugins";
enum { kPrompt, kProgress, kMessage };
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

static BOOL Korean(void) {
    NSArray *l = [[NSUserDefaults standardUserDefaults] objectForKey:@"AppleLanguages"];
    return [l isKindOfClass:[NSArray class]] && [l count] && [[l objectAtIndex:0] hasPrefix:@"ko"];
}
#define TR(ko, en) (Korean() ? ko : en)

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
    volatile BOOL active, paused, running;
    int mode;  // what the card shows: kPrompt, kProgress or kMessage
}
+ (ABInstaller *)shared;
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
            [self bump:@"crashes" id:stuck];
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

- (void)becameActive:(NSNotification *)n { active = YES; }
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

- (void)plan {
    NSData *d = [NSData dataWithContentsOfFile:[source stringByAppendingPathComponent:@"index.json"]];
    index = d ? [[NSJSONSerialization JSONObjectWithData:d options:0 error:NULL] retain] : nil;
    if (![index isKindOfClass:[NSArray class]]) return;
    if ([engine respondsToSelector:@selector(pluginsSafeMode)] && [engine pluginsSafeMode]) return;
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
    if (![pending count]) return;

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
    [window setHidden:NO];
}

- (void)hide {
    [window setHidden:YES];
}

- (void)tapNo { [self hide]; }

- (void)tapYes {
    if (mode == kProgress) {
        paused = !paused;
        [self progress];
    } else if (mode == kPrompt && !running) {
        running = YES;
        mode = kProgress;
        batch = MIN([pending count], (NSUInteger)kBatch);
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
    NSUInteger left = [pending count] - (doneNow + failedNow);
    NSString *more = left ? [NSString stringWithFormat:TR(@"\n%lu개가 남았습니다. AUREA를 완전히 닫았다가 다시 열면 이어서 설치합니다.",
                                                          @"\n%lu left. Close AUREA fully and open it again to continue."), (unsigned long)left]
                          : TR(@"\nAUREA를 닫았다가 다시 열면 목록에 모두 나타납니다.", @"\nClose and reopen AUREA to see them all.");
    [self show:kMessage text:[NSString stringWithFormat:TR(@"설치 완료 %lu개, 실패 %lu개.%@", @"Installed %lu, failed %lu.%@"),
                                          (unsigned long)doneNow, (unsigned long)failedNow, more]
           yes:TR(@"확인", @"OK") no:@""];
}

// ---- background thread ----

- (void)work {
    @autoreleasepool {
        [NSThread setThreadPriority:0.2];
        NSFileManager *fm = [NSFileManager defaultManager];
        NSString *tmp = [NSTemporaryDirectory() stringByAppendingPathComponent:@"aurea-bundle.aureaplugin"];
        for (NSUInteger i = 0; i < batch;) {
            @autoreleasepool {
                if (!active || paused) {  // the GPU is off limits in the background
                    [NSThread sleepForTimeInterval:0.3];
                    continue;
                }
                NSArray *e = [pending objectAtIndex:i];
                NSString *pid = [e objectAtIndex:0], *r = nil;
                [pid writeToFile:markerPath atomically:YES encoding:NSUTF8StringEncoding error:NULL];
                [fm removeItemAtPath:tmp error:NULL];
                BOOL wasActive = active;
                @try {
                    if ([fm copyItemAtPath:[source stringByAppendingPathComponent:[e objectAtIndex:1]] toPath:tmp error:NULL])
                        r = [engine installPlugin:tmp];
                } @catch (...) {
                    r = @"error:exception";
                }
                [fm removeItemAtPath:markerPath error:NULL];
                if ([r isKindOfClass:[NSString class]] && [r hasPrefix:@"ok"]) {
                    [[state objectForKey:@"done"] setObject:@"installed" forKey:pid];
                    doneNow++;
                    i++;
                } else if (wasActive && active) {
                    [self bump:@"errors" id:pid];
                    [[state objectForKey:@"messages"] setObject:r ? [r description] : @"no answer" forKey:pid];
                    failedNow++;
                    i++;
                }  // else: it failed because the app left the screen, so the same plugin runs again
                if (i % kSaveEvery == 0) [self save];
                [self performSelectorOnMainThread:@selector(progress) withObject:nil waitUntilDone:NO];
                [NSThread sleepForTimeInterval:0.02];  // let the editor breathe
            }
        }
        [fm removeItemAtPath:tmp error:NULL];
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

__attribute__((constructor)) static void AureaBundleInit(void) {
    Class c = objc_getClass("AureaEngine");
    SEL s = sel_registerName("startWithDevice:refreshRate:debug:error:");
    Method m = c ? class_getInstanceMethod(c, s) : NULL;
    // Hook only when both methods are exactly what this file expects.
    if (m && class_getInstanceMethod(c, sel_registerName("installPlugin:")) && method_getNumberOfArguments(m) == 6)
        gOriginalStart = (StartIMP)method_setImplementation(m, (IMP)StartHook);
}
