/* clone starts the child on a new stack, so it cannot return through the
 * caller's old frame. The adapter stores the entry and its argument there
 * before the syscall. The child exits only its own thread. */
.text
.globl ddf_clone, ddf_futex_word

.macro begin_unwind name
#ifdef DEW_DEBUG_UNWIND
    .type \name, %function
#endif
\name:
#ifdef DEW_DEBUG_UNWIND
    .cfi_startproc
#endif
.endm

.macro end_unwind name
#ifdef DEW_DEBUG_UNWIND
    .cfi_endproc
    .size \name, .-\name
#endif
.endm

.macro child_stack stack, return_pc
#ifdef DEW_DEBUG_UNWIND
    // The child stack begins with the entry and argument, with no caller.
    .cfi_def_cfa \stack, 0
    .cfi_undefined \return_pc
#endif
.endm

.macro parent_stack
#ifdef DEW_DEBUG_UNWIND
    .cfi_restore_state
#endif
.endm

#if defined(__x86_64__)
#ifdef DEW_HOST_LIBC
begin_unwind ddf_clone  /* stack top, entry, argument, tid address, TLS */
    push %rbx
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 16
    .cfi_offset %rbx, -16
#endif
    sub $16, %rsp
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 32
#endif
    mov %rcx, %rbx
    lea -32(%rdi), %rax
    mov %rsi, (%rax)
    mov %rdx, 8(%rax)
    mov %rcx, 16(%rax)
    movq $0, 24(%rax)
    movl $1, (%rbx)
    mov %rsp, %rdi
    xor %esi, %esi
    lea .Ldew_pthread_trampoline(%rip), %rdx
    mov %rax, %rcx
    call pthread_create@PLT
    test %eax, %eax
    jnz .Lclone_fail
    mov (%rsp), %rdi
    call pthread_detach@PLT
    mov $1, %eax
    jmp .Lclone_done
.Lclone_fail:
    movl $0, (%rbx)
    xor %eax, %eax
.Lclone_done:
    add $16, %rsp
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 16
#endif
    pop %rbx
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 8
#endif
    ret
end_unwind ddf_clone

begin_unwind .Ldew_pthread_trampoline
    push %rbx
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 16
    .cfi_offset %rbx, -16
#endif
    mov (%rdi), %rax
    mov 16(%rdi), %rbx
    mov 8(%rdi), %rdi
    call *%rax
    xor %eax, %eax
    xchgl %eax, (%rbx)
    mov %rbx, %rdi
    mov $1, %esi
    mov $1, %edx
    call ddf_futex_word
    xor %eax, %eax
    pop %rbx
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 8
#endif
    ret
end_unwind .Ldew_pthread_trampoline
#else
begin_unwind ddf_clone  /* stack top, entry, argument, tid address, TLS */
    sub $16, %rdi
    mov %rsi, (%rdi)
    mov %rdx, 8(%rdi)
    mov %rdi, %rsi
    mov $0x3d0f00, %edi
    mov %rcx, %rdx
    mov %rcx, %r10
    mov $56, %eax
    syscall
#ifdef DEW_DEBUG_UNWIND
    // Both sides return here. The parent has a nonzero result even on
    // error. Until the branch, express CFA as rsp + 8*(rax != 0) and
    // the return PC as *rsp * (rax != 0).
    .cfi_remember_state
    .cfi_escape 0x0f, 9, 0x77, 0, 0x70, 0, 0x30, 0x2e, 0x38, 0x1e, 0x22
    .cfi_escape 0x16, 16, 8, 0x77, 0, 0x06, 0x70, 0, 0x30, 0x2e, 0x1e
#endif
    test %rax, %rax
    jnz 1f
    child_stack %rsp, %rip
    xor %ebp, %ebp
    mov 8(%rsp), %rdi
    call *(%rsp)
    xor %edi, %edi
    mov $60, %eax
    syscall
    ud2
1:
    parent_stack
    ret
end_unwind ddf_clone
#endif

begin_unwind ddf_futex_word
    xor %r10d, %r10d
    xor %r8d, %r8d
    xor %r9d, %r9d
    mov $202, %eax
    syscall
    ret
end_unwind ddf_futex_word

#elif defined(__aarch64__)
#ifdef DEW_HOST_LIBC
begin_unwind ddf_clone
    stp x29, x30, [sp, #-32]!
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 32
    .cfi_offset x29, -32
    .cfi_offset x30, -24
#endif
    mov x29, sp
    str x19, [sp, #16]
#ifdef DEW_DEBUG_UNWIND
    .cfi_offset x19, -16
#endif
    mov x19, x3
    sub x9, x0, #32
    stp x1, x2, [x9]
    stp x3, xzr, [x9, #16]
    mov w10, #1
    stlr w10, [x19]
    add x0, sp, #24
    mov x1, xzr
    adr x2, .Ldew_pthread_trampoline
    mov x3, x9
    bl pthread_create
    cbnz w0, .Lclone_fail
    ldr x0, [sp, #24]
    bl pthread_detach
    mov x0, #1
    b .Lclone_done
.Lclone_fail:
    stlr wzr, [x19]
    mov x0, xzr
.Lclone_done:
    ldr x19, [sp, #16]
    ldp x29, x30, [sp], #32
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 0
#endif
    ret
end_unwind ddf_clone

begin_unwind .Ldew_pthread_trampoline
    stp x29, x30, [sp, #-32]!
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 32
    .cfi_offset x29, -32
    .cfi_offset x30, -24
#endif
    mov x29, sp
    str x19, [sp, #16]
#ifdef DEW_DEBUG_UNWIND
    .cfi_offset x19, -16
#endif
    ldp x9, x10, [x0]
    ldr x19, [x0, #16]
    mov x0, x10
    blr x9
    stlr wzr, [x19]
    mov x0, x19
    mov w1, #1
    mov w2, #1
    bl ddf_futex_word
    mov x0, xzr
    ldr x19, [sp, #16]
    ldp x29, x30, [sp], #32
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 0
#endif
    ret
end_unwind .Ldew_pthread_trampoline
#else
begin_unwind ddf_clone
    stp x1, x2, [x0, #-16]!
    mov x1, x0
    movz x0, #0x0f00
    movk x0, #0x3d, lsl #16
    mov x2, x3
    mov x3, x4
    mov x4, x2
    mov x8, #220
    svc #0
#ifdef DEW_DEBUG_UNWIND
    // CFA stays at sp. Until the branch, the return PC is x30 * (x0 != 0).
    .cfi_remember_state
    .cfi_escape 0x16, 30, 7, 0x8e, 0, 0x70, 0, 0x30, 0x2e, 0x1e
#endif
    cbnz x0, 1f
    child_stack sp, x30
    mov x29, xzr
    ldp x9, x0, [sp]
    blr x9
    mov x0, xzr
    mov x8, #93
    svc #0
    brk #0
1:
    parent_stack
    ret
end_unwind ddf_clone
#endif

begin_unwind ddf_futex_word
    mov x3, xzr
    mov x4, xzr
    mov x5, xzr
    mov x8, #98
    svc #0
    ret
end_unwind ddf_futex_word

#elif defined(__riscv) && __riscv_xlen == 64
#ifdef DEW_HOST_LIBC
begin_unwind ddf_clone
    addi sp, sp, -32
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 32
#endif
    sd ra, 0(sp)
    sd s0, 8(sp)
    sd s1, 16(sp)
#ifdef DEW_DEBUG_UNWIND
    .cfi_offset ra, -32
    .cfi_offset s0, -24
    .cfi_offset s1, -16
#endif
    mv s1, a3
    addi t0, a0, -32
    sd a1, 0(t0)
    sd a2, 8(t0)
    sd a3, 16(t0)
    sd zero, 24(t0)
    li t1, 1
    fence rw, w
    sw t1, 0(s1)
    addi a0, sp, 24
    li a1, 0
    lla a2, .Ldew_pthread_trampoline
    mv a3, t0
    call pthread_create
    bnez a0, .Lclone_fail
    ld a0, 24(sp)
    call pthread_detach
    li a0, 1
    j .Lclone_done
.Lclone_fail:
    fence rw, w
    sw zero, 0(s1)
    li a0, 0
.Lclone_done:
    ld ra, 0(sp)
    ld s0, 8(sp)
    ld s1, 16(sp)
    addi sp, sp, 32
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 0
#endif
    ret
end_unwind ddf_clone

begin_unwind .Ldew_pthread_trampoline
    addi sp, sp, -32
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 32
#endif
    sd ra, 0(sp)
    sd s0, 8(sp)
    sd s1, 16(sp)
#ifdef DEW_DEBUG_UNWIND
    .cfi_offset ra, -32
    .cfi_offset s0, -24
    .cfi_offset s1, -16
#endif
    ld t0, 0(a0)
    ld s1, 16(a0)
    ld a0, 8(a0)
    jalr t0
    fence rw, w
    sw zero, 0(s1)
    mv a0, s1
    li a1, 1
    li a2, 1
    call ddf_futex_word
    li a0, 0
    ld ra, 0(sp)
    ld s0, 8(sp)
    ld s1, 16(sp)
    addi sp, sp, 32
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 0
#endif
    ret
end_unwind .Ldew_pthread_trampoline
#else
begin_unwind ddf_clone
    addi a0, a0, -16
    sd a1, 0(a0)
    sd a2, 8(a0)
    mv a1, a0
    li a0, 0x3d0f00
    mv a2, a3
    mv a3, a4
    mv a4, a2
    li a7, 220
    ecall
#ifdef DEW_DEBUG_UNWIND
    // CFA stays at sp. Until the branch, the return PC is ra * (a0 != 0).
    .cfi_remember_state
    .cfi_escape 0x16, 1, 7, 0x71, 0, 0x7a, 0, 0x30, 0x2e, 0x1e
#endif
    bnez a0, 1f
    child_stack sp, ra
    li s0, 0
    ld t0, 0(sp)
    ld a0, 8(sp)
    jalr t0
    li a0, 0
    li a7, 93
    ecall
    ebreak
1:
    parent_stack
    ret
end_unwind ddf_clone
#endif

begin_unwind ddf_futex_word
    li a3, 0
    li a4, 0
    li a5, 0
    li a7, 98
    ecall
    ret
end_unwind ddf_futex_word

#else
#error No foundation worker adapter for this architecture
#endif
.section .note.GNU-stack,"",%progbits
