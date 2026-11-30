.text
movq %r9, %r12
movabsq $0x1122334455667788, %r15
movl $0xffffffff, %r10d
movb %spl, 8(%r12)
movzwl (%r13), %r8d
movq -129(%rsp), %r9
movzbl %spl, %r10d
setne %sil
imulq %r8, %r15
xorl %r12d, %r9d
sarq %cl, %r14
pushq %r12
popq %r12
subq $256, %rsp
addq $256, %rsp
movd %r11d, %xmm9
movq %xmm10, %r8
addss %xmm1, %xmm0
divsd %xmm1, %xmm0
ucomiss %xmm1, %xmm0
ucomisd %xmm1, %xmm0
cqto
idivq %rcx
xorl %edx, %edx
divl %ecx
negq %rax
shrq $32, %r9
jne .+4096
callq .-4096
jmp .-256
ud2
nop
retq
movdqu -129(%r12), %xmm11
movdqu %xmm9, (%r13)
movdqu %xmm0, (%rsp)
paddd %xmm9, %xmm10
psadbw %xmm1, %xmm0
pshufd $0x4e, %xmm11, %xmm9
subq $16, %r9
