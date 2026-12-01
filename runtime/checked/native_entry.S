// Fixed ABI transfers for the entry table. Both calls accept an address as
// their only input and use the target's Dew scalar convention for the jump.
.text
.globl dd_call_main, dd_call_before_run
dd_call_main:
dd_call_before_run:
#if defined(__x86_64__)
    jmp *%rdi
#elif defined(__aarch64__)
    br x0
#elif defined(__riscv)
    jr a0
#else
#error unsupported checked command architecture
#endif
.section .note.GNU-stack,"",%progbits
