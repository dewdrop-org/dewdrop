// Linux network calls absent from the foundation's shared syscall adapter.
// The four-or-more argument x86-64 calls move the fourth argument to r10.
.text
.macro net_syscall symbol, x64, generic
.globl \symbol
\symbol:
#if defined(__x86_64__)
    mov %rcx, %r10
    mov $\x64, %eax
    syscall
#elif defined(__aarch64__)
    mov x8, #\generic
    svc #0
#elif defined(__riscv)
    li a7, \generic
    ecall
#endif
    ret
.endm

net_syscall dd_net_ppoll, 271, 73
net_syscall dd_net_getsockopt, 55, 209

.section .rodata
.balign 32
.globl dd_net_config_paths
dd_net_config_paths:
    .asciz "/etc/hosts"
    .balign 32
    .asciz "/etc/resolv.conf"
    .balign 32
    .ascii "localhost"
    .balign 32
    .ascii "nameserver"

.bss
.balign 8
.globl dd_net_table
dd_net_table:
    .zero 65600

.section .note.GNU-stack,"",%progbits
