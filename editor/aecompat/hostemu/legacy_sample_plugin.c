/* legacy_sample_plugin.c -- original sample for the AE host paths
 * the SmartFX samples do not exercise (slice A):
 *
 *   - legacy PF_Cmd_RENDER at 8/16/32 bpc (ARGB; 16bpc range
 *     0..PF_MAX_CHAN16), dispatched by world rowbytes/width
 *   - Premiere Pro hosting (appl_id 'PrMr'): BGRA pixel-format
 *     registration via PF_PixelFormatSuite in GLOBAL_SETUP, BGRA
 *     worlds with negative (bottom-up) rowbytes, ARGB conversion
 *     fallback when the format was not registered
 *   - button param + PF_ParamFlag_SUPERVISE ->
 *     PF_Cmd_USER_CHANGED_PARAM resetting Gain/Tint, marking
 *     PF_ChangeFlag_CHANGED_VALUE
 *   - custom UI: PF_OutFlag_CUSTOM_UI + register_ui(ECW) +
 *     PF_Cmd_EVENT DRAW painting a Tint swatch through the
 *     drawing-reference / Drawbot modelled suites, DO_CLICK
 *     changing Tint
 *   - time-varying behaviour: effective gain scales with
 *     in_data->current_time / time_scale (seconds), so rendering
 *     the same frame at t=0 and t=1s differs by exactly 2x
 *
 * Builds against ae_minimal.h (clean-room layout model, not the
 * Adobe SDK; modelled constants are marked there and in pf_abi.py).
 * build_sample_pe.build_legacy_sample() compiles it into a real
 * PE32+ .aex; test_legacy_paths.py drives it in the Python and
 * C++ hosts and compares outputs.
 */
#include "ae_minimal.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { GAIN_PARAM = 1, TINT_PARAM = 2, RESET_PARAM = 3, NUM_PARAMS = 4 };

static const char kPiPLText[] =
    "PiPL: Kind=AEEffect Name=LegacyGainTint Category=Sample "
    "CodeWin64X86=EffectMain MatchName='Sample LegacyGainTint'";

/* Premiere BGRA formats successfully registered (bit per bpc:
 * 8 -> 1, 16 -> 2, 32 -> 4).  Zero in AE or when the suite is
 * unavailable, in which case worlds arrive as ARGB. */
static int g_bgra_registered_mask;

static PF_Err ParamsSetup(PF_InData *in_data, PF_OutData *out_data) {
    PF_ParamDef def;
    PF_Err err = PF_Err_NONE;
    PF_CustomUIInfo ci;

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
    strcpy(def.name, "Tint");
    def.param_type = PF_Param_COLOR;
    def.uu.id = TINT_PARAM;
    def.ui_flags = PF_PUI_CONTROL;   /* custom-UI swatch control */
    def.u.cd.value.alpha = def.u.cd.dephault.alpha = 255;
    def.u.cd.value.red = def.u.cd.dephault.red = 255;
    def.u.cd.value.green = def.u.cd.dephault.green = 255;
    def.u.cd.value.blue = def.u.cd.dephault.blue = 255;
    err = PF_ADD_PARAM(in_data, -1, &def);
    if (err) return err;

    memset(&def, 0, sizeof(def));
    strcpy(def.name, "Reset");
    def.param_type = PF_Param_BUTTON;
    def.uu.id = RESET_PARAM;
    def.flags = PF_ParamFlag_SUPERVISE;
    def.u.button_d.labelP = "Reset Gain + Tint";
    err = PF_ADD_PARAM(in_data, -1, &def);
    if (err) return err;

    memset(&ci, 0, sizeof(ci));
    ci.events = PF_CustomEFlag_EFFECT;
    ci.comp_ui_width = 64; ci.comp_ui_height = 32;
    ci.layer_ui_width = 64; ci.layer_ui_height = 32;
    ci.preview_ui_width = 64; ci.preview_ui_height = 32;
    err = in_data->inter.register_ui(in_data->effect_ref, &ci);
    if (err) return err;

    out_data->num_params = NUM_PARAMS;
    return PF_Err_NONE;
}

static float clampf(float v, float lo, float hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}

/* One pixel through Gain * (1 + seconds) * Tint.  Channels are
 * normalised (a,r,g,b); alpha passes through. */
static void process(float px[4], float scale, const PF_Pixel *tint) {
    px[1] *= scale * (tint->red / 255.0f);
    px[2] *= scale * (tint->green / 255.0f);
    px[3] *= scale * (tint->blue / 255.0f);
}

static PF_Err RenderWorlds(PF_InData *in_data, PF_ParamDef *params[],
                           PF_EffectWorld *input,
                           PF_EffectWorld *output) {
    double gain = params[GAIN_PARAM]->u.fs_d.value;
    const PF_Pixel *tint = &params[TINT_PARAM]->u.cd.value;
    float seconds = in_data->time_scale
        ? (float)in_data->current_time / (float)in_data->time_scale
        : 0.0f;
    float scale = (float)gain * (1.0f + seconds);
    int abs_rb = input->rowbytes < 0 ? -input->rowbytes
                                     : input->rowbytes;
    int px_size = input->width > 0 ? abs_rb / input->width : 0;
    int bpc = px_size == 4 ? 8 : px_size == 8 ? 16 : px_size == 16 ? 32 : 0;
    int bgra = 0;
    int x, y;
    if (!bpc) return 516; /* PF_Err_BAD_CALLBACK_PARAM */
    if (in_data->appl_id == PF_ApplId_Premiere) {
        int bit = bpc == 8 ? 1 : bpc == 16 ? 2 : 4;
        bgra = (g_bgra_registered_mask & bit) != 0;
    }
    for (y = 0; y < input->height; y++) {
        /* Signed rowbytes: Premiere worlds are bottom-up, so
         * data points at the last row and rowbytes is negative;
         * data + y*rowbytes is still the y-th image row. */
        const char *in_row = (const char *)input->data
            + y * input->rowbytes;
        char *out_row = (char *)output->data
            + y * output->rowbytes;
        for (x = 0; x < input->width; x++) {
            float px[4]; /* a,r,g,b normalised */
            if (bpc == 8) {
                const uint8_t *p = (const uint8_t *)in_row + x * 4;
                uint8_t *q = (uint8_t *)out_row + x * 4;
                if (bgra) {
                    px[0] = p[3] / 255.0f; px[1] = p[2] / 255.0f;
                    px[2] = p[1] / 255.0f; px[3] = p[0] / 255.0f;
                } else {
                    px[0] = p[0] / 255.0f; px[1] = p[1] / 255.0f;
                    px[2] = p[2] / 255.0f; px[3] = p[3] / 255.0f;
                }
                process(px, scale, tint);
                if (bgra) {
                    q[3] = (uint8_t)(clampf(px[0], 0, 1) * 255.0f + 0.5f);
                    q[2] = (uint8_t)(clampf(px[1], 0, 1) * 255.0f + 0.5f);
                    q[1] = (uint8_t)(clampf(px[2], 0, 1) * 255.0f + 0.5f);
                    q[0] = (uint8_t)(clampf(px[3], 0, 1) * 255.0f + 0.5f);
                } else {
                    q[0] = (uint8_t)(clampf(px[0], 0, 1) * 255.0f + 0.5f);
                    q[1] = (uint8_t)(clampf(px[1], 0, 1) * 255.0f + 0.5f);
                    q[2] = (uint8_t)(clampf(px[2], 0, 1) * 255.0f + 0.5f);
                    q[3] = (uint8_t)(clampf(px[3], 0, 1) * 255.0f + 0.5f);
                }
            } else if (bpc == 16) {
                const uint16_t *p = (const uint16_t *)in_row + x * 4;
                uint16_t *q = (uint16_t *)out_row + x * 4;
                float m = (float)PF_MAX_CHAN16;
                if (bgra) {
                    px[0] = p[3] / m; px[1] = p[2] / m;
                    px[2] = p[1] / m; px[3] = p[0] / m;
                } else {
                    px[0] = p[0] / m; px[1] = p[1] / m;
                    px[2] = p[2] / m; px[3] = p[3] / m;
                }
                process(px, scale, tint);
                if (bgra) {
                    q[3] = (uint16_t)(clampf(px[0], 0, 1) * m + 0.5f);
                    q[2] = (uint16_t)(clampf(px[1], 0, 1) * m + 0.5f);
                    q[1] = (uint16_t)(clampf(px[2], 0, 1) * m + 0.5f);
                    q[0] = (uint16_t)(clampf(px[3], 0, 1) * m + 0.5f);
                } else {
                    q[0] = (uint16_t)(clampf(px[0], 0, 1) * m + 0.5f);
                    q[1] = (uint16_t)(clampf(px[1], 0, 1) * m + 0.5f);
                    q[2] = (uint16_t)(clampf(px[2], 0, 1) * m + 0.5f);
                    q[3] = (uint16_t)(clampf(px[3], 0, 1) * m + 0.5f);
                }
            } else {
                const float *p = (const float *)in_row + x * 4;
                float *q = (float *)out_row + x * 4;
                if (bgra) {
                    px[0] = p[3]; px[1] = p[2];
                    px[2] = p[1]; px[3] = p[0];
                } else {
                    px[0] = p[0]; px[1] = p[1];
                    px[2] = p[2]; px[3] = p[3];
                }
                process(px, scale, tint);
                if (bgra) {
                    q[3] = px[0]; q[2] = px[1];
                    q[1] = px[2]; q[0] = px[3];
                } else {
                    q[0] = px[0]; q[1] = px[1];
                    q[2] = px[2]; q[3] = px[3];
                }
            }
        }
    }
    return PF_Err_NONE;
}

static PF_Err Render(PF_InData *in_data, PF_ParamDef *params[],
                     PF_EffectWorld *output) {
    return RenderWorlds(in_data, params, &params[0]->u.ld, output);
}

/* SmartFX is implemented but NOT declared in GLOBAL_SETUP, so the
 * AE host drives this sample through legacy RENDER; the SmartFX
 * entry points exist so tests can verify the host's bitdepth=16
 * SmartFX plumbing by calling smart_render directly. */
static PF_Err SmartPreRender(PF_InData *in_data, PF_PreRenderExtra *extra) {
    PF_CheckoutResult result;
    PF_Err err;
    if (!extra || !extra->input || !extra->output || !extra->cb)
        return 516;
    err = extra->cb->checkout_layer(
        in_data->effect_ref, 0, 0, &extra->input->output_request,
        in_data->current_time, in_data->time_step, in_data->time_scale,
        &result);
    if (err) return err;
    extra->output->result_rect = result.result_rect;
    extra->output->max_result_rect = result.max_result_rect;
    extra->output->solid = result.solid;
    extra->output->flags = 0;
    extra->output->pre_render_data = NULL;
    extra->output->delete_func = NULL;
    return PF_Err_NONE;
}

static PF_Err SmartRender(PF_InData *in_data, PF_ParamDef *params[],
                          PF_SmartRenderExtra *extra) {
    PF_EffectWorld *input = NULL, *output = NULL;
    PF_Err err;
    if (!extra || !extra->cb) return 516;
    err = extra->cb->checkout_layer_pixels(in_data->effect_ref, 0,
                                          &input);
    if (err) return err;
    err = extra->cb->checkout_output(in_data->effect_ref, &output);
    if (err) return err;
    if (!input || !output) return 516;
    return RenderWorlds(in_data, params, input, output);
}

static PF_Err UserChangedParam(PF_ParamDef *params[], void *extra) {
    PF_UserChangedParamExtra *ucp = (PF_UserChangedParamExtra *)extra;
    if (!ucp || ucp->param_index != RESET_PARAM) return PF_Err_NONE;
    params[GAIN_PARAM]->u.fs_d.value =
        params[GAIN_PARAM]->u.fs_d.dephault;
    params[GAIN_PARAM]->uu.change_flags |= PF_ChangeFlag_CHANGED_VALUE;
    params[TINT_PARAM]->u.cd.value = params[TINT_PARAM]->u.cd.dephault;
    params[TINT_PARAM]->uu.change_flags |= PF_ChangeFlag_CHANGED_VALUE;
    return PF_Err_NONE;
}

static PF_Err UpdateParamsUI(PF_ParamDef *params[]) {
    /* Nothing to reset at the default gain: disable the button. */
    if (params[GAIN_PARAM]->u.fs_d.value == 1.0)
        params[RESET_PARAM]->ui_flags |= PF_PUI_DISABLED;
    else
        params[RESET_PARAM]->ui_flags &= ~PF_PUI_DISABLED;
    return PF_Err_NONE;
}

static PF_Err Event(PF_InData *in_data, PF_ParamDef *params[],
                    void *extra) {
    PF_EventExtra *ev = (PF_EventExtra *)extra;
    SPBasicSuite *basic = (SPBasicSuite *)in_data->pica_basicP;
    if (!ev) return PF_Err_NONE;
    if (ev->e_type == PF_Event_DRAW) {
        const PF_EffectCustomUISuite1 *cui = NULL;
        const PF_DrawbotSuite1 *drawbot = NULL;
        void *draw_ref = NULL, *surface = NULL;
        PF_Pixel tint = params[TINT_PARAM]->u.cd.value;
        PF_PixelFloat color;
        color.alpha = tint.alpha / 255.0f;
        color.red = tint.red / 255.0f;
        color.green = tint.green / 255.0f;
        color.blue = tint.blue / 255.0f;
        if (!basic) return PF_Err_NONE;
        if (basic->AcquireSuite(kPFEffectCustomUISuite, 1,
                                (const void **)&cui) || !cui)
            return PF_Err_NONE;
        if (cui->PF_GetDrawingReference(ev->contextH, &draw_ref)
                || !draw_ref)
            return PF_Err_NONE;
        if (basic->AcquireSuite(kPFDrawbotSuite, 1,
                                (const void **)&drawbot) || !drawbot)
            return PF_Err_NONE;
        if (drawbot->GetSurface(draw_ref, &surface) || !surface)
            return PF_Err_NONE;
        if (drawbot->PaintRect(surface, ev->rect, &color))
            return PF_Err_NONE;
        ev->evt_out_flags |= PF_EO_HANDLED_EVENT;
        return PF_Err_NONE;
    }
    if (ev->e_type == PF_Event_DO_CLICK || ev->e_type == PF_Event_DRAG) {
        PF_Pixel *tint = &params[TINT_PARAM]->u.cd.value;
        tint->alpha = 255;
        tint->red = ev->e_type == PF_Event_DO_CLICK ? 255 : 0;
        tint->green = ev->e_type == PF_Event_DO_CLICK ? 0 : 255;
        tint->blue = 0;
        params[TINT_PARAM]->uu.change_flags |=
            PF_ChangeFlag_CHANGED_VALUE;
        ev->evt_out_flags |= PF_EO_HANDLED_EVENT;
        return PF_Err_NONE;
    }
    return PF_Err_NONE;
}

static void RegisterPremiereFormats(PF_InData *in_data) {
    SPBasicSuite *basic = (SPBasicSuite *)in_data->pica_basicP;
    const PF_PixelFormatSuite1 *suite = NULL;
    g_bgra_registered_mask = 0;
    if (!basic) return;
    if (basic->AcquireSuite(kPFPixelFormatSuite, 1,
                            (const void **)&suite) || !suite)
        return;   /* host converts to ARGB for us */
    if (!suite->AddSupportedPixelFormat(in_data->effect_ref,
                                        PrPixelFormat_BGRA_4444_8u))
        g_bgra_registered_mask |= 1;
    if (!suite->AddSupportedPixelFormat(in_data->effect_ref,
                                        PrPixelFormat_BGRA_4444_16u))
        g_bgra_registered_mask |= 2;
    if (!suite->AddSupportedPixelFormat(in_data->effect_ref,
                                        PrPixelFormat_BGRA_4444_32f))
        g_bgra_registered_mask |= 4;
}

PF_Err EffectMain(PF_Cmd cmd, PF_InData *in_data, PF_OutData *out_data,
                  PF_ParamDef *params[], PF_EffectWorld *output,
                  void *extra) {
    switch (cmd) {
        case PF_Cmd_ABOUT:
            snprintf(out_data->return_msg, sizeof(out_data->return_msg),
                     "LegacyGainTint 1.0 (original sample). %s",
                     kPiPLText);
            return PF_Err_NONE;
        case PF_Cmd_GLOBAL_SETUP:
            out_data->my_version = PF_VERSION(1, 0, 0, 0, 1);
            out_data->out_flags = PF_OutFlag_PIX_INDEPENDENT
                | PF_OutFlag_DEEP_COLOR_AWARE | PF_OutFlag_CUSTOM_UI
                | PF_OutFlag_SEND_UPDATE_PARAMS_UI;
            out_data->out_flags2 = PF_OutFlag2_FLOAT_COLOR_AWARE;
            if (in_data->appl_id == PF_ApplId_Premiere)
                RegisterPremiereFormats(in_data);
            return PF_Err_NONE;
        case PF_Cmd_PARAMS_SETUP:
            return ParamsSetup(in_data, out_data);
        case PF_Cmd_FRAME_SETUP:
            out_data->width = in_data->width;
            out_data->height = in_data->height;
            return PF_Err_NONE;
        case PF_Cmd_RENDER:
            return Render(in_data, params, output);
        case PF_Cmd_SMART_PRE_RENDER:
            return SmartPreRender(in_data, (PF_PreRenderExtra *)extra);
        case PF_Cmd_SMART_RENDER:
            return SmartRender(in_data, params,
                               (PF_SmartRenderExtra *)extra);
        case PF_Cmd_USER_CHANGED_PARAM:
            return UserChangedParam(params, extra);
        case PF_Cmd_UPDATE_PARAMS_UI:
            return UpdateParamsUI(params);
        case PF_Cmd_EVENT:
            return Event(in_data, params, extra);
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
