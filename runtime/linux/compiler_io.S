.text
.globl dd_compiler_size, dd_compiler_read_at
#if defined(__x86_64__)
dd_compiler_size:
    xor %edi, %edi
    xor %esi, %esi
    mov $2, %edx
    mov $8, %eax
    syscall
    ret
dd_compiler_read_at:
    mov %rdx, %r10
    mov %rsi, %rdx
    mov %rdi, %rsi
    xor %edi, %edi
    mov $17, %eax
    syscall
    ret
#elif defined(__aarch64__)
dd_compiler_size:
    mov x0, #0
    mov x1, #0
    mov x2, #2
    mov x8, #62
    svc #0
    ret
dd_compiler_read_at:
    mov x3, x2
    mov x2, x1
    mov x1, x0
    mov x0, #0
    mov x8, #67
    svc #0
    ret
#else
#error Unsupported compiler host architecture
#endif
.section .note.GNU-stack,"",%progbits
