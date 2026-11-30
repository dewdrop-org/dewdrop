.text
#if defined(__x86_64__)
.globl dd_mark
.type dd_mark, @function
dd_mark:
    mov %rsp, %rax
    and $15, %eax
    cmp $8, %eax
    jne .Lmisaligned
    jmp dd_mark_impl
.Lmisaligned:
    and $-16, %rsp
    call dd_alignment_trap
    ud2
.size dd_mark, .-dd_mark

.globl dd_bridge
.type dd_bridge, @function
dd_bridge:
    push %rbp
    push %rbx
    push %r12
    push %r13
    push %r14
    push %r15
    sub $8, %rsp
    mov $17, %ebp
    mov $19, %ebx
    mov $23, %r12d
    mov $29, %r13d
    mov $31, %r14d
    mov $37, %r15d
    mov %rdi, %r11
    mov %esi, %edi
    call *%r11
    cmp $17, %rbp
    jne .Lcorrupt
    cmp $19, %rbx
    jne .Lcorrupt
    cmp $23, %r12
    jne .Lcorrupt
    cmp $29, %r13
    jne .Lcorrupt
    cmp $31, %r14
    jne .Lcorrupt
    cmp $37, %r15
    jne .Lcorrupt
    jmp .Lrestore
.Lcorrupt:
    mov $-1, %eax
.Lrestore:
    add $8, %rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbx
    pop %rbp
    ret
.size dd_bridge, .-dd_bridge

#elif defined(__aarch64__)
.globl dd_mark
.type dd_mark, %function
dd_mark:
    mov x9, sp
    tst x9, #15
    b.ne .Lmisaligned
    b dd_mark_impl
.Lmisaligned:
    bic x9, x9, #15
    mov sp, x9
    bl dd_alignment_trap
    brk #0
.size dd_mark, .-dd_mark

.globl dd_bridge
.type dd_bridge, %function
.macro arm_bridge_registers op
    \op x19, 19
    \op x20, 20
    \op x21, 21
    \op x22, 22
    \op x23, 23
    \op x24, 24
    \op x25, 25
    \op x26, 26
    \op x27, 27
    \op x28, 28
    \op x29, 29
.endm
.macro arm_seed reg, value
    mov \reg, #\value
.endm
.macro arm_verify reg, value
    cmp \reg, #\value
    b.ne .Lcorrupt
.endm
dd_bridge:
    stp x19, x20, [sp, #-96]!
    stp x21, x22, [sp, #16]
    stp x23, x24, [sp, #32]
    stp x25, x26, [sp, #48]
    stp x27, x28, [sp, #64]
    stp x29, x30, [sp, #80]
    arm_bridge_registers arm_seed
    mov x9, x0
    mov w0, w1
    blr x9
    arm_bridge_registers arm_verify
    b .Lrestore
.Lcorrupt:
    mov w0, #-1
.Lrestore:
    ldp x29, x30, [sp, #80]
    ldp x27, x28, [sp, #64]
    ldp x25, x26, [sp, #48]
    ldp x23, x24, [sp, #32]
    ldp x21, x22, [sp, #16]
    ldp x19, x20, [sp], #96
    ret
.size dd_bridge, .-dd_bridge

#elif defined(__riscv) && __riscv_xlen == 64
.globl dd_mark
.type dd_mark, @function
dd_mark:
    andi t0, sp, 15
    bnez t0, .Lmisaligned
    tail dd_mark_impl
.Lmisaligned:
    andi sp, sp, -16
    call dd_alignment_trap
    ebreak
.size dd_mark, .-dd_mark

.globl dd_bridge
.type dd_bridge, @function
.macro rv_bridge_registers op
    \op s0, 0
    \op s1, 1
    \op s2, 2
    \op s3, 3
    \op s4, 4
    \op s5, 5
    \op s6, 6
    \op s7, 7
    \op s8, 8
    \op s9, 9
    \op s10, 10
    \op s11, 11
.endm
.macro rv_seed reg, index
    li \reg, (17 + \index)
.endm
.macro rv_verify reg, index
    li t1, (17 + \index)
    bne \reg, t1, .Lcorrupt
.endm
.macro rv_save reg, index
    sd \reg, (8 * \index)(sp)
.endm
.macro rv_load reg, index
    ld \reg, (8 * \index)(sp)
.endm
dd_bridge:
    addi sp, sp, -112
    sd ra, 96(sp)
    rv_bridge_registers rv_save
    rv_bridge_registers rv_seed
    mv t0, a0
    mv a0, a1
    jalr t0
    rv_bridge_registers rv_verify
    j .Lrestore
.Lcorrupt:
    li a0, -1
.Lrestore:
    rv_bridge_registers rv_load
    ld ra, 96(sp)
    addi sp, sp, 112
    ret
.size dd_bridge, .-dd_bridge
#endif

// The runtime copies this template to its writable page and fills in the
// checked target and bias before publication.
.section .rodata
.p2align 3
.globl dd_stub_start, dd_stub_target, dd_stub_bias, dd_stub_end
.hidden dd_stub_start, dd_stub_target, dd_stub_bias, dd_stub_end
dd_stub_start:
#if defined(__x86_64__)
    sub $8, %rsp
    .byte 0x48, 0xb8  // movabs target, %rax
dd_stub_target:
    .quad 0
    call *%rax
    add $8, %rsp
    .byte 0x05        // add bias, %eax
dd_stub_bias:
    .long 0
    ret
#elif defined(__aarch64__)
    sub sp, sp, #16
    str x30, [sp, #8]
    ldr x16, dd_stub_target
    blr x16
    ldr x30, [sp, #8]
    add sp, sp, #16
    ldr w16, dd_stub_bias
    add w0, w0, w16
    ret
    .balign 8
dd_stub_target:
    .quad 0
dd_stub_bias:
    .long 0
#elif defined(__riscv) && __riscv_xlen == 64
    .option push
    .option norvc
    .option norelax
    addi sp, sp, -16
    sd ra, 8(sp)
.Lstub_target:
    auipc t0, %pcrel_hi(dd_stub_target)
    ld t0, %pcrel_lo(.Lstub_target)(t0)
    jalr t0
    ld ra, 8(sp)
    addi sp, sp, 16
.Lstub_bias:
    auipc t0, %pcrel_hi(dd_stub_bias)
    lw t0, %pcrel_lo(.Lstub_bias)(t0)
    addw a0, a0, t0
    ret
    .balign 8
dd_stub_target:
    .quad 0
dd_stub_bias:
    .long 0
    .option pop
#else
#error unsupported Dewdrop native architecture
#endif
dd_stub_end:
.section .note.GNU-stack,"",@progbits
