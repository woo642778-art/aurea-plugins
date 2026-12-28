"""AE SDK host emulation (protocol level, pure stdlib).

This is an original, clean-room *protocol* model of the After Effects
effect-plugin calling convention: PF_Cmd selectors, PF_InData/PF_OutData,
PF_ParamDef collection and the core function suites, as Python objects.

It does NOT load or execute native .aex/.plugin binaries, and it is not
byte-compatible with Adobe's PF_InData layout (that requires the licensed
SDK headers).  Enum ordering follows the publicly documented selector
order; treat numeric values as modelled, to be confirmed against the
licensed SDK before any ABI-level work.
"""
from __future__ import annotations

import copy
from array import array
from dataclasses import dataclass, field
from enum import IntEnum, IntFlag
from typing import Any, Callable, Optional


class PF_Err(IntEnum):
    NONE = 0
    OUT_OF_MEMORY = 4
    INTERNAL_STRUCT_DAMAGED = 512
    INVALID_INDEX = 513
    UNRECOGNIZED_PARAM_TYPE = 514
    INVALID_CALLBACK = 515
    BAD_CALLBACK_PARAM = 516


class PF_Cmd(IntEnum):
    ABOUT = 0
    GLOBAL_SETUP = 1
    UNUSED_0 = 2
    GLOBAL_SETDOWN = 3
    PARAMS_SETUP = 4          # SDK spelling: PF_Cmd_PARAMS_SETUP / PARAM_SETUP
    SEQUENCE_SETUP = 5
    SEQUENCE_RESETUP = 6
    SEQUENCE_FLATTEN = 7
    SEQUENCE_SETDOWN = 8
    DO_DIALOG = 9
    FRAME_SETUP = 10
    RENDER = 11
    FRAME_SETDOWN = 12
    USER_CHANGED_PARAM = 13
    UPDATE_PARAMS_UI = 14
    EVENT = 15
    GET_EXTERNAL_DEPENDENCIES = 16
    COMPLETELY_GENERAL = 17
    QUERY_DYNAMIC_FLAGS = 18
    AUDIO_RENDER = 19
    AUDIO_SETUP = 20
    AUDIO_SETDOWN = 21
    ARBITRARY_CALLBACK = 22
    SMART_PRE_RENDER = 23
    SMART_RENDER = 24
    GET_FLATTENED_SEQUENCE_DATA = 25
    # GPU selectors (AE 16.0+), values verified 2026-12-29 against the
    # public after-effects-sys bindings: 31/32/33, not 26/27/28.
    SMART_RENDER_GPU = 31
    GPU_DEVICE_SETUP = 32
    GPU_DEVICE_SETDOWN = 33


class PF_GPU_Framework(IntEnum):
    """Framework offered to the guest; this host always offers NONE,
    so a GPU-capable guest takes its CPU path (see AEHost docstring
    on gpu_fallback_report)."""
    NONE = 0
    OPENCL = 1
    METAL = 2
    CUDA = 3
    DIRECTX = 4


class PF_OutFlag(IntFlag):
    NONE = 0
    KEEP_RESOURCE_OPEN = 1 << 0
    WIDE_TIME_INPUT = 1 << 1
    NON_PARAM_VARY = 1 << 2
    RESERVED1 = 1 << 3
    SEQUENCE_DATA_NEEDS_FLATTENING = 1 << 4
    I_DO_DIALOG = 1 << 5
    USE_OUTPUT_EXTENT = 1 << 6
    SEND_UPDATE_PARAMS_UI = 1 << 7
    AUDIO_EFFECT_TOO = 1 << 8
    I_SHUTTER_ANGLE = 1 << 9
    I_USE_SHUTTER_ANGLE = 1 << 10
    I_AM_OBSOLETE = 1 << 11
    PIX_INDEPENDENT = 1 << 12
    DEEP_COLOR_AWARE = 1 << 13
    SEND_PARAMS_UPDATE = 1 << 14
    FORCE_RERENDER = 1 << 15
    PIIP = 1 << 16


class PF_OutFlag2(IntFlag):
    # Bit values verified 2026-12-29 against the public
    # after-effects-sys bindings (docs.rs bindgen output); earlier
    # revisions modelled SUPPORTS_SMART_RENDER/FLOAT_COLOR_AWARE/
    # SUPPORTS_THREADED_RENDERING at 1<<4/1<<5/1<<6, which do not
    # match real guests (measured Flinch flags2=0xa001408 has bits
    # 10/12/25/27 = SMART_RENDER/FLOAT/GPU_RENDER_F32/THREADED).
    NONE = 0
    SUPPORTS_QUERY_DYNAMIC_FLAGS = 1
    SUPPORTS_SMART_RENDER = 1 << 10
    FLOAT_COLOR_AWARE = 1 << 12
    SUPPORTS_GPU_RENDER_F32 = 1 << 25
    SUPPORTS_THREADED_RENDERING = 1 << 27
    SUPPORTS_DIRECTX_RENDERING = 1 << 29


class PF_ParamType(IntEnum):
    LAYER = 0
    SLIDER = 1
    FIXED = 2
    ANGLE = 3
    CHECKBOX = 4
    COLOR = 5
    POINT = 6
    POPUP = 7
    CUSTOM = 8
    NO_DATA = 9
    FLOAT_SLIDER = 10
    ARBITRARY_DATA = 11
    PATH = 12
    GROUP_START = 13
    GROUP_END = 14
    BUTTON = 15
    RESERVED = 16
    POINT_3D = 17


class PF_ParamFlag(IntFlag):
    NONE = 0
    SUPERVISE = 1 << 0
    CANNOT_TIME_VARY = 1 << 1
    CANNOT_INTERP = 1 << 2
    COLLAPSE_TWIRLY = 1 << 3
    USE_VALUE_FOR_OLD_PROJECTS = 1 << 4
    LAYER_PARAM_IS_TRACKMATTE = 1 << 5
    EXCLUDE_FROM_HAVE_INPUTS_CHANGED = 1 << 6
    SKIP_REVEAL_WHEN_UNHIDDEN = 1 << 7


def PF_VERSION(major, minor, bug, stage, build):
    """Model of the SDK PF_VERSION packing (major<<19 | minor<<15 | ...)."""
    return (major << 19) | (minor << 15) | (bug << 11) | (stage << 9) | build


# ---------------------------------------------------------------- pixels
@dataclass
class PF_EffectWorld:
    """Float ARGB pixel buffer (channel order A,R,G,B per pixel)."""
    width: int
    height: int
    data: array = field(default=None)  # array('f'), len == w*h*4
    origin_x: int = 0
    origin_y: int = 0

    def __post_init__(self):
        if self.data is None:
            self.data = array("f", [0.0]) * (self.width * self.height * 4)
        assert len(self.data) == self.width * self.height * 4

    @property
    def rowbytes(self):
        return self.width * 4 * 4

    def get_pixel(self, x, y):
        i = (y * self.width + x) * 4
        return tuple(self.data[i:i + 4])          # (a, r, g, b)

    def set_pixel(self, x, y, argb):
        i = (y * self.width + x) * 4
        self.data[i:i + 4] = array("f", argb)

    @classmethod
    def from_pixels(cls, width, height, pixels):
        w = cls(width, height)
        for idx, p in enumerate(pixels):
            w.set_pixel(idx % width, idx // width, p)
        return w

    def copy(self):
        return PF_EffectWorld(self.width, self.height, array("f", self.data),
                              self.origin_x, self.origin_y)


# ---------------------------------------------------------------- params
@dataclass
class PF_ParamDef:
    name: str = ""
    param_type: PF_ParamType = PF_ParamType.NO_DATA
    flags: PF_ParamFlag = PF_ParamFlag.NONE
    ui_flags: int = 0
    ui_width: int = 0
    ui_height: int = 0
    param_id: int = 0                # uu.id in the SDK
    value: Any = None                # current value (u.<x>.value)
    dephault: Any = None             # SDK spelling of "default"
    valid_min: Any = None
    valid_max: Any = None
    slider_min: Any = None
    slider_max: Any = None
    precision: int = 0
    display_flags: int = 0
    # type-specific extras
    popup_names: tuple = ()          # POPUP: choice labels, value is 1-based
    layer_world: Optional[PF_EffectWorld] = None   # LAYER: u.ld
    custom_data: Any = None          # CUSTOM / ARBITRARY_DATA payload

    def clamped_value(self):
        v = self.value
        if isinstance(v, (int, float)) and self.valid_min is not None:
            v = max(self.valid_min, min(self.valid_max, v))
        return v


# ---------------------------------------------------------------- suites
class HandleSuite:
    """Model of PF_HandleSuite: opaque handles to byte buffers/objects."""
    def __init__(self):
        self._store = {}
        self._next = 1

    def new_handle(self, size_or_obj):
        h = self._next; self._next += 1
        self._store[h] = (bytearray(size_or_obj) if isinstance(size_or_obj, int)
                          else size_or_obj)
        return h

    def lock_handle(self, h):
        return self._store[h]

    def unlock_handle(self, h):
        return None

    def dispose_handle(self, h):
        self._store.pop(h, None)

    def handle_size(self, h):
        v = self._store[h]
        return len(v) if isinstance(v, (bytes, bytearray)) else 0


class ParamUtilsSuite:
    """PF_AddParam collection, active only during PARAMS_SETUP."""
    def __init__(self, host):
        self._host = host

    def PF_AddParam(self, in_data, index, param_def):
        if not self._host._collecting_params:
            raise RuntimeError("PF_AddParam called outside PARAMS_SETUP")
        if not isinstance(param_def.param_type, PF_ParamType):
            return PF_Err.UNRECOGNIZED_PARAM_TYPE
        if index != -1 and index != len(self._host.params):
            return PF_Err.INVALID_INDEX
        d = copy.deepcopy(param_def)
        if d.value is None:
            d.value = copy.deepcopy(d.dephault)
        self._host.params.append(d)
        return PF_Err.NONE

    # convenience builders mirroring PF_ADD_* macros
    def _add(self, in_data, d):
        return self.PF_AddParam(in_data, -1, d)

    def add_float_slider(self, in_data, name, vmin, vmax, smin, smax,
                         default, precision=2, param_id=0, flags=PF_ParamFlag.NONE):
        return self._add(in_data, PF_ParamDef(
            name=name, param_type=PF_ParamType.FLOAT_SLIDER, param_id=param_id,
            flags=flags, valid_min=vmin, valid_max=vmax, slider_min=smin,
            slider_max=smax, dephault=default, precision=precision))

    def add_slider(self, in_data, name, vmin, vmax, smin, smax, default,
                   param_id=0):
        return self._add(in_data, PF_ParamDef(
            name=name, param_type=PF_ParamType.SLIDER, param_id=param_id,
            valid_min=vmin, valid_max=vmax, slider_min=smin, slider_max=smax,
            dephault=default))

    def add_checkbox(self, in_data, name, default=False, param_id=0,
                     flags=PF_ParamFlag.NONE):
        return self._add(in_data, PF_ParamDef(
            name=name, param_type=PF_ParamType.CHECKBOX, param_id=param_id,
            flags=flags, dephault=bool(default)))

    def add_popup(self, in_data, name, choices, default=1, param_id=0):
        return self._add(in_data, PF_ParamDef(
            name=name, param_type=PF_ParamType.POPUP, param_id=param_id,
            popup_names=tuple(choices), valid_min=1, valid_max=len(choices),
            dephault=default))

    def add_angle(self, in_data, name, default=0.0, param_id=0):
        return self._add(in_data, PF_ParamDef(
            name=name, param_type=PF_ParamType.ANGLE, param_id=param_id,
            dephault=float(default)))

    def add_color(self, in_data, name, default=(1.0, 1.0, 1.0, 1.0), param_id=0):
        return self._add(in_data, PF_ParamDef(
            name=name, param_type=PF_ParamType.COLOR, param_id=param_id,
            dephault=tuple(default)))

    def add_point(self, in_data, name, default=(0.0, 0.0), param_id=0):
        return self._add(in_data, PF_ParamDef(
            name=name, param_type=PF_ParamType.POINT, param_id=param_id,
            dephault=tuple(default)))

    def add_layer(self, in_data, name, param_id=0):
        return self._add(in_data, PF_ParamDef(
            name=name, param_type=PF_ParamType.LAYER, param_id=param_id))

    def add_custom(self, in_data, name, param_id=0, payload=None):
        return self._add(in_data, PF_ParamDef(
            name=name, param_type=PF_ParamType.CUSTOM, param_id=param_id,
            custom_data=payload))


class IterateSuite:
    """Model of PF_IterateSuite (iterate over input/output pixel pairs)."""
    def iterate(self, in_data, progress_base, progress_final, src, area,
                refcon, pixel_fn, dst):
        x0, y0, x1, y1 = area or (0, 0, dst.width, dst.height)
        for y in range(y0, y1):
            for x in range(x0, x1):
                out = pixel_fn(refcon, x, y, src.get_pixel(x, y))
                if out is not None:
                    dst.set_pixel(x, y, out)
        return PF_Err.NONE


class WorldSuite:
    """Model of PF_WorldSuite."""
    def new_world(self, width, height, clear=True):
        return PF_EffectWorld(width, height)

    def dispose_world(self, world):
        return PF_Err.NONE

    def copy(self, src, dst, src_rect=None, dst_rect=None):
        x0, y0, x1, y1 = src_rect or (0, 0, src.width, src.height)
        dx, dy = (dst_rect or (0, 0, 0, 0))[:2]
        for y in range(y0, y1):
            for x in range(x0, x1):
                dst.set_pixel(dx + x - x0, dy + y - y0, src.get_pixel(x, y))
        return PF_Err.NONE

    def fill(self, world, argb):
        for y in range(world.height):
            for x in range(world.width):
                world.set_pixel(x, y, argb)
        return PF_Err.NONE

    def get_pixel_data32(self, world):
        return world.data


class SuiteHelper:
    """AEFX_SuiteHelper concept: acquire/release suites by name+version."""
    def __init__(self, host):
        self._registry = {
            ("PF Param Utils Suite", 3): host.param_utils,
            ("PF Handle Suite", 1): host.handle_suite,
            ("PF Iterate Suite", 1): host.iterate_suite,
            ("PF World Suite", 1): host.world_suite,
        }
        self._acquired = []

    def acquire_suite(self, name, version):
        suite = self._registry.get((name, version))
        if suite is None:  # fall back to any version of that suite
            for (n, _v), s in self._registry.items():
                if n == name:
                    suite = s
                    break
        if suite is None:
            raise KeyError(f"suite not available: {name} v{version}")
        self._acquired.append((name, version))
        return suite

    def release_suite(self, name, version):
        if (name, version) in self._acquired:
            self._acquired.remove((name, version))


@dataclass
class _Utils:
    """in_data->utils callbacks (subset)."""
    param_utils: ParamUtilsSuite
    handle_suite: HandleSuite
    iterate_suite: IterateSuite
    world_suite: WorldSuite


# ---------------------------------------------------------------- in/out
@dataclass
class PF_InData:
    version: tuple = (13, 0)          # (major, minor) of host API
    serial_num: int = 0
    appl_id: str = "AEfx"
    effect_ref: Any = None
    quality: int = 1                  # 0=lo, 1=hi
    shutter_angle: int = 0
    width: int = 0
    height: int = 0
    extent_hint: tuple = (0, 0, 0, 0)
    output_origin_x: int = 0
    output_origin_y: int = 0
    downsample_x: tuple = (1, 1)
    downsample_y: tuple = (1, 1)
    pixel_aspect_ratio: tuple = (1, 1)
    field: int = 0
    pre_effect_source_origin: tuple = (0, 0)
    dest_origin: tuple = (0, 0)
    frame_rate: float = 30.0
    current_time: int = 0
    time_step: int = 1
    total_time: int = 0
    local_time_step: int = 1
    time_scale: int = 30
    in_flags: int = 0
    global_data: Any = None
    sequence_data: Any = None
    frame_data: Any = None
    start_sampL: int = 0
    dur_sampL: int = 0
    total_sampL: int = 0
    effects_sample_rate: float = 48000.0
    shutter_phase: float = 0.0
    utils: Optional[_Utils] = None
    suite_helper: Optional[SuiteHelper] = None
    # SmartFX-ish extras (modelled, not ABI)
    pre_render_data: Any = None
    output_request: Any = None
    # GPU (AE 16.0+): what_gpu/gpu_data/device_index as in
    # PF_PreRenderInput/PF_SmartRenderInput.  This host has no GPU
    # device to offer, so these stay NONE/None/0 and the guest is
    # driven on its CPU path -- the documented fallback when a
    # device is rejected / no GPU_RENDER_POSSIBLE handshake happens.
    what_gpu: PF_GPU_Framework = PF_GPU_Framework.NONE
    gpu_data: Any = None
    device_index: int = 0


@dataclass
class PF_OutData:
    my_version: int = 0
    name: str = ""
    global_data: Any = None
    num_params: int = 0
    sequence_data: Any = None
    frame_data: Any = None
    buffer: Any = None
    return_msg: str = ""
    out_flags: PF_OutFlag = PF_OutFlag.NONE
    width: int = 0
    height: int = 0
    origin: tuple = (0, 0)
    out_flags2: PF_OutFlag2 = PF_OutFlag2.NONE


class HostStateError(RuntimeError):
    pass


# legal transitions: state -> {cmd: next_state}
_TRANSITIONS = {
    "unloaded": {PF_Cmd.ABOUT: "unloaded", PF_Cmd.GLOBAL_SETUP: "global"},
    "global": {
        PF_Cmd.ABOUT: "global", PF_Cmd.PARAMS_SETUP: "params",
        PF_Cmd.QUERY_DYNAMIC_FLAGS: "global",
        PF_Cmd.GLOBAL_SETDOWN: "unloaded",
    },
    "params": {
        PF_Cmd.ABOUT: "params", PF_Cmd.SEQUENCE_SETUP: "sequence",
        PF_Cmd.QUERY_DYNAMIC_FLAGS: "params",
        PF_Cmd.USER_CHANGED_PARAM: "params",
        PF_Cmd.UPDATE_PARAMS_UI: "params",
        PF_Cmd.GLOBAL_SETDOWN: "unloaded",
    },
    "sequence": {
        PF_Cmd.FRAME_SETUP: "frame", PF_Cmd.QUERY_DYNAMIC_FLAGS: "sequence",
        PF_Cmd.USER_CHANGED_PARAM: "sequence",
        PF_Cmd.UPDATE_PARAMS_UI: "sequence",
        PF_Cmd.SEQUENCE_RESETUP: "sequence",
        PF_Cmd.SEQUENCE_FLATTEN: "sequence",
        PF_Cmd.SEQUENCE_SETDOWN: "params",
    },
    "frame": {
        PF_Cmd.RENDER: "rendered", PF_Cmd.SMART_PRE_RENDER: "frame",
        PF_Cmd.SMART_RENDER: "rendered",
        PF_Cmd.FRAME_SETDOWN: "sequence",
    },
    "rendered": {PF_Cmd.FRAME_SETDOWN: "sequence"},
}

PluginFn = Callable[[PF_Cmd, PF_InData, PF_OutData, list,
                     Optional[PF_EffectWorld], Any], PF_Err]


class AEHost:
    """Drives one effect plugin through the PF_Cmd lifecycle."""

    def __init__(self, plugin: PluginFn, width=0, height=0):
        self.plugin = plugin
        self.state = "unloaded"
        self.params: list[PF_ParamDef] = []   # params[0] = input layer
        self.in_data = PF_InData(width=width, height=height,
                                 extent_hint=(0, 0, width, height))
        self.out_data = PF_OutData()
        self.handle_suite = HandleSuite()
        self.param_utils = ParamUtilsSuite(self)
        self.iterate_suite = IterateSuite()
        self.world_suite = WorldSuite()
        self.suite_helper = SuiteHelper(self)
        self.in_data.utils = _Utils(self.param_utils, self.handle_suite,
                                    self.iterate_suite, self.world_suite)
        self.in_data.suite_helper = self.suite_helper
        self._collecting_params = False
        self.call_log: list[PF_Cmd] = []

    # -- GPU fallback contract ------------------------------------------
    GPU_CMDS = (PF_Cmd.GPU_DEVICE_SETUP, PF_Cmd.GPU_DEVICE_SETDOWN,
                PF_Cmd.SMART_RENDER_GPU)

    def gpu_fallback_report(self):
        """Explicit CPU-fallback contract for GPU-capable guests.

        Per the public SDK guide, GPU rendering needs a three-stage
        handshake: SUPPORTS_GPU_RENDER_F32 in GLOBAL_SETUP/PiPL, the
        guest accepting a framework in GPU_DEVICE_SETUP, and
        GPU_RENDER_POSSIBLE in every SMART_PRE_RENDER.  This host
        offers no device (what_gpu=NONE), never sends the GPU
        selectors, and drives SMART_RENDER/RENDER on CPU instead --
        the same outcome as AE when the guest rejects the device.
        Actual kernel execution would require handing the guest a
        real CUDA/OpenCL/Metal/DirectX device+context+queue and
        GPU-resident worlds (PF_GPUDeviceSuite); the guest binary
        runs in an interpreter with no such device, so it is not
        faked here."""
        flags2 = int(self.out_data.out_flags2)
        return {
            "declared_gpu_render_f32": bool(
                flags2 & PF_OutFlag2.SUPPORTS_GPU_RENDER_F32),
            "declared_directx": bool(
                flags2 & PF_OutFlag2.SUPPORTS_DIRECTX_RENDERING),
            "offered_framework": self.in_data.what_gpu.name,
            "gpu_selectors_sent": [c.name for c in self.call_log
                                   if c in self.GPU_CMDS],
            "render_path": "cpu",
        }

    # -- low level -----------------------------------------------------
    def send(self, cmd, output=None, extra=None):
        if cmd in self.GPU_CMDS:
            raise HostStateError(
                f"{cmd.name}: this host offers no GPU device "
                "(what_gpu=NONE); GPU selectors are never sent and "
                "the guest renders on CPU")
        allowed = _TRANSITIONS[self.state]
        if cmd not in allowed:
            raise HostStateError(
                f"{cmd.name} not legal in state {self.state!r} "
                f"(allowed: {[c.name for c in allowed]})")
        # hand plugin its persistent data back, AE-style
        self.in_data.global_data = self.out_data.global_data
        self.in_data.sequence_data = self.out_data.sequence_data
        self.in_data.frame_data = self.out_data.frame_data
        if cmd == PF_Cmd.PARAMS_SETUP:
            # params[0] is always the input layer, supplied by the host
            self.params = [PF_ParamDef(name="Input", param_type=PF_ParamType.LAYER,
                                       param_id=0)]
            self._collecting_params = True
        try:
            err = self.plugin(cmd, self.in_data, self.out_data,
                              self.params, output, extra)
        finally:
            self._collecting_params = False
        self.call_log.append(cmd)
        if err not in (PF_Err.NONE, 0, None):
            raise RuntimeError(f"plugin returned {err} for {cmd.name}")
        if cmd == PF_Cmd.PARAMS_SETUP:
            if self.out_data.num_params not in (0, len(self.params)):
                raise RuntimeError(
                    f"out_data.num_params={self.out_data.num_params} but "
                    f"{len(self.params)} params collected")
            self.out_data.num_params = len(self.params)
        self.state = allowed[cmd]
        return err

    # -- convenience lifecycle -----------------------------------------
    def about(self):
        self.send(PF_Cmd.ABOUT)
        return self.out_data.return_msg

    def global_setup(self):
        self.send(PF_Cmd.GLOBAL_SETUP)
        return self.out_data

    def params_setup(self):
        self.send(PF_Cmd.PARAMS_SETUP)
        return self.params

    def sequence_setup(self):
        self.send(PF_Cmd.SEQUENCE_SETUP)

    def query_dynamic_flags(self):
        self.send(PF_Cmd.QUERY_DYNAMIC_FLAGS)
        return self.out_data.out_flags, self.out_data.out_flags2

    def set_param(self, index_or_name, value):
        for i, p in enumerate(self.params):
            if i == index_or_name or p.name == index_or_name:
                p.value = value
                return p
        raise KeyError(index_or_name)

    def render_frame(self, input_world: PF_EffectWorld) -> PF_EffectWorld:
        """FRAME_SETUP -> RENDER -> FRAME_SETDOWN on a float ARGB world."""
        if self.state == "params":
            self.sequence_setup()
        self.in_data.width, self.in_data.height = input_world.width, input_world.height
        self.params[0].layer_world = input_world
        self.params[0].value = input_world
        self.send(PF_Cmd.FRAME_SETUP)
        out_w = self.out_data.width or input_world.width
        out_h = self.out_data.height or input_world.height
        output = PF_EffectWorld(out_w, out_h)
        try:
            self.send(PF_Cmd.RENDER, output=output)
        finally:
            if self.state in ("rendered", "frame"):
                self.send(PF_Cmd.FRAME_SETDOWN, output=output)
        return output

    def shutdown(self):
        if self.state == "sequence":
            self.send(PF_Cmd.SEQUENCE_SETDOWN)
        if self.state in ("global", "params"):
            self.send(PF_Cmd.GLOBAL_SETDOWN)
