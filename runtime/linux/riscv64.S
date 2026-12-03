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
    call dd_main
    tail dd_os_exit
#ifdef DEW_DEBUG_UNWIND
    .cfi_endproc
#endif
.Lmain_tls:
    nop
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

.section .note.GNU-stack,"",@progbits
