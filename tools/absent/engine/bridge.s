// Between the C code of lazy.c and the two functions of the engine. load returns its text through x8.
.text
.global enter_load, enter_find, real_load, real_find
enter_load:                 // replaces `bl load`: x8 result, x0 runtime, x1 xml
    mov x2, x1
    mov x1, x0
    mov x0, x8
    b lazy_load
enter_find:                 // replaces the first instruction of the lookup
    b lazy_find
real_load:
    mov x8, x0
    mov x0, x1
    mov x1, x2
    b engine_load
real_find:                  // the instruction that was replaced, then the rest
    sub sp, sp, #0x60
    b engine_find_rest
