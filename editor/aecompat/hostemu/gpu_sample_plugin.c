/* gpu_sample_plugin.c -- original GPU-capable SmartFX sample used to
 * verify the host's CPU-fallback contract (2026-12-29).
 *
 * It follows the documented GPU handshake: SUPPORTS_GPU_RENDER_F32 in
 * GLOBAL_SETUP, framework acceptance in PF_Cmd_GPU_DEVICE_SETUP,
 * PF_RenderOutputFlag_GPU_RENDER_POSSIBLE in SMART_PRE_RENDER only
 * when a GPU framework is actually offered (what_gpu != NONE), and
 * PF_Cmd_SMART_RENDER_GPU for GPU frames.  Our host offers no GPU
 * device (what_gpu=NONE, gpu_data=NULL, GPU selectors never sent,
 * PF GPU Device Suite not served), so a conforming run must render
 * through the CPU SMART_RENDER path below and produce the invert
 * result.  SMART_RENDER_GPU deliberately returns an error: if the
 * host ever sent it without a real device, the test fails loudly
 * instead of silently producing garbage.
 *
 * The "ForceGpuClaim" checkbox makes PRE_RENDER claim
 * GPU_RENDER_POSSIBLE even when what_gpu==NONE, to verify the host
 * records the claim and still renders on CPU.
 */
#include "ae_minimal.h"
#include <stdio.h>
#include <stdlib.h>

enum { GAIN_PARAM = 1, FORCE_PARAM = 2, PROBE_PARAM = 3,
       NUM_PARAMS = 4 };

static PF_Err ParamsSetup(PF_InData *in_data, PF_OutData *out_data) {
    PF_ParamDef def;
    PF_Err err;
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
    strcpy(def.name, "ForceGpuClaim");
    def.param_type = PF_Param_CHECKBOX;
    def.uu.id = FORCE_PARAM;
    def.u.bd.value = def.u.bd.dephault = 0;
    err = PF_ADD_PARAM(in_data, -1, &def);
    if (err) return err;
    memset(&def, 0, sizeof(def));
    strcpy(def.name, "ProbeGpuSuite");
    def.param_type = PF_Param_CHECKBOX;
    def.uu.id = PROBE_PARAM;
    def.u.bd.value = def.u.bd.dephault = 0;
    err = PF_ADD_PARAM(in_data, -1, &def);
    if (err) return err;
    out_data->num_params = NUM_PARAMS;
    return PF_Err_NONE;
}

static PF_Err PreRender(PF_InData *in_data, PF_ParamDef *params[],
                        PF_PreRenderExtra *extra) {
    PF_CheckoutResult result;
    PF_Err err;
    memset(&result, 0, sizeof(result));
    err = extra->cb->checkout_layer(
        in_data->effect_ref, 0, 0, &extra->input->output_request,
        in_data->current_time, in_data->time_step, in_data->time_scale,
        &result);
    if (err) return err;
    extra->output->result_rect = result.result_rect;
    extra->output->max_result_rect = result.max_result_rect;
    extra->output->solid = 1;
    extra->output->flags = 0;
    if (extra->input->what_gpu != PF_GPU_Framework_NONE ||
        params[FORCE_PARAM]->u.bd.value) {
        extra->output->flags |= PF_RenderOutputFlag_GPU_RENDER_POSSIBLE;
    }
    if (params[PROBE_PARAM]->u.bd.value) {
        /* A guest probing for the GPU suite must get a failure and
         * fall back to CPU, never a fake device. */
        SPBasicSuite *basic = (SPBasicSuite *)in_data->pica_basicP;
        const void *suite = NULL;
        if (basic && basic->AcquireSuite)
            basic->AcquireSuite("PF GPU Device Suite", 1, &suite);
    }
    extra->output->pre_render_data = NULL;
    extra->output->delete_func = NULL;
    return PF_Err_NONE;
}

static PF_Err SmartRender(PF_InData *in_data, PF_ParamDef *params[],
                          PF_SmartRenderExtra *extra) {
    PF_EffectWorld *input = NULL, *output = NULL;
    double gain = params[GAIN_PARAM]->u.fs_d.value;
    int x, y;
    PF_Err err = extra->cb->checkout_layer_pixels(
        in_data->effect_ref, 0, &input);
    if (err) return err;
    err = extra->cb->checkout_output(in_data->effect_ref, &output);
    if (err) return err;
    if (!input || !output || !input->data || !output->data)
        return 516; /* PF_Err_BAD_CALLBACK_PARAM: CPU worlds expected */
    for (y = 0; y < output->height; y++) {
        PF_PixelFloat *in_row = (PF_PixelFloat *)(
            (char *)input->data + y * input->rowbytes);
        PF_PixelFloat *out_row = (PF_PixelFloat *)(
            (char *)output->data + y * output->rowbytes);
        for (x = 0; x < output->width; x++) {
            PF_PixelFloat p = in_row[x];
            p.red = (float)((1.0f - p.red) * gain);
            p.green = (float)((1.0f - p.green) * gain);
            p.blue = (float)((1.0f - p.blue) * gain);
            out_row[x] = p;
        }
    }
    return PF_Err_NONE;
}

PF_Err EffectMain(PF_Cmd cmd, PF_InData *in_data, PF_OutData *out_data,
                  PF_ParamDef *params[], PF_EffectWorld *output,
                  void *extra) {
    (void)output;
    switch (cmd) {
        case PF_Cmd_ABOUT:
            snprintf(out_data->return_msg, sizeof(out_data->return_msg),
                     "GpuInvert 1.0 (original GPU-fallback sample).");
            return PF_Err_NONE;
        case PF_Cmd_GLOBAL_SETUP:
            out_data->my_version = PF_VERSION(1, 0, 0, 0, 1);
            out_data->out_flags = PF_OutFlag_PIX_INDEPENDENT |
                                  PF_OutFlag_DEEP_COLOR_AWARE;
            out_data->out_flags2 = PF_OutFlag2_SUPPORTS_SMART_RENDER |
                                   PF_OutFlag2_FLOAT_COLOR_AWARE |
                                   PF_OutFlag2_SUPPORTS_GPU_RENDER_F32;
            return PF_Err_NONE;
        case PF_Cmd_PARAMS_SETUP:
            return ParamsSetup(in_data, out_data);
        case PF_Cmd_GPU_DEVICE_SETUP: {
            PF_GPUDeviceSetupExtra *gpu = (PF_GPUDeviceSetupExtra *)extra;
            /* Accept only frameworks this sample could dispatch to;
             * declining (no flag) means CPU render, per the guide. */
            if (gpu && gpu->input &&
                (gpu->input->what_gpu == PF_GPU_Framework_CUDA ||
                 gpu->input->what_gpu == PF_GPU_Framework_METAL ||
                 gpu->input->what_gpu == PF_GPU_Framework_OPENCL)) {
                out_data->out_flags2 =
                    PF_OutFlag2_SUPPORTS_GPU_RENDER_F32;
                if (gpu->output) gpu->output->gpu_data = (void *)1;
            } else {
                out_data->out_flags2 = 0;
            }
            return PF_Err_NONE;
        }
        case PF_Cmd_GPU_DEVICE_SETDOWN:
            return PF_Err_NONE;
        case PF_Cmd_SMART_PRE_RENDER:
            return PreRender(in_data, params, (PF_PreRenderExtra *)extra);
        case PF_Cmd_SMART_RENDER:
            return SmartRender(in_data, params,
                               (PF_SmartRenderExtra *)extra);
        case PF_Cmd_SMART_RENDER_GPU: {
            /* No real device exists in this host; reaching here is a
             * host contract breach.  Probe the GPU suite first so a
             * breach is also visible in missing_suites, then fail. */
            SPBasicSuite *basic = (SPBasicSuite *)in_data->pica_basicP;
            const void *suite = NULL;
            if (basic && basic->AcquireSuite)
                basic->AcquireSuite("PF GPU Device Suite", 1, &suite);
            return 999;
        }
        default:
            return PF_Err_NONE;
    }
}

#ifdef AE_SAMPLE_PE_DLL
int _fltused = 0;
int DllMain(void *hinst, unsigned long reason, void *reserved) {
    (void)hinst; (void)reason; (void)reserved;
    return 1;
}
#endif
