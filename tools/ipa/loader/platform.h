// Only the declarations AureaBundle.m needs, so it builds without Apple's SDK.
#ifdef AB_HOST_TEST
#import <Foundation/Foundation.h>
#include <objc/runtime.h>
#include <zlib.h>
#include <pthread.h>
typedef NSRect CGRect;
#define CGRectMake NSMakeRect
NSArray *ABTestPaths(NSUInteger d, NSUInteger m, BOOL e);
NSString *ABTestConvert(NSString *json);
#define NSSearchPathForDirectoriesInDomains ABTestPaths
#define NSTemporaryDirectory() [NSString stringWithFormat:@"%s/tmp", getenv("HOME")]
#else
#include <stddef.h>
#include "ios/objc_min.h"
#endif

#ifndef MIN
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#endif

@interface UIColor : NSObject
+ (UIColor *)colorWithRed:(CGFloat)r green:(CGFloat)g blue:(CGFloat)b alpha:(CGFloat)a;
+ (UIColor *)whiteColor;
@end
@interface UIFont : NSObject
+ (UIFont *)systemFontOfSize:(CGFloat)s;
@end
@interface CALayer : NSObject
- (void)setCornerRadius:(CGFloat)r;
@end
@interface UIView : NSObject
- (void)setFrame:(CGRect)r;
- (void)setHidden:(BOOL)h;
- (void)setClipsToBounds:(BOOL)c;
- (void)setBackgroundColor:(UIColor *)c;
- (void)addSubview:(UIView *)v;
- (CALayer *)layer;
@end
@interface UILabel : UIView
- (void)setText:(NSString *)t;
- (void)setTextColor:(UIColor *)c;
- (void)setFont:(UIFont *)f;
- (void)setNumberOfLines:(NSInteger)n;
- (void)setTextAlignment:(NSInteger)a;
@end
@interface UIButton : UIView
+ (UIButton *)buttonWithType:(NSInteger)t;
- (void)setTitle:(NSString *)t forState:(NSUInteger)s;
- (NSString *)currentTitle;
- (void)addTarget:(id)t action:(SEL)a forControlEvents:(NSUInteger)e;
@end
@interface UIViewController : NSObject
- (UIView *)view;
@end
@interface UIScreen : NSObject
- (CGRect)bounds;
@end
@interface UIWindowScene : NSObject
- (NSInteger)activationState;
@end
@interface UIWindow : UIView
- (id)initWithWindowScene:(UIWindowScene *)s;
- (void)setRootViewController:(UIViewController *)v;
- (void)setWindowLevel:(CGFloat)l;
- (UIScreen *)screen;
@end
@interface UIApplication : NSObject
+ (UIApplication *)sharedApplication;
- (NSSet *)connectedScenes;
- (void)setIdleTimerDisabled:(BOOL)d;
@end

@interface NSObject (AureaEngine)
- (NSString *)installPlugin:(NSString *)path;
- (NSString *)inspectPlugin:(NSString *)path;
- (BOOL)pluginsSafeMode;
@end
@interface NSObject (ABURL)
- (id)fileURLWithPath:(NSString *)p;
- (BOOL)setResourceValue:(id)v forKey:(NSString *)k error:(NSError **)e;
@end
// JavaScriptCore, reached at run time
@interface NSObject (JSCore)
- (id)evaluateScript:(NSString *)s;
- (id)objectForKeyedSubscript:(id)k;
- (id)invokeMethod:(NSString *)m withArguments:(NSArray *)a;
- (BOOL)isString;
- (NSString *)toString;
@end
