/* Linux read and openat use the existing Dew integer ABI. */
.text
.globl ddf_read, ddf_openat
ddf_read:
#if defined(__x86_64__)
    xor %eax, %eax
    syscall
#elif defined(__aarch64__)
    mov x8, #63
    svc #0
#elif defined(__riscv)
    li a7, 63
    ecall
#endif
    ret

ddf_openat:
#if defined(__x86_64__)
    mov %rcx, %r10
    mov $257, %eax
    syscall
#elif defined(__aarch64__)
    mov x8, #56
    svc #0
#elif defined(__riscv)
    li a7, 56
    ecall
#endif
    ret
.section .note.GNU-stack,"",%progbits
