// Opaque OS synchronization storage and worker callback boundary.
#if defined(__APPLE__)
.zerofill __DATA,__bss,_ddc_task_state,192,6
.globl _ddc_task_state

.text
.globl _ddc_task_start
_ddc_task_start:
#ifdef DEW_DEBUG_UNWIND
    .cfi_startproc
#endif
#if defined(__x86_64__)
    sub $8, %rsp
#ifdef DEW_DEBUG_UNWIND
    .cfi_adjust_cfa_offset 8
#endif
    call _dd_task_worker_main
    xor %eax, %eax
    add $8, %rsp
#ifdef DEW_DEBUG_UNWIND
    .cfi_adjust_cfa_offset -8
#endif
    ret
#elif defined(__aarch64__)
    stp x29, x30, [sp, #-16]!
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 16
    .cfi_offset x29, -16
    .cfi_offset x30, -8
#endif
    bl _dd_task_worker_main
    mov x0, xzr
    ldp x29, x30, [sp], #16
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 0
    .cfi_restore x29
    .cfi_restore x30
#endif
    ret
#endif
#ifdef DEW_DEBUG_UNWIND
    .cfi_endproc
#endif
#elif defined(_WIN32)
// The all-zero initializers are valid for SRWLOCK and CONDITION_VARIABLE.
.bss
.p2align 3
.globl ddc_task_state
ddc_task_state:
    .zero 32
#endif
