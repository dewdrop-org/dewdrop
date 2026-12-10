// macOS (Darwin) libSystem ABI adapters for stdlib I/O, filesystem, process, and networking.
// Handles x86_64 vs aarch64 variadic calling conventions and $INODE64 symbol aliases.

.text

#if defined(__x86_64__)

.globl _ddf_macos_openat
_ddf_macos_openat:
    xor %eax, %eax
    jmp _openat

.globl _ddf_macos_fcntl
_ddf_macos_fcntl:
    xor %eax, %eax
    jmp _fcntl

.globl _ddf_macos_fstat
_ddf_macos_fstat:
    jmp _fstat$INODE64

.globl _ddf_macos_fstatat
_ddf_macos_fstatat:
    jmp _fstatat$INODE64

.globl _ddf_macos_fdopendir
_ddf_macos_fdopendir:
    jmp _fdopendir$INODE64

.globl _ddf_macos_readdir
_ddf_macos_readdir:
    jmp _readdir$INODE64

/* ddf_macos_spawn_exec(spec: Address) -> I64
 * spec layout:
 *   +0  path      (Address, NUL-terminated)
 *   +8  argv      (Address, NULL-terminated pointer array)
 *   +16 envp      (Address, NULL-terminated pointer array)
 *   +24 cwd       (Address, 0 = inherit)
 *   +32 stdin_fd  (I32, -1 = inherit)
 *   +36 stdout_fd (I32, -1 = inherit)
 *   +40 stderr_fd (I32, -1 = inherit)
 * Returns child PID (>0) or -1 on fork failure. */
.globl _ddf_macos_spawn_exec
_ddf_macos_spawn_exec:
    push %rbx
    push %r12
    push %r13
    push %r14
    sub $8, %rsp
    mov %rdi, %rbx
    call _fork
    cltq
    test %rax, %rax
    jne .Lmacos_spawn_parent_x64

    /* Child process */
    mov 24(%rbx), %rdi
    test %rdi, %rdi
    jz .Lmacos_spawn_fds_x64
    call _chdir
    test %eax, %eax
    js .Lmacos_spawn_fail_x64

.Lmacos_spawn_fds_x64:
    movslq 32(%rbx), %r12
    movslq 36(%rbx), %r13
    movslq 40(%rbx), %r14

    /* Relocate stdout_fd if it is 0 (would be clobbered by stdin dup2). */
    test %r13, %r13
    jnz .Lmacos_spawn_reloc_err_x64
    mov %r13d, %edi
    mov $67, %esi           /* F_DUPFD_CLOEXEC */
    mov $3, %edx
    call _ddf_macos_fcntl
    test %eax, %eax
    js .Lmacos_spawn_fail_x64
    movslq %eax, %r13

.Lmacos_spawn_reloc_err_x64:
    /* Relocate stderr_fd if it is 0 or 1. */
    cmp $1, %r14
    ja .Lmacos_spawn_stdin_x64
    mov %r14d, %edi
    mov $67, %esi           /* F_DUPFD_CLOEXEC */
    mov $3, %edx
    call _ddf_macos_fcntl
    test %eax, %eax
    js .Lmacos_spawn_fail_x64
    movslq %eax, %r14

.Lmacos_spawn_stdin_x64:
    test %r12, %r12
    js .Lmacos_spawn_stdout_x64
    jz .Lmacos_spawn_stdin_cloexec_x64
.Lmacos_spawn_dup_in_x64:
    mov %r12d, %edi
    xor %esi, %esi
    call _dup2
    test %eax, %eax
    jns .Lmacos_spawn_stdout_x64
    call ___error
    cmpl $4, (%rax)         /* EINTR */
    je .Lmacos_spawn_dup_in_x64
    jmp .Lmacos_spawn_fail_x64
.Lmacos_spawn_stdin_cloexec_x64:
    xor %edi, %edi
    mov $2, %esi            /* F_SETFD */
    xor %edx, %edx
    call _ddf_macos_fcntl
    test %eax, %eax
    js .Lmacos_spawn_fail_x64

.Lmacos_spawn_stdout_x64:
    test %r13, %r13
    js .Lmacos_spawn_stderr_x64
    cmp $1, %r13
    je .Lmacos_spawn_stdout_cloexec_x64
.Lmacos_spawn_dup_out_x64:
    mov %r13d, %edi
    mov $1, %esi
    call _dup2
    test %eax, %eax
    jns .Lmacos_spawn_stderr_x64
    call ___error
    cmpl $4, (%rax)         /* EINTR */
    je .Lmacos_spawn_dup_out_x64
    jmp .Lmacos_spawn_fail_x64
.Lmacos_spawn_stdout_cloexec_x64:
    mov $1, %edi
    mov $2, %esi            /* F_SETFD */
    xor %edx, %edx
    call _ddf_macos_fcntl
    test %eax, %eax
    js .Lmacos_spawn_fail_x64

.Lmacos_spawn_stderr_x64:
    test %r14, %r14
    js .Lmacos_spawn_exec_x64
    cmp $2, %r14
    je .Lmacos_spawn_stderr_cloexec_x64
.Lmacos_spawn_dup_err_x64:
    mov %r14d, %edi
    mov $2, %esi
    call _dup2
    test %eax, %eax
    jns .Lmacos_spawn_exec_x64
    call ___error
    cmpl $4, (%rax)         /* EINTR */
    je .Lmacos_spawn_dup_err_x64
    jmp .Lmacos_spawn_fail_x64
.Lmacos_spawn_stderr_cloexec_x64:
    mov $2, %edi
    mov $2, %esi            /* F_SETFD */
    xor %edx, %edx
    call _ddf_macos_fcntl
    test %eax, %eax
    js .Lmacos_spawn_fail_x64

.Lmacos_spawn_exec_x64:
    mov 0(%rbx), %rdi
    mov 8(%rbx), %rsi
    mov 16(%rbx), %rdx
    call _execve

.Lmacos_spawn_fail_x64:
    mov $127, %edi
    call __exit
    ud2

.Lmacos_spawn_parent_x64:
    add $8, %rsp
    pop %r14
    pop %r13
    pop %r12
    pop %rbx
    ret

#elif defined(__aarch64__)

.globl _ddf_macos_openat
_ddf_macos_openat:
    sub sp, sp, #32
    stp x29, x30, [sp, #16]
    add x29, sp, #16
    mov w3, w3
    str x3, [sp]
    bl _openat
    ldp x29, x30, [sp, #16]
    add sp, sp, #32
    ret

.globl _ddf_macos_fcntl
_ddf_macos_fcntl:
    sub sp, sp, #32
    stp x29, x30, [sp, #16]
    add x29, sp, #16
    str x2, [sp]
    bl _fcntl
    ldp x29, x30, [sp, #16]
    add sp, sp, #32
    ret

.globl _ddf_macos_fstat
_ddf_macos_fstat:
    b _fstat

.globl _ddf_macos_fstatat
_ddf_macos_fstatat:
    b _fstatat

.globl _ddf_macos_fdopendir
_ddf_macos_fdopendir:
    b _fdopendir

.globl _ddf_macos_readdir
_ddf_macos_readdir:
    b _readdir

.globl _ddf_macos_spawn_exec
_ddf_macos_spawn_exec:
    stp x29, x30, [sp, #-48]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    mov x19, x0
    bl _fork
    sxtw x0, w0
    cbnz x0, .Lmacos_spawn_parent_a64

    /* Child process */
    ldr x0, [x19, #24]
    cbz x0, .Lmacos_spawn_fds_a64
    bl _chdir
    tbnz w0, #31, .Lmacos_spawn_fail_a64

.Lmacos_spawn_fds_a64:
    ldrsw x20, [x19, #32]
    ldrsw x21, [x19, #36]
    ldrsw x22, [x19, #40]

    /* Relocate stdout_fd if it is 0. */
    cbnz x21, .Lmacos_spawn_reloc_err_a64
    mov x0, x21
    mov w1, #67             /* F_DUPFD_CLOEXEC */
    mov w2, #3
    bl _ddf_macos_fcntl
    tbnz w0, #31, .Lmacos_spawn_fail_a64
    sxtw x21, w0

.Lmacos_spawn_reloc_err_a64:
    /* Relocate stderr_fd if it is 0 or 1. */
    cmp x22, #1
    b.hi .Lmacos_spawn_stdin_a64
    mov x0, x22
    mov w1, #67             /* F_DUPFD_CLOEXEC */
    mov w2, #3
    bl _ddf_macos_fcntl
    tbnz w0, #31, .Lmacos_spawn_fail_a64
    sxtw x22, w0

.Lmacos_spawn_stdin_a64:
    tbnz x20, #63, .Lmacos_spawn_stdout_a64
    cbz x20, .Lmacos_spawn_stdin_cloexec_a64
.Lmacos_spawn_dup_in_a64:
    mov x0, x20
    mov w1, #0
    bl _dup2
    tbz w0, #31, .Lmacos_spawn_stdout_a64
    bl ___error
    ldr w8, [x0]
    cmp w8, #4              /* EINTR */
    b.eq .Lmacos_spawn_dup_in_a64
    b .Lmacos_spawn_fail_a64
.Lmacos_spawn_stdin_cloexec_a64:
    mov w0, #0
    mov w1, #2              /* F_SETFD */
    mov w2, #0
    bl _ddf_macos_fcntl
    tbnz w0, #31, .Lmacos_spawn_fail_a64

.Lmacos_spawn_stdout_a64:
    tbnz x21, #63, .Lmacos_spawn_stderr_a64
    cmp x21, #1
    b.eq .Lmacos_spawn_stdout_cloexec_a64
.Lmacos_spawn_dup_out_a64:
    mov x0, x21
    mov w1, #1
    bl _dup2
    tbz w0, #31, .Lmacos_spawn_stderr_a64
    bl ___error
    ldr w8, [x0]
    cmp w8, #4              /* EINTR */
    b.eq .Lmacos_spawn_dup_out_a64
    b .Lmacos_spawn_fail_a64
.Lmacos_spawn_stdout_cloexec_a64:
    mov w0, #1
    mov w1, #2              /* F_SETFD */
    mov w2, #0
    bl _ddf_macos_fcntl
    tbnz w0, #31, .Lmacos_spawn_fail_a64

.Lmacos_spawn_stderr_a64:
    tbnz x22, #63, .Lmacos_spawn_exec_a64
    cmp x22, #2
    b.eq .Lmacos_spawn_stderr_cloexec_a64
.Lmacos_spawn_dup_err_a64:
    mov x0, x22
    mov w1, #2
    bl _dup2
    tbz w0, #31, .Lmacos_spawn_exec_a64
    bl ___error
    ldr w8, [x0]
    cmp w8, #4              /* EINTR */
    b.eq .Lmacos_spawn_dup_err_a64
    b .Lmacos_spawn_fail_a64
.Lmacos_spawn_stderr_cloexec_a64:
    mov w0, #2
    mov w1, #2              /* F_SETFD */
    mov w2, #0
    bl _ddf_macos_fcntl
    tbnz w0, #31, .Lmacos_spawn_fail_a64

.Lmacos_spawn_exec_a64:
    ldr x0, [x19, #0]
    ldr x1, [x19, #8]
    ldr x2, [x19, #16]
    bl _execve

.Lmacos_spawn_fail_a64:
    mov w0, #127
    bl __exit
    brk #0

.Lmacos_spawn_parent_a64:
    ldp x21, x22, [sp, #32]
    ldp x19, x20, [sp, #16]
    ldp x29, x30, [sp], #48
    ret

#endif
