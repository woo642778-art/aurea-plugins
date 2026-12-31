/* ae_minimal.h -- original clean-room stand-in for the AE effect API
 * types used by sample_plugin.c, so it builds without Adobe headers.
 * Field order/types follow the publicly documented PF_InData /
 * PF_OutData / PF_ParamDef / PF_LayerDef layouts (Adobe SDK guide).
 * This is NOT the Adobe SDK; byte-exactness against a specific SDK
 * version is not claimed.  pf_abi.py computes the same offsets. */
#ifndef AE_MINIMAL_H
#define AE_MINIMAL_H

#include <stdint.h>
#include <string.h>

typedef int32_t  PF_Err;
typedef int32_t  PF_Cmd;
typedef int32_t  PF_ParamType;
typedef uint32_t PF_OutFlags;
typedef uint32_t PF_OutFlags2;
typedef uint8_t  PF_Boolean;
typedef double   PF_FpLong;
typedef float    PF_FpShort;
typedef int32_t  PF_Fixed;          /* 16.16 fixed point */
typedef void    *PF_Handle;
typedef void    *PF_ProgPtr;

enum {
    PF_Err_NONE = 0,
    PF_Cmd_ABOUT = 0, PF_Cmd_GLOBAL_SETUP, PF_Cmd_UNUSED_0,
    PF_Cmd_GLOBAL_SETDOWN, PF_Cmd_PARAMS_SETUP, PF_Cmd_SEQUENCE_SETUP,
    PF_Cmd_SEQUENCE_RESETUP, PF_Cmd_SEQUENCE_FLATTEN,
    PF_Cmd_SEQUENCE_SETDOWN, PF_Cmd_DO_DIALOG, PF_Cmd_FRAME_SETUP,
    PF_Cmd_RENDER, PF_Cmd_FRAME_SETDOWN, PF_Cmd_USER_CHANGED_PARAM,
    PF_Cmd_UPDATE_PARAMS_UI, PF_Cmd_EVENT,
    PF_Cmd_GET_EXTERNAL_DEPENDENCIES, PF_Cmd_COMPLETELY_GENERAL,
    PF_Cmd_QUERY_DYNAMIC_FLAGS, PF_Cmd_AUDIO_RENDER, PF_Cmd_AUDIO_SETUP,
    PF_Cmd_AUDIO_SETDOWN, PF_Cmd_ARBITRARY_CALLBACK,
    PF_Cmd_SMART_PRE_RENDER, PF_Cmd_SMART_RENDER,
    PF_Cmd_GET_FLATTENED_SEQUENCE_DATA,
    /* 26..30 are other selectors; GPU values verified 2026-12-29
     * against the public after-effects-sys bindings. */
    PF_Cmd_SMART_RENDER_GPU = 31,
    PF_Cmd_GPU_DEVICE_SETUP = 32,
    PF_Cmd_GPU_DEVICE_SETDOWN = 33
};

/* PF_GPU_Framework: framework offered in what_gpu fields. */
enum {
    PF_GPU_Framework_NONE = 0, PF_GPU_Framework_OPENCL = 1,
    PF_GPU_Framework_METAL = 2, PF_GPU_Framework_CUDA = 3,
    PF_GPU_Framework_DIRECTX = 4
};

enum {
    PF_Param_LAYER = 0, PF_Param_SLIDER, PF_Param_FIXED, PF_Param_ANGLE,
    PF_Param_CHECKBOX, PF_Param_COLOR, PF_Param_POINT, PF_Param_POPUP,
    PF_Param_CUSTOM, PF_Param_NO_DATA, PF_Param_FLOAT_SLIDER,
    PF_Param_ARBITRARY_DATA, PF_Param_PATH, PF_Param_GROUP_START,
    PF_Param_GROUP_END, PF_Param_BUTTON, PF_Param_RESERVED,
    PF_Param_POINT_3D
};

#define PF_OutFlag_PIX_INDEPENDENT   (1u << 12)
#define PF_OutFlag_DEEP_COLOR_AWARE  (1u << 13)
/* Modelled bit (not verified vs an SDK header; pf_abi.py note). */
#define PF_OutFlag_SEND_UPDATE_PARAMS_UI (1u << 7)
#define PF_OutFlag_CUSTOM_UI         (1u << 17)  /* modelled */
/* PF_InData.appl_id: After Effects vs Premiere Pro. */
#define PF_ApplId_AfterEffects       0x46585443  /* 'FXTC' */
#define PF_ApplId_Premiere           0x50724D72  /* 'PrMr' */
/* Supervised params receive PF_Cmd_USER_CHANGED_PARAM. */
#define PF_ParamFlag_SUPERVISE       (1 << 0)
/* Set in uu.change_flags for params the guest changed itself
 * (modelled bit). */
#define PF_ChangeFlag_CHANGED_VALUE  (1 << 0)
/* ui_flags bits (modelled). */
#define PF_PUI_CONTROL               (1 << 4)
#define PF_PUI_TOPIC                 (1 << 5)
#define PF_PUI_DISABLED              (1 << 6)
/* AE 16bpc channel range is 0..32768. */
#define PF_MAX_CHAN16                32768
/* PF_OutFlag2 bits (verified vs public after-effects-sys bindings;
 * FLOAT_COLOR_AWARE is 1<<12, not 1<<5 as earlier revisions had). */
#define PF_OutFlag2_SUPPORTS_QUERY_DYNAMIC_FLAGS (1u << 0)
#define PF_OutFlag2_SUPPORTS_SMART_RENDER        (1u << 10)
#define PF_OutFlag2_FLOAT_COLOR_AWARE            (1u << 12)
#define PF_OutFlag2_SUPPORTS_GPU_RENDER_F32      (1u << 25)
#define PF_OutFlag2_SUPPORTS_THREADED_RENDERING  (1u << 27)
#define PF_OutFlag2_SUPPORTS_DIRECTX_RENDERING   (1u << 29)
/* PF_RenderOutputFlags (PF_PreRenderOutput.flags). */
#define PF_RenderOutputFlag_RETURNS_EXTRA_PIXELS (1 << 0)
#define PF_RenderOutputFlag_GPU_RENDER_POSSIBLE  (1 << 1)
#define PF_VERSION(maj, min, bug, stage, build) \
    (((maj) << 19) | ((min) << 15) | ((bug) << 11) | ((stage) << 9) | (build))

typedef struct { PF_FpShort alpha, red, green, blue; } PF_PixelFloat;
typedef struct { uint8_t alpha, red, green, blue; } PF_Pixel;
typedef struct { uint16_t alpha, red, green, blue; } PF_Pixel16;
/* Premiere memory order is B,G,R,A (alpha last): a channel
 * rotation from ARGB, not an R/B swap. */
typedef struct { uint8_t blue, green, red, alpha; } PrPixel8;
typedef struct { uint16_t blue, green, red, alpha; } PrPixel16;
typedef struct { PF_FpShort blue, green, red, alpha; } PrPixelFloat;
typedef struct { int16_t top, left, bottom, right; } PF_Rect;
typedef struct { int32_t left, top, right, bottom; } PF_LRect;
typedef struct { int32_t num, den; } PF_RationalScale;
typedef struct { int32_t h, v; } PF_Point;
typedef struct { int16_t major, minor; } PF_SpecVersion;

typedef struct PF_LayerDef {
    void *reserved0;
    void *reserved1;
    int32_t world_flags;
    void *data;                    /* PF_PixelFloat* for float worlds */
    int32_t rowbytes;
    int32_t width;
    int32_t height;
    PF_LRect extent_hint;
    void *platform_ref;
    int32_t reserved_long1;
    void *reserved_long4;
    PF_RationalScale pix_aspect_ratio;
    void *reserved_long2;
    int32_t origin_x;
    int32_t origin_y;
    int32_t reserved_long3;
    int32_t dephault;
} PF_LayerDef;
typedef PF_LayerDef PF_EffectWorld;

typedef struct PF_ParamDef {
    struct { int32_t id; int32_t change_flags; } uu;
    int32_t ui_flags;
    PF_ParamType param_type;
    char name[32];
    int32_t flags;
    int32_t unused;
    union {
        PF_LayerDef ld;                                /* LAYER */
        struct {                                       /* FLOAT_SLIDER */
            PF_FpLong value, phase;
            char value_desc[32];
            PF_FpShort valid_min, valid_max, slider_min, slider_max;
            PF_FpShort dephault;
            int32_t precision, display_flags, fs_flags;
            PF_FpShort curve_tolerance;
            PF_Boolean use_exponent;
            PF_FpShort exponent;
        } fs_d;
        struct {                                       /* CHECKBOX */
            PF_Boolean value, dephault;
            char reserved[2];
        } bd;
        struct {                                       /* POPUP */
            int32_t value;
            int16_t num_choices, dephault;
            const char *namesP;
        } pd;
        struct { PF_Pixel value, dephault; } cd;       /* COLOR */
        struct { const char *labelP; } button_d;       /* BUTTON */
        struct {                                       /* POINT */
            PF_Fixed value_x, value_y, dephault_x, dephault_y;
            PF_Boolean restrict_bounds;
        } td;
        struct { PF_Fixed value, dephault; } ad;       /* ANGLE */
        char _pad[sizeof(PF_LayerDef)];
    } u;
} PF_ParamDef;

struct PF_InData;
/* PF_CustomUIInfo (modelled layout, pf_abi.py CUSTOM_UI_INFO):
 * register_ui in PARAMS_SETUP opts into PF_Cmd_EVENT delivery. */
typedef struct {
    int32_t reserved;
    int32_t events;                /* PF_CustomEFlag_* */
    int32_t comp_ui_width, comp_ui_height, comp_ui_alignment;
    int32_t layer_ui_width, layer_ui_height, layer_ui_alignment;
    int32_t preview_ui_width, preview_ui_height, preview_ui_alignment;
} PF_CustomUIInfo;
#define PF_CustomEFlag_COMP    (1 << 0)   /* modelled */
#define PF_CustomEFlag_LAYER   (1 << 1)   /* modelled */
#define PF_CustomEFlag_EFFECT  (1 << 2)   /* ECW, community docs */
typedef PF_Err (*PF_RegisterUIFn)(PF_ProgPtr effect_ref,
                                  PF_CustomUIInfo *ciP);
typedef PF_Err (*PF_AddParamFn)(PF_ProgPtr effect_ref, int32_t index,
                                PF_ParamDef *defP);
typedef PF_Err (*PF_CheckoutParamFn)(PF_ProgPtr, int32_t, int32_t,
                                     int32_t, uint32_t, PF_ParamDef *);
typedef PF_Err (*PF_AbortFn)(PF_ProgPtr);
typedef PF_Err (*PF_ProgressFn)(PF_ProgPtr, int32_t, int32_t);

typedef struct {
    PF_CheckoutParamFn checkout_param;
    PF_Err (*checkin_param)(PF_ProgPtr, PF_ParamDef *);
    PF_AddParamFn add_param;
    PF_AbortFn abort;
    PF_ProgressFn progress;
    PF_RegisterUIFn register_ui;
    void *checkout_layer_audio;
    void *checkin_layer_audio;
    void *get_audio_data;
    void *reserved_str[3];
    void *reserved[10];
} PF_InteractCallbacks;

typedef struct {
    PF_Fixed rate;
    int32_t num_channels, bytes_per_sample, format;
} PF_SoundFormat;
typedef struct {
    PF_SoundFormat fi;
    void *dataP;
    int32_t num_samples;
} PF_SoundWorld;

typedef struct PF_InData {
    PF_InteractCallbacks inter;
    void *utils;
    PF_ProgPtr effect_ref;
    int32_t quality;
    PF_SpecVersion version;
    int32_t serial_num;
    int32_t appl_id;
    int32_t num_params;
    int32_t reserved;
    int32_t what_cpu;
    int32_t what_fpu;
    int32_t current_time;
    int32_t time_step;
    int32_t total_time;
    int32_t local_time_step;
    uint32_t time_scale;
    int32_t field;
    PF_Fixed shutter_angle;
    int32_t width;
    int32_t height;
    PF_LRect extent_hint; /* PF_UnionableRect */
    int32_t output_origin_x;
    int32_t output_origin_y;
    PF_RationalScale downsample_x;
    PF_RationalScale downsample_y;
    PF_RationalScale pixel_aspect_ratio;
    int32_t in_flags;
    PF_Handle global_data;
    PF_Handle sequence_data;
    PF_Handle frame_data;
    int32_t start_sampL;
    int32_t dur_sampL;
    int32_t total_sampL;
    PF_SoundWorld src_snd;
    void *pica_basicP;             /* SPBasicSuite* */
    int32_t pre_effect_source_origin_x;
    int32_t pre_effect_source_origin_y;
    PF_Fixed shutter_phase;
} PF_InData;

typedef struct {
    uint32_t my_version;
    char name[32];
    PF_Handle global_data;
    int32_t num_params;
    PF_Handle sequence_data;
    int32_t flat_sdata_size;
    PF_Handle frame_data;
    int32_t width;
    int32_t height;
    PF_Point origin;
    PF_OutFlags out_flags;
    char return_msg[256];
    int32_t start_sampL;
    int32_t dur_sampL;
    PF_SoundWorld dest_snd;
    PF_OutFlags2 out_flags2;
} PF_OutData;

/* SmartFX + GPU extras (public SDK guide field order).  The host
 * (native_host.py) writes what_gpu=PF_GPU_Framework_NONE and
 * gpu_data=NULL: no GPU device is offered, so a GPU-capable guest
 * must take its CPU SMART_RENDER path. */
typedef struct {
    PF_LRect rect;
    int32_t field;
    int32_t channel_mask;
    PF_Boolean preserve_rgb_of_zero_alpha;
    char unused[3];
    int32_t reserved[4];
} PF_RenderRequest;

typedef struct {
    PF_LRect result_rect;
    PF_LRect max_result_rect;
    PF_RationalScale par;
    PF_Boolean solid;
    uint8_t reservedB[3];
    int32_t ref_width;
    int32_t ref_height;
} PF_CheckoutResult;

typedef struct {
    PF_RenderRequest output_request;
    int16_t bitdepth;
    const void *gpu_data;
    int32_t what_gpu;              /* PF_GPU_Framework */
    uint32_t device_index;
} PF_PreRenderInput;

typedef struct {
    PF_LRect result_rect;
    PF_LRect max_result_rect;
    PF_Boolean solid;
    uint8_t reserved;
    int16_t flags;                 /* PF_RenderOutputFlags */
    void *pre_render_data;
    void *delete_func;
} PF_PreRenderOutput;

typedef struct {
    PF_Err (*checkout_layer)(PF_ProgPtr, int32_t, int32_t,
                             const PF_RenderRequest *, int32_t, int32_t,
                             uint32_t, PF_CheckoutResult *);
    PF_Err (*guid_mix_in_ptr)(PF_ProgPtr, const void *, uint32_t);
} PF_PreRenderCallbacks;

typedef struct {
    PF_PreRenderInput *input;
    PF_PreRenderOutput *output;
    PF_PreRenderCallbacks *cb;
} PF_PreRenderExtra;

typedef struct {
    PF_RenderRequest output_request;
    int16_t bitdepth;
    void *pre_render_data;
    const void *gpu_data;
    int32_t what_gpu;
    uint32_t device_index;
} PF_SmartRenderInput;

typedef struct {
    PF_Err (*checkout_layer_pixels)(PF_ProgPtr, int32_t,
                                    PF_EffectWorld **);
    PF_Err (*checkin_layer_pixels)(PF_ProgPtr, int32_t);
    PF_Err (*checkout_output)(PF_ProgPtr, PF_EffectWorld **);
} PF_SmartRenderCallbacks;

typedef struct {
    PF_SmartRenderInput *input;
    PF_SmartRenderCallbacks *cb;
} PF_SmartRenderExtra;

typedef struct {
    int32_t what_gpu;
    uint32_t device_index;
} PF_GPUDeviceSetupInput;
typedef struct { void *gpu_data; } PF_GPUDeviceSetupOutput;
typedef struct {
    PF_GPUDeviceSetupInput *input;
    PF_GPUDeviceSetupOutput *output;
} PF_GPUDeviceSetupExtra;
typedef struct {
    void *gpu_data;
    int32_t what_gpu;
    uint32_t device_index;
} PF_GPUDeviceSetdownInput;
typedef struct { PF_GPUDeviceSetdownInput input; }
    PF_GPUDeviceSetdownExtra;


/* PF_GPUDeviceInfo + PF_GPUDeviceSuite1 (public docs field order).
 * devicePV/contextPV/command_queuePV are framework-typed opaque
 * handles: CUdevice/cl_device_id/MTLDevice/ID3D12Device, etc.
 * GPU worlds are PF_PixelFormat_GPU_BGRA128: float32 BGRA lanes
 * (x=Blue, y=Green, z=Red, w=Alpha), data==NULL in the world. */
typedef struct {
    int32_t device_framework;      /* PF_GPU_Framework */
    PF_Boolean compatibleB;
    void *platformPV;              /* cl_platform_id (OpenCL) */
    void *devicePV;
    void *contextPV;
    void *command_queuePV;
    void *offscreen_opengl_contextPV;
    void *offscreen_opengl_devicePV;
} PF_GPUDeviceInfo;

#define PF_PixelFormat_GPU_BGRA128 0x41444340 /* '@CDA', community docs */

typedef struct {
    PF_Err (*GetDeviceCount)(PF_ProgPtr, uint32_t *);
    PF_Err (*GetDeviceInfo)(PF_ProgPtr, uint32_t, PF_GPUDeviceInfo *);
    PF_Err (*AcquireExclusiveDeviceAccess)(PF_ProgPtr, uint32_t);
    PF_Err (*ReleaseExclusiveDeviceAccess)(PF_ProgPtr, uint32_t);
    PF_Err (*AllocateDeviceMemory)(PF_ProgPtr, uint32_t, size_t, void **);
    PF_Err (*FreeDeviceMemory)(PF_ProgPtr, uint32_t, void *);
    PF_Err (*PurgeDeviceMemory)(PF_ProgPtr, uint32_t, size_t, size_t *);
    PF_Err (*AllocateHostMemory)(PF_ProgPtr, uint32_t, size_t, void **);
    PF_Err (*FreeHostMemory)(PF_ProgPtr, uint32_t, void *);
    PF_Err (*PurgeHostMemory)(PF_ProgPtr, uint32_t, size_t, size_t *);
    PF_Err (*CreateGPUWorld)(PF_ProgPtr, uint32_t, int32_t, int32_t,
                             PF_RationalScale, int32_t, int32_t,
                             PF_Boolean, PF_EffectWorld **);
    PF_Err (*DisposeGPUWorld)(PF_ProgPtr, PF_EffectWorld *);
    PF_Err (*GetGPUWorldData)(PF_ProgPtr, PF_EffectWorld *, void **);
    PF_Err (*GetGPUWorldSize)(PF_ProgPtr, PF_EffectWorld *, size_t *);
    PF_Err (*GetGPUWorldDeviceIndex)(PF_ProgPtr, PF_EffectWorld *,
                                     uint32_t *);
} PF_GPUDeviceSuite1;

/* PF_Cmd_USER_CHANGED_PARAM extra (modelled layout): index of the
 * supervised param the user changed / button pressed.  During this
 * selector the guest may change other params, marking each with
 * PF_ChangeFlag_CHANGED_VALUE in uu.change_flags. */
typedef struct {
    int32_t param_index;
    int32_t reserved;
} PF_UserChangedParamExtra;

/* PF_Cmd_EVENT extra (modelled layout, pf_abi.py EVENT_EXTRA). */
enum {
    PF_Event_NONE = 0, PF_Event_NEW_CONTEXT, PF_Event_ACTIVATE,
    PF_Event_DRAW, PF_Event_DO_CLICK, PF_Event_DRAG,
    PF_Event_ADJUST_CURSOR
};
#define PF_EO_HANDLED_EVENT (1 << 0)      /* modelled */
typedef struct {
    void *contextH;
    int32_t e_type;                /* PF_Event_* */
    int32_t param_index;           /* custom-UI control param */
    int32_t rect[4];               /* left, top, right, bottom */
    int32_t mouse[2];
    int32_t effect_win;
    int32_t reserved;
    void *cbs;
    int32_t evt_in_flags;
    int32_t evt_out_flags;         /* guest sets PF_EO_HANDLED_EVENT */
} PF_EventExtra;

/* Premiere pixel formats (modelled FourCCs, pf_abi.py): registering
 * one via PF_PixelFormatSuite in GLOBAL_SETUP (appl_id 'PrMr')
 * makes Premiere hand the guest BGRA worlds directly; without
 * registration it converts to ARGB.  Premiere never sends SmartFX
 * selectors -- legacy PF_Cmd_RENDER only, rowbytes may be negative
 * (bottom-up buffer: data + y*rowbytes, y=0 is the top row). */
#define PrPixelFormat_ARGB_4444_8u  0x41524742  /* 'ARGB' */
#define PrPixelFormat_BGRA_4444_8u  0x42475241  /* 'BGRA' */
#define PrPixelFormat_BGRA_4444_16u 0x42473631  /* modelled */
#define PrPixelFormat_BGRA_4444_32f 0x42473332  /* modelled */
typedef struct {
    PF_Err (*AddSupportedPixelFormat)(PF_ProgPtr, int32_t);
    PF_Err (*ClearSupportedPixelFormats)(PF_ProgPtr);
    PF_Err (*NewWorldOfPixelFormat)(PF_ProgPtr, int32_t, int32_t,
                                    int32_t, PF_EffectWorld **);
    PF_Err (*DisposeWorld)(PF_ProgPtr, PF_EffectWorld *);
    PF_Err (*GetPixelFormat)(PF_EffectWorld *, int32_t *);
    PF_Err (*GetBlackForPixelFormat)(int32_t, void *);
    PF_Err (*GetWhiteForPixelFormat)(int32_t, void *);
    PF_Err (*ConvertColorToPixelFormattedData)(PF_ProgPtr, int32_t,
                                               const PF_PixelFloat *,
                                               void *);
} PF_PixelFormatSuite1;
#define kPFPixelFormatSuite "PF Pixel Format Suite"

/* Custom-UI drawing.  Entry 0 of the Effect Custom UI Suite is
 * PF_GetDrawingReference(contextH, &drawRef) per the SDK guide;
 * the Drawbot suite name/order is modelled (pf_abi.py) -- the host
 * records PaintRect rect+colour so swatches are measurable. */
typedef struct {
    PF_Err (*PF_GetDrawingReference)(void *contextH, void **drawRefP);
} PF_EffectCustomUISuite1;
#define kPFEffectCustomUISuite "PF Effect Custom UI Suite"
typedef struct {
    PF_Err (*GetSurface)(void *drawRef, void **surfaceP);
    PF_Err (*PaintRect)(void *surface, const int32_t rect[4],
                        const PF_PixelFloat *color);
} PF_DrawbotSuite1;
#define kPFDrawbotSuite "PF Drawbot Suite"   /* modelled name */

/* SPBasicSuite (PICA): acquire/release suites by name+version. */
typedef struct {
    int32_t (*AcquireSuite)(const char *name, int32_t version,
                            const void **suite);
    int32_t (*ReleaseSuite)(const char *name, int32_t version);
    int32_t (*IsEqual)(const char *token1, const char *token2);
    int32_t (*AllocateBlock)(size_t size, void **block);
    int32_t (*FreeBlock)(void *block);
    int32_t (*ReallocateBlock)(void *block, size_t new_size, void **out);
    int32_t (*Undefined)(void);
} SPBasicSuite;

#define PF_ADD_PARAM(IN_DATA, INDEX, DEF) \
    ((IN_DATA)->inter.add_param((IN_DATA)->effect_ref, (INDEX), (DEF)))

#endif
