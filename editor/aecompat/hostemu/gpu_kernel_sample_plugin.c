/* gpu_kernel_sample_plugin.c -- original GPU SmartFX sample that
 * registers and dispatches a real OpenCL kernel (2026-12-29).
 *
 * Companion to gpu_sample_plugin.c (CPU-fallback contract).  This
 * sample follows the documented GPU handshake end to end:
 * SUPPORTS_GPU_RENDER_F32 in GLOBAL_SETUP; in GPU_DEVICE_SETUP it
 * accepts only OPENCL, acquires PF GPU Device Suite, reads
 * PF_GPUDeviceInfo (platform/device/context/queue), compiles its
 * kernel from source with clCreateProgramWithSource/clBuildProgram,
 * creates the kernel, and stores everything in gpu_data.  If the
 * build fails (e.g. kernel outside a host executor's subset) it
 * declines the device, so the host renders it on CPU instead.
 * SMART_PRE_RENDER claims GPU_RENDER_POSSIBLE only when what_gpu
 * is OPENCL.  SMART_RENDER_GPU checks out GPU worlds (data==NULL),
 * gets cl_mem buffers via GetGPUWorldData, sets kernel args and
 * enqueues a 2-D NDRange.  SMART_RENDER is the CPU invert path.
 *
 * GPU lanes are BGRA128: float4 .x=Blue .y=Green .z=Red .w=Alpha.
 * The kernel inverts RGB, keeps alpha, applies Gain -- the same
 * result as the CPU path, so tests can compare the two routes.
 */
#include "ae_minimal.h"
#include <stdio.h>
#include <stdlib.h>

/* Minimal OpenCL declarations (original, public API signatures). */
typedef void *cl_platform_id;
typedef void *cl_device_id;
typedef void *cl_context;
typedef void *cl_command_queue;
typedef void *cl_program;
typedef void *cl_kernel;
typedef void *cl_mem;
typedef int32_t cl_int;
typedef uint32_t cl_uint;
__declspec(dllimport) cl_program clCreateProgramWithSource(
    cl_context, cl_uint, const char **, const size_t *, cl_int *);
__declspec(dllimport) cl_int clBuildProgram(
    cl_program, cl_uint, const cl_device_id *, const char *,
    void *, void *);
__declspec(dllimport) cl_kernel clCreateKernel(
    cl_program, const char *, cl_int *);
__declspec(dllimport) cl_int clSetKernelArg(
    cl_kernel, cl_uint, size_t, const void *);
__declspec(dllimport) cl_int clEnqueueNDRangeKernel(
    cl_command_queue, cl_kernel, cl_uint, const size_t *,
    const size_t *, const size_t *, cl_uint, const void *, void *);
__declspec(dllimport) cl_int clFinish(cl_command_queue);
__declspec(dllimport) cl_int clReleaseKernel(cl_kernel);
__declspec(dllimport) cl_int clReleaseProgram(cl_program);

enum { GAIN_PARAM = 1, NUM_PARAMS = 2 };

static const char *kKernelSource =
    "__kernel void invert_gain(__global const float4 *src,\n"
    "                          __global float4 *dst,\n"
    "                          int width, float gain) {\n"
    "    int x = get_global_id(0);\n"
    "    int y = get_global_id(1);\n"
    "    int idx = y * width + x;\n"
    "    float4 p = src[idx];\n"
    "    dst[idx] = (float4)((1.0f - p.x) * gain,\n"
    "                        (1.0f - p.y) * gain,\n"
    "                        (1.0f - p.z) * gain, p.w);\n"
    "}\n";

typedef struct {
    cl_context context;
    cl_command_queue queue;
    cl_program program;
    cl_kernel kernel;
} GpuData;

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
    out_data->num_params = NUM_PARAMS;
    return PF_Err_NONE;
}

static PF_Err GpuDeviceSetup(PF_InData *in_data, PF_OutData *out_data,
                             PF_GPUDeviceSetupExtra *extra) {
    SPBasicSuite *basic = (SPBasicSuite *)in_data->pica_basicP;
    const PF_GPUDeviceSuite1 *suite = NULL;
    PF_GPUDeviceInfo info;
    GpuData *data;
    cl_int cl_err = 0;
    out_data->out_flags2 = 0;   /* decline until proven otherwise */
    if (!extra || !extra->input ||
        extra->input->what_gpu != PF_GPU_Framework_OPENCL)
        return PF_Err_NONE;
    if (!basic || !basic->AcquireSuite)
        return PF_Err_NONE;
    if (basic->AcquireSuite("PF GPU Device Suite", 1,
                            (const void **)&suite) || !suite)
        return PF_Err_NONE;
    memset(&info, 0, sizeof(info));
    if (suite->GetDeviceInfo(in_data->effect_ref,
                             extra->input->device_index, &info))
        return PF_Err_NONE;
    if (info.device_framework != PF_GPU_Framework_OPENCL ||
        !info.contextPV || !info.command_queuePV)
        return PF_Err_NONE;
    data = (GpuData *)malloc(sizeof(GpuData));
    if (!data) return PF_Err_NONE;
    data->context = (cl_context)info.contextPV;
    data->queue = (cl_command_queue)info.command_queuePV;
    data->program = clCreateProgramWithSource(
        data->context, 1, &kKernelSource, NULL, &cl_err);
    if (!data->program || cl_err) { free(data); return PF_Err_NONE; }
    if (clBuildProgram(data->program, 1,
                       (const cl_device_id *)&info.devicePV,
                       NULL, NULL, NULL)) {
        /* Kernel not executable on this device: decline, CPU. */
        clReleaseProgram(data->program);
        free(data);
        return PF_Err_NONE;
    }
    data->kernel = clCreateKernel(data->program, "invert_gain",
                                  &cl_err);
    if (!data->kernel || cl_err) {
        clReleaseProgram(data->program);
        free(data);
        return PF_Err_NONE;
    }
    if (extra->output) extra->output->gpu_data = data;
    out_data->out_flags2 = PF_OutFlag2_SUPPORTS_GPU_RENDER_F32;
    return PF_Err_NONE;
}

static PF_Err GpuDeviceSetdown(PF_GPUDeviceSetdownExtra *extra) {
    GpuData *data = extra ? (GpuData *)extra->input.gpu_data : NULL;
    if (data) {
        if (data->kernel) clReleaseKernel(data->kernel);
        if (data->program) clReleaseProgram(data->program);
        free(data);
    }
    return PF_Err_NONE;
}

static PF_Err PreRender(PF_InData *in_data, PF_ParamDef *params[],
                        PF_PreRenderExtra *extra) {
    PF_CheckoutResult result;
    PF_Err err;
    (void)params;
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
    if (extra->input->what_gpu == PF_GPU_Framework_OPENCL &&
        extra->input->gpu_data)
        extra->output->flags |= PF_RenderOutputFlag_GPU_RENDER_POSSIBLE;
    extra->output->pre_render_data = NULL;
    extra->output->delete_func = NULL;
    return PF_Err_NONE;
}

static PF_Err SmartRenderCpu(PF_InData *in_data, PF_ParamDef *params[],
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
        return 516;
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

static PF_Err SmartRenderGpu(PF_InData *in_data, PF_ParamDef *params[],
                             PF_SmartRenderExtra *extra) {
    SPBasicSuite *basic = (SPBasicSuite *)in_data->pica_basicP;
    const PF_GPUDeviceSuite1 *suite = NULL;
    PF_EffectWorld *input = NULL, *output = NULL;
    GpuData *data = (GpuData *)extra->input->gpu_data;
    void *src_mem = NULL, *dst_mem = NULL;
    float gain = (float)params[GAIN_PARAM]->u.fs_d.value;
    int width;
    size_t global_size[2];
    PF_Err err;
    if (!data || !basic || !basic->AcquireSuite)
        return 516;
    if (basic->AcquireSuite("PF GPU Device Suite", 1,
                            (const void **)&suite) || !suite)
        return 516;
    err = extra->cb->checkout_layer_pixels(in_data->effect_ref, 0,
                                           &input);
    if (err) return err;
    err = extra->cb->checkout_output(in_data->effect_ref, &output);
    if (err) return err;
    /* GPU worlds: metadata valid, data must be NULL. */
    if (!input || !output || input->data || output->data)
        return 517;
    if (suite->GetGPUWorldData(in_data->effect_ref, input, &src_mem))
        return 518;
    if (suite->GetGPUWorldData(in_data->effect_ref, output, &dst_mem))
        return 518;
    width = output->width;
    if (clSetKernelArg(data->kernel, 0, sizeof(cl_mem), &src_mem) ||
        clSetKernelArg(data->kernel, 1, sizeof(cl_mem), &dst_mem) ||
        clSetKernelArg(data->kernel, 2, sizeof(int), &width) ||
        clSetKernelArg(data->kernel, 3, sizeof(float), &gain))
        return 519;
    global_size[0] = (size_t)output->width;
    global_size[1] = (size_t)output->height;
    if (clEnqueueNDRangeKernel(data->queue, data->kernel, 2, NULL,
                               global_size, NULL, 0, NULL, NULL))
        return 520;
    if (clFinish(data->queue))
        return 521;
    return PF_Err_NONE;
}

PF_Err EffectMain(PF_Cmd cmd, PF_InData *in_data, PF_OutData *out_data,
                  PF_ParamDef *params[], PF_EffectWorld *output,
                  void *extra) {
    (void)output;
    switch (cmd) {
        case PF_Cmd_ABOUT:
            snprintf(out_data->return_msg, sizeof(out_data->return_msg),
                     "GpuKernelInvert 1.0 (original OpenCL sample).");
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
        case PF_Cmd_GPU_DEVICE_SETUP:
            return GpuDeviceSetup(in_data, out_data,
                                  (PF_GPUDeviceSetupExtra *)extra);
        case PF_Cmd_GPU_DEVICE_SETDOWN:
            return GpuDeviceSetdown((PF_GPUDeviceSetdownExtra *)extra);
        case PF_Cmd_SMART_PRE_RENDER:
            return PreRender(in_data, params, (PF_PreRenderExtra *)extra);
        case PF_Cmd_SMART_RENDER:
            return SmartRenderCpu(in_data, params,
                                  (PF_SmartRenderExtra *)extra);
        case PF_Cmd_SMART_RENDER_GPU:
            return SmartRenderGpu(in_data, params,
                                  (PF_SmartRenderExtra *)extra);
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
