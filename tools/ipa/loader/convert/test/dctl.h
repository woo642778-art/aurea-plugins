// Just enough of DCTL as C++ to run a .dctl on the CPU as the reference for the converted shader.
typedef unsigned int uint; typedef unsigned char uchar; typedef unsigned short ushort; typedef float half;
#define __DEVICE__ static
#define __CONSTANT__ static const
#define __CONSTANTREF__ const
#define __PRIVATE__
#define __GLOBAL__
#define V2(T, N) struct N { T x, y; }
#define V3(T, N) struct N { T x, y, z; }
#define V4(T, N) struct N { T x, y, z, w; }
V2(float, float2); V3(float, float3); V4(float, float4); V2(int, int2); V3(int, int3); V4(int, int4); V2(uint, uint2); V3(uint, uint3); V4(uint, uint4);
#define OP(o) static inline float2 operator o(float2 a, float2 b){return {a.x o b.x,a.y o b.y};} static inline float2 operator o(float2 a, float b){return {a.x o b,a.y o b};} static inline float2 operator o(float a, float2 b){return {a o b.x,a o b.y};}\
 static inline float3 operator o(float3 a, float3 b){return {a.x o b.x,a.y o b.y,a.z o b.z};} static inline float3 operator o(float3 a, float b){return {a.x o b,a.y o b,a.z o b};} static inline float3 operator o(float a, float3 b){return {a o b.x,a o b.y,a o b.z};}\
 static inline float4 operator o(float4 a, float4 b){return {a.x o b.x,a.y o b.y,a.z o b.z,a.w o b.w};} static inline float4 operator o(float4 a, float b){return {a.x o b,a.y o b,a.z o b,a.w o b};} static inline float4 operator o(float a, float4 b){return {a o b.x,a o b.y,a o b.z,a o b.w};}\
 template<class A, class B> static inline A& operator o##=(A& a, B b){ a = a o b; return a; }
OP(+) OP(-) OP(*) OP(/)
#define OI(o) static inline int2 operator o(int2 a, int2 b){return {a.x o b.x,a.y o b.y};} static inline int3 operator o(int3 a, int3 b){return {a.x o b.x,a.y o b.y,a.z o b.z};} static inline int2 operator o(int2 a, int b){return {a.x o b,a.y o b};}
OI(+) OI(-) OI(*) OI(/)
static inline float2 operator-(float2 a){return {-a.x,-a.y};} static inline float3 operator-(float3 a){return {-a.x,-a.y,-a.z};} static inline float4 operator-(float4 a){return {-a.x,-a.y,-a.z,-a.w};}
#define T1(n, e) template<class T> static inline float n(T a_){ float x = a_; return e; }
#define T2(n, e) template<class T, class U> static inline float n(T a_, U b_){ float x = a_, y = b_; return e; }
#define T3(n, e) template<class T, class U, class V> static inline float n(T a_, U b_, V c_){ float x = a_, y = b_, z = c_; return e; }
#define B(f) __builtin_##f
#define ALL1(a, b, c, e) T1(a, e) T1(b, e) T1(c, e)
#define S1(q) T1(_##q##f, B(q##f)(x)) T1(_##q, B(q##f)(x)) T1(q##f, B(q##f)(x)) T1(q, B(q##f)(x))
S1(fabs) S1(sqrt) S1(ceil) S1(floor) S1(trunc) S1(cos) S1(sin) S1(tan) S1(acos) S1(asin) S1(acosh) S1(asinh) S1(atanh) S1(cosh) S1(sinh) S1(tanh) S1(cbrt) S1(log2) S1(log10) S1(exp2) S1(round) S1(exp) S1(log)
template<class T> static inline float atan(T a){return B(atanf)(a);} template<class T, class U> static inline float atan(T a, U b){return B(atan2f)(a,b);} T1(_atanf, B(atanf)(x)) T1(atanf, B(atanf)(x)) T1(_atan, B(atanf)(x))
T1(_exp10f, B(powf)(10.f, x)) T1(_saturatef, x < 0 ? 0 : x > 1 ? 1 : x) T1(_cospif, B(cosf)(x * 3.14159265f)) T1(_sinpif, B(sinf)(x * 3.14159265f)) T1(_rsqrtf, 1 / B(sqrtf)(x)) T1(_frecip, 1 / x) T1(_fract, x - B(floorf)(x)) T1(fract, x - B(floorf)(x))
#define S2(q, e) T2(_##q##f, e) T2(_##q, e) T2(q##f, e) T2(q, e)
S2(pow, B(powf)(x, y)) S2(fmod, B(fmodf)(x, y)) S2(hypot, B(sqrtf)(x * x + y * y)) S2(atan2, B(atan2f)(x, y)) S2(fmax, x > y ? x : y) S2(fmin, x < y ? x : y) S2(copysign, B(copysignf)(x, y)) S2(fdim, x > y ? x - y : 0)
T2(_fdivide, x / y) T2(_step, y < x ? 0 : 1) T2(step, y < x ? 0 : 1) T3(_fmaf, x * y + z) T3(_clampf, x < y ? y : x > z ? z : x)
static inline float smooth_(float a, float b, float x){ x = (x - a) / (b - a); x = x < 0 ? 0 : x > 1 ? 1 : x; return x * x * (3 - 2 * x); } T3(_smoothstep, smooth_(x, y, z)) T3(smoothstep, smooth_(x, y, z))
template<class T> static inline T min(T a, T b){return a<b?a:b;} template<class T> static inline T max(T a, T b){return a>b?a:b;} template<class T, class U> static inline auto min(T a, U b){return a<b?a:b;} template<class T, class U> static inline auto max(T a, U b){return a>b?a:b;}
template<class T, class U, class V> static inline T clamp(T x, U a, V b){return x<a?a:x>b?b:x;} template<class T, class U, class V> static inline T _clamp(T x, U a, V b){return x<a?a:x>b?b:x;} template<class T> static inline T abs(T x){return x<0?-x:x;} template<class T> static inline float sign(T x){return x>0?1:x<0?-1:0;} T1(_sign, x>0?1:x<0?-1:0)
template<class T> static inline float vdot(T a, T b, float2*){return a.x*b.x+a.y*b.y;} template<class T> static inline float vdot(T a, T b, float3*){return a.x*b.x+a.y*b.y+a.z*b.z;} template<class T> static inline float vdot(T a, T b, float4*){return a.x*b.x+a.y*b.y+a.z*b.z+a.w*b.w;}
template<class T> static inline float dot(T a, T b){return vdot(a,b,(T*)0);} template<class T> static inline float length(T a){return B(sqrtf)(dot(a,a));} template<class T> static inline float distance(T a, T b){return length(a-b);} template<class T> static inline T normalize(T a){return a/length(a);}
template<class T> static inline float3 cross(T a, T b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};} template<class T> static inline T reflect(T i, T n){return i-2.f*dot(n,i)*n;}
template<class A, class C> static inline A _mix(A a, A b, C t){return a+(b-a)*t;} template<class A, class C> static inline A mix(A a, A b, C t){return a+(b-a)*t;} template<class A, class C> static inline A lerp(A a, A b, C t){return a+(b-a)*t;} T3(_mixf, x+(y-x)*z)
template<class T> static inline float _radians(T a){return a*0.01745329252f;} template<class T> static inline float radians(T a){return a*0.01745329252f;}
#define isnan(x) B(isnan)((float)(x))
#define isinf(x) B(isinf)((float)(x))
#define _isnan(x) B(isnan)((float)(x))
#define _isinf(x) B(isinf)((float)(x))
#define MAKE(T, V) template<class A, class B> static inline V##2 make_##V##2(A a, B b){return {(T)a,(T)b};} template<class A> static inline V##2 make_##V##2(A a){return {(T)a,(T)a};}\
 template<class A, class B, class C> static inline V##3 make_##V##3(A a, B b, C c){return {(T)a,(T)b,(T)c};} template<class C> static inline V##3 make_##V##3(V##2 a, C c){return {a.x,a.y,(T)c};} template<class C> static inline V##3 make_##V##3(C c, V##2 a){return {(T)c,a.x,a.y};} static inline V##3 make_##V##3(V##4 a){return {a.x,a.y,a.z};} template<class A> static inline V##3 make_##V##3(A a){return {(T)a,(T)a,(T)a};}\
 template<class A, class B, class C, class D> static inline V##4 make_##V##4(A a, B b, C c, D d){return {(T)a,(T)b,(T)c,(T)d};} template<class D> static inline V##4 make_##V##4(V##3 a, D d){return {a.x,a.y,a.z,(T)d};} template<class D> static inline V##4 make_##V##4(D d, V##3 a){return {(T)d,a.x,a.y,a.z};} static inline V##4 make_##V##4(V##2 a, V##2 b){return {a.x,a.y,b.x,b.y};} template<class B, class C> static inline V##4 make_##V##4(V##2 a, B b, C c){return {a.x,a.y,(T)b,(T)c};}
MAKE(float, float) MAKE(int, int) MAKE(uint, uint)
template<class T> static inline float2 to_float2(T a){return {(float)a.x,(float)a.y};} static inline float2 to_float2(float a, float b){return {a,b};} static inline float2 to_float2_s(float a){return {a,a};} static inline float3 to_float3_s(float a){return {a,a,a};} static inline float4 to_float4_s(float a){return {a,a,a,a};} static inline float3 to_float3(float a, float b, float c){return {a,b,c};} static inline float4 to_float4(float3 a, float b){return {a.x,a.y,a.z,b};} static inline float4 to_float4(float a, float b, float c, float d){return {a,b,c,d};} template<class T> static inline float2 to_float2_v(T a){return {(float)a.x,(float)a.y};} template<class T> static inline float3 to_float3_v(T a){return {(float)a.x,(float)a.y,(float)a.z};}
#define NULL 0
extern "C" int read(int, void*, unsigned long); extern "C" long write(int, const void*, unsigned long); extern "C" void _exit(int);
static float IMG_[2][REF_H][REF_W][4];
typedef int __TEXTURE__;
static inline float texel_(int t, int x, int y){ x = x < 0 ? 0 : x >= REF_W ? REF_W-1 : x; y = y < 0 ? 0 : y >= REF_H ? REF_H-1 : y; return IMG_[t/4][y][x][t%4]; }
static inline float _tex2D(__TEXTURE__ t, float x, float y){ if (!(x > -1e6f && x < 1e6f && y > -1e6f && y < 1e6f)) return 0; float a = B(floorf)(x), b = B(floorf)(y), u = x-a, v = y-b; int i = a, j = b; return (texel_(t,i,j)*(1-u)+texel_(t,i+1,j)*u)*(1-v)+(texel_(t,i,j+1)*(1-u)+texel_(t,i+1,j+1)*u)*v; }
#define __RESOLVE_VER_MAJOR__ 19
#define __RESOLVE_VER_MINOR__ 1
#define DEVICE_IS_METAL 1
#define DEFINE_DCTL_ALPHA_MODE_STRAIGHT
#define DEFINE_UI_TOOLTIP(...)
