/* Win32 Debug API ABI thunks for dewbug (SysV x64 -> Win64; pass-through on Windows ARM64).
 * Linked ONLY when --debugger-host is passed for Windows. Zero CRT, zero external libraries. */
.text
#if defined(__x86_64__)
.macro ll_win name, target
.seh_proc ddf_win_\name
.globl ddf_win_\name
ddf_win_\name:
    sub $56, %rsp
    .seh_stackalloc 56
    .seh_endprologue
    mov %r8, 32(%rsp)
    mov %r9, 40(%rsp)
    mov %rcx, %r9
    mov %rdx, %r8
    mov %rsi, %rdx
    mov %rdi, %rcx
    call \target
    add $56, %rsp
    ret
.seh_endproc
.endm

/* ddf_win_create_proc_debug(wide_path, startup_info, proc_info) -> BOOL
 * Calls CreateProcessW(wide_path, NULL, NULL, NULL, FALSE, DEBUG_ONLY_THIS_PROCESS=2, NULL, NULL, si, pi). */
.seh_proc ddf_win_create_proc_debug
.globl ddf_win_create_proc_debug
ddf_win_create_proc_debug:
    sub $88, %rsp
    .seh_stackalloc 88
    .seh_endprologue
    mov %rsi, 64(%rsp)          /* lpStartupInfo */
    mov %rdx, 72(%rsp)          /* lpProcessInformation (preserve before clearing %edx) */
    mov %rdi, %rcx              /* lpApplicationName */
    xor %edx, %edx              /* lpCommandLine = NULL */
    xor %r8d, %r8d              /* lpProcessAttributes = NULL */
    xor %r9d, %r9d              /* lpThreadAttributes = NULL */
    movq $0, 32(%rsp)           /* bInheritHandles = FALSE */
    movq $2, 40(%rsp)           /* dwCreationFlags = DEBUG_ONLY_THIS_PROCESS */
    movq $0, 48(%rsp)           /* lpEnvironment = NULL */
    movq $0, 56(%rsp)           /* lpCurrentDirectory = NULL */
    call CreateProcessW
    add $88, %rsp
    ret
.seh_endproc

/* ddf_win_create_proc_debug_ex(wide_path, wide_cmd, wide_env, wide_cwd, si, pi) -> BOOL
 * Calls CreateProcessW(wide_path, wide_cmd, NULL, NULL, FALSE, flags, wide_env, wide_cwd, si, pi). */
.seh_proc ddf_win_create_proc_debug_ex
.globl ddf_win_create_proc_debug_ex
ddf_win_create_proc_debug_ex:
    sub $88, %rsp
    .seh_stackalloc 88
    .seh_endprologue
    mov %r8, 64(%rsp)           /* lpStartupInfo */
    mov %r9, 72(%rsp)           /* lpProcessInformation */
    mov %rdx, 48(%rsp)          /* lpEnvironment */
    mov %rcx, 56(%rsp)          /* lpCurrentDirectory */
    mov $2, %eax                /* DEBUG_ONLY_THIS_PROCESS */
    test %rdx, %rdx
    jz .Lwin_dbg_ex_no_env
    or $0x400, %eax             /* CREATE_UNICODE_ENVIRONMENT */
.Lwin_dbg_ex_no_env:
    mov %rax, 40(%rsp)          /* dwCreationFlags */
    movq $0, 32(%rsp)           /* bInheritHandles = FALSE */
    mov %rdi, %rcx              /* lpApplicationName */
    mov %rsi, %rdx              /* lpCommandLine */
    xor %r8d, %r8d              /* lpProcessAttributes = NULL */
    xor %r9d, %r9d              /* lpThreadAttributes = NULL */
    call CreateProcessW
    add $88, %rsp
    ret
.seh_endproc

#elif defined(__aarch64__)
.macro ll_win name, target
.globl ddf_win_\name
ddf_win_\name:
    b \target
.endm

.globl ddf_win_create_proc_debug
ddf_win_create_proc_debug:
    sub sp, sp, #32
    stp x29, x30, [sp, #16]
    add x29, sp, #16
    stp x1, x2, [sp, #0]        /* stack args 9 & 10: si, pi at [sp+0], [sp+8] */
    mov x1, #0
    mov x2, #0
    mov x3, #0
    mov x4, #0
    mov x5, #2                  /* DEBUG_ONLY_THIS_PROCESS */
    mov x6, #0
    mov x7, #0
    bl CreateProcessW
    ldp x29, x30, [sp, #16]
    add sp, sp, #32
    ret

.globl ddf_win_create_proc_debug_ex
ddf_win_create_proc_debug_ex:
    sub sp, sp, #32
    stp x29, x30, [sp, #16]
    add x29, sp, #16
    stp x4, x5, [sp, #0]        /* stack args 9 & 10: si, pi */
    mov x6, x2                  /* lpEnvironment */
    mov x7, x3                  /* lpCurrentDirectory */
    mov x2, #0                  /* lpProcessAttributes */
    mov x3, #0                  /* lpThreadAttributes */
    mov x4, #0                  /* bInheritHandles */
    mov x5, #2                  /* DEBUG_ONLY_THIS_PROCESS */
    cbz x6, .Lwin_a64_ex_no_env
    orr x5, x5, #0x400          /* CREATE_UNICODE_ENVIRONMENT */
.Lwin_a64_ex_no_env:
    bl CreateProcessW
    ldp x29, x30, [sp, #16]
    add sp, sp, #32
    ret
#else
#error Unsupported Windows architecture for dewbug
#endif

ll_win debug_active, DebugActiveProcess
ll_win debug_stop, DebugActiveProcessStop
ll_win wait_debug, WaitForDebugEvent
ll_win cont_debug, ContinueDebugEvent
ll_win open_proc, OpenProcess
ll_win open_thread, OpenThread
ll_win read_mem, ReadProcessMemory
ll_win write_mem, WriteProcessMemory
ll_win get_ctx, GetThreadContext
ll_win set_ctx, SetThreadContext
ll_win terminate, TerminateProcess
ll_win get_env_strings, GetEnvironmentStringsW
ll_win free_env_strings, FreeEnvironmentStringsW

.globl ddf_win_debug_state_ptr
ddf_win_debug_state_ptr:
#if defined(__x86_64__)
    lea ll_win_debug_state(%rip), %rax
    ret
#elif defined(__aarch64__)
    adrp x0, ll_win_debug_state
    add x0, x0, :lo12:ll_win_debug_state
    ret
#endif

.bss
.balign 8
ll_win_debug_state:
    .zero 48
