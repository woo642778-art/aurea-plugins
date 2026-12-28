/* sample_plugin.c -- original minimal AE-style effect (Gain + Invert),
 * same protocol/logic as sample_plugin.py.  Builds against the bundled
 * ae_minimal.h (clean-room layout model, not the Adobe SDK).
 *
 * It is also the end-to-end native-execution sample: build_sample_pe.py
 * compiles it with clang --target=x86_64-pc-windows-msvc + ld.lld into
 * a real PE32+ DLL (.aex shape: EffectMain export, KERNEL32/ucrtbase
 * imports, base relocations), and test_native_pe.py loads that PE into
 * the x86-64 interpreter and drives EffectMain through PF_Cmd
 * ABOUT/GLOBAL_SETUP/PARAMS_SETUP/FRAME_SETUP/RENDER.
 *
 * PiPL (Plug-in Property List) textual form, as the SDK resource
 * compiler consumes; a real build embeds the binary PiPL resource:
 *
 *   resource 'PiPL' (16000) { {
 *       Kind { AEEffect },
 *       Name { "GainInvert" },
 *       Category { "Sample" },
 *       CodeWin64X86 { "EffectMain" },
 *       AE_Effect_Global_OutFlags { 0x00003000 },
 *       AE_Effect_Global_OutFlags_2 { 0x00001000 },  (FLOAT_COLOR_AWARE)
 *       AE_Effect_Match_Name { "Sample GainInvert" },
 *       AE_Effect_Version { 524289 }
 *   } };
 */
#include "ae_minimal.h"
#include <stdio.h>
#include <stdlib.h>
#include <math.h>

enum { GAIN_PARAM = 1, INVERT_PARAM = 2, CHANNELS_PARAM = 3, NUM_PARAMS = 4 };

static const char kPiPLText[] =
    "PiPL: Kind=AEEffect Name=GainInvert Category=Sample "
    "CodeWin64X86=EffectMain MatchName='Sample GainInvert'";

static PF_Err ParamsSetup(PF_InData *in_data, PF_OutData *out_data) {
    PF_ParamDef def;
    PF_Err err = PF_Err_NONE;
    memset(&def, 0, sizeof(def));
    strcpy(def.name, "Gain");
    def.param_type = PF_Param_FLOAT_SLIDER;
    def.uu.id = GAIN_PARAM;
    def.u.fs_d.value = def.u.fs_d.dephault = 1.0f;
    def.u.fs_d.valid_min = 0.0f; def.u.fs_d.valid_max = 4.0f;
    def.u.fs_d.slider_min = 0.0f; def.u.fs_d.slider_max = 4.0f;
    err = PF_ADD_PARAM(in_data, -1, &def);
    if (err) return err;

    memset(&def, 0, sizeof(def));
    strcpy(def.name, "Invert");
    def.param_type = PF_Param_CHECKBOX;
    def.uu.id = INVERT_PARAM;
    def.u.bd.value = def.u.bd.dephault = 0;
    err = PF_ADD_PARAM(in_data, -1, &def);
    if (err) return err;

    memset(&def, 0, sizeof(def));
    strcpy(def.name, "Channels");
    def.param_type = PF_Param_POPUP;
    def.uu.id = CHANNELS_PARAM;
    def.u.pd.value = def.u.pd.dephault = 1; /* All */
    def.u.pd.namesP = "All|Red|Green|Blue";
    def.u.pd.num_choices = 4;
    err = PF_ADD_PARAM(in_data, -1, &def);
    if (err) return err;

    out_data->num_params = NUM_PARAMS;
    return PF_Err_NONE;
}

static PF_Err Render(PF_ParamDef *params[], PF_EffectWorld *output) {
    PF_EffectWorld *input = &params[0]->u.ld;
    double gain = params[GAIN_PARAM]->u.fs_d.value;
    int invert = params[INVERT_PARAM]->u.bd.value;
    int chan = params[CHANNELS_PARAM]->u.pd.value; /* 1=All 2=R 3=G 4=B */
    int x, y;
    /* scratch row via CRT allocation + memcpy, exercising imports */
    PF_PixelFloat *scratch =
        (PF_PixelFloat *)malloc(sizeof(PF_PixelFloat) * (size_t)input->width);
    if (!scratch) return 4; /* PF_Err_OUT_OF_MEMORY */
    (void)sqrtf((float)gain); /* math import exercised, result unused */
    for (y = 0; y < input->height; y++) {
        PF_PixelFloat *in_row = (PF_PixelFloat *)((char *)input->data + y * input->rowbytes);
        PF_PixelFloat *out_row = (PF_PixelFloat *)((char *)output->data + y * output->rowbytes);
        memcpy(scratch, in_row, sizeof(PF_PixelFloat) * (size_t)input->width);
        for (x = 0; x < input->width; x++) {
            PF_PixelFloat p = scratch[x];
            if (invert) {
                if (chan == 1 || chan == 2) p.red = 1.0f - p.red;
                if (chan == 1 || chan == 3) p.green = 1.0f - p.green;
                if (chan == 1 || chan == 4) p.blue = 1.0f - p.blue;
            }
            p.red = (float)(p.red * gain);
            p.green = (float)(p.green * gain);
            p.blue = (float)(p.blue * gain);
            out_row[x] = p;
        }
    }
    free(scratch);
    return PF_Err_NONE;
}

PF_Err EffectMain(PF_Cmd cmd, PF_InData *in_data, PF_OutData *out_data,
                  PF_ParamDef *params[], PF_EffectWorld *output, void *extra) {
    (void)extra;
    switch (cmd) {
        case PF_Cmd_ABOUT:
            snprintf(out_data->return_msg, sizeof(out_data->return_msg),
                     "GainInvert 1.0 (original sample). %s", kPiPLText);
            return PF_Err_NONE;
        case PF_Cmd_GLOBAL_SETUP:
            out_data->my_version = PF_VERSION(1, 0, 0, 0, 1);
            out_data->out_flags = PF_OutFlag_PIX_INDEPENDENT | PF_OutFlag_DEEP_COLOR_AWARE;
            out_data->out_flags2 = PF_OutFlag2_FLOAT_COLOR_AWARE;
            return PF_Err_NONE;
        case PF_Cmd_PARAMS_SETUP:
            return ParamsSetup(in_data, out_data);
        case PF_Cmd_FRAME_SETUP:
            out_data->width = in_data->width;
            out_data->height = in_data->height;
            return PF_Err_NONE;
        case PF_Cmd_RENDER:
            return Render(params, output);
        default:
            return PF_Err_NONE;
    }
}

#ifdef AE_SAMPLE_PE_DLL
/* Minimal DllMain so the PE entry point needs no CRT startup; the
 * interpreter runtime calls it with DLL_PROCESS_ATTACH. */
int _fltused = 0;
int DllMain(void *hinst, unsigned long reason, void *reserved) {
    (void)hinst; (void)reason; (void)reserved;
    return 1;
}
#endif

#ifdef AE_SAMPLE_TEST_MAIN
static PF_ParamDef g_params[NUM_PARAMS];
static PF_ParamDef *g_param_ptrs[NUM_PARAMS];
static int g_added;
static PF_Err TestAddParam(PF_ProgPtr ref, int32_t idx, PF_ParamDef *def) {
    (void)ref; (void)idx;
    g_params[1 + g_added++] = *def;   /* params[0] is the input layer */
    return PF_Err_NONE;
}
int main(void) {
    PF_InData in; PF_OutData out;
    PF_PixelFloat in_px[2] = {{1, 0.25f, 0.5f, 0.75f}, {0.5f, 0, 1, 0.2f}};
    PF_PixelFloat out_px[2] = {{0,0,0,0},{0,0,0,0}};
    PF_EffectWorld output;
    int i;
    memset(&in, 0, sizeof(in)); memset(&out, 0, sizeof(out));
    memset(g_params, 0, sizeof(g_params));
    for (i = 0; i < NUM_PARAMS; i++) g_param_ptrs[i] = &g_params[i];
    in.width = 2; in.height = 1; in.inter.add_param = TestAddParam;
    g_params[0].param_type = PF_Param_LAYER;
    g_params[0].u.ld.width = 2; g_params[0].u.ld.height = 1;
    g_params[0].u.ld.rowbytes = 2 * (int)sizeof(PF_PixelFloat);
    g_params[0].u.ld.data = in_px;

    if (EffectMain(PF_Cmd_GLOBAL_SETUP, &in, &out, g_param_ptrs, NULL, NULL)) return 1;
    if (EffectMain(PF_Cmd_PARAMS_SETUP, &in, &out, g_param_ptrs, NULL, NULL)) return 2;
    if (out.num_params != NUM_PARAMS || g_added != 3) return 3;
    if (strcmp(g_params[GAIN_PARAM].name, "Gain")) return 4;

    g_params[GAIN_PARAM].u.fs_d.value = 2.0;
    g_params[INVERT_PARAM].u.bd.value = 1;
    memset(&output, 0, sizeof(output));
    output.width = 2; output.height = 1;
    output.rowbytes = 2 * (int)sizeof(PF_PixelFloat);
    output.data = out_px;
    if (EffectMain(PF_Cmd_RENDER, &in, &out, g_param_ptrs, &output, NULL)) return 5;
    printf("px0 a=%g r=%g g=%g b=%g\n", out_px[0].alpha, out_px[0].red,
           out_px[0].green, out_px[0].blue);
    printf("px1 a=%g r=%g g=%g b=%g\n", out_px[1].alpha, out_px[1].red,
           out_px[1].green, out_px[1].blue);
    if (out_px[0].alpha != 1.0f || out_px[0].red != 1.5f ||
        out_px[0].green != 1.0f || out_px[0].blue != 0.5f) return 6;
    if (out_px[1].red != 2.0f || out_px[1].green != 0.0f) return 7;
    printf("C SAMPLE OK\n");
    return 0;
}
#endif
