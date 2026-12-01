.text
.globl check_worker_preservation
check_worker_preservation:
    /* SysV entry. Set up a Windows call with nonvolatile registers live. */
    sub $40, %rsp
    mov %rdi, %rax
    mov %rsi, %rcx
    mov $0x123, %edi
    mov $0x456, %esi
    pcmpeqd %xmm6, %xmm6
    pcmpeqd %xmm15, %xmm15
    call *%rax
    cmp $0x123, %edi
    jne .Lbad
    cmp $0x456, %esi
    jne .Lbad
    pmovmskb %xmm6, %ecx
    cmp $65535, %ecx
    jne .Lbad
    pmovmskb %xmm15, %ecx
    cmp $65535, %ecx
    jne .Lbad
    add $40, %rsp
    ret
.Lbad:
    xor %eax, %eax
    add $40, %rsp
    ret

.globl ddf_worker
ddf_worker:
    /* Check the SysV stack rule and deliberately overwrite registers that
     * the Windows caller expects its callback to preserve. */
    mov %rsp, %rax
    and $15, %eax
    cmp $8, %eax
    jne .Lmisaligned
    lea 1(%rdi), %eax
    xor %edi, %edi
    xor %esi, %esi
    pxor %xmm6, %xmm6
    pxor %xmm15, %xmm15
    ret
.Lmisaligned:
    xor %eax, %eax
    ret

.section .note.GNU-stack,"",%progbits
