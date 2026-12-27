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
    adrp x9, .Lmain_tls
    add x9, x9, :lo12:.Lmain_tls
    msr tpidr_el0, x9
#if defined(DEW_DEBUG_INSPECT)
    mov x0, sp
    bl dd_debug_root_enter
#endif
    ldr x0, [sp]
    add x1, sp, #8
    add x2, x1, x0, lsl #3
    add x2, x2, #8
    adrp x3, environ
    str x2, [x3, :lo12:environ]
    bl dd_main
    b dd_os_exit
#ifdef DEW_DEBUG_UNWIND
    .cfi_endproc
#endif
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

.globl dd_os_linux_syscall5
dd_os_linux_syscall5:
    mov x8, x0
    mov x0, x1
    mov x1, x2
    mov x2, x3
    mov x3, x4
    mov x4, x5
    mov x5, xzr
    svc #0
    ret

.globl dd_os_linux_syscall6
dd_os_linux_syscall6:
    mov x8, x0
    mov x9, x1
    ldr x0, [x9, #0]
    ldr x1, [x9, #8]
    ldr x2, [x9, #16]
    ldr x3, [x9, #24]
    ldr x4, [x9, #32]
    ldr x5, [x9, #40]
    svc #0
    ret

.globl dd_os_linux_fork
dd_os_linux_fork:
    mov x0, #17                    // SIGCHLD
    mov x1, xzr
    mov x2, xzr
    mov x3, xzr
    mov x4, xzr
    mov x8, #220                   // SYS_clone
    svc #0
    ret

.globl dd_os_linux_environ
dd_os_linux_environ:
#ifndef DEW_HOST_LIBC
    adrp x0, environ
    ldr x0, [x0, :lo12:environ]
#else
    mov x0, xzr
#endif
    ret

.globl dd_os_linux_thread_start
dd_os_linux_thread_start:
    and x0, x0, #-16
    sub x0, x0, #32
    str x1, [x0, #0]               // fn_ptr
    str x2, [x0, #8]               // arg
    str x4, [x0, #16]              // tls_ptr
    mov x1, x0                     // child_stack
    movz x0, #0x0f00
    movk x0, #0x003d, lsl #16      // CLONE flags
    mov x2, x3                     // ptid
    mov x5, x3                     // save ctid
    mov x3, x4                     // tls
    mov x4, x5                     // ctid
    mov x8, #220                   // SYS_clone
    svc #0
    cbnz x0, 1f
    mov x29, xzr
    ldr x9, [sp, #0]
    ldr x0, [sp, #8]
    ldr x19, [sp, #16]
    add sp, sp, #32
    blr x9
    str x0, [x19, #24]
    mov x0, xzr
    mov x8, #93                    // SYS_exit (thread-only)
    svc #0
    brk #0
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
.section .note.GNU-stack,"",%progbits
