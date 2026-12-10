.text
.globl dd_compiler_stdin, dd_compiler_open, dd_compiler_close
.globl dd_compiler_size, dd_compiler_read_at
#if defined(__x86_64__)
.globl dd_compiler_exec
dd_compiler_exec:
    mov $59, %eax
    syscall
    ret
dd_compiler_stdin:
    xor %eax, %eax
    ret
dd_compiler_open:
    mov %rdi, %rsi
    mov $-100, %edi
    mov $0x80800, %edx
    mov $257, %eax
    syscall
    ret
dd_compiler_close:
    mov $3, %eax
    syscall
    ret
dd_compiler_size:
    xor %esi, %esi
    mov $2, %edx
    mov $8, %eax
    syscall
    ret
dd_compiler_read_at:
    mov %rcx, %r10
    mov $17, %eax
    syscall
    ret
#elif defined(__aarch64__)
.globl dd_compiler_exec
dd_compiler_exec:
    mov x8, #221
    svc #0
    ret
dd_compiler_stdin:
    mov x0, #0
    ret
dd_compiler_open:
    mov x1, x0
    mov x0, #-100
    mov x2, #0x800
    movk x2, #8, lsl #16
    mov x8, #56
    svc #0
    ret
dd_compiler_close:
    mov x8, #57
    svc #0
    ret
dd_compiler_size:
    mov x1, #0
    mov x2, #2
    mov x8, #62
    svc #0
    ret
dd_compiler_read_at:
    mov x8, #67
    svc #0
    ret
#elif defined(__riscv) && __riscv_xlen == 64
.globl dd_compiler_exec
dd_compiler_exec:
    li a7, 221
    ecall
    ret
dd_compiler_stdin:
    li a0, 0
    ret
dd_compiler_open:
    mv a1, a0
    li a0, -100
    li a2, 0x80800
    li a7, 56
    ecall
    ret
dd_compiler_close:
    li a7, 57
    ecall
    ret
dd_compiler_size:
    li a1, 0
    li a2, 2
    li a7, 62
    ecall
    ret
dd_compiler_read_at:
    li a7, 67
    ecall
    ret
#else
#error Unsupported compiler I/O architecture
#endif
.section .rodata
.balign 8
.weak dw_emit_parallel_worker
.globl dd_par_worker_slot
.hidden dd_par_worker_slot
dd_par_worker_slot:
    .quad dw_emit_parallel_worker
.section .note.GNU-stack,"",%progbits
