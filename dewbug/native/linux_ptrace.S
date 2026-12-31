/* Linux ptrace/process-control raw syscall wrappers for dewbug.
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
#error Unsupported dewbug Linux architecture
#endif
    ret
.endm

ll_syscall ll_sys_ptrace, 101, 117
ll_syscall ll_sys_wait4, 61, 260
ll_syscall ll_sys_kill, 62, 129
ll_syscall ll_sys_tgkill, 234, 131
ll_syscall ll_sys_process_vm_readv, 310, 270
ll_syscall ll_sys_pipe2, 293, 59
ll_syscall ll_sys_fcntl, 72, 25
ll_syscall ll_sys_ppoll, 271, 73

/* ll_sys_fork_exec_traceme(path, argv, envp, fds_ptr, cwd_ptr) -> child_pid or -errno.
 * fds_ptr (optional, 0 to inherit): 4 x u32 = [out_rfd, out_wfd, err_rfd, err_wfd].
 * cwd_ptr (optional, 0 to inherit): NUL-terminated working directory path.
 * Forks a child, redirects stdout/stderr to the pipe write ends (if provided),
 * changes working directory (if cwd_ptr != 0), executes PTRACE_TRACEME + execve
 * atomically, and returns child PID to parent. */
.globl ll_sys_fork_exec_traceme
ll_sys_fork_exec_traceme:
#if defined(__x86_64__)
    push %rbx
    push %r12
    push %r13
    push %r14
    push %r15
    mov %rdi, %rbx
    mov %rsi, %r12
    mov %rdx, %r13
    mov %rcx, %r14
    mov %r8, %r15
    mov $57, %eax          /* SYS_fork */
    syscall
    test %rax, %rax
    jnz .Lll_fork_parent
    /* Child: redirect stdout/stderr if fds_ptr != 0 */
    test %r14, %r14
    jz .Lll_skip_redir
    mov 4(%r14), %r8d      /* out_wfd */
    mov 12(%r14), %r9d     /* err_wfd */
    cmp $1, %r9d
    jne .Lll_x64_redir_out
    cmp $2, %r8d
    je .Lll_x64_dup_err_tmp
    /* err_wfd == 1 and out_wfd != 2: redirect err_wfd -> 2 before clobbering fd 1 */
    mov $1, %edi
    mov $2, %esi
    xor %edx, %edx
    mov $292, %eax         /* SYS_dup3 */
    syscall
    cmp $1, %r8d
    je .Lll_x64_clear_cloexec_1_done
    mov %r8d, %edi
    mov $1, %esi
    xor %edx, %edx
    mov $292, %eax         /* SYS_dup3 */
    syscall
    jmp .Lll_skip_redir
.Lll_x64_clear_cloexec_1_done:
    mov $1, %edi
    mov $2, %esi           /* F_SETFD */
    xor %edx, %edx
    mov $72, %eax          /* SYS_fcntl */
    syscall
    jmp .Lll_skip_redir
.Lll_x64_dup_err_tmp:
    /* err_wfd == 1 and out_wfd == 2: move err_wfd to a CLOEXEC fd >= 3 first */
    mov $1, %edi
    mov $1030, %esi        /* F_DUPFD_CLOEXEC */
    mov $3, %edx
    mov $72, %eax          /* SYS_fcntl */
    syscall
    test %rax, %rax
    js .Lll_child_ptrace_fail
    mov %eax, %r9d
.Lll_x64_redir_out:
    mov %r8d, %edi
    cmp $1, %edi
    je .Lll_x64_clear_cloexec_1
    mov $1, %esi           /* stdout */
    xor %edx, %edx         /* flags = 0 (clear O_CLOEXEC on fd 1) */
    mov $292, %eax         /* SYS_dup3 */
    syscall
    jmp .Lll_x64_redir_err
.Lll_x64_clear_cloexec_1:
    mov $2, %esi           /* F_SETFD */
    xor %edx, %edx         /* 0 (clear FD_CLOEXEC) */
    mov $72, %eax          /* SYS_fcntl */
    syscall
.Lll_x64_redir_err:
    mov %r9d, %edi
    cmp $2, %edi
    je .Lll_x64_clear_cloexec_2
    mov $2, %esi           /* stderr */
    xor %edx, %edx
    mov $292, %eax         /* SYS_dup3 */
    syscall
    jmp .Lll_skip_redir
.Lll_x64_clear_cloexec_2:
    mov $2, %esi           /* F_SETFD */
    xor %edx, %edx
    mov $72, %eax          /* SYS_fcntl */
    syscall
.Lll_skip_redir:
    /* Child: chdir(cwd_ptr) if cwd_ptr != 0 */
    test %r15, %r15
    jz .Lll_x64_skip_chdir
    mov %r15, %rdi
    mov $80, %eax          /* SYS_chdir */
    syscall
    test %rax, %rax
    js .Lll_child_chdir_fail
.Lll_x64_skip_chdir:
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
.Lll_child_chdir_fail:
    mov $125, %edi
    mov $60, %eax          /* SYS_exit */
    syscall
.Lll_child_ptrace_fail:
    mov $126, %edi
    mov $60, %eax          /* SYS_exit */
    syscall
.Lll_fork_parent:
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbx
    ret
#elif defined(__aarch64__)
    stp x19, x20, [sp, #-48]!
    stp x21, x22, [sp, #16]
    stp x23, x30, [sp, #32]
    mov x19, x0
    mov x20, x1
    mov x21, x2
    mov x22, x3
    mov x23, x4
    mov x0, #17            /* SIGCHLD */
    mov x1, #0
    mov x2, #0
    mov x3, #0
    mov x4, #0
    mov x8, #220           /* SYS_clone */
    svc #0
    cbnz x0, .Lll_fork_parent
    cbz x22, .Lll_skip_redir
    ldr w9, [x22, #4]      /* out_wfd */
    ldr w10, [x22, #12]    /* err_wfd */
    cmp w10, #1
    b.ne .Lll_a64_redir_out
    cmp w9, #2
    b.eq .Lll_a64_dup_err_tmp
    /* err_wfd == 1 and out_wfd != 2: redirect err_wfd -> 2 before clobbering fd 1 */
    mov x0, #1
    mov x1, #2
    mov x2, #0
    mov x8, #24            /* SYS_dup3 */
    svc #0
    cmp w9, #1
    b.eq .Lll_a64_clear_cloexec_1_done
    mov w0, w9
    mov x1, #1
    mov x2, #0
    mov x8, #24            /* SYS_dup3 */
    svc #0
    b .Lll_skip_redir
.Lll_a64_clear_cloexec_1_done:
    mov x0, #1
    mov x1, #2             /* F_SETFD */
    mov x2, #0
    mov x8, #25            /* SYS_fcntl */
    svc #0
    b .Lll_skip_redir
.Lll_a64_dup_err_tmp:
    /* err_wfd == 1 and out_wfd == 2: move err_wfd to a CLOEXEC fd >= 3 first */
    mov x0, #1
    mov x1, #1030          /* F_DUPFD_CLOEXEC */
    mov x2, #3
    mov x8, #25            /* SYS_fcntl */
    svc #0
    tbnz x0, #63, .Lll_child_ptrace_fail
    mov w10, w0
.Lll_a64_redir_out:
    mov w0, w9
    cmp w0, #1
    b.eq .Lll_a64_clear_cloexec_1
    mov x1, #1
    mov x2, #0
    mov x8, #24            /* SYS_dup3 */
    svc #0
    b .Lll_a64_redir_err
.Lll_a64_clear_cloexec_1:
    mov x1, #2             /* F_SETFD */
    mov x2, #0
    mov x8, #25            /* SYS_fcntl */
    svc #0
.Lll_a64_redir_err:
    mov w0, w10
    cmp w0, #2
    b.eq .Lll_a64_clear_cloexec_2
    mov x1, #2
    mov x2, #0
    mov x8, #24            /* SYS_dup3 */
    svc #0
    b .Lll_skip_redir
.Lll_a64_clear_cloexec_2:
    mov x1, #2             /* F_SETFD */
    mov x2, #0
    mov x8, #25            /* SYS_fcntl */
    svc #0
.Lll_skip_redir:
    cbz x23, .Lll_a64_skip_chdir
    mov x0, x23
    mov x8, #49            /* SYS_chdir */
    svc #0
    tbnz x0, #63, .Lll_child_chdir_fail
.Lll_a64_skip_chdir:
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
.Lll_child_chdir_fail:
    mov x0, #125
    mov x8, #93            /* SYS_exit */
    svc #0
.Lll_child_ptrace_fail:
    mov x0, #126
    mov x8, #93            /* SYS_exit */
    svc #0
.Lll_fork_parent:
    ldp x23, x30, [sp, #32]
    ldp x21, x22, [sp, #16]
    ldp x19, x20, [sp], #48
    ret
#elif defined(__riscv) && __riscv_xlen == 64
    addi sp, sp, -48
    sd s0, 0(sp)
    sd s1, 8(sp)
    sd s2, 16(sp)
    sd s3, 24(sp)
    sd s4, 32(sp)
    sd ra, 40(sp)
    mv s0, a0
    mv s1, a1
    mv s2, a2
    mv s3, a3
    mv s4, a4
    li a0, 17              /* SIGCHLD */
    li a1, 0
    li a2, 0
    li a3, 0
    li a4, 0
    li a7, 220             /* SYS_clone */
    ecall
    bnez a0, .Lll_fork_parent
    beqz s3, .Lll_skip_redir
    lwu t1, 4(s3)          /* out_wfd */
    lwu t2, 12(s3)         /* err_wfd */
    li t0, 1
    bne t2, t0, .Lll_rv64_redir_out
    li t0, 2
    beq t1, t0, .Lll_rv64_dup_err_tmp
    /* err_wfd == 1 and out_wfd != 2: redirect err_wfd -> 2 before clobbering fd 1 */
    li a0, 1
    li a1, 2
    li a2, 0
    li a7, 24              /* SYS_dup3 */
    ecall
    li t0, 1
    beq t1, t0, .Lll_rv64_clear_cloexec_1_done
    mv a0, t1
    li a1, 1
    li a2, 0
    li a7, 24              /* SYS_dup3 */
    ecall
    j .Lll_skip_redir
.Lll_rv64_clear_cloexec_1_done:
    li a0, 1
    li a1, 2               /* F_SETFD */
    li a2, 0
    li a7, 25              /* SYS_fcntl */
    ecall
    j .Lll_skip_redir
.Lll_rv64_dup_err_tmp:
    /* err_wfd == 1 and out_wfd == 2: move err_wfd to a CLOEXEC fd >= 3 first */
    li a0, 1
    li a1, 1030            /* F_DUPFD_CLOEXEC */
    li a2, 3
    li a7, 25              /* SYS_fcntl */
    ecall
    bltz a0, .Lll_child_ptrace_fail
    mv t2, a0
.Lll_rv64_redir_out:
    mv a0, t1
    li t0, 1
    beq a0, t0, .Lll_rv64_clear_cloexec_1
    li a1, 1
    li a2, 0
    li a7, 24              /* SYS_dup3 */
    ecall
    j .Lll_rv64_redir_err
.Lll_rv64_clear_cloexec_1:
    li a1, 2               /* F_SETFD */
    li a2, 0
    li a7, 25              /* SYS_fcntl */
    ecall
.Lll_rv64_redir_err:
    mv a0, t2
    li t0, 2
    beq a0, t0, .Lll_rv64_clear_cloexec_2
    li a1, 2
    li a2, 0
    li a7, 24              /* SYS_dup3 */
    ecall
    j .Lll_skip_redir
.Lll_rv64_clear_cloexec_2:
    li a1, 2               /* F_SETFD */
    li a2, 0
    li a7, 25              /* SYS_fcntl */
    ecall
.Lll_skip_redir:
    beqz s4, .Lll_rv64_skip_chdir
    mv a0, s4
    li a7, 49              /* SYS_chdir */
    ecall
    bltz a0, .Lll_child_chdir_fail
.Lll_rv64_skip_chdir:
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
.Lll_child_chdir_fail:
    li a0, 125
    li a7, 93              /* SYS_exit */
    ecall
.Lll_child_ptrace_fail:
    li a0, 126
    li a7, 93              /* SYS_exit */
    ecall
.Lll_fork_parent:
    ld ra, 40(sp)
    ld s4, 32(sp)
    ld s3, 24(sp)
    ld s2, 16(sp)
    ld s1, 8(sp)
    ld s0, 0(sp)
    addi sp, sp, 48
    ret
#else
#error Unsupported dewbug Linux architecture
#endif

.macro ll_bss_ptr symbol, target
.globl \symbol
\symbol:
#if defined(__x86_64__)
    lea \target(%rip), %rax
    ret
#elif defined(__aarch64__)
    adrp x0, \target
    add x0, x0, :lo12:\target
    ret
#elif defined(__riscv) && __riscv_xlen == 64
    la a0, \target
    ret
#endif
.endm

ll_bss_ptr ll_child_fds_ptr, ll_child_fds
ll_bss_ptr ll_thread_state_ptr, ll_thread_state
ll_bss_ptr ll_child_out_buf_ptr, ll_child_out_buf
ll_bss_ptr ll_child_err_buf_ptr, ll_child_err_buf

.bss
.balign 8
ll_child_fds:
    .zero 16
.balign 8
ll_thread_state:
    .zero 1088
.balign 8
ll_child_out_buf:
    .zero 65536
.balign 8
ll_child_err_buf:
    .zero 65536

.section .note.GNU-stack,"",%progbits
