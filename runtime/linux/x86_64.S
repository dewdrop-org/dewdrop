.text
#ifndef DEW_HOST_LIBC
.globl _start
.type _start,@function
_start:
#ifdef DEW_DEBUG_UNWIND
    .cfi_startproc
    .cfi_def_cfa %rsp, 0
    .cfi_undefined %rip
#endif
    xor %ebp, %ebp
    mov %rsp, %r12
    and $-16, %rsp
    lea .Lmain_tls(%rip), %rsi
    mov $0x1002, %edi              # ARCH_SET_FS
    mov $158, %eax                 # arch_prctl
    syscall
    test %rax, %rax
    jne .Lstartup_failed
#if defined(DEW_DEBUG_INSPECT)
    mov %rsp, %rdi
    call dd_debug_root_enter
#endif
    mov (%r12), %rdi
    lea 8(%r12), %rsi
    call dd_main
    mov %eax, %edi
    jmp dd_os_exit
.Lstartup_failed:
    mov $70, %edi
    jmp dd_os_exit
#ifdef DEW_DEBUG_UNWIND
    .cfi_endproc
#endif
.size _start, .-_start
#endif

.globl dd_os_thread_key
dd_os_thread_key:
    mov %fs:0, %rax
    ret

.globl dd_os_reserve
dd_os_reserve:
    mov %rdi, %rsi
    xor %edi, %edi
    xor %edx, %edx
    mov $0x22, %r10d               # MAP_PRIVATE | MAP_ANONYMOUS
    mov $-1, %r8
    xor %r9d, %r9d
    mov $9, %eax                   # mmap
    syscall
    cmp $-4095, %rax
    jb 1f
    xor %eax, %eax
1:  ret

.globl dd_os_commit, dd_os_publish
dd_os_commit:
    mov $3, %edx                   # PROT_READ | PROT_WRITE
    jmp .Lprotect
dd_os_publish:
    mov $5, %edx                   # PROT_READ | PROT_EXEC
.Lprotect:
    mov $10, %eax                  # mprotect
    syscall
    test %rax, %rax
    sete %al
    movzbl %al, %eax
    ret

.globl dd_os_release
dd_os_release:
    mov $11, %eax                  # munmap
    syscall
    test %rax, %rax
    sete %al
    movzbl %al, %eax
    ret

.globl dd_os_write
dd_os_write:
    mov $1, %eax                   # write
    syscall
    ret

.globl dd_os_exit
dd_os_exit:
    mov $231, %eax                 # exit_group
    syscall
    ud2

.p2align 4
.globl dd_os_memset
.type dd_os_memset,@function
dd_os_memset:
    mov %rdi, %r8
    movzbl %sil, %eax
    cmp $256, %rdx
    jb .Lms_small
    mov %rdx, %rcx
    rep stosb
    mov %r8, %rax
    ret
.Lms_small:
    movabs $0x0101010101010101, %rcx
    imul %rcx, %rax
    cmp $16, %rdx
    jb .Lms_lt16
    movq %rax, %xmm0
    punpcklqdq %xmm0, %xmm0
    movdqu %xmm0, (%rdi)
    movdqu %xmm0, -16(%rdi,%rdx)
    cmp $32, %rdx
    jbe .Lms_done
    movdqu %xmm0, 16(%rdi)
    movdqu %xmm0, -32(%rdi,%rdx)
    cmp $64, %rdx
    jbe .Lms_done
    lea -32(%rdi,%rdx), %rcx
    add $32, %rdi
.Lms_loop32:
    movdqu %xmm0, (%rdi)
    movdqu %xmm0, 16(%rdi)
    add $32, %rdi
    cmp %rcx, %rdi
    jb .Lms_loop32
.Lms_done:
    mov %r8, %rax
    ret
.Lms_lt16:
    cmp $8, %rdx
    jb .Lms_lt8
    mov %rax, (%rdi)
    mov %rax, -8(%rdi,%rdx)
    mov %r8, %rax
    ret
.Lms_lt8:
    cmp $4, %rdx
    jb .Lms_lt4
    mov %eax, (%rdi)
    mov %eax, -4(%rdi,%rdx)
    mov %r8, %rax
    ret
.Lms_lt4:
    cmp $2, %rdx
    jb .Lms_lt2
    mov %ax, (%rdi)
    mov %ax, -2(%rdi,%rdx)
    mov %r8, %rax
    ret
.Lms_lt2:
    test %rdx, %rdx
    je .Lms_done
    mov %al, (%rdi)
    mov %r8, %rax
    ret
.size dd_os_memset, .-dd_os_memset

.p2align 4
.globl dd_os_memcpy
.type dd_os_memcpy,@function
dd_os_memcpy:
    mov %rdi, %rax
    cmp $256, %rdx
    jb .Lmc_small
    mov %rdx, %rcx
    rep movsb
    ret
.Lmc_small:
    cmp $16, %rdx
    jb .Lmc_lt16
    cmp $32, %rdx
    ja .Lmc_gt32
    movdqu (%rsi), %xmm0
    movdqu -16(%rsi,%rdx), %xmm1
    movdqu %xmm0, (%rdi)
    movdqu %xmm1, -16(%rdi,%rdx)
    ret
.Lmc_gt32:
    movdqu -16(%rsi,%rdx), %xmm2
    movdqu -32(%rsi,%rdx), %xmm3
    lea -32(%rdi,%rdx), %r8
    movdqu (%rsi), %xmm0
    movdqu 16(%rsi), %xmm1
    movdqu %xmm0, (%rdi)
    movdqu %xmm1, 16(%rdi)
    cmp $64, %rdx
    jbe .Lmc_tail32
    add $32, %rsi
    add $32, %rdi
.Lmc_loop32:
    movdqu (%rsi), %xmm0
    movdqu 16(%rsi), %xmm1
    movdqu %xmm0, (%rdi)
    movdqu %xmm1, 16(%rdi)
    add $32, %rsi
    add $32, %rdi
    cmp %r8, %rdi
    jb .Lmc_loop32
.Lmc_tail32:
    movdqu %xmm3, (%r8)
    movdqu %xmm2, 16(%r8)
    ret
.Lmc_lt16:
    cmp $8, %rdx
    jb .Lmc_lt8
    mov (%rsi), %rcx
    mov -8(%rsi,%rdx), %r8
    mov %rcx, (%rdi)
    mov %r8, -8(%rdi,%rdx)
    ret
.Lmc_lt8:
    cmp $4, %rdx
    jb .Lmc_lt4
    mov (%rsi), %ecx
    mov -4(%rsi,%rdx), %r8d
    mov %ecx, (%rdi)
    mov %r8d, -4(%rdi,%rdx)
    ret
.Lmc_lt4:
    cmp $2, %rdx
    jb .Lmc_lt2
    movzwl (%rsi), %ecx
    movzwl -2(%rsi,%rdx), %r8d
    mov %cx, (%rdi)
    mov %r8w, -2(%rdi,%rdx)
    ret
.Lmc_lt2:
    test %rdx, %rdx
    je .Lmc_ret
    movzbl (%rsi), %ecx
    mov %cl, (%rdi)
.Lmc_ret:
    ret
.size dd_os_memcpy, .-dd_os_memcpy

.p2align 4
.globl dd_os_memmove
.type dd_os_memmove,@function
dd_os_memmove:
    mov %rdi, %rax
    cmp %rsi, %rdi
    je .Lmm_ret
    mov %rdi, %rcx
    sub %rsi, %rcx
    cmp %rdx, %rcx
    jae dd_os_memcpy
    cmp $16, %rdx
    jb .Lmc_lt16
    cmp $32, %rdx
    ja .Lmm_bwd_gt32
    movdqu (%rsi), %xmm0
    movdqu -16(%rsi,%rdx), %xmm1
    movdqu %xmm0, (%rdi)
    movdqu %xmm1, -16(%rdi,%rdx)
    ret
.Lmm_bwd_gt32:
    movdqu (%rsi), %xmm2
    lea (%rsi,%rdx), %r8
    lea (%rdi,%rdx), %r9
.Lmm_bwd32:
    sub $32, %r8
    sub $32, %r9
    sub $32, %rdx
    movdqu 16(%r8), %xmm0
    movdqu (%r8), %xmm1
    movdqu %xmm0, 16(%r9)
    movdqu %xmm1, (%r9)
    cmp $32, %rdx
    ja .Lmm_bwd32
    cmp $16, %rdx
    jbe .Lmm_bwd_head
    movdqu -16(%r8), %xmm0
    movdqu %xmm0, -16(%r9)
.Lmm_bwd_head:
    movdqu %xmm2, (%rax)
.Lmm_ret:
    ret
.size dd_os_memmove, .-dd_os_memmove

.section .data
.balign 8
.Lmain_tls:
    .quad .Lmain_tls
    .quad 0
.section .note.GNU-stack,"",@progbits
