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
    PF_Cmd_SMART_PRE_RENDER, PF_Cmd_SMART_RENDER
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
#define PF_OutFlag2_FLOAT_COLOR_AWARE (1u << 5)
#define PF_VERSION(maj, min, bug, stage, build) \
    (((maj) << 19) | ((min) << 15) | ((bug) << 11) | ((stage) << 9) | (build))

typedef struct { PF_FpShort alpha, red, green, blue; } PF_PixelFloat;
typedef struct { uint8_t alpha, red, green, blue; } PF_Pixel;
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
    int16_t ui_width;
    int16_t ui_height;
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
            int32_t value, dephault;
            const char *namesP;
            int32_t num_choices;
        } pd;
        struct { PF_Pixel value, dephault; } cd;       /* COLOR */
        struct {                                       /* POINT */
            PF_Fixed value_x, value_y, dephault_x, dephault_y;
            PF_Boolean restrict_bounds;
        } td;
        struct { PF_Fixed value, dephault; } ad;       /* ANGLE */
        char _pad[sizeof(PF_LayerDef)];
    } u;
} PF_ParamDef;

struct PF_InData;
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
    void *register_ui;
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
    PF_Rect extent_hint;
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
