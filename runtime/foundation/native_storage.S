/* The mapping witness uses a 64-byte-aligned zeroed context and linker-owned
 * read-only strings. Address materialization is explicit and position-relative.
 * This file also supplies one compiled instruction template for publication. */
#if defined(__APPLE__)
#define SYMBOL(name) _##name
#else
#define SYMBOL(name) name
#endif
.text
#if defined(__x86_64__)
.macro address result, symbol
    lea \symbol(%rip), \result
.endm
#define RESULT %rax
#elif defined(__aarch64__)
.macro address result, symbol
#if defined(__APPLE__)
    adrp \result, \symbol@PAGE
    add \result, \result, \symbol@PAGEOFF
#else
    adrp \result, \symbol
    add \result, \result, :lo12:\symbol
#endif
.endm
#define RESULT x0
#elif defined(__riscv)
.macro address result, symbol
    lla \result, \symbol
.endm
#define RESULT a0
#endif

.globl SYMBOL(ddf_message)
SYMBOL(ddf_message):
#if defined(__x86_64__)
    address RESULT, .Lmessages
    mov %edi, %edi
    movslq (%rax,%rdi,4), %rdx
    add %rdx, %rax
#elif defined(__aarch64__)
    address x1, .Lmessages
    ldrsw x0, [x1,w0,uxtw #2]
    add x0, x1, x0
#elif defined(__riscv)
    slli a1, a0, 2
    address a0, .Lmessages
    add a1, a0, a1
    lw a1, 0(a1)
    add a0, a0, a1
#endif
    ret

#if defined(__APPLE__)
.section __TEXT,__const
#elif defined(_WIN32)
.section .rdata,"dr"
#else
.section .rodata
#endif
.balign 8
.Lmessages:
    .long .Ldivide - .Lmessages, .Loverflow - .Lmessages, .Lnull - .Lmessages
    .long .Lbounds - .Lmessages, .Lassert - .Lmessages, .Linvalid - .Lmessages
.Ldivide:   .asciz "trap: division by zero\n"
.Loverflow: .asciz "trap: signed division overflow\n"
.Lnull:     .asciz "trap: null reference\n"
.Lbounds:   .asciz "trap: byte index out of bounds\n"
.Lassert:   .asciz "trap: assertion failed\n"
.Linvalid:  .asciz "trap: invalid check failure\n"
.globl SYMBOL(ddf_success), SYMBOL(ddf_environment_key), SYMBOL(ddf_code)
SYMBOL(ddf_success): .ascii "foundation ok\n"
SYMBOL(ddf_environment_key): .asciz "DEW_FOUNDATION_VERIFY"
.balign 4
SYMBOL(ddf_code):
    /* Clobber volatile registers while incrementing the input. The caller's
       addend must survive the indirect call. */
#if defined(__x86_64__)
    xor %ecx, %ecx
    lea 1(%rdi), %eax
    ret
    .zero 10
#elif defined(__aarch64__)
    mov x15, xzr
    mov x16, xzr
    add w0, w0, #1
    ret
#elif defined(__riscv)
    .option push
    .option norvc
    li t5, 0
    li t6, 0
    addiw a0, a0, 1
    ret
    .option pop
#endif

.bss
.balign 64
.globl SYMBOL(ddf_context)
SYMBOL(ddf_context):
    .zero 256   // Worker state, I/O result cells and desktop synchronization records.

#if !defined(__APPLE__) && !defined(_WIN32)
.section .note.GNU-stack,"",%progbits
#endif
