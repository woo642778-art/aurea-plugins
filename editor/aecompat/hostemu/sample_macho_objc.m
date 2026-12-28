/* sample_macho_objc.m -- original minimal Objective-C class used to
 * verify the hostemu ObjC runtime stub: class registration from
 * __objc_classlist, selref interning, objc_alloc_init, instance and
 * class method dispatch through objc_msgSend.  NSObject is declared
 * locally (no Foundation headers in this environment); the runtime
 * provides the NSObject root class. */
@interface NSObject {
    Class isa;
}
+ (id)alloc;
- (id)init;
@end

@interface SampleGreeter : NSObject {
    int _base;
}
- (int)addToBase:(int)x;
+ (int)classValue;
@end

@implementation SampleGreeter
- (id)init {
    _base = 40;
    return self;
}
- (int)addToBase:(int)x {
    return _base + x;
}
+ (int)classValue {
    return 7;
}
@end

int SampleObjCProbe(void) {
    SampleGreeter *g = [[SampleGreeter alloc] init];
    return [g addToBase:2] + [SampleGreeter classValue];
}
