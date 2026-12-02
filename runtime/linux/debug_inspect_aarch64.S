.text

.macro inspection_function name
.globl \name
.hidden \name
.type \name,%function
\name:
    .cfi_startproc
.endm

.macro inspection_end name
    .cfi_endproc
.size \name, .-\name
.endm

inspection_function dd_debug_root_enter
    adrp x9, dd_debug_state
    add x9, x9, :lo12:dd_debug_state
    str x0, [x9, #DEW_DEBUG_STATE_OWNER_BOUNDARY]
    mov x8, #178                   // gettid
    svc #0
    str w0, [x9, #DEW_DEBUG_STATE_OWNER_TID]
    ret
inspection_end dd_debug_root_enter

inspection_function dd_debug_thread_id
    mov x8, #178
    svc #0
    ret
inspection_end dd_debug_thread_id

inspection_function dd_debug_caller_pc
    ldr x0, [x29, #8]
    ret
inspection_end dd_debug_caller_pc

inspection_function dd_debug_frame_boundary
    add x0, x29, #16
    ret
inspection_end dd_debug_frame_boundary

.macro inspection_boundary name
    inspection_function \name
    ret
    inspection_end \name
.endm

inspection_boundary dd_debug_checked_fault
inspection_boundary dd_debug_task_announced
inspection_boundary dd_debug_task_entry
inspection_boundary dd_debug_task_completion

inspection_function dd_debug_update_begin
    add x0, x0, #DEW_DEBUG_CONTEXT_PROGRESS
1:  ldaxr w9, [x0]
    add w9, w9, #1
    stlxr w10, w9, [x0]
    cbnz w10, 1b
    ret
inspection_end dd_debug_update_begin

inspection_function dd_debug_update_end
    add x0, x0, #DEW_DEBUG_CONTEXT_PROGRESS
1:  ldxr w9, [x0]
    sub w9, w9, #1
    stlxr w10, w9, [x0]
    cbnz w10, 1b
    ret
inspection_end dd_debug_update_end

// Guarded entries take only integer register arguments and return in x0.
.macro checked_mutation name
.globl \name
.type \name,%function
\name:
    .cfi_startproc
    stp x29, x30, [sp, #-96]!
    .cfi_def_cfa_offset 96
    .cfi_offset x29, -96
    .cfi_offset x30, -88
    str x19, [sp, #16]
    .cfi_offset x19, -80
    stp x0, x1, [sp, #32]
    stp x2, x3, [sp, #48]
    stp x4, x5, [sp, #64]
    stp x6, x7, [sp, #80]
    bl dd_debug_current_context
    mov x19, x0
    bl dd_debug_update_begin
    ldp x0, x1, [sp, #32]
    ldp x2, x3, [sp, #48]
    ldp x4, x5, [sp, #64]
    ldp x6, x7, [sp, #80]
    bl dew_debug_impl_\name
    str x0, [sp, #32]
    mov x0, x19
    bl dd_debug_update_end
    ldr x0, [sp, #32]
    ldr x19, [sp, #16]
    .cfi_restore x19
    ldp x29, x30, [sp], #96
    .cfi_def_cfa_offset 0
    .cfi_restore x29
    .cfi_restore x30
    ret
    .cfi_endproc
.size \name, .-\name
.endm

#include "debug-mutation-entries.inc"

.section .note.GNU-stack,"",%progbits
