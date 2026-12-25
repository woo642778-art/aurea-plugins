// Runs AureaBundle.m under GNUstep with a mock engine and mock UIKit.
#import "../platform.h"
#include <unistd.h>

// GNUstep ignores $HOME, so keep every path inside the test's own folder.
NSArray *ABTestPaths(NSUInteger d, NSUInteger m, BOOL e) {
    NSString *n = d == NSDocumentDirectory ? @"Documents" : @"Library";
    return [NSArray arrayWithObject:[[NSString stringWithUTF8String:getenv("HOME")] stringByAppendingPathComponent:n]];
}
// The app runs convert.js in JavaScriptCore; here node does it.
NSString *ABTestConvert(NSString *json) {
    static int n; int k;
    @synchronized([NSNull null]) { k = ++n; }
    NSString *i = [NSString stringWithFormat:@"%s/in%d.json", getenv("HOME"), k], *o = [i stringByAppendingString:@".out"];
    [json writeToFile:i atomically:NO encoding:NSUTF8StringEncoding error:NULL];
    if (system([[NSString stringWithFormat:@"node '%s' '%@' '%@'", getenv("NODE_CONVERT"), i, o] UTF8String])) return nil;
    return [NSString stringWithContentsOfFile:o encoding:NSUTF8StringEncoding error:NULL];
}
// GNUstep places a tool's bundle elsewhere; an iOS app's is its own folder.
@implementation NSBundle (Host)
- (NSString *)bundlePath { return [NSString stringWithUTF8String:getenv("APP")]; }
@end

@implementation NSProcessInfo (Host)
- (unsigned long long)physicalMemory { return strtoull(getenv("MEMORY") ?: "8000000000", NULL, 10); }
@end

@implementation UIColor
+ (UIColor *)colorWithRed:(CGFloat)r green:(CGFloat)g blue:(CGFloat)b alpha:(CGFloat)a { return [[self new] autorelease]; }
+ (UIColor *)whiteColor { return [[self new] autorelease]; }
@end
@implementation UIFont
+ (UIFont *)systemFontOfSize:(CGFloat)s { return [[self new] autorelease]; }
@end
@implementation CALayer
- (void)setCornerRadius:(CGFloat)r {}
@end
static id gYes, gNo, gYesTarget; static SEL gYesAction, gNoAction; static BOOL gHidden = YES;
@implementation UIView
- (void)setFrame:(CGRect)r { if (r.size.width <= 0 || r.size.height <= 0) { printf("BAD FRAME\n"); exit(9); } }
- (void)setHidden:(BOOL)h {}
- (void)setClipsToBounds:(BOOL)c {}
- (void)setBackgroundColor:(UIColor *)c {}
- (void)addSubview:(UIView *)v {}
- (CALayer *)layer { return [[CALayer new] autorelease]; }
@end
@implementation UILabel
- (void)setText:(NSString *)t {
    if (![t hasPrefix:@"Installing"] ) printf("LABEL %s\n", [[t stringByReplacingOccurrencesOfString:@"\n" withString:@" / "] UTF8String]);
}
- (void)setTextColor:(UIColor *)c {}
- (void)setFont:(UIFont *)f {}
- (void)setNumberOfLines:(NSInteger)n {}
- (void)setTextAlignment:(NSInteger)a {}
@end
static NSString *gTitles[2];
@implementation UIButton
+ (UIButton *)buttonWithType:(NSInteger)k { id b = [[self new] autorelease]; if (!gYes) gYes = b; else gNo = b; return b; }
- (void)setTitle:(NSString *)x forState:(NSUInteger)s { [gTitles[self == gYes] release]; gTitles[self == gYes] = [x copy]; }
- (NSString *)currentTitle { return gTitles[self == gYes]; }
- (void)addTarget:(id)x action:(SEL)a forControlEvents:(NSUInteger)e { gYesTarget = x; if (self == gYes) gYesAction = a; else gNoAction = a; }
@end
@implementation UIViewController
- (UIView *)view { static UIView *v; if (!v) v = [UIView new]; return v; }
@end
@implementation UIScreen
- (CGRect)bounds { return NSMakeRect(0, 0, 390, 844); }
@end
@implementation UIWindowScene
- (NSInteger)activationState { return 0; }
@end
@implementation UIWindow
- (id)initWithWindowScene:(UIWindowScene *)s { return [self init]; }
- (void)setRootViewController:(UIViewController *)v {}
- (void)setWindowLevel:(CGFloat)l {}
- (UIScreen *)screen { return [[UIScreen new] autorelease]; }
- (void)setHidden:(BOOL)h { gHidden = h; printf(h ? "HIDE\n" : "SHOW\n"); }
@end
@implementation UIApplication
+ (UIApplication *)sharedApplication { static id a; if (!a) a = [self new]; return a; }
- (NSSet *)connectedScenes { static int calls; return calls++ ? [NSSet setWithObject:[[UIWindowScene new] autorelease]] : [NSSet set]; }
- (void)setIdleTimerDisabled:(BOOL)d { printf("IDLE %d\n", d); }
@end

static NSString *Docs(void) { return [[NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES) objectAtIndex:0] stringByAppendingPathComponent:@"Plugins"]; }

@interface AureaEngine : NSObject @end
@implementation AureaEngine
- (BOOL)startWithDevice:(id)d refreshRate:(double)r debug:(BOOL)b error:(NSError **)e {
    if (r != 120.0 || !b) { printf("BAD ARGS\n"); exit(9); }
    if (getenv("DIE")) _exit(42);
    return YES;
}
- (BOOL)pluginsSafeMode { return getenv("SAFE") != NULL; }
// The id of a real package (one plugin.json at the top or in its only folder), or of a test file that holds just the id.
- (NSString *)idOf:(NSString *)path {
    NSString *t = [NSString stringWithFormat:@"%s/id.txt", getenv("HOME")];
    if (!system([[NSString stringWithFormat:@"python3 -I '%s' '%@' > '%@'", getenv("PACKAGE_ID"), path, t] UTF8String]))
        return [NSString stringWithContentsOfFile:t encoding:NSUTF8StringEncoding error:NULL];
    return nil;
}
- (NSString *)inspectPlugin:(NSString *)path {
    NSString *i = [self idOf:path];
    return i ? [NSString stringWithFormat:@"{\"ok\":true,\"id\":\"%@\"}", i] : @"{\"ok\":false,\"error\":\"AUREA: not a package\"}";
}
- (NSString *)installPlugin:(NSString *)path {
    static int calls, background; calls++;
    NSString *pid = getenv("PACKAGES") ? [self idOf:path] : [[NSString stringWithContentsOfFile:path encoding:NSUTF8StringEncoding error:NULL] stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
    if (!pid) return @"error:not a package";
    if (getenv("KEEP")) [[NSFileManager defaultManager] copyItemAtPath:path toPath:[NSString stringWithFormat:@"%s/%@.aureaplugin", getenv("KEEP"), pid] error:NULL];
    if (background) return @"error:background GPU";
    if (getenv("CRASH") && [pid isEqual:[NSString stringWithUTF8String:getenv("CRASH")]]) { printf("CRASH %s\n", [pid UTF8String]); fflush(stdout); _exit(42); }
    if ([pid hasSuffix:@"bad"]) return @"error:shader";
    if ([pid hasSuffix:@"throw"]) [NSException raise:@"X" format:@"y"];
    if (getenv("BACKGROUND") && calls == 5) {
        background = 1;
        [[NSNotificationCenter defaultCenter] postNotificationName:@"UIApplicationDidEnterBackgroundNotification" object:nil];
        [NSThread detachNewThreadSelector:@selector(comeBack:) toTarget:self withObject:[NSValue valueWithPointer:&background]];
        return @"error:background GPU";
    }
    [[NSFileManager defaultManager] createDirectoryAtPath:[Docs() stringByAppendingPathComponent:pid] withIntermediateDirectories:YES attributes:nil error:NULL];
    return [@"ok:" stringByAppendingString:pid];
}
- (void)comeBack:(NSValue *)v {
    sleep(1); *(int *)[v pointerValue] = 0; printf("FOREGROUND\n");
    [[NSNotificationCenter defaultCenter] postNotificationName:@"UIApplicationDidBecomeActiveNotification" object:nil];
}
@end

int main(void) {
    setbuf(stdout, NULL);
    @autoreleasepool {
        NSError *e = nil;
        if (![[AureaEngine new] startWithDevice:nil refreshRate:120.0 debug:YES error:&e]) return 1;
        [[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:getenv("PICK") ? 0.6 : 1.5]];
        if (getenv("PICK")) {
            NSString *f = [NSString stringWithUTF8String:getenv("PICK")];
            id eng = [AureaEngine new];
            printf("INSPECT %s\n", [[eng inspectPlugin:f] UTF8String]);
            printf("INSTALL %s\n", [[eng installPlugin:f] UTF8String]);
            [[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:1.3]];
        }
        if (!gYes) { printf("NO PROMPT\n"); return 0; }
        if (getenv("LATER")) { [gYesTarget performSelector:gNoAction]; return 0; }
        [gYesTarget performSelector:gYesAction];
        [[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:atof(getenv("WAIT") ?: "1.5")]];
        if (gHidden) return 0;
        [gYesTarget performSelector:gYesAction];
        printf("PLUGINS %lu\n", (unsigned long)[[[NSFileManager defaultManager] contentsOfDirectoryAtPath:Docs() error:NULL] count]);
    }
    return 0;
}
