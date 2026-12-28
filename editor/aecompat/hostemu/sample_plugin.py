"""Original minimal AE-style effect: Gain + Invert (3 params).

Written from scratch against the PF protocol model in ae_host.py.
Params: [0]=input layer (host), [1]=Gain (float slider),
[2]=Invert (checkbox), [3]=Channels (popup All/R/G/B).
Render: optionally invert selected channels (c -> 1-c), then multiply
by Gain.  Alpha is preserved.  No clamping (float/HDR pipeline).
"""
from ae_host import (PF_Cmd, PF_Err, PF_OutFlag, PF_OutFlag2, PF_VERSION)

GAIN, INVERT, CHANNELS = 1, 2, 3


def EffectMain(cmd, in_data, out_data, params, output, extra=None):
    if cmd == PF_Cmd.ABOUT:
        out_data.return_msg = "GainInvert 1.0 (original sample)\rGain + channel invert."
        return PF_Err.NONE

    if cmd == PF_Cmd.GLOBAL_SETUP:
        out_data.my_version = PF_VERSION(1, 0, 0, 0, 1)
        out_data.out_flags = (PF_OutFlag.PIX_INDEPENDENT
                              | PF_OutFlag.DEEP_COLOR_AWARE
                              | PF_OutFlag.SEND_UPDATE_PARAMS_UI)
        out_data.out_flags2 = (PF_OutFlag2.FLOAT_COLOR_AWARE
                               | PF_OutFlag2.SUPPORTS_QUERY_DYNAMIC_FLAGS
                               | PF_OutFlag2.SUPPORTS_THREADED_RENDERING)
        out_data.global_data = {"renders": 0}
        return PF_Err.NONE

    if cmd == PF_Cmd.PARAMS_SETUP:
        pu = in_data.utils.param_utils
        pu.add_float_slider(in_data, "Gain", 0.0, 4.0, 0.0, 2.0, 1.0,
                            precision=2, param_id=GAIN)
        pu.add_checkbox(in_data, "Invert", default=False, param_id=INVERT)
        pu.add_popup(in_data, "Channels", ("All", "Red", "Green", "Blue"),
                     default=1, param_id=CHANNELS)
        out_data.num_params = 4  # input layer + 3
        return PF_Err.NONE

    if cmd == PF_Cmd.SEQUENCE_SETUP:
        out_data.sequence_data = {"frames": 0}
        return PF_Err.NONE

    if cmd == PF_Cmd.FRAME_SETUP:
        out_data.width = in_data.width
        out_data.height = in_data.height
        out_data.frame_data = {}
        return PF_Err.NONE

    if cmd == PF_Cmd.RENDER:
        src = params[0].layer_world
        gain = float(params[GAIN].clamped_value())
        invert = bool(params[INVERT].value)
        chan = int(params[CHANNELS].value)  # 1=All 2=R 3=G 4=B
        if in_data.global_data is not None:
            in_data.global_data["renders"] += 1

        def pixel(refcon, x, y, argb):
            a, r, g, b = argb
            if invert:
                if chan in (1, 2):
                    r = 1.0 - r
                if chan in (1, 3):
                    g = 1.0 - g
                if chan in (1, 4):
                    b = 1.0 - b
            return (a, r * gain, g * gain, b * gain)

        return in_data.utils.iterate_suite.iterate(
            in_data, 0, src.height, src, None, None, pixel, output)

    if cmd == PF_Cmd.QUERY_DYNAMIC_FLAGS:
        out_data.out_flags2 |= PF_OutFlag2.SUPPORTS_QUERY_DYNAMIC_FLAGS
        return PF_Err.NONE

    if cmd in (PF_Cmd.FRAME_SETDOWN, PF_Cmd.SEQUENCE_SETDOWN,
               PF_Cmd.GLOBAL_SETDOWN, PF_Cmd.USER_CHANGED_PARAM,
               PF_Cmd.UPDATE_PARAMS_UI):
        if cmd == PF_Cmd.GLOBAL_SETDOWN:
            out_data.global_data = None
        return PF_Err.NONE

    return PF_Err.NONE
