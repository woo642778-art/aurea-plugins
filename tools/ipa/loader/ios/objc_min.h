// Minimal Objective-C runtime and Foundation declarations for arm64 iOS.
#define AB_OBJC_MIN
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
extern IMP method_getImplementation(Method);
extern unsigned method_getNumberOfArguments(Method);

enum { NSLibraryDirectory = 5, NSDocumentDirectory = 9, NSUserDomainMask = 1, NSUTF8StringEncoding = 4, NSISOLatin1StringEncoding = 5 };
@class NSString, NSArray, NSDictionary, NSError, NSData, NSSet, NSNotification, NSNumber;

__attribute__((objc_root_class)) @interface NSObject { Class isa; }
+ (id)alloc;
+ (Class)class;
- (id)init;
- (id)retain;
- (void)release;
- (id)autorelease;
- (void)dealloc;
- (NSString *)description;
- (BOOL)isKindOfClass:(Class)c;
- (BOOL)isEqual:(id)o;
- (BOOL)respondsToSelector:(SEL)s;
+ (void)cancelPreviousPerformRequestsWithTarget:(id)t selector:(SEL)s object:(id)o;
- (void)performSelector:(SEL)s withObject:(id)o afterDelay:(NSTimeInterval)d;
- (void)performSelectorOnMainThread:(SEL)s withObject:(id)o waitUntilDone:(BOOL)w;
@end
@interface NSString : NSObject
+ (id)stringWithUTF8String:(const char *)s;
+ (id)stringWithFormat:(NSString *)f, ...;
+ (id)stringWithContentsOfFile:(NSString *)p encoding:(NSUInteger)e error:(NSError **)r;
- (NSUInteger)length;
- (BOOL)hasPrefix:(NSString *)s;
- (BOOL)hasSuffix:(NSString *)s;
- (BOOL)isEqualToString:(NSString *)s;
- (id)initWithBytes:(const void *)b length:(NSUInteger)n encoding:(NSUInteger)e;
- (NSString *)lastPathComponent;
- (NSString *)pathExtension;
- (NSString *)lowercaseString;
- (NSString *)stringByDeletingLastPathComponent;
- (NSString *)stringByDeletingPathExtension;
- (NSString *)stringByAppendingString:(NSString *)s;
- (NSString *)substringFromIndex:(NSUInteger)i;
- (NSString *)substringToIndex:(NSUInteger)i;
- (NSArray *)componentsSeparatedByString:(NSString *)s;
- (NSData *)dataUsingEncoding:(NSUInteger)e;
- (const char *)UTF8String;
- (NSInteger)compare:(NSString *)s;
- (int)intValue;
- (NSString *)stringByAppendingPathComponent:(NSString *)s;
- (BOOL)writeToFile:(NSString *)p atomically:(BOOL)a encoding:(NSUInteger)e error:(NSError **)r;
@end
@interface NSArray : NSObject
+ (id)array;
+ (id)arrayWithObjects:(id)o, ...;
- (NSUInteger)count;
- (id)objectAtIndex:(NSUInteger)i;
- (BOOL)containsObject:(id)o;
- (NSArray *)sortedArrayUsingSelector:(SEL)s;
@end
@interface NSMutableArray : NSArray
- (void)addObject:(id)o;
- (void)addObjectsFromArray:(NSArray *)a;
- (void)removeObjectAtIndex:(NSUInteger)i;
@end
@interface NSSet : NSObject
+ (id)setWithArray:(NSArray *)a;
- (NSUInteger)count;
- (BOOL)containsObject:(id)o;
- (NSArray *)allObjects;
@end
@interface NSDictionary : NSObject
- (id)objectForKey:(id)k;
- (NSUInteger)count;
- (NSArray *)allKeys;
- (id)initWithContentsOfFile:(NSString *)p;
- (BOOL)writeToFile:(NSString *)p atomically:(BOOL)a;
@end
@interface NSMutableDictionary : NSDictionary
+ (id)dictionary;
+ (id)dictionaryWithDictionary:(NSDictionary *)d;
- (void)setObject:(id)o forKey:(id)k;
- (void)removeObjectForKey:(id)k;
@end
@interface NSNumber : NSObject
+ (NSNumber *)numberWithInt:(int)i;
+ (NSNumber *)numberWithBool:(BOOL)b;
- (int)intValue;
- (unsigned long long)unsignedLongLongValue;
@end
@interface NSData : NSObject
+ (id)dataWithContentsOfFile:(NSString *)p;
+ (id)dataWithContentsOfFile:(NSString *)p options:(NSUInteger)o error:(NSError **)e;
- (id)initWithBase64EncodedString:(NSString *)s options:(NSUInteger)o;
- (id)initWithBytes:(const void *)b length:(NSUInteger)n;
- (const void *)bytes;
- (NSUInteger)length;
- (BOOL)writeToFile:(NSString *)p atomically:(BOOL)a;
@end
@interface NSMutableData : NSData
+ (id)data;
+ (id)dataWithLength:(NSUInteger)n;
- (void *)mutableBytes;
- (void)appendBytes:(const void *)b length:(NSUInteger)n;
- (void)appendData:(NSData *)d;
@end
@interface NSJSONSerialization : NSObject
+ (id)JSONObjectWithData:(NSData *)d options:(NSUInteger)o error:(NSError **)e;
+ (NSData *)dataWithJSONObject:(id)o options:(NSUInteger)p error:(NSError **)e;
@end
@interface NSUserDefaults : NSObject
+ (NSUserDefaults *)standardUserDefaults;
- (id)objectForKey:(NSString *)k;
@end
@interface NSProcessInfo : NSObject
+ (NSProcessInfo *)processInfo;
- (unsigned long long)physicalMemory;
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
- (NSArray *)subpathsAtPath:(NSString *)p;
- (BOOL)moveItemAtPath:(NSString *)p toPath:(NSString *)q error:(NSError **)e;
- (BOOL)fileExistsAtPath:(NSString *)p;
- (BOOL)fileExistsAtPath:(NSString *)p isDirectory:(BOOL *)d;
- (NSDictionary *)attributesOfItemAtPath:(NSString *)p error:(NSError **)e;
@end
@interface NSNotificationCenter : NSObject
+ (NSNotificationCenter *)defaultCenter;
- (void)addObserver:(id)o selector:(SEL)s name:(NSString *)n object:(id)x;
@end
@interface NSThread : NSObject
+ (void)detachNewThreadSelector:(SEL)s toTarget:(id)t withObject:(id)o;
+ (BOOL)setThreadPriority:(double)p;
+ (BOOL)isMainThread;
+ (void)sleepForTimeInterval:(NSTimeInterval)t;
@end
@interface NSDate : NSObject
+ (NSTimeInterval)timeIntervalSinceReferenceDate;
@end
extern NSString *NSTemporaryDirectory(void);
extern NSArray *NSSearchPathForDirectoriesInDomains(NSUInteger d, NSUInteger m, BOOL expand);

// zlib, dlfcn and pthread: the parts Import.m uses
typedef unsigned char uint8_t;
typedef unsigned int uint32_t;
typedef unsigned long long uint64_t;
typedef struct {
    const uint8_t *next_in; unsigned avail_in; unsigned long total_in;
    uint8_t *next_out; unsigned avail_out; unsigned long total_out;
    const char *msg; void *state; void *zalloc, *zfree, *opaque; int data_type; unsigned long adler, reserved;
} z_stream;
extern int inflateInit2_(z_stream *, int, const char *, int);
extern int inflate(z_stream *, int);
extern int inflateEnd(z_stream *);
extern unsigned long crc32(unsigned long, const uint8_t *, unsigned);
#define ZLIB_VERSION "1.2.11"
extern void *dlopen(const char *, int);
typedef struct { long sig; char opaque[56]; } pthread_attr_t;
typedef struct _opaque_pthread_t *pthread_t;
extern int pthread_attr_init(pthread_attr_t *);
extern int pthread_attr_destroy(pthread_attr_t *);
extern int pthread_attr_setstacksize(pthread_attr_t *, unsigned long);
extern int pthread_create(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
extern int pthread_join(pthread_t, void **);
extern int memcmp(const void *, const void *, unsigned long);
extern void *memcpy(void *, const void *, unsigned long);
