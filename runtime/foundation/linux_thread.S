/* clone starts the child on a new stack, so it cannot return through the
 * caller's old frame. The adapter stores the entry and its argument there
 * before the syscall. The child exits only its own thread. */
.text
.globl ddf_clone, ddf_futex_word
#if defined(__x86_64__)
ddf_clone:              /* stack top, entry, argument, tid address, TLS */
    sub $16, %rdi
    mov %rsi, (%rdi)
    mov %rdx, 8(%rdi)
    mov %rdi, %rsi
    mov $0x3d0f00, %edi
    mov %rcx, %rdx
    mov %rcx, %r10
    mov $56, %eax
    syscall
    test %rax, %rax
    jnz 1f
    xor %ebp, %ebp
    mov 8(%rsp), %rdi
    call *(%rsp)
    xor %edi, %edi
    mov $60, %eax
    syscall
    ud2
1:  ret

ddf_futex_word:
    xor %r10d, %r10d
    xor %r8d, %r8d
    xor %r9d, %r9d
    mov $202, %eax
    syscall
    ret

#elif defined(__aarch64__)
ddf_clone:
    stp x1, x2, [x0, #-16]!
    mov x1, x0
    movz x0, #0x0f00
    movk x0, #0x3d, lsl #16
    mov x2, x3
    mov x3, x4
    mov x4, x2
    mov x8, #220
    svc #0
    cbnz x0, 1f
    mov x29, xzr
    ldp x9, x0, [sp]
    blr x9
    mov x0, xzr
    mov x8, #93
    svc #0
    brk #0
1:  ret

ddf_futex_word:
    mov x3, xzr
    mov x4, xzr
    mov x5, xzr
    mov x8, #98
    svc #0
    ret

#else
#error No foundation worker adapter for this architecture
#endif
.section .note.GNU-stack,"",%progbits
