// Only the declarations AureaBundle.m needs, so it builds without Apple's SDK.
#ifdef AB_HOST_TEST
#import <Foundation/Foundation.h>
#include <objc/runtime.h>
typedef NSRect CGRect;
#define CGRectMake NSMakeRect
NSArray *ABTestPaths(NSUInteger d, NSUInteger m, BOOL e);
#define NSSearchPathForDirectoriesInDomains ABTestPaths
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
- (BOOL)pluginsSafeMode;
@end
