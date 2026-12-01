#if defined(__APPLE__)
#define SYMBOL(name) _##name
#define TYPE(name)
#define SIZE(name)
#define RODATA .section __TEXT,__const
#else
#define SYMBOL(name) name
#if defined(_WIN32)
#define TYPE(name)
#define SIZE(name)
#define RODATA .section .rdata,"dr"
#else
#define TYPE(name) .type name, %function
#define SIZE(name) .size name, .-name
#define RODATA .section .rodata
#endif
#endif

// Mach-O CFI location deltas must stay within the same atom.
#if defined(DEW_DEBUG_UNWIND) && defined(__APPLE__)
#define LOCAL(name) L##name
#else
#define LOCAL(name) .L##name
#endif

.macro bridge_start
#if defined(DEW_DEBUG_UNWIND) && defined(_WIN32)
    .def SYMBOL(dd_bridge)
    .scl 2
    .type 32
    .endef
    .seh_proc SYMBOL(dd_bridge)
#endif
SYMBOL(dd_bridge):
#if defined(DEW_DEBUG_UNWIND) && !defined(_WIN32)
    .cfi_startproc
#endif
.endm

.macro bridge_body
#if defined(DEW_DEBUG_UNWIND) && defined(_WIN32)
    .seh_endprologue
#endif
.endm

.macro bridge_end
#ifdef DEW_DEBUG_UNWIND
#ifdef _WIN32
    .seh_endproc
#else
    .cfi_endproc
#endif
#endif
.endm

.text
#if defined(__x86_64__)
.globl SYMBOL(dd_mark)
TYPE(dd_mark)
SYMBOL(dd_mark):
    mov %rsp, %rax
    and $15, %eax
    cmp $8, %eax
    jne .Lmisaligned
    jmp SYMBOL(dd_mark_impl)
.Lmisaligned:
    and $-16, %rsp
    call SYMBOL(dd_alignment_trap)
    ud2
SIZE(dd_mark)

.globl SYMBOL(dd_bridge)
TYPE(dd_bridge)
.macro bridge_push reg, offset
    push \reg
#ifdef DEW_DEBUG_UNWIND
#ifdef _WIN32
    .seh_pushreg \reg
#else
    .cfi_adjust_cfa_offset 8
    .cfi_offset \reg, \offset
#endif
#endif
.endm

.macro bridge_pop reg
    pop \reg
#if defined(DEW_DEBUG_UNWIND) && !defined(_WIN32)
    .cfi_adjust_cfa_offset -8
    .cfi_restore \reg
#endif
.endm

bridge_start
    bridge_push %rbp, -16
    bridge_push %rbx, -24
    bridge_push %r12, -32
    bridge_push %r13, -40
    bridge_push %r14, -48
    bridge_push %r15, -56
    sub $8, %rsp
#ifdef DEW_DEBUG_UNWIND
#ifdef _WIN32
    .seh_stackalloc 8
#else
    .cfi_adjust_cfa_offset 8
#endif
#endif
    bridge_body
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
    jne LOCAL(corrupt)
    cmp $19, %rbx
    jne LOCAL(corrupt)
    cmp $23, %r12
    jne LOCAL(corrupt)
    cmp $29, %r13
    jne LOCAL(corrupt)
    cmp $31, %r14
    jne LOCAL(corrupt)
    cmp $37, %r15
    jne LOCAL(corrupt)
    jmp LOCAL(restore)
LOCAL(corrupt):
    mov $-1, %eax
LOCAL(restore):
    add $8, %rsp
#if defined(DEW_DEBUG_UNWIND) && !defined(_WIN32)
    .cfi_adjust_cfa_offset -8
#endif
    bridge_pop %r15
    bridge_pop %r14
    bridge_pop %r13
    bridge_pop %r12
    bridge_pop %rbx
    bridge_pop %rbp
    ret
    bridge_end
SIZE(dd_bridge)

#elif defined(__aarch64__)
.globl SYMBOL(dd_mark)
TYPE(dd_mark)
SYMBOL(dd_mark):
    mov x9, sp
    tst x9, #15
    b.ne .Lmisaligned
    b SYMBOL(dd_mark_impl)
.Lmisaligned:
    bic x9, x9, #15
    mov sp, x9
    bl SYMBOL(dd_alignment_trap)
    brk #0
SIZE(dd_mark)

.globl SYMBOL(dd_bridge)
TYPE(dd_bridge)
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
    b.ne LOCAL(corrupt)
.endm

.macro arm_saved first, second, offset
#ifdef DEW_DEBUG_UNWIND
#ifdef _WIN32
    .if \offset == 0
        .seh_save_regp_x \first, 96
    .elseif \offset == 80
        .seh_save_fplr \offset
    .else
        .seh_save_regp \first, \offset
    .endif
#else
    .cfi_offset \first, \offset - 96
    .cfi_offset \second, \offset - 88
#endif
#endif
.endm

.macro arm_restored first, second, offset
#ifdef DEW_DEBUG_UNWIND
#ifdef _WIN32
    arm_saved \first, \second, \offset
#else
    .cfi_restore \first
    .cfi_restore \second
#endif
#endif
.endm

bridge_start
    stp x19, x20, [sp, #-96]!
#if defined(DEW_DEBUG_UNWIND) && !defined(_WIN32)
    .cfi_def_cfa_offset 96
#endif
    arm_saved x19, x20, 0
    stp x21, x22, [sp, #16]
    arm_saved x21, x22, 16
    stp x23, x24, [sp, #32]
    arm_saved x23, x24, 32
    stp x25, x26, [sp, #48]
    arm_saved x25, x26, 48
    stp x27, x28, [sp, #64]
    arm_saved x27, x28, 64
    stp x29, x30, [sp, #80]
    arm_saved x29, x30, 80
    bridge_body
    arm_bridge_registers arm_seed
    mov x9, x0
    mov w0, w1
    blr x9
    arm_bridge_registers arm_verify
    b LOCAL(restore)
LOCAL(corrupt):
    mov w0, #-1
LOCAL(restore):
#if defined(DEW_DEBUG_UNWIND) && defined(_WIN32)
    .seh_startepilogue
#endif
    ldp x29, x30, [sp, #80]
    arm_restored x29, x30, 80
    ldp x27, x28, [sp, #64]
    arm_restored x27, x28, 64
    ldp x25, x26, [sp, #48]
    arm_restored x25, x26, 48
    ldp x23, x24, [sp, #32]
    arm_restored x23, x24, 32
    ldp x21, x22, [sp, #16]
    arm_restored x21, x22, 16
    ldp x19, x20, [sp], #96
    arm_restored x19, x20, 0
#ifdef DEW_DEBUG_UNWIND
#ifdef _WIN32
    .seh_endepilogue
#else
    .cfi_def_cfa_offset 0
#endif
#endif
    ret
    bridge_end
SIZE(dd_bridge)

#elif defined(__riscv) && __riscv_xlen == 64
.globl SYMBOL(dd_mark)
TYPE(dd_mark)
SYMBOL(dd_mark):
    andi t0, sp, 15
    bnez t0, .Lmisaligned
    tail SYMBOL(dd_mark_impl)
.Lmisaligned:
    andi sp, sp, -16
    call SYMBOL(dd_alignment_trap)
    ebreak
SIZE(dd_mark)

.globl SYMBOL(dd_bridge)
TYPE(dd_bridge)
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
#ifdef DEW_DEBUG_UNWIND
    .cfi_offset \reg, (8 * \index - 112)
#endif
.endm
.macro rv_load reg, index
    ld \reg, (8 * \index)(sp)
#ifdef DEW_DEBUG_UNWIND
    .cfi_restore \reg
#endif
.endm
bridge_start
    addi sp, sp, -112
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 112
#endif
    sd ra, 96(sp)
#ifdef DEW_DEBUG_UNWIND
    .cfi_offset ra, -16
#endif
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
#ifdef DEW_DEBUG_UNWIND
    .cfi_restore ra
#endif
    addi sp, sp, 112
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 0
#endif
    ret
    bridge_end
SIZE(dd_bridge)
#endif

// The runtime copies this template to its writable page and fills in the
// checked target and bias before publication.
RODATA
.p2align 3
.globl SYMBOL(dd_stub_start), SYMBOL(dd_stub_target), SYMBOL(dd_stub_bias), SYMBOL(dd_stub_end)

SYMBOL(dd_stub_start):
#if defined(__x86_64__)
    sub $8, %rsp
    .byte 0x48, 0xb8  // movabs target, %rax
SYMBOL(dd_stub_target):
    .quad 0
    call *%rax
    add $8, %rsp
    .byte 0x05        // add bias, %eax
SYMBOL(dd_stub_bias):
    .long 0
    ret
#elif defined(__aarch64__)
    sub sp, sp, #16
    str x30, [sp, #8]
    ldr x16, .Lstub_target_local
    blr x16
    ldr x30, [sp, #8]
    add sp, sp, #16
    ldr w16, .Lstub_bias_local
    add w0, w0, w16
    ret
    .balign 8
.Lstub_target_local:
SYMBOL(dd_stub_target):
    .quad 0
.Lstub_bias_local:
SYMBOL(dd_stub_bias):
    .long 0
#elif defined(__riscv) && __riscv_xlen == 64
    .option push
    .option norvc
    .option norelax
    addi sp, sp, -16
    sd ra, 8(sp)
.Lstub_target:
    auipc t0, %pcrel_hi(SYMBOL(dd_stub_target))
    ld t0, %pcrel_lo(.Lstub_target)(t0)
    jalr t0
    ld ra, 8(sp)
    addi sp, sp, 16
.Lstub_bias:
    auipc t0, %pcrel_hi(SYMBOL(dd_stub_bias))
    lw t0, %pcrel_lo(.Lstub_bias)(t0)
    addw a0, a0, t0
    ret
    .balign 8
SYMBOL(dd_stub_target):
    .quad 0
SYMBOL(dd_stub_bias):
    .long 0
    .option pop
#else
#error unsupported Dewdrop native architecture
#endif
SYMBOL(dd_stub_end):
#if defined(__ELF__)
.section .note.GNU-stack,"",%progbits
#endif
