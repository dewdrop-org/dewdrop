// Debug-only ABI boundaries for the Mach-O and PE checked runtimes.
#if defined(__APPLE__)
#define SYMBOL(name) _##name
#else
#define SYMBOL(name) name
#endif

.text

.macro export_code name
.globl \name
#ifdef _WIN32
    .def \name
    .scl 2
    .type 32
    .endef
#endif
.endm

.macro framed name
    export_code \name
#ifdef _WIN32
    .seh_proc \name
#endif
\name:
#ifndef _WIN32
    .cfi_startproc
#endif
.endm

.macro end_prologue
#ifdef _WIN32
    .seh_endprologue
#endif
.endm

.macro end_frame
#ifdef _WIN32
    .seh_endproc
#else
    .cfi_endproc
#endif
.endm

.macro debug_main_entry
#ifdef _WIN32
    export_code dd_debug_windows_main
    .set dd_debug_windows_main, dd_main
#endif
    framed SYMBOL(dd_main)
.endm

.macro boundary name
    export_code \name
\name:
    ret
.endm

boundary SYMBOL(dd_debug_checked_fault)
boundary SYMBOL(dd_debug_task_announced)
boundary SYMBOL(dd_debug_task_entry)
boundary SYMBOL(dd_debug_task_completion)

#if defined(__x86_64__)
.macro stack_alloc bytes
    sub $\bytes, %rsp
#ifdef _WIN32
    .seh_stackalloc \bytes
#else
    .cfi_adjust_cfa_offset \bytes
#endif
.endm

.macro stack_free bytes
    add $\bytes, %rsp
#ifndef _WIN32
    .cfi_adjust_cfa_offset -\bytes
#endif
.endm

export_code SYMBOL(dd_debug_frame_boundary)
export_code SYMBOL(dd_debug_caller_pc)
SYMBOL(dd_debug_frame_boundary):
    lea 16(%rbp), %rax
    ret
SYMBOL(dd_debug_caller_pc):
    mov 8(%rbp), %rax
    ret

#ifdef _WIN32
export_code dd_debug_thread_id
dd_debug_thread_id:
    jmp dd_os_thread_key
#else
framed _dd_debug_thread_id
    stack_alloc 24
    movq $0, (%rsp)
    xor %edi, %edi
    mov %rsp, %rsi
    call _pthread_threadid_np
    mov (%rsp), %rax
    stack_free 24
    ret
end_frame
#endif

debug_main_entry
    stack_alloc 24
    end_prologue
    mov %rdi, (%rsp)
    mov %rsi, 8(%rsp)
    lea 32(%rsp), %rax
    mov %rax, SYMBOL(dd_debug_state)+DEW_DEBUG_STATE_OWNER_BOUNDARY(%rip)
    call SYMBOL(dd_debug_thread_id)
    mov %rax, SYMBOL(dd_debug_state)+DEW_DEBUG_STATE_OWNER_TID(%rip)
    mov (%rsp), %rdi
    mov 8(%rsp), %rsi
    stack_free 24
    jmp SYMBOL(dew_debug_impl_dd_main)
end_frame

export_code SYMBOL(dd_debug_update_begin)
export_code SYMBOL(dd_debug_update_end)
SYMBOL(dd_debug_update_begin):
    lock incl DEW_DEBUG_CONTEXT_PROGRESS(%rdi)
    ret
SYMBOL(dd_debug_update_end):
    lock decl DEW_DEBUG_CONTEXT_PROGRESS(%rdi)
    ret

.macro checked_mutation name, implementation
    framed \name
    push %r12
#ifdef _WIN32
    .seh_pushreg %r12
#else
    .cfi_adjust_cfa_offset 8
    .cfi_offset %r12, -16
#endif
    stack_alloc 48
    end_prologue
    mov %rdi, (%rsp)
    mov %rsi, 8(%rsp)
    mov %rdx, 16(%rsp)
    mov %rcx, 24(%rsp)
    mov %r8, 32(%rsp)
    mov %r9, 40(%rsp)
    call SYMBOL(dd_debug_current_context)
    mov %rax, %r12
    mov %rax, %rdi
    call SYMBOL(dd_debug_update_begin)
    mov (%rsp), %rdi
    mov 8(%rsp), %rsi
    mov 16(%rsp), %rdx
    mov 24(%rsp), %rcx
    mov 32(%rsp), %r8
    mov 40(%rsp), %r9
    call \implementation
    mov %rax, (%rsp)
    mov %r12, %rdi
    call SYMBOL(dd_debug_update_end)
    mov (%rsp), %rax
    stack_free 48
    pop %r12
#ifndef _WIN32
    .cfi_adjust_cfa_offset -8
    .cfi_restore %r12
#endif
    ret
    end_frame
.endm
#elif defined(__aarch64__)
.macro stack_alloc bytes
    stp x29, x30, [sp, #-\bytes]!
#ifdef _WIN32
    .seh_save_fplr_x \bytes
#else
    .cfi_def_cfa_offset \bytes
    .cfi_offset x29, -\bytes
    .cfi_offset x30, 8 - \bytes
#endif
.endm

.macro stack_free bytes
    ldp x29, x30, [sp], #\bytes
#ifdef _WIN32
    .seh_save_fplr_x \bytes
    .seh_endepilogue
#else
    .cfi_def_cfa_offset 0
    .cfi_restore x29
    .cfi_restore x30
#endif
.endm

.macro epilogue
#ifdef _WIN32
    .seh_startepilogue
#endif
.endm

.macro address reg, name
#ifdef _WIN32
    adrp \reg, \name
    add \reg, \reg, :lo12:\name
#else
    adrp \reg, \name@PAGE
    add \reg, \reg, \name@PAGEOFF
#endif
.endm

export_code SYMBOL(dd_debug_frame_boundary)
export_code SYMBOL(dd_debug_caller_pc)
SYMBOL(dd_debug_frame_boundary):
    add x0, x29, #16
    ret
SYMBOL(dd_debug_caller_pc):
    ldr x0, [x29, #8]
    ret

#ifdef _WIN32
export_code dd_debug_thread_id
dd_debug_thread_id:
    b dd_os_thread_key
#else
framed _dd_debug_thread_id
    stack_alloc 32
    str xzr, [sp, #16]
    mov x0, xzr
    add x1, sp, #16
    bl _pthread_threadid_np
    ldr x0, [sp, #16]
    stack_free 32
    ret
end_frame
#endif

debug_main_entry
    stack_alloc 32
    end_prologue
    stp x0, x1, [sp, #16]
    address x10, SYMBOL(dd_debug_state)
    add x9, sp, #32
    str x9, [x10, #DEW_DEBUG_STATE_OWNER_BOUNDARY]
    bl SYMBOL(dd_debug_thread_id)
    address x10, SYMBOL(dd_debug_state)
    str x0, [x10, #DEW_DEBUG_STATE_OWNER_TID]
    ldp x0, x1, [sp, #16]
    epilogue
    stack_free 32
    b SYMBOL(dew_debug_impl_dd_main)
end_frame

export_code SYMBOL(dd_debug_update_begin)
export_code SYMBOL(dd_debug_update_end)
SYMBOL(dd_debug_update_begin):
    add x0, x0, #DEW_DEBUG_CONTEXT_PROGRESS
1:  ldaxr w9, [x0]
    add w9, w9, #1
    stlxr w10, w9, [x0]
    cbnz w10, 1b
    ret
SYMBOL(dd_debug_update_end):
    add x0, x0, #DEW_DEBUG_CONTEXT_PROGRESS
1:  ldxr w9, [x0]
    sub w9, w9, #1
    stlxr w10, w9, [x0]
    cbnz w10, 1b
    ret

.macro checked_mutation name, implementation
    framed \name
    stack_alloc 96
    str x19, [sp, #16]
#ifdef _WIN32
    .seh_save_reg x19, 16
#else
    .cfi_offset x19, -80
#endif
    end_prologue
    stp x0, x1, [sp, #32]
    stp x2, x3, [sp, #48]
    stp x4, x5, [sp, #64]
    stp x6, x7, [sp, #80]
    bl SYMBOL(dd_debug_current_context)
    mov x19, x0
    bl SYMBOL(dd_debug_update_begin)
    ldp x0, x1, [sp, #32]
    ldp x2, x3, [sp, #48]
    ldp x4, x5, [sp, #64]
    ldp x6, x7, [sp, #80]
    bl \implementation
    str x0, [sp, #32]
    mov x0, x19
    bl SYMBOL(dd_debug_update_end)
    ldr x0, [sp, #32]
    epilogue
    ldr x19, [sp, #16]
#ifdef _WIN32
    .seh_save_reg x19, 16
#else
    .cfi_restore x19
#endif
    stack_free 96
    ret
    end_frame
.endm
#endif

#include "debug-mutation-entries.inc"
