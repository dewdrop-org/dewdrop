/* Linux ptrace/process-control raw syscall wrappers for ll-dew-b.
 * Zero libc, zero external libraries. Uses the Dew integer ABI.
 * Supports x86-64, AArch64, and RISC-V 64. */
.text

.macro ll_syscall symbol, x64, generic
.globl \symbol
\symbol:
#if defined(__x86_64__)
    mov %rcx, %r10
    mov $\x64, %eax
    syscall
#elif defined(__aarch64__)
    mov x8, #\generic
    svc #0
#elif defined(__riscv) && __riscv_xlen == 64
    li a7, \generic
    ecall
#else
#error Unsupported ll-dew-b Linux architecture
#endif
    ret
.endm

ll_syscall ll_sys_ptrace, 101, 117
ll_syscall ll_sys_wait4, 61, 260
ll_syscall ll_sys_kill, 62, 129
ll_syscall ll_sys_process_vm_readv, 310, 270

/* ll_sys_fork_exec_traceme(path, argv, envp) -> child_pid or -errno.
 * Forks a child, executes PTRACE_TRACEME + execve atomically in the child
 * without touching Dew checked-runtime state, and returns child PID to parent. */
.globl ll_sys_fork_exec_traceme
ll_sys_fork_exec_traceme:
#if defined(__x86_64__)
    push %rbx
    push %r12
    push %r13
    mov %rdi, %rbx
    mov %rsi, %r12
    mov %rdx, %r13
    mov $57, %eax          /* SYS_fork */
    syscall
    test %rax, %rax
    jnz .Lll_fork_parent
    /* Child: ptrace(PTRACE_TRACEME=0, 0, 0, 0) */
    xor %edi, %edi
    xor %esi, %esi
    xor %edx, %edx
    xor %r10d, %r10d
    mov $101, %eax         /* SYS_ptrace */
    syscall
    test %rax, %rax
    js .Lll_child_ptrace_fail
    /* Child: execve(path, argv, envp) */
    mov %rbx, %rdi
    mov %r12, %rsi
    mov %r13, %rdx
    mov $59, %eax          /* SYS_execve */
    syscall
    mov $127, %edi
    mov $60, %eax          /* SYS_exit */
    syscall
.Lll_child_ptrace_fail:
    mov $126, %edi
    mov $60, %eax          /* SYS_exit */
    syscall
.Lll_fork_parent:
    pop %r13
    pop %r12
    pop %rbx
    ret
#elif defined(__aarch64__)
    stp x19, x20, [sp, #-32]!
    stp x21, x30, [sp, #16]
    mov x19, x0
    mov x20, x1
    mov x21, x2
    mov x0, #17            /* SIGCHLD */
    mov x1, #0
    mov x2, #0
    mov x3, #0
    mov x4, #0
    mov x8, #220           /* SYS_clone */
    svc #0
    cbnz x0, .Lll_fork_parent
    mov x0, #0             /* PTRACE_TRACEME */
    mov x1, #0
    mov x2, #0
    mov x3, #0
    mov x8, #117           /* SYS_ptrace */
    svc #0
    tbnz x0, #63, .Lll_child_ptrace_fail
    mov x0, x19
    mov x1, x20
    mov x2, x21
    mov x8, #221           /* SYS_execve */
    svc #0
    mov x0, #127
    mov x8, #93            /* SYS_exit */
    svc #0
.Lll_child_ptrace_fail:
    mov x0, #126
    mov x8, #93            /* SYS_exit */
    svc #0
.Lll_fork_parent:
    ldp x21, x30, [sp, #16]
    ldp x19, x20, [sp], #32
    ret
#elif defined(__riscv) && __riscv_xlen == 64
    addi sp, sp, -32
    sd s0, 0(sp)
    sd s1, 8(sp)
    sd s2, 16(sp)
    sd ra, 24(sp)
    mv s0, a0
    mv s1, a1
    mv s2, a2
    li a0, 17              /* SIGCHLD */
    li a1, 0
    li a2, 0
    li a3, 0
    li a4, 0
    li a7, 220             /* SYS_clone */
    ecall
    bnez a0, .Lll_fork_parent
    li a0, 0               /* PTRACE_TRACEME */
    li a1, 0
    li a2, 0
    li a3, 0
    li a7, 117             /* SYS_ptrace */
    ecall
    bltz a0, .Lll_child_ptrace_fail
    mv a0, s0
    mv a1, s1
    mv a2, s2
    li a7, 221             /* SYS_execve */
    ecall
    li a0, 127
    li a7, 93              /* SYS_exit */
    ecall
.Lll_child_ptrace_fail:
    li a0, 126
    li a7, 93              /* SYS_exit */
    ecall
.Lll_fork_parent:
    ld ra, 24(sp)
    ld s2, 16(sp)
    ld s1, 8(sp)
    ld s0, 0(sp)
    addi sp, sp, 32
    ret
#else
#error Unsupported ll-dew-b Linux architecture
#endif

.section .note.GNU-stack,"",%progbits
