/* Dew's native integer ABI is SysV on x64. Win32 consumes four register
 * arguments and caller-provided shadow space, with later arguments on stack.
 * On Windows ARM64 the signatures below use the same register ABI as Dew. */
.text
#if defined(__x86_64__)
.macro win name, target
#ifdef __ELF__
    .pushsection .text.ddf_win_\name,"ax",@progbits
#else
    .seh_proc ddf_win_\name
#endif
    .globl ddf_win_\name
ddf_win_\name:
    sub $56, %rsp
#ifndef __ELF__
    .seh_stackalloc 56
    .seh_endprologue
#endif
    mov %r8, 32(%rsp)
    mov %r9, 40(%rsp)
    mov %rcx, %r9
    mov %rdx, %r8
    mov %rsi, %rdx
    mov %rdi, %rcx
    call \target
    add $56, %rsp
    ret
#ifdef __ELF__
    .popsection
#else
    .seh_endproc
#endif
.endm

#ifndef __ELF__
.seh_proc ddf_win_open
#endif
.globl ddf_win_open
ddf_win_open:
    sub $56, %rsp
#ifndef __ELF__
    .seh_stackalloc 56
    .seh_endprologue
#endif
    mov %rdi, %rcx
    mov $0x80000000, %edx
    mov $1, %r8d
    xor %r9d, %r9d
    movq $3, 32(%rsp)
    movq $0x80, 40(%rsp)
    movq $0, 48(%rsp)
    call CreateFileW
    add $56, %rsp
    ret
#ifndef __ELF__
.seh_endproc
#endif

.macro dew_entry name, target, count
#ifndef __ELF__
.seh_proc \name
#endif
\name:
    /* The Windows caller owns these registers across the call. A Dew
     * callee uses SysV preservation and can freely modify all of them. */
    push %rdi
#ifndef __ELF__
    .seh_pushreg %rdi
#endif
    push %rsi
#ifndef __ELF__
    .seh_pushreg %rsi
#endif
    sub $168, %rsp
#ifndef __ELF__
    .seh_stackalloc 168
#endif
    movdqu %xmm6, 0(%rsp)
#ifndef __ELF__
    .seh_savexmm %xmm6, 0
#endif
    movdqu %xmm7, 16(%rsp)
#ifndef __ELF__
    .seh_savexmm %xmm7, 16
#endif
    movdqu %xmm8, 32(%rsp)
#ifndef __ELF__
    .seh_savexmm %xmm8, 32
#endif
    movdqu %xmm9, 48(%rsp)
#ifndef __ELF__
    .seh_savexmm %xmm9, 48
#endif
    movdqu %xmm10, 64(%rsp)
#ifndef __ELF__
    .seh_savexmm %xmm10, 64
#endif
    movdqu %xmm11, 80(%rsp)
#ifndef __ELF__
    .seh_savexmm %xmm11, 80
#endif
    movdqu %xmm12, 96(%rsp)
#ifndef __ELF__
    .seh_savexmm %xmm12, 96
#endif
    movdqu %xmm13, 112(%rsp)
#ifndef __ELF__
    .seh_savexmm %xmm13, 112
#endif
    movdqu %xmm14, 128(%rsp)
#ifndef __ELF__
    .seh_savexmm %xmm14, 128
#endif
    movdqu %xmm15, 144(%rsp)
#ifndef __ELF__
    .seh_savexmm %xmm15, 144
#endif
#ifndef __ELF__
    .seh_endprologue
#endif
    mov %rcx, %rdi
    .if \count > 1
    mov %rdx, %rsi
    .endif
    call \target
    movdqu 0(%rsp), %xmm6
    movdqu 16(%rsp), %xmm7
    movdqu 32(%rsp), %xmm8
    movdqu 48(%rsp), %xmm9
    movdqu 64(%rsp), %xmm10
    movdqu 80(%rsp), %xmm11
    movdqu 96(%rsp), %xmm12
    movdqu 112(%rsp), %xmm13
    movdqu 128(%rsp), %xmm14
    movdqu 144(%rsp), %xmm15
    add $168, %rsp
    pop %rsi
    pop %rdi
    ret
#ifndef __ELF__
.seh_endproc
#endif
.endm

#ifdef DEW_CHECKED_RUNTIME
.globl dd_os_spawn_probe
dew_entry dd_os_spawn_probe, dd_checked_spawn_probe, 2
#ifdef DEW_TASKS
.globl ddc_task_start
dew_entry ddc_task_start, dd_task_worker_main, 1
#endif

/* CreateFileW(lpFileName, dwDesiredAccess, dwShareMode, lpSecurityAttributes,
 *             dwCreationDisposition, dwFlagsAndAttributes, hTemplateFile=NULL) */
#ifndef __ELF__
.seh_proc ddf_win_create_file
#endif
.globl ddf_win_create_file
ddf_win_create_file:
    sub $56, %rsp
#ifndef __ELF__
    .seh_stackalloc 56
    .seh_endprologue
#endif
    mov %r8, 32(%rsp)
    mov %r9, 40(%rsp)
    movq $0, 48(%rsp)
    mov %rcx, %r9
    mov %rdx, %r8
    mov %rsi, %rdx
    mov %rdi, %rcx
    call CreateFileW
    add $56, %rsp
    ret
#ifndef __ELF__
.seh_endproc
#endif

/* CreateProcessW(lpApplicationName, lpCommandLine, NULL, NULL, bInheritHandles,
 *                0, NULL, lpCurrentDirectory, lpStartupInfo, lpProcessInformation) */
#ifndef __ELF__
.seh_proc ddf_win_create_process
#endif
.globl ddf_win_create_process
ddf_win_create_process:
    sub $88, %rsp
#ifndef __ELF__
    .seh_stackalloc 88
    .seh_endprologue
#endif
    mov %rdx, 32(%rsp)      /* arg5: bInheritHandles */
    movq $0, 40(%rsp)       /* arg6: dwCreationFlags = 0 */
    movq $0, 48(%rsp)       /* arg7: lpEnvironment = NULL */
    mov %rcx, 56(%rsp)      /* arg8: lpCurrentDirectory */
    mov %r8, 64(%rsp)       /* arg9: lpStartupInfo */
    mov %r9, 72(%rsp)       /* arg10: lpProcessInformation */
    mov %rdi, %rcx          /* arg1: lpApplicationName */
    mov %rsi, %rdx          /* arg2: lpCommandLine */
    xor %r8d, %r8d          /* arg3: lpProcessAttributes = NULL */
    xor %r9d, %r9d          /* arg4: lpThreadAttributes = NULL */
    call CreateProcessW
    add $88, %rsp
    ret
#ifndef __ELF__
.seh_endproc
#endif
#else
.globl ddf_worker_address
ddf_worker_address:
    lea .Lworker(%rip), %rax
    ret

dew_entry .Lworker, ddf_worker, 1
#endif

#elif defined(__aarch64__)
.macro win name, target
    .globl ddf_win_\name
ddf_win_\name:
    b \target
.endm
.globl ddf_win_open
ddf_win_open:
    mov w1, #0x80000000
    mov w2, #1
    mov x3, xzr
    mov w4, #3
    mov w5, #0x80
    mov x6, xzr
    b CreateFileW

#ifdef DEW_CHECKED_RUNTIME
.globl dd_os_spawn_probe
dd_os_spawn_probe:
    b dd_checked_spawn_probe
#ifdef DEW_TASKS
.globl ddc_task_start
ddc_task_start:
    b dd_task_worker_main
#endif

.globl ddf_win_create_file
ddf_win_create_file:
    mov x6, xzr
    b CreateFileW

.seh_proc ddf_win_create_process
.globl ddf_win_create_process
ddf_win_create_process:
    sub sp, sp, #32
    .seh_stackalloc 32
    stp x29, x30, [sp, #16]
    .seh_save_fplr 16
    .seh_endprologue
    str x4, [sp, #0]
    str x5, [sp, #8]
    mov x7, x3
    mov x4, x2
    mov x2, xzr
    mov x3, xzr
    mov x5, xzr
    mov x6, xzr
    bl CreateProcessW
    .seh_startepilogue
    ldp x29, x30, [sp, #16]
    .seh_save_fplr 16
    add sp, sp, #32
    .seh_stackalloc 32
    .seh_endepilogue
    ret
.seh_endproc
#else
.globl ddf_worker_address
ddf_worker_address:
    adrp x0, ddf_worker
    add x0, x0, :lo12:ddf_worker
    ret
#endif
#endif

win allocate, VirtualAlloc
win protect, VirtualProtect
win release, VirtualFree
win flush, FlushInstructionCache
win process, GetCurrentProcess
win thread, GetCurrentThreadId
win standard, GetStdHandle
win write, WriteFile
win exit, ExitProcess
win create_thread, CreateThread
win wait, WaitForSingleObject
win close, CloseHandle
win command_line, GetCommandLineW
win file_size, GetFileSizeEx
win seek, SetFilePointerEx
win read, ReadFile
win wide, MultiByteToWideChar
win environment, GetEnvironmentVariableA
win lock, AcquireSRWLockExclusive
win unlock, ReleaseSRWLockExclusive
win wait_condition, SleepConditionVariableSRW
win notify_condition, WakeAllConditionVariable

#ifdef DEW_CHECKED_RUNTIME
win last_error, GetLastError
win set_last_error, SetLastError
win set_eof, SetEndOfFile
win flush_file, FlushFileBuffers
win file_info_handle, GetFileInformationByHandle
win file_attrs_ex, GetFileAttributesExW
win file_attrs, GetFileAttributesW
win create_dir, CreateDirectoryW
win delete_file, DeleteFileW
win remove_dir, RemoveDirectoryW
win move_file_ex, MoveFileExW
win find_first, FindFirstFileW
win find_next, FindNextFileW
win find_close, FindClose
win system_time_ft, GetSystemTimePreciseAsFileTime
win sleep, Sleep
win qpc, QueryPerformanceCounter
win qpf, QueryPerformanceFrequency
win current_pid, GetCurrentProcessId
win env_w, GetEnvironmentVariableW
win current_dir_w, GetCurrentDirectoryW
win module_file_name_w, GetModuleFileNameW
win create_pipe, CreatePipe
win set_handle_info, SetHandleInformation
win exit_code_proc, GetExitCodeProcess
win peek_named_pipe, PeekNamedPipe
win process_memory_info, K32GetProcessMemoryInfo
#endif


#ifdef __ELF__
.section .note.GNU-stack,"",%progbits
#endif
