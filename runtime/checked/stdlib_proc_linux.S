/* Linux zero-libc process/env/path syscalls for stdlib args, env, and process.
 * Works identically on x86-64, AArch64, and RISC-V 64. */
.text

.macro proc_call symbol, x64, generic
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

proc_call ddf_getcwd, 79, 17
proc_call ddf_chdir, 80, 49
proc_call ddf_getpid, 39, 172
proc_call ddf_pipe2, 293, 59
proc_call ddf_wait4, 61, 260
proc_call ddf_execve, 59, 221
proc_call ddf_fchmodat, 268, 53
proc_call ddf_faccessat, 269, 48
proc_call ddf_ppoll, 271, 73

/* ddf_spawn_exec(spec: Address) -> I64
 * spec layout:
 *   +0  path      (Address, NUL-terminated)
 *   +8  argv      (Address, NULL-terminated pointer array)
 *   +16 envp      (Address, NULL-terminated pointer array)
 *   +24 cwd       (Address, 0 = inherit)
 *   +32 stdin_fd  (I32, -1 = inherit)
 *   +36 stdout_fd (I32, -1 = inherit)
 *   +40 stderr_fd (I32, -1 = inherit)
 * Forks via clone(SIGCHLD=17, 0, 0, 0, 0) and execs in the child without
 * touching checked runtime state. Returns child PID (>0) or -errno (<0). */
.globl ddf_spawn_exec
ddf_spawn_exec:
#if defined(__x86_64__)
    push %rbx
    mov %rdi, %rbx
    mov $17, %edi           /* SIGCHLD */
    xor %esi, %esi          /* stack = 0 */
    xor %edx, %edx
    xor %r10d, %r10d
    xor %r8d, %r8d
    mov $56, %eax           /* SYS_clone */
    syscall
    test %rax, %rax
    jne .Lspawn_parent_x64

    /* Child process */
    mov 24(%rbx), %rdi      /* cwd */
    test %rdi, %rdi
    jz .Lspawn_fds_x64
    mov $80, %eax           /* SYS_chdir */
    syscall
    test %rax, %rax
    js .Lspawn_child_fail_x64

.Lspawn_fds_x64:
    movslq 32(%rbx), %rdi   /* stdin_fd */
    test %rdi, %rdi
    js .Lspawn_stdout_x64
    cmp $0, %rdi
    je .Lspawn_stdout_x64
    xor %esi, %esi
    xor %edx, %edx
    mov $292, %eax          /* SYS_dup3 */
    syscall
    test %rax, %rax
    js .Lspawn_child_fail_x64

.Lspawn_stdout_x64:
    movslq 36(%rbx), %rdi   /* stdout_fd */
    test %rdi, %rdi
    js .Lspawn_stderr_x64
    cmp $1, %rdi
    je .Lspawn_stderr_x64
    mov $1, %esi
    xor %edx, %edx
    mov $292, %eax          /* SYS_dup3 */
    syscall
    test %rax, %rax
    js .Lspawn_child_fail_x64

.Lspawn_stderr_x64:
    movslq 40(%rbx), %rdi   /* stderr_fd */
    test %rdi, %rdi
    js .Lspawn_exec_x64
    cmp $2, %rdi
    je .Lspawn_exec_x64
    mov $2, %esi
    xor %edx, %edx
    mov $292, %eax          /* SYS_dup3 */
    syscall
    test %rax, %rax
    js .Lspawn_child_fail_x64

.Lspawn_exec_x64:
    mov 0(%rbx), %rdi       /* path */
    mov 8(%rbx), %rsi       /* argv */
    mov 16(%rbx), %rdx      /* envp */
    mov $59, %eax           /* SYS_execve */
    syscall

.Lspawn_child_fail_x64:
    mov $127, %edi
    mov $231, %eax          /* SYS_exit_group */
    syscall
    ud2

.Lspawn_parent_x64:
    pop %rbx
    ret

#elif defined(__aarch64__)
    stp x19, x30, [sp, #-16]!
    mov x19, x0
    mov x0, #17             /* SIGCHLD */
    mov x1, xzr
    mov x2, xzr
    mov x3, xzr
    mov x4, xzr
    mov x8, #220            /* SYS_clone */
    svc #0
    cbnz x0, .Lspawn_parent_a64

    ldr x0, [x19, #24]
    cbz x0, .Lspawn_fds_a64
    mov x8, #49             /* SYS_chdir */
    svc #0
    tbnz x0, #63, .Lspawn_child_fail_a64

.Lspawn_fds_a64:
    ldrsw x0, [x19, #32]
    tbnz x0, #63, .Lspawn_stdout_a64
    cbz x0, .Lspawn_stdout_a64
    mov x1, #0
    mov x2, #0
    mov x8, #24             /* SYS_dup3 */
    svc #0
    tbnz x0, #63, .Lspawn_child_fail_a64

.Lspawn_stdout_a64:
    ldrsw x0, [x19, #36]
    tbnz x0, #63, .Lspawn_stderr_a64
    cmp x0, #1
    b.eq .Lspawn_stderr_a64
    mov x1, #1
    mov x2, #0
    mov x8, #24
    svc #0
    tbnz x0, #63, .Lspawn_child_fail_a64

.Lspawn_stderr_a64:
    ldrsw x0, [x19, #40]
    tbnz x0, #63, .Lspawn_exec_a64
    cmp x0, #2
    b.eq .Lspawn_exec_a64
    mov x1, #2
    mov x2, #0
    mov x8, #24
    svc #0
    tbnz x0, #63, .Lspawn_child_fail_a64

.Lspawn_exec_a64:
    ldr x0, [x19, #0]
    ldr x1, [x19, #8]
    ldr x2, [x19, #16]
    mov x8, #221            /* SYS_execve */
    svc #0

.Lspawn_child_fail_a64:
    mov x0, #127
    mov x8, #94             /* SYS_exit_group */
    svc #0
    brk #0

.Lspawn_parent_a64:
    ldp x19, x30, [sp], #16
    ret

#elif defined(__riscv)
    addi sp, sp, -16
    sd s1, 0(sp)
    sd ra, 8(sp)
    mv s1, a0
    li a0, 17               /* SIGCHLD */
    li a1, 0
    li a2, 0
    li a3, 0
    li a4, 0
    li a7, 220              /* SYS_clone */
    ecall
    bnez a0, .Lspawn_parent_rv

    ld a0, 24(s1)
    beqz a0, .Lspawn_fds_rv
    li a7, 49               /* SYS_chdir */
    ecall
    bltz a0, .Lspawn_child_fail_rv

.Lspawn_fds_rv:
    lw a0, 32(s1)
    bltz a0, .Lspawn_stdout_rv
    beqz a0, .Lspawn_stdout_rv
    li a1, 0
    li a2, 0
    li a7, 24               /* SYS_dup3 */
    ecall
    bltz a0, .Lspawn_child_fail_rv

.Lspawn_stdout_rv:
    lw a0, 36(s1)
    bltz a0, .Lspawn_stderr_rv
    li t0, 1
    beq a0, t0, .Lspawn_stderr_rv
    li a1, 1
    li a2, 0
    li a7, 24
    ecall
    bltz a0, .Lspawn_child_fail_rv

.Lspawn_stderr_rv:
    lw a0, 40(s1)
    bltz a0, .Lspawn_exec_rv
    li t0, 2
    beq a0, t0, .Lspawn_exec_rv
    li a1, 2
    li a2, 0
    li a7, 24
    ecall
    bltz a0, .Lspawn_child_fail_rv

.Lspawn_exec_rv:
    ld a0, 0(s1)
    ld a1, 8(s1)
    ld a2, 16(s1)
    li a7, 221              /* SYS_execve */
    ecall

.Lspawn_child_fail_rv:
    li a0, 127
    li a7, 94               /* SYS_exit_group */
    ecall
    ebreak

.Lspawn_parent_rv:
    ld s1, 0(sp)
    ld ra, 8(sp)
    addi sp, sp, 16
    ret
#endif

.section .note.GNU-stack,"",%progbits
