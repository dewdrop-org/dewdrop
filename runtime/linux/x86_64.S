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
    lea 16(%r12,%rdi,8), %rax
    mov %rax, environ(%rip)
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

.globl dd_os_linux_syscall5
dd_os_linux_syscall5:
    mov %rdi, %rax
    mov %rsi, %rdi
    mov %rdx, %rsi
    mov %rcx, %rdx
    mov %r8, %r10
    mov %r9, %r8
    xor %r9d, %r9d
    syscall
    ret

.globl dd_os_linux_syscall6
dd_os_linux_syscall6:
    mov %rdi, %rax
    mov %rsi, %r11
    mov 0(%r11), %rdi
    mov 8(%r11), %rsi
    mov 16(%r11), %rdx
    mov 24(%r11), %r10
    mov 32(%r11), %r8
    mov 40(%r11), %r9
    syscall
    ret

.globl dd_os_linux_fork
dd_os_linux_fork:
    mov $17, %edi                  # SIGCHLD
    xor %esi, %esi
    xor %edx, %edx
    xor %r10d, %r10d
    xor %r8d, %r8d
    mov $56, %eax                  # SYS_clone
    syscall
    ret

.globl dd_os_linux_environ
dd_os_linux_environ:
#ifndef DEW_HOST_LIBC
    mov environ(%rip), %rax
#else
    xor %eax, %eax
#endif
    ret

.globl dd_os_linux_thread_start
dd_os_linux_thread_start:
    and $-16, %rdi
    sub $32, %rdi
    mov %rsi, 0(%rdi)              # fn_ptr
    mov %rdx, 8(%rdi)              # arg
    mov %r8, 16(%rdi)              # tls_ptr
    mov %rdi, %rsi                 # child_stack
    mov $0x003D0F00, %edi          # CLONE_VM|FS|FILES|SIGHAND|THREAD|SYSVSEM|SETTLS|PARENT_SETTID|CHILD_CLEARTID
    mov %rcx, %rdx                 # parent_tidptr
    mov %rcx, %r10                 # child_tidptr
    mov $56, %eax                  # SYS_clone
    syscall
    test %rax, %rax
    jne 1f
    xor %ebp, %ebp
    mov 0(%rsp), %rax
    mov 8(%rsp), %rdi
    mov 16(%rsp), %rbx
    add $32, %rsp
    call *%rax
    mov %rax, 24(%rbx)
    xor %edi, %edi
    mov $60, %eax                  # SYS_exit (thread-only)
    syscall
    ud2
1:  ret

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
