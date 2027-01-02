/* Linux x86-64 compiler-host fast paths. LLD wraps calls from outside the
 * Dew runtime object. The Dew implementations handle the slow paths.
 * See runtime/checked/layout.md and runtime/driver/layout.md for offsets. */
.text

.macro fast_entry name
    .globl __wrap_\name
    .type __wrap_\name,@function
__wrap_\name:
.endm

.macro slow_tail name
.Lslow_\name:
    jmp __real_\name
    .size __wrap_\name, .-__wrap_\name
.endm

/* r10 receives the active checked context. Leave all argument registers intact. */
.macro context slow
    mov %fs:8, %r10
    test %r10, %r10
    jz \slow
.endm

/* r10 receives a live whole-array slot, after validating its generation. */
.macro slot slow
    cmpl $-1, %edi
    jne \slow
    context \slow
    mov %rdi, %rax
    shr $32, %rax
    movzbl %al, %r11d
    shl $5, %r11d
    xor $-1, %eax
    jz \slow
    lea 512(%r10,%r11), %r10
    cmp %eax, 8(%r10)
    jne \slow
.endm

.p2align 4
fast_entry dd_view_get
    slot .Lslow_dd_view_get
    testl $0x20000000, 4(%r10)
    jnz .Lslow_dd_view_get
    mov %esi, %esi
    cmp (%r10), %esi
    jae .Lslow_dd_view_get
    mov 16(%r10), %rax
    mov (%rax,%rsi,4), %eax
    ret
slow_tail dd_view_get

.p2align 4
fast_entry ds_compiler_word_pair
    slot .Lslow_ds_compiler_word_pair
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_word_pair
    mov %esi, %esi
    lea 1(%rsi), %rax
    mov (%r10), %ecx
    cmp %rcx, %rax
    jae .Lslow_ds_compiler_word_pair
    mov 16(%r10), %rax
    mov (%rax,%rsi,4), %rax
    ret
slow_tail ds_compiler_word_pair

.p2align 4
fast_entry dd_view_set
    slot .Lslow_dd_view_set
    testl $0x20000000, 4(%r10)
    jnz .Lslow_dd_view_set
    mov %esi, %esi
    cmp (%r10), %esi
    jae .Lslow_dd_view_set
    mov 16(%r10), %rax
    mov %edx, (%rax,%rsi,4)
    mov %edx, %eax
    ret
slow_tail dd_view_set

.p2align 4
fast_entry dd_view_push
    slot .Lslow_dd_view_push
    testl $0x20000000, 4(%r10)
    jnz .Lslow_dd_view_push
    mov (%r10), %eax
    cmp 12(%r10), %eax
    jae .Lslow_dd_view_push
    mov 16(%r10), %rcx
    mov %esi, (%rcx,%rax,4)
    lea 1(%rax), %ecx
    mov %ecx, (%r10)
    ret
slow_tail dd_view_push

.p2align 4
fast_entry dd_view_len
    slot .Lslow_dd_view_len
    mov (%r10), %eax
    ret
slow_tail dd_view_len

.p2align 4
fast_entry dd_view_probe
    slot .Lslow_dd_view_probe
    mov %r10, %rax
    ret
slow_tail dd_view_probe

.p2align 4
fast_entry dd_get
    context .Lslow_dd_get
    cmp (%r10), %edi
    jae .Lslow_dd_get
    mov %edi, %eax
    shl $5, %eax
    lea 512(%r10,%rax), %r10
    testl $0x20000000, 4(%r10)
    jnz .Lslow_dd_get
    cmp (%r10), %esi
    jae .Lslow_dd_get
    mov %esi, %esi
    mov 16(%r10), %rax
    mov (%rax,%rsi,4), %eax
    ret
slow_tail dd_get

.p2align 4
fast_entry dd_set
    context .Lslow_dd_set
    cmp (%r10), %edi
    jae .Lslow_dd_set
    mov %edi, %eax
    shl $5, %eax
    lea 512(%r10,%rax), %r10
    testl $0x20000000, 4(%r10)
    jnz .Lslow_dd_set
    cmp (%r10), %esi
    jae .Lslow_dd_set
    mov %esi, %esi
    mov 16(%r10), %rax
    mov %edx, (%rax,%rsi,4)
    mov %edx, %eax
    ret
slow_tail dd_set

.p2align 4
fast_entry dd_push
    context .Lslow_dd_push
    cmp (%r10), %edi
    jae .Lslow_dd_push
    mov %edi, %eax
    shl $5, %eax
    lea 512(%r10,%rax), %r10
    mov 4(%r10), %ecx
    testl $0x80000000, %ecx
    jz .Lslow_dd_push
    testl $0x20000000, %ecx
    jnz .Lslow_dd_push
    mov (%r10), %eax
    cmp 12(%r10), %eax
    jae .Lslow_dd_push
    mov 16(%r10), %rcx
    mov %esi, (%rcx,%rax,4)
    lea 1(%rax), %ecx
    mov %ecx, (%r10)
    ret
slow_tail dd_push

.p2align 4
fast_entry dd_array_length
    context .Lslow_dd_array_length
    cmp (%r10), %edi
    jae .Lslow_dd_array_length
    mov %edi, %eax
    shl $5, %eax
    mov 512(%r10,%rax), %eax
    ret
slow_tail dd_array_length

.p2align 4
fast_entry dd_slot_probe
    context .Lslow_dd_slot_probe
    cmp (%r10), %edi
    jae .Lslow_dd_slot_probe
    mov %edi, %eax
    shl $5, %eax
    lea 512(%r10,%rax), %rax
    ret
slow_tail dd_slot_probe

.p2align 4
fast_entry dd_borrow_array
    context .Lslow_dd_borrow_array
    cmp (%r10), %edi
    jae .Lslow_dd_borrow_array
    mov %edi, %eax
    shl $5, %eax
    lea 512(%r10,%rax), %r10
    mov 4(%r10), %ecx
    testl $0x80000000, %ecx
    jz .Lslow_dd_borrow_array
    mov %ecx, %edx
    and $0x00ffffff, %edx
    mov $1, %r11d
    test %edx, %edx
    cmove %r11d, %edx
    and $0xa0000000, %ecx
    or $0x40000000, %ecx
    or %edx, %ecx
    mov %ecx, 4(%r10)
    shl $8, %edx
    or %edi, %edx
    mov %edx, %ecx
    not %ecx
    mov %ecx, 8(%r10)
    mov %edx, %eax
    shl $32, %rax
    mov $0xffffffff, %ecx
    or %rcx, %rax
    ret
slow_tail dd_borrow_array

.p2align 4
fast_entry dd_ref_probe
    context .Lslow_dd_ref_probe
    test %edi, %edi
    js .Lslow_dd_ref_probe
    mov %esi, %r9d
    and $0x3fffffff, %r9d
    cmp $4, %r9d
    jb .Lslow_dd_ref_probe
    mov %rdi, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $255, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r10
    not %eax
    test %eax, %eax
    jz .Lslow_dd_ref_probe
    cmp %eax, 8(%r10)
    jne .Lslow_dd_ref_probe
    mov $0xa0000000, %ecx
    mov $0x20000000, %edx
    testl $0x40000000, %esi
    cmovnz %edx, %ecx
    testl %ecx, 4(%r10)
    jnz .Lslow_dd_ref_probe
    mov (%r10), %ecx
    mov %edi, %edx
    cmp %ecx, %edx
    ja .Lslow_dd_ref_probe
    sub %edx, %ecx
    lea -3(%r9), %r11d
    cmp %ecx, %r11d
    ja .Lslow_dd_ref_probe
    mov 16(%r10), %rax
    lea (%rax,%rdx,4), %rax
    ret
slow_tail dd_ref_probe

.p2align 4
fast_entry dd_ref_get
    context .Lslow_dd_ref_get
    mov %rdi, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $255, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r10
    not %eax
    test %eax, %eax
    jz .Lslow_dd_ref_get
    cmp %eax, 8(%r10)
    jne .Lslow_dd_ref_get
    testl $0x20000000, 4(%r10)
    jnz .Lslow_dd_ref_get
    cmp (%r10), %edi
    jae .Lslow_dd_ref_get
    mov %edi, %ecx
    mov 16(%r10), %rax
    mov (%rax,%rcx,4), %eax
    ret
slow_tail dd_ref_get

.p2align 4
fast_entry dd_ref_set
    context .Lslow_dd_ref_set
    mov %rdi, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $255, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r10
    not %eax
    test %eax, %eax
    jz .Lslow_dd_ref_set
    cmp %eax, 8(%r10)
    jne .Lslow_dd_ref_set
    testl $0x20000000, 4(%r10)
    jnz .Lslow_dd_ref_set
    cmp (%r10), %edi
    jae .Lslow_dd_ref_set
    mov %edi, %ecx
    mov 16(%r10), %rax
    mov %esi, (%rax,%rcx,4)
    mov %esi, %eax
    ret
slow_tail dd_ref_set

.p2align 4
fast_entry ds_compiler_reset_words
    slot .Lslow_ds_compiler_reset_words
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_reset_words
    cmp (%r10), %esi
    ja .Lslow_ds_compiler_reset_words
    mov %esi, (%r10)
    xor %eax, %eax
    ret
slow_tail ds_compiler_reset_words

.p2align 4
fast_entry ds_compiler_unalias
    slot .Lslow_ds_compiler_unalias
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_unalias
    mov (%r10), %ecx
    mov 16(%r10), %r8
    mov %esi, %eax
    cmp %ecx, %eax
    jae .Lslow_ds_compiler_unalias
    cmp $1, %eax
    jbe .Luna_done
    mov %eax, %r9d
    imul $TAPE_DIV7_MAGIC, %r9, %r9
    shr $32, %r9
    imul $7, %r9d, %r9d
    cmp %eax, %r9d
    jne .Lslow_ds_compiler_unalias
    mov (%r8,%rax,4), %edx
    cmp $3, %edx
    je .Luna_enter_loop
    cmp $51, %edx
    je .Luna_enter_loop
    cmp $4, %edx
    je .Luna_enter_loop
    ret
.Luna_enter_loop:
    mov %ecx, %r11d
.Luna_loop:
    cmp $3, %edx
    je .Luna_alias
    cmp $51, %edx
    je .Luna_alias
    cmp $4, %edx
    jne .Luna_done
    lea 6(%rax), %r9
    cmp %rcx, %r9
    jae .Lslow_ds_compiler_unalias
    mov 20(%r8,%rax,4), %edx
    test %edx, %edx
    jns .Luna_done
    cmp $0xc0000000, %edx
    jae .Luna_done
    mov 24(%r8,%rax,4), %r9d
    sub $32, %r9d
    cmp $16, %r9d
    jbe .Luna_done
    sub $1, %r11d
    jb .Lslow_ds_compiler_unalias
    and $0x7fffffff, %edx
    mov %edx, %eax
    jmp .Luna_next
.Luna_alias:
    sub $1, %r11d
    jb .Lslow_ds_compiler_unalias
    lea 1(%rax), %r9
    cmp %rcx, %r9
    jae .Lslow_ds_compiler_unalias
    mov 4(%r8,%rax,4), %eax
.Luna_next:
    cmp %ecx, %eax
    jae .Lslow_ds_compiler_unalias
    cmp $1, %eax
    jbe .Luna_done
    mov %eax, %r9d
    imul $TAPE_DIV7_MAGIC, %r9, %r9
    shr $32, %r9
    imul $7, %r9d, %r9d
    cmp %eax, %r9d
    jne .Lslow_ds_compiler_unalias
    mov (%r8,%rax,4), %edx
    jmp .Luna_loop
.Luna_done:
    ret
slow_tail ds_compiler_unalias

.p2align 4
fast_entry ds_compiler_clean_tape
    slot .Lslow_ds_compiler_clean_tape
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_clean_tape
    mov (%r10), %ecx              /* end (words) */
    cmp $7, %ecx
    jb .Lslow_ds_compiler_clean_tape
    mov %ecx, %eax
    imul $TAPE_DIV7_MAGIC, %rax, %rax
    shr $32, %rax
    imul $7, %eax, %eax
    cmp %ecx, %eax
    jne .Lslow_ds_compiler_clean_tape
    mov 16(%r10), %r8             /* base */
    lea (%r8,%rcx,4), %r9         /* stop = base + end*4 */
    xor %edx, %edx                /* has_edge_move = 0 */
    lea 28(%r8), %rax             /* ptr = base + 28 */
    cmp %r9, %rax
    jae .Lclean_done
.p2align 4
.Lclean_loop:
    mov (%rax), %esi
    cmp $38, %esi
    ja .Lclean_next
    cmp $27, %esi
    je .Lclean_tomb
    cmp $3, %esi
    je .Lclean_alias
    cmp $23, %esi
    jb .Lclean_next
    cmp $36, %esi
    je .Lclean_has_mv
    cmp $23, %esi
    je .Lclean_edge
    cmp $38, %esi
    je .Lclean_mphi
.Lclean_next:
    add $28, %rax
    cmp %r9, %rax
    jb .Lclean_loop
    test %edx, %edx
    jz .Lclean_done
    lea 28(%r8), %rax
.p2align 4
.Lclean_mv_loop:
    mov (%rax), %esi
    cmp $27, %esi
    je .Lclean_mv_zero
    cmp $36, %esi
    jne .Lclean_mv_next
    mov 16(%rax), %esi            /* edge */
    mov 24(%rax), %r10d           /* phi */
    cmp $7, %esi
    jb .Lclean_mv_zero
    cmp $7, %r10d
    jb .Lclean_mv_zero
    cmp %ecx, %esi
    jae .Lclean_mv_zero
    cmp %ecx, %r10d
    jae .Lclean_mv_zero
    mov %esi, %r11d
    imul $TAPE_DIV7_MAGIC, %r11, %r11
    shr $32, %r11
    imul $7, %r11d, %r11d
    cmp %esi, %r11d
    jne .Lclean_mv_zero
    mov %r10d, %r11d
    imul $TAPE_DIV7_MAGIC, %r11, %r11
    shr $32, %r11
    imul $7, %r11d, %r11d
    cmp %r10d, %r11d
    jne .Lclean_mv_zero
    cmpl $23, (%r8,%rsi,4)
    jne .Lclean_mv_zero
    cmpl $38, (%r8,%r10,4)
    je .Lclean_mv_next
.Lclean_mv_zero:
    movq $0, 4(%rax)
    movq $0, 12(%rax)
    movq $0, 20(%rax)
.Lclean_mv_next:
    add $28, %rax
    cmp %r9, %rax
    jb .Lclean_mv_loop
.Lclean_done:
    xor %eax, %eax
    ret
.Lclean_tomb:
    mov $1, %edx
    jmp .Lclean_next
.Lclean_alias:
    movq $0, 8(%rax)
    movq $0, 16(%rax)
    jmp .Lclean_next
.Lclean_has_mv:
    mov $1, %edx
    jmp .Lclean_next
.Lclean_edge:
    mov 12(%rax), %esi            /* move */
    test %esi, %esi
    jz .Lclean_next
    push %rdi
    push %rbx
    push %rbp
    push %r12
    xor %ebx, %ebx                /* head = 0 */
    xor %ebp, %ebp                /* tail = 0 */
    mov %ecx, %r12d               /* remaining step budget = end */
.Lclean_edge_walk:
    test %r12d, %r12d
    jz .Lclean_edge_abort
    dec %r12d
    cmp $7, %esi
    jb .Lclean_edge_abort
    cmp %ecx, %esi
    jae .Lclean_edge_abort
    mov %ecx, %r10d
    sub %esi, %r10d
    cmp $6, %r10d
    jbe .Lclean_edge_abort
    mov %esi, %r11d
    imul $TAPE_DIV7_MAGIC, %r11, %r11
    shr $32, %r11
    imul $7, %r11d, %r11d
    cmp %esi, %r11d
    jne .Lclean_edge_abort
    lea (%r8,%rsi,4), %r10        /* mptr */
    mov (%r10), %r11d
    cmp $36, %r11d
    je .Lclean_edge_is_mv
    cmp $27, %r11d
    jne .Lclean_edge_abort
    mov 8(%r10), %r11d
    jmp .Lclean_edge_skip
.Lclean_edge_is_mv:
    mov 24(%r10), %edi            /* phi */
    cmp %ecx, %edi
    jae .Lclean_edge_abort
    mov %edi, %r11d
    imul $TAPE_DIV7_MAGIC, %r11, %r11
    shr $32, %r11
    imul $7, %r11d, %r11d
    cmp %edi, %r11d
    jne .Lclean_edge_abort
    mov 8(%r10), %r11d            /* next */
    cmp $7, %edi
    jb .Lclean_edge_skip
    cmpl $38, (%r8,%rdi,4)
    jne .Lclean_edge_skip
    mov 16(%r10), %edi            /* edge */
    lea (%r8,%rdi,4), %rdi
    cmp %rax, %rdi
    jne .Lclean_edge_skip
    movl $0, 8(%r10)
    mov %ebp, 12(%r10)
    test %ebp, %ebp
    jz .Lclean_edge_head
    mov %esi, 8(%r8,%rbp,4)
    jmp .Lclean_edge_tail
.Lclean_edge_head:
    mov %esi, %ebx
.Lclean_edge_tail:
    mov %esi, %ebp
.Lclean_edge_skip:
    mov %r11d, %esi
    test %esi, %esi
    jnz .Lclean_edge_walk
    mov %ebx, 12(%rax)
    mov %ebp, 20(%rax)
    pop %r12
    pop %rbp
    pop %rbx
    pop %rdi
    jmp .Lclean_next
.Lclean_edge_abort:
    movl $-1, 12(%rax)
    pop %r12
    pop %rbp
    pop %rbx
    pop %rdi
    jmp .Lslow_ds_compiler_clean_tape
.Lclean_mphi:
    mov 4(%rax), %esi             /* move */
    test %esi, %esi
    jz .Lclean_next
    push %rdi
    push %rbx
    push %rbp
    push %r12
    xor %ebx, %ebx                /* head = 0 */
    xor %ebp, %ebp                /* tail = 0 */
    mov %ecx, %r12d               /* remaining step budget = end */
.Lclean_mphi_walk:
    test %r12d, %r12d
    jz .Lclean_mphi_abort
    dec %r12d
    cmp $7, %esi
    jb .Lclean_mphi_abort
    cmp %ecx, %esi
    jae .Lclean_mphi_abort
    mov %ecx, %r10d
    sub %esi, %r10d
    cmp $6, %r10d
    jbe .Lclean_mphi_abort
    mov %esi, %r11d
    imul $TAPE_DIV7_MAGIC, %r11, %r11
    shr $32, %r11
    imul $7, %r11d, %r11d
    cmp %esi, %r11d
    jne .Lclean_mphi_abort
    lea (%r8,%rsi,4), %r10        /* mptr */
    mov (%r10), %r11d
    cmp $36, %r11d
    je .Lclean_mphi_is_mv
    cmp $27, %r11d
    jne .Lclean_mphi_abort
    mov 20(%r10), %r11d
    jmp .Lclean_mphi_skip
.Lclean_mphi_is_mv:
    mov 16(%r10), %edi            /* edge */
    cmp %ecx, %edi
    jae .Lclean_mphi_abort
    mov %edi, %r11d
    imul $TAPE_DIV7_MAGIC, %r11, %r11
    shr $32, %r11
    imul $7, %r11d, %r11d
    cmp %edi, %r11d
    jne .Lclean_mphi_abort
    mov 20(%r10), %r11d           /* next */
    cmp $7, %edi
    jb .Lclean_mphi_skip
    cmpl $23, (%r8,%rdi,4)
    jne .Lclean_mphi_skip
    mov 24(%r10), %edi            /* phi */
    lea (%r8,%rdi,4), %rdi
    cmp %rax, %rdi
    jne .Lclean_mphi_skip
    movl $0, 20(%r10)
    test %ebp, %ebp
    jz .Lclean_mphi_head
    mov %esi, 20(%r8,%rbp,4)
    jmp .Lclean_mphi_tail
.Lclean_mphi_head:
    mov %esi, %ebx
.Lclean_mphi_tail:
    mov %esi, %ebp
.Lclean_mphi_skip:
    mov %r11d, %esi
    test %esi, %esi
    jnz .Lclean_mphi_walk
    mov %ebx, 4(%rax)
    pop %r12
    pop %rbp
    pop %rbx
    pop %rdi
    jmp .Lclean_next
.Lclean_mphi_abort:
    movl $-1, 4(%rax)
    pop %r12
    pop %rbp
    pop %rbx
    pop %rdi
    jmp .Lslow_ds_compiler_clean_tape
slow_tail ds_compiler_clean_tape

.p2align 4
fast_entry ds_compiler_clean_tape_items
    slot .Lslow_ds_compiler_clean_tape_items
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_clean_tape_items
    mov (%r10), %ecx              /* len_words */
    cmp $16, %ecx
    jb .Lslow_ds_compiler_clean_tape_items
    test $7, %ecx
    jnz .Lslow_ds_compiler_clean_tape_items
    shr $3, %ecx                  /* count items */
    mov 16(%r10), %r8             /* base */
    mov %ecx, %r9d
    shl $5, %r9
    add %r8, %r9                  /* stop = base + count*32 */
    xor %edx, %edx                /* has_edge_move_or_tomb = 0 */
    lea 64(%r8), %rax             /* ptr = base + 64 (idx = 2) */
    cmp %r9, %rax
    jae .Lci_done
.p2align 4
.Lci_loop:
    mov (%rax), %esi
    cmp $38, %esi
    ja .Lci_next
    cmp $27, %esi
    je .Lci_flag
    cmp $3, %esi
    je .Lci_alias
    cmp $23, %esi
    jb .Lci_next
    cmp $36, %esi
    je .Lci_flag
    cmp $23, %esi
    je .Lci_edge
    cmp $38, %esi
    je .Lci_mphi
.Lci_next:
    add $32, %rax
    cmp %r9, %rax
    jb .Lci_loop
    test %edx, %edx
    jz .Lci_done
    lea 64(%r8), %rax
.p2align 4
.Lci_mv_loop:
    mov (%rax), %esi
    cmp $27, %esi
    je .Lci_mv_zero
    cmp $36, %esi
    jne .Lci_mv_next
    mov 16(%rax), %esi            /* edge */
    mov 24(%rax), %r10d           /* phi */
    cmp $2, %esi
    jb .Lci_mv_zero
    cmp $2, %r10d
    jb .Lci_mv_zero
    cmp %ecx, %esi
    jae .Lci_mv_zero
    cmp %ecx, %r10d
    jae .Lci_mv_zero
    shl $5, %rsi
    shl $5, %r10
    cmpl $23, (%r8,%rsi)
    jne .Lci_mv_zero
    cmpl $38, (%r8,%r10)
    je .Lci_mv_next
.Lci_mv_zero:
    movl $0, 4(%rax)
    movq $0, 8(%rax)
    movq $0, 16(%rax)
    movq $0, 24(%rax)
.Lci_mv_next:
    add $32, %rax
    cmp %r9, %rax
    jb .Lci_mv_loop
.Lci_done:
    xor %eax, %eax
    ret
.Lci_flag:
    mov $1, %edx
    jmp .Lci_next
.Lci_alias:
    movq $0, 8(%rax)
    movq $0, 16(%rax)
    movl $0, 24(%rax)
    jmp .Lci_next
.Lci_edge:
    mov 12(%rax), %esi            /* move */
    test %esi, %esi
    jz .Lci_next
    push %rdi
    push %rbx
    push %rbp
    push %r12
    xor %ebx, %ebx                /* head = 0 */
    xor %ebp, %ebp                /* tail = 0 */
    mov %ecx, %r12d               /* step budget = count */
.Lci_edge_walk:
    test %r12d, %r12d
    jz .Lci_edge_abort
    dec %r12d
    cmp $2, %esi
    jb .Lci_edge_abort
    cmp %ecx, %esi
    jae .Lci_edge_abort
    mov %esi, %r10d
    shl $5, %r10
    add %r8, %r10                 /* mptr = base + mv*32 */
    mov (%r10), %r11d
    cmp $36, %r11d
    je .Lci_edge_is_mv
    cmp $27, %r11d
    jne .Lci_edge_abort
    mov 8(%r10), %r11d
    jmp .Lci_edge_skip
.Lci_edge_is_mv:
    mov 24(%r10), %edi            /* phi */
    cmp %ecx, %edi
    jae .Lci_edge_abort
    mov 8(%r10), %r11d            /* next */
    cmp $2, %edi
    jb .Lci_edge_skip
    shl $5, %rdi
    cmpl $38, (%r8,%rdi)
    jne .Lci_edge_skip
    mov 16(%r10), %edi            /* edge */
    shl $5, %rdi
    add %r8, %rdi
    cmp %rax, %rdi
    jne .Lci_edge_skip
    movl $0, 8(%r10)
    mov %ebp, 12(%r10)
    test %ebp, %ebp
    jz .Lci_edge_head
    mov %ebp, %edi
    shl $5, %rdi
    mov %esi, 8(%r8,%rdi)
    jmp .Lci_edge_tail
.Lci_edge_head:
    mov %esi, %ebx
.Lci_edge_tail:
    mov %esi, %ebp
.Lci_edge_skip:
    mov %r11d, %esi
    test %esi, %esi
    jnz .Lci_edge_walk
    mov %ebx, 12(%rax)
    mov %ebp, 20(%rax)
    pop %r12
    pop %rbp
    pop %rbx
    pop %rdi
    jmp .Lci_next
.Lci_edge_abort:
    movl $-1, 12(%rax)
    pop %r12
    pop %rbp
    pop %rbx
    pop %rdi
    jmp .Lslow_ds_compiler_clean_tape_items
.Lci_mphi:
    mov 4(%rax), %esi             /* move */
    test %esi, %esi
    jz .Lci_next
    push %rdi
    push %rbx
    push %rbp
    push %r12
    xor %ebx, %ebx                /* head = 0 */
    xor %ebp, %ebp                /* tail = 0 */
    mov %ecx, %r12d               /* step budget = count */
.Lci_mphi_walk:
    test %r12d, %r12d
    jz .Lci_mphi_abort
    dec %r12d
    cmp $2, %esi
    jb .Lci_mphi_abort
    cmp %ecx, %esi
    jae .Lci_mphi_abort
    mov %esi, %r10d
    shl $5, %r10
    add %r8, %r10                 /* mptr */
    mov (%r10), %r11d
    cmp $36, %r11d
    je .Lci_mphi_is_mv
    cmp $27, %r11d
    jne .Lci_mphi_abort
    mov 20(%r10), %r11d
    jmp .Lci_mphi_skip
.Lci_mphi_is_mv:
    mov 16(%r10), %edi            /* edge */
    cmp %ecx, %edi
    jae .Lci_mphi_abort
    mov 20(%r10), %r11d           /* next */
    cmp $2, %edi
    jb .Lci_mphi_skip
    shl $5, %rdi
    cmpl $23, (%r8,%rdi)
    jne .Lci_mphi_skip
    mov 24(%r10), %edi            /* phi */
    shl $5, %rdi
    add %r8, %rdi
    cmp %rax, %rdi
    jne .Lci_mphi_skip
    movl $0, 20(%r10)
    test %ebp, %ebp
    jz .Lci_mphi_head
    mov %ebp, %edi
    shl $5, %rdi
    mov %esi, 20(%r8,%rdi)
    jmp .Lci_mphi_tail
.Lci_mphi_head:
    mov %esi, %ebx
.Lci_mphi_tail:
    mov %esi, %ebp
.Lci_mphi_skip:
    mov %r11d, %esi
    test %esi, %esi
    jnz .Lci_mphi_walk
    mov %ebx, 4(%rax)
    pop %r12
    pop %rbp
    pop %rbx
    pop %rdi
    jmp .Lci_next
.Lci_mphi_abort:
    movl $-1, 4(%rax)
    pop %r12
    pop %rbp
    pop %rbx
    pop %rdi
    jmp .Lslow_ds_compiler_clean_tape_items
slow_tail ds_compiler_clean_tape_items

.p2align 4
fast_entry ds_compiler_load_tape_items
    cmpl $-1, %edi
    jne .Lslow_ds_compiler_load_tape_items
    cmpl $-1, %edx
    jne .Lslow_ds_compiler_load_tape_items
    context .Lslow_ds_compiler_load_tape_items
    /* Resolve input slot (%rdi -> %r8) */
    mov %rdi, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $255, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r8
    not %eax
    test %eax, %eax
    jz .Lslow_ds_compiler_load_tape_items
    cmp %eax, 8(%r8)
    jne .Lslow_ds_compiler_load_tape_items
    /* Resolve output slot (%rdx -> %r9) */
    mov %rdx, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $255, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r9
    not %eax
    test %eax, %eax
    jz .Lslow_ds_compiler_load_tape_items
    cmp %eax, 8(%r9)
    jne .Lslow_ds_compiler_load_tape_items
    cmp %r8, %r9
    je .Lslow_ds_compiler_load_tape_items
    testl $0x20000000, 4(%r8)
    jnz .Lslow_ds_compiler_load_tape_items
    testl $0x20000000, 4(%r9)
    jnz .Lslow_ds_compiler_load_tape_items
    /* Header bounds check */
    mov (%r8), %eax
    mov %esi, %esi
    cmp %eax, %esi
    ja .Lslow_ds_compiler_load_tape_items
    sub %esi, %eax
    cmp $3, %eax
    jb .Lslow_ds_compiler_load_tape_items
    mov 16(%r8), %rcx
    lea (%rcx,%rsi,4), %rcx
    mov 4(%rcx), %r10d            /* count_items */
    mov 8(%rcx), %r8d             /* bytes */
    cmp $2, %r10d
    jb .Lslow_ds_compiler_load_tape_items
    cmp $536870911, %r10d
    ja .Lslow_ds_compiler_load_tape_items
    test %r8d, %r8d
    jz .Lslow_ds_compiler_load_tape_items
    /* words = 3 + ((bytes + 3) >> 2) */
    lea 3(%r8), %r11
    shr $2, %r11
    add $3, %r11
    cmp %rax, %r11
    ja .Lslow_ds_compiler_load_tape_items
    /* bytes <= count_items * 35 */
    imul $35, %r10, %rax
    cmp %rax, %r8
    ja .Lslow_ds_compiler_load_tape_items
    /* output position aligned to 8 words and no U32 overflow */
    mov (%r9), %eax               /* position */
    test $7, %eax
    jnz .Lslow_ds_compiler_load_tape_items
    mov %r10d, %r11d
    shl $3, %r11d                 /* add_words */
    add %eax, %r11d               /* new_pos */
    jc .Lslow_ds_compiler_load_tape_items
    /* return value = result_id | ((start + words) << 32) */
    lea 3(%r8), %r11
    shr $2, %r11
    add $3, %r11
    add %esi, %r11d
    shl $32, %r11
    mov (%rcx), %eax
    or %rax, %r11

    push %rbx
    push %rbp
    push %r12
    push %r13
    push %r14
    push %r15
    sub $56, %rsp
    mov %rdi, 0(%rsp)
    mov %rsi, 8(%rsp)
    mov %rdx, 16(%rsp)
    mov %r9, 24(%rsp)
    mov %r11, 32(%rsp)
    mov (%r9), %eax               /* position */
    mov %r10d, %edx
    shl $3, %edx
    add %eax, %edx                /* new_pos */
    mov %edx, 40(%rsp)
    mov %eax, 44(%rsp)

    lea 12(%rcx), %r13            /* data */
    lea (%r13,%r8), %r14          /* end */
    mov %r10d, %r12d              /* count_items */

    cmp 12(%r9), %edx
    jbe .Lli_cap_ok
    mov %r9, %rdi
    mov %edx, %esi
    call ds_compiler_grow_slot
    mov 24(%rsp), %r9
    mov 44(%rsp), %eax
.Lli_cap_ok:
    mov 16(%r9), %rbx
    lea (%rbx,%rax,4), %rbx       /* dest */
    shl $5, %r12
    add %rbx, %r12                /* stop = dest + count_items*32 */
    xor %ebp, %ebp                /* idx = 0 */
    xor %r15d, %r15d              /* zero constant */
    pxor %xmm0, %xmm0             /* 128-bit zero for batch-zeroing */
    lea .Lli_jt(%rip), %r8

.p2align 4
.Lli_loop:
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %eax
    inc %r13
    movslq (%r8,%rax,4), %rcx
    add %r8, %rcx
    jmp *%rcx

.p2align 4
.Lli_next:
    add $32, %rbx
    inc %ebp
    cmp %r12, %rbx
    jb .Lli_loop

.Lli_done:
    cmp %r14, %r13
    jne .Lli_abort
    mov 24(%rsp), %r9
    mov 40(%rsp), %edx
    mov %edx, (%r9)
    mov 32(%rsp), %rax
    add $56, %rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbp
    pop %rbx
    ret

.Lli_abort:
    mov 0(%rsp), %rdi
    mov 8(%rsp), %rsi
    mov 16(%rsp), %rdx
    add $56, %rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbp
    pop %rbx
    jmp .Lslow_ds_compiler_load_tape_items

/* --- Tag handlers for ds_compiler_load_tape_items --- */

/* 16..63: OP_ARG_LINK 1-byte */
.p2align 4
.Lli_arg1:
    sub $16, %eax
    mov %eax, %ecx
    shr $4, %ecx
    and $15, %eax
    inc %eax
    mov %ebp, %edx
    sub %eax, %edx
    movl $5, (%rbx)
    mov %edx, 4(%rbx)
    xor %edx, %edx
    lea (%rbp,%rcx), %eax
    test %ecx, %ecx
    cmovnz %eax, %edx
    mov %rdx, 8(%rbx)
    movdqu %xmm0, 16(%rbx)
    jmp .Lli_next

/* 70..85: OP_CONST 0, ty = b0-70 */
.p2align 4
.Lli_c0:
    sub $70, %eax
    shl $32, %rax
    movdqu %xmm0, (%rbx)
    mov %r15, 16(%rbx)
    mov %rax, 24(%rbx)
    jmp .Lli_next

/* 86..101: OP_CONST 1, ty = b0-86 */
.p2align 4
.Lli_c1:
    sub $86, %eax
    shl $32, %rax
    mov %r15d, (%rbx)
    movl $1, 4(%rbx)
    movdqu %xmm0, 8(%rbx)
    mov %rax, 24(%rbx)
    jmp .Lli_next

/* 102..117: OP_CONST u8, ty = b0-102 */
.p2align 4
.Lli_c8:
    cmp %r14, %r13
    jae .Lli_abort
    sub $102, %eax
    shl $32, %rax
    movzbl (%r13), %edx
    inc %r13
    mov %r15d, (%rbx)
    mov %edx, 4(%rbx)
    movdqu %xmm0, 8(%rbx)
    mov %rax, 24(%rbx)
    jmp .Lli_next

/* 118..133: OP_CONST u16, ty = b0-118 */
.p2align 4
.Lli_c16:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    sub $118, %eax
    shl $32, %rax
    movzwl (%r13), %edx
    mov %rcx, %r13
    mov %r15d, (%rbx)
    mov %edx, 4(%rbx)
    movdqu %xmm0, 8(%rbx)
    mov %rax, 24(%rbx)
    jmp .Lli_next

/* 134..149: OP_ALIAS(3) d8, ty = b0-134 */
.p2align 4
.Lli_alias:
    cmp %r14, %r13
    jae .Lli_abort
    sub $134, %eax
    shl $32, %rax
    movzbl (%r13), %ecx
    inc %r13
    mov %ebp, %edx
    sub %ecx, %edx
    movl $3, (%rbx)
    mov %edx, 4(%rbx)
    movdqu %xmm0, 8(%rbx)
    mov %rax, 24(%rbx)
    jmp .Lli_next

/* 150..165: unary op8, d8, ty = b0-150 */
.p2align 4
.Lli_un:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    sub $150, %eax
    shl $32, %rax
    movzbl (%r13), %edx
    movzbl 1(%r13), %esi
    mov %rcx, %r13
    mov %edx, (%rbx)
    mov %ebp, %edx
    sub %esi, %edx
    mov %edx, 4(%rbx)
    movdqu %xmm0, 8(%rbx)
    mov %rax, 24(%rbx)
    jmp .Lli_next

/* 166..181: binary op8, d1_8, d2_8, ty = b0-166 */
.p2align 4
.Lli_bin:
    lea 3(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    sub $166, %eax
    shl $32, %rax
    movzbl (%r13), %edx
    movzbl 1(%r13), %esi
    movzbl 2(%r13), %edi
    mov %rcx, %r13
    mov %edx, (%rbx)
    mov %ebp, %edx
    sub %esi, %edx
    mov %edx, 4(%rbx)
    mov %ebp, %edx
    sub %edi, %edx
    mov %rdx, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %rax, 24(%rbx)
    jmp .Lli_next

/* 184..199: OP_RUNTIME_CALL(28) svc8, d8, ty = b0-184 */
.p2align 4
.Lli_rt:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    sub $184, %eax
    shl $32, %rax
    movzbl (%r13), %edx
    movzbl 1(%r13), %esi
    mov %rcx, %r13
    movl $28, (%rbx)
    mov %edx, 4(%rbx)
    mov %ebp, %edx
    sub %esi, %edx
    mov %rdx, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %rax, 24(%rbx)
    jmp .Lli_next

/* 206..221: OP_PARAM(1) idx8, ty = b0-206 */
.p2align 4
.Lli_param:
    cmp %r14, %r13
    jae .Lli_abort
    sub $206, %eax
    shl $32, %rax
    movzbl (%r13), %edx
    inc %r13
    movl $1, (%rbx)
    mov %edx, 4(%rbx)
    movdqu %xmm0, 8(%rbx)
    mov %rax, 24(%rbx)
    jmp .Lli_next

/* 222..237: OP_PHI(38) w1=0, d8, ty = b0-222 */
.p2align 4
.Lli_phi:
    cmp %r14, %r13
    jae .Lli_abort
    sub $222, %eax
    shl $32, %rax
    movzbl (%r13), %ecx
    inc %r13
    mov %ebp, %edx
    sub %ecx, %edx
    movl $38, (%rbx)
    mov %r15d, 4(%rbx)
    mov %rdx, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %rax, 24(%rbx)
    jmp .Lli_next

/* 1..12, 14: fixed 1-byte op */
.Lli_fixed:
    lea .Lli_fixed_ops(%rip), %rcx
    movzbl (%rcx,%rax), %edx
    movzbl 16(%rcx,%rax), %esi
    mov %rdx, (%rbx)
    mov %r15d, 8(%rbx)
    mov %esi, 12(%rbx)
    movdqu %xmm0, 16(%rbx)
    jmp .Lli_next

/* 13, 15: RLE run of 27 or 59 */
.Lli_rle:
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %ecx
    inc %r13
    test %ecx, %ecx
    jz .Lli_abort
    mov %rcx, %rdx
    shl $5, %rdx
    mov %r12, %rsi
    sub %rbx, %rsi
    cmp %rsi, %rdx
    ja .Lli_abort
    mov $27, %edx
    mov $59, %esi
    cmp $13, %eax
    cmovne %esi, %edx
.Lli_rle_lp:
    mov %rdx, (%rbx)
    mov %r15, 8(%rbx)
    movdqu %xmm0, 16(%rbx)
    add $32, %rbx
    inc %ebp
    dec %ecx
    jnz .Lli_rle_lp
    cmp %r12, %rbx
    jb .Lli_loop
    jmp .Lli_done

/* 64..66: OP_ARG_LINK 2-byte */
.Lli_arg2:
    cmp %r14, %r13
    jae .Lli_abort
    sub $64, %eax
    movzbl (%r13), %ecx
    inc %r13
    mov %ebp, %edx
    sub %ecx, %edx
    movl $5, (%rbx)
    mov %edx, 4(%rbx)
    xor %edx, %edx
    lea (%rbp,%rax), %ecx
    test %eax, %eax
    cmovnz %ecx, %edx
    mov %rdx, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15, 24(%rbx)
    jmp .Lli_next

/* 67: OP_ARG_LINK u16, u16 */
.Lli_arg67:
    lea 4(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    movzwl 2(%r13), %esi
    mov %rcx, %r13
    movl $5, (%rbx)
    mov %edx, 4(%rbx)
    mov %rsi, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15, 24(%rbx)
    jmp .Lli_next

/* 68: OP_ARG_LINK u16, 0 */
.Lli_arg68:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    mov %rcx, %r13
    movl $5, (%rbx)
    mov %edx, 4(%rbx)
    mov %r15, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15, 24(%rbx)
    jmp .Lli_next

/* 182: OP_PHI(38) w7=u8, w2=idx-u8, w1=u16 */
.Lli_182:
    lea 4(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %esi
    movzwl 2(%r13), %edx
    mov %rcx, %r13
    movl $38, (%rbx)
    mov %edx, 4(%rbx)
    mov %ebp, %edx
    sub %esi, %edx
    mov %rdx, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15d, 24(%rbx)
    mov %eax, 28(%rbx)
    jmp .Lli_next

/* 183: OP_EDGE_MOVE(36) compact */
.Lli_183:
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %esi
    inc %r13
    movl $36, (%rbx)
    mov %r15, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15, 24(%rbx)
    test $1, %esi
    jz .Lli_183_w1_16
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %ecx
    inc %r13
    mov %ebp, %edx
    sub %ecx, %edx
    mov %edx, 4(%rbx)
    jmp .Lli_183_w2
.Lli_183_w1_16:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    mov %rcx, %r13
    mov %edx, 4(%rbx)
.Lli_183_w2:
    test $2, %esi
    jz .Lli_183_w3
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %ecx
    inc %r13
    lea (%rbp,%rcx), %edx
    mov %edx, 8(%rbx)
.Lli_183_w3:
    test $4, %esi
    jz .Lli_183_w4
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %ecx
    inc %r13
    mov %ebp, %edx
    sub %ecx, %edx
    mov %edx, 12(%rbx)
.Lli_183_w4:
    test $8, %esi
    jz .Lli_183_w4_16
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %ecx
    inc %r13
    lea (%rbp,%rcx), %edx
    mov %edx, 16(%rbx)
    jmp .Lli_183_w5
.Lli_183_w4_16:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    mov %rcx, %r13
    mov %edx, 16(%rbx)
.Lli_183_w5:
    test $16, %esi
    jz .Lli_183_w6
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    mov %rcx, %r13
    mov %edx, 20(%rbx)
.Lli_183_w6:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    mov %rcx, %r13
    mov %edx, 24(%rbx)
    jmp .Lli_next

/* 200: OP_EDGE(23) w2=u16 */
.Lli_200:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    mov %rcx, %r13
    movl $23, (%rbx)
    mov %r15d, 4(%rbx)
    mov %rdx, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15, 24(%rbx)
    jmp .Lli_next

/* 201: OP_EDGE(23) w2=u16, w3=idx-u8, w5=idx-u8 */
.Lli_201:
    lea 4(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    movzbl 2(%r13), %esi
    movzbl 3(%r13), %edi
    mov %rcx, %r13
    movl $23, (%rbx)
    mov %r15d, 4(%rbx)
    mov %edx, 8(%rbx)
    mov %ebp, %edx
    sub %esi, %edx
    mov %edx, 12(%rbx)
    mov %r15d, 16(%rbx)
    mov %ebp, %edx
    sub %edi, %edx
    mov %edx, 20(%rbx)
    mov %r15, 24(%rbx)
    jmp .Lli_next

/* 202: OP_EDGE(23) w2=u16, w3=u16, w5=u16 */
.Lli_202:
    lea 6(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    movzwl 2(%r13), %esi
    movzwl 4(%r13), %edi
    mov %rcx, %r13
    movl $23, (%rbx)
    mov %r15d, 4(%rbx)
    mov %edx, 8(%rbx)
    mov %esi, 12(%rbx)
    mov %r15d, 16(%rbx)
    mov %edi, 20(%rbx)
    mov %r15, 24(%rbx)
    jmp .Lli_next

/* 204: OP_BRANCH(22) w1=idx-u8, w2=idx+1, w6=u16 */
.Lli_204:
    lea 3(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %esi
    movzwl 1(%r13), %edi
    mov %rcx, %r13
    movl $22, (%rbx)
    mov %ebp, %edx
    sub %esi, %edx
    mov %edx, 4(%rbx)
    lea 1(%rbp), %edx
    mov %rdx, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %rdi, 24(%rbx)
    jmp .Lli_next

/* 205: OP_BRANCH(22) w1=idx-u8, w2=u16, w6=u16 */
.Lli_205:
    lea 5(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %esi
    movzwl 1(%r13), %edx
    movzwl 3(%r13), %edi
    mov %rcx, %r13
    movl $22, (%rbx)
    mov %ebp, %ecx
    sub %esi, %ecx
    mov %ecx, 4(%rbx)
    mov %rdx, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %rdi, 24(%rbx)
    jmp .Lli_next

/* 238: OP_CALL(4) w7=u8, w1=u16 */
.Lli_238:
    lea 3(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %eax
    movzwl 1(%r13), %edx
    mov %rcx, %r13
    movl $4, (%rbx)
    mov %edx, 4(%rbx)
    mov %r15, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15d, 24(%rbx)
    mov %eax, 28(%rbx)
    jmp .Lli_next

/* 239: OP_CALL(4) w7=u8, w2=idx-u8, w1=u16 */
.Lli_239:
    lea 4(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %esi
    movzwl 2(%r13), %edx
    mov %rcx, %r13
    movl $4, (%rbx)
    mov %edx, 4(%rbx)
    mov %ebp, %edx
    sub %esi, %edx
    mov %rdx, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15d, 24(%rbx)
    mov %eax, 28(%rbx)
    jmp .Lli_next

/* 240: OP_CALL(4) w7=u8, w2=idx-u8, w1=u32 */
.Lli_240:
    lea 6(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %esi
    mov 2(%r13), %edx
    mov %rcx, %r13
    movl $4, (%rbx)
    mov %edx, 4(%rbx)
    mov %ebp, %edx
    sub %esi, %edx
    mov %rdx, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15d, 24(%rbx)
    mov %eax, 28(%rbx)
    jmp .Lli_next

/* 241: OP_CALL(4) w7=u8, w1=u32 */
.Lli_241:
    lea 5(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %eax
    mov 1(%r13), %edx
    mov %rcx, %r13
    movl $4, (%rbx)
    mov %edx, 4(%rbx)
    mov %r15, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15d, 24(%rbx)
    mov %eax, 28(%rbx)
    jmp .Lli_next

/* 242: OP_CONST(0) w7=u8, w1=u32 */
.Lli_242:
    lea 5(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %eax
    mov 1(%r13), %edx
    mov %rcx, %r13
    mov %r15d, (%rbx)
    mov %edx, 4(%rbx)
    mov %r15, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15d, 24(%rbx)
    mov %eax, 28(%rbx)
    jmp .Lli_next

/* 243: OP_OBJECT_STORE(12) w1=idx-u8, w2=idx-u8, w6=u8 */
.Lli_243:
    lea 3(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %esi
    movzbl 1(%r13), %edi
    movzbl 2(%r13), %eax
    mov %rcx, %r13
    movl $12, (%rbx)
    mov %ebp, %edx
    sub %esi, %edx
    mov %edx, 4(%rbx)
    mov %ebp, %edx
    sub %edi, %edx
    mov %rdx, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %rax, 24(%rbx)
    jmp .Lli_next

/* 244: OP_OBJECT_LOAD(13) w7=u8, w1=idx-u8, w2=u8 */
.Lli_244:
    lea 3(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %esi
    movzbl 2(%r13), %edi
    mov %rcx, %r13
    movl $13, (%rbx)
    mov %ebp, %edx
    sub %esi, %edx
    mov %edx, 4(%rbx)
    mov %rdi, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15d, 24(%rbx)
    mov %eax, 28(%rbx)
    jmp .Lli_next

/* 245: compact generic (op8, subtag for w1, w2, w7) */
.Lli_245:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %esi
    mov %rcx, %r13
    mov %rax, (%rbx)
    mov %r15, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15, 24(%rbx)
    mov %esi, %eax
    and $3, %eax
    jz .Lli_245_k2
    cmp $3, %eax
    je .Lli_245_k1_16
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %edx
    inc %r13
    cmp $1, %eax
    jne .Lli_245_k1_st
    mov %ebp, %ecx
    sub %edx, %ecx
    mov %ecx, %edx
.Lli_245_k1_st:
    mov %edx, 4(%rbx)
    jmp .Lli_245_k2
.Lli_245_k1_16:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    mov %rcx, %r13
    mov %edx, 4(%rbx)
.Lli_245_k2:
    mov %esi, %eax
    shr $2, %eax
    and $3, %eax
    jz .Lli_245_k7
    cmp $3, %eax
    je .Lli_245_k2_16
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %edx
    inc %r13
    cmp $1, %eax
    jne .Lli_245_k2_st
    mov %ebp, %ecx
    sub %edx, %ecx
    mov %ecx, %edx
.Lli_245_k2_st:
    mov %edx, 8(%rbx)
    jmp .Lli_245_k7
.Lli_245_k2_16:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    mov %rcx, %r13
    mov %edx, 8(%rbx)
.Lli_245_k7:
    mov %esi, %eax
    shr $4, %eax
    and $3, %eax
    jz .Lli_next
    cmp $1, %eax
    je .Lli_245_k7_8
    cmp $2, %eax
    je .Lli_245_k7_16
    lea 4(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    mov (%r13), %edx
    mov %rcx, %r13
    mov %edx, 28(%rbx)
    jmp .Lli_next
.Lli_245_k7_8:
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %edx
    inc %r13
    mov %edx, 28(%rbx)
    jmp .Lli_next
.Lli_245_k7_16:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    mov %rcx, %r13
    mov %edx, 28(%rbx)
    jmp .Lli_next

/* 246: OP_CALL(4) compact generic */
.Lli_246:
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %esi
    inc %r13
    movl $4, (%rbx)
    mov %r15d, 4(%rbx)
    mov %r15, 8(%rbx)
    mov %r15, 16(%rbx)
    mov %r15, 24(%rbx)
    mov %esi, %eax
    and $3, %eax
    jz .Lli_246_k2
    cmp $1, %eax
    je .Lli_246_k1_8
    cmp $2, %eax
    je .Lli_246_k1_16
    lea 4(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    mov (%r13), %edx
    mov %rcx, %r13
    mov %edx, 4(%rbx)
    jmp .Lli_246_k2
.Lli_246_k1_8:
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %edx
    inc %r13
    mov %edx, 4(%rbx)
    jmp .Lli_246_k2
.Lli_246_k1_16:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    mov %rcx, %r13
    mov %edx, 4(%rbx)
.Lli_246_k2:
    test $12, %esi
    jz .Lli_245_k7
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %ecx
    inc %r13
    mov %ebp, %edx
    sub %ecx, %edx
    mov %edx, 8(%rbx)
    jmp .Lli_245_k7

/* 247: OP_SELECT(35) w7=u8, w1=idx-u8, w2=idx-u8, c=idx-u8 (w3=w6=c) */
.Lli_247:
    lea 4(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %esi
    movzbl 2(%r13), %edi
    movzbl 3(%r13), %r9d
    mov %rcx, %r13
    movl $35, (%rbx)
    mov %ebp, %edx
    sub %esi, %edx
    mov %edx, 4(%rbx)
    mov %ebp, %edx
    sub %edi, %edx
    mov %edx, 8(%rbx)
    mov %ebp, %edx
    sub %r9d, %edx
    mov %edx, 12(%rbx)
    mov %r15, 16(%rbx)
    mov %edx, 24(%rbx)
    mov %eax, 28(%rbx)
    jmp .Lli_next

/* 0: generic 16-bit tag + 8 variable-width words */
.Lli_gen:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %esi           /* tag */
    mov %rcx, %r13
    movdqu %xmm0, (%rbx)
    movdqu %xmm0, 16(%rbx)
    xor %edi, %edi                /* byte offset 0..28 */
.Lli_gen_lp:
    test %esi, %esi
    jz .Lli_next
    mov %esi, %eax
    and $3, %eax
    jz .Lli_gen_next
    cmp $1, %eax
    je .Lli_gen_1
    cmp $2, %eax
    je .Lli_gen_2
    lea 4(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    mov (%r13), %edx
    mov %rcx, %r13
    mov %edx, (%rbx,%rdi)
    jmp .Lli_gen_next
.Lli_gen_1:
    cmp %r14, %r13
    jae .Lli_abort
    movzbl (%r13), %edx
    inc %r13
    mov %edx, (%rbx,%rdi)
    jmp .Lli_gen_next
.Lli_gen_2:
    lea 2(%r13), %rcx
    cmp %r14, %rcx
    ja .Lli_abort
    movzwl (%r13), %edx
    mov %rcx, %r13
    mov %edx, (%rbx,%rdi)
.Lli_gen_next:
    shr $2, %esi
    add $4, %rdi
    jmp .Lli_gen_lp

.p2align 4
.Lli_fixed_ops:
    .byte 0, 27, 57, 59, 2, 37, 39, 45, 21, 21, 21, 27, 46, 0, 58, 0
    .byte 0,  0,  0,  0, 0,  0,  0,  0,  0,  1,  2,  1,  0, 0,  0, 0

.p2align 4
.Lli_jt:
    .long .Lli_gen - .Lli_jt      /* 0 */
    .long .Lli_fixed - .Lli_jt    /* 1 */
    .long .Lli_fixed - .Lli_jt    /* 2 */
    .long .Lli_fixed - .Lli_jt    /* 3 */
    .long .Lli_fixed - .Lli_jt    /* 4 */
    .long .Lli_fixed - .Lli_jt    /* 5 */
    .long .Lli_fixed - .Lli_jt    /* 6 */
    .long .Lli_fixed - .Lli_jt    /* 7 */
    .long .Lli_fixed - .Lli_jt    /* 8 */
    .long .Lli_fixed - .Lli_jt    /* 9 */
    .long .Lli_fixed - .Lli_jt    /* 10 */
    .long .Lli_fixed - .Lli_jt    /* 11 */
    .long .Lli_fixed - .Lli_jt    /* 12 */
    .long .Lli_rle - .Lli_jt      /* 13 */
    .long .Lli_fixed - .Lli_jt    /* 14 */
    .long .Lli_rle - .Lli_jt      /* 15 */
    .rept 48
    .long .Lli_arg1 - .Lli_jt     /* 16..63 */
    .endr
    .long .Lli_arg2 - .Lli_jt     /* 64 */
    .long .Lli_arg2 - .Lli_jt     /* 65 */
    .long .Lli_arg2 - .Lli_jt     /* 66 */
    .long .Lli_arg67 - .Lli_jt    /* 67 */
    .long .Lli_arg68 - .Lli_jt    /* 68 */
    .long .Lli_abort - .Lli_jt    /* 69 */
    .rept 16
    .long .Lli_c0 - .Lli_jt       /* 70..85 */
    .endr
    .rept 16
    .long .Lli_c1 - .Lli_jt       /* 86..101 */
    .endr
    .rept 16
    .long .Lli_c8 - .Lli_jt       /* 102..117 */
    .endr
    .rept 16
    .long .Lli_c16 - .Lli_jt      /* 118..133 */
    .endr
    .rept 16
    .long .Lli_alias - .Lli_jt    /* 134..149 */
    .endr
    .rept 16
    .long .Lli_un - .Lli_jt       /* 150..165 */
    .endr
    .rept 16
    .long .Lli_bin - .Lli_jt      /* 166..181 */
    .endr
    .long .Lli_182 - .Lli_jt      /* 182 */
    .long .Lli_183 - .Lli_jt      /* 183 */
    .rept 16
    .long .Lli_rt - .Lli_jt       /* 184..199 */
    .endr
    .long .Lli_200 - .Lli_jt      /* 200 */
    .long .Lli_201 - .Lli_jt      /* 201 */
    .long .Lli_202 - .Lli_jt      /* 202 */
    .long .Lli_abort - .Lli_jt    /* 203 */
    .long .Lli_204 - .Lli_jt      /* 204 */
    .long .Lli_205 - .Lli_jt      /* 205 */
    .rept 16
    .long .Lli_param - .Lli_jt    /* 206..221 */
    .endr
    .rept 16
    .long .Lli_phi - .Lli_jt      /* 222..237 */
    .endr
    .long .Lli_238 - .Lli_jt      /* 238 */
    .long .Lli_239 - .Lli_jt      /* 239 */
    .long .Lli_240 - .Lli_jt      /* 240 */
    .long .Lli_241 - .Lli_jt      /* 241 */
    .long .Lli_242 - .Lli_jt      /* 242 */
    .long .Lli_243 - .Lli_jt      /* 243 */
    .long .Lli_244 - .Lli_jt      /* 244 */
    .long .Lli_245 - .Lli_jt      /* 245 */
    .long .Lli_246 - .Lli_jt      /* 246 */
    .long .Lli_247 - .Lli_jt      /* 247 */
    .rept 8
    .long .Lli_abort - .Lli_jt    /* 248..255 */
    .endr
slow_tail ds_compiler_load_tape_items

.p2align 4
fast_entry ds_compiler_save_tape_items
    cmpl $-1, %edi
    jne .Lslow_ds_compiler_save_tape_items
    cmpl $-1, %esi
    jne .Lslow_ds_compiler_save_tape_items
    context .Lslow_ds_compiler_save_tape_items
    /* Resolve output slot (%rdi -> %r8) */
    mov %rdi, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $255, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r8
    not %eax
    test %eax, %eax
    jz .Lslow_ds_compiler_save_tape_items
    cmp %eax, 8(%r8)
    jne .Lslow_ds_compiler_save_tape_items
    /* Resolve input slot (%rsi -> %r9) */
    mov %rsi, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $255, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r9
    not %eax
    test %eax, %eax
    jz .Lslow_ds_compiler_save_tape_items
    cmp %eax, 8(%r9)
    jne .Lslow_ds_compiler_save_tape_items
    cmp %r8, %r9
    je .Lslow_ds_compiler_save_tape_items
    testl $0x20000000, 4(%r8)
    jnz .Lslow_ds_compiler_save_tape_items
    testl $0x20000000, 4(%r9)
    jnz .Lslow_ds_compiler_save_tape_items
    /* Validate count_items >= 2, in_words >= 16, (in_words & 7) == 0, count_items <= in_words >> 3 */
    cmp $2, %ecx
    jb .Lslow_ds_compiler_save_tape_items
    mov (%r9), %eax
    cmp $16, %eax
    jb .Lslow_ds_compiler_save_tape_items
    test $7, %eax
    jnz .Lslow_ds_compiler_save_tape_items
    shr $3, %eax
    cmp %eax, %ecx
    ja .Lslow_ds_compiler_save_tape_items
    /* init_cap = start + 3 + ((count_items * 6 + 64 + 3) >> 2) <= U32_MAX */
    mov %ecx, %eax
    lea (%rax,%rax,2), %rax       /* count_items * 3 */
    lea 67(,%rax,2), %rax         /* count_items * 6 + 64 + 3 */
    shr $2, %rax
    add $3, %rax
    mov (%r8), %r10d              /* start */
    add %r10, %rax                /* init_cap */
    mov %eax, %r11d
    cmp %r11, %rax
    jne .Lslow_ds_compiler_save_tape_items

    push %rbx
    push %rbp
    push %r12
    push %r13
    push %r14
    push %r15
    sub $56, %rsp
    mov %r8, 0(%rsp)              /* output slot */
    mov %r10d, 8(%rsp)            /* start */
    mov %edx, 12(%rsp)            /* result_id */
    mov %ecx, 16(%rsp)            /* count_items */
    mov %rdi, 32(%rsp)            /* cache */
    mov %rsi, 40(%rsp)            /* tape */
    mov 16(%r9), %r12             /* source = input base */

    cmp 12(%r8), %eax
    jbe .Lsi_cap_ok
    mov %r8, %rdi
    mov %eax, %esi
    call ds_compiler_grow_slot
    mov 0(%rsp), %r8
    mov 8(%rsp), %r10d
    mov 16(%rsp), %ecx
.Lsi_cap_ok:
    mov 16(%r8), %r14
    mov 12(%r8), %eax             /* slot capacity in words */
    lea -40(%r14,%rax,4), %rax    /* safe_limit = base + cap*4 - 40 */
    mov %rax, 24(%rsp)
    lea (%r14,%r10,4), %r14       /* header */
    lea 12(%r14), %r15            /* first */
    mov %r15, %rbx                /* data */
    mov %ecx, %r13d
    shl $5, %r13
    add %r12, %r13                /* stop = source + count_items*32 */
    xor %ebp, %ebp                /* idx = 0 */

.p2align 4
.Lsi_loop:
    cmp %r13, %r12
    jae .Lsi_done
    cmp 24(%rsp), %rbx
    ja .Lsi_grow
    mov (%r12), %eax              /* w0 */
    cmp $2, %ebp
    jb .Lsi_generic
    /* Check fast stripped ops before reading w1..w7 */
    cmp $59, %eax
    je .Lsi_strip59
    cmp $57, %eax
    je .Lsi_strip57
    cmp $58, %eax
    je .Lsi_strip58
    cmp $2, %eax
    je .Lsi_strip2
    cmp $37, %eax
    je .Lsi_strip37
    cmp $39, %eax
    je .Lsi_strip39
    cmp $45, %eax
    je .Lsi_strip45
    /* Check z3456 = (w3|w4|w5|w6) == 0 via two 64-bit loads */
    mov 12(%r12), %r9
    or 20(%r12), %r9
    jnz .Lsi_nonz3456
    mov 4(%r12), %edx             /* w1 */
    mov 8(%r12), %esi             /* w2 */
    mov 28(%r12), %edi            /* w7 */
    /* Hot #1: OP_ARG_LINK (w0 == 5, w7 == 0) */
    cmp $5, %eax
    je .Lsi_arglink
    /* Hot #2: OP_CONST (w0 == 0, w2 == 0, w7 <= 15) */
    test %eax, %eax
    jz .Lsi_const
    /* Hot #3: OP_TOMBSTONE (w0 == 27, w1|w2|w7 == 0) */
    cmp $27, %eax
    je .Lsi_tomb
    /* Hot #4: OP_RUNTIME_CALL (w0 == 28) */
    cmp $28, %eax
    je .Lsi_rtcall
    /* Hot #5: OP_ALIAS (w0 == 3) */
    cmp $3, %eax
    je .Lsi_alias
    /* Hot #6: OP_CALL (w0 == 4) */
    cmp $4, %eax
    je .Lsi_call
    /* Hot #7: OP_PARAM (w0 == 1) */
    cmp $1, %eax
    je .Lsi_param
    /* Hot #8: OP_PHI (w0 == 38) */
    cmp $38, %eax
    je .Lsi_phi
    /* Hot #9: OP_OBJECT_LOAD (w0 == 13) */
    cmp $13, %eax
    je .Lsi_objload
    /* Hot #10: OP_EDGE empty (w0 == 23) */
    cmp $23, %eax
    je .Lsi_edge200
    /* OP_BLOCK(21) empty or OP_OBJECT_ELIDED(46) empty */
    cmp $21, %eax
    je .Lsi_blk21_z
    cmp $46, %eax
    je .Lsi_elided46
.Lsi_z_uni_bin:
    /* Unary (150..165) / Binary (166..181) when w0<=255, w7<=15 */
    cmp $255, %eax
    ja .Lsi_generic
    cmp $15, %edi
    ja .Lsi_try245
    cmp %ebp, %edx
    jae .Lsi_try245
    mov %ebp, %ecx
    sub %edx, %ecx                /* d1 = idx - w1 */
    cmp $255, %ecx
    ja .Lsi_try245
    test %esi, %esi
    jnz .Lsi_z_bin
    lea 150(%rdi), %r8d
    mov %r8b, (%rbx)
    mov %al, 1(%rbx)
    mov %cl, 2(%rbx)
    add $3, %rbx
    jmp .Lsi_next
.Lsi_z_bin:
    cmp %ebp, %esi
    jae .Lsi_try245
    mov %ebp, %r9d
    sub %esi, %r9d                /* d2 = idx - w2 */
    cmp $255, %r9d
    ja .Lsi_try245
    lea 166(%rdi), %r8d
    mov %r8b, (%rbx)
    mov %al, 1(%rbx)
    mov %cl, 2(%rbx)
    mov %r9b, 3(%rbx)
    add $4, %rbx
    jmp .Lsi_next

.p2align 4
.Lsi_next:
    add $32, %r12
    inc %ebp
    jmp .Lsi_loop

.Lsi_strip2:
    movb $4, (%rbx)
    inc %rbx
    jmp .Lsi_next
.Lsi_strip37:
    movb $5, (%rbx)
    inc %rbx
    jmp .Lsi_next
.Lsi_strip39:
    movb $6, (%rbx)
    inc %rbx
    jmp .Lsi_next
.Lsi_strip45:
    movb $7, (%rbx)
    inc %rbx
    jmp .Lsi_next
.Lsi_strip57:
    movb $2, (%rbx)
    inc %rbx
    jmp .Lsi_next
.Lsi_strip58:
    movb $14, (%rbx)
    inc %rbx
    jmp .Lsi_next
.Lsi_strip59:
    mov $1, %ecx
    add $32, %r12
    inc %ebp
.Lsi_s59_lp:
    cmp %r13, %r12
    jae .Lsi_s59_end
    cmp $255, %ecx
    jae .Lsi_s59_end
    cmpl $59, (%r12)
    jne .Lsi_s59_end
    inc %ecx
    add $32, %r12
    inc %ebp
    jmp .Lsi_s59_lp
.Lsi_s59_end:
    cmp $1, %ecx
    jne .Lsi_s59_rle
    movb $3, (%rbx)
    inc %rbx
    jmp .Lsi_loop
.Lsi_s59_rle:
    movb $15, (%rbx)
    mov %cl, 1(%rbx)
    add $2, %rbx
    jmp .Lsi_loop

.p2align 4
.Lsi_arglink:
    test %edi, %edi
    jnz .Lsi_z_uni_bin
    cmp %ebp, %edx
    jae .Lsi_arg_u16
    mov %ebp, %ecx
    sub %edx, %ecx                /* d = idx - w1 */
    cmp $255, %ecx
    ja .Lsi_arg_u16
    xor %r8d, %r8d                /* lnk = 0 */
    test %esi, %esi
    jz .Lsi_arg_d
    lea 1(%rbp), %r9d
    cmp %r9d, %esi
    je .Lsi_arg_lnk1
    lea 2(%rbp), %r9d
    cmp %r9d, %esi
    jne .Lsi_arg_u16
    mov $2, %r8d
    jmp .Lsi_arg_d
.Lsi_arg_lnk1:
    mov $1, %r8d
.Lsi_arg_d:
    cmp $16, %ecx
    ja .Lsi_arg_d255
    shl $4, %r8d
    lea 15(%r8,%rcx), %r8d
    mov %r8b, (%rbx)
    inc %rbx
    jmp .Lsi_next
.Lsi_arg_d255:
    add $64, %r8d
    mov %r8b, (%rbx)
    mov %cl, 1(%rbx)
    add $2, %rbx
    jmp .Lsi_next
.Lsi_arg_u16:
    cmp $65535, %edx
    ja .Lsi_generic
    test %esi, %esi
    jnz .Lsi_arg_67
    movb $68, (%rbx)
    mov %dx, 1(%rbx)
    add $3, %rbx
    jmp .Lsi_next
.Lsi_arg_67:
    cmp $65535, %esi
    ja .Lsi_generic
    movb $67, (%rbx)
    mov %dx, 1(%rbx)
    mov %si, 3(%rbx)
    add $5, %rbx
    jmp .Lsi_next

.p2align 4
.Lsi_const:
    test %esi, %esi
    jnz .Lsi_try245
    cmp $15, %edi
    ja .Lsi_try245
    test %edx, %edx
    jnz .Lsi_c_nz
    lea 70(%rdi), %r8d
    mov %r8b, (%rbx)
    inc %rbx
    jmp .Lsi_next
.Lsi_c_nz:
    cmp $1, %edx
    jne .Lsi_c_gt1
    lea 86(%rdi), %r8d
    mov %r8b, (%rbx)
    inc %rbx
    jmp .Lsi_next
.Lsi_c_gt1:
    cmp $255, %edx
    ja .Lsi_c_gt8
    lea 102(%rdi), %r8d
    mov %r8b, (%rbx)
    mov %dl, 1(%rbx)
    add $2, %rbx
    jmp .Lsi_next
.Lsi_c_gt8:
    cmp $65535, %edx
    ja .Lsi_c_32
    lea 118(%rdi), %r8d
    mov %r8b, (%rbx)
    mov %dx, 1(%rbx)
    add $3, %rbx
    jmp .Lsi_next
.Lsi_c_32:
    movb $242, (%rbx)
    mov %dil, 1(%rbx)
    mov %edx, 2(%rbx)
    add $6, %rbx
    jmp .Lsi_next

.Lsi_tomb:
    mov %edx, %r8d
    or %esi, %r8d
    or %edi, %r8d
    jnz .Lsi_z_uni_bin
    mov $1, %ecx
    add $32, %r12
    inc %ebp
.Lsi_tomb_lp:
    cmp %r13, %r12
    jae .Lsi_tomb_end
    cmp $255, %ecx
    jae .Lsi_tomb_end
    cmpl $27, (%r12)
    jne .Lsi_tomb_end
    mov 4(%r12), %r9
    or 12(%r12), %r9
    or 20(%r12), %r9
    jnz .Lsi_tomb_end
    cmpl $0, 28(%r12)
    jne .Lsi_tomb_end
    inc %ecx
    add $32, %r12
    inc %ebp
    jmp .Lsi_tomb_lp
.Lsi_tomb_end:
    cmp $1, %ecx
    jne .Lsi_tomb_rle
    movb $1, (%rbx)
    inc %rbx
    jmp .Lsi_loop
.Lsi_tomb_rle:
    movb $13, (%rbx)
    mov %cl, 1(%rbx)
    add $2, %rbx
    jmp .Lsi_loop

.Lsi_rtcall:
    cmp $15, %edi
    ja .Lsi_try245
    cmp $255, %edx
    ja .Lsi_try245
    cmp %ebp, %esi
    jae .Lsi_try245
    mov %ebp, %ecx
    sub %esi, %ecx
    cmp $255, %ecx
    ja .Lsi_try245
    lea 184(%rdi), %r8d
    mov %r8b, (%rbx)
    mov %dl, 1(%rbx)
    mov %cl, 2(%rbx)
    add $3, %rbx
    jmp .Lsi_next

.Lsi_alias:
    cmp $15, %edi
    ja .Lsi_try245
    test %esi, %esi
    jnz .Lsi_z_uni_bin
    cmp %ebp, %edx
    jae .Lsi_try245
    mov %ebp, %ecx
    sub %edx, %ecx
    cmp $255, %ecx
    ja .Lsi_try245
    lea 134(%rdi), %r8d
    mov %r8b, (%rbx)
    mov %cl, 1(%rbx)
    add $2, %rbx
    jmp .Lsi_next

.Lsi_call:
    test %esi, %esi
    jz .Lsi_call_noarg
    cmp %ebp, %esi
    jae .Lsi_try245
    mov %ebp, %ecx
    sub %esi, %ecx
    cmp $255, %ecx
    ja .Lsi_try245
    cmp $15, %edi
    ja .Lsi_call246
    cmp $65535, %edx
    ja .Lsi_call240
    movb $239, (%rbx)
    mov %dil, 1(%rbx)
    mov %cl, 2(%rbx)
    mov %dx, 3(%rbx)
    add $5, %rbx
    jmp .Lsi_next
.Lsi_call240:
    movb $240, (%rbx)
    mov %dil, 1(%rbx)
    mov %cl, 2(%rbx)
    mov %edx, 3(%rbx)
    add $7, %rbx
    jmp .Lsi_next
.Lsi_call_noarg:
    cmp $15, %edi
    ja .Lsi_call246
    cmp $65535, %edx
    ja .Lsi_call241
    movb $238, (%rbx)
    mov %dil, 1(%rbx)
    mov %dx, 2(%rbx)
    add $4, %rbx
    jmp .Lsi_next
.Lsi_call241:
    movb $241, (%rbx)
    mov %dil, 1(%rbx)
    mov %edx, 2(%rbx)
    add $6, %rbx
    jmp .Lsi_next
.Lsi_call246:
    /* Tag 246: w0=4, z3456, w2==0 or d2<=255 */
    xor %r8d, %r8d                /* k1 */
    test %edx, %edx
    jz .Lsi_246_k2
    mov $1, %r8d
    cmp $255, %edx
    jbe .Lsi_246_k2
    mov $2, %r8d
    cmp $65535, %edx
    jbe .Lsi_246_k2
    mov $3, %r8d
.Lsi_246_k2:
    xor %r9d, %r9d                /* k2 */
    test %esi, %esi
    jz .Lsi_246_k7
    mov $1, %r9d
.Lsi_246_k7:
    xor %r10d, %r10d              /* k7 */
    test %edi, %edi
    jz .Lsi_246_emit
    mov $1, %r10d
    cmp $255, %edi
    jbe .Lsi_246_emit
    mov $2, %r10d
    cmp $65535, %edi
    jbe .Lsi_246_emit
    mov $3, %r10d
.Lsi_246_emit:
    movb $246, (%rbx)
    mov %r9d, %r11d
    shl $2, %r11d
    or %r8d, %r11d
    mov %r10d, %eax
    shl $4, %eax
    or %eax, %r11d
    mov %r11b, 1(%rbx)
    add $2, %rbx
    cmp $1, %r8d
    jb .Lsi_246_w2
    je .Lsi_246_w1_1
    cmp $2, %r8d
    je .Lsi_246_w1_2
    mov %edx, (%rbx)
    add $4, %rbx
    jmp .Lsi_246_w2
.Lsi_246_w1_1:
    mov %dl, (%rbx)
    inc %rbx
    jmp .Lsi_246_w2
.Lsi_246_w1_2:
    mov %dx, (%rbx)
    add $2, %rbx
.Lsi_246_w2:
    test %r9d, %r9d
    jz .Lsi_246_w7
    mov %cl, (%rbx)
    inc %rbx
.Lsi_246_w7:
    cmp $1, %r10d
    jb .Lsi_next
    je .Lsi_246_w7_1
    cmp $2, %r10d
    je .Lsi_246_w7_2
    mov %edi, (%rbx)
    add $4, %rbx
    jmp .Lsi_next
.Lsi_246_w7_1:
    mov %dil, (%rbx)
    inc %rbx
    jmp .Lsi_next
.Lsi_246_w7_2:
    mov %di, (%rbx)
    add $2, %rbx
    jmp .Lsi_next

.Lsi_param:
    cmp $15, %edi
    ja .Lsi_try245
    test %esi, %esi
    jnz .Lsi_z_uni_bin
    cmp $255, %edx
    ja .Lsi_try245
    lea 206(%rdi), %r8d
    mov %r8b, (%rbx)
    mov %dl, 1(%rbx)
    add $2, %rbx
    jmp .Lsi_next

.Lsi_phi:
    cmp $15, %edi
    ja .Lsi_try245
    cmp %ebp, %esi
    jae .Lsi_try245
    mov %ebp, %ecx
    sub %esi, %ecx
    cmp $255, %ecx
    ja .Lsi_try245
    test %edx, %edx
    jnz .Lsi_phi182
    lea 222(%rdi), %r8d
    mov %r8b, (%rbx)
    mov %cl, 1(%rbx)
    add $2, %rbx
    jmp .Lsi_next
.Lsi_phi182:
    cmp $65535, %edx
    ja .Lsi_try245
    movb $182, (%rbx)
    mov %dil, 1(%rbx)
    mov %cl, 2(%rbx)
    mov %dx, 3(%rbx)
    add $5, %rbx
    jmp .Lsi_next

.Lsi_objload:
    cmp $15, %edi
    ja .Lsi_try245
    cmp $255, %esi
    ja .Lsi_z_uni_bin
    cmp %ebp, %edx
    jae .Lsi_try245
    mov %ebp, %ecx
    sub %edx, %ecx
    cmp $255, %ecx
    ja .Lsi_try245
    movb $244, (%rbx)
    mov %dil, 1(%rbx)
    mov %cl, 2(%rbx)
    mov %sil, 3(%rbx)
    add $4, %rbx
    jmp .Lsi_next

.Lsi_edge200:
    test %edx, %edx
    jnz .Lsi_z_uni_bin
    test %edi, %edi
    jnz .Lsi_z_uni_bin
    cmp $65535, %esi
    ja .Lsi_generic
    movb $200, (%rbx)
    mov %si, 1(%rbx)
    add $3, %rbx
    jmp .Lsi_next

.Lsi_blk21_z:
    mov %edx, %r8d
    or %esi, %r8d
    or %edi, %r8d
    jnz .Lsi_z_uni_bin
    movb $8, (%rbx)
    inc %rbx
    jmp .Lsi_next

.Lsi_elided46:
    mov %edx, %r8d
    or %esi, %r8d
    or %edi, %r8d
    jnz .Lsi_z_uni_bin
    movb $12, (%rbx)
    inc %rbx
    jmp .Lsi_next

.Lsi_try245:
    cmp $255, %eax
    ja .Lsi_generic
    cmp $65535, %edx
    ja .Lsi_generic
    cmp $65535, %esi
    ja .Lsi_generic
    xor %r8d, %r8d                /* k1 */
    test %edx, %edx
    jz .Lsi_245_k2
    cmp %ebp, %edx
    jae .Lsi_245_k1_a
    mov %ebp, %ecx
    sub %edx, %ecx
    cmp $255, %ecx
    ja .Lsi_245_k1_a
    mov $1, %r8d
    jmp .Lsi_245_k2
.Lsi_245_k1_a:
    mov $2, %r8d
    cmp $255, %edx
    jbe .Lsi_245_k2
    mov $3, %r8d
.Lsi_245_k2:
    xor %r9d, %r9d                /* k2 */
    test %esi, %esi
    jz .Lsi_245_k7
    cmp %ebp, %esi
    jae .Lsi_245_k2_a
    mov %ebp, %r11d
    sub %esi, %r11d
    cmp $255, %r11d
    ja .Lsi_245_k2_a
    mov $1, %r9d
    jmp .Lsi_245_k7
.Lsi_245_k2_a:
    mov $2, %r9d
    cmp $255, %esi
    jbe .Lsi_245_k7
    mov $3, %r9d
.Lsi_245_k7:
    xor %r10d, %r10d              /* k7 */
    test %edi, %edi
    jz .Lsi_245_emit
    mov $1, %r10d
    cmp $255, %edi
    jbe .Lsi_245_emit
    mov $2, %r10d
    cmp $65535, %edi
    jbe .Lsi_245_emit
    mov $3, %r10d
.Lsi_245_emit:
    movb $245, (%rbx)
    mov %al, 1(%rbx)
    mov %r9d, %eax
    shl $2, %eax
    or %r8d, %eax
    mov %r10d, %r11d
    shl $4, %r11d
    or %r11d, %eax
    mov %al, 2(%rbx)
    add $3, %rbx
    cmp $1, %r8d
    jb .Lsi_245_w2
    je .Lsi_245_w1_d
    cmp $2, %r8d
    je .Lsi_245_w1_1
    mov %dx, (%rbx)
    add $2, %rbx
    jmp .Lsi_245_w2
.Lsi_245_w1_d:
    mov %cl, (%rbx)
    inc %rbx
    jmp .Lsi_245_w2
.Lsi_245_w1_1:
    mov %dl, (%rbx)
    inc %rbx
.Lsi_245_w2:
    cmp $1, %r9d
    jb .Lsi_246_w7
    je .Lsi_245_w2_d
    cmp $2, %r9d
    je .Lsi_245_w2_1
    mov %si, (%rbx)
    add $2, %rbx
    jmp .Lsi_246_w7
.Lsi_245_w2_d:
    mov %ebp, %eax
    sub %esi, %eax
    mov %al, (%rbx)
    inc %rbx
    jmp .Lsi_246_w7
.Lsi_245_w2_1:
    mov %sil, (%rbx)
    inc %rbx
    jmp .Lsi_246_w7

.Lsi_nonz3456:
    /* w3..w6 not all zero */
    mov 4(%r12), %edx             /* w1 */
    mov 8(%r12), %esi             /* w2 */
    mov 28(%r12), %edi            /* w7 */
    cmp $21, %eax
    je .Lsi_nz_21
    cmp $27, %eax
    je .Lsi_nz_27
    cmp $22, %eax
    je .Lsi_nz_22
    cmp $23, %eax
    je .Lsi_nz_23
    cmp $12, %eax
    je .Lsi_nz_12
    cmp $35, %eax
    je .Lsi_nz_35
    cmp $36, %eax
    je .Lsi_nz_36
    jmp .Lsi_generic

.Lsi_nz_21:
    mov %edx, %ecx
    or %esi, %ecx
    or %edi, %ecx
    or 16(%r12), %ecx
    or 20(%r12), %ecx
    or 24(%r12), %ecx
    jnz .Lsi_generic
    mov 12(%r12), %ecx
    cmp $2, %ecx
    ja .Lsi_generic
    add $8, %ecx
    mov %cl, (%rbx)
    inc %rbx
    jmp .Lsi_next

.Lsi_nz_27:
    mov %edx, %ecx
    or %esi, %ecx
    or %edi, %ecx
    or 16(%r12), %ecx
    or 20(%r12), %ecx
    or 24(%r12), %ecx
    jnz .Lsi_generic
    cmpl $1, 12(%r12)
    jne .Lsi_generic
    movb $11, (%rbx)
    inc %rbx
    jmp .Lsi_next

.Lsi_nz_22:
    test %edi, %edi
    jnz .Lsi_generic
    mov 12(%r12), %ecx
    or 16(%r12), %ecx
    or 20(%r12), %ecx
    jnz .Lsi_generic
    cmp %ebp, %edx
    jae .Lsi_generic
    mov %ebp, %ecx
    sub %edx, %ecx
    cmp $255, %ecx
    ja .Lsi_generic
    mov 24(%r12), %r8d            /* w6 */
    cmp $65535, %r8d
    ja .Lsi_generic
    lea 1(%rbp), %r9d
    cmp %r9d, %esi
    jne .Lsi_nz_22_205
    movb $204, (%rbx)
    mov %cl, 1(%rbx)
    mov %r8w, 2(%rbx)
    add $4, %rbx
    jmp .Lsi_next
.Lsi_nz_22_205:
    cmp $65535, %esi
    ja .Lsi_generic
    movb $205, (%rbx)
    mov %cl, 1(%rbx)
    mov %si, 2(%rbx)
    mov %r8w, 4(%rbx)
    add $6, %rbx
    jmp .Lsi_next

.Lsi_nz_23:
    mov %edx, %ecx
    or %edi, %ecx
    or 16(%r12), %ecx
    or 24(%r12), %ecx
    jnz .Lsi_generic
    cmp $65535, %esi
    ja .Lsi_generic
    mov 12(%r12), %r8d            /* w3 */
    mov 20(%r12), %r9d            /* w5 */
    cmp $65535, %r8d
    ja .Lsi_generic
    cmp $65535, %r9d
    ja .Lsi_generic
    cmp %ebp, %r8d
    jae .Lsi_nz_23_202
    cmp %ebp, %r9d
    jae .Lsi_nz_23_202
    mov %ebp, %ecx
    sub %r8d, %ecx
    cmp $255, %ecx
    ja .Lsi_nz_23_202
    mov %ebp, %r10d
    sub %r9d, %r10d
    cmp $255, %r10d
    ja .Lsi_nz_23_202
    movb $201, (%rbx)
    mov %si, 1(%rbx)
    mov %cl, 3(%rbx)
    mov %r10b, 4(%rbx)
    add $5, %rbx
    jmp .Lsi_next
.Lsi_nz_23_202:
    movb $202, (%rbx)
    mov %si, 1(%rbx)
    mov %r8w, 3(%rbx)
    mov %r9w, 5(%rbx)
    add $7, %rbx
    jmp .Lsi_next

.Lsi_nz_12:
    test %edi, %edi
    jnz .Lsi_generic
    mov 12(%r12), %ecx
    or 16(%r12), %ecx
    or 20(%r12), %ecx
    jnz .Lsi_generic
    cmp %ebp, %edx
    jae .Lsi_generic
    cmp %ebp, %esi
    jae .Lsi_generic
    mov %ebp, %ecx
    sub %edx, %ecx
    cmp $255, %ecx
    ja .Lsi_generic
    mov %ebp, %r8d
    sub %esi, %r8d
    cmp $255, %r8d
    ja .Lsi_generic
    mov 24(%r12), %r9d
    cmp $255, %r9d
    ja .Lsi_generic
    movb $243, (%rbx)
    mov %cl, 1(%rbx)
    mov %r8b, 2(%rbx)
    mov %r9b, 3(%rbx)
    add $4, %rbx
    jmp .Lsi_next

.Lsi_nz_35:
    cmp $15, %edi
    ja .Lsi_generic
    mov 16(%r12), %ecx
    or 20(%r12), %ecx
    jnz .Lsi_generic
    mov 12(%r12), %r8d
    cmp 24(%r12), %r8d
    jne .Lsi_generic
    cmp %ebp, %edx
    jae .Lsi_generic
    cmp %ebp, %esi
    jae .Lsi_generic
    cmp %ebp, %r8d
    jae .Lsi_generic
    mov %ebp, %ecx
    sub %edx, %ecx
    cmp $255, %ecx
    ja .Lsi_generic
    mov %ebp, %r9d
    sub %esi, %r9d
    cmp $255, %r9d
    ja .Lsi_generic
    mov %ebp, %r10d
    sub %r8d, %r10d
    cmp $255, %r10d
    ja .Lsi_generic
    movb $247, (%rbx)
    mov %dil, 1(%rbx)
    mov %cl, 2(%rbx)
    mov %r9b, 3(%rbx)
    mov %r10b, 4(%rbx)
    add $5, %rbx
    jmp .Lsi_next

.Lsi_nz_36:
    test %edi, %edi
    jnz .Lsi_generic
    mov 12(%r12), %r8d            /* w3 */
    mov 16(%r12), %r9d            /* w4 */
    mov 20(%r12), %r10d           /* w5 */
    mov 24(%r12), %r11d           /* w6 */
    mov %edx, %ecx
    or %esi, %ecx
    or %r8d, %ecx
    or %r9d, %ecx
    or %r10d, %ecx
    or %r11d, %ecx
    cmp $65535, %ecx
    ja .Lsi_generic
    xor %eax, %eax                /* mask */
    /* f1: w1 < idx && idx - w1 <= 255 */
    cmp %ebp, %edx
    jae .Lsi_36_f2
    mov %ebp, %ecx
    sub %edx, %ecx
    cmp $255, %ecx
    ja .Lsi_36_f2
    or $1, %eax
.Lsi_36_f2:
    test %esi, %esi
    jz .Lsi_36_f3
    cmp %ebp, %esi
    jbe .Lsi_generic
    mov %esi, %ecx
    sub %ebp, %ecx
    cmp $255, %ecx
    ja .Lsi_generic
    or $2, %eax
.Lsi_36_f3:
    test %r8d, %r8d
    jz .Lsi_36_f4
    cmp %ebp, %r8d
    jae .Lsi_generic
    mov %ebp, %ecx
    sub %r8d, %ecx
    cmp $255, %ecx
    ja .Lsi_generic
    or $4, %eax
.Lsi_36_f4:
    cmp %ebp, %r9d
    jbe .Lsi_36_f5
    mov %r9d, %ecx
    sub %ebp, %ecx
    cmp $255, %ecx
    ja .Lsi_36_f5
    or $8, %eax
.Lsi_36_f5:
    test %r10d, %r10d
    jz .Lsi_36_emit
    or $16, %eax
.Lsi_36_emit:
    movb $183, (%rbx)
    mov %al, 1(%rbx)
    add $2, %rbx
    test $1, %eax
    jz .Lsi_36_w1_16
    mov %ebp, %ecx
    sub %edx, %ecx
    mov %cl, (%rbx)
    inc %rbx
    jmp .Lsi_36_w2
.Lsi_36_w1_16:
    mov %dx, (%rbx)
    add $2, %rbx
.Lsi_36_w2:
    test $2, %eax
    jz .Lsi_36_w3
    mov %esi, %ecx
    sub %ebp, %ecx
    mov %cl, (%rbx)
    inc %rbx
.Lsi_36_w3:
    test $4, %eax
    jz .Lsi_36_w4
    mov %ebp, %ecx
    sub %r8d, %ecx
    mov %cl, (%rbx)
    inc %rbx
.Lsi_36_w4:
    test $8, %eax
    jz .Lsi_36_w4_16
    mov %r9d, %ecx
    sub %ebp, %ecx
    mov %cl, (%rbx)
    inc %rbx
    jmp .Lsi_36_w5
.Lsi_36_w4_16:
    mov %r9w, (%rbx)
    add $2, %rbx
.Lsi_36_w5:
    test $16, %eax
    jz .Lsi_36_w6
    mov %r10w, (%rbx)
    add $2, %rbx
.Lsi_36_w6:
    mov %r11w, (%rbx)
    add $2, %rbx
    jmp .Lsi_next

/* Generic lossless fallback: tag 0 + u16 mask + varint fields */
.p2align 4
.Lsi_generic:
    movb $0, (%rbx)
    xor %eax, %eax                /* tag */
    xor %ecx, %ecx                /* shift = 0..14 */
    xor %r8d, %r8d                /* byte off = 0..28 */
.Lsi_gen_m:
    mov (%r12,%r8), %edx
    test %edx, %edx
    jz .Lsi_gen_mn
    mov $1, %esi
    cmp $255, %edx
    jbe .Lsi_gen_mo
    mov $2, %esi
    cmp $65535, %edx
    jbe .Lsi_gen_mo
    mov $3, %esi
.Lsi_gen_mo:
    shl %cl, %esi
    or %esi, %eax
.Lsi_gen_mn:
    add $2, %ecx
    add $4, %r8
    cmp $32, %r8
    jb .Lsi_gen_m
    mov %ax, 1(%rbx)
    add $3, %rbx
    xor %r8d, %r8d
.Lsi_gen_w:
    test %eax, %eax
    jz .Lsi_next
    mov %eax, %ecx
    and $3, %ecx
    jz .Lsi_gen_wn
    mov (%r12,%r8), %edx
    cmp $1, %ecx
    je .Lsi_gen_w1
    cmp $2, %ecx
    je .Lsi_gen_w2
    mov %edx, (%rbx)
    add $4, %rbx
    jmp .Lsi_gen_wn
.Lsi_gen_w1:
    mov %dl, (%rbx)
    inc %rbx
    jmp .Lsi_gen_wn
.Lsi_gen_w2:
    mov %dx, (%rbx)
    add $2, %rbx
.Lsi_gen_wn:
    shr $2, %eax
    add $4, %r8
    jmp .Lsi_gen_w

.Lsi_grow:
    mov %rbx, %rax
    sub %r15, %rax                /* written bytes */
    mov %rax, 48(%rsp)
    mov %r13, %rdx
    sub %r12, %rdx
    shr $5, %rdx                  /* rem_items */
    shl $3, %rdx                  /* rem_items * 8 */
    lea 131(%rax,%rdx), %rdx      /* written + rem_items*8 + 128 + 3 */
    shr $2, %rdx
    add $3, %rdx
    mov 8(%rsp), %r10d            /* start */
    add %r10, %rdx                /* need_cap */
    mov %edx, %r11d
    cmp %r11, %rdx
    jne .Lsi_abort
    lea 3(%rax), %rax
    shr $2, %rax
    lea 3(%r10,%rax), %eax        /* start + 3 + ((written + 3) >> 2) */
    mov 0(%rsp), %rdi             /* output slot */
    mov %eax, (%rdi)              /* preserve already-written bytes across expand_slot */
    mov %edx, %esi
    call ds_compiler_grow_slot
    mov 0(%rsp), %r8
    mov 8(%rsp), %r10d
    mov %r10d, (%r8)
    mov 16(%r8), %r14
    mov 12(%r8), %eax
    lea -40(%r14,%rax,4), %rax
    mov %rax, 24(%rsp)
    lea (%r14,%r10,4), %r14       /* updated header */
    lea 12(%r14), %r15            /* updated first */
    mov 48(%rsp), %rax            /* written */
    lea (%r15,%rax), %rbx         /* updated data */
    jmp .Lsi_loop

.Lsi_abort:
    mov 32(%rsp), %rdi
    mov 40(%rsp), %rsi
    mov 12(%rsp), %edx
    mov 16(%rsp), %ecx
    add $56, %rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbp
    pop %rbx
    jmp .Lslow_ds_compiler_save_tape_items

.Lsi_done:
    mov %rbx, %rax
    sub %r15, %rax                /* bytes */
    mov %eax, %r11d
    cmp %r11, %rax
    jne .Lsi_abort
    mov %eax, %ecx
    neg %ecx
    and $3, %ecx
    jz .Lsi_pad_done
.Lsi_pad_lp:
    movb $0, (%rbx)
    inc %rbx
    dec %ecx
    jnz .Lsi_pad_lp
.Lsi_pad_done:
    lea 3(%rax), %r9
    shr $2, %r9
    add $3, %r9                   /* words */
    mov 8(%rsp), %edx             /* start */
    lea (%rdx,%r9), %r10          /* start + words */
    mov %r10d, %r11d
    cmp %r11, %r10
    jne .Lsi_abort
    mov 12(%rsp), %edx            /* result_id */
    mov 16(%rsp), %ecx            /* count_items */
    mov %edx, (%r14)
    mov %ecx, 4(%r14)
    mov %eax, 8(%r14)             /* bytes */
    mov 0(%rsp), %r8              /* output slot */
    mov %r10d, (%r8)
    mov 8(%rsp), %eax             /* start */
    add $56, %rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbp
    pop %rbx
    ret
slow_tail ds_compiler_save_tape_items

.p2align 4
fast_entry dd_array
    context .Lslow_dd_array
    mov (%r10), %eax
    cmp $256, %eax
    jae .Lslow_dd_array
    mov %eax, %ecx
    shl $5, %ecx
    lea 512(%r10,%rcx), %r11
    mov 4(%r11), %edx
    test $0x40000000, %edx
    jz .Ldd_array_gen_ok
    and $0x00ffffff, %edx
    cmp $0x00fffffe, %edx
    jae .Lslow_dd_array
    inc %edx
    movl $0, 8(%r11)
.Ldd_array_gen_ok:
    and $0x00ffffff, %edx
    or $0x80000000, %edx
    mov %edx, 4(%r11)
    cmp $64, %eax
    jae .Ldd_array_small
    mov %eax, %edx
    shl $10, %edx
    lea 16896(%r10,%rdx), %rcx
    mov %rcx, 16(%r11)
    movl $256, 12(%r11)
    jmp .Ldd_array_done
.Ldd_array_small:
    lea -64(%rax), %edx
    shl $7, %edx
    lea 82432(%r10,%rdx), %rcx
    mov %rcx, 16(%r11)
    movl $32, 12(%r11)
.Ldd_array_done:
    movl $0, (%r11)
    lea 1(%rax), %ecx
    mov %ecx, (%r10)
    ret
slow_tail dd_array

.p2align 4
fast_entry ds_compiler_append_zeros
    slot .Lslow_ds_compiler_append_zeros
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_append_zeros
    test %esi, %esi
    jz .Lappend_zeros_done
    mov (%r10), %eax
    mov %eax, %ecx
    add %esi, %ecx
    jc .Lslow_ds_compiler_append_zeros
    cmp 12(%r10), %ecx
    ja .Lslow_ds_compiler_append_zeros
    mov %ecx, (%r10)
    mov 16(%r10), %rdi
    lea (%rdi,%rax,4), %rdi
    mov %esi, %ecx
    xor %eax, %eax
    rep stosl
    ret
.Lappend_zeros_done:
    xor %eax, %eax
    ret
slow_tail ds_compiler_append_zeros

.p2align 4
fast_entry ds_compiler_copy_words
    cmpl $-1, %edi
    jne .Lslow_ds_compiler_copy_words
    cmpl $-1, %edx
    jne .Lslow_ds_compiler_copy_words
    context .Lslow_ds_compiler_copy_words
    mov %rdi, %rax
    shr $32, %rax
    movzbl %al, %r11d
    shl $5, %r11d
    xor $-1, %eax
    jz .Lslow_ds_compiler_copy_words
    lea 512(%r10,%r11), %r9
    cmp %eax, 8(%r9)
    jne .Lslow_ds_compiler_copy_words
    mov %rdx, %rax
    shr $32, %rax
    movzbl %al, %r11d
    shl $5, %r11d
    xor $-1, %eax
    jz .Lslow_ds_compiler_copy_words
    lea 512(%r10,%r11), %r10
    cmp %eax, 8(%r10)
    jne .Lslow_ds_compiler_copy_words
    cmp %r9, %r10
    je .Lslow_ds_compiler_copy_words
    testl $0x20000000, 4(%r9)
    jnz .Lslow_ds_compiler_copy_words
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_copy_words
    mov (%r9), %r11d
    cmp %r11d, %esi
    ja .Lslow_ds_compiler_copy_words
    mov %esi, %eax
    add %r8d, %eax
    jc .Lslow_ds_compiler_copy_words
    cmp 12(%r9), %eax
    ja .Lslow_ds_compiler_copy_words
    cmp %r11d, %eax
    cmovb %r11d, %eax
    mov (%r10), %r11d
    cmp %r11d, %ecx
    ja .Lslow_ds_compiler_copy_words
    sub %ecx, %r11d
    cmp %r11d, %r8d
    ja .Lslow_ds_compiler_copy_words
    mov %eax, (%r9)
    test %r8d, %r8d
    jz .Lcopy_words_done
    mov %esi, %esi
    mov %ecx, %ecx
    mov 16(%r9), %rdi
    lea (%rdi,%rsi,4), %rdi
    mov 16(%r10), %rsi
    lea (%rsi,%rcx,4), %rsi
    mov %r8d, %ecx
    rep movsl
.Lcopy_words_done:
    xor %eax, %eax
    ret
slow_tail ds_compiler_copy_words

.p2align 4
fast_entry dd_recur_enter
    context .Lslow_dd_recur_enter
    mov 8(%r10), %eax
    cmp $256, %eax
    jae .Lslow_dd_recur_enter
    inc %eax
    mov %eax, 8(%r10)
    ret
slow_tail dd_recur_enter

.p2align 4
fast_entry dd_recur_leave
    context .Lslow_dd_recur_leave
    mov 8(%r10), %eax
    test %eax, %eax
    je .Lslow_dd_recur_leave
    dec %eax
    mov %eax, 8(%r10)
    ret
slow_tail dd_recur_leave

.p2align 4
fast_entry dd_enter
    context .Lslow_dd_enter
    mov 12(%r10), %eax
    cmp $32, %eax
    jae .Lslow_dd_enter
    test %edi, %edi
    setne 64(%r10,%rax)
    inc %eax
    mov %eax, 12(%r10)
    xor %eax, %eax
    ret
slow_tail dd_enter

.p2align 4
fast_entry dd_leave
    context .Lslow_dd_leave
    mov 12(%r10), %eax
    test %eax, %eax
    je .Lslow_dd_leave
    dec %eax
    mov %eax, 12(%r10)
    movb $0, 64(%r10,%rax)
    xor %eax, %eax
    ret
slow_tail dd_leave

.p2align 4
fast_entry dd_mark
    mov %rsp, %rax
    and $15, %eax
    cmp $8, %eax
    jne .Lslow_dd_mark
    context .Lslow_dd_mark
    mov (%r10), %eax
    ret
slow_tail dd_mark

.p2align 4
fast_entry dd_mark_impl
    context .Lslow_dd_mark_impl
    mov (%r10), %eax
    ret
slow_tail dd_mark_impl

.p2align 4
fast_entry dd_restore
    context .Lslow_dd_restore
    mov (%r10), %eax
    cmp %eax, %edi
    ja .Lslow_dd_restore
    je .Lrestore_done
    mov %eax, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r11
    /* Release inline slots here; the Dew path releases mapped slots. */
.Lrestore_inline:
    sub $32, %r11
    cmpq $0, 24(%r11)
    jne .Lslow_dd_restore
    dec %eax
    movl $0, 8(%r11)
    mov %eax, (%r10)
    cmp %eax, %edi
    jne .Lrestore_inline
.Lrestore_done:
    xor %eax, %eax
    ret
slow_tail dd_restore

.p2align 4
fast_entry ds_compiler_append_tape_row
    slot .Lslow_ds_compiler_append_tape_row
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_append_tape_row
    mov (%r10), %eax
    mov %eax, %r9d
    add $7, %r9d
    jc .Lslow_ds_compiler_append_tape_row
    cmp 12(%r10), %r9d
    ja .Lslow_ds_compiler_append_tape_row
    mov 16(%r10), %r11
    lea (%r11,%rax,4), %r11
    mov %rsi, (%r11)
    mov %rdx, 8(%r11)
    mov %rcx, 16(%r11)
    mov %r8d, 24(%r11)
    mov %r9d, (%r10)
    ret
slow_tail ds_compiler_append_tape_row

.p2align 4
fast_entry ds_compiler_append_tape_item
    slot .Lslow_ds_compiler_append_tape_item
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_append_tape_item
    mov (%r10), %eax
    test $7, %eax
    jnz .Lslow_ds_compiler_append_tape_item
    mov %eax, %r9d
    add $8, %r9d
    jc .Lslow_ds_compiler_append_tape_item
    cmp 12(%r10), %r9d
    ja .Lslow_ds_compiler_append_tape_item
    mov 16(%r10), %r11
    lea (%r11,%rax,4), %r11
    mov %rsi, (%r11)
    mov %rdx, 8(%r11)
    mov %rcx, 16(%r11)
    mov %r8, 24(%r11)
    mov %r9d, (%r10)
    shr $3, %eax
    ret
slow_tail ds_compiler_append_tape_item

.p2align 4
fast_entry ds_compiler_unalias_item
    slot .Lslow_ds_compiler_unalias_item
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_unalias_item
    mov (%r10), %ecx
    test $7, %ecx
    jnz .Lslow_ds_compiler_unalias_item
    shr $3, %ecx
    mov 16(%r10), %r8
    mov %esi, %eax
    cmp %ecx, %eax
    jae .Lslow_ds_compiler_unalias_item
    cmp $1, %eax
    jbe .Lunai_done
    mov %rax, %r9
    shl $5, %r9
    mov (%r8,%r9), %edx
    cmp $51, %edx
    ja .Lunai_done
    movabs $0x0008000000000018, %r10
    bt %rdx, %r10
    jc .Lunai_enter
    ret
.Lunai_enter:
    mov %ecx, %r11d
.Lunai_loop:
    cmp $3, %edx
    je .Lunai_alias
    cmp $51, %edx
    je .Lunai_alias
    cmp $4, %edx
    jne .Lunai_done
    mov 20(%r8,%r9), %edx
    test %edx, %edx
    jns .Lunai_done
    cmp $0xc0000000, %edx
    jae .Lunai_done
    mov 28(%r8,%r9), %r10d
    sub $32, %r10d
    cmp $16, %r10d
    jbe .Lunai_done
    sub $1, %r11d
    jb .Lslow_ds_compiler_unalias_item
    and $0x7fffffff, %edx
    mov %edx, %eax
    jmp .Lunai_next
.Lunai_alias:
    sub $1, %r11d
    jb .Lslow_ds_compiler_unalias_item
    mov 4(%r8,%r9), %eax
.Lunai_next:
    cmp %ecx, %eax
    jae .Lslow_ds_compiler_unalias_item
    cmp $1, %eax
    jbe .Lunai_done
    mov %rax, %r9
    shl $5, %r9
    mov (%r8,%r9), %edx
    jmp .Lunai_loop
.Lunai_done:
    ret
slow_tail ds_compiler_unalias_item

.p2align 4
fast_entry ds_compiler_item_mask
    slot .Lslow_ds_compiler_item_mask
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_item_mask
    mov (%r10), %r9d
    test $7, %r9d
    jnz .Lslow_ds_compiler_item_mask
    shr $3, %r9d
    cmp %r9d, %esi
    ja .Lslow_ds_compiler_item_mask
    mov 16(%r10), %r10
    mov %esi, %esi
    mov %r9d, %r9d
    shl $5, %r9
    shl $5, %rsi
    add %r10, %r9
    add %rsi, %r10
    xor %eax, %eax
    cmp %r9, %r10
    jae .Lim_done
    mov $1, %r11d
    test %rcx, %rcx
    jnz .Lim_loop
    cmp $128, %r8d
    jb .Lim_loop
    /* Branchless high==0, above>=128 fast path (~99% of all calls). */
    xor %edi, %edi
    lea 1024(%r10), %rcx
    cmp $-1, %r8d
    je .Lim_lo_dispatch
    cmp %r9, %rcx
    ja .Lim_lo_tail
    xor %r9d, %r9d
    test %rdx, %rdx
    jz .Lim_ab_full
    jmp .Lim_hi0_full
.Lim_lo_dispatch:
    test %rdx, %rdx
    jz .Lim_done
    lea -1(%rdx), %rsi
    test %rdx, %rsi
    jz .Lim_sb_dispatch
    cmp %r9, %rcx
    ja .Lim_lo_tail_only
    xor %r9d, %r9d
    jmp .Lim_lo_full
.Lim_sb_dispatch:
    bsf %rdx, %rdx
    cmp %r9, %rcx
    ja .Lim_sb_tail
    xor %r9d, %r9d
.p2align 4
.Lim_sb_full:
    xor %ecx, %ecx
    cmp %edx, (%r10)
    cmove %r11d, %ecx
    or %ecx, %eax
    xor %ecx, %ecx
    cmp %edx, 32(%r10)
    cmove %r11d, %ecx
    or %ecx, %r9d
    shl $2, %r11d
    xor %ecx, %ecx
    cmp %edx, 64(%r10)
    cmove %r11d, %ecx
    or %ecx, %eax
    xor %ecx, %ecx
    cmp %edx, 96(%r10)
    cmove %r11d, %ecx
    or %ecx, %r9d
    add $128, %r10
    shl $2, %r11d
    jnz .Lim_sb_full
    add %r9d, %r9d
    or %r9d, %eax
    ret
.p2align 4
.Lim_sb_tail:
    xor %ecx, %ecx
    cmp %edx, (%r10)
    cmove %r11d, %ecx
    or %ecx, %eax
    add $32, %r10
    add %r11d, %r11d
    jz .Lim_done
    cmp %r9, %r10
    jb .Lim_sb_tail
    ret
.p2align 4
.Lim_ab_full:
    xor %ecx, %ecx
    cmp %r8d, (%r10)
    cmovae %r11d, %ecx
    or %ecx, %eax
    xor %ecx, %ecx
    cmp %r8d, 32(%r10)
    cmovae %r11d, %ecx
    or %ecx, %r9d
    shl $2, %r11d
    xor %ecx, %ecx
    cmp %r8d, 64(%r10)
    cmovae %r11d, %ecx
    or %ecx, %eax
    xor %ecx, %ecx
    cmp %r8d, 96(%r10)
    cmovae %r11d, %ecx
    or %ecx, %r9d
    add $128, %r10
    shl $2, %r11d
    jnz .Lim_ab_full
    add %r9d, %r9d
    or %r9d, %eax
    ret
.p2align 4
.Lim_lo_tail_only:
    mov (%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    or %ecx, %eax
    add $32, %r10
    add %r11d, %r11d
    jz .Lim_done
    cmp %r9, %r10
    jb .Lim_lo_tail_only
    ret
.p2align 4
.Lim_lo_full:
    mov (%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    or %ecx, %eax
    mov 32(%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    or %ecx, %r9d
    shl $2, %r11d
    mov 64(%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    or %ecx, %eax
    mov 96(%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    or %ecx, %r9d
    add $128, %r10
    shl $2, %r11d
    jnz .Lim_lo_full
    add %r9d, %r9d
    or %r9d, %eax
    ret
.p2align 4
.Lim_hi0_full:
    mov (%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    cmp %r8d, %esi
    cmovae %r11d, %ecx
    or %ecx, %eax
    mov 32(%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    cmp %r8d, %esi
    cmovae %r11d, %ecx
    or %ecx, %r9d
    shl $2, %r11d
    mov 64(%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    cmp %r8d, %esi
    cmovae %r11d, %ecx
    or %ecx, %eax
    mov 96(%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    cmp %r8d, %esi
    cmovae %r11d, %ecx
    or %ecx, %r9d
    add $128, %r10
    shl $2, %r11d
    jnz .Lim_hi0_full
    add %r9d, %r9d
    or %r9d, %eax
    ret
.p2align 4
.Lim_lo_tail:
    mov (%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    cmp %r8d, %esi
    cmovae %r11d, %ecx
    or %ecx, %eax
    add $32, %r10
    add %r11d, %r11d
    jz .Lim_done
    cmp %r9, %r10
    jb .Lim_lo_tail
    ret
.p2align 4
.Lim_loop:
    mov (%r10), %esi
    cmp $64, %esi
    jae .Lim_ge64
    bt %rsi, %rdx
    jnc .Lim_next
    or %r11d, %eax
    jmp .Lim_next
.Lim_ge64:
    cmp $128, %esi
    jae .Lim_ge128
    bt %rsi, %rcx
    jnc .Lim_next
    or %r11d, %eax
    jmp .Lim_next
.Lim_ge128:
    cmp $-1, %r8d
    je .Lim_next
    cmp %r8d, %esi
    jb .Lim_next
    or %r11d, %eax
.Lim_next:
    add $32, %r10
    add %r11d, %r11d
    jz .Lim_done
    cmp %r9, %r10
    jb .Lim_loop
.Lim_done:
    ret
slow_tail ds_compiler_item_mask

.p2align 4
fast_entry ds_compiler_append_code
    slot .Lslow_ds_compiler_append_code
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_append_code
    lea -1(%rdx), %eax
    cmp $3, %eax
    ja .Lslow_ds_compiler_append_code
    cmpl $2, (%r10)
    jb .Lslow_ds_compiler_append_code
    mov 16(%r10), %r8
    mov (%r8), %eax
    mov %eax, %r9d
    add %edx, %r9d
    jc .Lslow_ds_compiler_append_code
    /* Packed length is two header words plus ceil(byte count / 4). */
    lea 3(%rax), %rcx
    shr $2, %rcx
    add $2, %ecx
    cmp (%r10), %ecx
    jne .Lslow_ds_compiler_append_code
    mov %r9d, %r11d
    shr $2, %r11d
    test $3, %r9b
    jz .Lappend_count
    inc %r11d
.Lappend_count:
    add $2, %r11d
    cmp 12(%r10), %r11d
    ja .Lslow_ds_compiler_append_code
    /* Keep only count bytes. x86 masks the shift to five bits, so a
       four-byte append shifts by zero and keeps the entire payload. */
    lea (,%rdx,8), %ecx
    neg %ecx
    mov $-1, %edi
    shr %cl, %edi
    and %edi, %esi
    mov %eax, %ecx
    shr $2, %ecx
    lea 8(%r8,%rcx,4), %rcx
    mov %rcx, %rdx
    mov %eax, %ecx
    and $3, %ecx
    shl $3, %ecx
    jnz .Lappend_unaligned
    mov %esi, (%rdx)
    jmp .Lappend_commit
.Lappend_unaligned:
    mov %esi, %edi
    shl %cl, %edi
    or %edi, (%rdx)
    cmp %r11d, (%r10)
    je .Lappend_commit
    neg %ecx
    shr %cl, %esi
    mov %esi, 4(%rdx)
.Lappend_commit:
    mov %r9d, (%r8)
    mov %r11d, (%r10)
    ret
slow_tail ds_compiler_append_code

/* rcx receives the most recently used source window descriptor. */
.macro scanner_window
    lea dh_options(%rip), %rcx
    mov 128(%rcx), %eax
    shl $4, %eax
    lea 96(%rcx,%rax), %rcx
.endm

.p2align 4
fast_entry dh_source_byte
    scanner_window
    mov %edi, %eax
    sub (%rcx), %eax
    cmp 4(%rcx), %eax
    jae .Lslow_dh_source_byte
    mov 8(%rcx), %rcx
    movzbl (%rcx,%rax), %eax
    ret
slow_tail dh_source_byte

/* Compute the readable span in the current window. r8 is the window's
 * base address biased by its source offset, and r9d is its clipped end. */
.macro scanner_span slow
    cmp %esi, %edi
    jae \slow
    scanner_window
    mov (%rcx), %eax
    mov %edi, %r9d
    sub %eax, %r9d
    cmp 4(%rcx), %r9d
    jae \slow
    mov 8(%rcx), %r8
    sub %rax, %r8
    add 4(%rcx), %eax
    cmp %esi, %eax
    cmova %esi, %eax
    mov %eax, %r9d
    mov %edi, %edi
.endm

/* Both scans accept ASCII digits and underscores. Identifier scans also
 * accept either case of ASCII letters. */
.macro word_scanner name, letters
    .p2align 4
    fast_entry \name
    scanner_span .Lslow_\name
.Lscan_\name:
    movzbl (%r8,%rdi), %eax
    lea -48(%rax), %ecx
    cmp $9, %ecx
    jbe .Lnext_\name
    cmp $95, %eax
    je .Lnext_\name
.if \letters
    or $32, %eax
    sub $97, %eax
    cmp $25, %eax
    jbe .Lnext_\name
.endif
    mov %edi, %eax
    ret
.Lnext_\name:
    inc %edi
    cmp %r9d, %edi
    jb .Lscan_\name
    cmp %esi, %edi
    jne .Lslow_\name
    mov %edi, %eax
    ret
    slow_tail \name
.endm

word_scanner dh_source_digit_end, 0
word_scanner dh_source_word_end, 1

.p2align 4
fast_entry dh_source_layout_end
    scanner_span .Lslow_dh_source_layout_end
    movabs $((1<<9)|(1<<10)|(1<<13)|(1<<32)), %r10
.Lscan_layout:
    movzbl (%r8,%rdi), %eax
    cmp $32, %eax
    ja .Llayout_nonspace
    bt %rax, %r10
    jnc .Llayout_end
    inc %edi
    cmp %r9d, %edi
    jb .Lscan_layout
    cmp %esi, %edi
    jne .Lslow_dh_source_layout_end
    jmp .Llayout_end
.Llayout_nonspace:
    cmp $47, %eax
    je .Lslow_dh_source_layout_end
.Llayout_end:
    mov %edi, %eax
    ret
slow_tail dh_source_layout_end

.p2align 4
fast_entry dh_source_scan_token
    scanner_span .Lslow_dh_source_scan_token
    movabs $((1<<9)|(1<<10)|(1<<13)|(1<<32)), %r10
.Ltok_ws:
    movzbl (%r8,%rdi), %eax
    cmp $32, %eax
    ja .Ltok_start
    bt %rax, %r10
    jnc .Ltok_start
    inc %edi
    cmp %r9d, %edi
    jb .Ltok_ws
    jmp .Lslow_dh_source_scan_token
.Ltok_start:
    cmp $47, %eax
    je .Lslow_dh_source_scan_token
    mov %edi, %r11d
    inc %edi
    /* Check identifier start: [A-Za-z_] */
    mov %eax, %ecx
    or $32, %ecx
    sub $97, %ecx
    cmp $25, %ecx
    jbe .Ltok_ident_check
    cmp $95, %eax
    je .Ltok_ident
    /* Check digit: [0-9] */
    lea -48(%rax), %ecx
    cmp $9, %ecx
    jbe .Ltok_num
    /* Reject quotes and '#' */
    cmp $39, %eax
    je .Lslow_dh_source_scan_token
    cmp $34, %eax
    je .Lslow_dh_source_scan_token
    cmp $35, %eax
    je .Lslow_dh_source_scan_token
    cmp $124, %eax
    je .Ltok_pair
    cmp $64, %eax
    jae .Ltok_done
    movabs $((1<<33)|(1<<38)|(1<<42)|(1<<45)|(1<<46)|(1<<58)|(1<<60)|(1<<61)|(1<<62)), %r10
    bt %rax, %r10
    jnc .Ltok_done
.Ltok_pair:
    cmp %r9d, %edi
    jae .Ltok_pair_end
    movzbl (%r8,%rdi), %ecx
    cmp $46, %eax
    je .Ltok_dot
    cmp $61, %eax
    je .Ltok_eq
    cmp $45, %eax
    je .Ltok_minus
    cmp $33, %eax
    je .Ltok_bang
    cmp $60, %eax
    je .Ltok_angle
    cmp $62, %eax
    je .Ltok_angle
    /* ':', '&', '|', '*' pair with themselves */
    cmp %eax, %ecx
    jne .Ltok_done
    inc %edi
    jmp .Ltok_done
.Ltok_dot:
    cmp $46, %ecx
    je .Lslow_dh_source_scan_token
    jmp .Ltok_done
.Ltok_eq:
    cmp $61, %ecx
    je .Ltok_pair_inc
    cmp $62, %ecx
    je .Ltok_pair_inc
    jmp .Ltok_done
.Ltok_minus:
    cmp $62, %ecx
    je .Ltok_pair_inc
    jmp .Ltok_done
.Ltok_bang:
    cmp $61, %ecx
    je .Ltok_pair_inc
    jmp .Ltok_done
.Ltok_angle:
    cmp %eax, %ecx
    je .Ltok_pair_inc
    cmp $61, %ecx
    je .Ltok_pair_inc
    jmp .Ltok_done
.Ltok_pair_inc:
    inc %edi
    jmp .Ltok_done
.Ltok_pair_end:
    cmp %esi, %edi
    jne .Lslow_dh_source_scan_token
    jmp .Ltok_done
.Ltok_ident_check:
    /* Reject b", b', w", and f" prefixed literals */
    cmp $98, %eax
    je .Ltok_b
    cmp $119, %eax
    je .Ltok_bw
    cmp $102, %eax
    jne .Ltok_ident
.Ltok_bw:
    cmp %r9d, %edi
    jae .Ltok_bw_end
    cmpb $34, (%r8,%rdi)
    je .Lslow_dh_source_scan_token
    jmp .Ltok_ident
.Ltok_b:
    cmp %r9d, %edi
    jae .Ltok_bw_end
    movzbl (%r8,%rdi), %ecx
    cmp $34, %ecx
    je .Lslow_dh_source_scan_token
    cmp $39, %ecx
    je .Lslow_dh_source_scan_token
    jmp .Ltok_ident
.Ltok_bw_end:
    cmp %esi, %edi
    jne .Lslow_dh_source_scan_token
    jmp .Ltok_done
.Ltok_ident:
    cmp %r9d, %edi
    jae .Ltok_id_end
    movzbl (%r8,%rdi), %ecx
    lea -48(%rcx), %edx
    cmp $9, %edx
    jbe .Ltok_id_next
    cmp $95, %ecx
    je .Ltok_id_next
    or $32, %ecx
    sub $97, %ecx
    cmp $25, %ecx
    jbe .Ltok_id_next
    jmp .Ltok_done
.Ltok_id_next:
    inc %edi
    jmp .Ltok_ident
.Ltok_id_end:
    cmp %esi, %edi
    jne .Lslow_dh_source_scan_token
    jmp .Ltok_done
.Ltok_num:
    cmp %r9d, %edi
    jae .Ltok_num_end
    movzbl (%r8,%rdi), %ecx
    lea -48(%rcx), %edx
    cmp $9, %edx
    jbe .Ltok_num_next
    cmp $117, %ecx
    je .Ltok_id_next
    cmp $105, %ecx
    je .Ltok_id_next
    cmp $46, %ecx
    je .Lslow_dh_source_scan_token
    cmp $95, %ecx
    je .Lslow_dh_source_scan_token
    or $32, %ecx
    sub $97, %ecx
    cmp $25, %ecx
    jbe .Lslow_dh_source_scan_token
    jmp .Ltok_done
.Ltok_num_next:
    inc %edi
    jmp .Ltok_num
.Ltok_num_end:
    cmp %esi, %edi
    jne .Lslow_dh_source_scan_token
.Ltok_done:
    shl $32, %rdi
    mov %r11d, %eax
    or %rdi, %rax
    ret
.Lslow_dh_source_scan_token:
    mov $0xffffffff, %eax
    ret
    .size __wrap_dh_source_scan_token, .-__wrap_dh_source_scan_token

.p2align 4
/* Read a full word only inside the active scanner window. The shift pair
 * discards all bytes after the token, including its delimiter. */
fast_entry dh_source_short_key
    mov %esi, %edx
    sub %edi, %edx
    jbe .Lshort_key_zero
    cmp $8, %edx
    ja .Lshort_key_zero
    scanner_window
    mov %edi, %r8d
    sub (%rcx), %r8d
    jb .Lslow_dh_source_short_key
    mov 4(%rcx), %eax
    sub %r8d, %eax
    jb .Lslow_dh_source_short_key
    cmp $8, %eax
    jb .Lslow_dh_source_short_key
    mov 8(%rcx), %rcx
    mov (%rcx,%r8), %rax
    mov %edx, %ecx
    neg %ecx
    shl $3, %ecx
    shl %cl, %rax
    shr %cl, %rax
    ret
.Lshort_key_zero:
    xor %eax, %eax
    ret
.Lslow_dh_source_short_key:
    jmp dh_source_short_key_portable
    .size __wrap_dh_source_short_key, .-__wrap_dh_source_short_key

.p2align 4
fast_entry dh_source_name_hash64
    cmp %esi, %edi
    jae .Lhash64_empty
    scanner_span .Lslow_dh_source_name_hash64
    cmp %esi, %r9d
    jb .Lslow_dh_source_name_hash64
    movabs $0xcbf29ce484222325, %rax
    movabs $0x00000100000001b3, %r10
.Lhash64_loop:
    movzbl (%r8,%rdi), %ecx
    xor %rcx, %rax
    imul %r10, %rax
    inc %edi
    cmp %esi, %edi
    jb .Lhash64_loop
    ret
.Lhash64_empty:
    movabs $0xcbf29ce484222325, %rax
    ret
slow_tail dh_source_name_hash64

.p2align 4
fast_entry dh_source_brace_special
    scanner_span .Lslow_dh_source_brace_special
    mov %r9d, %r10d
    sub %edi, %r10d
    jbe .Lslow_dh_source_brace_special
    cmp $16, %r10d
    jb .Lbrace_loop
    /* Baseline SSE2 scan over complete 16-byte chunks inside [edi, r9d).
     * Never reads past the clipped window end r9d; scalar tail handles < 16 B. */
    lea -16(%r9), %r10d
    lea .Lbrace_needles(%rip), %rcx
    movdqu (%rcx), %xmm3
    movdqu 16(%rcx), %xmm4
    movdqu 32(%rcx), %xmm5
    movdqu 48(%rcx), %xmm6
    movdqu 64(%rcx), %xmm7
.p2align 4
.Lbrace_vec:
    movdqu (%r8,%rdi), %xmm0
    movdqa %xmm0, %xmm1
    movdqa %xmm0, %xmm2
    pcmpeqb %xmm3, %xmm1
    pcmpeqb %xmm4, %xmm2
    por %xmm2, %xmm1
    movdqa %xmm0, %xmm2
    pcmpeqb %xmm5, %xmm2
    por %xmm2, %xmm1
    movdqa %xmm0, %xmm2
    pcmpeqb %xmm6, %xmm2
    pcmpeqb %xmm7, %xmm0
    por %xmm0, %xmm2
    por %xmm2, %xmm1
    pmovmskb %xmm1, %eax
    test %eax, %eax
    jnz .Lbrace_vec_hit
    add $16, %edi
    cmp %r10d, %edi
    jbe .Lbrace_vec
    cmp %r9d, %edi
    jae .Lbrace_end
.Lbrace_loop:
    movzbl (%r8,%rdi), %eax
    cmp $123, %eax
    je .Lbrace_found
    cmp $125, %eax
    je .Lbrace_found
    cmp $34, %eax
    je .Lbrace_found
    cmp $47, %eax
    je .Lbrace_found
    cmp $39, %eax
    je .Lbrace_found
    inc %edi
    cmp %r9d, %edi
    jb .Lbrace_loop
.Lbrace_end:
    cmp %esi, %edi
    jb .Lslow_dh_source_brace_special
.Lbrace_found:
    mov %edi, %eax
    ret
.Lbrace_vec_hit:
    bsf %eax, %eax
    add %edi, %eax
    ret
slow_tail dh_source_brace_special

.p2align 4
fast_entry ds_compiler_row_mask
    slot .Lslow_ds_compiler_row_mask
    testl $0x20000000, 4(%r10)
    jnz .Lslow_ds_compiler_row_mask
    mov (%r10), %r9d
    cmp %r9d, %esi
    ja .Lslow_ds_compiler_row_mask
    mov 16(%r10), %r10
    mov %esi, %esi
    mov %r9d, %r9d
    lea (%r10,%r9,4), %r9
    lea (%r10,%rsi,4), %r10
    xor %eax, %eax
    cmp %r9, %r10
    jae .Lrm_done
    mov $1, %r11d
    test %rcx, %rcx
    jnz .Lrm_loop
    cmp $128, %r8d
    jb .Lrm_loop
    /* Branchless high==0, above>=128 fast path (~99% of all calls). */
    xor %edi, %edi
    lea 896(%r10), %rcx
    cmp $-1, %r8d
    je .Lrm_lo_dispatch
    cmp %r9, %rcx
    ja .Lrm_lo_tail
    jmp .Lrm_hi0_full
.Lrm_lo_dispatch:
    cmp %r9, %rcx
    jbe .Lrm_lo_full
.p2align 4
.Lrm_lo_tail_only:
    mov (%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    or %ecx, %eax
    add $28, %r10
    add %r11d, %r11d
    jz .Lrm_done
    cmp %r9, %r10
    jb .Lrm_lo_tail_only
    ret
.p2align 4
.Lrm_lo_full:
    mov (%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    or %ecx, %eax
    add %r11d, %r11d
    mov 28(%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    or %ecx, %eax
    add $56, %r10
    add %r11d, %r11d
    jnz .Lrm_lo_full
    ret
.p2align 4
.Lrm_hi0_full:
    mov (%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    cmp %r8d, %esi
    cmovae %r11d, %ecx
    or %ecx, %eax
    add %r11d, %r11d
    mov 28(%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    cmp %r8d, %esi
    cmovae %r11d, %ecx
    or %ecx, %eax
    add $56, %r10
    add %r11d, %r11d
    jnz .Lrm_hi0_full
    ret
.p2align 4
.Lrm_lo_tail:
    mov (%r10), %esi
    xor %ecx, %ecx
    bt %rsi, %rdx
    cmovc %r11d, %ecx
    cmp $64, %esi
    cmovae %edi, %ecx
    cmp %r8d, %esi
    cmovae %r11d, %ecx
    or %ecx, %eax
    add $28, %r10
    add %r11d, %r11d
    jz .Lrm_done
    cmp %r9, %r10
    jb .Lrm_lo_tail
    ret
.p2align 4
.Lrm_loop:
    mov (%r10), %esi
    cmp $64, %esi
    jae .Lrm_ge64
    bt %rsi, %rdx
    jnc .Lrm_next
    or %r11d, %eax
    jmp .Lrm_next
.Lrm_ge64:
    cmp $128, %esi
    jae .Lrm_ge128
    bt %rsi, %rcx
    jnc .Lrm_next
    or %r11d, %eax
    jmp .Lrm_next
.Lrm_ge128:
    cmp $-1, %r8d
    je .Lrm_next
    cmp %r8d, %esi
    jb .Lrm_next
    or %r11d, %eax
.Lrm_next:
    add $28, %r10
    add %r11d, %r11d
    jz .Lrm_done
    cmp %r9, %r10
    jb .Lrm_loop
.Lrm_done:
    ret
slow_tail ds_compiler_row_mask

/* =========================================================================
 * Fast x86-64 compiler tape codec (__wrap_ds_compiler_load_tape / save_tape).
 * Bit-for-bit identical to runtime/driver/tape.dew. Falls back to __real_*
 * on slot growth, invalid handles, or malformed inputs (preserving traps).
 * ========================================================================= */
.equ TAPE_STRIDE_WORDS, 7
.equ TAPE_ROW_BYTES, 28
.equ TAPE_DIV7_MAGIC, 613566757
.equ TAPE_DELTA_S16_BIAS, 32768
.equ TAPE_TY_U32, 1
.equ TAPE_TY_BOOL, 5
.equ TAPE_OP_CONST, 0
.equ TAPE_OP_ALIAS, 3
.equ TAPE_OP_CALL, 4
.equ TAPE_OP_ARG_LINK, 5
.equ TAPE_OP_BLOCK, 21
.equ TAPE_OP_BRANCH, 22
.equ TAPE_OP_EDGE, 23
.equ TAPE_OP_PHI, 24
.equ TAPE_OP_NOP, 27
.equ TAPE_OP_RUNTIME_CALL, 28
.equ TAPE_OP_EDGE_MOVE, 36
.equ TAPE_OP_MUTABLE_PHI, 38
.equ TAPE_OP_RETURN_VOID, 46
.equ TAPE_OP_TOMBSTONE, 59
.equ TAPE_OP_ADD_U32, 106

.equ TAG_DELTA_BIN_U32, 131
.equ TAG_DELTA_BIN_BOOL, 135
.equ TAG_DELTA_BIN_TY, 139
.equ TAG_DELTA_BIN16_TY, 143
.equ TAG_DELTA_RT_PREV, 147
.equ TAG_DELTA_RT_NEAR, 151
.equ TAG_DELTA_CALL_PREV, 155
.equ TAG_DELTA_CALL_NONE, 159
.equ TAG_DELTA_CALL_NEAR, 163
.equ TAG_DELTA_BRANCH8, 167
.equ TAG_DELTA_BRANCH16, 171
.equ TAG_DELTA_EDGE_JMP, 175
.equ TAG_DELTA_EDGE_MV, 179
.equ TAG_DELTA_EDGE_PHI, 183
.equ TAG_DELTA_MOVE, 187
.equ TAG_DELTA_PHI, 191
.equ TAG_DELTA_ARG16, 195
.equ TAG_CONST_BYTE, 199
.equ TAG_CONST_U16, 203
.equ TAG_CONST_ZERO_U32, 207
.equ TAG_CONST_ZERO_BOOL, 211
.equ TAG_DELTA_MPHI, 215
.equ TAG_ZERO_EDGE_MOVE, 219
.equ TAG_DELTA_ALIAS_U32, 223
.equ TAG_DELTA_ALIAS16_U32, 227
.equ TAG_DELTA_MOVE16, 231

/* -------------------------------------------------------------------------
 * ds_compiler_load_tape(cache: U64 %rdi, start: U32 %esi, tape: U64 %rdx) -> U64
 * ------------------------------------------------------------------------- */
.p2align 4
fast_entry ds_compiler_load_tape
    cmpl $-1, %edi
    jne .Lslow_ds_compiler_load_tape
    cmpl $-1, %edx
    jne .Lslow_ds_compiler_load_tape
    context .Lslow_ds_compiler_load_tape
    /* Resolve input slot (%rdi -> %r8) */
    mov %rdi, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $255, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r8
    not %eax
    test %eax, %eax
    jz .Lslow_ds_compiler_load_tape
    cmp %eax, 8(%r8)
    jne .Lslow_ds_compiler_load_tape
    /* Resolve output slot (%rdx -> %r9) */
    mov %rdx, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $255, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r9
    not %eax
    test %eax, %eax
    jz .Lslow_ds_compiler_load_tape
    cmp %eax, 8(%r9)
    jne .Lslow_ds_compiler_load_tape
    cmp %r8, %r9
    je .Lslow_ds_compiler_load_tape
    testl $0x20000000, 4(%r8)
    jnz .Lslow_ds_compiler_load_tape
    testl $0x20000000, 4(%r9)
    jnz .Lslow_ds_compiler_load_tape
    /* Header bounds check */
    mov (%r8), %eax
    mov %esi, %esi
    cmp %eax, %esi
    ja .Lslow_ds_compiler_load_tape
    sub %esi, %eax
    cmp $3, %eax
    jb .Lslow_ds_compiler_load_tape
    mov 16(%r8), %rcx
    lea (%rcx,%rsi,4), %rcx
    mov 4(%rcx), %r10d            /* count */
    mov 8(%rcx), %r8d             /* bytes */
    test %r10d, %r10d
    jz .Lslow_ds_compiler_load_tape
    /* words = 3 + ((bytes + 3) >> 2) */
    lea 3(%r8), %r11
    shr $2, %r11
    add $3, %r11
    cmp %rax, %r11
    ja .Lslow_ds_compiler_load_tape
    /* Verify count % 7 == 0 and count / 7 <= bytes * 85 */
    mov %r10d, %eax
    imul $TAPE_DIV7_MAGIC, %rax, %rax
    shr $32, %rax
    lea (%rax,%rax,8), %r11
    sub %rax, %r11
    sub %rax, %r11                /* r11 = q * 7 */
    cmp %r10, %r11
    jne .Lslow_ds_compiler_load_tape
    imul $85, %r8, %r11
    cmp %r11, %rax
    ja .Lslow_ds_compiler_load_tape
    /* Verify output new_pos does not overflow U32 */
    mov (%r9), %eax               /* position */
    mov %eax, %r11d
    add %r10d, %r11d              /* new_pos */
    jc .Lslow_ds_compiler_load_tape
    /* Recompute words and build return value = result | ((start + words) << 32) */
    lea 3(%r8), %r11
    shr $2, %r11
    add $3, %r11
    add %esi, %r11d
    shl $32, %r11
    mov (%rcx), %eax              /* result */
    or %rax, %r11                 /* r11 = final return value */

    /* Commit to fast path: save callee-saved regs + fallback args (16B aligned) */
    push %rbx
    push %rbp
    push %r12
    push %r13
    push %r14
    push %r15
    sub $56, %rsp
    mov %rdi, 0(%rsp)             /* orig cache */
    mov %rsi, 8(%rsp)             /* orig start */
    mov %rdx, 16(%rsp)            /* orig tape */
    mov %r9, 24(%rsp)             /* output slot */
    mov %r11, 32(%rsp)            /* return value */
    mov (%r9), %eax               /* position */
    lea (%rax,%r10), %edx         /* new_pos */
    mov %edx, 40(%rsp)
    mov %eax, 44(%rsp)            /* position */

    /* Setup pointers that survive ds_compiler_grow_slot (input != output) */
    lea 12(%rcx), %r13            /* data */
    lea (%r13,%r8), %r14          /* end */
    mov %r10d, %r12d              /* count (zero-extended) */

    /* Grow output slot if capacity < new_pos */
    cmp 12(%r9), %edx
    jbe .Lload_cap_ok
    mov %r9, %rdi
    mov %edx, %esi
    call ds_compiler_grow_slot
    mov 24(%rsp), %r9
    mov 44(%rsp), %eax
.Lload_cap_ok:
    /* Setup loop registers:
     *   %rbx  = dest
     *   %r12  = stop = dest + count * 4
     *   %r13  = data = header + 12
     *   %r14  = end  = data + bytes
     *   %r15d = row  (word offset, +7 per row)
     *   %ebp  = qrow (row index, +1 per row)
     *   %r8   = .Lload_jt base pointer (kept across loop)
     */
    mov 16(%r9), %rbx
    lea (%rbx,%rax,4), %rbx
    lea (%rbx,%r12,4), %r12
    xor %r15d, %r15d
    xor %ebp, %ebp
    lea .Lload_jt(%rip), %r8

.p2align 4
.Lload_loop:
    cmp %r12, %rbx
    jae .Lload_done
    cmp %r14, %r13
    je .Lload_abort
    movzbl (%r13), %eax
    inc %r13
    movslq (%r8,%rax,4), %rcx
    add %r8, %rcx
    jmp *%rcx

.Lload_next:
    add $TAPE_ROW_BYTES, %rbx
    add $TAPE_STRIDE_WORDS, %r15d
    inc %ebp
    cmp %r12, %rbx
    jb .Lload_loop

.Lload_done:
    cmp %r14, %r13
    jne .Lload_abort
    mov 24(%rsp), %r9
    mov 40(%rsp), %edx
    mov %edx, (%r9)
    mov 32(%rsp), %rax
    add $56, %rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbp
    pop %rbx
    ret

.Lload_abort:
    mov 0(%rsp), %rdi
    mov 8(%rsp), %rsi
    mov 16(%rsp), %rdx
    add $56, %rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbp
    pop %rbx
    jmp .Lslow_ds_compiler_load_tape

/* --- Load tag handlers --- */

/* low in 0..3 -> op in {2, 37, 39, 45}, rest 0 */
.Lload_meta:
    lea .Lload_meta_ops(%rip), %rcx
    movzbl (%rcx,%rax), %eax
    mov %eax, (%rbx)
    movq $0, 4(%rbx)
    movq $0, 12(%rbx)
    movq $0, 20(%rbx)
    jmp .Lload_next

/* low in {7,11,15,19,23,27,31,35,39} */
.Lload_fixed_ctrl:
    lea .Lload_ctrl_ops(%rip), %rcx
    shr $2, %eax                  /* 1..9 */
    movzbl -1(%rcx,%rax), %edx    /* op */
    movzbl 8(%rcx,%rax), %ecx     /* incoming */
    mov %edx, (%rbx)
    movq $0, 4(%rbx)
    mov %ecx, 12(%rbx)
    movq $0, 16(%rbx)
    movl $0, 24(%rbx)
    jmp .Lload_next

/* low in {43,47,51,55,59,63,67,71} or 127: OP_ARG_LINK */
.Lload_arg_nearby:
    cmp %r14, %r13
    je .Lload_abort
    movzbl (%r13), %ecx
    inc %r13
    mov %ecx, %edx
    and $3, %edx                  /* link */
    shr $2, %ecx                  /* gap */
    test %ecx, %ecx
    jz .Lload_abort
    cmp %r15d, %ecx
    ja .Lload_abort
    mov %r15d, %eax
    sub %ecx, %eax                /* value = row - gap */
    jmp .Lload_arg_link_next

.Lload_arg_short:
    sub $43, %eax
    shr $2, %eax                  /* kind = 0..7 */
    mov %eax, %edx
    and $3, %edx                  /* link */
    cmp $4, %eax
    jae .Lload_arg_lit
    cmp $7, %r15d
    jb .Lload_abort
    lea -7(%r15), %eax            /* value = row - 7 */
    jmp .Lload_arg_link_next
.Lload_arg_lit:
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $2, %rcx
    jb .Lload_abort
    movzwl (%r13), %eax
    add $2, %r13
.Lload_arg_link_next:
    test %edx, %edx
    jz .Lload_arg_zero_next
    cmp $3, %edx
    je .Lload_arg_u16_next
    imul $7, %edx, %edx
    add %r15d, %edx
    jmp .Lload_arg_store
.Lload_arg_zero_next:
    xor %edx, %edx
    jmp .Lload_arg_store
.Lload_arg_u16_next:
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $2, %rcx
    jb .Lload_abort
    movzwl (%r13), %edx
    add $2, %r13
.Lload_arg_store:
    movl $TAPE_OP_ARG_LINK, (%rbx)
    mov %eax, 4(%rbx)
    mov %edx, 8(%rbx)
    movq $0, 12(%rbx)
    movq $0, 20(%rbx)
    jmp .Lload_next

/* low in {75,79,...,111}: const U32 1..10 */
.Lload_const_small:
    sub $71, %eax
    shr $2, %eax                  /* 1..10 */
    movl $0, (%rbx)
    mov %eax, 4(%rbx)
    movq $0, 8(%rbx)
    movq $0, 16(%rbx)
    movl $TAPE_TY_U32, 24(%rbx)
    jmp .Lload_next

/* low == 115: OP_ALIAS near with arbitrary ty */
.Lload_alias_near:
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $2, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %edx
    add $2, %r13
    test %eax, %eax
    jz .Lload_abort
    cmp %r15d, %eax
    ja .Lload_abort
    mov %r15d, %ecx
    sub %eax, %ecx
    movl $TAPE_OP_ALIAS, (%rbx)
    mov %ecx, 4(%rbx)
    movq $0, 8(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

/* low == 119: op=106 U32 near */
.Lload_add_near:
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $2, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %edx
    add $2, %r13
    test %eax, %eax
    jz .Lload_abort
    cmp %r15d, %eax
    ja .Lload_abort
    test %edx, %edx
    jz .Lload_abort
    cmp %r15d, %edx
    ja .Lload_abort
    mov %r15d, %ecx
    sub %eax, %ecx
    mov %r15d, %eax
    sub %edx, %eax
    movl $TAPE_OP_ADD_U32, (%rbx)
    mov %ecx, 4(%rbx)
    mov %eax, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    movl $TAPE_TY_U32, 24(%rbx)
    jmp .Lload_next

/* low == 123: op=106 U32 u16 */
.Lload_add_u16:
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $4, %rcx
    jb .Lload_abort
    movzwl (%r13), %eax
    movzwl 2(%r13), %edx
    add $4, %r13
    movl $TAPE_OP_ADD_U32, (%rbx)
    mov %eax, 4(%rbx)
    mov %edx, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    movl $TAPE_TY_U32, 24(%rbx)
    jmp .Lload_next

/* --- Delta tags (low >= 128 && (low & 3) == 3, only when row != 0) --- */

.Lload_delta_bin_u32:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $3, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax           /* op */
    movzbl 1(%r13), %ecx          /* ql */
    movzbl 2(%r13), %edx          /* qr */
    add $3, %r13
    imul $7, %ecx, %ecx
    imul $7, %edx, %edx
    test %ecx, %ecx
    jz .Lload_abort
    cmp %r15d, %ecx
    ja .Lload_abort
    test %edx, %edx
    jz .Lload_abort
    cmp %r15d, %edx
    ja .Lload_abort
    mov %r15d, %esi
    sub %ecx, %esi
    mov %r15d, %edi
    sub %edx, %edi
    mov %eax, (%rbx)
    mov %esi, 4(%rbx)
    mov %edi, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    movl $TAPE_TY_U32, 24(%rbx)
    jmp .Lload_next

.Lload_delta_bin_bool:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $3, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %ecx
    movzbl 2(%r13), %edx
    add $3, %r13
    imul $7, %ecx, %ecx
    imul $7, %edx, %edx
    test %ecx, %ecx
    jz .Lload_abort
    cmp %r15d, %ecx
    ja .Lload_abort
    test %edx, %edx
    jz .Lload_abort
    cmp %r15d, %edx
    ja .Lload_abort
    mov %r15d, %esi
    sub %ecx, %esi
    mov %r15d, %edi
    sub %edx, %edi
    mov %eax, (%rbx)
    mov %esi, 4(%rbx)
    mov %edi, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    movl $TAPE_TY_BOOL, 24(%rbx)
    jmp .Lload_next

.Lload_delta_bin_ty:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $4, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %ecx
    movzbl 2(%r13), %edx
    movzbl 3(%r13), %r9d
    add $4, %r13
    imul $7, %ecx, %ecx
    imul $7, %edx, %edx
    test %ecx, %ecx
    jz .Lload_abort
    cmp %r15d, %ecx
    ja .Lload_abort
    test %edx, %edx
    jz .Lload_abort
    cmp %r15d, %edx
    ja .Lload_abort
    mov %r15d, %esi
    sub %ecx, %esi
    mov %r15d, %edi
    sub %edx, %edi
    mov %eax, (%rbx)
    mov %esi, 4(%rbx)
    mov %edi, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    mov %r9d, 24(%rbx)
    jmp .Lload_next

.Lload_delta_bin16_ty:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $6, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzwl 1(%r13), %ecx
    movzwl 3(%r13), %edx
    movzbl 5(%r13), %r9d
    add $6, %r13
    imul $7, %ecx, %ecx
    imul $7, %edx, %edx
    test %ecx, %ecx
    jz .Lload_abort
    cmp %r15d, %ecx
    ja .Lload_abort
    test %edx, %edx
    jz .Lload_abort
    cmp %r15d, %edx
    ja .Lload_abort
    mov %r15d, %esi
    sub %ecx, %esi
    mov %r15d, %edi
    sub %edx, %edi
    mov %eax, (%rbx)
    mov %esi, 4(%rbx)
    mov %edi, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    mov %r9d, 24(%rbx)
    jmp .Lload_next

.Lload_delta_rt_prev:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $2, %rcx
    jb .Lload_abort
    cmp $7, %r15d
    jb .Lload_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %edx
    add $2, %r13
    lea -7(%r15), %ecx
    movl $TAPE_OP_RUNTIME_CALL, (%rbx)
    mov %eax, 4(%rbx)
    mov %ecx, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_delta_rt_near:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $3, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %ecx
    movzbl 2(%r13), %edx
    add $3, %r13
    test %ecx, %ecx
    jz .Lload_abort
    cmp %r15d, %ecx
    ja .Lload_abort
    mov %r15d, %esi
    sub %ecx, %esi
    movl $TAPE_OP_RUNTIME_CALL, (%rbx)
    mov %eax, 4(%rbx)
    mov %esi, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_delta_call_prev:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $3, %rcx
    jb .Lload_abort
    cmp $7, %r15d
    jb .Lload_abort
    movzwl (%r13), %eax
    movzbl 2(%r13), %edx
    add $3, %r13
    lea -7(%r15), %ecx
    movl $TAPE_OP_CALL, (%rbx)
    mov %eax, 4(%rbx)
    mov %ecx, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_delta_call_none:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $3, %rcx
    jb .Lload_abort
    movzwl (%r13), %eax
    movzbl 2(%r13), %edx
    add $3, %r13
    movl $TAPE_OP_CALL, (%rbx)
    mov %eax, 4(%rbx)
    movq $0, 8(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_delta_call_near:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $4, %rcx
    jb .Lload_abort
    movzwl (%r13), %eax
    movzbl 2(%r13), %ecx
    movzbl 3(%r13), %edx
    add $4, %r13
    test %ecx, %ecx
    jz .Lload_abort
    cmp %r15d, %ecx
    ja .Lload_abort
    mov %r15d, %esi
    sub %ecx, %esi
    movl $TAPE_OP_CALL, (%rbx)
    mov %eax, 4(%rbx)
    mov %esi, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_delta_branch8:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $3, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %ecx
    movzbl 2(%r13), %edx
    add $3, %r13
    test %eax, %eax
    jz .Lload_abort
    cmp %r15d, %eax
    ja .Lload_abort
    mov %r15d, %esi
    sub %eax, %esi
    add %r15d, %ecx
    add %r15d, %edx
    movl $TAPE_OP_BRANCH, (%rbx)
    mov %esi, 4(%rbx)
    mov %ecx, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_delta_branch16:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $5, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzwl 1(%r13), %ecx
    movzwl 3(%r13), %edx
    add $5, %r13
    test %eax, %eax
    jz .Lload_abort
    cmp %r15d, %eax
    ja .Lload_abort
    mov %r15d, %esi
    sub %eax, %esi
    add %r15d, %ecx
    add %r15d, %edx
    movl $TAPE_OP_BRANCH, (%rbx)
    mov %esi, 4(%rbx)
    mov %ecx, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_delta_edge_jmp:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $3, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzwl 1(%r13), %ecx
    add $3, %r13
    add %r15d, %ecx
    cmp $TAPE_DELTA_S16_BIAS, %ecx
    jb .Lload_abort
    sub $TAPE_DELTA_S16_BIAS, %ecx
    movl $TAPE_OP_EDGE, (%rbx)
    mov %eax, 4(%rbx)
    mov %ecx, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    movl $0, 24(%rbx)
    jmp .Lload_next

.Lload_delta_edge_mv:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $5, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax           /* f1 */
    movzbl 1(%r13), %ecx          /* q3 */
    movzbl 2(%r13), %edx          /* q5 */
    movzwl 3(%r13), %esi          /* biased */
    add $5, %r13
    test %ecx, %ecx
    jz .Lload_abort
    add %ebp, %esi                /* qrow + biased */
    cmp $TAPE_DELTA_S16_BIAS, %esi
    jb .Lload_abort
    sub $TAPE_DELTA_S16_BIAS, %esi
    imul $7, %esi, %esi           /* f2 */
    imul $7, %ecx, %ecx
    add %r15d, %ecx               /* f3 */
    imul $7, %edx, %edx
    add %ecx, %edx                /* f5 */
    movl $TAPE_OP_EDGE, (%rbx)
    mov %eax, 4(%rbx)
    mov %esi, 8(%rbx)
    mov %ecx, 12(%rbx)
    movl $0, 16(%rbx)
    mov %edx, 20(%rbx)
    movl $0, 24(%rbx)
    jmp .Lload_next

.Lload_delta_edge_phi:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $3, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %ecx
    movzbl 2(%r13), %edx
    add $3, %r13
    test %eax, %eax
    jz .Lload_abort
    cmp %r15d, %eax
    ja .Lload_abort
    mov %r15d, %esi
    sub %eax, %esi
    add %r15d, %ecx
    add %r15d, %edx
    movl $TAPE_OP_EDGE, (%rbx)
    mov %esi, 4(%rbx)
    mov %ecx, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_delta_move:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $7, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax           /* q1 */
    movzbl 1(%r13), %ecx          /* q2 */
    movzbl 2(%r13), %edx          /* q3 */
    movzbl 3(%r13), %esi          /* q4 */
    movzwl 4(%r13), %edi          /* b5 */
    movzbl 6(%r13), %r9d          /* q6 */
    add $7, %r13
    jmp .Lload_delta_move_common

.Lload_delta_move16:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $9, %rcx
    jb .Lload_abort
    movzwl (%r13), %eax           /* q1 */
    movzbl 2(%r13), %ecx          /* q2 */
    movzbl 3(%r13), %edx          /* q3 */
    movzbl 4(%r13), %esi          /* q4 */
    movzwl 5(%r13), %edi          /* b5 */
    movzwl 7(%r13), %r9d          /* q6 */
    add $9, %r13

.Lload_delta_move_common:
    test %eax, %eax
    jz .Lload_abort
    test %esi, %esi
    jz .Lload_abort
    test %r9d, %r9d
    jz .Lload_abort
    imul $7, %eax, %eax           /* d1 */
    imul $7, %edx, %edx           /* d3 */
    imul $7, %esi, %esi           /* d4 */
    imul $7, %r9d, %r9d           /* d6 */
    cmp %r15d, %eax
    ja .Lload_abort
    cmp %r15d, %edx
    ja .Lload_abort
    cmp %r15d, %esi
    ja .Lload_abort
    cmp %r15d, %r9d
    ja .Lload_abort
    movl $TAPE_OP_EDGE_MOVE, (%rbx)
    mov %r15d, %r10d
    sub %eax, %r10d
    mov %r10d, 4(%rbx)            /* f1 */
    test %ecx, %ecx
    jz .Lload_mv_f2z
    imul $7, %ecx, %ecx
    add %r15d, %ecx
.Lload_mv_f2z:
    mov %ecx, 8(%rbx)             /* f2 */
    test %edx, %edx
    jz .Lload_mv_f3z
    mov %r15d, %ecx
    sub %edx, %ecx
    mov %ecx, %edx
.Lload_mv_f3z:
    mov %edx, 12(%rbx)            /* f3 */
    mov %r15d, %ecx
    sub %esi, %ecx
    mov %ecx, 16(%rbx)            /* f4 */
    test %edi, %edi
    jz .Lload_mv_f5z
    add %ebp, %edi
    cmp $TAPE_DELTA_S16_BIAS, %edi
    jb .Lload_abort
    sub $TAPE_DELTA_S16_BIAS, %edi
    imul $7, %edi, %edi
.Lload_mv_f5z:
    mov %edi, 20(%rbx)            /* f5 */
    mov %r15d, %ecx
    sub %r9d, %ecx
    mov %ecx, 24(%rbx)            /* f6 */
    jmp .Lload_next

.Lload_delta_phi:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $3, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %ecx
    movzbl 2(%r13), %edx
    add $3, %r13
    test %eax, %eax
    jz .Lload_abort
    cmp %r15d, %eax
    ja .Lload_abort
    test %ecx, %ecx
    jz .Lload_abort
    cmp %r15d, %ecx
    ja .Lload_abort
    mov %r15d, %esi
    sub %eax, %esi
    mov %r15d, %edi
    sub %ecx, %edi
    movl $TAPE_OP_PHI, (%rbx)
    mov %esi, 4(%rbx)
    mov %edi, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_delta_arg16:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $3, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax           /* link */
    movzwl 1(%r13), %ecx          /* dv */
    add $3, %r13
    cmp $2, %eax
    ja .Lload_abort
    test %ecx, %ecx
    jz .Lload_abort
    cmp %r15d, %ecx
    ja .Lload_abort
    mov %r15d, %edx
    sub %ecx, %edx                /* f1 */
    test %eax, %eax
    jz .Lload_arg16_z
    imul $7, %eax, %eax
    add %r15d, %eax
.Lload_arg16_z:
    movl $TAPE_OP_ARG_LINK, (%rbx)
    mov %edx, 4(%rbx)
    mov %eax, 8(%rbx)
    movq $0, 12(%rbx)
    movq $0, 20(%rbx)
    jmp .Lload_next

.Lload_const_byte:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $2, %rcx
    jb .Lload_abort
    movzbl (%r13), %eax
    movzbl 1(%r13), %edx
    add $2, %r13
    movl $TAPE_OP_CONST, (%rbx)
    mov %eax, 4(%rbx)
    movq $0, 8(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_const_u16:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $2, %rcx
    jb .Lload_abort
    movzwl (%r13), %eax
    add $2, %r13
    movl $TAPE_OP_CONST, (%rbx)
    mov %eax, 4(%rbx)
    movq $0, 8(%rbx)
    movq $0, 16(%rbx)
    movl $TAPE_TY_U32, 24(%rbx)
    jmp .Lload_next

.Lload_const_zero_u32:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    movq $0, (%rbx)
    movq $0, 8(%rbx)
    movq $0, 16(%rbx)
    movl $TAPE_TY_U32, 24(%rbx)
    jmp .Lload_next

.Lload_const_zero_bool:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    movq $0, (%rbx)
    movq $0, 8(%rbx)
    movq $0, 16(%rbx)
    movl $TAPE_TY_BOOL, 24(%rbx)
    jmp .Lload_next

.Lload_delta_mphi:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $4, %rcx
    jb .Lload_abort
    movzwl (%r13), %eax           /* raw_f1 */
    movzbl 2(%r13), %ecx          /* db */
    movzbl 3(%r13), %edx          /* ty */
    add $4, %r13
    test %eax, %eax
    jz .Lload_mphi_f1z
    add %r15d, %eax
    cmp $TAPE_DELTA_S16_BIAS, %eax
    jb .Lload_abort
    sub $TAPE_DELTA_S16_BIAS, %eax
.Lload_mphi_f1z:
    test %ecx, %ecx
    jz .Lload_abort
    cmp %r15d, %ecx
    ja .Lload_abort
    mov %r15d, %esi
    sub %ecx, %esi
    movl $TAPE_OP_MUTABLE_PHI, (%rbx)
    mov %eax, 4(%rbx)
    mov %esi, 8(%rbx)
    movl $0, 12(%rbx)
    movq $0, 16(%rbx)
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_zero_edge_move:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    movl $TAPE_OP_EDGE_MOVE, (%rbx)
    movq $0, 4(%rbx)
    movq $0, 12(%rbx)
    movq $0, 20(%rbx)
    jmp .Lload_next

.Lload_delta_alias_u32:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    cmp %r14, %r13
    je .Lload_abort
    movzbl (%r13), %eax
    inc %r13
    test %eax, %eax
    jz .Lload_abort
    imul $7, %eax, %eax
    cmp %r15d, %eax
    ja .Lload_abort
    mov %r15d, %ecx
    sub %eax, %ecx
    movl $TAPE_OP_ALIAS, (%rbx)
    mov %ecx, 4(%rbx)
    movq $0, 8(%rbx)
    movq $0, 16(%rbx)
    movl $TAPE_TY_U32, 24(%rbx)
    jmp .Lload_next

.Lload_delta_alias16_u32:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $2, %rcx
    jb .Lload_abort
    movzwl (%r13), %eax
    add $2, %r13
    test %eax, %eax
    jz .Lload_abort
    imul $7, %eax, %eax
    cmp %r15d, %eax
    ja .Lload_abort
    mov %r15d, %ecx
    sub %eax, %ecx
    movl $TAPE_OP_ALIAS, (%rbx)
    mov %ecx, 4(%rbx)
    movq $0, 8(%rbx)
    movq $0, 16(%rbx)
    movl $TAPE_TY_U32, 24(%rbx)
    jmp .Lload_next

.Lload_delta_invalid:
    test %r15d, %r15d
    jnz .Lload_abort
    jmp .Lload_generic_2byte

.Lload_wide_generic:
    test %r15d, %r15d
    jz .Lload_generic_2byte
    cmp %r14, %r13
    je .Lload_abort
    movzbl (%r13), %eax
    inc %r13
    cmp $128, %eax
    jb .Lload_abort
    mov %eax, %ecx
    and $3, %ecx
    cmp $3, %ecx
    jne .Lload_abort
    jmp .Lload_generic_2byte

/* Short scalar row: low <= 65 && (low & 3) == 1 */
.Lload_short_scalar:
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $10, %rcx
    jb .Lload_generic_1byte
    sub $4, %eax                  /* fields */
    movzbl (%r13), %edx           /* op */
    inc %r13
    mov %edx, (%rbx)
    /* left operand width */
    mov %eax, %ecx
    shr $2, %ecx
    and $3, %ecx
    lea .Lload_widths(%rip), %rsi
    movzbl (%rsi,%rcx), %edx      /* left bytes: 0,1,2,4 */
    mov 4(%rsi,%rcx,4), %ecx      /* mask */
    and (%r13), %ecx
    mov %ecx, 4(%rbx)
    add %rdx, %r13
    /* right operand width */
    mov %eax, %ecx
    shr $4, %ecx
    and $3, %ecx
    movzbl (%rsi,%rcx), %edx
    mov 4(%rsi,%rcx,4), %ecx
    and (%r13), %ecx
    mov %ecx, 8(%rbx)
    add %rdx, %r13
    movq $0, 12(%rbx)
    movl $0, 20(%rbx)
    movzbl (%r13), %edx
    inc %r13
    mov %edx, 24(%rbx)
    jmp .Lload_next

/* Short 3-field row: other low < 128 */
.Lload_short_3field:
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $14, %rcx
    jb .Lload_generic_1byte
    sub $4, %eax                  /* packed */
    lea .Lload_widths(%rip), %rsi
    /* field 0 */
    mov %eax, %ecx
    and $3, %ecx
    movzbl (%rsi,%rcx), %edx
    mov 4(%rsi,%rcx,4), %ecx
    and (%r13), %ecx
    mov %ecx, (%rbx)
    add %rdx, %r13
    shr $2, %eax
    /* field 1 */
    mov %eax, %ecx
    and $3, %ecx
    movzbl (%rsi,%rcx), %edx
    mov 4(%rsi,%rcx,4), %ecx
    and (%r13), %ecx
    mov %ecx, 4(%rbx)
    add %rdx, %r13
    shr $2, %eax
    /* field 2 */
    mov %eax, %ecx
    and $3, %ecx
    movzbl (%rsi,%rcx), %edx
    mov 4(%rsi,%rcx,4), %ecx
    and (%r13), %ecx
    mov %ecx, 8(%rbx)
    add %rdx, %r13
    shr $2, %eax
    /* field 3 (0 or 1 byte) */
    xor %edx, %edx
    test $1, %eax
    jz .Lload_s3_f3z
    movzbl (%r13), %edx
    inc %r13
.Lload_s3_f3z:
    mov %edx, 12(%rbx)
    movq $0, 16(%rbx)
    movzbl (%r13), %edx
    inc %r13
    mov %edx, 24(%rbx)
    jmp .Lload_next

.Lload_generic_1byte:
    sub $4, %eax
    xor $4096, %eax               /* tag = (low - 4) ^ 4096 */
    jmp .Lload_generic_fields

.Lload_generic_2byte:
    cmp %r14, %r13
    je .Lload_abort
    movzbl (%r13), %ecx           /* high */
    cmp $128, %ecx
    jae .Lload_rle
    inc %r13
    and $127, %eax
    shl $7, %ecx
    or %ecx, %eax                 /* tag */
    jmp .Lload_generic_fields

.Lload_rle:
    cmp $129, %eax
    ja .Lload_abort
    cmp $128, %ecx
    jne .Lload_abort
    mov %r14, %rcx
    sub %r13, %rcx
    cmp $2, %rcx
    jb .Lload_abort
    movzbl 1(%r13), %ecx          /* run */
    add $2, %r13
    test %ecx, %ecx
    jz .Lload_abort
    imul $TAPE_ROW_BYTES, %rcx, %rdx
    mov %r12, %rsi
    sub %rbx, %rsi
    cmp %rsi, %rdx
    ja .Lload_abort
    cmp $128, %eax
    mov $TAPE_OP_NOP, %eax
    mov $TAPE_OP_TOMBSTONE, %esi
    cmovne %esi, %eax
    /* Advance row & qrow by run */
    add %ecx, %ebp
    imul $TAPE_STRIDE_WORDS, %ecx, %esi
    add %esi, %r15d
    add %rbx, %rdx                /* limit = dest + extent */
.Lload_rle_fill:
    mov %eax, (%rbx)
    movq $0, 4(%rbx)
    movq $0, 12(%rbx)
    movq $0, 20(%rbx)
    add $TAPE_ROW_BYTES, %rbx
    cmp %rdx, %rbx
    jb .Lload_rle_fill
    cmp %r12, %rbx
    jb .Lload_loop
    jmp .Lload_done

.Lload_generic_fields:
    mov %rbx, %rsi                /* field ptr */
    mov $7, %edi                  /* 7 cells */
.Lload_gf_loop:
    mov %eax, %ecx
    and $3, %ecx
    jz .Lload_gf_zero
    cmp $1, %ecx
    je .Lload_gf_b1
    cmp $2, %ecx
    je .Lload_gf_b2
    /* kind == 3 (4 bytes) */
    mov %r14, %rdx
    sub %r13, %rdx
    cmp $4, %rdx
    jb .Lload_abort
    mov (%r13), %edx
    add $4, %r13
    jmp .Lload_gf_store
.Lload_gf_b1:
    cmp %r14, %r13
    je .Lload_abort
    movzbl (%r13), %edx
    inc %r13
    jmp .Lload_gf_store
.Lload_gf_b2:
    mov %r14, %rdx
    sub %r13, %rdx
    cmp $2, %rdx
    jb .Lload_abort
    movzwl (%r13), %edx
    add $2, %r13
    jmp .Lload_gf_store
.Lload_gf_zero:
    xor %edx, %edx
.Lload_gf_store:
    mov %edx, (%rsi)
    add $4, %rsi
    shr $2, %eax
    dec %edi
    jnz .Lload_gf_loop
    jmp .Lload_next

slow_tail ds_compiler_load_tape

/* -------------------------------------------------------------------------
 * ds_compiler_save_tape(cache: U64 %rdi, tape: U64 %rsi, result: U32 %edx, count: U32 %ecx) -> U32
 * ------------------------------------------------------------------------- */
.p2align 4
fast_entry ds_compiler_save_tape
    cmpl $-1, %edi
    jne .Lslow_ds_compiler_save_tape
    cmpl $-1, %esi
    jne .Lslow_ds_compiler_save_tape
    context .Lslow_ds_compiler_save_tape
    /* Resolve output slot (%rdi -> %r8) */
    mov %rdi, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $255, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r8
    not %eax
    test %eax, %eax
    jz .Lslow_ds_compiler_save_tape
    cmp %eax, 8(%r8)
    jne .Lslow_ds_compiler_save_tape
    /* Resolve input slot (%rsi -> %r9) */
    mov %rsi, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $255, %r11d
    shl $5, %r11d
    lea 512(%r10,%r11), %r9
    not %eax
    test %eax, %eax
    jz .Lslow_ds_compiler_save_tape
    cmp %eax, 8(%r9)
    jne .Lslow_ds_compiler_save_tape
    cmp %r8, %r9
    je .Lslow_ds_compiler_save_tape
    testl $0x20000000, 4(%r8)
    jnz .Lslow_ds_compiler_save_tape
    testl $0x20000000, 4(%r9)
    jnz .Lslow_ds_compiler_save_tape
    /* Validate count */
    test %ecx, %ecx
    jz .Lslow_ds_compiler_save_tape
    cmp (%r9), %ecx
    ja .Lslow_ds_compiler_save_tape
    mov %ecx, %eax
    imul $TAPE_DIV7_MAGIC, %rax, %rax
    shr $32, %rax                 /* q = count / 7 */
    lea (%rax,%rax,8), %r11
    sub %rax, %r11
    sub %rax, %r11                /* q * 7 */
    mov %ecx, %ecx
    cmp %rcx, %r11
    jne .Lslow_ds_compiler_save_tape
    /* Check capacity >= start + 3 + ((q * 31 + 3) >> 2) */
    imul $31, %rax, %rax
    /* Word capacity does not bound the U32 byte field. Let the portable
     * writer check the actual byte count when the worst case is larger. */
    mov %eax, %r11d
    cmp %r11, %rax
    jne .Lslow_ds_compiler_save_tape
    add $3, %rax
    shr $2, %rax
    add $3, %rax
    mov (%r8), %r10d              /* start */
    add %r10, %rax
    mov 12(%r8), %r11d            /* output capacity */
    cmp %r11, %rax
    ja .Lslow_ds_compiler_save_tape

    /* Commit to fast path */
    push %rbx
    push %rbp
    push %r12
    push %r13
    push %r14
    push %r15
    sub $40, %rsp
    mov %r8, 0(%rsp)              /* output slot */
    mov %r10d, 8(%rsp)            /* start */
    mov %edx, 12(%rsp)            /* result */
    mov %ecx, 16(%rsp)            /* count */
    mov 16(%r8), %rax
    lea (%rax,%r10,4), %rax       /* header */
    mov %rax, 24(%rsp)

    /* Loop registers:
     *   %rbx  = source
     *   %r12  = stop = source + count * 4
     *   %r13  = data = header + 12
     *   %r14d = row  (word offset, +7 per row)
     *   %r15d = qrow (row index, +1 per row)
     *   %rbp  = .Lsave_jt base pointer
     */
    mov 16(%r9), %rbx
    lea (%rbx,%rcx,4), %r12
    lea 12(%rax), %r13
    xor %r14d, %r14d
    xor %r15d, %r15d
    lea .Lsave_jt(%rip), %rbp

.p2align 4
.Lsave_loop:
    mov (%rbx), %eax              /* op */
    cmp $255, %eax
    ja .Lsave_generic
    movslq (%rbp,%rax,4), %rcx
    add %rbp, %rcx
    jmp *%rcx

.Lsave_next:
    add $TAPE_ROW_BYTES, %rbx
    add $TAPE_STRIDE_WORDS, %r14d
    inc %r15d
    cmp %r12, %rbx
    jb .Lsave_loop

.Lsave_done:
    mov 24(%rsp), %rax            /* header */
    lea 12(%rax), %rcx            /* first */
    mov %r13, %rdx
    sub %rcx, %rdx                /* bytes */
    mov %edx, %esi
    and $3, %esi
    jz .Lsave_pad_done
    mov $4, %ecx
    sub %esi, %ecx
.Lsave_pad_loop:
    movb $0, (%r13)
    inc %r13
    dec %ecx
    jnz .Lsave_pad_loop
.Lsave_pad_done:
    lea 3(%rdx), %rcx
    shr $2, %rcx
    add $3, %rcx                  /* words */
    mov 12(%rsp), %esi            /* result */
    mov %esi, (%rax)
    mov 16(%rsp), %esi            /* count */
    mov %esi, 4(%rax)
    mov %edx, 8(%rax)             /* bytes */
    mov 0(%rsp), %r8              /* output slot */
    mov 8(%rsp), %eax             /* start (return value) */
    add %eax, %ecx
    mov %ecx, (%r8)
    add $40, %rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbp
    pop %rbx
    ret

/* --- Save opcode handlers --- */

/* op in {2, 37, 39, 45} */
.Lsave_meta_2:
    test %r14d, %r14d
    jz .Lsave_common_row
    movb $0, (%r13)
    inc %r13
    jmp .Lsave_next
.Lsave_meta_37:
    test %r14d, %r14d
    jz .Lsave_common_row
    movb $1, (%r13)
    inc %r13
    jmp .Lsave_next
.Lsave_meta_39:
    test %r14d, %r14d
    jz .Lsave_common_row
    movb $2, (%r13)
    inc %r13
    jmp .Lsave_next
.Lsave_meta_45:
    test %r14d, %r14d
    jz .Lsave_common_row
    movb $3, (%r13)
    inc %r13
    jmp .Lsave_next
.Lsave_meta_57:
    test %r14d, %r14d
    jz .Lsave_common_row
    movb $35, (%r13)
    inc %r13
    jmp .Lsave_next
.Lsave_meta_58:
    test %r14d, %r14d
    jz .Lsave_common_row
    movb $39, (%r13)
    inc %r13
    jmp .Lsave_next

/* op == 5: OP_ARG_LINK */
.Lsave_arg_link:
    mov 12(%rbx), %rcx
    or 20(%rbx), %rcx
    jnz .Lsave_common_row
    mov 4(%rbx), %ecx             /* value */
    mov 8(%rbx), %edx             /* next */
    cmp $65535, %ecx
    ja .Lsave_arg_delta16
    cmp $65535, %edx
    ja .Lsave_arg_delta16
    /* link = 0 if next==0, 1 if next==row+7, 2 if next==row+14, else 3 */
    xor %esi, %esi
    test %edx, %edx
    jz .Lsave_arg_have_link
    lea 7(%r14), %edi
    mov $1, %esi
    cmp %edi, %edx
    je .Lsave_arg_have_link
    lea 14(%r14), %edi
    mov $2, %esi
    cmp %edi, %edx
    je .Lsave_arg_have_link
    mov $3, %esi
.Lsave_arg_have_link:
    /* literal = row < 7 || value != row - 7 */
    cmp $7, %r14d
    jb .Lsave_arg_is_lit
    lea -7(%r14), %edi
    cmp %edi, %ecx
    jne .Lsave_arg_is_lit
    /* Not literal: emit 43 + (link << 2) */
    lea 43(,%rsi,4), %edi
    mov %dil, (%r13)
    inc %r13
    jmp .Lsave_arg_emit_next
.Lsave_arg_is_lit:
    /* Check nearby: value < row && row - value <= 63 */
    cmp %r14d, %ecx
    jae .Lsave_arg_emit_lit
    mov %r14d, %edi
    sub %ecx, %edi
    cmp $63, %edi
    ja .Lsave_arg_emit_lit
    movb $127, (%r13)
    shl $2, %edi
    or %esi, %edi
    mov %dil, 1(%r13)
    add $2, %r13
    jmp .Lsave_arg_emit_next
.Lsave_arg_emit_lit:
    lea 59(,%rsi,4), %edi         /* 43 + 16 + (link << 2) */
    mov %dil, (%r13)
    mov %cx, 1(%r13)
    add $3, %r13
.Lsave_arg_emit_next:
    cmp $3, %esi
    jne .Lsave_next
    mov %dx, (%r13)
    add $2, %r13
    jmp .Lsave_next
.Lsave_arg_delta16:
    test %r14d, %r14d
    jz .Lsave_common_row
    cmp %r14d, %ecx
    jae .Lsave_common_row
    mov %r14d, %edi
    sub %ecx, %edi
    cmp $65535, %edi
    ja .Lsave_common_row
    xor %esi, %esi
    test %edx, %edx
    jz .Lsave_arg_d16_emit
    lea 7(%r14), %r8d
    mov $1, %esi
    cmp %r8d, %edx
    je .Lsave_arg_d16_emit
    lea 14(%r14), %r8d
    mov $2, %esi
    cmp %r8d, %edx
    jne .Lsave_common_row
.Lsave_arg_d16_emit:
    movb $TAG_DELTA_ARG16, (%r13)
    mov %sil, 1(%r13)
    mov %di, 2(%r13)
    add $4, %r13
    jmp .Lsave_next

/* op == 0: OP_CONST */
.Lsave_const:
    cmpl $0, 12(%rbx)
    jne .Lsave_generic
    cmpq $0, 16(%rbx)
    jne .Lsave_generic
    cmpl $0, 8(%rbx)
    jne .Lsave_generic
    mov 4(%rbx), %ecx             /* left */
    mov 24(%rbx), %edx            /* ty */
    test %r14d, %r14d
    jz .Lsave_const_small
    test %ecx, %ecx
    jnz .Lsave_const_nz
    cmp $TAPE_TY_U32, %edx
    je .Lsave_const_z_u32
    cmp $TAPE_TY_BOOL, %edx
    je .Lsave_const_z_bool
.Lsave_const_nz:
    cmp $TAPE_TY_U32, %edx
    jne .Lsave_const_byte_chk
    lea -1(%rcx), %esi
    cmp $9, %esi
    jbe .Lsave_const_small_emit
.Lsave_const_byte_chk:
    cmp $255, %ecx
    ja .Lsave_const_u16_chk
    cmp $255, %edx
    ja .Lsave_generic
    movb $TAG_CONST_BYTE, (%r13)
    mov %cl, 1(%r13)
    mov %dl, 2(%r13)
    add $3, %r13
    jmp .Lsave_next
.Lsave_const_u16_chk:
    cmp $65535, %ecx
    ja .Lsave_generic
    cmp $TAPE_TY_U32, %edx
    jne .Lsave_generic
    movb $TAG_CONST_U16, (%r13)
    mov %cx, 1(%r13)
    add $3, %r13
    jmp .Lsave_next
.Lsave_const_z_u32:
    movb $TAG_CONST_ZERO_U32, (%r13)
    inc %r13
    jmp .Lsave_next
.Lsave_const_z_bool:
    movb $TAG_CONST_ZERO_BOOL, (%r13)
    inc %r13
    jmp .Lsave_next
.Lsave_const_small:
    cmp $TAPE_TY_U32, %edx
    jne .Lsave_generic
    lea -1(%rcx), %esi
    cmp $9, %esi
    ja .Lsave_generic
.Lsave_const_small_emit:
    lea 75(,%rsi,4), %edi
    mov %dil, (%r13)
    inc %r13
    jmp .Lsave_next

/* op == 3: OP_ALIAS */
.Lsave_alias:
    cmpl $0, 12(%rbx)
    jne .Lsave_common_row
    cmpq $0, 16(%rbx)
    jne .Lsave_common_row
    cmpl $0, 8(%rbx)
    jne .Lsave_common_row
    mov 4(%rbx), %ecx             /* left */
    cmp %r14d, %ecx
    jae .Lsave_common_row
    mov 24(%rbx), %edx            /* ty */
    mov %r14d, %esi
    sub %ecx, %esi                /* d = row - left */
    test %r14d, %r14d
    jz .Lsave_alias_near
    cmp $TAPE_TY_U32, %edx
    jne .Lsave_alias_near
    mov %esi, %edi
    imul $TAPE_DIV7_MAGIC, %rdi, %rdi
    shr $32, %rdi                 /* q */
    lea (%rdi,%rdi,8), %r8d
    sub %edi, %r8d
    sub %edi, %r8d
    cmp %esi, %r8d
    jne .Lsave_alias_near
    test %edi, %edi
    jz .Lsave_alias_near
    cmp $255, %edi
    ja .Lsave_alias_d16
    movb $TAG_DELTA_ALIAS_U32, (%r13)
    mov %dil, 1(%r13)
    add $2, %r13
    jmp .Lsave_next
.Lsave_alias_d16:
    cmp $65535, %edi
    ja .Lsave_alias_near
    movb $TAG_DELTA_ALIAS16_U32, (%r13)
    mov %di, 1(%r13)
    add $3, %r13
    jmp .Lsave_next
.Lsave_alias_near:
    cmp $255, %edx
    ja .Lsave_common_row
    cmp $255, %esi
    ja .Lsave_common_row
    movb $115, (%r13)
    mov %sil, 1(%r13)
    mov %dl, 2(%r13)
    add $3, %r13
    jmp .Lsave_next

/* op == 4: OP_CALL */
.Lsave_call:
    test %r14d, %r14d
    jz .Lsave_common_row
    cmpl $0, 12(%rbx)
    jne .Lsave_common_row
    cmpq $0, 16(%rbx)
    jne .Lsave_common_row
    mov 4(%rbx), %ecx             /* left */
    mov 24(%rbx), %edx            /* ty */
    cmp $65535, %ecx
    ja .Lsave_common_row
    cmp $255, %edx
    ja .Lsave_common_row
    mov 8(%rbx), %esi             /* right */
    lea -7(%r14), %edi
    cmp %edi, %esi
    je .Lsave_call_prev
    test %esi, %esi
    jz .Lsave_call_none
    cmp %r14d, %esi
    jae .Lsave_common_row
    mov %r14d, %edi
    sub %esi, %edi
    cmp $255, %edi
    ja .Lsave_common_row
    movb $TAG_DELTA_CALL_NEAR, (%r13)
    mov %cx, 1(%r13)
    mov %dil, 3(%r13)
    mov %dl, 4(%r13)
    add $5, %r13
    jmp .Lsave_next
.Lsave_call_prev:
    movb $TAG_DELTA_CALL_PREV, (%r13)
    mov %cx, 1(%r13)
    mov %dl, 3(%r13)
    add $4, %r13
    jmp .Lsave_next
.Lsave_call_none:
    movb $TAG_DELTA_CALL_NONE, (%r13)
    mov %cx, 1(%r13)
    mov %dl, 3(%r13)
    add $4, %r13
    jmp .Lsave_next

/* op == 21: OP_BLOCK */
.Lsave_block:
    mov 4(%rbx), %rcx
    or 16(%rbx), %rcx
    jnz .Lsave_common_row
    cmpl $0, 24(%rbx)
    jne .Lsave_common_row
    mov 12(%rbx), %ecx
    cmp $2, %ecx
    ja .Lsave_common_row
    lea 7(,%rcx,4), %ecx
    mov %cl, (%r13)
    inc %r13
    jmp .Lsave_next

/* op == 22: OP_BRANCH */
.Lsave_branch:
    test %r14d, %r14d
    jz .Lsave_common_row
    cmpl $0, 12(%rbx)
    jne .Lsave_common_row
    cmpq $0, 16(%rbx)
    jne .Lsave_common_row
    mov 4(%rbx), %ecx             /* left */
    cmp %r14d, %ecx
    jae .Lsave_common_row
    mov %r14d, %edi
    sub %ecx, %edi                /* row - left */
    cmp $255, %edi
    ja .Lsave_common_row
    mov 8(%rbx), %edx             /* right */
    mov 24(%rbx), %esi            /* ty */
    cmp %r14d, %edx
    jbe .Lsave_common_row
    cmp %r14d, %esi
    jbe .Lsave_common_row
    sub %r14d, %edx               /* dy */
    sub %r14d, %esi               /* dn */
    cmp $255, %edx
    ja .Lsave_branch16
    cmp $255, %esi
    ja .Lsave_branch16
    movb $TAG_DELTA_BRANCH8, (%r13)
    mov %dil, 1(%r13)
    mov %dl, 2(%r13)
    mov %sil, 3(%r13)
    add $4, %r13
    jmp .Lsave_next
.Lsave_branch16:
    cmp $65535, %edx
    ja .Lsave_common_row
    cmp $65535, %esi
    ja .Lsave_common_row
    movb $TAG_DELTA_BRANCH16, (%r13)
    mov %dil, 1(%r13)
    mov %dx, 2(%r13)
    mov %si, 4(%r13)
    add $6, %r13
    jmp .Lsave_next

/* op == 23: OP_EDGE */
.Lsave_edge:
    test %r14d, %r14d
    jz .Lsave_common_row
    cmpl $0, 16(%rbx)             /* f4 != 0 */
    jne .Lsave_common_row
    mov 12(%rbx), %ecx            /* f3 */
    mov 20(%rbx), %edx            /* f5 */
    mov %ecx, %esi
    or %edx, %esi
    jnz .Lsave_edge_mv
    /* f3 == 0 && f5 == 0 */
    mov 4(%rbx), %ecx             /* left */
    mov 8(%rbx), %edx             /* right */
    mov 24(%rbx), %esi            /* ty */
    cmp $1, %ecx
    ja .Lsave_edge_phi
    test %esi, %esi
    jnz .Lsave_edge_phi
    lea TAPE_DELTA_S16_BIAS(%rdx), %edi
    cmp %r14d, %edi
    jb .Lsave_edge_phi
    sub %r14d, %edi
    cmp $65535, %edi
    ja .Lsave_edge_phi
    movb $TAG_DELTA_EDGE_JMP, (%r13)
    mov %cl, 1(%r13)
    mov %di, 2(%r13)
    add $4, %r13
    jmp .Lsave_next
.Lsave_edge_phi:
    cmp %r14d, %ecx
    jae .Lsave_common_row
    mov %r14d, %edi
    sub %ecx, %edi
    cmp $255, %edi
    ja .Lsave_common_row
    cmp %r14d, %edx
    jbe .Lsave_common_row
    sub %r14d, %edx
    cmp $255, %edx
    ja .Lsave_common_row
    cmp %r14d, %esi
    jbe .Lsave_common_row
    sub %r14d, %esi
    cmp $255, %esi
    ja .Lsave_common_row
    movb $TAG_DELTA_EDGE_PHI, (%r13)
    mov %dil, 1(%r13)
    mov %dl, 2(%r13)
    mov %sil, 3(%r13)
    add $4, %r13
    jmp .Lsave_next
.Lsave_edge_mv:
    mov 4(%rbx), %esi             /* left */
    cmp $1, %esi
    ja .Lsave_generic
    cmpl $0, 24(%rbx)             /* ty == 0 */
    jne .Lsave_generic
    cmp %r14d, %ecx               /* f3 > row */
    jbe .Lsave_generic
    cmp %ecx, %edx                /* f5 >= f3 */
    jb .Lsave_generic
    sub %ecx, %edx                /* d5 = f5 - f3 */
    sub %r14d, %ecx               /* d3 = f3 - row */
    mov %ecx, %edi
    imul $TAPE_DIV7_MAGIC, %rdi, %rdi
    shr $32, %rdi                 /* q3 */
    lea (%rdi,%rdi,8), %r8d
    sub %edi, %r8d
    sub %edi, %r8d
    cmp %ecx, %r8d
    jne .Lsave_generic
    lea -1(%rdi), %r8d
    cmp $254, %r8d
    ja .Lsave_generic
    mov %edx, %r9d
    imul $TAPE_DIV7_MAGIC, %r9, %r9
    shr $32, %r9                  /* q5 */
    lea (%r9,%r9,8), %r8d
    sub %r9d, %r8d
    sub %r9d, %r8d
    cmp %edx, %r8d
    jne .Lsave_generic
    cmp $255, %r9d
    ja .Lsave_generic
    mov 8(%rbx), %ecx             /* right */
    mov %ecx, %r10d
    imul $TAPE_DIV7_MAGIC, %r10, %r10
    shr $32, %r10                 /* q2 */
    lea (%r10,%r10,8), %r8d
    sub %r10d, %r8d
    sub %r10d, %r8d
    cmp %ecx, %r8d
    jne .Lsave_generic
    add $TAPE_DELTA_S16_BIAS, %r10d
    cmp %r15d, %r10d
    jb .Lsave_generic
    sub %r15d, %r10d
    cmp $65535, %r10d
    ja .Lsave_generic
    movb $TAG_DELTA_EDGE_MV, (%r13)
    mov %sil, 1(%r13)
    mov %dil, 2(%r13)
    mov %r9b, 3(%r13)
    mov %r10w, 4(%r13)
    add $6, %r13
    jmp .Lsave_next

/* op == 24: OP_PHI */
.Lsave_phi:
    test %r14d, %r14d
    jz .Lsave_common_row
    cmpl $0, 12(%rbx)
    jne .Lsave_common_row
    cmpq $0, 16(%rbx)
    jne .Lsave_common_row
    mov 4(%rbx), %ecx
    mov 8(%rbx), %edx
    mov 24(%rbx), %esi
    cmp $255, %esi
    ja .Lsave_common_row
    cmp %r14d, %ecx
    jae .Lsave_common_row
    cmp %r14d, %edx
    jae .Lsave_common_row
    mov %r14d, %edi
    sub %ecx, %edi
    cmp $255, %edi
    ja .Lsave_common_row
    mov %r14d, %r8d
    sub %edx, %r8d
    cmp $255, %r8d
    ja .Lsave_common_row
    movb $TAG_DELTA_PHI, (%r13)
    mov %dil, 1(%r13)
    mov %r8b, 2(%r13)
    mov %sil, 3(%r13)
    add $4, %r13
    jmp .Lsave_next

/* op == 27: OP_NOP */
.Lsave_nop:
    mov 4(%rbx), %rcx
    or 16(%rbx), %rcx
    jnz .Lsave_common_row
    cmpl $0, 24(%rbx)
    jne .Lsave_common_row
    mov 12(%rbx), %ecx
    cmp $1, %ecx
    je .Lsave_nop_inc1
    test %ecx, %ecx
    jnz .Lsave_common_row
    /* Empty OP_NOP RLE */
    mov $1, %ecx
    add $TAPE_ROW_BYTES, %rbx
    add $TAPE_STRIDE_WORDS, %r14d
    inc %r15d
.Lsave_nop_rle:
    cmp %r12, %rbx
    jae .Lsave_nop_rle_end
    cmp $255, %ecx
    jae .Lsave_nop_rle_end
    cmpl $TAPE_OP_NOP, (%rbx)
    jne .Lsave_nop_rle_end
    mov 4(%rbx), %rdx
    or 12(%rbx), %rdx
    or 20(%rbx), %rdx
    jnz .Lsave_nop_rle_end
    inc %ecx
    add $TAPE_ROW_BYTES, %rbx
    add $TAPE_STRIDE_WORDS, %r14d
    inc %r15d
    jmp .Lsave_nop_rle
.Lsave_nop_rle_end:
    cmp $1, %ecx
    je .Lsave_nop_rle_1
    movw $32896, (%r13)
    mov %cl, 2(%r13)
    add $3, %r13
    cmp %r12, %rbx
    jb .Lsave_loop
    jmp .Lsave_done
.Lsave_nop_rle_1:
    movb $23, (%r13)
    inc %r13
    cmp %r12, %rbx
    jb .Lsave_loop
    jmp .Lsave_done
.Lsave_nop_inc1:
    movb $31, (%r13)
    inc %r13
    jmp .Lsave_next

/* op == 28: OP_RUNTIME_CALL */
.Lsave_rt_call:
    test %r14d, %r14d
    jz .Lsave_common_row
    cmpl $0, 12(%rbx)
    jne .Lsave_common_row
    cmpq $0, 16(%rbx)
    jne .Lsave_common_row
    mov 4(%rbx), %ecx
    mov 24(%rbx), %edx
    cmp $255, %ecx
    ja .Lsave_common_row
    cmp $255, %edx
    ja .Lsave_common_row
    mov 8(%rbx), %esi
    lea -7(%r14), %edi
    cmp %edi, %esi
    je .Lsave_rt_prev
    cmp %r14d, %esi
    jae .Lsave_common_row
    mov %r14d, %edi
    sub %esi, %edi
    cmp $255, %edi
    ja .Lsave_common_row
    movb $TAG_DELTA_RT_NEAR, (%r13)
    mov %cl, 1(%r13)
    mov %dil, 2(%r13)
    mov %dl, 3(%r13)
    add $4, %r13
    jmp .Lsave_next
.Lsave_rt_prev:
    movb $TAG_DELTA_RT_PREV, (%r13)
    mov %cl, 1(%r13)
    mov %dl, 2(%r13)
    add $3, %r13
    jmp .Lsave_next

/* op == 36: OP_EDGE_MOVE */
.Lsave_edge_move:
    test %r14d, %r14d
    jz .Lsave_common_row
    mov 4(%rbx), %rcx
    or 12(%rbx), %rcx
    or 20(%rbx), %rcx
    jz .Lsave_zero_edge_move
    mov 4(%rbx), %ecx             /* left */
    mov 16(%rbx), %edx            /* f4 */
    mov 24(%rbx), %esi            /* ty */
    cmp %r14d, %ecx
    jae .Lsave_generic
    cmp %r14d, %edx
    jae .Lsave_generic
    cmp %r14d, %esi
    jae .Lsave_generic
    mov 8(%rbx), %r8d             /* right */
    test %r8d, %r8d
    jz .Lsave_mv_r_ok
    cmp %r14d, %r8d
    jbe .Lsave_generic
    sub %r14d, %r8d               /* d2 */
.Lsave_mv_r_ok:
    mov 12(%rbx), %r9d            /* f3 */
    test %r9d, %r9d
    jz .Lsave_mv_f3_ok
    cmp %r14d, %r9d
    jae .Lsave_generic
    mov %r14d, %edi
    sub %r9d, %edi
    mov %edi, %r9d                /* d3 */
.Lsave_mv_f3_ok:
    /* d1 = row - left -> q1 */
    mov %r14d, %edi
    sub %ecx, %edi
    mov %edi, %ecx
    imul $TAPE_DIV7_MAGIC, %rcx, %rcx
    shr $32, %rcx                 /* q1 */
    lea (%rcx,%rcx,8), %r10d
    sub %ecx, %r10d
    sub %ecx, %r10d
    cmp %edi, %r10d
    jne .Lsave_generic
    lea -1(%rcx), %r10d
    cmp $65534, %r10d
    ja .Lsave_generic
    /* d4 = row - f4 -> q4 */
    mov %r14d, %edi
    sub %edx, %edi
    mov %edi, %edx
    imul $TAPE_DIV7_MAGIC, %rdx, %rdx
    shr $32, %rdx                 /* q4 */
    lea (%rdx,%rdx,8), %r10d
    sub %edx, %r10d
    sub %edx, %r10d
    cmp %edi, %r10d
    jne .Lsave_generic
    lea -1(%rdx), %r10d
    cmp $254, %r10d
    ja .Lsave_generic
    /* d6 = row - ty -> q6 */
    mov %r14d, %edi
    sub %esi, %edi
    mov %edi, %esi
    imul $TAPE_DIV7_MAGIC, %rsi, %rsi
    shr $32, %rsi                 /* q6 */
    lea (%rsi,%rsi,8), %r10d
    sub %esi, %r10d
    sub %esi, %r10d
    cmp %edi, %r10d
    jne .Lsave_generic
    lea -1(%rsi), %r10d
    cmp $65534, %r10d
    ja .Lsave_generic
    /* d2 -> q2 */
    mov %r8d, %edi
    imul $TAPE_DIV7_MAGIC, %r8, %r8
    shr $32, %r8                  /* q2 */
    lea (%r8,%r8,8), %r10d
    sub %r8d, %r10d
    sub %r8d, %r10d
    cmp %edi, %r10d
    jne .Lsave_generic
    cmp $255, %r8d
    ja .Lsave_generic
    /* d3 -> q3 */
    mov %r9d, %edi
    imul $TAPE_DIV7_MAGIC, %r9, %r9
    shr $32, %r9                  /* q3 */
    lea (%r9,%r9,8), %r10d
    sub %r9d, %r10d
    sub %r9d, %r10d
    cmp %edi, %r10d
    jne .Lsave_generic
    cmp $255, %r9d
    ja .Lsave_generic
    /* f5 -> b5 */
    mov 20(%rbx), %r11d           /* f5 */
    xor %r10d, %r10d              /* b5 = 0 */
    test %r11d, %r11d
    jz .Lsave_mv_b5_ok
    mov %r11d, %edi
    imul $TAPE_DIV7_MAGIC, %r11, %r11
    shr $32, %r11                 /* q5 */
    lea (%r11,%r11,8), %r10d
    sub %r11d, %r10d
    sub %r11d, %r10d
    cmp %edi, %r10d
    jne .Lsave_generic
    add $TAPE_DELTA_S16_BIAS, %r11d
    cmp %r15d, %r11d
    jbe .Lsave_generic
    sub %r15d, %r11d
    cmp $65535, %r11d
    ja .Lsave_generic
    mov %r11d, %r10d
.Lsave_mv_b5_ok:
    cmp $255, %ecx
    ja .Lsave_mv_wide
    cmp $255, %esi
    ja .Lsave_mv_wide
    movb $TAG_DELTA_MOVE, (%r13)
    mov %cl, 1(%r13)
    mov %r8b, 2(%r13)
    mov %r9b, 3(%r13)
    mov %dl, 4(%r13)
    mov %r10w, 5(%r13)
    mov %sil, 7(%r13)
    add $8, %r13
    jmp .Lsave_next
.Lsave_mv_wide:
    movb $TAG_DELTA_MOVE16, (%r13)
    mov %cx, 1(%r13)
    mov %r8b, 3(%r13)
    mov %r9b, 4(%r13)
    mov %dl, 5(%r13)
    mov %r10w, 6(%r13)
    mov %si, 8(%r13)
    add $10, %r13
    jmp .Lsave_next
.Lsave_zero_edge_move:
    movb $TAG_ZERO_EDGE_MOVE, (%r13)
    inc %r13
    jmp .Lsave_next

/* op == 38: OP_MUTABLE_PHI */
.Lsave_mphi:
    test %r14d, %r14d
    jz .Lsave_common_row
    cmpl $0, 12(%rbx)
    jne .Lsave_common_row
    cmpq $0, 16(%rbx)
    jne .Lsave_common_row
    mov 8(%rbx), %edx             /* right */
    cmp %r14d, %edx
    jae .Lsave_common_row
    mov %r14d, %esi
    sub %edx, %esi                /* row - right */
    cmp $255, %esi
    ja .Lsave_common_row
    mov 24(%rbx), %r8d            /* ty */
    cmp $255, %r8d
    ja .Lsave_common_row
    mov 4(%rbx), %ecx             /* left */
    xor %edi, %edi
    test %ecx, %ecx
    jz .Lsave_mphi_emit
    lea TAPE_DELTA_S16_BIAS(%rcx), %edi
    cmp %r14d, %edi
    jbe .Lsave_common_row
    sub %r14d, %edi
    cmp $65535, %edi
    ja .Lsave_common_row
.Lsave_mphi_emit:
    movb $TAG_DELTA_MPHI, (%r13)
    mov %di, 1(%r13)
    mov %sil, 3(%r13)
    mov %r8b, 4(%r13)
    add $5, %r13
    jmp .Lsave_next

/* op == 46: OP_RETURN_VOID */
.Lsave_ret_void:
    mov 4(%rbx), %rcx
    or 12(%rbx), %rcx
    or 20(%rbx), %rcx
    jnz .Lsave_common_row
    movb $19, (%r13)
    inc %r13
    jmp .Lsave_next

/* op == 59: OP_TOMBSTONE */
.Lsave_tombstone:
    test %r14d, %r14d
    jz .Lsave_common_row
    mov $1, %ecx
    add $TAPE_ROW_BYTES, %rbx
    add $TAPE_STRIDE_WORDS, %r14d
    inc %r15d
.Lsave_tomb_rle:
    cmp %r12, %rbx
    jae .Lsave_tomb_rle_end
    cmp $255, %ecx
    jae .Lsave_tomb_rle_end
    cmpl $TAPE_OP_TOMBSTONE, (%rbx)
    jne .Lsave_tomb_rle_end
    inc %ecx
    add $TAPE_ROW_BYTES, %rbx
    add $TAPE_STRIDE_WORDS, %r14d
    inc %r15d
    jmp .Lsave_tomb_rle
.Lsave_tomb_rle_end:
    cmp $1, %ecx
    je .Lsave_tomb_rle_1
    movw $32897, (%r13)
    mov %cl, 2(%r13)
    add $3, %r13
    cmp %r12, %rbx
    jb .Lsave_loop
    jmp .Lsave_done
.Lsave_tomb_rle_1:
    movb $27, (%r13)
    inc %r13
    cmp %r12, %rbx
    jb .Lsave_loop
    jmp .Lsave_done

/* op in 65..255 (including 106): delta binary op + op=106 special cases */
.Lsave_bin_op:
    cmpl $0, 12(%rbx)
    jne .Lsave_generic
    cmpq $0, 16(%rbx)
    jne .Lsave_generic
    mov 4(%rbx), %ecx             /* left */
    mov 8(%rbx), %edx             /* right */
    mov 24(%rbx), %esi            /* ty */
    test %r14d, %r14d
    jz .Lsave_bin_check_106
    cmp $255, %esi
    ja .Lsave_generic
    cmp %r14d, %ecx
    jae .Lsave_bin_check_106
    cmp %r14d, %edx
    jae .Lsave_bin_check_106
    mov %r14d, %r8d
    sub %ecx, %r8d                /* dl */
    mov %r14d, %r9d
    sub %edx, %r9d                /* dr */
    mov %r8d, %edi
    imul $TAPE_DIV7_MAGIC, %rdi, %rdi
    shr $32, %rdi                 /* ql */
    lea (%rdi,%rdi,8), %r10d
    sub %edi, %r10d
    sub %edi, %r10d
    cmp %r8d, %r10d
    jne .Lsave_bin_check_106
    mov %r9d, %r11d
    imul $TAPE_DIV7_MAGIC, %r11, %r11
    shr $32, %r11                 /* qr */
    lea (%r11,%r11,8), %r10d
    sub %r11d, %r10d
    sub %r11d, %r10d
    cmp %r9d, %r10d
    jne .Lsave_bin_check_106
    test %edi, %edi
    jz .Lsave_bin_check_106
    test %r11d, %r11d
    jz .Lsave_bin_check_106
    cmp $255, %edi
    ja .Lsave_bin16
    cmp $255, %r11d
    ja .Lsave_bin16
    /* Check op == 106 && ty == 1 && dl <= 255 && dr <= 255 exclusion */
    cmp $TAPE_OP_ADD_U32, %eax
    jne .Lsave_bin8_emit
    cmp $TAPE_TY_U32, %esi
    jne .Lsave_bin8_emit
    cmp $255, %r8d
    ja .Lsave_bin8_emit
    cmp $255, %r9d
    jbe .Lsave_bin_106_near
.Lsave_bin8_emit:
    cmp $TAPE_TY_U32, %esi
    je .Lsave_bin8_u32
    cmp $TAPE_TY_BOOL, %esi
    je .Lsave_bin8_bool
    movb $TAG_DELTA_BIN_TY, (%r13)
    mov %al, 1(%r13)
    mov %dil, 2(%r13)
    mov %r11b, 3(%r13)
    mov %sil, 4(%r13)
    add $5, %r13
    jmp .Lsave_next
.Lsave_bin8_u32:
    movb $TAG_DELTA_BIN_U32, (%r13)
    mov %al, 1(%r13)
    mov %dil, 2(%r13)
    mov %r11b, 3(%r13)
    add $4, %r13
    jmp .Lsave_next
.Lsave_bin8_bool:
    movb $TAG_DELTA_BIN_BOOL, (%r13)
    mov %al, 1(%r13)
    mov %dil, 2(%r13)
    mov %r11b, 3(%r13)
    add $4, %r13
    jmp .Lsave_next
.Lsave_bin16:
    cmp $65535, %edi
    ja .Lsave_bin_check_106
    cmp $65535, %r11d
    ja .Lsave_bin_check_106
    /* Check op == 106 && ty == 1 && left <= 65535 && right <= 65535 exclusion */
    cmp $TAPE_OP_ADD_U32, %eax
    jne .Lsave_bin16_emit
    cmp $TAPE_TY_U32, %esi
    jne .Lsave_bin16_emit
    cmp $65535, %ecx
    ja .Lsave_bin16_emit
    cmp $65535, %edx
    jbe .Lsave_bin_check_106
.Lsave_bin16_emit:
    movb $TAG_DELTA_BIN16_TY, (%r13)
    mov %al, 1(%r13)
    mov %di, 2(%r13)
    mov %r11w, 4(%r13)
    mov %sil, 6(%r13)
    add $7, %r13
    jmp .Lsave_next

.Lsave_bin_check_106:
    cmp $TAPE_OP_ADD_U32, %eax
    jne .Lsave_common_row
    cmp $TAPE_TY_U32, %esi
    jne .Lsave_common_row
    cmp %r14d, %ecx
    jae .Lsave_bin_106_u16
    cmp %r14d, %edx
    jae .Lsave_bin_106_u16
    mov %r14d, %r8d
    sub %ecx, %r8d
    mov %r14d, %r9d
    sub %edx, %r9d
    cmp $255, %r8d
    ja .Lsave_bin_106_u16
    cmp $255, %r9d
    ja .Lsave_bin_106_u16
.Lsave_bin_106_near:
    movb $119, (%r13)
    mov %r8b, 1(%r13)
    mov %r9b, 2(%r13)
    add $3, %r13
    jmp .Lsave_next
.Lsave_bin_106_u16:
    cmp $65535, %ecx
    ja .Lsave_common_row
    cmp $65535, %edx
    ja .Lsave_common_row
    mov %ecx, %r8d
    or %edx, %r8d
    cmp $255, %r8d
    jbe .Lsave_common_row
    movb $123, (%r13)
    mov %cx, 1(%r13)
    mov %dx, 3(%r13)
    add $5, %r13
    jmp .Lsave_next

/* Common scalar row: op != 0 && op <= 255 && f3==0 && f4==0 && f5==0 && ty <= 255 */
.Lsave_common_row:
    test %eax, %eax
    jz .Lsave_generic
    cmpl $0, 12(%rbx)
    jne .Lsave_generic
    cmpq $0, 16(%rbx)
    jne .Lsave_generic
    mov 24(%rbx), %esi            /* ty */
    cmp $255, %esi
    ja .Lsave_generic
    mov 4(%rbx), %ecx             /* left */
    mov 8(%rbx), %edx             /* right */
    /* a = kind(left) -> %r8d */
    xor %r8d, %r8d
    test %ecx, %ecx
    jz .Lsave_cr_a_done
    mov $1, %r8d
    cmp $255, %ecx
    jbe .Lsave_cr_a_done
    mov $2, %r8d
    cmp $65535, %ecx
    jbe .Lsave_cr_a_done
    mov $3, %r8d
.Lsave_cr_a_done:
    /* b = kind(right) -> %r9d */
    xor %r9d, %r9d
    test %edx, %edx
    jz .Lsave_cr_b_done
    mov $1, %r9d
    cmp $255, %edx
    jbe .Lsave_cr_b_done
    mov $2, %r9d
    cmp $65535, %edx
    jbe .Lsave_cr_b_done
    mov $3, %r9d
.Lsave_cr_b_done:
    /* fields = 1 | (a << 2) | (b << 4) */
    mov %r9d, %edi
    shl $2, %edi
    or %r8d, %edi
    shl $2, %edi
    or $1, %edi
    test %esi, %esi
    jnz .Lsave_cr_ty_nz
    or $128, %edi
    mov %di, (%r13)
    add $2, %r13
    jmp .Lsave_cr_payload
.Lsave_cr_ty_nz:
    add $4, %edi
    mov %dil, (%r13)
    inc %r13
.Lsave_cr_payload:
    mov %al, (%r13)
    mov %ecx, 1(%r13)
    lea .Lload_widths(%rip), %r10
    movzbl (%r10,%r8), %r8d
    lea 1(%r13,%r8), %r13
    mov %edx, (%r13)
    movzbl (%r10,%r9), %r9d
    add %r9, %r13
    test %esi, %esi
    jz .Lsave_next
    mov %sil, (%r13)
    inc %r13
    jmp .Lsave_next

/* Generic 7-field row */
.Lsave_generic:
    xor %eax, %eax                /* tag */
    xor %ecx, %ecx                /* shift = 0..12 */
    mov %rbx, %rsi
.Lsave_gen_tag:
    mov (%rsi), %edx
    xor %edi, %edi
    test %edx, %edx
    jz .Lsave_gen_k
    mov $1, %edi
    cmp $255, %edx
    jbe .Lsave_gen_k
    mov $2, %edi
    cmp $65535, %edx
    jbe .Lsave_gen_k
    mov $3, %edi
.Lsave_gen_k:
    shl %cl, %edi
    or %edi, %eax
    add $4, %rsi
    add $2, %ecx
    cmp $14, %ecx
    jb .Lsave_gen_tag
    /* Compact 1-byte vs 2-byte tag */
    mov %eax, %edx
    xor $4096, %edx
    add $4, %edx
    cmp $128, %edx
    jae .Lsave_gen_2b
    mov %edx, %ecx
    and $3, %ecx
    cmp $3, %ecx
    jne .Lsave_gen_1b
    cmp $7, %edx
    jae .Lsave_gen_2b
.Lsave_gen_1b:
    mov %dl, (%r13)
    inc %r13
    jmp .Lsave_gen_emit
.Lsave_gen_2b:
    test %r15d, %r15d
    jz .Lsave_gen_2b_raw
    mov %eax, %edx
    and $3, %edx
    cmp $3, %edx
    jne .Lsave_gen_2b_raw
    movb $255, (%r13)
    inc %r13
.Lsave_gen_2b_raw:
    mov %eax, %edx
    and $127, %edx
    or $128, %edx
    mov %eax, %ecx
    shr $7, %ecx
    shl $8, %ecx
    or %ecx, %edx
    mov %dx, (%r13)
    add $2, %r13
.Lsave_gen_emit:
    mov %rbx, %rsi
.Lsave_gen_loop:
    test %eax, %eax
    jz .Lsave_next
    mov %eax, %ecx
    and $3, %ecx
    jz .Lsave_gen_skip
    mov (%rsi), %edx
    cmp $1, %ecx
    je .Lsave_gen_w1
    cmp $2, %ecx
    je .Lsave_gen_w2
    mov %edx, (%r13)
    add $4, %r13
    jmp .Lsave_gen_skip
.Lsave_gen_w1:
    mov %dl, (%r13)
    inc %r13
    jmp .Lsave_gen_skip
.Lsave_gen_w2:
    mov %dx, (%r13)
    add $2, %r13
.Lsave_gen_skip:
    shr $2, %eax
    add $4, %rsi
    jmp .Lsave_gen_loop

slow_tail ds_compiler_save_tape

.section .rodata
.p2align 4
.Lbrace_needles:
    .fill 16, 1, 123
    .fill 16, 1, 125
    .fill 16, 1, 34
    .fill 16, 1, 47
    .fill 16, 1, 39
.p2align 4
.Lload_meta_ops:
    .byte 2, 37, 39, 45
.Lload_ctrl_ops:
    /* ops for low = 7,11,15,19,23,27,31,35,39 */
    .byte 21, 21, 21, 46, 27, 59, 27, 57, 58
    /* incoming for low = 7,11,15,19,23,27,31,35,39 */
    .byte 0, 1, 2, 0, 0, 0, 1, 0, 0
.p2align 4
.Lload_widths:
    .byte 0, 1, 2, 4
    .long 0x00000000, 0x000000ff, 0x0000ffff, 0xffffffff

.p2align 4
.Lload_jt:
    /* 0..3: meta ops */
    .long .Lload_meta - .Lload_jt
    .long .Lload_meta - .Lload_jt
    .long .Lload_meta - .Lload_jt
    .long .Lload_meta - .Lload_jt
    /* 4..39: short_3field (mod 4 == 0,2), short_scalar (mod 4 == 1), fixed_ctrl (mod 4 == 3) */
    .rept 9
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_scalar - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_fixed_ctrl - .Lload_jt
    .endr
    /* 40..67: mod 4 == 0,2 short_3field; mod 4 == 1 short_scalar; mod 4 == 3 arg_short (43..67) */
    .rept 7
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_scalar - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_arg_short - .Lload_jt
    .endr
    /* 68..71: 69 is NOT <= 65 so short_3field; 71 is arg_short */
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_arg_short - .Lload_jt
    /* 72..111: mod 4 == 3 is const_small (75..111), others short_3field */
    .rept 10
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_const_small - .Lload_jt
    .endr
    /* 112..115: 115 is alias_near */
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_alias_near - .Lload_jt
    /* 116..119: 119 is add_near */
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_add_near - .Lload_jt
    /* 120..123: 123 is add_u16 */
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_add_u16 - .Lload_jt
    /* 124..127: 127 is arg_nearby */
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_short_3field - .Lload_jt
    .long .Lload_arg_nearby - .Lload_jt
    /* 128..131: 131 = TAG_DELTA_BIN_U32 */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_bin_u32 - .Lload_jt
    /* 132..135: 135 = TAG_DELTA_BIN_BOOL */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_bin_bool - .Lload_jt
    /* 136..139: 139 = TAG_DELTA_BIN_TY */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_bin_ty - .Lload_jt
    /* 140..143: 143 = TAG_DELTA_BIN16_TY */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_bin16_ty - .Lload_jt
    /* 144..147: 147 = TAG_DELTA_RT_PREV */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_rt_prev - .Lload_jt
    /* 148..151: 151 = TAG_DELTA_RT_NEAR */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_rt_near - .Lload_jt
    /* 152..155: 155 = TAG_DELTA_CALL_PREV */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_call_prev - .Lload_jt
    /* 156..159: 159 = TAG_DELTA_CALL_NONE */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_call_none - .Lload_jt
    /* 160..163: 163 = TAG_DELTA_CALL_NEAR */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_call_near - .Lload_jt
    /* 164..167: 167 = TAG_DELTA_BRANCH8 */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_branch8 - .Lload_jt
    /* 168..171: 171 = TAG_DELTA_BRANCH16 */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_branch16 - .Lload_jt
    /* 172..175: 175 = TAG_DELTA_EDGE_JMP */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_edge_jmp - .Lload_jt
    /* 176..179: 179 = TAG_DELTA_EDGE_MV */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_edge_mv - .Lload_jt
    /* 180..183: 183 = TAG_DELTA_EDGE_PHI */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_edge_phi - .Lload_jt
    /* 184..187: 187 = TAG_DELTA_MOVE */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_move - .Lload_jt
    /* 188..191: 191 = TAG_DELTA_PHI */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_phi - .Lload_jt
    /* 192..195: 195 = TAG_DELTA_ARG16 */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_arg16 - .Lload_jt
    /* 196..199: 199 = TAG_CONST_BYTE */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_const_byte - .Lload_jt
    /* 200..203: 203 = TAG_CONST_U16 */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_const_u16 - .Lload_jt
    /* 204..207: 207 = TAG_CONST_ZERO_U32 */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_const_zero_u32 - .Lload_jt
    /* 208..211: 211 = TAG_CONST_ZERO_BOOL */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_const_zero_bool - .Lload_jt
    /* 212..215: 215 = TAG_DELTA_MPHI */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_mphi - .Lload_jt
    /* 216..219: 219 = TAG_ZERO_EDGE_MOVE */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_zero_edge_move - .Lload_jt
    /* 220..223: 223 = TAG_DELTA_ALIAS_U32 */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_alias_u32 - .Lload_jt
    /* 224..227: 227 = TAG_DELTA_ALIAS16_U32 */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_alias16_u32 - .Lload_jt
    /* 228..231: 231 = TAG_DELTA_MOVE16 */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_move16 - .Lload_jt
    /* 232..251: unused delta tags */
    .rept 5
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_delta_invalid - .Lload_jt
    .endr
    /* 252..255: 255 = TAG_WIDE_GENERIC_ESCAPE */
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_generic_2byte - .Lload_jt
    .long .Lload_wide_generic - .Lload_jt

.p2align 4
.Lsave_jt:
    /* 0..5 */
    .long .Lsave_const - .Lsave_jt
    .long .Lsave_common_row - .Lsave_jt
    .long .Lsave_meta_2 - .Lsave_jt
    .long .Lsave_alias - .Lsave_jt
    .long .Lsave_call - .Lsave_jt
    .long .Lsave_arg_link - .Lsave_jt
    /* 6..20 (15 entries) */
    .rept 15
    .long .Lsave_common_row - .Lsave_jt
    .endr
    /* 21..28 */
    .long .Lsave_block - .Lsave_jt
    .long .Lsave_branch - .Lsave_jt
    .long .Lsave_edge - .Lsave_jt
    .long .Lsave_phi - .Lsave_jt
    .long .Lsave_common_row - .Lsave_jt
    .long .Lsave_common_row - .Lsave_jt
    .long .Lsave_nop - .Lsave_jt
    .long .Lsave_rt_call - .Lsave_jt
    /* 29..35 (7 entries) */
    .rept 7
    .long .Lsave_common_row - .Lsave_jt
    .endr
    /* 36..39 */
    .long .Lsave_edge_move - .Lsave_jt
    .long .Lsave_meta_37 - .Lsave_jt
    .long .Lsave_mphi - .Lsave_jt
    .long .Lsave_meta_39 - .Lsave_jt
    /* 40..44 (5 entries) */
    .rept 5
    .long .Lsave_common_row - .Lsave_jt
    .endr
    /* 45..46 */
    .long .Lsave_meta_45 - .Lsave_jt
    .long .Lsave_ret_void - .Lsave_jt
    /* 47..56 (10 entries) */
    .rept 10
    .long .Lsave_common_row - .Lsave_jt
    .endr
    /* 57..59 */
    .long .Lsave_meta_57 - .Lsave_jt
    .long .Lsave_meta_58 - .Lsave_jt
    .long .Lsave_tombstone - .Lsave_jt
    /* 60..64 (5 entries) */
    .rept 5
    .long .Lsave_common_row - .Lsave_jt
    .endr
    /* 65..255 (191 entries): delta binary ops */
    .rept 191
    .long .Lsave_bin_op - .Lsave_jt
    .endr

.section .note.GNU-stack,"",@progbits
