.text
.globl dh_read_flag
dh_read_flag:
    movl $256, %eax
    ret
.globl dh_pass_flag
dh_pass_flag:
    movl $256, %edi
    jmp dw_decode
.section .note.GNU-stack,"",@progbits
