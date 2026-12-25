// The tools page: a small "Tools" button over AUREA opens a window with the True
// Motion+ app inside (compress, trim, merge, GIF, slow motion, ... loaded on first
// use) and the video downloader (yt-dlp, PyCore.c). What they make goes straight
// into AUREA's timeline through AUREA's own import function.
#import "platform.h"
#import "ios/tools_min.h"
#include "PyCore.h"

BOOL ABKorean(void);
#define TR(ko, en) (ABKorean() ? ko : en)
#define TM_CLASS(name) objc_getClass(name)

static id gEngine, gModel;
static NSString *gHome, *gState;  // True Motion+'s home; our own folder

static NSString *Folder(NSUInteger which) { return [NSSearchPathForDirectoriesInDomains(which, NSUserDomainMask, YES) objectAtIndex:0]; }
static NSString *InBundle(NSString *p) { return [[[NSBundle mainBundle] bundlePath] stringByAppendingPathComponent:p]; }
static void MakeDir(NSString *p) { [[NSFileManager defaultManager] createDirectoryAtPath:p withIntermediateDirectories:YES attributes:nil error:NULL]; }
static UIColor *Gray(CGFloat w, CGFloat a) { return [UIColor colorWithRed:w green:w blue:w * 1.08 alpha:a]; }

static NSArray *Windows(void) {
    NSMutableArray *r = [NSMutableArray array];
    NSArray *scenes = [[[UIApplication sharedApplication] connectedScenes] allObjects];
    for (NSUInteger i = 0; i < [scenes count]; i++)
        if ([[scenes objectAtIndex:i] isKindOfClass:[UIWindowScene class]]) [r addObjectsFromArray:[[scenes objectAtIndex:i] windows]];
    return r;
}

static UIWindow *AureaWindow(void) {
    NSArray *all = Windows();
    for (NSUInteger i = 0; i < [all count]; i++) {
        UIWindow *w = [all objectAtIndex:i];
        if ([w windowLevel] == 0 && ![w isHidden] && [w rootViewController]) return w;
    }
    return nil;
}

// ---------------------------------------------------------------- timeline

// Addresses in AUREA 1.2.5 (build_ipa.py accepts no other version); each is compared
// with the code that has to be there before anything is called.
enum { kImport = 0xC0D654, kRefresh = 0xC86AD4, kKeyPath = 0x285ADCC, kPublished = 0x2855024, kRelease = 0x285AEF8, kPathA = 0x28C5AF0, kPathB = 0x28C5B18 };
typedef __attribute__((swiftcall)) void (*ImportFn)(void *url, int kind, long long layer, int noLayer, int a, int b, __attribute__((swift_context)) void *model);
typedef __attribute__((swiftcall)) void (*RefreshFn)(__attribute__((swift_context)) void *model);
typedef struct { char b[256]; } Big;  // returned through x8, like Swift's indirect results

static const char *AureaImage(void) {
    static const char *base;
    if (!base) {
        for (unsigned i = 0; i < _dyld_image_count() && !base; i++)
            if (_dyld_get_image_header(i)[3] == 2) base = (const char *)_dyld_get_image_header(i);
        static const unsigned want[][5] = {
            {kImport, 0xa9ba6ffc, 0xa90167fa, 0xa9025ff8, 0xa90357f6}, {kRefresh, 0x6db923e9, 0xa9016ffc, 0xa90267fa, 0xa9035ff8},
            {kKeyPath, 0xb0050330, 0xf946aa10, 0xd61f0200, 0xb0050330}, {kPublished, 0xf0050330, 0xf9419a10, 0xd61f0200, 0xf0050330},
            {kRelease, 0xb0050330, 0xf9471210, 0xd61f0200, 0xb0050330}};
        for (int i = 0; base && i < 5; i++)
            if (memcmp(base + want[i][0], want[i] + 1, 16)) base = NULL;
        if (!base) base = "";
    }
    return *base ? base : NULL;
}

static BOOL ModelReady(void) {
    return gModel && gEngine && AureaImage() && *(id *)((char *)gModel + 0x10) == gEngine;
}

static BOOL Importing(void) {  // AureaModel._importingMedia
    const char *base = AureaImage();
    void *(*keyPath)(const void *, const void *) = (void *)(base + kKeyPath);
    void (*release)(void *) = (void *)(base + kRelease);
    Big (*get)(id, void *, void *) = (void *)(base + kPublished);
    void *a = keyPath(base + kPathA, NULL), *b = keyPath(base + kPathB, NULL);
    Big r = get(gModel, a, b);
    release(a);
    release(b);
    return r.b[0] & 1;
}

static BOOL MetalView(UIView *v, int depth) {
    if (!strcmp(object_getClassName(v), "AureaMetalView")) return [v respondsToSelector:@selector(surfaceAttached)] && [v surfaceAttached];
    NSArray *s = [v subviews];
    for (NSUInteger i = 0; depth < 60 && i < [s count]; i++)
        if (MetalView([s objectAtIndex:i], depth + 1)) return YES;
    return NO;
}

static BOOL ProjectOpen(void) {
    UIWindow *w = AureaWindow();
    return w && ModelReady() && MetalView(w, 0);
}

static int Kind(NSString *path) {  // 0 video, 1 sound, 2 picture, 9 GIF, -1 something else
    NSString *e = [[path pathExtension] lowercaseString];
    if ([[NSArray arrayWithObjects:@"mp4", @"mov", @"m4v", @"webm", @"mkv", @"3gp", nil] containsObject:e]) return 0;
    if ([[NSArray arrayWithObjects:@"m4a", @"mp3", @"wav", @"aac", @"flac", @"ogg", @"opus", @"aiff", @"aif", @"caf", nil] containsObject:e]) return 1;
    if ([[NSArray arrayWithObjects:@"png", @"jpg", @"jpeg", @"webp", @"heic", @"bmp", @"tif", @"tiff", nil] containsObject:e]) return 2;
    return [e isEqualToString:@"gif"] ? 9 : -1;
}

@interface ABTimeline : NSObject {
    NSMutableArray *queue;  // [path, remove afterwards]
    NSArray *current;
    NSUInteger before;
    int idle;
    BOOL ticking;
}
+ (ABTimeline *)shared;
- (BOOL)add:(NSString *)path remove:(BOOL)r;  // NO: it waits until a project is open
@end

@interface ABTools : NSObject {
    UIButton *button;
    UIWindow *window;
    UIViewController *root, *motion, *loader, *login, *page;
    UIView *bar;
    UIButton *back, *tools, *download;
    WKWebView *web, *loginWeb;
    NSMutableDictionary *seen, *requests;
    NSMutableArray *fresh;
    BOOL python, asking, moved, failed;
    NSString *failure, *version;
}
+ (ABTools *)shared;
+ (void)openDownloader;
- (void)toast:(NSString *)t;
- (void)layout;
- (void)send:(NSDictionary *)m;
- (void)state;
@end

@implementation ABTimeline

+ (ABTimeline *)shared {
    static ABTimeline *s;
    if (!s) s = [[self alloc] init];
    return s;
}

- (id)init {
    if ((self = [super init])) queue = [[NSMutableArray alloc] init];
    return self;
}

- (NSUInteger)layerCount {
    id l = [gEngine respondsToSelector:@selector(layers)] ? [gEngine layers] : nil;
    return [l isKindOfClass:[NSArray class]] ? [l count] : 0;
}

- (BOOL)add:(NSString *)path remove:(BOOL)r {
    [queue addObject:[NSArray arrayWithObjects:path, [NSNumber numberWithBool:r], nil]];
    if (!ticking) {
        ticking = YES;
        [self performSelector:@selector(tick) withObject:nil afterDelay:0.05];
    }
    return ProjectOpen();
}

- (void)again:(double)s { [self performSelector:@selector(tick) withObject:nil afterDelay:s]; }

- (void)finish:(BOOL)ok error:(NSString *)e {
    NSString *path = [current objectAtIndex:0], *name = [path lastPathComponent];
    if (ok && [[current objectAtIndex:1] boolValue]) [[NSFileManager defaultManager] removeItemAtPath:path error:NULL];
    if (!ok && [[current objectAtIndex:1] boolValue]) {  // never lose a download: keep it where the Files app shows it
        NSString *dir = [Folder(NSDocumentDirectory) stringByAppendingPathComponent:@"Downloads"];
        MakeDir(dir);
        [[NSFileManager defaultManager] moveItemAtPath:path toPath:[dir stringByAppendingPathComponent:name] error:NULL];
        e = [NSString stringWithFormat:TR(@"%@\n파일은 파일 앱의 AUREA/Downloads에 있습니다.", @"%@\nThe file is in AUREA/Downloads in the Files app."), e ?: @""];
    }
    [[ABTools shared] toast:ok ? [NSString stringWithFormat:TR(@"타임라인에 넣었습니다: %@", @"Added to the timeline: %@"), name]
                               : [NSString stringWithFormat:TR(@"타임라인에 넣지 못했습니다: %@\n%@", @"Could not add to the timeline: %@\n%@"), name, e ?: @""]];
    [current release];
    current = nil;
}

- (void)gif:(NSString *)path {  // off the main thread, like AUREA's own imports
    @autoreleasepool {
        NSString *dir = [Folder(NSDocumentDirectory) stringByAppendingPathComponent:@"Media"];
        NSString *to = [dir stringByAppendingPathComponent:[NSString stringWithFormat:@"Media %@.gif", [[NSUUID UUID] UUIDString]]];
        MakeDir(dir);
        long long layer = -1;
        @try {
            if ([[NSFileManager defaultManager] copyItemAtPath:path toPath:to error:NULL])
                layer = [gEngine importGIF:to name:[[path lastPathComponent] stringByDeletingPathExtension]];
        } @catch (...) {
        }
        [self performSelectorOnMainThread:@selector(gifDone:) withObject:[NSNumber numberWithDouble:(double)layer] waitUntilDone:NO];
    }
}

- (void)gifDone:(NSNumber *)n {
    BOOL ok = [n doubleValue] >= 0;
    if (ok && ModelReady()) {
        [gEngine selectLayers:[NSArray arrayWithObjects:[NSNumber numberWithInt:[n intValue]], nil]];
        ((RefreshFn)(void *)(AureaImage() + kRefresh))(gModel);
    }
    [self finish:ok error:ok ? nil : [gEngine lastImportError]];
    [self again:0.3];
}

- (void)tick {
    if (current) {  // AUREA is importing it
        if (Importing()) idle = 0;
        else if (++idle > 2) [self finish:[self layerCount] > before error:[gEngine lastImportError]];
        return [self again:0.3];
    }
    if (![queue count]) {
        ticking = NO;
        return;
    }
    if (!ProjectOpen() || Importing()) return [self again:1];
    current = [[queue objectAtIndex:0] retain];
    [queue removeObjectAtIndex:0];
    NSString *path = [current objectAtIndex:0];
    int kind = Kind(path);
    before = [self layerCount];
    idle = 0;
    if (kind == 9) return [NSThread detachNewThreadSelector:@selector(gif:) toTarget:self withObject:path];
    static Big (*url)(NSURL *);
    if (!url) url = (void *)dlsym((void *)-2L, "$s10Foundation3URLV36_unconditionallyBridgeFromObjectiveCyACSo5NSURLCSgFZ");
    if (!url || kind < 0) [self finish:NO error:TR(@"지원하지 않는 형식입니다.", @"Unsupported format.")];
    else {
        Big *value = malloc(sizeof(Big));  // a Swift URL; AUREA copies it, these few bytes stay
        *value = url([NSURL fileURLWithPath:path]);
        ((ImportFn)(void *)(AureaImage() + kImport))(value, kind, 0, 1, 0, 0, gModel);
    }
    [self again:0.3];
}

@end

// ---------------------------------------------------------------- Python callbacks (its own thread)

static void PyResult(const char *json) {
    @autoreleasepool { [[ABTools shared] performSelectorOnMainThread:@selector(answered:) withObject:[NSString stringWithUTF8String:json] waitUntilDone:NO]; }
}
static void PyProgress(double part, const char *phase) {
    @autoreleasepool {
        [[ABTools shared] performSelectorOnMainThread:@selector(progressed:) withObject:[NSArray arrayWithObjects:[NSNumber numberWithDouble:part], [NSString stringWithUTF8String:phase], nil] waitUntilDone:NO];
    }
}
static void PyLog(const char *line) {}
static void PyFailed(const char *why) {
    @autoreleasepool { [[ABTools shared] performSelectorOnMainThread:@selector(pythonFailed:) withObject:[NSString stringWithUTF8String:why] ?: @"?" waitUntilDone:NO]; }
}

// ---------------------------------------------------------------- True Motion+

__attribute__((visibility("default"))) NSString *ABHomeDirectory(void) { return gHome; }

static NSString *ReadText(NSString *p) { return [NSString stringWithContentsOfFile:p encoding:NSUTF8StringEncoding error:NULL]; }

// Its files live in Library/TrueMotion; projects, media and results show in the Files app under AUREA/TrueMotion.
static void PrepareHome(void) {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *library = Folder(NSLibraryDirectory), *container = [library stringByDeletingLastPathComponent];
    NSString *support = [gHome stringByAppendingPathComponent:@"Library/Application Support/AbsentMotion"];
    MakeDir([support stringByAppendingPathComponent:@"prefs"]);
    MakeDir([gHome stringByAppendingPathComponent:@"Library/Caches"]);
    MakeDir([Folder(NSDocumentDirectory) stringByAppendingPathComponent:@"TrueMotion"]);
    symlink("../../Documents/TrueMotion", [[gHome stringByAppendingPathComponent:@"Documents"] UTF8String]);
    symlink("..", [[gHome stringByAppendingPathComponent:@"Library/TrueMotion"] UTF8String]);  // for paths saved before an app update
    // iOS renames the container at every update: list the earlier names (never this one), so saved paths are found again
    NSString *mine = [gState stringByAppendingPathComponent:@"containers.txt"], *now = [container lastPathComponent], *old = ReadText(mine) ?: @"", *list = @"";
    NSArray *names = [old componentsSeparatedByString:@"\n"];
    for (NSUInteger i = 0; i < [names count]; i++) {
        NSString *n = [names objectAtIndex:i];
        if ([n length] && ![n isEqualToString:now]) list = [[list stringByAppendingString:n] stringByAppendingString:@"\n"];
    }
    [list writeToFile:[support stringByAppendingPathComponent:@"homes"] atomically:YES encoding:NSUTF8StringEncoding error:NULL];
    [[[list stringByAppendingString:now] stringByAppendingString:@"\n"] writeToFile:mine atomically:YES encoding:NSUTF8StringEncoding error:NULL];
    NSString *prefs = [support stringByAppendingPathComponent:@"prefs/settings.properties"];
    if (![fm fileExistsAtPath:prefs])
        [@"onboarding=2\nlookChosen=true\ncheckUpdates=false\nupdatesAsked=true\ntoolsHidden=\n"
          "toolsKnown=compress,trim,extract,gif,merge,downloader,enhance,split,slowmo,convert,importer,send\n"
            writeToFile:prefs atomically:YES encoding:NSUTF8StringEncoding error:NULL];
}

// Results stay out of the photo library until the person asks for it: the card offers the timeline first.
static void SaveToPhotosHook(id self, SEL cmd, NSString *path, void (^done)(NSString *)) {
    if (done) [ABTools performSelectorOnMainThread:@selector(notSaved:) withObject:[[done copy] autorelease] waitUntilDone:NO];
}

// ---------------------------------------------------------------- the window

@interface ABRoot : UIViewController
@end
@implementation ABRoot
- (void)viewDidLayoutSubviews {
    [super viewDidLayoutSubviews];
    [[ABTools shared] layout];
}
@end

@implementation ABTools

+ (ABTools *)shared {
    static ABTools *s;
    @synchronized(self) { if (!s) s = [[self alloc] init]; }
    return s;
}

- (id)init {
    if ((self = [super init])) {
        gState = [[Folder(NSLibraryDirectory) stringByAppendingPathComponent:@"Application Support/AureaBundle"] retain];
        gHome = [[Folder(NSLibraryDirectory) stringByAppendingPathComponent:@"TrueMotion"] retain];
        MakeDir(gState);
        seen = [[NSMutableDictionary alloc] init];
        requests = [[NSMutableDictionary alloc] init];
        fresh = [[NSMutableArray alloc] init];
        [[NSFileManager defaultManager] removeItemAtPath:[self temp] error:NULL];
        [self performSelector:@selector(second) withObject:nil afterDelay:2];
    }
    return self;
}

- (NSString *)temp { return [NSTemporaryDirectory() stringByAppendingPathComponent:@"ab-downloads"]; }

+ (void)notSaved:(void (^)(NSString *))done { done(@"AUREA"); }

+ (void)openDownloader { [[self shared] performSelectorOnMainThread:@selector(fromCard) withObject:nil waitUntilDone:NO]; }

- (void)fromCard {  // the Video Downloader card of the tools page
    [self openLoader];
    [self performSelector:@selector(closeCard) withObject:nil afterDelay:0.4];
}
- (void)closeCard { [[TM_CLASS("AmAppIosHost") shared] back]; }

// ---- the button over AUREA ----

- (void)second {
    [self performSelector:@selector(second) withObject:nil afterDelay:1];
    if (window && ![window isHidden]) {
        [self watch];
        if (page == loader) [self state];
        return;
    }
    UIWindow *w = AureaWindow();
    if (!w) return;
    if (!button) {
        button = [[UIButton buttonWithType:0] retain];
        [button setFrame:CGRectMake(0, 0, 48, 48)];
        [button setTitle:TR(@"도구", @"Tools") forState:0];
        [[button titleLabel] setFont:[UIFont systemFontOfSize:13]];
        [button setBackgroundColor:Gray(0.16, 0.92)];
        [[button layer] setCornerRadius:24];
        [button setAlpha:0.7];
        [button setAccessibilityLabel:TR(@"도구와 영상 다운로더", @"Tools and video downloader")];
        [button addTarget:self action:@selector(open) forControlEvents:1 << 6];
        [button addGestureRecognizer:[[[UIPanGestureRecognizer alloc] initWithTarget:self action:@selector(drag:)] autorelease]];
    }
    if ([button superview] != w) [w addSubview:button];
    else [w bringSubviewToFront:button];
    if (!moved) [self place:w];
}

- (void)place:(UIWindow *)w {  // saved as parts of the free area, so it survives rotation
    NSArray *p = [[NSUserDefaults standardUserDefaults] objectForKey:@"ABToolsButton"];
    BOOL ok = [p isKindOfClass:[NSArray class]] && [p count] == 2;
    double fx = ok ? [[p objectAtIndex:0] doubleValue] : 1, fy = ok ? [[p objectAtIndex:1] doubleValue] : 0.42;
    CGRect b = [w bounds];
    UIEdgeInsets s = [w safeAreaInsets];
    CGFloat x0 = s.left + 30, x1 = b.size.width - s.right - 30, y0 = s.top + 30, y1 = b.size.height - s.bottom - 30;
    [button setCenter:(CGPoint){x0 + fx * (x1 - x0), y0 + fy * (y1 - y0)}];
}

- (void)drag:(UIPanGestureRecognizer *)g {
    UIWindow *w = [button window];
    if (!w) return;
    CGPoint p = [g locationInView:w];
    CGRect b = [w bounds];
    UIEdgeInsets s = [w safeAreaInsets];
    CGFloat x0 = s.left + 30, x1 = b.size.width - s.right - 30, y0 = s.top + 30, y1 = b.size.height - s.bottom - 30;
    double fx = (p.x - x0) / (x1 - x0), fy = (p.y - y0) / (y1 - y0);
    fx = fx < 0 ? 0 : fx > 1 ? 1 : fx;
    fy = fy < 0 ? 0 : fy > 1 ? 1 : fy;
    moved = [g state] == 1 || [g state] == 2;
    [button setCenter:(CGPoint){x0 + fx * (x1 - x0), y0 + fy * (y1 - y0)}];
    if (!moved) [[NSUserDefaults standardUserDefaults] setObject:[NSArray arrayWithObjects:[NSNumber numberWithDouble:fx], [NSNumber numberWithDouble:fy], nil] forKey:@"ABToolsButton"];
}

// ---- window ----

- (UIButton *)barButton:(NSString *)t action:(SEL)a {
    UIButton *b = [UIButton buttonWithType:0];
    [b setTitle:t forState:0];
    [[b titleLabel] setFont:[UIFont systemFontOfSize:15]];
    [[b layer] setCornerRadius:9];
    [b addTarget:self action:a forControlEvents:1 << 6];
    [bar addSubview:b];
    return [b retain];
}

- (BOOL)makeWindow {
    if (window) return YES;
    UIWindow *w = AureaWindow();
    if (!w) return NO;
    window = [[UIWindow alloc] initWithWindowScene:[w performSelector:@selector(windowScene)]];
    [window setWindowLevel:1600];  // above the install card: True Motion+ shows its pickers from the topmost window
    [window setBackgroundColor:Gray(0.07, 1)];
    root = [[ABRoot alloc] init];
    [[root view] setBackgroundColor:Gray(0.07, 1)];
    bar = [[UIView alloc] initWithFrame:CGRectMake(0, 0, 320, 44)];
    [[root view] addSubview:bar];
    back = [self barButton:TR(@"‹ 편집기", @"‹ Editor") action:@selector(close)];
    tools = [self barButton:TR(@"도구", @"Tools") action:@selector(openTools)];
    download = [self barButton:TR(@"다운로더", @"Downloader") action:@selector(openLoader)];
    [window setRootViewController:root];
    return YES;
}

- (void)layout {
    CGRect b = [[root view] bounds];
    UIEdgeInsets s = [[root view] safeAreaInsets];
    CGFloat w = b.size.width - s.left - s.right, top = s.top + 44;
    [bar setFrame:CGRectMake(s.left, s.top, w, 44)];
    [back setFrame:CGRectMake(6, 4, 84, 36)];
    [tools setFrame:CGRectMake(w - 186, 4, 80, 36)];
    [download setFrame:CGRectMake(w - 100, 4, 94, 36)];
    [[page view] setFrame:CGRectMake(0, top, b.size.width, b.size.height - top)];
}

- (void)show:(UIViewController *)p {
    if (page != p) {
        [[page view] setHidden:YES];
        page = p;
        if (![[p view] superview]) {
            [root addChildViewController:p];
            [[root view] addSubview:[p view]];
            [p didMoveToParentViewController:root];
        }
        [[p view] setHidden:NO];
    }
    [tools setBackgroundColor:p == motion ? Gray(0.25, 1) : [UIColor clearColor]];
    [download setBackgroundColor:p != motion ? Gray(0.25, 1) : [UIColor clearColor]];
    [self layout];
    [window setHidden:NO];
    [window makeKeyWindow];
}

- (void)open {
    if (page && page != login) [self show:page];
    else [self openTools];
}

- (void)close {
    [[root view] endEditing:YES];
    [window setHidden:YES];
    [AureaWindow() makeKeyWindow];
}

- (void)alert:(NSString *)t {
    UIAlertController *a = [UIAlertController alertControllerWithTitle:nil message:t preferredStyle:1];
    [a addAction:[UIAlertAction actionWithTitle:TR(@"확인", @"OK") style:0 handler:nil]];
    [self present:a];
}

- (void)present:(UIViewController *)v {
    UIViewController *top = window && ![window isHidden] ? root : [AureaWindow() rootViewController];
    while ([top presentedViewController]) top = [top presentedViewController];
    [top presentViewController:v animated:YES completion:nil];
}

- (void)openTools {
    if (![self makeWindow]) return;
    if (!motion) {
        if ([[[UIDevice currentDevice] systemVersion] intValue] < 17) {
            [self openLoader];
            return [self alert:TR(@"압축, 자르기 같은 도구는 iOS 17 이상에서 열립니다. 영상 다운로더는 그대로 쓸 수 있습니다.", @"Compress, trim and the other tools need iOS 17 or later. The video downloader works.")];
        }
        PrepareHome();
        void *lib = dlopen([InBundle(@"Frameworks/AMHost.dylib") UTF8String], 2);
        Class host = TM_CLASS("AmAppIosHost"), app = TM_CLASS("AmAppIosAppKt"), native = TM_CLASS("_TtC12AbsentMotion10NativeHost");
        if (!lib || !host || !app || !native) {
            const char *why = dlerror();
            [self openLoader];
            return [self alert:[NSString stringWithFormat:TR(@"도구를 열지 못했습니다.\n%s", @"The tools could not be opened.\n%s"), why ? why : "?"]];
        }
        Method m = class_getInstanceMethod(native, @selector(saveToPhotosPath:done:));
        if (m && method_getNumberOfArguments(m) == 4) method_setImplementation(m, (IMP)SaveToPhotosHook);
        [self watch];  // what is there already is not new
        [[host shared] setNative:[[[native alloc] init] autorelease]];
        [[host shared] useSystemBarOnPage:^(id p) {}];
        motion = [[app MainViewController] retain];
        [[host shared] showPagePage:3];
        [self performSelector:@selector(focus) withObject:nil afterDelay:0.5];
    }
    [self show:motion];
}

- (void)focus {
    NSArray *s = [[motion view] subviews];
    for (NSUInteger i = 0; i < [s count]; i++)
        if ([[s objectAtIndex:i] canBecomeFirstResponder]) return (void)[[s objectAtIndex:i] becomeFirstResponder];
}

- (void)toast:(NSString *)t {
    UIWindow *w = window && ![window isHidden] ? window : AureaWindow();
    CGRect b = [w bounds];
    CGFloat wide = MIN(b.size.width - 40, 420), high = 64;
    UILabel *l = [[[UILabel alloc] initWithFrame:CGRectMake((b.size.width - wide) / 2, b.size.height - high - 90, wide, high)] autorelease];
    [l setText:t];
    [l setTextColor:[UIColor whiteColor]];
    [l setFont:[UIFont systemFontOfSize:14]];
    [l setNumberOfLines:3];
    [l setTextAlignment:1];
    [l setBackgroundColor:Gray(0.14, 0.95)];
    [[l layer] setCornerRadius:14];
    [l setClipsToBounds:YES];
    [w addSubview:l];
    [l performSelector:@selector(removeFromSuperview) withObject:nil afterDelay:4];
}

// ---- what the tools made ----

- (void)watch {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *dir = [Folder(NSDocumentDirectory) stringByAppendingPathComponent:@"TrueMotion/Exports"];
    NSArray *all = [fm contentsOfDirectoryAtPath:dir error:NULL];
    for (NSUInteger i = 0; i < [all count]; i++) {
        NSString *n = [all objectAtIndex:i], *p = [dir stringByAppendingPathComponent:n];
        if ([n hasPrefix:@"."] || Kind(p) < 0) continue;
        NSNumber *was = [seen objectForKey:n], *size = [[fm attributesOfItemAtPath:p error:NULL] objectForKey:@"NSFileSize"];
        if (!size) continue;
        if (!motion) [seen setObject:[NSNumber numberWithInt:-1] forKey:n];
        else if ([was intValue] == -1) continue;
        else if (was && [size longLongValue] && [was isEqual:size]) {  // no longer growing
            [seen setObject:[NSNumber numberWithInt:-1] forKey:n];
            [fresh addObject:p];
        } else [seen setObject:size forKey:n];
    }
    if ([fresh count] && !asking && ![root presentedViewController]) [self ask];
}

- (void)ask {
    asking = YES;
    NSArray *files = [[fresh copy] autorelease];
    while ([fresh count]) [fresh removeObjectAtIndex:0];
    NSString *what = [files count] == 1 ? [[files objectAtIndex:0] lastPathComponent] : [NSString stringWithFormat:TR(@"파일 %lu개", @"%lu files"), (unsigned long)[files count]];
    UIAlertController *a = [UIAlertController alertControllerWithTitle:TR(@"완성했습니다", @"Done")
        message:[NSString stringWithFormat:TR(@"%@\n파일 앱의 AUREA/TrueMotion/Exports에 있습니다.", @"%@\nIt is in AUREA/TrueMotion/Exports in the Files app."), what] preferredStyle:1];
    [a addAction:[UIAlertAction actionWithTitle:TR(@"타임라인에 넣기", @"Add to the timeline") style:0 handler:^(UIAlertAction *x) {
        asking = NO;
        BOOL now = YES;
        for (NSUInteger i = 0; i < [files count]; i++) now = [[ABTimeline shared] add:[files objectAtIndex:i] remove:NO];
        if (!now) [self toast:TR(@"프로젝트를 열면 타임라인에 넣습니다.", @"It goes into the timeline when you open a project.")];
    }]];
    [a addAction:[UIAlertAction actionWithTitle:TR(@"사진첩에 저장", @"Save to Photos") style:0 handler:^(UIAlertAction *x) {
        asking = NO;
        for (NSUInteger i = 0; i < [files count]; i++) [self photos:[files objectAtIndex:i] remove:NO];
    }]];
    [a addAction:[UIAlertAction actionWithTitle:TR(@"닫기", @"Close") style:1 handler:^(UIAlertAction *x) { asking = NO; }]];
    [self present:a];
}

- (void)photos:(NSString *)path remove:(BOOL)r {
    int kind = Kind(path);
    if (kind == 1) return [self keep:path move:r];
    NSURL *u = [NSURL fileURLWithPath:path];
    dlopen("/System/Library/Frameworks/Photos.framework/Photos", 1);
    [[objc_getClass("PHPhotoLibrary") sharedPhotoLibrary] performChanges:^{
        [[objc_getClass("PHAssetCreationRequest") creationRequestForAsset] addResourceWithType:kind == 0 ? 2 : 1 fileURL:u options:nil];
    } completionHandler:^(BOOL ok, NSError *e) {
        NSString *t = ok ? TR(@"사진첩에 저장했습니다.", @"Saved to Photos.")
                         : [NSString stringWithFormat:TR(@"사진첩에 저장하지 못했습니다. 파일 앱의 AUREA/Downloads에 두었습니다.\n%@", @"Photos did not take it. It is in AUREA/Downloads in the Files app.\n%@"), [e localizedDescription]];
        if (ok && r) [[NSFileManager defaultManager] removeItemAtPath:path error:NULL];
        if (!ok && r) [self keep:path move:YES];
        [self performSelectorOnMainThread:@selector(toast:) withObject:t waitUntilDone:NO];
    }];
}

- (void)keep:(NSString *)path move:(BOOL)m {  // AUREA/Downloads in the Files app
    if (!m) return;
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *dir = [Folder(NSDocumentDirectory) stringByAppendingPathComponent:@"Downloads"], *n = [path lastPathComponent], *to = [dir stringByAppendingPathComponent:n];
    MakeDir(dir);
    for (int k = 2; [fm fileExistsAtPath:to]; k++)
        to = [dir stringByAppendingPathComponent:[NSString stringWithFormat:@"%@ %d.%@", [n stringByDeletingPathExtension], k, [n pathExtension]]];
    [fm moveItemAtPath:path toPath:to error:NULL];
}

// ---- downloader page ----

- (UIViewController *)holding:(UIView *)v {
    UIViewController *c = [[UIViewController alloc] init];
    [c setView:v];
    return c;
}

- (void)openLoader {
    if (![self makeWindow]) return;
    if (!loader) {
        dlopen("/System/Library/Frameworks/WebKit.framework/WebKit", 1);
        id conf = [[[objc_getClass("WKWebViewConfiguration") alloc] init] autorelease];
        [[conf userContentController] addScriptMessageHandler:self name:@"ab"];
        web = [[objc_getClass("WKWebView") alloc] initWithFrame:CGRectMake(0, 0, 320, 480) configuration:conf];
        [web setBackgroundColor:Gray(0.07, 1)];
        loader = [self holding:web];
        NSURL *u = [NSURL fileURLWithPath:InBundle(@"PythonApp/downloader.html")];
        [web loadFileURL:u allowingReadAccessToURL:u];
    }
    [self show:loader];
}

- (void)send:(NSDictionary *)m {
    NSData *d = [NSJSONSerialization dataWithJSONObject:m options:0 error:NULL];
    NSString *s = [[[NSString alloc] initWithBytes:[d bytes] length:[d length] encoding:NSUTF8StringEncoding] autorelease];
    [web evaluateJavaScript:[NSString stringWithFormat:@"ab(%@)", s] completionHandler:nil];
}

- (void)event:(NSString *)e key:(NSString *)k value:(id)v {
    NSMutableDictionary *m = [NSMutableDictionary dictionary];
    [m setObject:e forKey:@"event"];
    if (k && v) [m setObject:v forKey:k];
    [self send:m];
}

- (void)state {
    NSMutableDictionary *m = [NSMutableDictionary dictionary];
    [m setObject:@"state" forKey:@"event"];
    [m setObject:[NSNumber numberWithBool:ProjectOpen()] forKey:@"project"];
    if (version) [m setObject:version forKey:@"version"];
    [self send:m];
}

- (void)refuse:(NSDictionary *)m why:(NSString *)w {
    NSMutableDictionary *r = [NSMutableDictionary dictionary];
    [r setObject:[NSNumber numberWithBool:NO] forKey:@"ok"];
    [r setObject:w forKey:@"error"];
    if ([m objectForKey:@"tag"]) [r setObject:[m objectForKey:@"tag"] forKey:@"tag"];
    [self send:r];
}

- (void)startPython {
    if (python) return;
    python = YES;
    static ABPySetup s;
    NSString *engine = [gState stringByAppendingPathComponent:@"yt-dlp.zip"];
#define KEEP(x) [[(x) retain] UTF8String]
    s.python = KEEP(InBundle(@"Frameworks/Python.framework/Python"));
    s.stdlib = KEEP(InBundle(@"PythonLib"));
    s.modules = KEEP(InBundle(@"Frameworks"));
    s.app = KEEP(InBundle(@"PythonApp"));
    s.engine = KEEP(engine);
    s.certificates = KEEP(InBundle(@"PythonApp/cacert.pem"));
    s.home = KEEP(gState);
#undef KEEP
    s.jscore = "/System/Library/Frameworks/JavaScriptCore.framework/JavaScriptCore";
    s.result = PyResult;
    s.progress = PyProgress;
    s.log = PyLog;
    s.failed = PyFailed;
    ABPyStart(&s);
}

- (void)pythonFailed:(NSString *)why {
    failed = YES;
    NSString *trace = ReadText([gState stringByAppendingPathComponent:@"error.txt"]);
    NSArray *lines = [trace componentsSeparatedByString:@"\n"];
    failure = [[NSString stringWithFormat:@"%@ %@", why, [lines count] > 1 ? [lines objectAtIndex:[lines count] - 2] : @""] retain];
    NSArray *waiting = [requests allKeys];
    for (NSUInteger i = 0; i < [waiting count]; i++) [self refuse:[requests objectForKey:[waiting objectAtIndex:i]] why:failure];
}

- (void)request:(NSMutableDictionary *)m {
    if (failed) return [self refuse:m why:failure];
    [self startPython];
    NSString *cache = [[Folder(NSLibraryDirectory) stringByAppendingPathComponent:@"Caches"] stringByAppendingPathComponent:@"ab-ytdlp"];
    MakeDir(cache);
    [m setObject:cache forKey:@"cache"];
    [m setObject:[self temp] forKey:@"out"];
    [m setObject:[gState stringByAppendingPathComponent:@"cookies.txt"] forKey:@"cookies"];
    [m setObject:[gState stringByAppendingPathComponent:@"yt-dlp.zip"] forKey:@"engine"];
    if ([m objectForKey:@"tag"]) [requests setObject:m forKey:[[m objectForKey:@"tag"] description]];
    NSData *d = [NSJSONSerialization dataWithJSONObject:m options:0 error:NULL];
    NSString *s = [[[NSString alloc] initWithBytes:[d bytes] length:[d length] encoding:NSUTF8StringEncoding] autorelease];
    [[UIApplication sharedApplication] setIdleTimerDisabled:YES];
    if (!ABPyAsk([s UTF8String])) [self refuse:m why:@"Python"];
}

- (void)userContentController:(id)c didReceiveScriptMessage:(id)message {
    NSData *d = [[message body] isKindOfClass:[NSString class]] ? [(NSString *)[message body] dataUsingEncoding:NSUTF8StringEncoding] : nil;
    NSDictionary *got = d ? [NSJSONSerialization JSONObjectWithData:d options:0 error:NULL] : nil;
    if (![got isKindOfClass:[NSDictionary class]]) return;
    NSMutableDictionary *m = [NSMutableDictionary dictionaryWithDictionary:got];
    NSString *op = [m objectForKey:@"op"];
    if ([op isEqualToString:@"ready"]) {
        [self state];
        NSMutableDictionary *v = [NSMutableDictionary dictionary];
        [v setObject:@"version" forKey:@"op"];
        [self request:v];  // starts the engine early
    } else if ([op isEqualToString:@"paste"]) [self event:@"url" key:@"url" value:[[UIPasteboard generalPasteboard] string]];
    else if ([op isEqualToString:@"cancel"]) ABPyStop();
    else if ([op isEqualToString:@"login"]) [self login:[m objectForKey:@"url"]];
    else if ([op isEqualToString:@"logout"]) [self logout];
    else [self request:m];
}

- (void)progressed:(NSArray *)p {
    NSMutableDictionary *m = [NSMutableDictionary dictionary];
    [m setObject:@"progress" forKey:@"event"];
    [m setObject:[p objectAtIndex:0] forKey:@"part"];
    [m setObject:[p objectAtIndex:1] forKey:@"phase"];
    [self send:m];
}

- (void)answered:(NSString *)json {
    [[UIApplication sharedApplication] setIdleTimerDisabled:NO];
    NSDictionary *a = [NSJSONSerialization JSONObjectWithData:[json dataUsingEncoding:NSUTF8StringEncoding] options:0 error:NULL];
    if (![a isKindOfClass:[NSDictionary class]]) return;
    NSMutableDictionary *m = [NSMutableDictionary dictionaryWithDictionary:a];
    NSString *op = [m objectForKey:@"op"];
    NSDictionary *data = [m objectForKey:@"data"];
    BOOL ok = [[m objectForKey:@"ok"] boolValue];
    if ([op isEqualToString:@"version"]) {
        if (ok) version = [[data objectForKey:@"version"] retain];
        return [self state];
    }
    if (ok && [op isEqualToString:@"download"]) {
        NSString *dest = [[requests objectForKey:[[m objectForKey:@"tag"] description]] objectForKey:@"dest"], *path = [data objectForKey:@"path"];
        if ([dest isEqualToString:@"timeline"]) {
            if (![[ABTimeline shared] add:path remove:YES]) dest = @"wait";
        } else if ([dest isEqualToString:@"photos"] && Kind(path) != 1) [self photos:path remove:YES];
        else {
            [self keep:path move:YES];
            dest = @"files";
        }
        [m setObject:dest forKey:@"went"];
    }
    [self send:m];
}

// ---- signing in to a site: its cookies go to yt-dlp, and nowhere else ----

- (void)login:(NSString *)u {
    NSURL *url = [u isKindOfClass:[NSString class]] ? [NSURL URLWithString:u] : nil;
    if (!url) return;
    if (!login) {
        id conf = [[[objc_getClass("WKWebViewConfiguration") alloc] init] autorelease];
        loginWeb = [[objc_getClass("WKWebView") alloc] initWithFrame:CGRectMake(0, 0, 320, 480) configuration:conf];
        login = [self holding:loginWeb];
        [login setModalPresentationStyle:0];
        UIButton *b = [UIButton buttonWithType:0];
        [b setTitle:TR(@"로그인 완료", @"Signed in") forState:0];
        [[b titleLabel] setFont:[UIFont systemFontOfSize:16]];
        [b setBackgroundColor:[UIColor colorWithRed:0.23 green:0.49 blue:1 alpha:1]];
        [[b layer] setCornerRadius:12];
        [b setFrame:CGRectMake(90, 410, 140, 46)];
        [b setAutoresizingMask:1 | 4 | 8];  // stays at the bottom centre
        [b addTarget:self action:@selector(loginDone) forControlEvents:1 << 6];
        [loginWeb addSubview:b];
    }
    [loginWeb loadRequest:[NSURLRequest requestWithURL:url]];
    [self present:login];
}

- (void)loginDone {
    [[[objc_getClass("WKWebsiteDataStore") defaultDataStore] httpCookieStore] getAllCookies:^(NSArray *all) {
        NSString *t = @"# Netscape HTTP Cookie File\n";
        for (NSUInteger i = 0; i < [all count]; i++) {
            NSHTTPCookie *c = [all objectAtIndex:i];
            NSString *domain = [c domain];
            t = [t stringByAppendingString:[NSString stringWithFormat:@"%@%@\t%@\t%@\t%@\t%.0f\t%@\t%@\n", [c isHTTPOnly] ? @"#HttpOnly_" : @"", domain,
                    [domain hasPrefix:@"."] ? @"TRUE" : @"FALSE", [c path], [c isSecure] ? @"TRUE" : @"FALSE",
                    [c expiresDate] ? [[c expiresDate] timeIntervalSince1970] : 0.0, [c name], [c value]]];
        }
        [t writeToFile:[gState stringByAppendingPathComponent:@"cookies.txt"] atomically:YES encoding:NSUTF8StringEncoding error:NULL];
        [login dismissViewControllerAnimated:YES completion:nil];
        [self event:@"note" key:@"text" value:@"done_login"];
    }];
}

- (void)logout {
    [[NSFileManager defaultManager] removeItemAtPath:[gState stringByAppendingPathComponent:@"cookies.txt"] error:NULL];
    Class store = objc_getClass("WKWebsiteDataStore");
    [[store defaultDataStore] removeDataOfTypes:[store allWebsiteDataTypes] modifiedSince:[NSDate dateWithTimeIntervalSince1970:0] completionHandler:^{
        [self event:@"note" key:@"text" value:@"done_logout"];
    }];
}

@end

// Called by AureaBundle.m each time AUREA's engine has started.
void ABToolsEngine(id engine, id model) {
    if (gEngine != engine) {
        [engine retain];
        [gEngine release];
        gEngine = engine;
    }
    const char *n = model ? object_getClassName(model) : "";
    gModel = n && !strcmp(n, "_TtC5Aurea10AureaModel") ? model : nil;  // AUREA keeps it for as long as it runs
    [ABTools performSelectorOnMainThread:@selector(shared) withObject:nil waitUntilDone:NO];
}
