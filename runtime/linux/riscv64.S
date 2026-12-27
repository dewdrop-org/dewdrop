.text
#ifndef DEW_HOST_LIBC
.globl _start
.type _start,@function
_start:
#ifdef DEW_DEBUG_UNWIND
    .cfi_startproc
    .cfi_undefined ra
#endif
    .option push
    .option norelax
    la gp, __global_pointer$
    la tp, .Lmain_tls
    .option pop
    mv s0, zero
#if defined(DEW_DEBUG_INSPECT)
    mv a0, sp
    call dd_debug_root_enter
#endif
    ld a0, 0(sp)
    addi a1, sp, 8
    slli t0, a0, 3
    add t0, a1, t0
    addi t0, t0, 8
    la t1, environ
    sd t0, 0(t1)
    call dd_main
    tail dd_os_exit
#ifdef DEW_DEBUG_UNWIND
    .cfi_endproc
#endif
.size _start, .-_start
#endif

.globl dd_os_thread_key
dd_os_thread_key:
    mv a0, tp
    ret

.globl dd_os_reserve
dd_os_reserve:
    mv a1, a0
    li a0, 0
    li a2, 0
    li a3, 0x22                     # MAP_PRIVATE | MAP_ANONYMOUS
    li a4, -1
    li a5, 0
    li a7, 222                      # mmap
    ecall
    li t0, -4095
    bltu a0, t0, 1f
    li a0, 0
1:  ret

.globl dd_os_commit, dd_os_publish
#ifdef DEW_DEBUG_UNWIND
.type dd_os_commit,@function
.type dd_os_publish,@function
#endif
dd_os_commit:
#ifdef DEW_DEBUG_UNWIND
    // Commit jumps into the publish wrapper after the stack is restored.
    .cfi_startproc
#endif
    li a2, 3                        # PROT_READ | PROT_WRITE
    j .Lprotect
dd_os_publish:
    addi sp, sp, -16
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 16
#endif
    sd a0, 0(sp)
    sd a1, 8(sp)
    add a1, a1, a0                   # exclusive end of the code range
    li a2, 0                        # synchronize across thread migration
    li a7, 259                      # riscv_flush_icache
    ecall
    ld a1, 8(sp)
    mv t0, a0
    ld a0, 0(sp)
    addi sp, sp, 16
#ifdef DEW_DEBUG_UNWIND
    .cfi_def_cfa_offset 0
#endif
    bnez t0, 1f
    li a2, 5                        # PROT_READ | PROT_EXEC
.Lprotect:
    li a7, 226                      # mprotect
    ecall
    seqz a0, a0
    ret
1:  li a0, 0
    ret
#ifdef DEW_DEBUG_UNWIND
    .cfi_endproc
    .size dd_os_commit, dd_os_publish-dd_os_commit
    .size dd_os_publish, .-dd_os_publish
#endif

.globl dd_os_release
dd_os_release:
    li a7, 215                      # munmap
    ecall
    seqz a0, a0
    ret

.globl dd_os_write
dd_os_write:
    li a7, 64                       # write
    ecall
    ret

.globl dd_os_exit
dd_os_exit:
    li a7, 94                       # exit_group
    ecall
    ebreak

.globl dd_os_linux_syscall5
dd_os_linux_syscall5:
    mv a7, a0
    mv a0, a1
    mv a1, a2
    mv a2, a3
    mv a3, a4
    mv a4, a5
    li a5, 0
    ecall
    ret

.globl dd_os_linux_syscall6
dd_os_linux_syscall6:
    mv a7, a0
    mv t0, a1
    ld a0, 0(t0)
    ld a1, 8(t0)
    ld a2, 16(t0)
    ld a3, 24(t0)
    ld a4, 32(t0)
    ld a5, 40(t0)
    ecall
    ret

.globl dd_os_linux_fork
dd_os_linux_fork:
    li a0, 17                       # SIGCHLD
    li a1, 0
    li a2, 0
    li a3, 0
    li a4, 0
    li a7, 220                      # SYS_clone
    ecall
    ret

.globl dd_os_linux_environ
dd_os_linux_environ:
#ifndef DEW_HOST_LIBC
    la t0, environ
    ld a0, 0(t0)
#else
    li a0, 0
#endif
    ret

.globl dd_os_linux_thread_start
dd_os_linux_thread_start:
    andi a0, a0, -16
    addi a0, a0, -32
    sd a1, 0(a0)                    # fn_ptr
    sd a2, 8(a0)                    # arg
    sd a4, 16(a0)                   # tls_ptr
    mv a1, a0                       # child_stack
    li a0, 0x003D0F00               # CLONE flags
    mv a2, a3                       # ptid
    mv t0, a3                       # save ctid
    mv a3, a4                       # tls
    mv a4, t0                       # ctid
    li a7, 220                      # SYS_clone
    ecall
    bnez a0, 1f
    mv s0, zero
    ld t0, 0(sp)
    ld a0, 8(sp)
    ld s1, 16(sp)
    addi sp, sp, 32
    jalr t0
    sd a0, 24(s1)
    li a0, 0
    li a7, 93                       # SYS_exit (thread-only)
    ecall
    ebreak
1:  ret

.section .data
.balign 8
.Lmain_tls:
    .quad .Lmain_tls
    .quad 0
    .long 0
    .long 0xD3E77150
    .quad 0
    .quad 0
#ifndef DEW_HOST_LIBC
.globl environ
.balign 8
environ:
    .quad 0
#endif

.section .note.GNU-stack,"",@progbits
