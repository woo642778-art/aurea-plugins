"""PF binary ABI layout + guest-memory host structures (original code).

Field order/types follow the publicly documented After Effects effect
API (Adobe SDK guide pages for PF_InData / PF_OutData / PF_ParamDef /
PF_EffectWorld and the parameter-def pages).  This is a clean-room
layout model: it is *not* Adobe's header and byte-exactness against a
specific SDK version is not claimed -- fields added in newer SDKs are
covered by allocating oversized, zeroed structures, and every offset
used is exposed in LAYOUTS so a mismatch is measurable, not hidden.

The host side writes PF_InData/PF_OutData/PF_ParamDef[]/PF_LayerDef
into guest memory, fills callback tables (inter, utils, SPBasicSuite
and the suites it can serve) with trampoline addresses supplied by the
runtime, and calls the plug-in's EffectMain in the guest.  Suite
requests we cannot serve return an error and are recorded -- that list
is the honest distance metric for a given binary.
"""
from __future__ import annotations

import struct

# ---------------------------------------------------------------- types
# (size, align) for the scalar kinds used in the layout tables.
_SCALARS = {
    "ptr": (8, 8), "i32": (4, 4), "u32": (4, 4), "i16": (2, 2),
    "u16": (2, 2), "i8": (1, 1), "u8": (1, 1), "f32": (4, 4),
    "f64": (8, 8),
}


def _layout(fields):
    """fields: [(name, kind)] kind = scalar name, ('bytes', n),
    ('array', kind, n) or ('struct', sublayout).  Returns
    ({name: offset}, total_size) with C alignment rules."""
    offsets = {}
    pos = 0
    max_align = 1
    for name, kind in fields:
        if isinstance(kind, tuple) and kind[0] == "bytes":
            size, align = kind[1], 1
        elif isinstance(kind, tuple) and kind[0] == "array":
            esize, align = _SCALARS[kind[1]]
            size = esize * kind[2]
        elif isinstance(kind, tuple) and kind[0] == "struct":
            size = kind[1][1]
            align = kind[2] if len(kind) > 2 else 8
        else:
            size, align = _SCALARS[kind]
        max_align = max(max_align, align)
        pos = (pos + align - 1) // align * align
        offsets[name] = pos
        pos += size
    total = (pos + max_align - 1) // max_align * max_align
    return offsets, total


# PF_InteractCallbacks: 9 function pointers + reserved_str[3] +
# reserved[10] (public SDK guide order).
INTER_FIELDS = [
    "checkout_param", "checkin_param", "add_param", "abort", "progress",
    "register_ui", "checkout_layer_audio", "checkin_layer_audio",
    "get_audio_data",
]
_inter = _layout([(n, "ptr") for n in INTER_FIELDS] +
                 [("reserved_str", ("array", "ptr", 3)),
                  ("reserved", ("array", "ptr", 10))])

_spec_version = _layout([("major", "i16"), ("minor", "i16")])
_rect = _layout([("top", "i16"), ("left", "i16"),
                 ("bottom", "i16"), ("right", "i16")])
_lrect = _layout([("left", "i32"), ("top", "i32"),
                  ("right", "i32"), ("bottom", "i32")])
_rational = _layout([("num", "i32"), ("den", "i32")])
_point = _layout([("h", "i32"), ("v", "i32")])
_sound_format = _layout([("rate", "i32"), ("num_channels", "i32"),
                         ("bytes_per_sample", "i32"), ("format", "i32")])
_sound_world = _layout([("fi", ("struct", _sound_format, 4)),
                        ("dataP", "ptr"), ("num_samples", "i32")])

IN_DATA = _layout([
    ("inter", ("struct", _inter, 8)),
    ("utils", "ptr"),
    ("effect_ref", "ptr"),
    ("quality", "i32"),
    ("version", ("struct", _spec_version, 2)),
    ("serial_num", "i32"),
    ("appl_id", "i32"),
    ("num_params", "i32"),
    ("reserved", "i32"),
    ("what_cpu", "i32"),
    ("what_fpu", "i32"),
    ("current_time", "i32"),
    ("time_step", "i32"),
    ("total_time", "i32"),
    ("local_time_step", "i32"),
    ("time_scale", "u32"),
    ("field", "i32"),
    ("shutter_angle", "i32"),          # PF_Fixed 16.16
    ("width", "i32"),
    ("height", "i32"),
    ("extent_hint", ("struct", _lrect, 4)),  # PF_UnionableRect
    ("output_origin_x", "i32"),
    ("output_origin_y", "i32"),
    ("downsample_x", ("struct", _rational, 4)),
    ("downsample_y", ("struct", _rational, 4)),
    ("pixel_aspect_ratio", ("struct", _rational, 4)),
    ("in_flags", "i32"),
    ("global_data", "ptr"),            # PF_Handle
    ("sequence_data", "ptr"),
    ("frame_data", "ptr"),
    ("start_sampL", "i32"),
    ("dur_sampL", "i32"),
    ("total_sampL", "i32"),
    ("src_snd", ("struct", _sound_world, 8)),
    ("pica_basicP", "ptr"),
    ("pre_effect_source_origin_x", "i32"),
    ("pre_effect_source_origin_y", "i32"),
    ("shutter_phase", "i32"),
    # newer SDKs append fields here; allocation is oversized + zeroed
])

OUT_DATA = _layout([
    ("my_version", "u32"),
    ("name", ("bytes", 32)),
    ("global_data", "ptr"),
    ("num_params", "i32"),
    ("sequence_data", "ptr"),
    ("flat_sdata_size", "i32"),
    ("frame_data", "ptr"),
    ("width", "i32"),
    ("height", "i32"),
    ("origin", ("struct", _point, 4)),
    ("out_flags", "u32"),
    ("return_msg", ("bytes", 256)),
    ("start_sampL", "i32"),
    ("dur_sampL", "i32"),
    ("dest_snd", ("struct", _sound_world, 8)),
    ("out_flags2", "u32"),
])

# PF_LayerDef / PF_EffectWorld (public field order).
LAYER_DEF = _layout([
    ("reserved0", "ptr"),
    ("reserved1", "ptr"),
    ("world_flags", "i32"),
    ("data", "ptr"),
    ("rowbytes", "i32"),
    ("width", "i32"),
    ("height", "i32"),
    ("extent_hint", ("struct", _lrect, 4)),   # PF_UnionableRect
    ("platform_ref", "ptr"),
    ("reserved_long1", "i32"),
    ("reserved_long4", "ptr"),
    ("pix_aspect_ratio", ("struct", _rational, 4)),
    ("reserved_long2", "ptr"),
    ("origin_x", "i32"),
    ("origin_y", "i32"),
    ("reserved_long3", "i32"),
    ("dephault", "i32"),
])

# PF_ParamDef header; union `u` follows at PARAM_U_OFFSET.
_param_head = _layout([
    ("uu_id", "i32"),
    ("uu_change_flags", "i32"),
    ("ui_flags", "i32"),
    ("param_type", "i32"),
    ("name", ("bytes", 32)),
    ("flags", "i32"),
    ("unused", "i32"),
])
PARAM_U_OFFSET = (_param_head[1] + 7) // 8 * 8
PARAM_DEF_SIZE = PARAM_U_OFFSET + LAYER_DEF[1]
PARAM_HEAD = _param_head[0]

# Union member layouts (offsets relative to `u`).
U_FLOAT_SLIDER = _layout([          # PF_FloatSliderDef (fs_d)
    ("value", "f64"), ("phase", "f64"), ("value_desc", ("bytes", 32)),
    ("valid_min", "f32"), ("valid_max", "f32"),
    ("slider_min", "f32"), ("slider_max", "f32"), ("dephault", "f32"),
    ("precision", "i32"), ("display_flags", "i32"), ("fs_flags", "i32"),
    ("curve_tolerance", "f32"), ("use_exponent", "u8"),
    ("exponent", "f32"),
])[0]
U_FIXED_SLIDER = _layout([          # PF_FixedSliderDef (fd), PF_Fixed=i32
    ("value", "i32"), ("phase", "i32"), ("value_desc", ("bytes", 32)),
    ("valid_min", "i32"), ("valid_max", "i32"),
    ("slider_min", "i32"), ("slider_max", "i32"), ("dephault", "i32"),
    ("precision", "i32"), ("display_flags", "i32"),
])[0]
U_SLIDER = _layout([                # PF_SliderDef (sd)
    ("value", "i32"), ("phase", "i32"), ("value_desc", ("bytes", 32)),
    ("valid_min", "i32"), ("valid_max", "i32"),
    ("slider_min", "i32"), ("slider_max", "i32"), ("dephault", "i32"),
])[0]
U_CHECKBOX = _layout([              # PF_CheckboxDef (bd)
    ("value", "u8"), ("dephault", "u8"), ("reserved", ("bytes", 2)),
])[0]
U_POPUP = _layout([                 # PF_PopupDef (pd)
    ("value", "i32"), ("num_choices", "i16"), ("dephault", "i16"),
    ("namesP", "ptr"),
])[0]
U_COLOR = _layout([                 # PF_ColorDef (cd), PF_Pixel ARGB u8
    ("value", ("bytes", 4)), ("dephault", ("bytes", 4)),
])[0]
U_POINT = _layout([                 # PF_PointDef (td), PF_FixedPoint
    ("value_x", "i32"), ("value_y", "i32"),
    ("dephault_x", "i32"), ("dephault_y", "i32"),
    ("restrict_bounds", "u8"),
])[0]
U_ANGLE = _layout([                 # PF_AngleDef (ad), PF_Fixed degrees
    ("value", "i32"), ("dephault", "i32"),
    ("valid_min", "i32"), ("valid_max", "i32"),
])[0]
U_CUSTOM = _layout([                # PF_CustomDef (cust_d) approx
    ("data", "ptr"), ("refconP", "ptr"),
])[0]
U_BUTTON = _layout([                # PF_ButtonDef (button_d), modelled:
    ("labelP", "ptr"),              # button label string (PF_ADD_BUTTON)
])[0]

LAYOUTS = {
    "PF_InData": IN_DATA, "PF_OutData": OUT_DATA,
    "PF_LayerDef": LAYER_DEF, "PF_InteractCallbacks": _inter,
}

PF_CMD = {
    "ABOUT": 0, "GLOBAL_SETUP": 1, "GLOBAL_SETDOWN": 3,
    "PARAMS_SETUP": 4, "SEQUENCE_SETUP": 5, "SEQUENCE_RESETUP": 6,
    "SEQUENCE_FLATTEN": 7, "SEQUENCE_SETDOWN": 8, "DO_DIALOG": 9,
    "FRAME_SETUP": 10, "RENDER": 11, "FRAME_SETDOWN": 12,
    "USER_CHANGED_PARAM": 13, "UPDATE_PARAMS_UI": 14, "EVENT": 15,
    "GET_EXTERNAL_DEPENDENCIES": 16, "COMPLETELY_GENERAL": 17,
    "QUERY_DYNAMIC_FLAGS": 18, "AUDIO_RENDER": 19, "AUDIO_SETUP": 20,
    "AUDIO_SETDOWN": 21, "ARBITRARY_CALLBACK": 22,
    "SMART_PRE_RENDER": 23, "SMART_RENDER": 24,
    "GET_FLATTENED_SEQUENCE_DATA": 25,
    # GPU selectors (AE 16.0+).  Values verified 2026-12-29 against the
    # public after-effects-sys bindings (bindgen output of the SDK
    # headers, docs.rs): SMART_RENDER_GPU=31, GPU_DEVICE_SETUP=32,
    # GPU_DEVICE_SETDOWN=33.  Earlier revisions of this file modelled
    # them as 26/27/28, which are *not* the GPU selectors -- a guest
    # switching on the real values would never have matched.
    "SMART_RENDER_GPU": 31, "GPU_DEVICE_SETUP": 32,
    "GPU_DEVICE_SETDOWN": 33,
}
# PF_GPU_Framework (same public bindings): the framework the host
# offers in PF_PreRenderInput/PF_SmartRenderInput.what_gpu and in
# PF_GPUDeviceSetupInput.  This host offers NONE, always (see
# native_host.NativeAEHost.gpu_fallback_report).
PF_GPU_FRAMEWORK = {
    "NONE": 0, "OPENCL": 1, "METAL": 2, "CUDA": 3, "DIRECTX": 4,
}
PF_GPU_FRAMEWORK_NAME = {v: k for k, v in PF_GPU_FRAMEWORK.items()}
# PF_OutFlag2 bits verified against the same public bindings (and
# consistent with the measured Flinch flags2=0xa001408: bits 3/10/12/
# 25/27 = PRESERVES_FULLY_OPAQUE_PIXELS?/SMART_RENDER/FLOAT/GPU_F32/
# THREADED).  Only bits this host acts on are named.
PF_OUT_FLAG2 = {
    "SUPPORTS_QUERY_DYNAMIC_FLAGS": 1,
    "SUPPORTS_SMART_RENDER": 1024,            # 1 << 10
    "FLOAT_COLOR_AWARE": 4096,                # 1 << 12
    "SUPPORTS_GPU_RENDER_F32": 33554432,      # 1 << 25
    "SUPPORTS_THREADED_RENDERING": 134217728,  # 1 << 27
    "SUPPORTS_DIRECTX_RENDERING": 536870912,  # 1 << 29
}
# PF_RenderOutputFlags (PF_PreRenderOutput.flags, a short at offset 34:
# result_rect[16] + max_result_rect[16] + solid u8 + reserved u8).
PF_RENDER_OUTPUT_FLAG = {
    "RETURNS_EXTRA_PIXELS": 1,
    "GPU_RENDER_POSSIBLE": 2,
}
# Suite a GPU guest acquires to get device/context/queue and GPU
# world data (kPFGPUDeviceSuite, version 1).  This host does not
# serve it: AcquireSuite fails and the request is recorded in
# missing_suites -- never faked with CPU pointers.
PF_GPU_DEVICE_SUITE = ("PF GPU Device Suite", 1)
# PF_GPUDeviceSuite1 field order: public after-effects-sys bindings
# (docs.rs, 15 fields, verified 2026-12-29).  The host serves this
# suite only when an emulated GPU device is explicitly offered
# (native_host gpu_framework="OPENCL"); by default AcquireSuite
# still fails and is recorded -- see gpu_fallback_report.
PF_GPU_DEVICE_SUITE_FIELDS = [
    "GetDeviceCount", "GetDeviceInfo",
    "AcquireExclusiveDeviceAccess", "ReleaseExclusiveDeviceAccess",
    "AllocateDeviceMemory", "FreeDeviceMemory", "PurgeDeviceMemory",
    "AllocateHostMemory", "FreeHostMemory", "PurgeHostMemory",
    "CreateGPUWorld", "DisposeGPUWorld", "GetGPUWorldData",
    "GetGPUWorldSize", "GetGPUWorldDeviceIndex",
]
# PF_GPUDeviceInfo field order from public community SDK docs
# (emlcpfx.github.io ae-sdk-docs, 2026-12-29): framework, compatible
# flag, then platform/device/context/queue + offscreen GL handles.
# devicePV/contextPV/command_queuePV are framework-typed opaque
# handles (CUdevice/cl_device_id/MTLDevice/ID3D12Device, ...).
GPU_DEVICE_INFO = _layout([
    ("device_framework", "i32"),
    ("compatibleB", "u8"),
    ("platformPV", "ptr"),
    ("devicePV", "ptr"),
    ("contextPV", "ptr"),
    ("command_queuePV", "ptr"),
    ("offscreen_opengl_contextPV", "ptr"),
    ("offscreen_opengl_devicePV", "ptr"),
])
# GPU world pixel format: PF_PixelFormat_GPU_BGRA128, float32 BGRA
# lanes (x=Blue,y=Green,z=Red,w=Alpha) -- the opposite channel order
# from CPU PF_PixelFloat ARGB.  FOURCC spelling '@CDA' is from the
# same community docs and is NOT verified against an SDK header, so
# the host records the format a guest passes to CreateGPUWorld
# instead of rejecting on this constant alone.
PF_PIXEL_FORMAT_GPU_BGRA128 = 0x41444340   # '@CDA' little-endian
# PF_GPUDeviceSetupExtra{input*,output*}; input{what_gpu,
# device_index}; output{gpu_data}.  Setdown extra wraps its input
# by value: {gpu_data, what_gpu, device_index} (public SDK guide
# command-selector page, 2026-12-29).
GPU_SETUP_INPUT = _layout([("what_gpu", "i32"),
                           ("device_index", "u32")])
GPU_SETDOWN_INPUT = _layout([("gpu_data", "ptr"),
                             ("what_gpu", "i32"),
                             ("device_index", "u32")])
PF_PARAM_TYPE = {
    0: "LAYER", 1: "SLIDER", 2: "FIXED", 3: "ANGLE", 4: "CHECKBOX",
    5: "COLOR", 6: "POINT", 7: "POPUP", 8: "CUSTOM", 9: "NO_DATA",
    10: "FLOAT_SLIDER", 11: "ARBITRARY_DATA", 12: "PATH",
    13: "GROUP_START", 14: "GROUP_END", 15: "BUTTON", 16: "RESERVED",
    17: "POINT_3D",
}
PF_ERR_NONE = 0
PF_ERR_OUT_OF_MEMORY = 4
PF_ERR_INVALID_INDEX = 513
PF_ERR_BAD_CALLBACK_PARAM = 516

# --- Legacy / Premiere / custom-UI constants (slice A) -------------
# Provenance, honestly split.  Documented in public SDK-guide /
# community material: appl_id 'FXTC' (AE) vs 'PrMr' (Premiere),
# PF_ParamFlag_SUPERVISE gating USER_CHANGED_PARAM,
# PF_CustomEFlag_EFFECT for ECW events, PF_PixelFormatSuite1 field
# order, PF_MAX_CHAN16 = 32768 (AE 16bpc range is 0..32768, not
# 0..65535).  Modelled (clean-room, NOT verified against an SDK
# header; a real guest using different values is recorded, and the
# host falls back instead of faking): CUSTOM_UI out-flag bit,
# PUI ui_flags bits, PF_Event enum values, EO handled bit,
# Premiere pixel-format FourCCs, Drawbot suite name/order, and the
# PF_UserChangedParamExtra / PF_CustomUIInfo / PF_EventExtra layouts
# below.  Host behaviour never gates on a modelled bit alone where a
# documented signal exists (register_ui events, SUPERVISE).
PF_APPL_ID = {"AE": 0x46585443, "Premiere": 0x50724D72}  # 'FXTC'/'PrMr'
PF_OUT_FLAG = {
    "PIX_INDEPENDENT": 1 << 12,
    "DEEP_COLOR_AWARE": 1 << 13,
    "SEND_UPDATE_PARAMS_UI": 1 << 7,
    "CUSTOM_UI": 1 << 17,           # modelled (after PIIP 1<<16)
}
PF_PARAM_FLAG = {
    # ae_host.py PF_ParamFlag ordering (SUPERVISE first); an
    # earlier community-doc reading of 1<<6 conflicts with that
    # ordering, where 1<<6 is EXCLUDE_FROM_HAVE_INPUTS_CHANGED.
    "SUPERVISE": 1 << 0,
}
PF_CHANGE_FLAG = {
    "CHANGED_VALUE": 1 << 0,        # modelled
}
PF_PUI_FLAG = {                     # modelled ui_flags bits
    "CONTROL": 1 << 4,
    "TOPIC": 1 << 5,
    "DISABLED": 1 << 6,
}
PF_CUSTOM_EFLAG = {
    "COMP": 1 << 0,                 # modelled
    "LAYER": 1 << 1,                # modelled
    "EFFECT": 1 << 2,               # community SDK docs (ECW)
}
PF_EVENT = {                        # modelled enum values
    "NONE": 0, "NEW_CONTEXT": 1, "ACTIVATE": 2, "DRAW": 3,
    "DO_CLICK": 4, "DRAG": 5, "ADJUST_CURSOR": 6,
}
PF_EO_FLAG = {
    "HANDLED_EVENT": 1 << 0,        # modelled
}
PF_MAX_CHAN16 = 32768
# Premiere BGRA pixel formats (modelled FourCC spellings; channel
# order B,G,R,A in memory, alpha last -- the rotation from ARGB,
# not an R/B swap).  A guest registering some other value is
# recorded verbatim and simply never matches, so the host converts
# to ARGB for it, as Premiere does for unregistered formats.
PF_PIXEL_FORMAT = {
    "ARGB_4444_8u": 0x41524742,     # 'ARGB'
    "BGRA_4444_8u": 0x42475241,     # 'BGRA'
    "BGRA_4444_16u": 0x42473631,    # 'BG61' modelled
    "BGRA_4444_32f": 0x42473332,    # 'BG32' modelled
}
PF_PIXEL_FORMAT_BITDEPTH = {
    PF_PIXEL_FORMAT["ARGB_4444_8u"]: 8,
    PF_PIXEL_FORMAT["BGRA_4444_8u"]: 8,
    PF_PIXEL_FORMAT["BGRA_4444_16u"]: 16,
    PF_PIXEL_FORMAT["BGRA_4444_32f"]: 32,
}
# PF_PixelFormatSuite1 field order (public bindings):
# AddSupportedPixelFormat, ClearSupportedPixelFormats,
# NewWorldOfPixelFormat, DisposeWorld, GetPixelFormat,
# GetBlackForPixelFormat, GetWhiteForPixelFormat,
# ConvertColorToPixelFormattedData.
PF_PIXEL_FORMAT_SUITE = ("PF Pixel Format Suite", 1)
PF_PIXEL_FORMAT_SUITE_FIELDS = [
    "AddSupportedPixelFormat", "ClearSupportedPixelFormats",
    "NewWorldOfPixelFormat", "DisposeWorld", "GetPixelFormat",
    "GetBlackForPixelFormat", "GetWhiteForPixelFormat",
    "ConvertColorToPixelFormattedData",
]
# Custom-UI drawing: PF_EffectCustomUISuite entry 0 is
# PF_GetDrawingReference(contextH, &drawRef) in the SDK guide.
# The Drawbot suite name/order below is modelled; PaintRect
# records the rect+colour the guest actually painted so a swatch
# is measurable instead of stubbed.
PF_CUSTOM_UI_SUITE = ("PF Effect Custom UI Suite", 1)
PF_DRAWBOT_SUITE = ("PF Drawbot Suite", 1)   # modelled name
PF_DRAWBOT_SUITE_FIELDS = ["GetSurface", "PaintRect"]
# Modelled extra layouts (see provenance note above).
USER_CHANGED_PARAM_EXTRA = _layout([
    ("param_index", "i32"), ("reserved", "i32"),
])
CUSTOM_UI_INFO = _layout([
    ("reserved", "i32"), ("events", "i32"),
    ("comp_ui_width", "i32"), ("comp_ui_height", "i32"),
    ("comp_ui_alignment", "i32"),
    ("layer_ui_width", "i32"), ("layer_ui_height", "i32"),
    ("layer_ui_alignment", "i32"),
    ("preview_ui_width", "i32"), ("preview_ui_height", "i32"),
    ("preview_ui_alignment", "i32"),
])
EVENT_EXTRA = _layout([
    ("contextH", "ptr"), ("e_type", "i32"), ("param_index", "i32"),
    ("rect", ("array", "i32", 4)), ("mouse", ("array", "i32", 2)),
    ("effect_win", "i32"), ("reserved", "i32"),
    ("cbs", "ptr"), ("evt_in_flags", "i32"), ("evt_out_flags", "i32"),
])


def _w(mem, addr, fmt, value):
    mem.write(addr, struct.pack(fmt, value))


def _r(mem, addr, fmt):
    return struct.unpack(fmt, mem.read(addr, struct.calcsize(fmt)))[0]


class GuestParam:
    """One PF_ParamDef as collected from / written to guest memory."""

    def __init__(self, name="", param_type=9, param_id=0, flags=0,
                 ui_flags=0, value=None, dephault=None, extra=None):
        self.name = name
        self.param_type = param_type
        self.param_id = param_id
        self.flags = flags
        self.ui_flags = ui_flags
        self.value = value
        self.dephault = dephault
        self.extra = extra or {}
        self.addr = 0          # guest PF_ParamDef* once materialised

    @property
    def type_name(self):
        return PF_PARAM_TYPE.get(self.param_type, f"TYPE_{self.param_type}")

    def __repr__(self):
        return (f"<GuestParam {self.name!r} {self.type_name} "
                f"id={self.param_id} value={self.value!r}>")


def parse_param_def(mem, addr):
    """Read a PF_ParamDef the plug-in built (PARAMS_SETUP add_param)."""
    name = mem.read(addr + PARAM_HEAD["name"], 32).split(b"\0")[0]
    p = GuestParam(
        name=name.decode("utf-8", "replace"),
        param_type=_r(mem, addr + PARAM_HEAD["param_type"], "<i"),
        param_id=_r(mem, addr + PARAM_HEAD["uu_id"], "<i"),
        flags=_r(mem, addr + PARAM_HEAD["flags"], "<i"),
        ui_flags=_r(mem, addr + PARAM_HEAD["ui_flags"], "<i"),
    )
    u = addr + PARAM_U_OFFSET
    t = p.type_name
    if t == "FLOAT_SLIDER":
        p.value = _r(mem, u + U_FLOAT_SLIDER["value"], "<d")
        p.dephault = _r(mem, u + U_FLOAT_SLIDER["dephault"], "<f")
        p.extra = {k: _r(mem, u + U_FLOAT_SLIDER[k], "<f") for k in
                   ("valid_min", "valid_max", "slider_min", "slider_max")}
        p.extra["precision"] = _r(mem, u + U_FLOAT_SLIDER["precision"], "<i")
    elif t in ("SLIDER", "FIXED"):
        lay = U_SLIDER if t == "SLIDER" else U_FIXED_SLIDER
        p.value = _r(mem, u + lay["value"], "<i")
        p.dephault = _r(mem, u + lay["dephault"], "<i")
        p.extra = {k: _r(mem, u + lay[k], "<i") for k in
                   ("valid_min", "valid_max", "slider_min", "slider_max")}
    elif t == "CHECKBOX":
        p.value = bool(mem.read(u + U_CHECKBOX["value"], 1)[0])
        p.dephault = bool(mem.read(u + U_CHECKBOX["dephault"], 1)[0])
    elif t == "POPUP":
        p.value = _r(mem, u + U_POPUP["value"], "<i")
        p.dephault = _r(mem, u + U_POPUP["dephault"], "<h")
        names_p = _r(mem, u + U_POPUP["namesP"], "<Q")
        p.extra["num_choices"] = _r(mem, u + U_POPUP["num_choices"], "<h")
        if names_p:
            raw = mem.read(names_p, 512).split(b"\0")[0]
            p.extra["names"] = raw.decode("utf-8", "replace")
    elif t == "COLOR":
        p.value = tuple(mem.read(u + U_COLOR["value"], 4))
        p.dephault = tuple(mem.read(u + U_COLOR["dephault"], 4))
    elif t == "POINT":
        p.value = (_r(mem, u + U_POINT["value_x"], "<i") / 65536.0,
                   _r(mem, u + U_POINT["value_y"], "<i") / 65536.0)
    elif t == "ANGLE":
        p.value = _r(mem, u + U_ANGLE["value"], "<i") / 65536.0
        p.dephault = _r(mem, u + U_ANGLE["dephault"], "<i") / 65536.0
    elif t == "BUTTON":
        label_p = _r(mem, u + U_BUTTON["labelP"], "<Q")
        if label_p:
            raw = mem.read(label_p, 128).split(b"\0")[0]
            p.extra["button_label"] = raw.decode("utf-8", "replace")
    elif t == "LAYER":
        p.extra["dephault"] = _r(mem, u + LAYER_DEF[0]["dephault"], "<i")
    if p.value is None and p.dephault is not None:
        p.value = p.dephault
    return p


def write_param_def(mem, addr, p: GuestParam):
    """Materialise a GuestParam as a guest PF_ParamDef (zeroed first)."""
    mem.write(addr, bytes(PARAM_DEF_SIZE))
    _w(mem, addr + PARAM_HEAD["uu_id"], "<i", p.param_id)
    _w(mem, addr + PARAM_HEAD["ui_flags"], "<i", p.ui_flags)
    _w(mem, addr + PARAM_HEAD["param_type"], "<i", p.param_type)
    raw = p.name.encode("utf-8", "replace")[:31]
    mem.write(addr + PARAM_HEAD["name"], raw + b"\0")
    _w(mem, addr + PARAM_HEAD["flags"], "<i", p.flags)
    u = addr + PARAM_U_OFFSET
    t = p.type_name
    v = p.dephault if p.value is None else p.value
    if t == "FLOAT_SLIDER" and v is not None:
        _w(mem, u + U_FLOAT_SLIDER["value"], "<d", float(v))
        _w(mem, u + U_FLOAT_SLIDER["dephault"], "<f",
           float(p.dephault if p.dephault is not None else v))
        for k in ("valid_min", "valid_max", "slider_min", "slider_max"):
            if k in p.extra:
                _w(mem, u + U_FLOAT_SLIDER[k], "<f", float(p.extra[k]))
    elif t in ("SLIDER", "FIXED") and v is not None:
        lay = U_SLIDER if t == "SLIDER" else U_FIXED_SLIDER
        _w(mem, u + lay["value"], "<i", int(v))
        _w(mem, u + lay["dephault"], "<i",
           int(p.dephault if p.dephault is not None else v))
        for k in ("valid_min", "valid_max", "slider_min", "slider_max"):
            if k in p.extra:
                _w(mem, u + lay[k], "<i", int(p.extra[k]))
    elif t == "CHECKBOX":
        mem.write(u + U_CHECKBOX["value"], bytes([1 if v else 0]))
        mem.write(u + U_CHECKBOX["dephault"],
                  bytes([1 if p.dephault else 0]))
    elif t == "POPUP" and v is not None:
        _w(mem, u + U_POPUP["value"], "<i", int(v))
        _w(mem, u + U_POPUP["dephault"], "<h",
           int(p.dephault if p.dephault is not None else v))
        _w(mem, u + U_POPUP["num_choices"], "<h",
           int(p.extra.get("num_choices", 0)))
    elif t == "COLOR" and v is not None:
        mem.write(u + U_COLOR["value"], bytes(v)[:4].ljust(4, b"\0"))
        d = p.dephault if p.dephault is not None else v
        mem.write(u + U_COLOR["dephault"], bytes(d)[:4].ljust(4, b"\0"))
    elif t == "BUTTON":
        # labelP points into the union tail, where the label text
        # itself is stored (host-materialised defs own no other
        # guest allocation for it).
        label = str(p.extra.get("button_label", "")).encode(
            "utf-8", "replace")[:96]
        text_addr = u + 16
        mem.write(text_addr, label + b"\0")
        _w(mem, u + U_BUTTON["labelP"], "<Q", text_addr)
    elif t == "POINT" and v is not None:
        _w(mem, u + U_POINT["value_x"], "<i", int(v[0] * 65536))
        _w(mem, u + U_POINT["value_y"], "<i", int(v[1] * 65536))
    elif t == "ANGLE" and v is not None:
        _w(mem, u + U_ANGLE["value"], "<i", int(float(v) * 65536))
    p.addr = addr
    return addr


def write_layer_def(mem, addr, data_ptr, width, height, rowbytes,
                    world_flags=0, origin=(0, 0)):
    mem.write(addr, bytes(LAYER_DEF[1]))
    o = LAYER_DEF[0]
    _w(mem, addr + o["world_flags"], "<i", world_flags)
    _w(mem, addr + o["data"], "<Q", data_ptr)
    _w(mem, addr + o["rowbytes"], "<i", rowbytes)
    _w(mem, addr + o["width"], "<i", width)
    _w(mem, addr + o["height"], "<i", height)
    ext = addr + o["extent_hint"]
    _w(mem, ext + 0, "<i", 0)
    _w(mem, ext + 4, "<i", 0)
    _w(mem, ext + 8, "<i", width)
    _w(mem, ext + 12, "<i", height)
    _w(mem, addr + o["pix_aspect_ratio"], "<i", 1)
    _w(mem, addr + o["pix_aspect_ratio"] + 4, "<i", 1)
    _w(mem, addr + o["origin_x"], "<i", origin[0])
    _w(mem, addr + o["origin_y"], "<i", origin[1])
    return addr
