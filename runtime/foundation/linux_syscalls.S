/* Linux UAPI entry wrappers. Values are passed in the Dew integer ABI.
 * Four or more arguments need the r10 mapping on x86-64. AArch64 and RV64
 * use the same argument register order for the listed system calls. */
.text
.macro linux_call symbol, x64, generic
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

linux_call ddf_clock_gettime, 228, 113
linux_call ddf_nanosleep, 35, 101
linux_call ddf_getrandom, 318, 278
linux_call ddf_socket, 41, 198
linux_call ddf_bind, 49, 200
linux_call ddf_getsockname, 51, 204
linux_call ddf_listen, 50, 201
linux_call ddf_connect, 42, 203
linux_call ddf_accept4, 288, 242
linux_call ddf_sendto, 44, 206
linux_call ddf_recvfrom, 45, 207
linux_call ddf_close, 3, 57
linux_call ddf_madvise, 28, 233
linux_call ddf_mmap, 9, 222
linux_call ddf_mremap, 25, 216
linux_call ddf_unlinkat, 263, 35
linux_call ddf_renameat2, 316, 276
linux_call ddf_fchmod, 91, 52
linux_call ddf_statx, 332, 291
linux_call ddf_lseek, 8, 62
linux_call ddf_pread64, 17, 67
linux_call ddf_pwrite64, 18, 68
linux_call ddf_ftruncate, 77, 46
linux_call ddf_fsync, 74, 82
linux_call ddf_fdatasync, 75, 83
linux_call ddf_mkdirat, 258, 34
linux_call ddf_getdents64, 217, 61
linux_call ddf_shutdown, 48, 210
linux_call ddf_setsockopt, 54, 208
linux_call ddf_getpeername, 52, 205
.section .note.GNU-stack,"",%progbits
