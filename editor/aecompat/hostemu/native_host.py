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

    def __init__(self, runtime, effect_main_addr, width=0, height=0):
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
            "register_ui": self._stub("inter.register_ui"),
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
        utils_entries = []
        for i in range(96):
            def make(i=i):
                def fn(cpu):
                    self.utils_calls.append(i)
                    cpu.set_return(0)
                return fn
            utils_entries.append(make())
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

    def _cb_checkout_param(self, cpu):
        # checkout_param(effect_ref, index, time, step, scale, paramP)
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
        if table is None:
            self.missing_suites.append((name, version))
            if name == pf_abi.PF_GPU_DEVICE_SUITE[0]:
                # GPU suite is deliberately not served: handing the
                # guest CPU pointers as if they were CUDA/OpenCL/
                # Metal device memory would be a fake.  The guest
                # must fall back to CPU (documented behaviour when
                # no GPU device is accepted).
                self.gpu_suite_requests.append((name, version))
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
        # PF Iterate suites: entry 0 = iterate over worlds
        reg([("PF Iterate Suite", 1), ("PF Iterate Suite", 2)],
            [self._suite_iterate8] + [self._stub(f"Iterate[{i}]")
                                      for i in range(1, 6)])
        reg([("PF Iterate Float Suite", 1)],
            [self._suite_iterate_float] +
            [self._stub(f"IterateFloat[{i}]") for i in range(1, 4)])
        reg([("PF Iterate 16 Suite", 1), ("PF Iterate 16 Suite", 2)],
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
                     "PF Effect Custom UI Suite", "PF Path Data Suite",
                     "PF Path Query Suite", "PF Color Param Suite"):
            reg([(name, 1), (name, 2)],
                [self._stub(f"{name}[{i}]") for i in range(12)])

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

    # iterate suites -----------------------------------------------------
    def _iterate(self, cpu, pixel_size):
        # iterate(in_data, base, final, srcP, areaP, refconP, fn, dstP)
        src = self._world_fields(cpu.arg(3))
        area_p, refcon, fn = cpu.arg(4), cpu.arg(5), cpu.arg(6)
        dst = self._world_fields(cpu.arg(7))
        if area_p:
            x0, y0, x1, y1 = struct.unpack(
                "<iiii", self.mem.read(area_p, 16))
        else:
            x0, y0, x1, y1 = 0, 0, dst["width"], dst["height"]
        in_px = self.rt.alloc(pixel_size, 16)
        out_px = self.rt.alloc(pixel_size, 16)
        for y in range(max(y0, 0), min(y1, dst["height"])):
            for x in range(max(x0, 0), min(x1, dst["width"])):
                s_off = src["data"] + y * src["rowbytes"] + x * pixel_size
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
        _w(mem, base + o["appl_id"], "<I", 0x46585443)   # 'FXTC'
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
        """Explicit CPU-fallback contract for GPU-capable guests.

        Public SDK guide handshake for GPU rendering: (1)
        PF_OutFlag2_SUPPORTS_GPU_RENDER_F32 in GLOBAL_SETUP/PiPL,
        (2) guest accepts a framework in PF_Cmd_GPU_DEVICE_SETUP by
        setting that flag again, (3) PF_RenderOutputFlag_
        GPU_RENDER_POSSIBLE in every SMART_PRE_RENDER; then frames
        arrive as PF_Cmd_SMART_RENDER_GPU with GPU-resident worlds
        (PF_EffectWorld.data == NULL, buffers via PF_GPUDeviceSuite
        GetGPUWorldData, kernels dispatched on the host's CUDA/
        OpenCL/Metal/DirectX device+context+queue).

        This host has no such device to offer the interpreted guest:
        what_gpu is always PF_GPU_Framework_NONE, gpu_data NULL, the
        GPU selectors are never sent, and the GPU device suite is
        not served (recorded in missing_suites).  That is exactly
        the documented opt-out outcome -- "if the effect rejects
        the GPU device it will get called for CPU render" -- so a
        conforming guest renders through SMART_RENDER/RENDER.
        Executing real kernels would require a device the guest
        binary itself can dispatch to (its statically linked CUDA
        code, runtime-compiled Metal/OpenCL shaders, ...); none
        exists inside the interpreter, and pretending otherwise
        would corrupt output, so it is not faked."""
        return {
            "declared_gpu_render_f32": self.gpu_declared_f32,
            "declared_directx": self.gpu_declared_directx,
            "offered_framework": "NONE",
            "gpu_selectors_sent": [c for c in self.call_log
                                   if c in self.GPU_CMDS],
            "gpu_render_possible_claims":
                self.gpu_render_possible_claims,
            "gpu_suite_requests": list(self.gpu_suite_requests),
            "render_path": "cpu",
        }

    def send(self, cmd_name, output_addr=0, extra=0, input_layer=None,
             max_steps=50_000_000):
        if cmd_name in self.GPU_CMDS:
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

    def render(self, pixels, width, height, float_pixels=True):
        """pixels: list of (a,r,g,b) floats, or bytes for 8bpc ARGB.
        Returns output in the same form.  SmartFX effects
        (PF_OutFlag2_SUPPORTS_SMART_RENDER, 1<<10) go through
        smart_render instead of the legacy sequence."""
        if getattr(self, "global_out_flags2", 0) & pf_abi.PF_OUT_FLAG2[
                "SUPPORTS_SMART_RENDER"]:
            return self.smart_render(pixels, width, height, float_pixels)
        self.width, self.height = width, height
        px_size = 16 if float_pixels else 4
        rowbytes = width * px_size
        in_data = self.rt.alloc(rowbytes * height, 16)
        out_data = self.rt.alloc(rowbytes * height, 16)
        if float_pixels:
            raw = b"".join(struct.pack("<ffff", *p) for p in pixels)
        else:
            raw = bytes(pixels)
        self.mem.write(in_data, raw)
        flags = 1 if float_pixels else 0        # DEEP for float/deep
        self.send("FRAME_SETUP",
                  input_layer=(in_data, width, height, rowbytes, flags))
        out_w = self.out["width"] or width
        out_h = self.out["height"] or height
        if (out_w, out_h) != (width, height):
            rowbytes = out_w * px_size
            self.rt.free(out_data)
            out_data = self.rt.alloc(rowbytes * out_h, 16)
        pf_abi.write_layer_def(self.mem, self.output_addr, out_data,
                               out_w, out_h, rowbytes,
                               world_flags=flags | 2)
        try:
            self.send("RENDER", output_addr=self.output_addr,
                      input_layer=(in_data, width, height,
                                   width * px_size, flags))
        finally:
            self.send("FRAME_SETDOWN", output_addr=self.output_addr,
                      input_layer=(in_data, width, height,
                                   width * px_size, flags))
        raw = self.mem.read(out_data, rowbytes * out_h)
        self.rt.free(in_data)
        self.rt.free(out_data)
        if float_pixels:
            return [struct.unpack_from("<ffff", raw, i * 16)
                    for i in range(out_w * out_h)]
        return raw

    def smart_render(self, pixels, width, height, float_pixels=True):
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
        self.width, self.height = width, height
        px_size = 16 if float_pixels else 4
        rowbytes = width * px_size
        in_data = self.rt.alloc(rowbytes * height, 16)
        out_data = self.rt.alloc(rowbytes * height, 16)
        raw = (b"".join(struct.pack("<ffff", *p) for p in pixels)
               if float_pixels else bytes(pixels))
        self.mem.write(in_data, raw)
        flags = 1 if float_pixels else 0
        self.smart_checkouts = {}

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

        def cb_checkout_pixels(cpu):
            # (effect_ref, checkout_id, PF_EffectWorld **pixels)
            world_pp = cpu.arg(2)
            if world_pp:
                world = self.rt.alloc(pf_abi.LAYER_DEF[1] + 64, 16)
                pf_abi.write_layer_def(
                    self.mem, world, in_data, width, height, rowbytes,
                    world_flags=flags)
                _w(self.mem, world_pp, "<Q", world)
            cpu.set_return(PF_ERR_NONE)

        def cb_checkout_output(cpu):
            # (effect_ref, PF_EffectWorld **output)
            world_pp = cpu.arg(1)
            if world_pp:
                world = self.rt.alloc(pf_abi.LAYER_DEF[1] + 64, 16)
                pf_abi.write_layer_def(
                    self.mem, world, out_data, width, height, rowbytes,
                    world_flags=flags | 2)
                _w(self.mem, world_pp, "<Q", world)
            cpu.set_return(PF_ERR_NONE)

        pre_cb = self._table([cb_checkout_layer,
                              self._stub("pre.GuidMixInPtr")])
        smart_cb = self._table([cb_checkout_pixels,
                                self._stub("smart.checkin_layer_pixels"),
                                cb_checkout_output])
        pre_input = self.rt.alloc(128, 16)
        write_request(pre_input)
        _w(self.mem, pre_input + 44, "<h", 32 if float_pixels else 8)
        # PF_PreRenderInput GPU tail: gpu_data=NULL, what_gpu=NONE,
        # device_index=0 -- no GPU device is offered, so the guest
        # must not claim GPU_RENDER_POSSIBLE for this frame and the
        # render below is the CPU SMART_RENDER (never
        # SMART_RENDER_GPU).  A claim anyway is recorded, not
        # honoured.
        _w(self.mem, pre_input + 48, "<Q", 0)
        _w(self.mem, pre_input + 56, "<i",
           pf_abi.PF_GPU_FRAMEWORK["NONE"])
        _w(self.mem, pre_input + 60, "<I", 0)
        pre_output = self.rt.alloc(64, 16)
        self.mem.write(pre_output, bytes(64))
        pre_extra = self.rt.alloc(24, 16)
        for i, v in enumerate((pre_input, pre_output, pre_cb)):
            _w(self.mem, pre_extra + 8 * i, "<Q", v)
        self.send("SMART_PRE_RENDER", extra=pre_extra,
                  input_layer=(in_data, width, height, rowbytes, flags))
        self.smart_pre_output_raw = self.mem.read(pre_output, 64)
        # PF_PreRenderOutput.flags (short at 34, after the two rects
        # and solid/reserved bytes).  GPU_RENDER_POSSIBLE claimed
        # while what_gpu=NONE is a guest contract violation; count
        # it and still render on CPU.
        self.smart_pre_flags = _r(self.mem, pre_output + 34, "<h")
        if self.smart_pre_flags & pf_abi.PF_RENDER_OUTPUT_FLAG[
                "GPU_RENDER_POSSIBLE"]:
            self.gpu_render_possible_claims += 1
        pre_render_data = _r(self.mem, pre_output + 40, "<Q")
        delete_func = _r(self.mem, pre_output + 48, "<Q")
        self.smart_pre_data_raw = self.mem.read(pre_render_data, 0x350) if pre_render_data else b''
        self.smart_result_rect = tuple(
            _r(self.mem, pre_output + 4 * i, "<i") for i in range(4))
        self.smart_max_result_rect = tuple(
            _r(self.mem, pre_output + 16 + 4 * i, "<i") for i in range(4))

        smart_input = self.rt.alloc(128, 16)
        write_request(smart_input)
        _w(self.mem, smart_input + 44, "<h", 32 if float_pixels else 8)
        _w(self.mem, smart_input + 48, "<Q", pre_render_data)
        # PF_SmartRenderInput GPU tail, same NONE contract as above.
        _w(self.mem, smart_input + 56, "<Q", 0)
        _w(self.mem, smart_input + 64, "<i",
           pf_abi.PF_GPU_FRAMEWORK["NONE"])
        _w(self.mem, smart_input + 68, "<I", 0)
        smart_extra = self.rt.alloc(16, 16)
        _w(self.mem, smart_extra, "<Q", smart_input)
        _w(self.mem, smart_extra + 8, "<Q", smart_cb)
        self.send("SMART_RENDER", extra=smart_extra,
                  input_layer=(in_data, width, height, rowbytes, flags))
        if delete_func and pre_render_data:
            try:
                self.rt.call_guest(delete_func, [pre_render_data])
            except Exception:
                pass
        raw = self.mem.read(out_data, rowbytes * height)
        self.rt.free(in_data)
        self.rt.free(out_data)
        if float_pixels:
            return [struct.unpack_from("<ffff", raw, i * 16)
                    for i in range(width * height)]
        return raw

    def shutdown(self):
        for cmd in ("SEQUENCE_SETDOWN", "GLOBAL_SETDOWN"):
            try:
                self.send(cmd)
            except Exception:
                pass
