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

/* r10 receives the command context. Leave all argument registers intact. */
.macro context slow
    lea dd_checked_state(%rip), %r10
    mov %fs:0, %rax
    test %rax, %rax
    je \slow
    cmp %rax, 48(%r10)
    jne \slow
.endm

/* r10 receives a live whole-array slot, after validating its generation. */
.macro slot slow
    cmpl $-1, %edi
    jne \slow
    context \slow
    mov %rdi, %rax
    shr $32, %rax
    mov %eax, %r11d
    and $127, %r11d
    cmp $80, %r11d
    jae \slow
    shl $5, %r11d
    lea 512(%r10,%r11), %r10
    not %eax
    cmp %eax, 8(%r10)
    jne \slow
.endm

.p2align 4
fast_entry dd_view_get
    slot .Lslow_dd_view_get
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
fast_entry ds_compiler_append_code
    slot .Lslow_ds_compiler_append_code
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

.section .note.GNU-stack,"",@progbits
