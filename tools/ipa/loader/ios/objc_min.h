// Minimal Objective-C runtime and Foundation declarations for arm64 iOS.
typedef struct objc_class *Class;
typedef struct objc_object { Class isa; } *id;
typedef struct objc_selector *SEL;
typedef id (*IMP)(id, SEL, ...);
typedef struct objc_method *Method;
typedef _Bool BOOL;
#define YES ((BOOL)1)
#define NO ((BOOL)0)
#define nil ((id)0)
typedef long NSInteger;
typedef unsigned long NSUInteger;
typedef double CGFloat, NSTimeInterval;
typedef struct { CGFloat x, y; } CGPoint;
typedef struct { CGFloat width, height; } CGSize;
typedef struct { CGPoint origin; CGSize size; } CGRect;
static inline CGRect CGRectMake(CGFloat x, CGFloat y, CGFloat w, CGFloat h) {
    CGRect r = {{x, y}, {w, h}};
    return r;
}
extern Class objc_getClass(const char *);
extern SEL sel_registerName(const char *);
extern Method class_getInstanceMethod(Class, SEL);
extern IMP method_setImplementation(Method, IMP);
extern unsigned method_getNumberOfArguments(Method);

enum { NSLibraryDirectory = 5, NSDocumentDirectory = 9, NSUserDomainMask = 1, NSUTF8StringEncoding = 4 };
@class NSString, NSArray, NSDictionary, NSError, NSData, NSSet, NSNotification, NSNumber;

__attribute__((objc_root_class)) @interface NSObject { Class isa; }
+ (id)alloc;
+ (Class)class;
- (id)init;
- (id)retain;
- (void)release;
- (id)autorelease;
- (NSString *)description;
- (BOOL)isKindOfClass:(Class)c;
- (BOOL)respondsToSelector:(SEL)s;
- (void)performSelector:(SEL)s withObject:(id)o afterDelay:(NSTimeInterval)d;
- (void)performSelectorOnMainThread:(SEL)s withObject:(id)o waitUntilDone:(BOOL)w;
@end
@interface NSString : NSObject
+ (id)stringWithFormat:(NSString *)f, ...;
+ (id)stringWithContentsOfFile:(NSString *)p encoding:(NSUInteger)e error:(NSError **)r;
- (NSUInteger)length;
- (BOOL)hasPrefix:(NSString *)s;
- (NSString *)stringByAppendingPathComponent:(NSString *)s;
- (BOOL)writeToFile:(NSString *)p atomically:(BOOL)a encoding:(NSUInteger)e error:(NSError **)r;
@end
@interface NSArray : NSObject
+ (id)array;
+ (id)arrayWithObjects:(id)o, ...;
- (NSUInteger)count;
- (id)objectAtIndex:(NSUInteger)i;
@end
@interface NSMutableArray : NSArray
- (void)addObject:(id)o;
@end
@interface NSSet : NSObject
+ (id)setWithArray:(NSArray *)a;
- (NSUInteger)count;
- (BOOL)containsObject:(id)o;
- (NSArray *)allObjects;
@end
@interface NSDictionary : NSObject
- (id)objectForKey:(id)k;
- (id)initWithContentsOfFile:(NSString *)p;
- (BOOL)writeToFile:(NSString *)p atomically:(BOOL)a;
@end
@interface NSMutableDictionary : NSDictionary
+ (id)dictionary;
+ (id)dictionaryWithDictionary:(NSDictionary *)d;
- (void)setObject:(id)o forKey:(id)k;
@end
@interface NSNumber : NSObject
+ (NSNumber *)numberWithInt:(int)i;
- (int)intValue;
@end
@interface NSData : NSObject
+ (id)dataWithContentsOfFile:(NSString *)p;
@end
@interface NSJSONSerialization : NSObject
+ (id)JSONObjectWithData:(NSData *)d options:(NSUInteger)o error:(NSError **)e;
@end
@interface NSUserDefaults : NSObject
+ (NSUserDefaults *)standardUserDefaults;
- (id)objectForKey:(NSString *)k;
@end
@interface NSBundle : NSObject
+ (NSBundle *)mainBundle;
- (NSString *)bundlePath;
@end
@interface NSFileManager : NSObject
+ (NSFileManager *)defaultManager;
- (BOOL)createDirectoryAtPath:(NSString *)p withIntermediateDirectories:(BOOL)i attributes:(NSDictionary *)a error:(NSError **)e;
- (BOOL)removeItemAtPath:(NSString *)p error:(NSError **)e;
- (BOOL)copyItemAtPath:(NSString *)p toPath:(NSString *)q error:(NSError **)e;
- (NSArray *)contentsOfDirectoryAtPath:(NSString *)p error:(NSError **)e;
@end
@interface NSNotificationCenter : NSObject
+ (NSNotificationCenter *)defaultCenter;
- (void)addObserver:(id)o selector:(SEL)s name:(NSString *)n object:(id)x;
@end
@interface NSThread : NSObject
+ (void)detachNewThreadSelector:(SEL)s toTarget:(id)t withObject:(id)o;
+ (BOOL)setThreadPriority:(double)p;
+ (void)sleepForTimeInterval:(NSTimeInterval)t;
@end
@interface NSDate : NSObject
+ (NSTimeInterval)timeIntervalSinceReferenceDate;
@end
extern NSString *NSTemporaryDirectory(void);
extern NSArray *NSSearchPathForDirectoriesInDomains(NSUInteger d, NSUInteger m, BOOL expand);
