/* SEH sample plugin (own code) for hostemu exception-dispatch tests.
   Built by build_sample_pe.build_exception_sample with
   clang --target=x86_64-pc-windows-msvc; RaiseException and
   __C_specific_handler are imports served by the PE runtime. */
__declspec(dllimport) void RaiseException(unsigned long code,
                                         unsigned long flags,
                                         unsigned long nparams,
                                         const unsigned long long *params);

int g_seh_finally_ran;
int g_seh_order[8];
int g_seh_order_len;

static void note(int v) { g_seh_order[g_seh_order_len++] = v; }

static int filter_code(unsigned long want, void *pointers)
{
    /* EXCEPTION_POINTERS { EXCEPTION_RECORD *record; CONTEXT *ctx; }
       EXCEPTION_RECORD first dword is the exception code. */
    unsigned long code = **(unsigned long **)pointers;
    return code == want ? 1 : 0;   /* EXCEPTION_EXECUTE_HANDLER */
}

__declspec(dllexport) int seh_raise_test(void)
{
    g_seh_finally_ran = 0;
    __try {
        __try {
            RaiseException(0xE0000001UL, 0, 0, (void *)0);
            return -1;
        } __finally {
            g_seh_finally_ran = 1;
            note(1);
        }
    } __except (filter_code(0xE0000001UL, _exception_info())) {
        note(2);
        return 100 + g_seh_finally_ran;
    }
    return -2;
}

static int divide_int(int a, int b) { return a / b; }

__declspec(dllexport) int seh_div0_test(int zero)
{
    __try {
        return divide_int(100, zero);
    } __except (filter_code(0xC0000094UL, _exception_info())) {
        return 7;
    }
}

static void inner_raise(void)
{
    RaiseException(0xE0000002UL, 0, 0, (void *)0);
}

__declspec(dllexport) int seh_nested_test(void)
{
    g_seh_order_len = 0;
    __try {
        __try {
            inner_raise();
        } __finally {
            note(10);
        }
    } __except (1) {
        note(20);
        return g_seh_order_len == 2 && g_seh_order[0] == 10 &&
                       g_seh_order[1] == 20
                   ? 55
                   : -3;
    }
    return -4;
}

__declspec(dllexport) int seh_unhandled_test(void)
{
    __try {
        RaiseException(0xE0000003UL, 0, 0, (void *)0);
    } __except (filter_code(0xE0009999UL, _exception_info())) {
        return -5;
    }
    return -6;
}
