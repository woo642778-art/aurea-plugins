"""Emulated GPU device for AE guests: OpenCL kernel intercept + subset
execution (2026-12-29).  Original code, public-documentation based.

Why OpenCL first
----------------
Of the four AE GPU frameworks, OpenCL is the only one whose kernel
registration crosses a plain C import boundary with the kernel
*source text* attached (clCreateProgramWithSource -> clBuildProgram
-> clCreateKernel -> clSetKernelArg -> clEnqueueNDRangeKernel).
That makes it interceptable inside the interpreter: the host can
capture the source, validate it, own the buffers (cl_mem is an
opaque handle the guest must not dereference), and execute the
dispatch.  The other frameworks do not offer that seam:

* CUDA: kernels are nvcc-compiled fatbins statically linked into
  the guest; dispatch is cuLaunchKernel on an opaque CUfunction.
  Executing that means a PTX/SASS interpreter -- not done here.
* Metal: dispatch is Objective-C messages to MTLDevice/queue/
  encoder objects; shader source does cross, but through ObjC.
* DirectX 12: COM vtables + DXBC/DXIL shader blobs.

So this module is an *emulated OpenCL device*, not a GPU.  It is
opt-in: the default host still offers what_gpu=NONE and guests
render on CPU (test_gpu_fallback.py).  When a host offers this
device (NativeAEHost(gpu_framework="OPENCL", gpu_device=...)),
the guest's own GPU code path runs: GPU_DEVICE_SETUP, kernel
registration, SMART_RENDER_GPU with data=NULL worlds whose buffers
live here, BGRA128 lane order.  Dispatch executes synchronously
on the host CPU through the OpenCL-C subset interpreter below.

Honesty bounds (measured, not implied)
--------------------------------------
* Only the documented kernel subset executes.  Anything outside
  it (images/samplers, __local, barrier, atomics, structs,
  pointer arithmetic, ...) fails clBuildProgram with
  CL_BUILD_PROGRAM_FAILURE and a build log naming the construct,
  so a conforming guest declines the device and falls back to
  CPU instead of producing wrong pixels.  Nothing is silently
  approximated.
* Buffers are host bytearrays.  Out-of-bounds kernel access
  (undefined behaviour on a real GPU) raises here.
* Float arithmetic is rounded to float32 after each operation;
  integer division/modulo follow C truncation.  This is not a
  bit-exact model of any vendor GPU (no FMA contraction, no
  fast-math); results can differ in the last ulp from hardware.
* Performance is interpreter-class: suitable for correctness
  measurement on small frames, not device playback.
"""
from __future__ import annotations

import math
import re
import struct

# OpenCL error codes used here (public OpenCL specification values).
CL_SUCCESS = 0
CL_DEVICE_NOT_FOUND = -1
CL_OUT_OF_RESOURCES = -5
CL_BUILD_PROGRAM_FAILURE = -11
CL_INVALID_VALUE = -30
CL_INVALID_DEVICE = -33
CL_INVALID_CONTEXT = -34
CL_INVALID_COMMAND_QUEUE = -36
CL_INVALID_MEM_OBJECT = -38
CL_INVALID_PROGRAM = -44
CL_INVALID_PROGRAM_EXECUTABLE = -45
CL_INVALID_KERNEL_NAME = -46
CL_INVALID_KERNEL = -48
CL_INVALID_ARG_INDEX = -49
CL_INVALID_ARG_VALUE = -50
CL_INVALID_ARG_SIZE = -51
CL_INVALID_KERNEL_ARGS = -52
CL_INVALID_WORK_DIMENSION = -53
CL_INVALID_GLOBAL_WORK_SIZE = -63

MAX_WORK_ITEMS = 4_000_000
MAX_LOOP_ITERATIONS = 1_000_000


class UnsupportedKernel(Exception):
    """Kernel source uses a construct outside the executed subset."""


class KernelExecutionError(Exception):
    """Dispatch failed at run time (bounds, arg mismatch, caps)."""


def _f32(v):
    try:
        return struct.unpack("<f", struct.pack("<f", float(v)))[0]
    except OverflowError:
        return math.inf if v > 0 else -math.inf


# ------------------------------------------------------------------ values
# A value is (kind, data): kind in {"int","uint","float","float2",
# "float3","float4","bool"}; vector data is a tuple of floats.
_VEC_LEN = {"float2": 2, "float3": 3, "float4": 4}


def _is_vec(kind):
    return kind in _VEC_LEN


def _scalar(v):
    kind, data = v
    if _is_vec(kind):
        raise KernelExecutionError(f"vector {kind} used as scalar")
    return data


def _broadcast(a, b):
    """Return (kind, list_a, list_b) componentwise operands."""
    ka, da = a
    kb, db = b
    if _is_vec(ka) and _is_vec(kb):
        if ka != kb:
            raise KernelExecutionError(f"vector size mismatch {ka}/{kb}")
        return ka, list(da), list(db)
    if _is_vec(ka):
        return ka, list(da), [db] * _VEC_LEN[ka]
    if _is_vec(kb):
        return kb, [da] * _VEC_LEN[kb], list(db)
    return None, [da], [db]


def _arith(op, a, b):
    ka, kb = a[0], b[0]
    vec_kind, la, lb = _broadcast(a, b)
    is_float = "float" in ka or "float" in kb
    out = []
    for x, y in zip(la, lb):
        if is_float:
            x, y = float(x), float(y)
            if op == "+":
                r = x + y
            elif op == "-":
                r = x - y
            elif op == "*":
                r = x * y
            elif op == "/":
                r = _fdiv(x, y)
            elif op == "%":
                r = math.fmod(x, y) if y != 0 else math.nan
            else:
                raise KernelExecutionError(f"bad float op {op}")
            out.append(_f32(r))
        else:
            x, y = int(x), int(y)
            if op == "+":
                r = x + y
            elif op == "-":
                r = x - y
            elif op == "*":
                r = x * y
            elif op == "/":
                if y == 0:
                    raise KernelExecutionError("integer division by zero")
                r = abs(x) // abs(y)
                if (x < 0) != (y < 0):
                    r = -r
            elif op == "%":
                if y == 0:
                    raise KernelExecutionError("integer modulo by zero")
                r = abs(x) % abs(y)
                if x < 0:
                    r = -r
            elif op == "<<":
                r = x << (y & 31)
            elif op == ">>":
                r = x >> (y & 31)
            elif op == "&":
                r = x & y
            elif op == "|":
                r = x | y
            elif op == "^":
                r = x ^ y
            else:
                raise KernelExecutionError(f"bad int op {op}")
            out.append(r)
    if vec_kind:
        return (vec_kind, tuple(out))
    if is_float:
        return ("float", out[0])
    kind = "uint" if "uint" in (ka, kb) else "int"
    return (kind, _wrap_int(out[0], kind))


def _fdiv(x, y):
    if y == 0.0:
        if x == 0.0 or math.isnan(x):
            return math.nan
        return math.copysign(math.inf, x) * math.copysign(1.0, y)
    return x / y


def _wrap_int(v, kind):
    if kind == "uint":
        return v & 0xFFFFFFFF
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >> 31 else v


def _compare(op, a, b):
    vec_kind, la, lb = _broadcast(a, b)
    out = []
    for x, y in zip(la, lb):
        if op == "<":
            r = x < y
        elif op == "<=":
            r = x <= y
        elif op == ">":
            r = x > y
        elif op == ">=":
            r = x >= y
        elif op == "==":
            r = x == y
        elif op == "!=":
            r = x != y
        else:
            raise KernelExecutionError(f"bad compare {op}")
        out.append(1 if r else 0)
    if vec_kind:
        # OpenCL vector compare yields an int vector of -1/0 lanes.
        return ("boolvec", tuple(out))
    return ("bool", bool(out[0]))


def _convert(kind, v):
    """Cast value v to scalar/vector kind (C conversion rules)."""
    if _is_vec(kind):
        n = _VEC_LEN[kind]
        if _is_vec(v[0]):
            data = list(v[1])[:n]
            data += [0.0] * (n - len(data))
        else:
            data = [float(_scalar(v))] * n
        return (kind, tuple(_f32(x) for x in data))
    x = _scalar(v)
    if kind == "float":
        return ("float", _f32(x))
    if kind in ("int", "uint", "long", "size_t"):
        if isinstance(x, float):
            if math.isnan(x):
                x = 0
            elif math.isinf(x):
                x = 0x7FFFFFFF if x > 0 else -0x80000000
            else:
                x = int(x)          # truncates toward zero
        return ("uint" if kind in ("uint", "size_t") else "int",
                _wrap_int(int(x), "uint" if kind in ("uint", "size_t")
                          else "int"))
    if kind == "bool":
        return ("bool", bool(x))
    raise UnsupportedKernel(f"cast to {kind}")


# ------------------------------------------------------------------ lexer
_TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<num>0[xX][0-9a-fA-F]+[uUlL]*|\d+\.\d*(?:[eE][+-]?\d+)?[fF]?
           |\.\d+(?:[eE][+-]?\d+)?[fF]?|\d+(?:[eE][+-]?\d+)[fF]?
           |\d+[uUlL]*)
  | (?P<ident>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<op><<|>>|<=|>=|==|!=|&&|\|\||\+=|-=|\*=|/=|%=|&=|\|=|\^=
           |<<=|>>=|\+\+|--|->|[+\-*/%<>=!&|^~?:;,()\[\]{} .])
""", re.VERBOSE)


def _strip_and_defines(source):
    source = re.sub(r"/\*.*?\*/", " ", source, flags=re.S)
    source = re.sub(r"//[^\n]*", " ", source)
    defines = {}
    lines = []
    for line in source.splitlines():
        m = re.match(r"\s*#\s*define\s+([A-Za-z_]\w*)(\([^)]*\))?\s*(.*)$",
                     line)
        if m:
            if m.group(2):
                raise UnsupportedKernel(
                    f"function-like macro {m.group(1)}")
            defines[m.group(1)] = m.group(3).strip()
            continue
        if re.match(r"\s*#", line):
            continue            # #pragma / #include: no effect here
        lines.append(line)
    return "\n".join(lines), defines


def _tokenize(source):
    body, defines = _strip_and_defines(source)
    toks = []
    pos = 0
    while pos < len(body):
        m = _TOKEN_RE.match(body, pos)
        if not m:
            raise UnsupportedKernel(
                f"unlexable character {body[pos]!r} in kernel source")
        pos = m.end()
        kind = m.lastgroup
        text = m.group()
        if kind == "ws":
            continue
        if kind == "ident" and text in defines:
            sub = _tokenize(defines[text])[:-1] \
                if defines[text] else []
            toks.extend(sub)
            continue
        toks.append((kind, text))
    toks.append(("eof", ""))
    return toks


# ------------------------------------------------------------------ parser
# AST nodes are tuples.  Statements: ("decl",type,name,init|None),
# ("assign",lvalue,op,expr), ("expr",expr), ("if",cond,then,else),
# ("for",init,cond,step,body), ("while",cond,body), ("return",),
# ("break",), ("continue",), ("block",[stmts])
# Exprs: ("num",value), ("var",name), ("bin",op,a,b), ("un",op,a),
# ("pre"/"post",op,name), ("call",name,[args]), ("index",name,idx),
# ("swizzle",expr,comps), ("cast",type,expr), ("ctor",type,[args]),
# ("ternary",c,a,b)
_TYPES = {"float", "float2", "float3", "float4", "int", "uint",
          "long", "size_t", "bool", "uchar", "char", "short",
          "ushort", "double"}
_QUALIFIERS = {"__global", "global", "__constant", "constant",
               "__local", "local", "__private", "private", "const",
               "restrict", "__restrict", "volatile", "inline", "__read_only",
               "__write_only", "read_only", "write_only",
               "__inline", "static"}


class _Parser:
    def __init__(self, toks):
        self.toks = toks
        self.i = 0

    def peek(self, ahead=0):
        return self.toks[min(self.i + ahead, len(self.toks) - 1)]

    def next(self):
        tok = self.toks[self.i]
        self.i += 1
        return tok

    def expect(self, text):
        kind, got = self.next()
        if got != text:
            raise UnsupportedKernel(f"expected {text!r}, got {got!r}")

    def accept(self, text):
        if self.peek()[1] == text:
            self.i += 1
            return True
        return False

    # -- program level -------------------------------------------------
    def parse_program(self):
        kernels = {}
        helpers = {}
        while self.peek()[0] != "eof":
            is_kernel = False
            while self.peek()[1] in ("__kernel", "kernel",
                                     "__attribute__"):
                if self.peek()[1] == "__attribute__":
                    raise UnsupportedKernel("__attribute__")
                is_kernel = True
                self.next()
            # return type
            ret = self._parse_type(allow_void=True)
            name_tok = self.next()
            if name_tok[0] != "ident":
                raise UnsupportedKernel(
                    f"expected function name, got {name_tok[1]!r}")
            name = name_tok[1]
            self.expect("(")
            params = self._parse_params(is_kernel)
            self.expect(")")
            if self.accept(";"):
                continue        # prototype: no body to execute
            body = self._parse_block()
            entry = {"name": name, "ret": ret, "params": params,
                     "body": body, "kernel": is_kernel}
            (kernels if is_kernel else helpers)[name] = entry
        if not kernels:
            raise UnsupportedKernel("no __kernel function in source")
        return kernels, helpers

    def _parse_type(self, allow_void=False):
        quals = []
        while self.peek()[1] in _QUALIFIERS:
            quals.append(self.next()[1])
        kind, text = self.next()
        if text == "void" and allow_void:
            return ("void", quals, False)
        if text not in _TYPES:
            raise UnsupportedKernel(f"unsupported type {text!r}")
        if text == "double":
            raise UnsupportedKernel("double (device is float32-only)")
        is_ptr = self.accept("*")
        return (text, quals, is_ptr)

    def _parse_params(self, is_kernel):
        params = []
        if self.peek()[1] == ")" or self.peek()[1] == "void" \
                and self.peek(1)[1] == ")":
            if self.peek()[1] == "void":
                self.next()
            return params
        while True:
            type_name, quals, is_ptr = self._parse_type()
            name = self.next()
            if name[0] != "ident":
                raise UnsupportedKernel("parameter without a name")
            if self.accept("["):
                raise UnsupportedKernel("array parameter")
            if is_ptr:
                if "__local" in quals or "local" in quals:
                    raise UnsupportedKernel("__local parameter")
                if "__constant" in quals or "constant" in quals:
                    raise UnsupportedKernel("__constant parameter")
                if type_name not in ("float4", "float", "int", "uint"):
                    raise UnsupportedKernel(
                        f"buffer element type {type_name}")
            elif type_name in ("float2", "float3", "float4"):
                raise UnsupportedKernel(
                    f"by-value vector parameter {type_name}")
            params.append({"type": type_name, "quals": quals,
                           "ptr": is_ptr, "name": name[1]})
            if not self.accept(","):
                break
        return params

    # -- statements ----------------------------------------------------
    def _parse_block(self):
        self.expect("{")
        stmts = []
        while self.peek()[1] != "}":
            if self.peek()[0] == "eof":
                raise UnsupportedKernel("unterminated block")
            stmts.append(self._parse_stmt())
        self.expect("}")
        return ("block", stmts)

    def _starts_decl(self):
        i = self.i
        while self.toks[i][1] in _QUALIFIERS:
            i += 1
        return self.toks[i][1] in _TYPES

    def _parse_stmt(self):
        text = self.peek()[1]
        if text == "{":
            return self._parse_block()
        if text == ";":
            self.next()
            return ("block", [])
        if text == "if":
            self.next()
            self.expect("(")
            cond = self._parse_expr()
            self.expect(")")
            then = self._parse_stmt()
            otherwise = None
            if self.accept("else"):
                otherwise = self._parse_stmt()
            return ("if", cond, then, otherwise)
        if text == "for":
            self.next()
            self.expect("(")
            if self.peek()[1] == ";":
                self.next()
                init = ("block", [])
            elif self._starts_decl():
                init = self._parse_decl()
            else:
                init = ("expr", self._parse_expr())
                self.expect(";")
            cond = None if self.peek()[1] == ";" else self._parse_expr()
            self.expect(";")
            step = None if self.peek()[1] == ")" else self._parse_expr()
            self.expect(")")
            return ("for", init, cond, step, self._parse_stmt())
        if text == "while":
            self.next()
            self.expect("(")
            cond = self._parse_expr()
            self.expect(")")
            return ("while", cond, self._parse_stmt())
        if text in ("return", "break", "continue"):
            self.next()
            if text == "return" and self.peek()[1] != ";":
                raise UnsupportedKernel("return with a value in kernel")
            self.expect(";")
            return (text,)
        if text in ("do", "switch", "goto"):
            raise UnsupportedKernel(f"{text} statement")
        if self._starts_decl():
            return self._parse_decl()
        expr = self._parse_expr()
        self.expect(";")
        return ("expr", expr)

    def _parse_decl(self):
        type_name, quals, is_ptr = self._parse_type()
        if is_ptr:
            raise UnsupportedKernel("local pointer variable")
        decls = []
        while True:
            name = self.next()
            if name[0] != "ident":
                raise UnsupportedKernel("declaration without a name")
            if self.accept("["):
                raise UnsupportedKernel("local array")
            init = None
            if self.accept("="):
                init = self._parse_assign_expr()
            decls.append(("decl", type_name, name[1], init))
            if not self.accept(","):
                break
        self.expect(";")
        return decls[0] if len(decls) == 1 else ("block", decls)

    # -- expressions ---------------------------------------------------
    def _parse_expr(self):
        return self._parse_assign_expr()

    def _parse_assign_expr(self):
        lhs = self._parse_ternary()
        if self.peek()[1] in ("=", "+=", "-=", "*=", "/=", "%=",
                              "&=", "|=", "^=", "<<=", ">>="):
            op = self.next()[1]
            if lhs[0] not in ("var", "index", "swizzle"):
                raise UnsupportedKernel("assignment to non-lvalue")
            rhs = self._parse_assign_expr()
            return ("assign_expr", lhs, op, rhs)
        return lhs

    def _parse_ternary(self):
        cond = self._parse_binary(0)
        if self.accept("?"):
            yes = self._parse_assign_expr()
            self.expect(":")
            no = self._parse_ternary()
            return ("ternary", cond, yes, no)
        return cond

    _BIN_LEVELS = [
        ("||",), ("&&",), ("|",), ("^",), ("&",),
        ("==", "!="), ("<", "<=", ">", ">="), ("<<", ">>"),
        ("+", "-"), ("*", "/", "%"),
    ]

    def _parse_binary(self, level):
        if level >= len(self._BIN_LEVELS):
            return self._parse_unary()
        left = self._parse_binary(level + 1)
        while self.peek()[1] in self._BIN_LEVELS[level]:
            op = self.next()[1]
            right = self._parse_binary(level + 1)
            left = ("bin", op, left, right)
        return left

    def _parse_unary(self):
        text = self.peek()[1]
        if text in ("-", "+", "!", "~"):
            self.next()
            return ("un", text, self._parse_unary())
        if text in ("++", "--"):
            self.next()
            operand = self._parse_unary()
            if operand[0] != "var":
                raise UnsupportedKernel(f"prefix {text} on non-variable")
            return ("pre", text, operand[1])
        if text == "(":
            # cast or constructor: (type)expr / (float4)(a,b,c,d)
            save = self.i
            self.next()
            if self.peek()[1] in _TYPES and self.peek(1)[1] == ")":
                type_name = self.next()[1]
                self.expect(")")
                if self.peek()[1] == "(" and _is_vec(type_name):
                    self.next()
                    args = []
                    if self.peek()[1] != ")":
                        while True:
                            args.append(self._parse_assign_expr())
                            if not self.accept(","):
                                break
                    self.expect(")")
                    return ("ctor", type_name, args)
                return ("cast", type_name, self._parse_unary())
            self.i = save
        return self._parse_postfix()

    def _parse_postfix(self):
        expr = self._parse_primary()
        while True:
            text = self.peek()[1]
            if text == "[":
                if expr[0] != "var":
                    raise UnsupportedKernel("indexing a non-buffer")
                self.next()
                idx = self._parse_expr()
                self.expect("]")
                expr = ("index", expr[1], idx)
            elif text == ".":
                self.next()
                comp = self.next()
                if comp[0] not in ("ident", "num"):
                    raise UnsupportedKernel("bad swizzle")
                expr = ("swizzle", expr, comp[1])
            elif text in ("++", "--"):
                self.next()
                if expr[0] != "var":
                    raise UnsupportedKernel(f"postfix {text} on non-var")
                expr = ("post", text, expr[1])
            else:
                return expr

    def _parse_primary(self):
        kind, text = self.next()
        if kind == "num":
            return ("num", _parse_number(text))
        if text == "(":
            expr = self._parse_expr()
            self.expect(")")
            return expr
        if kind == "ident":
            if self.peek()[1] == "(":
                self.next()
                args = []
                if self.peek()[1] != ")":
                    while True:
                        args.append(self._parse_assign_expr())
                        if not self.accept(","):
                            break
                self.expect(")")
                if text in _TYPES and _is_vec(text):
                    return ("ctor", text, args)
                return ("call", text, args)
            return ("var", text)
        raise UnsupportedKernel(f"unexpected token {text!r}")


def _parse_number(text):
    low = text.lower()
    if low.startswith("0x"):
        digits = re.match(r"0x[0-9a-f]+", low).group(0)
        return ("uint" if "u" in low[len(digits):] else "int",
                int(digits, 16))
    if any(c in low for c in ".e") or low.endswith("f"):
        return ("float", _f32(float(low.rstrip("f"))))
    digits = re.match(r"\d+", low).group(0)
    suffix = low[len(digits):]
    return ("uint" if "u" in suffix else "int", int(digits))


# ------------------------------------------------------------------ executor
class _Return(Exception):
    pass


class _Break(Exception):
    pass


class _Continue(Exception):
    pass


_CONSTANTS = {
    "M_PI": ("float", _f32(math.pi)),
    "M_PI_F": ("float", _f32(math.pi)),
    "M_E": ("float", _f32(math.e)),
    "true": ("bool", True),
    "false": ("bool", False),
}

_SWIZZLE = {}
for _i, _c in enumerate("xyzw"):
    _SWIZZLE[_c] = _i
for _i, _c in enumerate("rgba"):
    _SWIZZLE[_c] = _i
for _i in range(4):
    _SWIZZLE[f"s{_i}"] = _i
    _SWIZZLE[f"S{_i}"] = _i


class _WorkItem:
    def __init__(self, device, kernel, args, gid, gsize, lsize):
        self.device = device
        self.kernel = kernel
        self.env = {}
        self.buffers = {}       # param name -> (mem_obj, elem_type)
        for param, value in zip(kernel["params"], args):
            if param["ptr"]:
                self.buffers[param["name"]] = (value, param["type"])
            else:
                self.env[param["name"]] = _convert(param["type"], value)
        self.gid = gid
        self.gsize = gsize
        self.lsize = lsize
        self.loop_count = 0

    # -- buffer access -------------------------------------------------
    def _elem(self, name, index):
        mem, elem_type = self.buffers[name]
        idx = int(_scalar(index))
        if elem_type == "float4":
            off = idx * 16
            if idx < 0 or off + 16 > len(mem.data):
                raise KernelExecutionError(
                    f"buffer {name}[{idx}] out of bounds "
                    f"({len(mem.data)} bytes)")
            return ("float4",
                    struct.unpack_from("<ffff", mem.data, off))
        fmt = {"float": "<f", "int": "<i", "uint": "<I"}[elem_type]
        size = struct.calcsize(fmt)
        off = idx * size
        if idx < 0 or off + size > len(mem.data):
            raise KernelExecutionError(
                f"buffer {name}[{idx}] out of bounds")
        return (elem_type, struct.unpack_from(fmt, mem.data, off)[0])

    def _store_elem(self, name, index, value):
        mem, elem_type = self.buffers[name]
        idx = int(_scalar(index))
        if elem_type == "float4":
            off = idx * 16
            if idx < 0 or off + 16 > len(mem.data):
                raise KernelExecutionError(
                    f"buffer {name}[{idx}] out of bounds")
            v = _convert("float4", value)
            struct.pack_into("<ffff", mem.data, off, *v[1])
            return v
        v = _convert(elem_type, value)
        fmt = {"float": "<f", "int": "<i", "uint": "<I"}[elem_type]
        off = idx * struct.calcsize(fmt)
        if idx < 0 or off + struct.calcsize(fmt) > len(mem.data):
            raise KernelExecutionError(
                f"buffer {name}[{idx}] out of bounds")
        struct.pack_into(fmt, mem.data, off, v[1])
        return v

    # -- statements ----------------------------------------------------
    def run(self):
        try:
            self._stmt(self.kernel["body"])
        except _Return:
            pass

    def _stmt(self, node):
        tag = node[0]
        if tag == "block":
            for stmt in node[1]:
                self._stmt(stmt)
        elif tag == "decl":
            _, type_name, name, init = node
            if init is not None:
                self.env[name] = _convert(type_name, self._expr(init))
            else:
                zero = (type_name, (0.0,) * _VEC_LEN[type_name]) \
                    if _is_vec(type_name) else \
                    _convert(type_name, ("int", 0))
                self.env[name] = zero
        elif tag == "expr":
            self._expr(node[1])
        elif tag == "if":
            cond = self._expr(node[1])
            if _scalar(cond):
                self._stmt(node[2])
            elif node[3] is not None:
                self._stmt(node[3])
        elif tag == "for":
            _, init, cond, step, body = node
            self._stmt(init)
            while cond is None or _scalar(self._expr(cond)):
                self._tick()
                try:
                    self._stmt(body)
                except _Break:
                    break
                except _Continue:
                    pass
                if step is not None:
                    self._expr(step)
        elif tag == "while":
            while _scalar(self._expr(node[1])):
                self._tick()
                try:
                    self._stmt(node[2])
                except _Break:
                    break
                except _Continue:
                    pass
        elif tag == "return":
            raise _Return()
        elif tag == "break":
            raise _Break()
        elif tag == "continue":
            raise _Continue()
        else:
            raise UnsupportedKernel(f"statement {tag}")

    def _tick(self):
        self.loop_count += 1
        if self.loop_count > MAX_LOOP_ITERATIONS:
            raise KernelExecutionError(
                f"loop iteration cap {MAX_LOOP_ITERATIONS} exceeded")

    # -- lvalues -------------------------------------------------------
    def _assign(self, lhs, op, rhs_value):
        if op != "=":
            cur = self._expr(lhs)
            rhs_value = _arith(op[:-1], cur, rhs_value)
        tag = lhs[0]
        if tag == "var":
            name = lhs[1]
            if name not in self.env:
                raise KernelExecutionError(f"assign to undeclared {name}")
            kind = self.env[name][0]
            self.env[name] = _convert(kind, rhs_value) \
                if kind != "boolvec" else rhs_value
            return self.env[name]
        if tag == "index":
            return self._store_elem(lhs[1], self._expr(lhs[2]), rhs_value)
        if tag == "swizzle":
            base, comps = lhs[1], lhs[2]
            indices = _swizzle_indices(comps)
            cur = self._expr(base)
            if not _is_vec(cur[0]):
                raise KernelExecutionError("swizzle assign on scalar")
            data = list(cur[1])
            if len(indices) == 1:
                data[indices[0]] = float(_scalar(rhs_value))
            else:
                if not _is_vec(rhs_value[0]) or \
                        len(rhs_value[1]) != len(indices):
                    raise KernelExecutionError("swizzle assign mismatch")
                for i, v in zip(indices, rhs_value[1]):
                    data[i] = float(v)
            return self._assign(base, "=", (cur[0], tuple(
                _f32(x) for x in data)))
        raise UnsupportedKernel(f"lvalue {tag}")

    # -- expressions ---------------------------------------------------
    def _expr(self, node):
        tag = node[0]
        if tag == "num":
            return node[1]
        if tag == "var":
            name = node[1]
            if name in self.env:
                return self.env[name]
            if name in _CONSTANTS:
                return _CONSTANTS[name]
            if name in self.buffers:
                raise UnsupportedKernel(
                    f"buffer {name} used as a value (pointer arithmetic)")
            raise KernelExecutionError(f"undeclared identifier {name}")
        if tag == "index":
            if node[1] not in self.buffers:
                raise KernelExecutionError(
                    f"indexing non-buffer {node[1]}")
            return self._elem(node[1], self._expr(node[2]))
        if tag == "swizzle":
            base = self._expr(node[1])
            indices = _swizzle_indices(node[2])
            if not _is_vec(base[0]):
                raise KernelExecutionError("swizzle of scalar")
            vals = [base[1][i] for i in indices]
            if len(vals) == 1:
                return ("float", vals[0])
            return (f"float{len(vals)}", tuple(vals))
        if tag == "cast":
            return _convert(node[1], self._expr(node[2]))
        if tag == "ctor":
            kind, arg_nodes = node[1], node[2]
            flat = []
            for arg in arg_nodes:
                v = self._expr(arg)
                if _is_vec(v[0]):
                    flat.extend(v[1])
                else:
                    flat.append(float(_scalar(v)))
            n = _VEC_LEN[kind]
            if len(flat) == 1:
                flat = flat * n
            if len(flat) != n:
                raise KernelExecutionError(
                    f"{kind} constructor with {len(flat)} components")
            return (kind, tuple(_f32(x) for x in flat))
        if tag == "un":
            op, v = node[1], self._expr(node[2])
            if op == "!":
                return ("bool", not _scalar(v))
            if op == "+":
                return v
            if _is_vec(v[0]):
                if op == "-":
                    return (v[0], tuple(_f32(-x) for x in v[1]))
                raise UnsupportedKernel(f"unary {op} on vector")
            if op == "-":
                if v[0] == "float":
                    return ("float", _f32(-v[1]))
                return (v[0], _wrap_int(-int(v[1]), v[0]))
            if op == "~":
                return (v[0], _wrap_int(~int(v[1]), v[0]))
            raise UnsupportedKernel(f"unary {op}")
        if tag in ("pre", "post"):
            name = node[2]
            if name not in self.env:
                raise KernelExecutionError(f"{node[1]} on undeclared")
            old = self.env[name]
            delta = 1 if node[1] == "++" else -1
            new = _arith("+" if delta > 0 else "-", old, ("int", 1))
            self.env[name] = _convert(old[0], new)
            return self.env[name] if tag == "pre" else old
        if tag == "assign_expr":
            return self._assign(node[1], node[2], self._expr(node[3]))
        if tag == "ternary":
            cond = self._expr(node[1])
            return self._expr(node[2] if _scalar(cond) else node[3])
        if tag == "bin":
            op = node[1]
            if op == "&&":
                left = self._expr(node[2])
                if not _scalar(left):
                    return ("bool", False)
                return ("bool", bool(_scalar(self._expr(node[3]))))
            if op == "||":
                left = self._expr(node[2])
                if _scalar(left):
                    return ("bool", True)
                return ("bool", bool(_scalar(self._expr(node[3]))))
            left = self._expr(node[2])
            right = self._expr(node[3])
            if op in ("<", "<=", ">", ">=", "==", "!="):
                return _compare(op, left, right)
            return _arith(op, left, right)
        if tag == "call":
            return self._call(node[1], node[2])
        raise UnsupportedKernel(f"expression {tag}")

    def _call(self, name, arg_nodes):
        if name in ("get_global_id", "get_global_size",
                    "get_local_id", "get_local_size", "get_group_id",
                    "get_num_groups", "get_work_dim"):
            if name == "get_work_dim":
                return ("uint", len(self.gsize))
            dim = int(_scalar(self._expr(arg_nodes[0])))
            if dim < 0 or dim >= 3:
                raise KernelExecutionError(f"bad dimension {dim}")
            gid = self.gid[dim] if dim < len(self.gid) else 0
            gsize = self.gsize[dim] if dim < len(self.gsize) else 1
            lsize = self.lsize[dim] if self.lsize and \
                dim < len(self.lsize) else gsize
            value = {
                "get_global_id": gid,
                "get_global_size": gsize,
                "get_local_id": gid % lsize if lsize else 0,
                "get_local_size": lsize,
                "get_group_id": gid // lsize if lsize else 0,
                "get_num_groups": (gsize + lsize - 1) // lsize
                if lsize else 1,
            }[name]
            return ("uint", value)
        args = [self._expr(a) for a in arg_nodes]
        fn = _BUILTINS.get(name)
        if fn is None:
            raise UnsupportedKernel(f"call to {name}()")
        return fn(args)


def _swizzle_indices(comps):
    # ".s0" arrives as one ident; ".xy" as "xy"; ".0" is not valid CL.
    if comps in _SWIZZLE and len(comps) > 1:
        return [_SWIZZLE[comps]]
    indices = []
    for ch in comps:
        if ch not in _SWIZZLE:
            raise UnsupportedKernel(f"swizzle component {ch!r}")
        indices.append(_SWIZZLE[ch])
    if not 1 <= len(indices) <= 4:
        raise UnsupportedKernel(f"swizzle {comps!r}")
    return indices


def _builtin_unary(fn):
    def impl(args):
        v = args[0]
        if _is_vec(v[0]):
            return (v[0], tuple(_f32(fn(float(x))) for x in v[1]))
        return ("float", _f32(fn(float(_scalar(v)))))
    return impl


def _builtin_binary(fn):
    def impl(args):
        vec_kind, la, lb = _broadcast(args[0], args[1])
        out = [_f32(fn(float(x), float(y))) for x, y in zip(la, lb)]
        return (vec_kind, tuple(out)) if vec_kind else ("float", out[0])
    return impl


def _safe(fn):
    def wrapped(x):
        try:
            return fn(x)
        except ValueError:
            return math.nan
    return wrapped


_BUILTINS = {
    "fabs": _builtin_unary(abs),
    "sqrt": _builtin_unary(_safe(math.sqrt)),
    "floor": _builtin_unary(math.floor),
    "ceil": _builtin_unary(math.ceil),
    "trunc": _builtin_unary(math.trunc),
    "round": _builtin_unary(lambda x: math.floor(x + 0.5)
                            if x >= 0 else math.ceil(x - 0.5)),
    "exp": _builtin_unary(_safe(math.exp)),
    "log": _builtin_unary(_safe(math.log)),
    "sin": _builtin_unary(math.sin),
    "cos": _builtin_unary(math.cos),
    "tan": _builtin_unary(math.tan),
    "asin": _builtin_unary(_safe(math.asin)),
    "acos": _builtin_unary(_safe(math.acos)),
    "atan": _builtin_unary(math.atan),
    "fmin": _builtin_binary(min),
    "fmax": _builtin_binary(max),
    "pow": _builtin_binary(lambda x, y: _safe(
        lambda v: math.pow(v, y))(x)),
    "atan2": _builtin_binary(math.atan2),
    "fmod": _builtin_binary(lambda x, y: math.fmod(x, y) if y else
                            math.nan),
}


def _clamp(args):
    vec_kind, la, lb = _broadcast(args[0], args[1])
    _, _, lc = _broadcast(args[0], args[2])
    if vec_kind is None and _is_vec(args[2][0]):
        vec_kind = args[2][0]
        la = la * _VEC_LEN[vec_kind]
        lb = lb * _VEC_LEN[vec_kind]
    out = [_f32(min(max(float(x), float(lo)), float(hi)))
           for x, lo, hi in zip(la, lb, lc)]
    return (vec_kind, tuple(out)) if vec_kind else ("float", out[0])


def _minmax(which):
    def impl(args):
        a, b = args
        if _is_vec(a[0]) or _is_vec(b[0]) or "float" in (a[0], b[0]):
            return _builtin_binary(which)(args)
        return (a[0], which(int(_scalar(a)), int(_scalar(b))))
    return impl


def _mix(args):
    vec_kind, la, lb = _broadcast(args[0], args[1])
    _, _, lt = _broadcast(args[0], args[2])
    out = [_f32(x + (y - x) * float(t)) for x, y, t in zip(la, lb, lt)]
    return (vec_kind, tuple(out)) if vec_kind else ("float", out[0])


def _dot(args):
    a, b = args
    if not (_is_vec(a[0]) and _is_vec(b[0])):
        raise KernelExecutionError("dot() needs vectors")
    return ("float", _f32(sum(x * y for x, y in zip(a[1], b[1]))))


def _length(args):
    a = args[0]
    if _is_vec(a[0]):
        return ("float", _f32(math.sqrt(sum(x * x for x in a[1]))))
    return ("float", _f32(abs(float(_scalar(a)))))


def _normalize(args):
    a = args[0]
    if not _is_vec(a[0]):
        raise KernelExecutionError("normalize() needs a vector")
    n = math.sqrt(sum(x * x for x in a[1]))
    if n == 0:
        return (a[0], tuple(0.0 for _ in a[1]))
    return (a[0], tuple(_f32(x / n) for x in a[1]))


_BUILTINS.update({
    "clamp": _clamp,
    "min": _minmax(min),
    "max": _minmax(max),
    "mix": _mix,
    "dot": _dot,
    "length": _length,
    "normalize": _normalize,
    "convert_float": lambda args: _convert("float", args[0]),
    "convert_int": lambda args: _convert("int", args[0]),
    "convert_uint": lambda args: _convert("uint", args[0]),
})


def compile_kernel_source(source):
    """Parse + validate.  Returns (kernels, helpers) or raises
    UnsupportedKernel naming the first construct outside the subset.
    Helper (non-kernel) functions are parsed but calls to them are
    rejected at build validation: inlining them is future work, and
    pretending otherwise would misexecute."""
    kernels, helpers = _Parser(_tokenize(source)).parse_program()
    for kernel in kernels.values():
        _validate_calls(kernel["body"], helpers)
    return kernels, helpers


def _validate_calls(node, helpers):
    if isinstance(node, tuple):
        if node and node[0] == "call":
            name = node[1]
            if name in helpers:
                raise UnsupportedKernel(
                    f"call to helper function {name}() "
                    "(not inlined by this executor)")
            if name not in _BUILTINS and not name.startswith("get_"):
                raise UnsupportedKernel(f"call to {name}()")
        for child in node[1:]:
            _validate_calls(child, helpers)
    elif isinstance(node, list):
        for child in node:
            _validate_calls(child, helpers)


# ------------------------------------------------------------------ device
_TOKEN_BASE = 0x00007F6000000000


class _Mem:
    __slots__ = ("data", "flags", "host_backed")

    def __init__(self, size, flags=0):
        self.data = bytearray(size)
        self.flags = flags
        self.host_backed = False


class _Program:
    __slots__ = ("source", "kernels", "build_log", "built")

    def __init__(self, source):
        self.source = source
        self.kernels = {}
        self.build_log = ""
        self.built = False


class _Kernel:
    __slots__ = ("program", "name", "defn", "args")

    def __init__(self, program, name, defn):
        self.program = program
        self.name = name
        self.defn = defn
        self.args = {}          # index -> (kind, value)


class EmulatedOpenCLDevice:
    """One emulated OpenCL device + context + queue, with the
    kernel-registration intercept and synchronous dispatch.

    Guest-visible handles are opaque tokens in a reserved range;
    dereferencing one in the interpreter faults, exactly as
    dereferencing a cl_mem would be invalid for a real guest.
    """

    def __init__(self):
        self._next_token = _TOKEN_BASE
        self.platform = self._token()
        self.device = self._token()
        self.context = self._token()
        self.queue = self._token()
        self.objects = {}       # token -> _Mem/_Program/_Kernel/...
        self.registered_kernels = []   # (name, source_sha, params)
        self.dispatches = []           # dicts, see enqueue_ndrange
        self.build_failures = []       # (log,)
        self.imports_installed = False

    def _token(self):
        tok = self._next_token
        self._next_token += 0x10
        return tok

    # -- buffers -------------------------------------------------------
    def create_buffer(self, size, flags=0, host_bytes=None):
        if size <= 0:
            return 0, CL_INVALID_VALUE
        mem = _Mem(size, flags)
        if host_bytes is not None:
            mem.data[:len(host_bytes)] = host_bytes[:size]
        tok = self._token()
        self.objects[tok] = mem
        return tok, CL_SUCCESS

    def buffer(self, tok):
        obj = self.objects.get(tok)
        return obj if isinstance(obj, _Mem) else None

    def release(self, tok):
        return CL_SUCCESS if self.objects.pop(tok, None) is not None \
            else CL_INVALID_VALUE

    # -- program / kernel registration intercept -----------------------
    def create_program(self, source):
        prog = _Program(source)
        tok = self._token()
        self.objects[tok] = prog
        return tok, CL_SUCCESS

    def build_program(self, tok):
        prog = self.objects.get(tok)
        if not isinstance(prog, _Program):
            return CL_INVALID_PROGRAM
        try:
            kernels, _helpers = compile_kernel_source(prog.source)
        except UnsupportedKernel as exc:
            prog.built = False
            prog.build_log = (
                "emulated OpenCL device: kernel outside executed "
                f"subset: {exc}")
            self.build_failures.append(prog.build_log)
            return CL_BUILD_PROGRAM_FAILURE
        prog.kernels = kernels
        prog.built = True
        prog.build_log = "emulated OpenCL device: build ok (subset)"
        return CL_SUCCESS

    def create_kernel(self, prog_tok, name):
        prog = self.objects.get(prog_tok)
        if not isinstance(prog, _Program):
            return 0, CL_INVALID_PROGRAM
        if not prog.built:
            return 0, CL_INVALID_PROGRAM_EXECUTABLE
        defn = prog.kernels.get(name)
        if defn is None:
            return 0, CL_INVALID_KERNEL_NAME
        kernel = _Kernel(prog, name, defn)
        tok = self._token()
        self.objects[tok] = kernel
        import hashlib
        self.registered_kernels.append({
            "name": name,
            "source_sha256": hashlib.sha256(
                prog.source.encode()).hexdigest(),
            "source_bytes": len(prog.source.encode()),
            "params": [(p["type"], p["ptr"], p["name"])
                       for p in defn["params"]],
        })
        return tok, CL_SUCCESS

    def set_kernel_arg(self, kernel_tok, index, size, raw):
        """raw: bytes the guest pointed at (size bytes)."""
        kernel = self.objects.get(kernel_tok)
        if not isinstance(kernel, _Kernel):
            return CL_INVALID_KERNEL
        params = kernel.defn["params"]
        if not 0 <= index < len(params):
            return CL_INVALID_ARG_INDEX
        param = params[index]
        if param["ptr"]:
            if size != 8 or len(raw) < 8:
                return CL_INVALID_ARG_SIZE
            mem_tok = struct.unpack_from("<Q", raw)[0]
            if self.buffer(mem_tok) is None:
                return CL_INVALID_MEM_OBJECT
            kernel.args[index] = ("mem", mem_tok)
            return CL_SUCCESS
        if param["type"] == "float":
            if size != 4:
                return CL_INVALID_ARG_SIZE
            kernel.args[index] = ("float",
                                  struct.unpack_from("<f", raw)[0])
        elif param["type"] in ("int", "uint", "long", "size_t"):
            if size not in (4, 8):
                return CL_INVALID_ARG_SIZE
            fmt = "<i" if size == 4 else "<q"
            kernel.args[index] = (param["type"],
                                  struct.unpack_from(fmt, raw)[0])
        else:
            return CL_INVALID_ARG_VALUE
        return CL_SUCCESS

    # -- dispatch ------------------------------------------------------
    def enqueue_ndrange(self, kernel_tok, global_size, global_offset=None,
                        local_size=None):
        kernel = self.objects.get(kernel_tok)
        if not isinstance(kernel, _Kernel):
            return CL_INVALID_KERNEL
        params = kernel.defn["params"]
        if len(kernel.args) != len(params):
            return CL_INVALID_KERNEL_ARGS
        dims = len(global_size)
        if not 1 <= dims <= 3 or any(s <= 0 for s in global_size):
            return CL_INVALID_GLOBAL_WORK_SIZE
        total = 1
        for s in global_size:
            total *= s
        if total > MAX_WORK_ITEMS:
            return CL_OUT_OF_RESOURCES
        offset = tuple(global_offset or (0,) * dims)
        args = []
        for i, param in enumerate(params):
            kind, value = kernel.args[i]
            if param["ptr"]:
                args.append(self.buffer(value))
            else:
                args.append((kind, value))
        record = {"kernel": kernel.name, "global_size": tuple(
            global_size), "global_offset": offset,
            "local_size": tuple(local_size) if local_size else None,
            "work_items": total, "executed": False, "error": None}
        try:
            for n in range(total):
                gid = []
                rem = n
                for d in range(dims):
                    gid.append(offset[d] + rem % global_size[d])
                    rem //= global_size[d]
                _WorkItem(self, kernel.defn, args, tuple(gid),
                          tuple(global_size),
                          tuple(local_size) if local_size else None).run()
        except (KernelExecutionError, UnsupportedKernel) as exc:
            record["error"] = str(exc)
            self.dispatches.append(record)
            raise
        record["executed"] = True
        self.dispatches.append(record)
        return CL_SUCCESS

    def report(self):
        return {
            "framework": "OPENCL",
            "emulated": True,
            "real_gpu": False,
            "imports_installed": self.imports_installed,
            "registered_kernels": list(self.registered_kernels),
            "dispatches": list(self.dispatches),
            "build_failures": list(self.build_failures),
            "live_objects": len(self.objects),
        }

    # -- guest import surface ------------------------------------------
    def install(self, runtime):
        """Register cl* imports on a PERuntime (before or after load;
        register_import patches the IAT either way)."""
        for name, fn in self._import_table(runtime).items():
            runtime.register_import(name, fn)
        self.imports_installed = True

    def _import_table(self, runtime):
        mem = runtime.mem

        def cstr(addr, limit=1 << 20):
            # Chunked: guest memory is sparse, a single 1 MiB read
            # faults on the first unmapped page past the string.
            if not addr:
                return ""
            out = bytearray()
            while len(out) < limit:
                try:
                    chunk = mem.read(addr + len(out), 256)
                except Exception:
                    break
                nul = chunk.find(b"\0")
                if nul >= 0:
                    out += chunk[:nul]
                    break
                out += chunk
            return bytes(out).decode("utf-8", "replace")

        def write_err(cpu, err_ptr, code):
            if err_ptr:
                mem.write(err_ptr, struct.pack("<i", code))

        def ret(cpu, code):
            cpu.set_return(code & 0xFFFFFFFF)

        table = {}

        def on(names):
            def deco(fn):
                for n in names.split():
                    table[n] = fn
                return fn
            return deco

        @on("clGetPlatformIDs")
        def _platforms(cpu):
            # (num_entries, platforms*, num_platforms*)
            if cpu.arg(0) and cpu.arg(1):
                mem.write(cpu.arg(1), struct.pack("<Q", self.platform))
            if cpu.arg(2):
                mem.write(cpu.arg(2), struct.pack("<I", 1))
            ret(cpu, CL_SUCCESS)

        @on("clGetDeviceIDs")
        def _devices(cpu):
            # (platform, type, num_entries, devices*, num_devices*)
            if cpu.arg(2) and cpu.arg(3):
                mem.write(cpu.arg(3), struct.pack("<Q", self.device))
            if cpu.arg(4):
                mem.write(cpu.arg(4), struct.pack("<I", 1))
            ret(cpu, CL_SUCCESS)

        @on("clCreateContext clCreateContextFromType")
        def _context(cpu):
            err_ptr = cpu.arg(4) if cpu.arg(4) else 0
            write_err(cpu, err_ptr, CL_SUCCESS)
            cpu.set_return(self.context)

        @on("clCreateCommandQueue")
        def _queue(cpu):
            # (context, device, properties, errcode_ret*)
            write_err(cpu, cpu.arg(3), CL_SUCCESS)
            cpu.set_return(self.queue)

        @on("clCreateCommandQueueWithProperties")
        def _queue_props(cpu):
            # (context, device, properties*, errcode_ret*)
            write_err(cpu, cpu.arg(3), CL_SUCCESS)
            cpu.set_return(self.queue)

        @on("clCreateProgramWithSource")
        def _program(cpu):
            # (context, count, strings**, lengths*, errcode*)
            count = cpu.arg(1)
            strings_pp, lengths_p = cpu.arg(2), cpu.arg(3)
            parts = []
            for i in range(min(count, 64)):
                ptr = struct.unpack_from(
                    "<Q", mem.read(strings_pp + 8 * i, 8))[0]
                if lengths_p:
                    length = struct.unpack_from(
                        "<Q", mem.read(lengths_p + 8 * i, 8))[0]
                    if length:
                        parts.append(mem.read(ptr, length).decode(
                            "utf-8", "replace"))
                        continue
                parts.append(cstr(ptr))
            tok, code = self.create_program("".join(parts))
            write_err(cpu, cpu.arg(4), code)
            cpu.set_return(tok)

        @on("clBuildProgram")
        def _build(cpu):
            ret(cpu, self.build_program(cpu.arg(0)))

        @on("clGetProgramBuildInfo")
        def _build_info(cpu):
            # (program, device, param, size, value*, size_ret*)
            prog = self.objects.get(cpu.arg(0))
            log = prog.build_log if isinstance(prog, _Program) else ""
            raw = log.encode() + b"\0"
            if cpu.arg(4) and cpu.arg(3):
                mem.write(cpu.arg(4), raw[:cpu.arg(3)])
            if cpu.arg(5):
                mem.write(cpu.arg(5), struct.pack("<Q", len(raw)))
            ret(cpu, CL_SUCCESS if prog else CL_INVALID_PROGRAM)

        @on("clCreateKernel")
        def _kernel(cpu):
            tok, code = self.create_kernel(cpu.arg(0), cstr(cpu.arg(1)))
            write_err(cpu, cpu.arg(2), code)
            cpu.set_return(tok)

        @on("clCreateKernelsInProgram")
        def _kernels(cpu):
            ret(cpu, CL_INVALID_VALUE)

        @on("clSetKernelArg")
        def _set_arg(cpu):
            # (kernel, index, size, value*)
            size = cpu.arg(2)
            raw = mem.read(cpu.arg(3), size) if cpu.arg(3) and size \
                else b""
            ret(cpu, self.set_kernel_arg(
                cpu.arg(0), cpu.arg(1) & 0xFFFFFFFF, size, raw))

        @on("clCreateBuffer")
        def _buffer(cpu):
            # (context, flags, size, host_ptr, errcode*)
            size = cpu.arg(2)
            host_ptr = cpu.arg(3)
            host = mem.read(host_ptr, size) if host_ptr else None
            tok, code = self.create_buffer(size, cpu.arg(1), host)
            write_err(cpu, cpu.arg(4), code)
            cpu.set_return(tok)

        @on("clEnqueueNDRangeKernel")
        def _enqueue(cpu):
            # (queue, kernel, work_dim, global_offset*,
            #  global_size*, local_size*, num_events, wait*, event*)
            dims = cpu.arg(2) & 0xFFFFFFFF

            def sizes(ptr):
                if not ptr:
                    return None
                return tuple(struct.unpack_from(
                    "<Q", mem.read(ptr + 8 * i, 8))[0]
                    for i in range(dims))
            try:
                code = self.enqueue_ndrange(
                    cpu.arg(1), sizes(cpu.arg(4)) or (),
                    sizes(cpu.arg(3)), sizes(cpu.arg(5)))
            except (KernelExecutionError, UnsupportedKernel):
                # A real device would not fault the host call for
                # kernel UB; we surface it as a dispatch error so
                # the guest sees failure instead of wrong pixels.
                code = CL_OUT_OF_RESOURCES
            if cpu.arg(8):
                mem.write(cpu.arg(8), struct.pack("<Q", self._token()))
            ret(cpu, code)

        def _read(cpu):
            buf = self.buffer(cpu.arg(1))
            if buf is None:
                ret(cpu, CL_INVALID_MEM_OBJECT)
                return
            offset, size, ptr = cpu.arg(3), cpu.arg(4), cpu.arg(5)
            if offset + size > len(buf.data):
                ret(cpu, CL_INVALID_VALUE)
                return
            mem.write(ptr, bytes(buf.data[offset:offset + size]))
            ret(cpu, CL_SUCCESS)

        def _write(cpu):
            buf = self.buffer(cpu.arg(1))
            if buf is None:
                ret(cpu, CL_INVALID_MEM_OBJECT)
                return
            offset, size, ptr = cpu.arg(3), cpu.arg(4), cpu.arg(5)
            if offset + size > len(buf.data):
                ret(cpu, CL_INVALID_VALUE)
                return
            buf.data[offset:offset + size] = mem.read(ptr, size)
            ret(cpu, CL_SUCCESS)

        table["clEnqueueReadBuffer"] = _read
        table["clEnqueueWriteBuffer"] = _write

        @on("clEnqueueCopyBuffer")
        def _copy(cpu):
            src = self.buffer(cpu.arg(1))
            dst = self.buffer(cpu.arg(2))
            if src is None or dst is None:
                ret(cpu, CL_INVALID_MEM_OBJECT)
                return
            so, do, size = cpu.arg(3), cpu.arg(4), cpu.arg(5)
            if so + size > len(src.data) or do + size > len(dst.data):
                ret(cpu, CL_INVALID_VALUE)
                return
            dst.data[do:do + size] = src.data[so:so + size]
            ret(cpu, CL_SUCCESS)

        @on("clFinish clFlush clWaitForEvents")
        def _sync(cpu):
            ret(cpu, CL_SUCCESS)

        @on("clReleaseMemObject clReleaseKernel clReleaseProgram "
            "clReleaseCommandQueue clReleaseContext clReleaseEvent "
            "clReleaseDevice")
        def _release(cpu):
            tok = cpu.arg(0)
            if tok in (self.context, self.queue, self.device,
                       self.platform):
                ret(cpu, CL_SUCCESS)    # device-owned, kept alive
                return
            ret(cpu, self.release(tok))

        @on("clRetainMemObject clRetainKernel clRetainProgram "
            "clRetainCommandQueue clRetainContext clRetainEvent")
        def _retain(cpu):
            ret(cpu, CL_SUCCESS)

        @on("clGetDeviceInfo clGetPlatformInfo")
        def _info(cpu):
            # (device/platform, param, size, value*, size_ret*)
            name = b"Emulated OpenCL Device (hostemu subset)\0"
            if cpu.arg(3) and cpu.arg(2):
                mem.write(cpu.arg(3), name[:cpu.arg(2)])
            if cpu.arg(4):
                mem.write(cpu.arg(4), struct.pack("<Q", len(name)))
            ret(cpu, CL_SUCCESS)

        return table
