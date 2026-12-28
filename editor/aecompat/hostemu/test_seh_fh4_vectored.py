"""FuncInfo4 (__CxxFrameHandler4) and vectored-handler tests.

All guest code and exception tables below are hand-built for this
test (own machine code, own FuncInfo4 records encoded per the public
compressed-format description); no third-party binary is used.
Run: python3 -m unittest test_seh_fh4_vectored -v"""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import seh
from pe_runtime import PERuntime

BASE = 0x180000000


def enc_uint(v):
    """Encode a FuncInfo4 compressed unsigned integer."""
    if v < 0x80:
        return bytes([v << 1])
    if v < 0x4000:
        return bytes([((v & 0x3F) << 2) | 1, v >> 6])
    if v < 0x200000:
        return bytes([((v & 0x1F) << 3) | 3, (v >> 5) & 0xFF,
                      v >> 13])
    if v < 0x10000000:
        return bytes([((v & 0xF) << 4) | 7, (v >> 4) & 0xFF,
                      (v >> 12) & 0xFF, v >> 20])
    return bytes([((v & 7) << 5) | 15, (v >> 3) & 0xFF,
                  (v >> 11) & 0xFF, (v >> 19) & 0xFF, v >> 27])


class GuestImage:
    """A synthetic image mapped into a PERuntime at BASE."""

    def __init__(self):
        self.rt = PERuntime()
        self.rt.load_base = BASE
        self.rt.cpu.map_region(BASE, bytes(0x10000), "rwx")
        self.data = 0x8000          # scratch cells RVA

    def write(self, rva, blob):
        self.rt.mem.write(BASE + rva, blob)

    def cell(self, off=0):
        return struct.unpack(
            "<q", self.rt.mem.read(BASE + self.data + off, 8))[0]

    def trampoline(self, name):
        return self.rt.register_host(name, self.rt._stubs[name])

    def thunk(self, rva, name):
        """mov rax, trampoline; jmp rax  at image RVA."""
        self.write(rva, b"\x48\xB8" + struct.pack(
            "<Q", self.trampoline(name)) + b"\xFF\xE0")


def call_host(addr):
    """mov rax, addr; call rax"""
    return b"\x48\xB8" + struct.pack("<Q", addr) + b"\xFF\xD0"


class TestFuncInfo4Parse(unittest.TestCase):
    def test_compressed_uint_forms(self):
        img = GuestImage()
        for value in (0, 1, 127, 128, 0x3FFF, 0x4000, 0x1FFFFF,
                      0x200000, 0x0FFFFFFF, 0x10000000, 0xFFFFFFFF):
            blob = enc_uint(value)
            img.write(0x4000, blob)
            reader = seh._FH4Reader(img.rt, BASE + 0x4000)
            self.assertEqual(reader.uint(), value)
            self.assertEqual(reader.addr, BASE + 0x4000 + len(blob))

    def test_parse_maps_and_separated_ip(self):
        img = GuestImage()
        # unwind map at 0x4100: 2 entries (frame funclet, dtor-obj)
        e0 = enc_uint(seh.FH4_UNWIND_FRAME) + struct.pack("<I", 0x1200)
        e1 = enc_uint(seh.FH4_UNWIND_DTOR_OBJ | (len(e0) << 2)) \
            + struct.pack("<I", 0x1300) + enc_uint(0x20)
        img.write(0x4100, enc_uint(2) + e0 + e1)
        # catch blocks at 0x4200: one typed handler with continuation
        catch = enc_uint(1) + bytes([0x17]) + enc_uint(8) \
            + struct.pack("<I", 0x4300) + enc_uint(0x30) \
            + struct.pack("<I", 0x1400) + enc_uint(0x40)
        img.write(0x4200, catch)
        # try map at 0x4250
        img.write(0x4250, enc_uint(1) + enc_uint(0) + enc_uint(1)
                  + enc_uint(0) + struct.pack("<I", 0x4200))
        # separated ip maps: segment list at 0x4280, maps at 0x42A0
        img.write(0x4280, struct.pack("<IIII", 0x9000, 0x42B0,
                                      0x1000, 0x42A0) + struct.pack(
                                          "<II", 0, 0))
        img.write(0x42A0, enc_uint(2) + enc_uint(0) + enc_uint(0)
                  + enc_uint(0x20) + enc_uint(2))
        # FuncInfo4 header at 0x4000: separated|unwind|tryblock|ehs
        img.write(0x4000, bytes([0x3A]) + struct.pack(
            "<III", 0x4100, 0x4250, 0x4280))
        info = seh.CxxFuncInfo4(img.rt, BASE + 0x4000,
                                func_begin_rva=0x1000)
        self.assertEqual([e["kind"] for e in info.unwind_map],
                         [seh.FH4_UNWIND_FRAME, seh.FH4_UNWIND_DTOR_OBJ])
        self.assertEqual(info.unwind_map[1]["object_offset"], 0x20)
        tb = info.try_blocks[0]
        self.assertEqual((tb["try_low"], tb["try_high"],
                          tb["catch_level"]), (0, 1, -1))
        handler = tb["handlers"][0]
        self.assertEqual(handler["adjectives"], 8)
        self.assertEqual(handler["disp_catch_obj"], 0x30)
        self.assertEqual(handler["ret_addrs"], [0x1000 + 0x40])
        self.assertEqual(info.state_for_ip(0), -1)
        self.assertEqual(info.state_for_ip(0x1F), -1)
        self.assertEqual(info.state_for_ip(0x20), 1)


class TestFuncInfo4Dispatch(unittest.TestCase):
    """End-to-end: guest function with a FuncInfo4 record throws a
    C++ exception; local unwind (dtor-obj then frame funclet) runs,
    the catch slot receives the object, and execution resumes at the
    recorded continuation address."""

    def _build(self, ehs=True, typed=True):
        img = GuestImage()
        rt = img.rt
        # ---- guest code
        # dtor_obj (0x1300): eax=[rcx]; [data+0] += eax; ret
        img.write(0x1300, bytes([
            0x8B, 0x01,                          # mov eax,[rcx]
            0x48, 0x8D, 0x0D, 0, 0, 0, 0,        # mov rcx,[rip+..] fix
            0x01, 0x01,                          # add [rcx],eax
            0xC3]))
        img.write(0x1300 + 5, struct.pack(
            "<i", (BASE + img.data) - (BASE + 0x1300 + 9)))
        # frame funclet (0x1200): dword [data+8] += 1000; ret
        img.write(0x1200, bytes([
            0x48, 0x8D, 0x0D, 0, 0, 0, 0,
            0x81, 0x41, 0x08, 0xE8, 0x03, 0x00, 0x00,
            0xC3]))
        img.write(0x1200 + 3, struct.pack(
            "<i", (BASE + img.data) - (BASE + 0x1200 + 7)))
        # catch funclet (0x1400): ecx=[rdx+0x30]; [data+16]=ecx;
        # xor eax,eax (return 0 -> continuation address must be used)
        img.write(0x1400, bytes([
            0x8B, 0x4A, 0x30,                    # mov ecx,[rdx+0x30]
            0x4C, 0x8D, 0x05, 0, 0, 0, 0,        # lea r8,[data]
            0x41, 0x89, 0x48, 0x10,              # mov [r8+16],ecx
            0x31, 0xC0, 0xC3]))
        img.write(0x1400 + 6, struct.pack(
            "<i", (BASE + img.data) - (BASE + 0x1400 + 10)))
        # handler thunk (0x2000) -> __CxxFrameHandler4 stub
        img.thunk(0x2000, "__CxxFrameHandler4")
        # ---- type / throw info at 0x5000..
        img.write(0x5000, bytes(16) + b".?AVMyErr@@\0")
        # catchable at 0x5100
        img.write(0x5100, struct.pack("<IIiii iI".replace(" ", ""),
                                      0, 0x5000, 0, -1, 0, 4, 0))
        img.write(0x5200, struct.pack("<iI", 1, 0x5100))
        img.write(0x5300, struct.pack("<IIII", 0, 0, 0, 0x5200))
        img.write(0x5400, struct.pack("<i", 4242))   # exception object
        # ---- FuncInfo4 tables
        e0 = enc_uint(seh.FH4_UNWIND_FRAME) + struct.pack("<I", 0x1200)
        e1 = enc_uint(seh.FH4_UNWIND_DTOR_OBJ | (len(e0) << 2)) \
            + struct.pack("<I", 0x1300) + enc_uint(0x20)
        img.write(0x4100, enc_uint(2) + e0 + e1)
        if typed:
            catch = enc_uint(1) + bytes([0x17]) + enc_uint(0) \
                + struct.pack("<I", 0x5000) + enc_uint(0x30) \
                + struct.pack("<I", 0x1400) + enc_uint(0x40)
        else:
            # catch(...): header = offset|ret_addr only
            catch = enc_uint(1) + bytes([0x14]) + enc_uint(0x30) \
                + struct.pack("<I", 0x1400) + enc_uint(0x40)
        img.write(0x4200, catch)
        img.write(0x4250, enc_uint(1) + enc_uint(0) + enc_uint(1)
                  + enc_uint(0) + struct.pack("<I", 0x4200))
        # ip map: state -1 at 0, state 1 from offset 0x10
        img.write(0x4280, enc_uint(2) + enc_uint(0) + enc_uint(0)
                  + enc_uint(0x10) + enc_uint(2))
        header = 0x18 | (0x20 if ehs else 0)
        img.write(0x4000, bytes([header]) + struct.pack(
            "<III", 0x4100, 0x4250, 0x4280))
        # UNWIND_INFO at 0x4080: v1, EHANDLER|UHANDLER, prolog 4,
        # one code UWOP_ALLOC_SMALL info=8 (alloc 0x48), handler RVA,
        # then the FuncInfo4 record inline is NOT here: handler data
        # follows the handler RVA, so point the record there instead.
        unwind = bytes([1 | (3 << 3), 4, 1, 0, 4, 0x82, 0, 0]) \
            + struct.pack("<I", 0x2000) \
            + bytes([header]) + struct.pack("<III", 0x4100, 0x4250,
                                            0x4280)
        img.write(0x4080, unwind)
        rt.dispatcher.functions.append(
            seh.RuntimeFunction(0x1000, 0x1100, 0x4080))
        # ---- main at 0x1000
        code = bytearray()
        code += b"\x48\x83\xEC\x48"              # sub rsp,0x48
        # mov dword [rsp+0x20], 7   (guard object for dtor-obj)
        code += b"\xC7\x44\x24\x20\x07\x00\x00\x00"
        code += b"\x90" * (0x10 - len(code))     # pad to state-1 IP
        if typed:
            # rcx = object, rdx = throw info; call _CxxThrowException
            code += b"\x48\xB9" + struct.pack("<Q", BASE + 0x5400)
            code += b"\x48\xBA" + struct.pack("<Q", BASE + 0x5300)
            code += call_host(img.trampoline("_CxxThrowException"))
        else:
            # RaiseException(0xE0000009, 0, 0, NULL)
            code += b"\xB9\x09\x00\x00\xE0"      # mov ecx,0xE0000009
            code += b"\x31\xD2\x45\x31\xC0\x45\x31\xC9"
            code += call_host(img.trampoline("RaiseException"))
        code += b"\xB8\x6F\x00\x00\x00"          # mov eax,111 (no catch)
        code += b"\xEB\x05"                      # jmp done
        code += b"\x90" * (0x40 - len(code))      # continuation +0x40
        code += b"\xB8\x37\x00\x00\x00"          # mov eax,55 (caught)
        code += b"\x48\x83\xC4\x48\xC3"          # add rsp,0x48; ret
        img.write(0x1000, bytes(code))
        return img

    def test_cxx_throw_catch_and_local_unwind(self):
        img = self._build()
        result = img.rt.call_guest(BASE + 0x1000, [])
        self.assertEqual(result & 0xFFFFFFFF, 55)
        # dtor-obj ran with this=guard object (value 7), frame
        # funclet added 1000, catch slot received the thrown int
        self.assertEqual(img.cell(0) & 0xFFFFFFFF, 7)
        self.assertEqual(img.cell(8) & 0xFFFFFFFF, 1000)
        self.assertEqual(img.cell(16) & 0xFFFFFFFF, 4242)
        self.assertEqual(img.rt.missing_handlers, [])

    def test_eha_catch_ellipsis_for_seh_code(self):
        img = self._build(ehs=False, typed=False)
        result = img.rt.call_guest(BASE + 0x1000, [])
        self.assertEqual(result & 0xFFFFFFFF, 55)

    def test_ehs_rejects_seh_code(self):
        img = self._build(ehs=True, typed=False)
        with self.assertRaises(seh.UnhandledGuestException):
            img.rt.call_guest(BASE + 0x1000, [])


class TestVectoredHandlers(unittest.TestCase):
    def _handler(self, img, rva, note_value, resume_rva=None):
        """Vectored handler guest code: append note_value to the
        order array at data+32 (count at data+24), optionally rewrite
        the context RIP to resume_rva and return -1, else return 0."""
        code = bytearray()
        # lea rax,[data] via rip-rel (patched below)
        code += b"\x48\x8D\x05\x00\x00\x00\x00"
        # mov r8d,[rax+24]; mov dword [rax+32+r8*4], note; inc [rax+24]
        # (rcx holds EXCEPTION_POINTERS and must survive)
        code += b"\x44\x8B\x40\x18"
        code += b"\x42\xC7\x44\x80\x20" + struct.pack("<i", note_value)
        code += b"\xFF\x40\x18"
        if resume_rva is not None:
            # mov rax,[rcx+8] (context); lea rdx,[rip+resume];
            # mov [rax+0xF8],rdx; mov eax,-1; ret
            code += b"\x48\x8B\x41\x08"
            lea_at = len(code)
            code += b"\x48\x8D\x15\x00\x00\x00\x00"
            code += b"\x48\x89\x90\xF8\x00\x00\x00"
            code += b"\xB8\xFF\xFF\xFF\xFF\xC3"
            disp = (BASE + resume_rva) - (BASE + rva + lea_at + 7)
            code[lea_at + 3:lea_at + 7] = struct.pack("<i", disp)
        else:
            code += b"\x31\xC0\xC3"              # xor eax,eax; ret
        code[3:7] = struct.pack(
            "<i", (BASE + img.data) - (BASE + rva + 7))
        img.write(rva, bytes(code))
        return BASE + rva

    def _order(self, img):
        count = img.cell(24) & 0xFFFFFFFF
        return [struct.unpack(
            "<i", img.rt.mem.read(BASE + img.data + 32 + 4 * i, 4))[0]
            for i in range(count)]

    def test_order_first_insertion_and_continue_execution(self):
        img = GuestImage()
        rt = img.rt
        resume = 0x1100
        h_search = self._handler(img, 0x1500, 1)
        h_first = self._handler(img, 0x1600, 2)
        h_resume = self._handler(img, 0x1700, 3, resume_rva=resume)
        # main: add(search,last); add(first,first); add(resume,last);
        # raise; mov eax,111; jmp done; resume: mov eax,77; done: ret
        code = bytearray()
        for first, handler in ((0, h_search), (1, h_first),
                               (0, h_resume)):
            code += b"\xB9" + struct.pack("<I", first)
            code += b"\x48\xBA" + struct.pack("<Q", handler)
            code += call_host(img.trampoline(
                "AddVectoredExceptionHandler"))
        code += b"\xB9\x01\x00\x00\xE0\x31\xD2\x45\x31\xC0\x45\x31\xC9"
        code += call_host(img.trampoline("RaiseException"))
        code += b"\xB8\x6F\x00\x00\x00\xEB\x05"
        code += b"\x90" * (resume - 0x1000 - len(code))
        code += b"\xB8\x4D\x00\x00\x00\xC3"      # mov eax,77; ret
        img.write(0x1000, bytes(code))
        result = rt.call_guest(BASE + 0x1000, [])
        self.assertEqual(result & 0xFFFFFFFF, 77)
        # first-inserted handler runs first, then registration order
        self.assertEqual(self._order(img), [2, 1, 3])

    def test_remove_and_unhandled(self):
        img = GuestImage()
        rt = img.rt
        handler = self._handler(img, 0x1500, 9, resume_rva=0x1040)
        handle = rt.dispatcher.add_vectored_handler(0, handler)
        self.assertTrue(handle)
        self.assertEqual(
            rt.dispatcher.remove_vectored_handler(handle), 1)
        self.assertEqual(
            rt.dispatcher.remove_vectored_handler(handle), 0)
        code = b"\xB9\x02\x00\x00\xE0\x31\xD2\x45\x31\xC0\x45\x31\xC9" \
            + call_host(img.trampoline("RaiseException")) + b"\xC3"
        img.write(0x1000, code)
        with self.assertRaises(seh.UnhandledGuestException) as ctx:
            rt.call_guest(BASE + 0x1000, [])
        self.assertEqual(ctx.exception.code, 0xE0000002)
        self.assertEqual(self._order(img), [])

    def test_continue_handler_and_unhandled_filter(self):
        img = GuestImage()
        rt = img.rt
        resume = 0x1040
        cont = self._handler(img, 0x1500, 5, resume_rva=resume)
        rt.dispatcher.add_vectored_handler(0, cont,
                                           continue_handler=True)
        code = bytearray()
        code += b"\xB9\x03\x00\x00\xE0\x31\xD2\x45\x31\xC0\x45\x31\xC9"
        code += call_host(img.trampoline("RaiseException"))
        code += b"\xB8\x6F\x00\x00\x00\xEB\x05"
        code += b"\x90" * (resume - 0x1000 - len(code))
        code += b"\xB8\x4D\x00\x00\x00\xC3"
        img.write(0x1000, bytes(code))
        self.assertEqual(rt.call_guest(BASE + 0x1000, [])
                         & 0xFFFFFFFF, 77)
        self.assertEqual(self._order(img), [5])

        # now the unhandled filter instead of a continue handler
        img2 = GuestImage()
        filt = self._handler(img2, 0x1500, 6, resume_rva=resume)
        img2.rt._unhandled_filter = filt
        img2.write(0x1000, bytes(code))
        self.assertEqual(img2.rt.call_guest(BASE + 0x1000, [])
                         & 0xFFFFFFFF, 77)
        self.assertEqual(self._order(img2), [6])


if __name__ == "__main__":
    unittest.main(verbosity=2)
