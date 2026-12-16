// Command entry, typed indirect transfers and OS callback boundaries.
#if defined(__APPLE__)
#define SYMBOL(name) _##name
#else
#define SYMBOL(name) name
#endif

.text
.globl SYMBOL(dd_call_main), SYMBOL(dd_call_before_run)
SYMBOL(dd_call_main):
SYMBOL(dd_call_before_run):
#if defined(__x86_64__)
    jmp *%rdi
#elif defined(__aarch64__)
    br x0
#endif

#if defined(__APPLE__)
.globl _main
_main:
#if defined(__x86_64__)
    mov %edi, %edi
    jmp _dd_main
#elif defined(__aarch64__)
    mov w0, w0
    b _dd_main
#endif

.globl _ddf_macos_thread_key
_ddf_macos_thread_key:
#if defined(__aarch64__)
    mrs x0, tpidrro_el0
    bic x0, x0, #7
    ret
#elif defined(__x86_64__)
    jmp _pthread_self
#endif
#include "../foundation/macos_open.inc"
#endif

.globl SYMBOL(ddc_probe_start)
#if defined(_WIN32) && defined(__x86_64__)
.seh_proc ddc_probe_start
ddc_probe_start:
    sub $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    mov (%rcx), %rax
    mov 8(%rcx), %rcx
    call *%rax
    xor %eax, %eax
    add $40, %rsp
    ret
.seh_endproc
#elif defined(__x86_64__)
SYMBOL(ddc_probe_start):
#ifdef DEW_DEBUG_UNWIND
    .cfi_startproc
#endif
    sub $8, %rsp
#ifdef DEW_DEBUG_UNWIND
    .cfi_adjust_cfa_offset 8
#endif
    mov (%rdi), %rax
    mov 8(%rdi), %rdi
    call *%rax
    xor %eax, %eax
    add $8, %rsp
#ifdef DEW_DEBUG_UNWIND
    .cfi_adjust_cfa_offset -8
#endif
    ret
#ifdef DEW_DEBUG_UNWIND
    .cfi_endproc
#endif
#elif defined(__aarch64__)
#ifdef _WIN32
.seh_proc ddc_probe_start
#endif
SYMBOL(ddc_probe_start):
#if defined(DEW_DEBUG_UNWIND) && !defined(_WIN32)
    .cfi_startproc
#endif
    stp x29, x30, [sp, #-16]!
#ifdef _WIN32
    .seh_save_fplr_x 16
    .seh_endprologue
#elif defined(DEW_DEBUG_UNWIND)
    .cfi_def_cfa_offset 16
    .cfi_offset x29, -16
    .cfi_offset x30, -8
#endif
    ldp x9, x0, [x0]
    blr x9
    mov w0, wzr
#ifdef _WIN32
    .seh_startepilogue
#endif
    ldp x29, x30, [sp], #16
#ifdef _WIN32
    .seh_save_fplr_x 16
    .seh_endepilogue
#elif defined(DEW_DEBUG_UNWIND)
    .cfi_def_cfa_offset 0
    .cfi_restore x29
    .cfi_restore x30
#endif
    ret
#ifdef _WIN32
.seh_endproc
#elif defined(DEW_DEBUG_UNWIND)
    .cfi_endproc
#endif
#endif

#ifdef _WIN32
// Keep Win32's temporary out-parameters on the invoking thread's stack.
// The inbound arguments are Dew ABI. The existing foundation thunks call
// Win32 with the system ABI and its required stack and register arguments.
.globl ddc_win_protect, ddc_win_write, dd_os_thread_key
#if defined(__x86_64__)
.seh_proc ddc_win_protect
ddc_win_protect:
    sub $8, %rsp
    .seh_stackalloc 8
    .seh_endprologue
    mov %rsp, %rcx
    call ddf_win_protect
    add $8, %rsp
    ret
.seh_endproc

.seh_proc ddc_win_write
ddc_win_write:
    sub $8, %rsp
    .seh_stackalloc 8
    .seh_endprologue
    movl $0, (%rsp)
    mov %rsp, %rcx
    xor %r8d, %r8d
    call ddf_win_write
    test %eax, %eax
    movl (%rsp), %eax
    movq $-1, %rcx
    cmovz %rcx, %rax
    add $8, %rsp
    ret
.seh_endproc

.seh_proc dd_os_thread_key
dd_os_thread_key:
    sub $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    call GetCurrentThreadId
    mov %eax, %eax
    add $40, %rsp
    ret
.seh_endproc
#elif defined(__aarch64__)
.macro win_frame name
    .seh_proc \name
\name:
    stp x29, x30, [sp, #-32]!
    .seh_save_fplr_x 32
    .seh_endprologue
.endm

.macro win_unframe
    .seh_startepilogue
    ldp x29, x30, [sp], #32
    .seh_save_fplr_x 32
    .seh_endepilogue
    ret
    .seh_endproc
.endm

win_frame ddc_win_protect
    add x3, sp, #16
    bl ddf_win_protect
win_unframe

win_frame ddc_win_write
    str wzr, [sp, #16]
    add x3, sp, #16
    mov x4, xzr
    bl ddf_win_write
    cmp w0, #0
    ldr w0, [sp, #16]
    csinv x0, x0, xzr, ne
win_unframe

win_frame dd_os_thread_key
    bl GetCurrentThreadId
    mov w0, w0
win_unframe
#endif
#endif

#if defined(_WIN32) && defined(DEW_COMPILER_HOST)
.bss
.p2align 3
.globl dh_wide_path
dh_wide_path:
    .zero 65536
#endif
