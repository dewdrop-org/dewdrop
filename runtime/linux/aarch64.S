.text
#ifndef DEW_HOST_LIBC
.globl _start
.type _start,%function
_start:
#ifdef DEW_DEBUG_UNWIND
    .cfi_startproc
    .cfi_undefined x30
#endif
    mov x29, xzr
    mov x30, xzr
    adr x9, .Lmain_tls
    msr tpidr_el0, x9
#if defined(DEW_DEBUG_INSPECT)
    mov x0, sp
    bl dd_debug_root_enter
#endif
    ldr x0, [sp]
    add x1, sp, #8
    bl dd_main
    b dd_os_exit
#ifdef DEW_DEBUG_UNWIND
    .cfi_endproc
#endif
.Lmain_tls:
    nop
.size _start, .-_start
#endif

.globl dd_os_thread_key
dd_os_thread_key:
    mrs x0, tpidr_el0
    ret

.globl dd_os_reserve
dd_os_reserve:
    mov x1, x0
    mov x0, xzr
    mov x2, xzr
    mov x3, #0x22                  // MAP_PRIVATE | MAP_ANONYMOUS
    mov x4, #-1
    mov x5, xzr
    mov x8, #222                   // mmap
    svc #0
    cmn x0, #4095
    csel x0, xzr, x0, hs
    ret

.globl dd_os_commit, dd_os_publish
dd_os_commit:
    mov x2, #3                     // PROT_READ | PROT_WRITE
    b .Lprotect
dd_os_publish:
    mov x2, #5                     // PROT_READ | PROT_EXEC
    cbz x1, .Lprotect
    // Clean data to the point of unification, then invalidate instruction lines.
    mrs x3, ctr_el0
    mov x4, #4
    ubfx x5, x3, #16, #4
    lsl x5, x4, x5
    sub x7, x5, #1
    bic x6, x0, x7
    add x7, x0, x1
1:  dc cvau, x6
    add x6, x6, x5
    cmp x6, x7
    b.lo 1b
    dsb ish
    and x5, x3, #15
    lsl x5, x4, x5
    sub x6, x5, #1
    bic x6, x0, x6
2:  ic ivau, x6
    add x6, x6, x5
    cmp x6, x7
    b.lo 2b
    dsb ish
    isb
.Lprotect:
    mov x8, #226                   // mprotect
    svc #0
    cmp x0, #0
    cset w0, eq
    ret

.globl dd_os_release
dd_os_release:
    mov x8, #215                   // munmap
    svc #0
    cmp x0, #0
    cset w0, eq
    ret

.globl dd_os_write
dd_os_write:
    mov x8, #64                    // write
    svc #0
    ret

.globl dd_os_exit
dd_os_exit:
    mov x8, #94                    // exit_group
    svc #0
    brk #0

.section .note.GNU-stack,"",%progbits
