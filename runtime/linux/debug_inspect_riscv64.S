.text

.macro inspection_function name
.globl \name
.hidden \name
.type \name,@function
\name:
    .cfi_startproc
.endm

.macro inspection_end name
    .cfi_endproc
.size \name, .-\name
.endm

inspection_function dd_debug_root_enter
    lla t0, dd_debug_state
    sd a0, DEW_DEBUG_STATE_OWNER_BOUNDARY(t0)
    li a7, 178                    // gettid
    ecall
    sw a0, DEW_DEBUG_STATE_OWNER_TID(t0)
    ret
inspection_end dd_debug_root_enter

inspection_function dd_debug_thread_id
    li a7, 178                    // gettid
    ecall
    ret
inspection_end dd_debug_thread_id

inspection_function dd_debug_caller_pc
    beqz s0, 1f
    ld a0, 8(s0)                  // return address saved by the calling Dew routine
    ret
1:  li a0, 0
    ret
inspection_end dd_debug_caller_pc

inspection_function dd_debug_frame_boundary
    beqz s0, 1f
    addi a0, s0, 16               // CFA of the calling Dew routine
    ret
1:  mv a0, sp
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
    addi a0, a0, DEW_DEBUG_CONTEXT_PROGRESS
    li t0, 1
    amoadd.w.aqrl zero, t0, (a0)
    ret
inspection_end dd_debug_update_begin

inspection_function dd_debug_update_end
    addi a0, a0, DEW_DEBUG_CONTEXT_PROGRESS
    li t0, -1
    amoadd.w.rl zero, t0, (a0)
    ret
inspection_end dd_debug_update_end

// Guarded entries use the integer register arguments and return in a0.
.macro checked_mutation name
.globl \name
.type \name,@function
\name:
    .cfi_startproc
    addi sp, sp, -80
    .cfi_def_cfa_offset 80
    sd ra, 72(sp)
    .cfi_offset ra, -8
    sd s0, 64(sp)
    .cfi_offset s0, -16
    sd a0, 0(sp)
    sd a1, 8(sp)
    sd a2, 16(sp)
    sd a3, 24(sp)
    sd a4, 32(sp)
    sd a5, 40(sp)
    sd a6, 48(sp)
    sd a7, 56(sp)
    call dd_debug_current_context
    mv s0, a0
    call dd_debug_update_begin
    ld a0, 0(sp)
    ld a1, 8(sp)
    ld a2, 16(sp)
    ld a3, 24(sp)
    ld a4, 32(sp)
    ld a5, 40(sp)
    ld a6, 48(sp)
    ld a7, 56(sp)
    call dew_debug_impl_\name
    sd a0, 0(sp)
    mv a0, s0
    call dd_debug_update_end
    ld a0, 0(sp)
    ld s0, 64(sp)
    .cfi_restore s0
    ld ra, 72(sp)
    .cfi_restore ra
    addi sp, sp, 80
    .cfi_def_cfa_offset 0
    ret
    .cfi_endproc
.size \name, .-\name
.endm

#include "debug-mutation-entries.inc"

.section .note.GNU-stack,"",@progbits
