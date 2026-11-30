// Checker-only foreign thread. clone records its completion by clearing the
// shared TID and waking the waiter. The child never enters the process runtime.
.text
.globl dd_check_clone, dd_check_wait
#if defined(__x86_64__)
dd_check_clone:
    sub $16, %rdi
    mov %rcx, (%rdi)
    mov %rdx, %r8
    mov %rsi, %r10
    mov %rdi, %rsi
    xor %edx, %edx
    mov $0x2d0f00, %edi
    mov $56, %eax
    syscall
    test %rax, %rax
    jz .Lchild
    ret
.Lchild:
    mov (%rsp), %rdi
    call dd_check_on_foreign_thread
    xor %edi, %edi
    mov $60, %eax
    syscall
    ud2
dd_check_wait:
    xor %esi, %esi                 # FUTEX_WAIT (the kernel wake is shared)
    mov $1, %edx
    xor %r10d, %r10d
    mov $202, %eax
    syscall
    ret
#elif defined(__aarch64__)
dd_check_clone:
    sub x0, x0, #16
    str x3, [x0]
    mov x3, x2
    mov x4, x1
    mov x1, x0
    mov x2, xzr
    mov x0, #0x0f00
    movk x0, #0x2d, lsl #16
    mov x8, #220
    svc #0
    cbz x0, .Lchild
    ret
.Lchild:
    ldr x0, [sp]
    bl dd_check_on_foreign_thread
    mov x0, xzr
    mov x8, #93
    svc #0
    brk #0
dd_check_wait:
    mov x1, xzr
    mov x2, #1
    mov x3, xzr
    mov x8, #98
    svc #0
    ret
#elif defined(__riscv) && __riscv_xlen == 64
dd_check_clone:
    addi a0, a0, -16
    sd a3, 0(a0)
    mv a3, a2
    mv a4, a1
    mv a1, a0
    li a2, 0
    li a0, 0x2d0f00
    li a7, 220
    ecall
    beqz a0, .Lchild
    ret
.Lchild:
    ld a0, 0(sp)
    call dd_check_on_foreign_thread
    li a0, 0
    li a7, 93
    ecall
    ebreak
dd_check_wait:
    li a1, 0
    li a2, 1
    li a3, 0
    li a7, 98
    ecall
    ret
#endif
.section .note.GNU-stack,"",@progbits
