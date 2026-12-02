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
    ret

.globl dd_os_release
dd_os_release:
    mov $11, %eax                  # munmap
    syscall
    test %rax, %rax
    sete %al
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

.section .data
.balign 8
.Lmain_tls:
    .quad .Lmain_tls
.section .note.GNU-stack,"",@progbits
