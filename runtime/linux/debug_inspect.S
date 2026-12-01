.text
.globl dd_debug_root_enter
.hidden dd_debug_root_enter
.type dd_debug_root_enter,@function
dd_debug_root_enter:
    .cfi_startproc
    mov %rdi, dd_debug_state+DEW_DEBUG_STATE_OWNER_BOUNDARY(%rip)
    mov $186, %eax                # gettid
    syscall
    mov %eax, dd_debug_state+DEW_DEBUG_STATE_OWNER_TID(%rip)
    ret
    .cfi_endproc
.size dd_debug_root_enter, .-dd_debug_root_enter

.globl dd_debug_thread_id
.hidden dd_debug_thread_id
.type dd_debug_thread_id,@function
dd_debug_thread_id:
    .cfi_startproc
    mov $186, %eax                # gettid
    syscall
    ret
    .cfi_endproc
.size dd_debug_thread_id, .-dd_debug_thread_id

.globl dd_debug_caller_pc
.hidden dd_debug_caller_pc
.type dd_debug_caller_pc,@function
dd_debug_caller_pc:
    .cfi_startproc
    mov 8(%rbp), %rax             # return address saved by the calling Dew routine
    ret
    .cfi_endproc
.size dd_debug_caller_pc, .-dd_debug_caller_pc

.globl dd_debug_frame_boundary
.hidden dd_debug_frame_boundary
.type dd_debug_frame_boundary,@function
dd_debug_frame_boundary:
    .cfi_startproc
    lea 16(%rbp), %rax            # CFA of the calling Dew routine
    ret
    .cfi_endproc
.size dd_debug_frame_boundary, .-dd_debug_frame_boundary

.macro inspection_boundary name
.globl \name
.hidden \name
.type \name,@function
\name:
    .cfi_startproc
    ret
    .cfi_endproc
.size \name, .-\name
.endm

inspection_boundary dd_debug_checked_fault
inspection_boundary dd_debug_task_announced
inspection_boundary dd_debug_task_entry
inspection_boundary dd_debug_task_completion

.globl dd_debug_update_begin
.hidden dd_debug_update_begin
.type dd_debug_update_begin,@function
dd_debug_update_begin:
    .cfi_startproc
    lock incl DEW_DEBUG_CONTEXT_PROGRESS(%rdi)
    ret
    .cfi_endproc
.size dd_debug_update_begin, .-dd_debug_update_begin

.globl dd_debug_update_end
.hidden dd_debug_update_end
.type dd_debug_update_end,@function
dd_debug_update_end:
    .cfi_startproc
    lock decl DEW_DEBUG_CONTEXT_PROGRESS(%rdi)
    ret
    .cfi_endproc
.size dd_debug_update_end, .-dd_debug_update_end

# All guarded checked entries use the integer System V calling convention.
.macro checked_mutation name
.globl \name
.type \name,@function
\name:
    .cfi_startproc
    push %rbp
    .cfi_def_cfa_offset 16
    .cfi_offset %rbp, -16
    mov %rsp, %rbp
    .cfi_def_cfa_register %rbp
    push %r12
    .cfi_offset %r12, -24
    sub $56, %rsp
    mov %rdi, -16(%rbp)
    mov %rsi, -24(%rbp)
    mov %rdx, -32(%rbp)
    mov %rcx, -40(%rbp)
    mov %r8, -48(%rbp)
    mov %r9, -56(%rbp)
    call dd_debug_current_context
    mov %rax, %r12
    mov %rax, %rdi
    call dd_debug_update_begin
    mov -16(%rbp), %rdi
    mov -24(%rbp), %rsi
    mov -32(%rbp), %rdx
    mov -40(%rbp), %rcx
    mov -48(%rbp), %r8
    mov -56(%rbp), %r9
    call dew_debug_impl_\name
    mov %rax, -16(%rbp)
    mov %r12, %rdi
    call dd_debug_update_end
    mov -16(%rbp), %rax
    mov -8(%rbp), %r12
    .cfi_restore %r12
    leave
    .cfi_def_cfa %rsp, 8
    .cfi_restore %rbp
    ret
    .cfi_endproc
.size \name, .-\name
.endm

#include "debug-mutation-entries.inc"

.section .note.GNU-stack,"",@progbits
