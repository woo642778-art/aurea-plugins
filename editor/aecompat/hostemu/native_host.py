"""Drive a native guest EffectMain through the PF_Cmd lifecycle.

The guest binary runs in the x86-64 interpreter (x86_min) loaded by
pe_runtime; this module owns the AE side: PF_InData/PF_OutData/
PF_ParamDef[]/PF_LayerDef in guest memory (pf_abi layouts), the
inter/utils callback tables and the SPBasicSuite suite registry.
Callbacks the plug-in makes into the host land on trampoline
addresses and execute as Python here; suite requests we cannot serve
are recorded in ``missing_suites`` instead of being faked.
"""
from __future__ import annotations

import math
import struct

import pf_abi
from pf_abi import GuestParam, PF_CMD, PF_ERR_NONE


def _signed(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >> 31 else v


def _w(mem, addr, fmt, value):
    mem.write(addr, struct.pack(fmt, value))


def _r(mem, addr, fmt):
    return struct.unpack(fmt, mem.read(addr, struct.calcsize(fmt)))[0]


def _cstr(mem, addr, limit=512):
    if not addr:
        return ""
    return mem.read(addr, limit).split(b"\0")[0].decode("utf-8", "replace")


class NativeAEHost:
    MAX_PARAMS = 512

    def __init__(self, runtime, effect_main_addr, width=0, height=0,
                 gpu_framework="NONE", gpu_device=None, appl="AE"):
        # Host application identity (PF_InData.appl_id): "AE"
        # ('FXTC') or "Premiere" ('PrMr').  Premiere hosting never
        # sends SmartFX selectors; the guest registers BGRA pixel
        # formats in GLOBAL_SETUP or gets ARGB-converted worlds
        # (premiere_render).  Set before global_setup().
        if appl not in pf_abi.PF_APPL_ID:
            raise ValueError(f"unknown appl {appl!r}")
        self.appl = appl
        self.global_out_flags = 0
        self.premiere_pixel_formats = []   # registered format values
        self.last_premiere_path = None     # "bgra-direct"/"argb-converted"
        self.custom_ui = None              # register_ui record dict
        self.swatches = []                 # PaintRect records
        self.checkout_times = []           # checkout_param times asked
        self._draw_refs = {}               # drawRef -> contextH
        self._surfaces = {}                # surface -> drawRef
        self._suite_world_formats = {}     # world addr -> format
        # GPU mode is opt-in.  Default "NONE" is the documented
        # CPU-fallback contract (test_gpu_fallback.py): no device
        # offered, GPU selectors never sent, GPU suite not served.
        # "OPENCL" offers an emulated device (gpu_device.py): the
        # guest's GPU_DEVICE_SETUP / kernel registration /
        # SMART_RENDER_GPU path really runs, dispatch executes the
        # documented OpenCL-C subset on the host CPU.  Offering
        # CUDA/Metal/DirectX would fake a device whose kernels we
        # cannot intercept, so those frameworks are refused here
        # rather than silently downgraded.
        if gpu_framework not in pf_abi.PF_GPU_FRAMEWORK:
            raise ValueError(f"unknown gpu_framework {gpu_framework!r}")
        if gpu_framework not in ("NONE", "OPENCL"):
            raise ValueError(
                f"gpu_framework={gpu_framework}: no emulated device "
                "for this framework (kernels are not interceptable "
                "here); offer OPENCL or NONE (CPU fallback)")
        self.gpu_framework = gpu_framework
        self.gpu_device = gpu_device
        if gpu_framework == "OPENCL":
            if self.gpu_device is None:
                import gpu_device as _gd
                self.gpu_device = _gd.EmulatedOpenCLDevice()
            if not self.gpu_device.imports_installed:
                self.gpu_device.install(runtime)
        self.gpu_setup_done = False
        self.gpu_accepted = False
        self.gpu_data = 0
        self.gpu_worlds = {}        # world addr -> record dict
        self.gpu_world_pixel_formats = []
        self.last_render_path = "cpu"
        self.rt = runtime
        self.mem = runtime.mem
        self.effect_main = effect_main_addr
        self.width, self.height = width, height
        self.current_time = 0
        self.smart_checkouts = {}
        self.params = [GuestParam("Input", 0, 0)]     # params[0] layer
        self.collecting = False
        self.call_log = []
        self.missing_suites = []
        # GPU fallback contract state (see gpu_fallback_report): this
        # host offers no GPU device, ever.  Declared capability is
        # recorded from GLOBAL_SETUP flags2; per-frame
        # GPU_RENDER_POSSIBLE claims and GPU-suite requests are
        # recorded, not honoured with a fake device.
        self.gpu_declared_f32 = False
        self.gpu_declared_directx = False
        self.gpu_render_possible_claims = 0
        self.gpu_suite_requests = []
        self.suite_calls = []
        self.utils_calls = []
        self.handles = {}          # handle addr -> [data addr, size]
        self.global_data = 0
        self.sequence_data = 0
        self.frame_data = 0
        self.out = {}
        self._alloc_structures()
        self._build_callbacks()

    # ---------------------------------------------------------- memory
    def _alloc_structures(self):
        rt = self.rt
        self.in_addr = rt.alloc(1024, 16)
        self.out_addr = rt.alloc(1024, 16)
        self.params_addr = rt.alloc(8 * self.MAX_PARAMS, 16)
        self.output_addr = rt.alloc(pf_abi.LAYER_DEF[1] + 64, 16)
        self.effect_ref = rt.alloc(64, 16)
        for p in self.params:
            p.addr = rt.alloc(pf_abi.PARAM_DEF_SIZE + 64, 16)

    def _table(self, entries):
        """entries: list of callables(cpu) or None -> guest fn-ptr table."""
        addr = self.rt.alloc(8 * max(len(entries), 1), 16)
        for i, fn in enumerate(entries):
            if fn is None:
                continue
            tramp = self.rt.register_host(f"host_cb_{addr:x}_{i}", fn)
            _w(self.mem, addr + 8 * i, "<Q", tramp)
        return addr

    def _stub(self, label, ret=0):
        def fn(cpu):
            self.suite_calls.append(label)
            cpu.set_return(ret)
        return fn

    # ------------------------------------------------------- callbacks
    def _build_callbacks(self):
        inter = {
            "checkout_param": self._cb_checkout_param,
            "checkin_param": self._stub("inter.checkin_param"),
            "add_param": self._cb_add_param,
            "abort": self._stub("inter.abort"),
            "progress": self._stub("inter.progress"),
            "register_ui": self._cb_register_ui,
            "checkout_layer_audio": self._stub(
                "inter.checkout_layer_audio", pf_abi.PF_ERR_BAD_CALLBACK_PARAM),
            "checkin_layer_audio": self._stub("inter.checkin_layer_audio"),
            "get_audio_data": self._stub(
                "inter.get_audio_data", pf_abi.PF_ERR_BAD_CALLBACK_PARAM),
        }
        entries = [inter[n] for n in pf_abi.INTER_FIELDS] + [None] * 13
        self.inter_addr = self._table(entries)
        # PF_UtilCallbacks: large fn-ptr table; entries are recording
        # stubs (return 0) until individually implemented.  Calls are
        # logged by index so usage by a binary is measurable.
        # Field order (AE_EffectCB.h): begin_sampling, subpixel_sample,
        # area_sample, get_batch_func_is_deprecated, end_sampling,
        # composite_rect, blend, convolve, copy, fill, gaussian_kernel,
        # iterate, premultiply, premultiply_color, new_world,
        # dispose_world, iterate_origin, iterate_lut, transfer_rect,
        # transform_world, host_new_handle, host_lock_handle,
        # host_unlock_handle, host_dispose_handle, get_callback_addr,
        # app, then the embedded PF_ANSICallbacks block at index 26
        # (atan, atan2, ceil, cos, exp, fabs, floor, fmod, hypot, log,
        # log10, pow, sin, sqrt, tan, sprintf, strcpy, asin, acos,
        # ansi_procs[1]), then colorCB and the rest.  A real guest
        # (MSX1PaletteQuantizer) writes its ABOUT text through
        # ansi.sprintf (index 41); with a stub it stayed empty.
        utils_entries = []
        for i in range(96):
            def make(i=i):
                def fn(cpu):
                    self.utils_calls.append(i)
                    cpu.set_return(0)
                return fn
            utils_entries.append(make())
        utils_entries[11] = self._utils_iterate8       # iterate
        utils_entries[16] = self._utils_iterate_origin8
        ansi_math = [math.atan, math.atan2, math.ceil, math.cos,
                     math.exp, math.fabs, math.floor, math.fmod,
                     math.hypot, math.log, math.log10, math.pow,
                     math.sin, math.sqrt, math.tan]
        for j, f in enumerate(ansi_math):
            utils_entries[26 + j] = self._utils_ansi_math(f, 26 + j)
        utils_entries[41] = self._utils_ansi_sprintf
        utils_entries[42] = self._utils_ansi_strcpy
        utils_entries[43] = self._utils_ansi_math(math.asin, 43)
        utils_entries[44] = self._utils_ansi_math(math.acos, 44)
        self.utils_addr = self._table(utils_entries)
        self.basic_suite_addr = self._table([
            self._cb_acquire_suite,
            self._stub("SPBasic.ReleaseSuite"),
            self._cb_is_equal,
            self._cb_allocate_block,
            self._cb_free_block,
            self._cb_reallocate_block,
            self._stub("SPBasic.Undefined", 1),
        ])
        self._suites = {}
        self._register_suites()

    def _cb_add_param(self, cpu):
        # PF_Err add_param(effect_ref, index, defP)
        index = _signed(cpu.arg(1))
        def_p = cpu.arg(2)
        if not self.collecting:
            cpu.set_return(pf_abi.PF_ERR_BAD_CALLBACK_PARAM)
            return
        p = pf_abi.parse_param_def(self.mem, def_p)
        if index == -1 or index == len(self.params):
            self.params.append(p)
        elif 0 < index < len(self.params):
            self.params.insert(index, p)
        else:
            cpu.set_return(pf_abi.PF_ERR_INVALID_INDEX)
            return
        p.addr = self.rt.alloc(pf_abi.PARAM_DEF_SIZE + 64, 16)
        cpu.set_return(PF_ERR_NONE)

    def _cb_register_ui(self, cpu):
        # register_ui(effect_ref, PF_CustomUIInfo*): opts the guest
        # into PF_Cmd_EVENT delivery for the named windows.  The
        # record is what send_event() gates on (ECW bit), not the
        # modelled CUSTOM_UI out-flag bit alone.
        ci = cpu.arg(1)
        if not ci:
            cpu.set_return(pf_abi.PF_ERR_BAD_CALLBACK_PARAM)
            return
        o = pf_abi.CUSTOM_UI_INFO[0]
        self.custom_ui = {
            k: _r(self.mem, ci + off, "<i") for k, off in o.items()}
        self.suite_calls.append("inter.register_ui")
        cpu.set_return(PF_ERR_NONE)

    def _cb_checkout_param(self, cpu):
        # checkout_param(effect_ref, index, time, step, scale, paramP)
        # Animated/keyframed values are not modelled: the current
        # value is returned whatever time was asked, and the asked
        # times are recorded so the gap is measurable.
        self.checkout_times.append(
            (_signed(cpu.arg(1)), _signed(cpu.arg(2)),
             _signed(cpu.arg(3)), cpu.arg(4)))
        index = _signed(cpu.arg(1))
        out_p = cpu.arg(5)
        if not (0 <= index < len(self.params)):
            cpu.set_return(pf_abi.PF_ERR_INVALID_INDEX)
            return
        src = self.params[index]
        pf_abi.write_param_def(self.mem, out_p, src)
        cpu.set_return(PF_ERR_NONE)

    def _cb_is_equal(self, cpu):
        a = _cstr(self.mem, cpu.arg(0))
        b = _cstr(self.mem, cpu.arg(1))
        cpu.set_return(1 if a == b else 0)

    def _cb_allocate_block(self, cpu):
        size = cpu.arg(0)
        out_pp = cpu.arg(1)
        addr = self.rt.alloc(max(size, 1), 16)
        _w(self.mem, out_pp, "<Q", addr)
        cpu.set_return(0)

    def _cb_free_block(self, cpu):
        self.rt.free(cpu.arg(0))
        cpu.set_return(0)

    def _cb_reallocate_block(self, cpu):
        old, size, out_pp = cpu.arg(0), cpu.arg(1), cpu.arg(2)
        addr = self.rt.alloc(max(size, 1), 16)
        if old:
            self.mem.write(addr, self.mem.read(old, min(size, 1 << 20)))
            self.rt.free(old)
        _w(self.mem, out_pp, "<Q", addr)
        cpu.set_return(0)

    def _cb_acquire_suite(self, cpu):
        # SPErr AcquireSuite(const char* name, long version, const void** suite)
        name = _cstr(self.mem, cpu.arg(0))
        version = _signed(cpu.arg(1))
        out_pp = cpu.arg(2)
        table = self._suites.get((name, version))
        if table is None:      # any version of that suite name
            for (n, _v), t in self._suites.items():
                if n == name:
                    table = t
                    break
        if name == pf_abi.PF_GPU_DEVICE_SUITE[0]:
            self.gpu_suite_requests.append((name, version))
        if table is None:
            # In NONE mode the GPU suite is deliberately not
            # served: handing the guest CPU pointers as if they
            # were CUDA/OpenCL/Metal device memory would be a fake;
            # it must fall back to CPU.  With an emulated OPENCL
            # device offered the suite is registered above.
            self.missing_suites.append((name, version))
            _w(self.mem, out_pp, "<Q", 0)
            cpu.set_return(1)          # kSPBadParameterError-ish
            return
        _w(self.mem, out_pp, "<Q", table)
        cpu.set_return(0)

    # ---------------------------------------------------------- suites
    def _register_suites(self):
        def reg(names_versions, entries):
            table = self._table(entries)
            for nv in names_versions:
                self._suites[nv] = table
            return table

        # PF Handle Suite: new/lock/unlock/dispose/get_size/resize
        reg([("PF Handle Suite", 1)], [
            self._suite_new_handle, self._suite_lock_handle,
            self._stub("Handle.unlock"), self._suite_dispose_handle,
            self._suite_handle_size, self._suite_resize_handle,
        ])
        # PF Param Utils Suite: recording stubs (add_param is inter)
        reg([("PF Param Utils Suite", 1), ("PF Param Utils Suite", 3)],
            [self._stub(f"ParamUtils[{i}]") for i in range(8)])
        # PF Iterate suites: entry 0 = iterate over worlds.
        # Suite name strings are case-sensitive and inconsistent
        # in the SDK: "PF Iterate8 Suite" (capital I) but
        # "PF iterate16 Suite" / "PF iterateFloat Suite"
        # (lowercase i).  The earlier invented names meant a
        # real guest (MSX1PaletteQuantizer, PF_Iterate8Suite2)
        # could not acquire the suite at all.  Legacy invented
        # names stay as aliases for our own samples.
        reg([("PF Iterate8 Suite", 1), ("PF Iterate8 Suite", 2),
             ("PF Iterate Suite", 1), ("PF Iterate Suite", 2)],
            [self._suite_iterate8] + [self._stub(f"Iterate[{i}]")
                                      for i in range(1, 6)])
        reg([("PF iterateFloat Suite", 1), ("PF iterateFloat Suite", 2),
             ("PF Iterate Float Suite", 1)],
            [self._suite_iterate_float] +
            [self._stub(f"IterateFloat[{i}]") for i in range(1, 4)])
        reg([("PF iterate16 Suite", 1), ("PF iterate16 Suite", 2),
             ("PF Iterate 16 Suite", 1), ("PF Iterate 16 Suite", 2)],
            [self._suite_iterate16] +
            [self._stub(f"Iterate16[{i}]") for i in range(1, 4)])
        # AEGP Memory Suite: new/free/lock/unlock/size/resize handle
        reg([("AEGP Memory Suite", 1)], [
            self._aegp_new_mem_handle, self._aegp_free_mem_handle,
            self._aegp_lock_mem_handle, self._stub("AEGPMemory.unlock"),
            self._aegp_mem_handle_size, self._aegp_resize_mem_handle,
            self._stub("AEGPMemory[6]"), self._stub("AEGPMemory[7]"),
        ])
        # AEGP Utility Suite: entry 0 = ReportInfo(plugin_id, info)
        reg([("AEGP Utility Suite", 1), ("AEGP Utility Suite", 5)],
            [self._aegp_report_info] +
            [self._stub(f"AEGPUtility[{i}]") for i in range(1, 8)])
        # PF World Suite v1: new_world/dispose_world only
        reg([("PF World Suite", 1)], [
            self._suite_new_world, self._suite_dispose_world,
        ])
        # PF World Suite v2: PF_NewWorld/PF_DisposeWorld/PF_GetPixelFormat
        reg([("PF World Suite", 2)], [
            self._suite_new_world2, self._suite_dispose_world,
            self._suite_get_pixel_format,
        ])
        # PF Pixel Data Suite: get_pixel_data8/16/float
        reg([("PF Pixel Data Suite", 1), ("PF Pixel Data Suite", 2)],
            [self._suite_pixel_data] * 3)
        # AEGP ANSI callbacks: sprintf/strcpy/strncpy/strcmp/strcat/...
        reg([("AEGP ANSICallbacks Suite", 1)], [
            self._suite_sprintf, self._suite_strcpy, self._suite_strncpy,
            self._suite_strcmp, self._suite_strcat,
            self._stub("ANSI[5]"), self._stub("ANSI[6]"),
        ])
        for name in ("PF Helper Suite", "PF Effect UI Suite",
                     "PF Path Data Suite",
                     "PF Path Query Suite", "PF Color Param Suite"):
            reg([(name, 1), (name, 2)],
                [self._stub(f"{name}[{i}]") for i in range(12)])
        # PF_PixelFormatSuite1 (Premiere): field order in pf_abi.
        # Registration is recorded verbatim; premiere_render hands
        # BGRA worlds only for a registered format and converts to
        # ARGB otherwise, as Premiere does.
        reg([pf_abi.PF_PIXEL_FORMAT_SUITE], [
            self._suite_add_pixel_format,
            self._suite_clear_pixel_formats,
            self._suite_new_world_of_format,
            self._suite_dispose_world,
            self._suite_get_pixel_format2,
            self._suite_pixel_format_black,
            self._suite_pixel_format_white,
            self._suite_convert_color_to_format,
        ])
        # PF_EffectCustomUISuite: entry 0 PF_GetDrawingReference;
        # the rest stays recording stubs.
        reg([pf_abi.PF_CUSTOM_UI_SUITE, ("PF Effect Custom UI Suite", 2)],
            [self._suite_get_drawing_reference] +
            [self._stub(f"CustomUI[{i}]") for i in range(1, 12)])
        # Modelled Drawbot suite (name/order unverified, pf_abi):
        # GetSurface + PaintRect recording rect/colour painted.
        reg([pf_abi.PF_DRAWBOT_SUITE], [
            self._suite_drawbot_get_surface,
            self._suite_drawbot_paint_rect,
        ])
        if self.gpu_framework != "NONE":
            # PF GPU Device Suite v1, 15 entries in public-binding
            # order (pf_abi.PF_GPU_DEVICE_SUITE_FIELDS).  Only
            # served when an emulated device is offered; in NONE
            # mode AcquireSuite fails and is recorded, as before.
            reg([pf_abi.PF_GPU_DEVICE_SUITE], [
                self._gpu_get_device_count,
                self._gpu_get_device_info,
                self._gpu_exclusive_access,
                self._gpu_exclusive_access,
                self._gpu_alloc_device_memory,
                self._gpu_free_device_memory,
                self._gpu_purge_memory,
                self._gpu_alloc_host_memory,
                self._gpu_free_host_memory,
                self._gpu_purge_memory,
                self._gpu_create_world,
                self._gpu_dispose_world,
                self._gpu_world_data,
                self._gpu_world_size,
                self._gpu_world_device_index,
            ])

    # GPU device suite (only when an emulated device is offered) -----
    def _gpu_get_device_count(self, cpu):
        if cpu.arg(1):
            _w(self.mem, cpu.arg(1), "<I", 1)
        cpu.set_return(PF_ERR_NONE)

    def _gpu_get_device_info(self, cpu):
        info_p = cpu.arg(2)
        if not info_p:
            cpu.set_return(pf_abi.PF_ERR_BAD_CALLBACK_PARAM)
            return
        o = pf_abi.GPU_DEVICE_INFO[0]
        self.mem.write(info_p, bytes(pf_abi.GPU_DEVICE_INFO[1]))
        _w(self.mem, info_p + o["device_framework"], "<i",
           pf_abi.PF_GPU_FRAMEWORK[self.gpu_framework])
        self.mem.write(info_p + o["compatibleB"], bytes([1]))
        dev = self.gpu_device
        for field, tok in (("platformPV", dev.platform),
                           ("devicePV", dev.device),
                           ("contextPV", dev.context),
                           ("command_queuePV", dev.queue)):
            _w(self.mem, info_p + o[field], "<Q", tok)
        cpu.set_return(PF_ERR_NONE)

    def _gpu_exclusive_access(self, cpu):
        # Full GPU plugins already hold exclusive access during
        # SMART_RENDER_GPU; explicit acquire/release is a no-op on
        # the single emulated device, recorded for measurement.
        self.suite_calls.append("GPUDevice.exclusive_access")
        cpu.set_return(PF_ERR_NONE)

    def _gpu_alloc_device_memory(self, cpu):
        size, out_pp = cpu.arg(2), cpu.arg(3)
        tok, code = self.gpu_device.create_buffer(size)
        if out_pp:
            _w(self.mem, out_pp, "<Q", tok)
        cpu.set_return(PF_ERR_NONE if code == 0
                       else pf_abi.PF_ERR_OUT_OF_MEMORY)

    def _gpu_free_device_memory(self, cpu):
        self.gpu_device.release(cpu.arg(2))
        cpu.set_return(PF_ERR_NONE)

    def _gpu_purge_memory(self, cpu):
        # Nothing is cached host-side to purge; report 0 honestly.
        if cpu.arg(3):
            _w(self.mem, cpu.arg(3), "<Q", 0)
        cpu.set_return(PF_ERR_NONE)

    def _gpu_alloc_host_memory(self, cpu):
        # Pinned host memory is guest-addressable CPU memory here.
        size, out_pp = cpu.arg(2), cpu.arg(3)
        addr = self.rt.alloc(max(size, 1), 16)
        if out_pp:
            _w(self.mem, out_pp, "<Q", addr)
        cpu.set_return(PF_ERR_NONE)

    def _gpu_free_host_memory(self, cpu):
        self.rt.free(cpu.arg(2))
        cpu.set_return(PF_ERR_NONE)

    def _gpu_create_world(self, cpu):
        # (effect_ref, device_index, width, height, par, field,
        #  pixel_format, clear, worldPP)
        width = _signed(cpu.arg(2))
        height = _signed(cpu.arg(3))
        pixel_format = cpu.arg(6) & 0xFFFFFFFF
        clear = cpu.arg(7) & 0xFF
        world_pp = cpu.arg(8)
        self.gpu_world_pixel_formats.append(pixel_format)
        if width <= 0 or height <= 0 or not world_pp:
            cpu.set_return(pf_abi.PF_ERR_BAD_CALLBACK_PARAM)
            return
        rowbytes = width * 16
        tok, code = self.gpu_device.create_buffer(rowbytes * height)
        if code != 0:
            cpu.set_return(pf_abi.PF_ERR_OUT_OF_MEMORY)
            return
        world = self.rt.alloc(pf_abi.LAYER_DEF[1] + 64, 16)
        # GPU world: data=NULL, metadata valid, BGRA128 lanes.
        pf_abi.write_layer_def(self.mem, world, 0, width, height,
                               rowbytes, world_flags=3)
        self.gpu_worlds[world] = {
            "mem": tok, "width": width, "height": height,
            "rowbytes": rowbytes, "owned": True}
        _w(self.mem, world_pp, "<Q", world)
        cpu.set_return(PF_ERR_NONE)

    def _gpu_dispose_world(self, cpu):
        world = cpu.arg(1)
        rec = self.gpu_worlds.get(world)
        if rec is None or not rec["owned"]:
            # Guests may only dispose worlds they created.
            cpu.set_return(pf_abi.PF_ERR_BAD_CALLBACK_PARAM)
            return
        self.gpu_device.release(rec["mem"])
        del self.gpu_worlds[world]
        cpu.set_return(PF_ERR_NONE)

    def _gpu_world_data(self, cpu):
        rec = self.gpu_worlds.get(cpu.arg(1))
        if rec is None or not cpu.arg(2):
            cpu.set_return(pf_abi.PF_ERR_BAD_CALLBACK_PARAM)
            return
        _w(self.mem, cpu.arg(2), "<Q", rec["mem"])
        cpu.set_return(PF_ERR_NONE)

    def _gpu_world_size(self, cpu):
        rec = self.gpu_worlds.get(cpu.arg(1))
        if rec is None or not cpu.arg(2):
            cpu.set_return(pf_abi.PF_ERR_BAD_CALLBACK_PARAM)
            return
        _w(self.mem, cpu.arg(2), "<Q", rec["rowbytes"] * rec["height"])
        cpu.set_return(PF_ERR_NONE)

    def _gpu_world_device_index(self, cpu):
        if cpu.arg(1) not in self.gpu_worlds or not cpu.arg(2):
            cpu.set_return(pf_abi.PF_ERR_BAD_CALLBACK_PARAM)
            return
        _w(self.mem, cpu.arg(2), "<I", 0)
        cpu.set_return(PF_ERR_NONE)

    # handle suite -----------------------------------------------------
    def _suite_new_handle(self, cpu):
        size = cpu.arg(0)
        data = self.rt.alloc(max(size, 1), 16)
        handle = self.rt.alloc(8, 16)
        _w(self.mem, handle, "<Q", data)
        self.handles[handle] = [data, size]
        cpu.set_return(handle)

    def _suite_lock_handle(self, cpu):
        handle = cpu.arg(0)
        cpu.set_return(self.handles.get(handle, [0, 0])[0])

    def _suite_dispose_handle(self, cpu):
        handle = cpu.arg(0)
        info = self.handles.pop(handle, None)
        if info:
            self.rt.free(info[0])
            self.rt.free(handle)
        cpu.set_return(0)

    def _suite_handle_size(self, cpu):
        cpu.set_return(self.handles.get(cpu.arg(0), [0, 0])[1])

    def _suite_resize_handle(self, cpu):
        handle, size = cpu.arg(0), cpu.arg(1)
        info = self.handles.get(handle)
        if info is None:
            cpu.set_return(pf_abi.PF_ERR_OUT_OF_MEMORY)
            return
        data = self.rt.alloc(max(size, 1), 16)
        self.mem.write(data, self.mem.read(info[0], min(size, info[1])))
        self.rt.free(info[0])
        info[0], info[1] = data, size
        _w(self.mem, handle, "<Q", data)
        cpu.set_return(0)

    # world / pixel suites ---------------------------------------------
    def _world_fields(self, addr):
        o = pf_abi.LAYER_DEF[0]
        return {
            "data": _r(self.mem, addr + o["data"], "<Q"),
            "rowbytes": _r(self.mem, addr + o["rowbytes"], "<i"),
            "width": _r(self.mem, addr + o["width"], "<i"),
            "height": _r(self.mem, addr + o["height"], "<i"),
        }

    def _suite_new_world(self, cpu):
        # new_world(effect_ref, width, height, flags, worldP)
        width, height = _signed(cpu.arg(1)), _signed(cpu.arg(2))
        world_p = cpu.arg(4)
        rowbytes = width * 16
        data = self.rt.alloc(max(rowbytes * height, 1), 16)
        pf_abi.write_layer_def(self.mem, world_p, data, width, height,
                               rowbytes, world_flags=3)
        cpu.set_return(0)

    def _suite_new_world2(self, cpu):
        # PF_NewWorld(effect_ref, width, height, clear, pixel_format,
        #             worldP)
        width, height = _signed(cpu.arg(1)), _signed(cpu.arg(2))
        fmt, world_p = cpu.arg(4) & 0xFFFFFFFF, cpu.arg(5)
        px = {0x62677261: 4, 0x36316561: 8, 0x32336561: 16}.get(fmt, 16)
        rowbytes = width * px
        data = self.rt.alloc(max(rowbytes * height, 1), 16)
        pf_abi.write_layer_def(self.mem, world_p, data, width, height,
                               rowbytes,
                               world_flags=(1 if px > 4 else 0) | 2)
        cpu.set_return(0)

    def _suite_get_pixel_format(self, cpu):
        # PF_GetPixelFormat(worldP, pixel_formatP)
        w = self._world_fields(cpu.arg(0))
        px = w["rowbytes"] // max(w["width"], 1)
        fmt = {4: 0x62677261, 8: 0x36316561}.get(px, 0x32336561)
        if cpu.arg(1):
            _w(self.mem, cpu.arg(1), "<I", fmt)
        cpu.set_return(0)

    def _suite_dispose_world(self, cpu):
        w = self._world_fields(cpu.arg(1))
        if w["data"]:
            self.rt.free(w["data"])
        cpu.set_return(0)

    def _suite_copy_world(self, cpu):
        # copy(effect_ref, srcP, dstP, src_rectP, dst_rectP)
        src = self._world_fields(cpu.arg(1))
        dst = self._world_fields(cpu.arg(2))
        rows = min(src["height"], dst["height"])
        n = min(src["rowbytes"], dst["rowbytes"])
        for y in range(rows):
            self.mem.write(dst["data"] + y * dst["rowbytes"],
                           self.mem.read(src["data"] + y * src["rowbytes"], n))
        cpu.set_return(0)

    def _suite_fill_world(self, cpu):
        # fill(effect_ref, colorP, rectP, worldP) -- 8bpc colour approx
        world = self._world_fields(cpu.arg(3))
        color = self.mem.read(cpu.arg(1), 4) if cpu.arg(1) else bytes(4)
        px = world["rowbytes"] // max(world["width"], 1)
        row = (color * world["width"])[:world["rowbytes"]] \
            if px == 4 else bytes(world["rowbytes"])
        for y in range(world["height"]):
            self.mem.write(world["data"] + y * world["rowbytes"], row)
        cpu.set_return(0)

    def _suite_pixel_data(self, cpu):
        # get_pixel_data*(worldP, dataPP)
        w = self._world_fields(cpu.arg(0))
        _w(self.mem, cpu.arg(1), "<Q", w["data"])
        cpu.set_return(0)

    # PF_PixelFormatSuite1 (Premiere) ----------------------------------
    def _suite_add_pixel_format(self, cpu):
        # AddSupportedPixelFormat(effect_ref, pixel_format)
        fmt = cpu.arg(1) & 0xFFFFFFFF
        if fmt not in self.premiere_pixel_formats:
            self.premiere_pixel_formats.append(fmt)
        self.suite_calls.append("PixelFormat.AddSupportedPixelFormat")
        cpu.set_return(0)

    def _suite_clear_pixel_formats(self, cpu):
        self.premiere_pixel_formats = []
        cpu.set_return(0)

    def _suite_new_world_of_format(self, cpu):
        # NewWorldOfPixelFormat(effect_ref, format, w, h, worldPP)
        fmt = cpu.arg(1) & 0xFFFFFFFF
        w, h = _signed(cpu.arg(2)), _signed(cpu.arg(3))
        bitdepth = pf_abi.PF_PIXEL_FORMAT_BITDEPTH.get(fmt, 8)
        px_size = {8: 4, 16: 8, 32: 16}[bitdepth]
        rowbytes = w * px_size
        data = self.rt.alloc(max(rowbytes * h, 1), 16)
        world = self.rt.alloc(pf_abi.LAYER_DEF[1] + 64, 16)
        pf_abi.write_layer_def(self.mem, world, data, w, h, rowbytes,
                               world_flags=1 if bitdepth > 8 else 0)
        self._suite_world_formats[world] = fmt
        _w(self.mem, cpu.arg(4), "<Q", world)
        cpu.set_return(0)

    def _suite_get_pixel_format2(self, cpu):
        # GetPixelFormat(worldP, formatP): suite-created worlds
        # report their format; host worlds report the format of
        # the current Premiere path (BGRA when direct, else ARGB).
        fmt = self._suite_world_formats.get(cpu.arg(0))
        if fmt is None:
            if self.last_premiere_path == "bgra-direct":
                w = self._world_fields(cpu.arg(0))
                px = abs(w["rowbytes"]) // max(w["width"], 1)
                fmt = {4: pf_abi.PF_PIXEL_FORMAT["BGRA_4444_8u"],
                       8: pf_abi.PF_PIXEL_FORMAT["BGRA_4444_16u"],
                       16: pf_abi.PF_PIXEL_FORMAT["BGRA_4444_32f"],
                       }.get(px, pf_abi.PF_PIXEL_FORMAT["ARGB_4444_8u"])
            else:
                fmt = pf_abi.PF_PIXEL_FORMAT["ARGB_4444_8u"]
        if cpu.arg(1):
            _w(self.mem, cpu.arg(1), "<I", fmt)
        cpu.set_return(0)

    def _suite_pixel_format_black(self, cpu):
        self._pixel_format_black_white(cpu, white=False)

    def _suite_pixel_format_white(self, cpu):
        self._pixel_format_black_white(cpu, white=True)

    def _pixel_format_black_white(self, cpu, white):
        # GetBlack/WhiteForPixelFormat(format, dataP): packed
        # pixel in format order (BGRA: alpha last; ARGB first),
        # alpha opaque, rgb 0 (black) or max (white).
        fmt = cpu.arg(0) & 0xFFFFFFFF
        bitdepth = pf_abi.PF_PIXEL_FORMAT_BITDEPTH.get(fmt, 8)
        bgra = fmt != pf_abi.PF_PIXEL_FORMAT["ARGB_4444_8u"]
        self.suite_calls.append(
            "PixelFormat.GetWhite" if white else "PixelFormat.GetBlack")
        if cpu.arg(1):
            if bitdepth == 8:
                v = 255 if white else 0
                raw = bytes([v, v, v, 255]) if bgra else \
                    bytes([255, v, v, v])
            elif bitdepth == 16:
                m = pf_abi.PF_MAX_CHAN16
                v = m if white else 0
                raw = struct.pack("<HHHH", v, v, v, m) if bgra else \
                    struct.pack("<HHHH", m, v, v, v)
            else:
                v = 1.0 if white else 0.0
                raw = struct.pack("<ffff", v, v, v, 1.0) if bgra else \
                    struct.pack("<ffff", 1.0, v, v, v)
            self.mem.write(cpu.arg(1), raw)
        cpu.set_return(0)

    def _suite_convert_color_to_format(self, cpu):
        # ConvertColorToPixelFormattedData(effect_ref, format,
        # colorP PF_PixelFloat ARGB, dataP): pack in format order.
        fmt = cpu.arg(1) & 0xFFFFFFFF
        bitdepth = pf_abi.PF_PIXEL_FORMAT_BITDEPTH.get(fmt, 8)
        a, r, g, b = struct.unpack(
            "<ffff", self.mem.read(cpu.arg(2), 16))
        bgra = fmt in (pf_abi.PF_PIXEL_FORMAT["BGRA_4444_8u"],
                       pf_abi.PF_PIXEL_FORMAT["BGRA_4444_16u"],
                       pf_abi.PF_PIXEL_FORMAT["BGRA_4444_32f"])
        chans = (b, g, r, a) if bgra else (a, r, g, b)
        if bitdepth == 8:
            raw = bytes(max(0, min(255, round(c * 255)))
                        for c in chans)
        elif bitdepth == 16:
            raw = struct.pack("<HHHH", *(
                max(0, min(pf_abi.PF_MAX_CHAN16,
                           round(c * pf_abi.PF_MAX_CHAN16)))
                for c in chans))
        else:
            raw = struct.pack("<ffff", *chans)
        self.mem.write(cpu.arg(3), raw)
        cpu.set_return(0)

    # Custom UI / modelled Drawbot --------------------------------------
    def _suite_get_drawing_reference(self, cpu):
        # PF_GetDrawingReference(contextH, drawRefP)
        ref = self.rt.alloc(64, 16)
        self._draw_refs[ref] = cpu.arg(0)
        if cpu.arg(1):
            _w(self.mem, cpu.arg(1), "<Q", ref)
        self.suite_calls.append("CustomUI.GetDrawingReference")
        cpu.set_return(0)

    def _suite_drawbot_get_surface(self, cpu):
        # GetSurface(drawRef, surfaceP) (modelled)
        if cpu.arg(0) not in self._draw_refs:
            cpu.set_return(pf_abi.PF_ERR_BAD_CALLBACK_PARAM)
            return
        surface = self.rt.alloc(64, 16)
        self._surfaces[surface] = cpu.arg(0)
        if cpu.arg(1):
            _w(self.mem, cpu.arg(1), "<Q", surface)
        cpu.set_return(0)

    def _suite_drawbot_paint_rect(self, cpu):
        # PaintRect(surface, rectP[4] i32, colorP PF_PixelFloat)
        # (modelled): records exactly what the guest painted.
        if cpu.arg(0) not in self._surfaces:
            cpu.set_return(pf_abi.PF_ERR_BAD_CALLBACK_PARAM)
            return
        rect = tuple(_r(self.mem, cpu.arg(1) + 4 * i, "<i")
                     for i in range(4))
        color = struct.unpack("<ffff", self.mem.read(cpu.arg(2), 16))
        self.swatches.append({"rect": rect, "color": color})
        self.suite_calls.append("Drawbot.PaintRect")
        cpu.set_return(0)

    # PF_UtilCallbacks implemented entries --------------------------------
    def _utils_ansi_math(self, f, index):
        def fn(cpu):
            self.utils_calls.append(index)
            args = [self.rt._farg(cpu, 0)]
            if f in (math.atan2, math.fmod, math.hypot, math.pow):
                args.append(self.rt._farg(cpu, 1))
            try:
                val = f(*args)
            except (ValueError, OverflowError):
                val = float("nan")
            self.rt._fret(cpu, val)
        return fn

    def _utils_ansi_sprintf(self, cpu):
        self.utils_calls.append(41)
        text = self.rt.format_guest(self.rt.cstr(cpu.arg(1)), cpu, first=2)
        raw = text.encode("utf-8", "replace")
        self.mem.write(cpu.arg(0), raw + b"\0")
        cpu.set_return(len(raw))

    def _utils_ansi_strcpy(self, cpu):
        self.utils_calls.append(42)
        raw = self.rt.cstr(cpu.arg(1)).encode("utf-8", "replace")
        self.mem.write(cpu.arg(0), raw + b"\0")
        cpu.set_return(cpu.arg(0))

    def _utils_iterate8(self, cpu):
        # utils->iterate has the suite iterate signature.
        self.utils_calls.append(11)
        self._iterate(cpu, 4)

    def _utils_iterate_origin8(self, cpu):
        # iterate_origin(in_data, base, final, srcP, areaP, originP,
        # refconP, fn, dstP): origin shifts src coords vs dst coords.
        self.utils_calls.append(16)
        self._iterate(cpu, 4, origin_p=cpu.arg(5), arg_shift=1)

    # iterate suites -----------------------------------------------------
    def _iterate(self, cpu, pixel_size, origin_p=0, arg_shift=0):
        # iterate(in_data, base, final, srcP, areaP, refconP, fn, dstP)
        # With arg_shift=1 the origin variant inserts originP after
        # areaP.  Source reads clip to the src world bounds.
        src = self._world_fields(cpu.arg(3))
        area_p = cpu.arg(4)
        refcon, fn = cpu.arg(5 + arg_shift), cpu.arg(6 + arg_shift)
        dst = self._world_fields(cpu.arg(7 + arg_shift))
        ox = oy = 0
        if origin_p:
            ox, oy = struct.unpack("<ii", self.mem.read(origin_p, 8))
        if area_p:
            x0, y0, x1, y1 = struct.unpack(
                "<iiii", self.mem.read(area_p, 16))
        else:
            x0, y0, x1, y1 = 0, 0, dst["width"], dst["height"]
        in_px = self.rt.alloc(pixel_size, 16)
        out_px = self.rt.alloc(pixel_size, 16)
        for y in range(max(y0, 0), min(y1, dst["height"])):
            sy = min(max(y - oy, 0), max(src["height"] - 1, 0))
            for x in range(max(x0, 0), min(x1, dst["width"])):
                sx = min(max(x - ox, 0), max(src["width"] - 1, 0))
                s_off = src["data"] + sy * src["rowbytes"] \
                    + sx * pixel_size
                self.mem.write(in_px, self.mem.read(s_off, pixel_size))
                self.mem.write(out_px, self.mem.read(s_off, pixel_size))
                err = self.rt.call_guest(fn, [refcon, x, y, in_px, out_px])
                if err:
                    cpu.set_return(err & 0xFFFFFFFF)
                    return
                d_off = dst["data"] + y * dst["rowbytes"] + x * pixel_size
                self.mem.write(d_off, self.mem.read(out_px, pixel_size))
        cpu.set_return(0)

    def _suite_iterate8(self, cpu):
        self._iterate(cpu, 4)

    def _suite_iterate_float(self, cpu):
        self._iterate(cpu, 16)

    def _suite_iterate16(self, cpu):
        self._iterate(cpu, 8)

    # AEGP memory / utility suites --------------------------------------
    def _aegp_new_mem_handle(self, cpu):
        # (plugin_id, name, size, flags, handleP)
        size, handle_p = cpu.arg(2), cpu.arg(4)
        data = self.rt.alloc(max(size, 1), 16)
        handle = self.rt.alloc(8, 16)
        _w(self.mem, handle, "<Q", data)
        self.handles[handle] = [data, size]
        if handle_p:
            _w(self.mem, handle_p, "<Q", handle)
        cpu.set_return(0)

    def _aegp_free_mem_handle(self, cpu):
        self._suite_dispose_handle(cpu)

    def _aegp_lock_mem_handle(self, cpu):
        # (handle, ptrP)
        data = self.handles.get(cpu.arg(0), [0, 0])[0]
        if cpu.arg(1):
            _w(self.mem, cpu.arg(1), "<Q", data)
        cpu.set_return(0 if data else 1)

    def _aegp_mem_handle_size(self, cpu):
        if cpu.arg(1):
            _w(self.mem, cpu.arg(1), "<Q",
               self.handles.get(cpu.arg(0), [0, 0])[1])
        cpu.set_return(0)

    def _aegp_resize_mem_handle(self, cpu):
        # (name, new_size, handleP)
        size, handle_p = cpu.arg(1), cpu.arg(2)
        handle = _r(self.mem, handle_p, "<Q") if handle_p else 0
        info = self.handles.get(handle)
        if info is None:
            cpu.set_return(1)
            return
        data = self.rt.alloc(max(size, 1), 16)
        self.mem.write(data, self.mem.read(info[0], min(size, info[1])))
        self.rt.free(info[0])
        info[0], info[1] = data, size
        _w(self.mem, handle, "<Q", data)
        cpu.set_return(0)

    def _aegp_report_info(self, cpu):
        self.rt.debug_output.append(_cstr(self.mem, cpu.arg(1)))
        cpu.set_return(0)

    # ANSI suite ---------------------------------------------------------
    def _suite_sprintf(self, cpu):
        dst, fmt_p = cpu.arg(0), cpu.arg(1)
        text = self.rt.format_guest(_cstr(self.mem, fmt_p), cpu, first=2)
        raw = text.encode("utf-8", "replace") + b"\0"
        self.mem.write(dst, raw)
        cpu.set_return(len(raw) - 1)

    def _suite_strcpy(self, cpu):
        raw = _cstr(self.mem, cpu.arg(1), 4096).encode() + b"\0"
        self.mem.write(cpu.arg(0), raw)
        cpu.set_return(cpu.arg(0))

    def _suite_strncpy(self, cpu):
        n = cpu.arg(2)
        raw = _cstr(self.mem, cpu.arg(1), 4096).encode()[:n]
        self.mem.write(cpu.arg(0), raw.ljust(n, b"\0"))
        cpu.set_return(cpu.arg(0))

    def _suite_strcmp(self, cpu):
        a = _cstr(self.mem, cpu.arg(0), 4096)
        b = _cstr(self.mem, cpu.arg(1), 4096)
        cpu.set_return((a > b) - (a < b))

    def _suite_strcat(self, cpu):
        dst = cpu.arg(0)
        cur = _cstr(self.mem, dst, 4096)
        raw = (cur + _cstr(self.mem, cpu.arg(1), 4096)).encode() + b"\0"
        self.mem.write(dst, raw)
        cpu.set_return(dst)

    # ------------------------------------------------------------ drive
    def _refresh_in_data(self, cmd):
        mem, base = self.mem, self.in_addr
        mem.write(base, bytes(1024))
        o = pf_abi.IN_DATA[0]
        inter_off = o["inter"]
        # inter is embedded by value: copy the callback table in
        mem.write(base + inter_off,
                  mem.read(self.inter_addr, 8 * 22))
        _w(mem, base + o["utils"], "<Q", self.utils_addr)
        _w(mem, base + o["effect_ref"], "<Q", self.effect_ref)
        _w(mem, base + o["quality"], "<i", 1)
        _w(mem, base + o["version"], "<h", 13)
        _w(mem, base + o["version"] + 2, "<h", 28)
        _w(mem, base + o["appl_id"], "<I",
           pf_abi.PF_APPL_ID[self.appl])   # 'FXTC' AE / 'PrMr' Premiere
        _w(mem, base + o["num_params"], "<i", len(self.params))
        _w(mem, base + o["current_time"], "<i", self.current_time)
        _w(mem, base + o["time_step"], "<i", 1)
        _w(mem, base + o["total_time"], "<i", 300)
        _w(mem, base + o["local_time_step"], "<i", 1)
        _w(mem, base + o["time_scale"], "<I", 30)
        _w(mem, base + o["width"], "<i", self.width)
        _w(mem, base + o["height"], "<i", self.height)
        ext = base + o["extent_hint"]
        for i, v in enumerate((0, 0, self.width, self.height)):
            _w(mem, ext + 4 * i, "<i", v)
        for name in ("downsample_x", "downsample_y", "pixel_aspect_ratio"):
            _w(mem, base + o[name], "<i", 1)
            _w(mem, base + o[name] + 4, "<i", 1)
        _w(mem, base + o["global_data"], "<Q", self.global_data)
        _w(mem, base + o["sequence_data"], "<Q", self.sequence_data)
        _w(mem, base + o["frame_data"], "<Q", self.frame_data)
        _w(mem, base + o["pica_basicP"], "<Q", self.basic_suite_addr)

    def _read_out_data(self):
        mem, base = self.mem, self.out_addr
        o = pf_abi.OUT_DATA[0]
        self.out = {
            "my_version": _r(mem, base + o["my_version"], "<I"),
            "num_params": _r(mem, base + o["num_params"], "<i"),
            "out_flags": _r(mem, base + o["out_flags"], "<I"),
            "out_flags2": _r(mem, base + o["out_flags2"], "<I"),
            "width": _r(mem, base + o["width"], "<i"),
            "height": _r(mem, base + o["height"], "<i"),
            "return_msg": mem.read(
                base + o["return_msg"], 256).split(b"\0")[0].decode(
                "utf-8", "replace"),
        }
        self.global_data = _r(mem, base + o["global_data"], "<Q")
        self.sequence_data = _r(mem, base + o["sequence_data"], "<Q")
        self.frame_data = _r(mem, base + o["frame_data"], "<Q")
        return self.out

    def _materialise_params(self, input_layer=None):
        for i, p in enumerate(self.params):
            if i == 0 and input_layer is not None:
                pf_abi.write_param_def(self.mem, p.addr, p)
                data, w, h, rb, flags = input_layer
                pf_abi.write_layer_def(
                    self.mem, p.addr + pf_abi.PARAM_U_OFFSET,
                    data, w, h, rb, world_flags=flags)
            else:
                pf_abi.write_param_def(self.mem, p.addr, p)
            _w(self.mem, self.params_addr + 8 * i, "<Q", p.addr)

    GPU_CMDS = ("GPU_DEVICE_SETUP", "GPU_DEVICE_SETDOWN",
                "SMART_RENDER_GPU")

    def gpu_fallback_report(self):
        """GPU contract report, both modes.

        Public SDK guide handshake for GPU rendering: (1)
        PF_OutFlag2_SUPPORTS_GPU_RENDER_F32 in GLOBAL_SETUP/PiPL,
        (2) guest accepts a framework in PF_Cmd_GPU_DEVICE_SETUP by
        setting that flag again, (3) PF_RenderOutputFlag_
        GPU_RENDER_POSSIBLE in every SMART_PRE_RENDER; then frames
        arrive as PF_Cmd_SMART_RENDER_GPU with GPU-resident worlds
        (PF_EffectWorld.data == NULL, buffers via PF_GPUDeviceSuite
        GetGPUWorldData, kernels dispatched on the host's CUDA/
        OpenCL/Metal/DirectX device+context+queue).

        Default mode (gpu_framework="NONE"): no device is offered,
        what_gpu is always NONE, gpu_data NULL, GPU selectors are
        never sent, and the GPU device suite is not served
        (recorded in missing_suites) -- the documented opt-out
        outcome, so a conforming guest renders on CPU.

        Emulated mode (gpu_framework="OPENCL"): an emulated OpenCL
        device (gpu_device.py, NOT a real GPU) is offered; setup/
        setdown selectors are sent, the GPU suite is served, and
        a guest that accepts + claims GPU_RENDER_POSSIBLE renders
        through SMART_RENDER_GPU with its own OpenCL kernels
        intercepted and executed in the documented subset.  A
        guest that declines, or whose kernels are outside the
        subset (clBuildProgram fails), renders on CPU.  CUDA/
        Metal/DirectX kernels are not interceptable here and are
        never faked."""
        return {
            "declared_gpu_render_f32": self.gpu_declared_f32,
            "declared_directx": self.gpu_declared_directx,
            "offered_framework": self.gpu_framework,
            "gpu_setup_done": self.gpu_setup_done,
            "gpu_accepted": self.gpu_accepted,
            "gpu_selectors_sent": [c for c in self.call_log
                                   if c in self.GPU_CMDS],
            "gpu_render_possible_claims":
                self.gpu_render_possible_claims,
            "gpu_suite_requests": list(self.gpu_suite_requests),
            "gpu_world_pixel_formats":
                list(self.gpu_world_pixel_formats),
            "emulated_device": (self.gpu_device.report()
                                if self.gpu_device else None),
            "render_path": self.last_render_path,
        }

    # Backwards-compatible name; the report covers both modes.
    gpu_report = gpu_fallback_report

    def gpu_device_setup(self):
        """Send PF_Cmd_GPU_DEVICE_SETUP offering the emulated
        device.  Acceptance is the guest setting
        SUPPORTS_GPU_RENDER_F32 in out_flags2 again; gpu_data is
        whatever the guest stored in the setup output.  A guest
        that declines (flag clear) renders on CPU -- that is a
        normal outcome, not an error."""
        if self.gpu_framework == "NONE":
            raise RuntimeError(
                "GPU_DEVICE_SETUP: this host offers no GPU device "
                "(what_gpu=NONE); the guest renders on CPU")
        if self.gpu_setup_done:
            return self.gpu_fallback_report()
        setup_input = self.rt.alloc(16, 16)
        _w(self.mem, setup_input, "<i",
           pf_abi.PF_GPU_FRAMEWORK[self.gpu_framework])
        _w(self.mem, setup_input + 4, "<I", 0)   # device_index
        setup_output = self.rt.alloc(16, 16)
        self.mem.write(setup_output, bytes(16))
        extra = self.rt.alloc(16, 16)
        _w(self.mem, extra, "<Q", setup_input)
        _w(self.mem, extra + 8, "<Q", setup_output)
        out = self.send("GPU_DEVICE_SETUP", extra=extra)
        self.gpu_setup_done = True
        self.gpu_data = _r(self.mem, setup_output, "<Q")
        self.gpu_accepted = bool(
            out["out_flags2"]
            & pf_abi.PF_OUT_FLAG2["SUPPORTS_GPU_RENDER_F32"])
        if not self.gpu_accepted:
            self.gpu_data = 0
        return self.gpu_fallback_report()

    def gpu_device_setdown(self):
        """Send PF_Cmd_GPU_DEVICE_SETDOWN (input by value:
        {gpu_data, what_gpu, device_index}); guest releases its
        kernels/gpu_data there."""
        if not self.gpu_setup_done:
            return self.gpu_fallback_report()
        extra = self.rt.alloc(16, 16)
        self.mem.write(extra, bytes(16))
        o = pf_abi.GPU_SETDOWN_INPUT[0]
        _w(self.mem, extra + o["gpu_data"], "<Q", self.gpu_data)
        _w(self.mem, extra + o["what_gpu"], "<i",
           pf_abi.PF_GPU_FRAMEWORK[self.gpu_framework])
        _w(self.mem, extra + o["device_index"], "<I", 0)
        try:
            self.send("GPU_DEVICE_SETDOWN", extra=extra)
        finally:
            self.gpu_setup_done = False
            self.gpu_accepted = False
            self.gpu_data = 0
        return self.gpu_fallback_report()

    def send(self, cmd_name, output_addr=0, extra=0, input_layer=None,
             max_steps=50_000_000):
        if cmd_name in self.GPU_CMDS and self.gpu_framework == "NONE":
            raise RuntimeError(
                f"{cmd_name}: this host offers no GPU device "
                "(what_gpu=NONE); GPU selectors are never sent and "
                "the guest renders on CPU")
        cmd = PF_CMD[cmd_name]
        if cmd_name == "PARAMS_SETUP":
            self.params = self.params[:1]
            self.collecting = True
        self._refresh_in_data(cmd)
        self.mem.write(self.out_addr, bytes(1024))
        self._materialise_params(input_layer)
        try:
            err = self.rt.call_guest(
                self.effect_main,
                [cmd, self.in_addr, self.out_addr, self.params_addr,
                 output_addr, extra],
                max_steps=max_steps)
        finally:
            self.collecting = False
        self.call_log.append(cmd_name)
        self._read_out_data()
        if cmd_name in ("GLOBAL_SETUP", "QUERY_DYNAMIC_FLAGS"):
            self.global_out_flags = self.out["out_flags"]
            self.global_out_flags2 = self.out["out_flags2"]
            self.gpu_declared_f32 = bool(
                self.out["out_flags2"]
                & pf_abi.PF_OUT_FLAG2["SUPPORTS_GPU_RENDER_F32"])
            self.gpu_declared_directx = bool(
                self.out["out_flags2"]
                & pf_abi.PF_OUT_FLAG2["SUPPORTS_DIRECTX_RENDERING"])
        if err & 0xFFFFFFFF:
            raise RuntimeError(
                f"guest EffectMain returned PF_Err {err & 0xFFFFFFFF} "
                f"for {cmd_name}")
        if cmd_name == "PARAMS_SETUP":
            want = self.out["num_params"]
            if want and want != len(self.params):
                raise RuntimeError(
                    f"out_data.num_params={want} but {len(self.params)} "
                    f"params collected")
        return self.out

    # convenience lifecycle ---------------------------------------------
    def about(self):
        return self.send("ABOUT")["return_msg"]

    def global_setup(self):
        out = self.send("GLOBAL_SETUP")
        self.global_out_flags2 = out["out_flags2"]
        self.gpu_declared_f32 = bool(
            out["out_flags2"]
            & pf_abi.PF_OUT_FLAG2["SUPPORTS_GPU_RENDER_F32"])
        self.gpu_declared_directx = bool(
            out["out_flags2"]
            & pf_abi.PF_OUT_FLAG2["SUPPORTS_DIRECTX_RENDERING"])
        return out

    def params_setup(self):
        self.send("PARAMS_SETUP")
        return self.params

    def set_param(self, index_or_name, value):
        for i, p in enumerate(self.params):
            if i == index_or_name or p.name == index_or_name:
                p.value = value
                return p
        raise KeyError(index_or_name)

    # time ------------------------------------------------------------
    def set_time_seconds(self, seconds):
        """Set layer-local frame time; PF_InData.current_time is
        seconds * time_scale (30).  Time-varying guests (gain
        ramps, animated values via checkout_param at other times)
        read it in RENDER; keyframe interpolation of param values
        is not modelled (see checkout_times)."""
        self.current_time = int(round(seconds * 30))
        return self.current_time

    @property
    def time_seconds(self):
        return self.current_time / 30.0

    def _legacy_render_raw(self, raw, width, height, px_size, flags,
                           bottom_up=False):
        """FRAME_SETUP -> RENDER -> FRAME_SETDOWN with raw packed
        pixels in image order.  bottom_up models Premiere worlds:
        data points at the last row and rowbytes is negative, so
        the guest must address rows as data + y*rowbytes."""
        self.width, self.height = width, height
        rowbytes = width * px_size
        in_base = self.rt.alloc(rowbytes * height, 16)
        out_base = self.rt.alloc(rowbytes * height, 16)
        if bottom_up:
            for y in range(height):
                self.mem.write(
                    in_base + (height - 1 - y) * rowbytes,
                    raw[y * rowbytes:(y + 1) * rowbytes])
            in_data = in_base + (height - 1) * rowbytes
            in_rb = -rowbytes
        else:
            self.mem.write(in_base, raw)
            in_data, in_rb = in_base, rowbytes
        self.send("FRAME_SETUP",
                  input_layer=(in_data, width, height, in_rb, flags))
        out_w = self.out["width"] or width
        out_h = self.out["height"] or height
        out_rb_abs = out_w * px_size
        if (out_w, out_h) != (width, height):
            self.rt.free(out_base)
            out_base = self.rt.alloc(out_rb_abs * out_h, 16)
        if bottom_up:
            out_data = out_base + (out_h - 1) * out_rb_abs
            out_rb = -out_rb_abs
        else:
            out_data, out_rb = out_base, out_rb_abs
        pf_abi.write_layer_def(self.mem, self.output_addr, out_data,
                               out_w, out_h, out_rb,
                               world_flags=flags | 2)
        try:
            self.send("RENDER", output_addr=self.output_addr,
                      input_layer=(in_data, width, height, in_rb,
                                   flags))
        finally:
            self.send("FRAME_SETDOWN", output_addr=self.output_addr,
                      input_layer=(in_data, width, height, in_rb,
                                   flags))
        if bottom_up:
            raw_out = b"".join(
                self.mem.read(out_base + (out_h - 1 - y) * out_rb_abs,
                              out_rb_abs)
                for y in range(out_h))
        else:
            raw_out = self.mem.read(out_base, out_rb_abs * out_h)
        self.rt.free(in_base)
        self.rt.free(out_base)
        return raw_out

    def render16(self, pixels, width, height):
        """16bpc ARGB: pixels are (a,r,g,b) ints in 0..32768
        (PF_MAX_CHAN16).  SmartFX guests get bitdepth=16 worlds;
        legacy guests get DEEP worlds.  A guest without
        DEEP_COLOR_AWARE is an 8bpc effect: the host converts
        down/up instead of handing it 16bpc pixels it would
        misread (same contract as float conversion in render())."""
        if hasattr(self, "global_out_flags") and not (
                self.global_out_flags
                & pf_abi.PF_OUT_FLAG["DEEP_COLOR_AWARE"]):
            raw8 = bytes(max(0, min(255, round(c * 255
                                               / pf_abi.PF_MAX_CHAN16)))
                         for p in pixels for c in p)
            out8 = self.render(raw8, width, height, float_pixels=False)
            m = pf_abi.PF_MAX_CHAN16
            return [tuple(round(out8[i + j] * m / 255)
                          for j in range(4))
                    for i in range(0, len(out8), 4)]
        if self.appl == "AE" and getattr(
                self, "global_out_flags2", 0) & pf_abi.PF_OUT_FLAG2[
                "SUPPORTS_SMART_RENDER"]:
            return self.smart_render(pixels, width, height,
                                     float_pixels=False, bitdepth=16)
        raw = b"".join(struct.pack("<HHHH", *p) for p in pixels)
        out = self._legacy_render_raw(raw, width, height, 8, 1)
        return [struct.unpack_from("<HHHH", out, i * 8)
                for i in range(width * height)]

    def premiere_render(self, pixels, width, height, bitdepth=8):
        """Premiere Pro hosting: pixels are (b,g,r,a) tuples
        (8/16bpc ints, 32bpc floats).  Premiere never sends
        SmartFX selectors.  If the guest registered the matching
        BGRA format in GLOBAL_SETUP it receives BGRA worlds
        directly, bottom-up with negative rowbytes; otherwise the
        host converts to ARGB (positive rowbytes), renders, and
        converts back.  last_premiere_path records which."""
        if self.appl != "Premiere":
            raise RuntimeError(
                "premiere_render needs appl='Premiere' (set before "
                "global_setup so the guest can register formats)")
        fmt = {8: pf_abi.PF_PIXEL_FORMAT["BGRA_4444_8u"],
               16: pf_abi.PF_PIXEL_FORMAT["BGRA_4444_16u"],
               32: pf_abi.PF_PIXEL_FORMAT["BGRA_4444_32f"]}[bitdepth]
        px_size = {8: 4, 16: 8, 32: 16}[bitdepth]
        flags = 0 if bitdepth == 8 else 1
        # A non-deep guest in a 16bpc sequence gets 8bpc, a
        # non-float guest in 32f gets 8bpc (host conversion).
        if bitdepth == 16 and not (self.global_out_flags
                                   & pf_abi.PF_OUT_FLAG[
                                       "DEEP_COLOR_AWARE"]):
            m = pf_abi.PF_MAX_CHAN16
            px8 = [tuple(round(c * 255 / m) for c in p)
                   for p in pixels]
            out8 = self.premiere_render(px8, width, height, 8)
            return [tuple(round(c * m / 255) for c in p)
                    for p in out8]
        if bitdepth == 32 and not (getattr(
                self, "global_out_flags2", 0)
                & pf_abi.PF_OUT_FLAG2["FLOAT_COLOR_AWARE"]):
            px8 = [tuple(max(0, min(255, round(c * 255)))
                         for c in p) for p in pixels]
            out8 = self.premiere_render(px8, width, height, 8)
            return [tuple(c / 255.0 for c in p) for p in out8]

        def pack(tuples):
            if bitdepth == 8:
                return bytes(c for p in tuples for c in p)
            if bitdepth == 16:
                return b"".join(struct.pack("<HHHH", *p)
                                for p in tuples)
            return b"".join(struct.pack("<ffff", *p) for p in tuples)

        def unpack(raw):
            if bitdepth == 8:
                return [tuple(raw[i:i + 4])
                        for i in range(0, len(raw), 4)]
            fmt_s, size = ("<HHHH", 8) if bitdepth == 16 \
                else ("<ffff", 16)
            return [struct.unpack_from(fmt_s, raw, i)
                    for i in range(0, len(raw), size)]

        if fmt in self.premiere_pixel_formats:
            self.last_premiere_path = "bgra-direct"
            raw = self._legacy_render_raw(pack(pixels), width, height,
                                          px_size, flags,
                                          bottom_up=True)
            return unpack(raw)
        self.last_premiere_path = "argb-converted"
        argb = [(a, r, g, b) for (b, g, r, a) in pixels]
        raw = self._legacy_render_raw(pack(argb), width, height,
                                      px_size, flags)
        return [(b, g, r, a) for (a, r, g, b) in unpack(raw)]

    def _readback_changed_params(self):
        """After USER_CHANGED_PARAM / EVENT / UPDATE_PARAMS_UI the
        guest may have changed param values/ui_flags in the
        materialised defs; adopt those marked CHANGED_VALUE (and
        ui_flags unconditionally).  Returns changed indices."""
        changed = []
        for i, p in enumerate(self.params):
            if i == 0 or not p.addr:
                continue
            change_flags = _r(
                self.mem, p.addr + pf_abi.PARAM_HEAD["uu_change_flags"],
                "<i")
            fresh = pf_abi.parse_param_def(self.mem, p.addr)
            p.ui_flags = fresh.ui_flags
            if change_flags & pf_abi.PF_CHANGE_FLAG["CHANGED_VALUE"]:
                p.value = fresh.value
                changed.append(i)
        return changed

    def user_changed_param(self, index):
        """Deliver PF_Cmd_USER_CHANGED_PARAM for a supervised param
        (button press / supervised change).  Unsupervised params
        are never sent the selector, as in AE.  Returns
        {"sent": bool, "changed": [indices the guest changed]}."""
        if not (0 < index < len(self.params)):
            raise IndexError(index)
        if not (self.params[index].flags
                & pf_abi.PF_PARAM_FLAG["SUPERVISE"]):
            return {"sent": False, "changed": []}
        extra = self.rt.alloc(16, 16)
        self.mem.write(extra, bytes(16))
        _w(self.mem, extra, "<i", index)
        self.send("USER_CHANGED_PARAM", extra=extra)
        return {"sent": True,
                "changed": self._readback_changed_params()}

    def press_button(self, index_or_name):
        for i, p in enumerate(self.params):
            if i == index_or_name or p.name == index_or_name:
                return self.user_changed_param(i)
        raise KeyError(index_or_name)

    def update_params_ui(self):
        """PF_Cmd_UPDATE_PARAMS_UI: only sent when the guest set
        PF_OutFlag_SEND_UPDATE_PARAMS_UI in GLOBAL_SETUP.  Guest
        may enable/disable params; ui_flags/values read back."""
        if not (self.global_out_flags
                & pf_abi.PF_OUT_FLAG["SEND_UPDATE_PARAMS_UI"]):
            return {"sent": False, "changed": []}
        self.send("UPDATE_PARAMS_UI")
        return {"sent": True,
                "changed": self._readback_changed_params()}

    def send_event(self, e_type, param_index=0, rect=(0, 0, 64, 32),
                   mouse=(0, 0)):
        """Deliver PF_Cmd_EVENT if the guest registered for ECW
        events via register_ui; otherwise nothing is sent.
        Returns {"sent", "handled", "changed", "swatches"} where
        swatches are the PaintRect records from this event."""
        if not self.custom_ui or not (
                self.custom_ui["events"]
                & pf_abi.PF_CUSTOM_EFLAG["EFFECT"]):
            return {"sent": False, "handled": False, "changed": [],
                    "swatches": []}
        if isinstance(e_type, str):
            e_type = pf_abi.PF_EVENT[e_type]
        extra = self.rt.alloc(64, 16)
        self.mem.write(extra, bytes(64))
        o = pf_abi.EVENT_EXTRA[0]
        context = self.rt.alloc(64, 16)
        _w(self.mem, extra + o["contextH"], "<Q", context)
        _w(self.mem, extra + o["e_type"], "<i", e_type)
        _w(self.mem, extra + o["param_index"], "<i", param_index)
        for i, v in enumerate(rect):
            _w(self.mem, extra + o["rect"] + 4 * i, "<i", v)
        for i, v in enumerate(mouse):
            _w(self.mem, extra + o["mouse"] + 4 * i, "<i", v)
        _w(self.mem, extra + o["effect_win"], "<i", 1)
        before = len(self.swatches)
        self.send("EVENT", extra=extra)
        out_flags = _r(self.mem, extra + o["evt_out_flags"], "<i")
        return {
            "sent": True,
            "handled": bool(out_flags
                            & pf_abi.PF_EO_FLAG["HANDLED_EVENT"]),
            "changed": self._readback_changed_params(),
            "swatches": self.swatches[before:],
        }

    def draw_custom_ui(self, param_index=0, rect=(0, 0, 64, 32)):
        return self.send_event("DRAW", param_index, rect)

    def render(self, pixels, width, height, float_pixels=True):
        """pixels: list of (a,r,g,b) floats, or bytes for 8bpc ARGB.
        Returns output in the same form.  SmartFX effects
        (PF_OutFlag2_SUPPORTS_SMART_RENDER, 1<<10) go through
        smart_render instead of the legacy sequence.

        A guest that does not declare FLOAT_COLOR_AWARE (1<<12)
        is an 8bpc effect: the real host converts the frame to
        8bpc for it instead of handing it float pixels it would
        misread as bytes (MSX1PaletteQuantizer declares SmartFX
        + threaded rendering only)."""
        if float_pixels and hasattr(self, "global_out_flags2") \
                and not (self.global_out_flags2
                         & pf_abi.PF_OUT_FLAG2["FLOAT_COLOR_AWARE"]):
            raw = bytes(max(0, min(255, round(c * 255)))
                        for p in pixels for c in p)
            out = self.render(raw, width, height, float_pixels=False)
            return [tuple(out[i + j] / 255.0 for j in range(4))
                    for i in range(0, len(out), 4)]
        # Premiere never sends SmartFX selectors (legacy only);
        # premiere_render() is the BGRA entry point there.
        if self.appl == "AE" and getattr(
                self, "global_out_flags2", 0) & pf_abi.PF_OUT_FLAG2[
                "SUPPORTS_SMART_RENDER"]:
            return self.smart_render(pixels, width, height, float_pixels)
        px_size = 16 if float_pixels else 4
        if float_pixels:
            raw = b"".join(struct.pack("<ffff", *p) for p in pixels)
        else:
            raw = bytes(pixels)
        flags = 1 if float_pixels else 0        # DEEP for float/deep
        raw = self._legacy_render_raw(raw, width, height, px_size,
                                      flags)
        if float_pixels:
            return [struct.unpack_from("<ffff", raw, i * 16)
                    for i in range(len(raw) // 16)]
        return raw

    def smart_render(self, pixels, width, height, float_pixels=True,
                     bitdepth=None):
        """PF_Cmd_SMART_PRE_RENDER + SMART_RENDER (SmartFX).

        Layouts from the public SDK guide: PF_RenderRequest{rect,
        field, channel_mask, preserve_rgb_of_zero_alpha, unused[3],
        reserved[4]}; PF_PreRenderInput{output_request, bitdepth};
        PF_PreRenderOutput{result_rect, max_result_rect, solid,
        reserved, flags, pre_render_data, delete_func};
        PF_PreRenderExtra{input*, output*, cb*} with cb =
        {checkout_layer}; PF_SmartRenderInput{output_request,
        bitdepth, pre_render_data}; PF_SmartRenderExtra{input*, cb*}
        with cb = {checkout_layer_pixels, checkin_layer_pixels,
        checkout_output}; PF_CheckoutResult{result_rect,
        max_result_rect, par, solid, reservedB[3], ref_width,
        ref_height}."""
        if bitdepth is None:
            bitdepth = 32 if float_pixels else 8
        self.width, self.height = width, height
        px_size = {8: 4, 16: 8, 32: 16}[bitdepth]
        rowbytes = width * px_size
        in_data = self.rt.alloc(rowbytes * height, 16)
        out_data = self.rt.alloc(rowbytes * height, 16)
        if bitdepth == 32:
            raw = b"".join(struct.pack("<ffff", *p) for p in pixels)
        elif bitdepth == 16:
            raw = b"".join(struct.pack("<HHHH", *p) for p in pixels)
        else:
            raw = bytes(pixels)
        self.mem.write(in_data, raw)
        flags = 1 if bitdepth > 8 else 0
        self.smart_checkouts = {}
        # Emulated-GPU mode: offer the device before pre-render if
        # the guest declared GPU F32 and setup has not run yet.
        # Decline / build failure leaves gpu_accepted False and
        # this frame renders on CPU.
        if (self.gpu_framework != "NONE" and not self.gpu_setup_done
                and self.gpu_declared_f32):
            self.gpu_device_setup()
        gpu_offered = self.gpu_framework != "NONE" and self.gpu_accepted
        route = {"gpu": False, "in_mem": 0, "out_mem": 0,
                 "worlds": []}

        def write_request(addr):
            self.mem.write(addr, bytes(64))
            for i, v in enumerate((0, 0, width, height)):
                _w(self.mem, addr + 4 * i, "<i", v)
            _w(self.mem, addr + 16, "<i", 0)      # field: frame
            _w(self.mem, addr + 20, "<i", 15)     # channel_mask ARGB

        def cb_checkout_layer(cpu):
            # (effect_ref, index, checkout_id, req, time, step, scale,
            #  result)
            index, checkout_id = _signed(cpu.arg(1)), _signed(cpu.arg(2))
            req, result = cpu.arg(3), cpu.arg(7)
            self.smart_checkouts[checkout_id] = (index, _signed(cpu.arg(4)))
            self.smart_checkout_req = [_r(self.mem, req + 4 * i, '<i') for i in range(8)] if req else None
            rect = [0, 0, width, height]
            if req:
                rect = [_r(self.mem, req + 4 * i, "<i") for i in range(4)]
                rect = [max(rect[0], 0), max(rect[1], 0),
                        min(rect[2], width), min(rect[3], height)]
            if result:
                self.mem.write(result, bytes(64))
                for base in (0, 16):
                    for i, v in enumerate(rect):
                        _w(self.mem, result + base + 4 * i, "<i", v)
                _w(self.mem, result + 32, "<i", 1)   # par num
                _w(self.mem, result + 36, "<i", 1)   # par den
                self.mem.write(result + 40, bytes([1]))  # solid
                _w(self.mem, result + 44, "<i", width)   # ref_width
                _w(self.mem, result + 48, "<i", height)  # ref_height
            self.smart_checkout_result_raw = self.mem.read(result, 64) if result else b''
            cpu.set_return(PF_ERR_NONE)

        def _checkout_world(world_pp, cpu_data, mem_tok, world_flags):
            if not world_pp:
                return
            world = self.rt.alloc(pf_abi.LAYER_DEF[1] + 64, 16)
            if route["gpu"]:
                # GPU world: data=NULL, rowbytes=width*16 (BGRA128),
                # buffer reachable only via GetGPUWorldData.
                pf_abi.write_layer_def(
                    self.mem, world, 0, width, height, width * 16,
                    world_flags=3)
                self.gpu_worlds[world] = {
                    "mem": mem_tok, "width": width, "height": height,
                    "rowbytes": width * 16, "owned": False}
                route["worlds"].append(world)
            else:
                pf_abi.write_layer_def(
                    self.mem, world, cpu_data, width, height, rowbytes,
                    world_flags=world_flags)
            _w(self.mem, world_pp, "<Q", world)

        def cb_checkout_pixels(cpu):
            # (effect_ref, checkout_id, PF_EffectWorld **pixels)
            _checkout_world(cpu.arg(2), in_data, route["in_mem"], flags)
            cpu.set_return(PF_ERR_NONE)

        def cb_checkout_output(cpu):
            # (effect_ref, PF_EffectWorld **output)
            _checkout_world(cpu.arg(1), out_data, route["out_mem"],
                            flags | 2)
            cpu.set_return(PF_ERR_NONE)

        pre_cb = self._table([cb_checkout_layer,
                              self._stub("pre.GuidMixInPtr")])
        smart_cb = self._table([cb_checkout_pixels,
                                self._stub("smart.checkin_layer_pixels"),
                                cb_checkout_output])
        pre_input = self.rt.alloc(128, 16)
        write_request(pre_input)
        _w(self.mem, pre_input + 44, "<h", bitdepth)
        # PF_PreRenderInput GPU tail.  NONE mode: gpu_data=NULL,
        # what_gpu=NONE -- the guest must not claim
        # GPU_RENDER_POSSIBLE and the frame renders on CPU; a claim
        # anyway is recorded, not honoured.  Emulated mode with an
        # accepted device: what_gpu=OPENCL + the guest's gpu_data.
        _w(self.mem, pre_input + 48, "<Q",
           self.gpu_data if gpu_offered else 0)
        _w(self.mem, pre_input + 56, "<i",
           pf_abi.PF_GPU_FRAMEWORK[self.gpu_framework]
           if gpu_offered else pf_abi.PF_GPU_FRAMEWORK["NONE"])
        _w(self.mem, pre_input + 60, "<I", 0)
        pre_output = self.rt.alloc(64, 16)
        self.mem.write(pre_output, bytes(64))
        pre_extra = self.rt.alloc(24, 16)
        for i, v in enumerate((pre_input, pre_output, pre_cb)):
            _w(self.mem, pre_extra + 8 * i, "<Q", v)
        self.send("SMART_PRE_RENDER", extra=pre_extra,
                  input_layer=(0 if gpu_offered else in_data,
                               width, height,
                               width * 16 if gpu_offered else rowbytes,
                               3 if gpu_offered else flags))
        self.smart_pre_output_raw = self.mem.read(pre_output, 64)
        # PF_PreRenderOutput.flags (short at 34, after the two rects
        # and solid/reserved bytes).  GPU_RENDER_POSSIBLE claimed
        # while what_gpu=NONE is a guest contract violation; count
        # it and still render on CPU.  With an accepted emulated
        # device the claim routes this frame to SMART_RENDER_GPU
        # (float frames only -- GPU rendering is F32).
        self.smart_pre_flags = _r(self.mem, pre_output + 34, "<h")
        gpu_claimed = bool(self.smart_pre_flags
                           & pf_abi.PF_RENDER_OUTPUT_FLAG[
                               "GPU_RENDER_POSSIBLE"])
        if gpu_claimed and not gpu_offered:
            self.gpu_render_possible_claims += 1
        route["gpu"] = bool(gpu_offered and gpu_claimed
                            and float_pixels)
        if route["gpu"]:
            # Upload: CPU ARGB float -> device BGRA128 lanes.
            bgra = b"".join(
                struct.pack("<ffff", b, g, r, a)
                for (a, r, g, b) in pixels)
            route["in_mem"], _ = self.gpu_device.create_buffer(
                len(bgra), host_bytes=bgra)
            route["out_mem"], _ = self.gpu_device.create_buffer(
                width * height * 16)
        pre_render_data = _r(self.mem, pre_output + 40, "<Q")
        delete_func = _r(self.mem, pre_output + 48, "<Q")
        self.smart_pre_data_raw = self.mem.read(pre_render_data, 0x350) if pre_render_data else b''
        self.smart_result_rect = tuple(
            _r(self.mem, pre_output + 4 * i, "<i") for i in range(4))
        self.smart_max_result_rect = tuple(
            _r(self.mem, pre_output + 16 + 4 * i, "<i") for i in range(4))

        smart_input = self.rt.alloc(128, 16)
        write_request(smart_input)
        _w(self.mem, smart_input + 44, "<h", bitdepth)
        _w(self.mem, smart_input + 48, "<Q", pre_render_data)
        # PF_SmartRenderInput GPU tail: same contract as pre-render.
        _w(self.mem, smart_input + 56, "<Q",
           self.gpu_data if route["gpu"] else 0)
        _w(self.mem, smart_input + 64, "<i",
           pf_abi.PF_GPU_FRAMEWORK[self.gpu_framework]
           if route["gpu"] else pf_abi.PF_GPU_FRAMEWORK["NONE"])
        _w(self.mem, smart_input + 68, "<I", 0)
        smart_extra = self.rt.alloc(16, 16)
        _w(self.mem, smart_extra, "<Q", smart_input)
        _w(self.mem, smart_extra + 8, "<Q", smart_cb)
        self.last_render_path = ("gpu-emulated-opencl" if route["gpu"]
                                 else "cpu")
        try:
            self.send("SMART_RENDER_GPU" if route["gpu"]
                      else "SMART_RENDER",
                      extra=smart_extra,
                      input_layer=(0 if route["gpu"] else in_data,
                                   width, height,
                                   width * 16 if route["gpu"]
                                   else rowbytes,
                                   3 if route["gpu"] else flags))
        finally:
            for world in route["worlds"]:
                self.gpu_worlds.pop(world, None)
        if delete_func and pre_render_data:
            try:
                self.rt.call_guest(delete_func, [pre_render_data])
            except Exception:
                pass
        if route["gpu"]:
            # Download: device BGRA128 -> CPU ARGB float tuples.
            dev = self.gpu_device.buffer(route["out_mem"])
            raw_bgra = bytes(dev.data) if dev else bytes(
                width * height * 16)
            self.gpu_device.release(route["in_mem"])
            self.gpu_device.release(route["out_mem"])
            self.rt.free(in_data)
            self.rt.free(out_data)
            return [(a, r, g, b) for (b, g, r, a) in (
                struct.unpack_from("<ffff", raw_bgra, i * 16)
                for i in range(width * height))]
        raw = self.mem.read(out_data, rowbytes * height)
        self.rt.free(in_data)
        self.rt.free(out_data)
        if bitdepth == 32:
            return [struct.unpack_from("<ffff", raw, i * 16)
                    for i in range(width * height)]
        if bitdepth == 16:
            return [struct.unpack_from("<HHHH", raw, i * 8)
                    for i in range(width * height)]
        return raw

    def shutdown(self):
        if self.gpu_setup_done:
            try:
                self.gpu_device_setdown()
            except Exception:
                pass
        for cmd in ("SEQUENCE_SETDOWN", "GLOBAL_SETDOWN"):
            try:
                self.send(cmd)
            except Exception:
                pass
