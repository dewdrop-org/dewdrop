.text

/* uint32_t probe_call_brace_special(uint32_t start, uint32_t limit, uint32_t *bad);
 * Poisons upper 32 bits of both U32 register arguments and checks that all
 * SysV AMD64 callee-saved GPRs are preserved. Seven pushes (56 B) keep %rsp
 * 16-byte aligned before the call. */
.globl probe_call_brace_special
.type probe_call_brace_special,@function
probe_call_brace_special:
    push %rbx
    push %rbp
    push %r12
    push %r13
    push %r14
    push %r15
    push %rdx
    movabs $0x1111222233334444, %rbx
    movabs $0x5555666677778888, %rbp
    movabs $0x9999aaaabbbbcccc, %r12
    movabs $0xddddeeeeffff0001, %r13
    movabs $0x0123456789abcdef, %r14
    movabs $0xfedcba9876543210, %r15
    movabs $0xdeadbeef00000000, %r10
    mov %edi, %edi
    or %r10, %rdi
    mov %esi, %esi
    or %r10, %rsi
    call __wrap_dh_source_brace_special
    xor %ecx, %ecx
    movabs $0x1111222233334444, %r10
    cmp %r10, %rbx
    setne %dl
    or %dl, %cl
    movabs $0x5555666677778888, %r10
    cmp %r10, %rbp
    setne %dl
    or %dl, %cl
    movabs $0x9999aaaabbbbcccc, %r10
    cmp %r10, %r12
    setne %dl
    or %dl, %cl
    movabs $0xddddeeeeffff0001, %r10
    cmp %r10, %r13
    setne %dl
    or %dl, %cl
    movabs $0x0123456789abcdef, %r10
    cmp %r10, %r14
    setne %dl
    or %dl, %cl
    movabs $0xfedcba9876543210, %r10
    cmp %r10, %r15
    setne %dl
    or %dl, %cl
    pop %rdx
    mov %ecx, (%rdx)
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbp
    pop %rbx
    ret
.size probe_call_brace_special, .-probe_call_brace_special

.section .note.GNU-stack,"",%progbits
