// What Tools.m needs beyond platform.h.
extern Class object_getClass(id);
extern const char *object_getClassName(id);
extern void *dlsym(void *, const char *);
extern char *dlerror(void);
extern unsigned _dyld_image_count(void);
extern const unsigned *_dyld_get_image_header(unsigned);
extern int strcmp(const char *, const char *);
extern int symlink(const char *, const char *);
typedef struct { CGFloat top, left, bottom, right; } UIEdgeInsets;

@interface NSURL : NSObject
+ (NSURL *)fileURLWithPath:(NSString *)p;
+ (NSURL *)URLWithString:(NSString *)s;
@end
@interface NSURLRequest : NSObject
+ (NSURLRequest *)requestWithURL:(NSURL *)u;
@end
@interface NSObject (Tools)
- (id)copy;
- (id)performSelector:(SEL)s;
+ (void)performSelectorOnMainThread:(SEL)s withObject:(id)o waitUntilDone:(BOOL)w;
+ (void)performSelector:(SEL)s withObject:(id)o afterDelay:(NSTimeInterval)d;
@end
@interface NSString (Tools)
- (NSString *)stringByReplacingOccurrencesOfString:(NSString *)a withString:(NSString *)b;
@end
@interface NSNumber (Tools)
+ (NSNumber *)numberWithDouble:(double)d;
- (BOOL)boolValue;
- (double)doubleValue;
- (long long)longLongValue;
- (BOOL)isEqual:(id)o;
@end
@interface NSUUID : NSObject
+ (NSUUID *)UUID;
- (NSString *)UUIDString;
@end
@interface NSDate (Tools)
+ (NSDate *)dateWithTimeIntervalSince1970:(NSTimeInterval)t;
- (NSTimeInterval)timeIntervalSince1970;
@end
@interface NSUserDefaults (Tools)
- (void)setObject:(id)o forKey:(NSString *)k;
@end
@interface UIColor (Tools)
+ (UIColor *)clearColor;
@end
@interface UIView (Tools)
- (id)initWithFrame:(CGRect)r;
- (CGRect)bounds;
- (CGRect)frame;
- (CGPoint)center;
- (void)setCenter:(CGPoint)p;
- (void)setAlpha:(CGFloat)a;
- (BOOL)isHidden;
- (UIView *)superview;
- (NSArray *)subviews;
- (UIWindow *)window;
- (void)removeFromSuperview;
- (void)bringSubviewToFront:(UIView *)v;
- (void)setAutoresizingMask:(NSUInteger)m;
- (void)addGestureRecognizer:(id)g;
- (UIEdgeInsets)safeAreaInsets;
- (BOOL)canBecomeFirstResponder;
- (BOOL)becomeFirstResponder;
- (BOOL)endEditing:(BOOL)force;
- (void)setAccessibilityLabel:(NSString *)s;
- (void)setTag:(NSInteger)t;
@end
@interface UIButton (Tools)
- (UILabel *)titleLabel;
- (void)setTitleColor:(UIColor *)c forState:(NSUInteger)s;
@end
@interface UIPanGestureRecognizer : NSObject
- (id)initWithTarget:(id)t action:(SEL)a;
- (NSInteger)state;
- (CGPoint)locationInView:(UIView *)v;
@end
@interface UIViewController (Tools)
- (void)viewDidLayoutSubviews;
- (void)addChildViewController:(UIViewController *)v;
- (void)didMoveToParentViewController:(UIViewController *)v;
- (void)presentViewController:(UIViewController *)v animated:(BOOL)a completion:(id)c;
- (void)dismissViewControllerAnimated:(BOOL)a completion:(id)c;
- (UIViewController *)presentedViewController;
- (void)setView:(UIView *)v;
- (void)setModalPresentationStyle:(NSInteger)s;
@end
@interface UIWindow (Tools)
- (CGFloat)windowLevel;
- (UIViewController *)rootViewController;
- (void)makeKeyAndVisible;
- (void)makeKeyWindow;
@end
@interface UIWindowScene (Tools)
- (NSArray *)windows;
@end
@interface UIDevice : NSObject
+ (UIDevice *)currentDevice;
- (NSString *)systemVersion;
@end
@interface UIPasteboard : NSObject
+ (UIPasteboard *)generalPasteboard;
- (NSString *)string;
@end
@interface UIAlertAction : NSObject
+ (UIAlertAction *)actionWithTitle:(NSString *)t style:(NSInteger)s handler:(void (^)(UIAlertAction *))h;
@end
@interface UIAlertController : UIViewController
+ (UIAlertController *)alertControllerWithTitle:(NSString *)t message:(NSString *)m preferredStyle:(NSInteger)s;
- (void)addAction:(UIAlertAction *)a;
@end

// WebKit and Photos: the classes are looked up at run time
@interface WKWebView : UIView
- (id)initWithFrame:(CGRect)r configuration:(id)c;
- (id)loadFileURL:(NSURL *)u allowingReadAccessToURL:(NSURL *)r;
- (id)loadRequest:(NSURLRequest *)r;
- (void)evaluateJavaScript:(NSString *)s completionHandler:(id)h;
@end
@interface NSObject (WebKit)
- (id)userContentController;
- (void)addScriptMessageHandler:(id)h name:(NSString *)n;
- (id)body;
+ (id)defaultDataStore;
- (id)httpCookieStore;
- (void)getAllCookies:(void (^)(NSArray *))h;
+ (NSSet *)allWebsiteDataTypes;
- (void)removeDataOfTypes:(NSSet *)t modifiedSince:(NSDate *)d completionHandler:(void (^)(void))h;
@end
@interface NSHTTPCookie : NSObject
- (NSString *)domain;
- (NSString *)path;
- (NSString *)name;
- (NSString *)value;
- (BOOL)isSecure;
- (BOOL)isHTTPOnly;
- (NSDate *)expiresDate;
@end
@interface NSObject (Photos)
+ (id)sharedPhotoLibrary;
- (void)performChanges:(void (^)(void))c completionHandler:(void (^)(BOOL, NSError *))h;
+ (id)creationRequestForAsset;
- (void)addResourceWithType:(NSInteger)t fileURL:(NSURL *)u options:(id)o;
@end
@interface NSError : NSObject
- (NSString *)localizedDescription;
@end

// AUREA's engine and the True Motion+ classes
@interface NSObject (AureaTimeline)
- (NSArray *)layers;
- (long long)importGIF:(NSString *)p name:(NSString *)n;
- (void)selectLayers:(NSArray *)ids;
- (NSString *)lastImportError;
- (BOOL)surfaceAttached;
@end
@interface NSObject (TrueMotion)
+ (id)shared;
- (void)setNative:(id)n;
- (void)useSystemBarOnPage:(void (^)(id))b;
- (void)showPagePage:(int)p;
- (BOOL)back;
+ (UIViewController *)MainViewController;
@end
