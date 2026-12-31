/* Linux riscv64 compiler-host fast paths. LLD wraps calls from outside the
 * Dew runtime object. The Dew implementations handle the slow paths.
 * All memory accesses are strictly naturally aligned for RV64IMAFD cores
 * (e.g. SiFive U74-MC) and preserve all live argument registers (a0..a{k-1})
 * of each wrapped function on every slow-path branch (unused caller-saved
 * a{k}..a7 registers may be used as scratch, e.g. a2/a3 in 2-arg
 * ds_compiler_unalias and a5 in 3-arg ds_compiler_append_code).
 * See runtime/checked/layout.md and runtime/driver/layout.md for offsets. */
.text

.macro fast_entry name
    .globl __wrap_\name
    .type __wrap_\name,@function
__wrap_\name:
.endm

.macro slow_tail name
.Lslow_\name:
    tail __real_\name
    .size __wrap_\name, .-__wrap_\name
.endm

.macro passthrough name
    .p2align 2
    fast_entry \name
    tail __real_\name
    .size __wrap_\name, .-__wrap_\name
.endm

/* t0 receives dd_checked_state after verifying single-thread owner. */
.macro context slow
    lla t0, dd_checked_state
    beqz tp, \slow
    ld t1, 48(t0)
    bne t1, tp, \slow
.endm

/* t0 receives a live whole-array slot after validating its generation. */
.macro slot slow
    sext.w t1, a0
    li t2, -1
    bne t1, t2, \slow
    context \slow
    srli t1, a0, 32
    andi t2, t1, 255
    slli t2, t2, 5
    addi t0, t0, 512
    add t0, t0, t2
    not t1, t1
    sext.w t1, t1
    beqz t1, \slow
    lw t2, 8(t0)
    bne t1, t2, \slow
.endm

.p2align 2
fast_entry dd_view_get
    slot .Lslow_dd_view_get
    lw t4, 4(t0)
    slli t4, t4, 34
    bltz t4, .Lslow_dd_view_get
    lwu t1, 0(t0)
    slli t3, a1, 32
    srli t3, t3, 32
    bgeu t3, t1, .Lslow_dd_view_get
    ld t2, 16(t0)
    slli t3, t3, 2
    add t2, t2, t3
    lw a0, 0(t2)
    ret
slow_tail dd_view_get

.p2align 2
fast_entry ds_compiler_word_pair
    slot .Lslow_ds_compiler_word_pair
    lw t4, 4(t0)
    slli t4, t4, 34
    bltz t4, .Lslow_ds_compiler_word_pair
    lwu t1, 0(t0)
    slli t3, a1, 32
    srli t3, t3, 32
    addi t4, t3, 1
    bgeu t4, t1, .Lslow_ds_compiler_word_pair
    ld t2, 16(t0)
    slli t3, t3, 2
    add t2, t2, t3
    lwu a0, 0(t2)
    lwu t1, 4(t2)
    slli t1, t1, 32
    or a0, a0, t1
    ret
slow_tail ds_compiler_word_pair

.p2align 2
fast_entry dd_view_set
    slot .Lslow_dd_view_set
    lw t4, 4(t0)
    slli t4, t4, 34
    bltz t4, .Lslow_dd_view_set
    lwu t1, 0(t0)
    slli t3, a1, 32
    srli t3, t3, 32
    bgeu t3, t1, .Lslow_dd_view_set
    ld t2, 16(t0)
    slli t3, t3, 2
    add t2, t2, t3
    sw a2, 0(t2)
    mv a0, a2
    ret
slow_tail dd_view_set

.p2align 2
fast_entry dd_view_push
    slot .Lslow_dd_view_push
    lw t4, 4(t0)
    slli t4, t4, 34
    bltz t4, .Lslow_dd_view_push
    lw t1, 0(t0)
    lw t2, 12(t0)
    bgeu t1, t2, .Lslow_dd_view_push
    ld t3, 16(t0)
    slli t4, t1, 32
    srli t4, t4, 30
    add t3, t3, t4
    sw a1, 0(t3)
    addiw t2, t1, 1
    sw t2, 0(t0)
    mv a0, t1
    ret
slow_tail dd_view_push

.p2align 2
fast_entry dd_view_len
    slot .Lslow_dd_view_len
    lw a0, 0(t0)
    ret
slow_tail dd_view_len

.p2align 2
fast_entry dd_view_probe
    slot .Lslow_dd_view_probe
    mv a0, t0
    ret
slow_tail dd_view_probe

.p2align 2
fast_entry dd_get
    context .Lslow_dd_get
    lwu t1, 0(t0)
    slli t2, a0, 32
    srli t2, t2, 32
    bgeu t2, t1, .Lslow_dd_get
    slli t2, t2, 5
    addi t0, t0, 512
    add t0, t0, t2
    lw t4, 4(t0)
    slli t4, t4, 34
    bltz t4, .Lslow_dd_get
    lwu t1, 0(t0)
    slli t3, a1, 32
    srli t3, t3, 32
    bgeu t3, t1, .Lslow_dd_get
    ld t2, 16(t0)
    slli t3, t3, 2
    add t2, t2, t3
    lw a0, 0(t2)
    ret
slow_tail dd_get

.p2align 2
fast_entry dd_set
    context .Lslow_dd_set
    lwu t1, 0(t0)
    slli t2, a0, 32
    srli t2, t2, 32
    bgeu t2, t1, .Lslow_dd_set
    slli t2, t2, 5
    addi t0, t0, 512
    add t0, t0, t2
    lw t4, 4(t0)
    slli t4, t4, 34
    bltz t4, .Lslow_dd_set
    lwu t1, 0(t0)
    slli t3, a1, 32
    srli t3, t3, 32
    bgeu t3, t1, .Lslow_dd_set
    ld t2, 16(t0)
    slli t3, t3, 2
    add t2, t2, t3
    sw a2, 0(t2)
    mv a0, a2
    ret
slow_tail dd_set

passthrough dd_push
passthrough dd_array_length
passthrough dd_slot_probe
passthrough dd_borrow_array
passthrough dd_ref_get
passthrough dd_ref_set

.p2align 2
fast_entry ds_compiler_reset_words
    slot .Lslow_ds_compiler_reset_words
    lw t4, 4(t0)
    slli t4, t4, 34
    bltz t4, .Lslow_ds_compiler_reset_words
    lwu t1, 0(t0)
    slli t3, a1, 32
    srli t3, t3, 32
    bltu t1, t3, .Lslow_ds_compiler_reset_words
    sw t3, 0(t0)
    li a0, 0
    ret
slow_tail ds_compiler_reset_words

.p2align 2
fast_entry ds_compiler_unalias
    slot .Lslow_ds_compiler_unalias
    lw t4, 4(t0)
    slli t4, t4, 34
    bltz t4, .Lslow_ds_compiler_unalias
    lwu t1, 0(t0)           /* len (u64) */
    ld t2, 16(t0)           /* base */
    slli t3, a1, 32
    srli t3, t3, 32         /* cur (u64) */
    bgeu t3, t1, .Lslow_ds_compiler_unalias
    li t6, 1
    bleu t3, t6, .Luna_done
    li a2, 613566757        /* TAPE_DIV7_MAGIC */
    mul t5, t3, a2
    srli t5, t5, 32
    slli t6, t5, 3
    sub t6, t6, t5
    bne t6, t3, .Lslow_ds_compiler_unalias
    slli t4, t3, 2
    add t4, t2, t4
    lwu t5, 0(t4)
    li t6, 3
    beq t5, t6, .Luna_enter_loop
    li t6, 51
    beq t5, t6, .Luna_enter_loop
    li t6, 4
    beq t5, t6, .Luna_enter_loop
    sext.w a0, t3
    ret
.Luna_enter_loop:
    mv t0, t1
.Luna_loop:
    li t6, 3
    beq t5, t6, .Luna_alias
    li t6, 51
    beq t5, t6, .Luna_alias
    li t6, 4
    bne t5, t6, .Luna_done
    addi t6, t3, 6
    bgeu t6, t1, .Lslow_ds_compiler_unalias
    lw t5, 20(t4)           /* signed 32-bit; negative means folded alias */
    bgez t5, .Luna_done
    slli t6, t5, 33         /* bit 30 -> sign bit; 0xC0000000+ is HOME_CALL_XMM_TAG */
    bltz t6, .Luna_done
    lwu t6, 24(t4)
    addi t6, t6, -32
    li a3, 16
    bleu t6, a3, .Luna_done
    beqz t0, .Lslow_ds_compiler_unalias
    addi t0, t0, -1
    slli t5, t5, 33
    srli t3, t5, 33
    j .Luna_next
.Luna_alias:
    beqz t0, .Lslow_ds_compiler_unalias
    addi t0, t0, -1
    addi t6, t3, 1
    bgeu t6, t1, .Lslow_ds_compiler_unalias
    lwu t3, 4(t4)
.Luna_next:
    bgeu t3, t1, .Lslow_ds_compiler_unalias
    li t6, 1
    bleu t3, t6, .Luna_done
    mul t5, t3, a2
    srli t5, t5, 32
    slli t6, t5, 3
    sub t6, t6, t5
    bne t6, t3, .Lslow_ds_compiler_unalias
    slli t4, t3, 2
    add t4, t2, t4
    lwu t5, 0(t4)
    j .Luna_loop
.Luna_done:
    sext.w a0, t3
    ret
slow_tail ds_compiler_unalias

.p2align 2
fast_entry dd_enter
    context .Lslow_dd_enter
    lwu t1, 12(t0)
    li t2, 32
    bgeu t1, t2, .Lslow_dd_enter
    slli t3, a0, 32
    snez t3, t3
    add t2, t0, t1
    sb t3, 64(t2)
    addiw t1, t1, 1
    sw t1, 12(t0)
    li a0, 0
    ret
slow_tail dd_enter

.p2align 2
fast_entry dd_leave
    context .Lslow_dd_leave
    lwu t1, 12(t0)
    beqz t1, .Lslow_dd_leave
    addi t1, t1, -1
    sw t1, 12(t0)
    add t2, t0, t1
    sb zero, 64(t2)
    li a0, 0
    ret
slow_tail dd_leave

.p2align 2
fast_entry dd_mark
    andi t1, sp, 15
    bnez t1, .Lslow_dd_mark
    context .Lslow_dd_mark
    lw a0, 0(t0)
    ret
slow_tail dd_mark

.p2align 2
fast_entry dd_mark_impl
    context .Lslow_dd_mark_impl
    lw a0, 0(t0)
    ret
slow_tail dd_mark_impl

.p2align 2
fast_entry dd_restore
    context .Lslow_dd_restore
    lwu t1, 0(t0)           /* top */
    slli t2, a0, 32
    srli t2, t2, 32         /* mark */
    bltu t1, t2, .Lslow_dd_restore
    beq t1, t2, .Lrestore_done
    slli t3, t1, 5
    addi t3, t3, 512
    add t3, t0, t3
.Lrestore_inline:
    addi t3, t3, -32
    ld t4, 24(t3)
    bnez t4, .Lslow_dd_restore
    addi t1, t1, -1
    sw zero, 8(t3)
    sw t1, 0(t0)
    bne t1, t2, .Lrestore_inline
.Lrestore_done:
    li a0, 0
    ret
slow_tail dd_restore

.p2align 2
fast_entry ds_compiler_append_tape_row
    slot .Lslow_ds_compiler_append_tape_row
    lw t4, 4(t0)
    slli t4, t4, 34
    bltz t4, .Lslow_ds_compiler_append_tape_row
    lwu t1, 0(t0)
    lwu t2, 12(t0)
    addi t3, t1, 7
    bltu t2, t3, .Lslow_ds_compiler_append_tape_row
    ld t4, 16(t0)
    slli t5, t1, 2
    add t4, t4, t5
    sw a1, 0(t4)
    srli t6, a1, 32
    sw t6, 4(t4)
    sw a2, 8(t4)
    srli t6, a2, 32
    sw t6, 12(t4)
    sw a3, 16(t4)
    srli t6, a3, 32
    sw t6, 20(t4)
    sw a4, 24(t4)
    sw t3, 0(t0)
    sext.w a0, t1
    ret
slow_tail ds_compiler_append_tape_row

.p2align 2
fast_entry ds_compiler_append_code
    slot .Lslow_ds_compiler_append_code
    lw t4, 4(t0)
    slli t4, t4, 34
    bltz t4, .Lslow_ds_compiler_append_code
    slli t1, a2, 32
    srli t1, t1, 32         /* count (u64) */
    addi t2, t1, -1
    li t3, 3
    bltu t3, t2, .Lslow_ds_compiler_append_code
    lwu t2, 0(t0)           /* words */
    li t3, 2
    bltu t2, t3, .Lslow_ds_compiler_append_code
    ld t3, 16(t0)           /* base */
    lwu t4, 0(t3)           /* byte_pos */
    add t5, t4, t1          /* new_bytes */
    li t6, 1
    slli t6, t6, 32
    bgeu t5, t6, .Lslow_ds_compiler_append_code
    addi t6, t4, 3
    srli t6, t6, 2
    addi t6, t6, 2
    bne t6, t2, .Lslow_ds_compiler_append_code
    addi t6, t5, 3
    srli t6, t6, 2
    addi t6, t6, 2          /* new_words */
    lwu a5, 12(t0)          /* cap */
    bltu a5, t6, .Lslow_ds_compiler_append_code
    /* Keep only count bytes of a1 into a6. */
    slli a6, t1, 3          /* count * 8 */
    li a7, 64
    sub a7, a7, a6
    sll a6, a1, a7
    srl a6, a6, a7
    srli a5, t4, 2
    slli a5, a5, 2
    add a5, t3, a5
    addi a5, a5, 8          /* word_ptr */
    andi a7, t4, 3
    bnez a7, .Lappend_unaligned
    sw a6, 0(a5)
    j .Lappend_commit
.Lappend_unaligned:
    slli a7, a7, 3          /* bit_shift (8, 16, or 24) */
    sll a3, a6, a7
    lwu a4, 0(a5)
    or a4, a4, a3
    sw a4, 0(a5)
    beq t6, t2, .Lappend_commit
    li a3, 32
    sub a3, a3, a7
    srl a6, a6, a3
    sw a6, 4(a5)
.Lappend_commit:
    sw t5, 0(t3)
    sw t6, 0(t0)
    sext.w a0, t4
    ret
slow_tail ds_compiler_append_code

.p2align 2
fast_entry ds_compiler_row_mask
    slot .Lslow_ds_compiler_row_mask
    lw t4, 4(t0)
    slli t4, t4, 34
    bltz t4, .Lslow_ds_compiler_row_mask
    bnez a3, .Lslow_ds_compiler_row_mask
    lwu t1, 0(t0)           /* words */
    slli t2, a1, 32
    srli t2, t2, 32         /* start */
    bltu t1, t2, .Lslow_ds_compiler_row_mask
    slli t3, a4, 32
    srli t3, t3, 32         /* above */
    li t4, 128
    bltu t3, t4, .Lslow_ds_compiler_row_mask
    sext.w a5, a4
    li t4, -1
    bne a5, t4, .Lrm_above_ready
    addi t3, t3, 1          /* U32_MAX disables the >= above match */
.Lrm_above_ready:
    li t4, 64
    ld t5, 16(t0)           /* base */
    slli t1, t1, 2
    add t1, t5, t1          /* stop_ptr */
    slli t2, t2, 2
    add t5, t5, t2          /* ptr */
    li a0, 0                /* mask = 0 */
    bgeu t5, t1, .Lrm_done
    li t2, 1                /* bit = 1 */
    li t6, 1
    slli t6, t6, 32         /* bit stop (1 << 32) */
.Lrm_loop:
    lwu a5, 0(t5)
    bgeu a5, t3, .Lrm_hit
    bgeu a5, t4, .Lrm_next
    srl a6, a2, a5
    andi a6, a6, 1
    beqz a6, .Lrm_next
.Lrm_hit:
    or a0, a0, t2
.Lrm_next:
    addi t5, t5, 28
    slli t2, t2, 1
    bgeu t5, t1, .Lrm_done
    bne t2, t6, .Lrm_loop
.Lrm_done:
    sext.w a0, a0
    ret
slow_tail ds_compiler_row_mask

/* t0 receives the most recently used source window descriptor. */
.macro scanner_window
    lla t0, dh_options
    lwu t1, 128(t0)
    slli t1, t1, 4
    addi t0, t0, 96
    add t0, t0, t1
.endm

.p2align 2
fast_entry dh_source_byte
    scanner_window
    lwu t1, 0(t0)
    slli t2, a0, 32
    srli t2, t2, 32
    sub t2, t2, t1
    slli t2, t2, 32
    srli t2, t2, 32
    lwu t3, 4(t0)
    bgeu t2, t3, .Lslow_dh_source_byte
    ld t4, 8(t0)
    add t4, t4, t2
    lbu a0, 0(t4)
    ret
slow_tail dh_source_byte

/* Compute readable span in current window:
 * t4 = window base - win_start, t2 = cur (u64), t3 = clipped_end (u64), t5 = limit (u64). */
.macro scanner_span slow
    slli t2, a0, 32
    srli t2, t2, 32
    slli t5, a1, 32
    srli t5, t5, 32
    bgeu t2, t5, \slow
    scanner_window
    lwu t1, 0(t0)           /* win_start */
    sub t3, t2, t1
    slli t3, t3, 32
    srli t3, t3, 32
    lwu t6, 4(t0)           /* win_len */
    bgeu t3, t6, \slow
    ld t4, 8(t0)
    sub t4, t4, t1          /* biased base */
    add t3, t1, t6          /* win_end */
    bleu t3, t5, 1f
    mv t3, t5
1:
.endm

.macro word_scanner name, letters
    .p2align 2
    fast_entry \name
    scanner_span .Lslow_\name
    li a5, 9
    li a6, 95
.if \letters
    li a7, 25
.endif
.Lscan_\name:
    add t0, t4, t2
    lbu t1, 0(t0)
    addi t6, t1, -48
    slli t6, t6, 32
    srli t6, t6, 32
    bleu t6, a5, .Lnext_\name
    beq t1, a6, .Lnext_\name
.if \letters
    ori t6, t1, 32
    addi t6, t6, -97
    slli t6, t6, 32
    srli t6, t6, 32
    bleu t6, a7, .Lnext_\name
.endif
    sext.w a0, t2
    ret
.Lnext_\name:
    addi t2, t2, 1
    bltu t2, t3, .Lscan_\name
    bne t2, t5, .Lslow_\name
    sext.w a0, t2
    ret
    slow_tail \name
.endm

word_scanner dh_source_digit_end, 0
word_scanner dh_source_word_end, 1

.p2align 2
fast_entry dh_source_layout_end
    scanner_span .Lslow_dh_source_layout_end
    li a5, 32
    li a6, 47
    li a7, (1<<32)|(1<<9)|(1<<10)|(1<<13)
.Lscan_layout:
    add t0, t4, t2
    lbu t1, 0(t0)
    bltu a5, t1, .Llayout_nonspace
    srl t6, a7, t1
    andi t6, t6, 1
    beqz t6, .Llayout_end
    addi t2, t2, 1
    bltu t2, t3, .Lscan_layout
    bne t2, t5, .Lslow_dh_source_layout_end
    j .Llayout_end
.Llayout_nonspace:
    beq t1, a6, .Lslow_dh_source_layout_end
.Llayout_end:
    sext.w a0, t2
    ret
slow_tail dh_source_layout_end

.p2align 2
fast_entry dh_source_short_key
    tail dh_source_short_key_portable
    .size __wrap_dh_source_short_key, .-__wrap_dh_source_short_key

fast_entry dh_source_name_hash64
    slli t2, a0, 32
    srli t2, t2, 32
    slli t5, a1, 32
    srli t5, t5, 32
    bgeu t2, t5, .Lhash64_empty
    scanner_span .Lslow_dh_source_name_hash64
    bltu t3, t5, .Lslow_dh_source_name_hash64
    li a0, 0xcbf29ce484222325
    li t6, 0x00000100000001b3
.Lhash64_loop:
    add t0, t4, t2
    lbu t1, 0(t0)
    xor a0, a0, t1
    mul a0, a0, t6
    addi t2, t2, 1
    bltu t2, t5, .Lhash64_loop
    ret
.Lhash64_empty:
    li a0, 0xcbf29ce484222325
    ret
slow_tail dh_source_name_hash64

.p2align 2
fast_entry dh_source_brace_special
    scanner_span .Lslow_dh_source_brace_special
    li a2, 123
    li a3, 125
    li a4, 34
    li a5, 47
    li a6, 39
.Lbrace_loop:
    add t0, t4, t2
    lbu t1, 0(t0)
    beq t1, a2, .Lbrace_found
    beq t1, a3, .Lbrace_found
    beq t1, a4, .Lbrace_found
    beq t1, a5, .Lbrace_found
    beq t1, a6, .Lbrace_found
    addi t2, t2, 1
    bltu t2, t3, .Lbrace_loop
    bltu t2, t5, .Lslow_dh_source_brace_special
.Lbrace_found:
    sext.w a0, t2
    ret
slow_tail dh_source_brace_special

.p2align 2
fast_entry dh_source_scan_token
    scanner_span .Lslow_dh_source_scan_token
    li a5, 32
    li a6, 47
    li a7, (1<<32)|(1<<9)|(1<<10)|(1<<13)
.Ltok_ws:
    add t0, t4, t2
    lbu t1, 0(t0)
    bltu a5, t1, .Ltok_start
    srl t6, a7, t1
    andi t6, t6, 1
    beqz t6, .Ltok_start
    addi t2, t2, 1
    bltu t2, t3, .Ltok_ws
    j .Lslow_dh_source_scan_token
.Ltok_start:
    beq t1, a6, .Lslow_dh_source_scan_token
    mv a2, t2               /* start = t2 */
    addi t2, t2, 1
    /* Check identifier start: [A-Za-z_] */
    ori t6, t1, 32
    addi t6, t6, -97
    slli t6, t6, 32
    srli t6, t6, 32
    li a3, 25
    bleu t6, a3, .Ltok_ident_check
    li a4, 95
    beq t1, a4, .Ltok_ident
    /* Check digit: [0-9] */
    addi t6, t1, -48
    slli t6, t6, 32
    srli t6, t6, 32
    li a3, 9
    bleu t6, a3, .Ltok_num
    /* Reject quotes and '#' */
    li a3, 39
    beq t1, a3, .Lslow_dh_source_scan_token
    li a3, 34
    beq t1, a3, .Lslow_dh_source_scan_token
    li a3, 35
    beq t1, a3, .Lslow_dh_source_scan_token
    li a3, 124
    beq t1, a3, .Ltok_pair
    li a3, 64
    bgeu t1, a3, .Ltok_done
    li a7, (1<<33)|(1<<38)|(1<<42)|(1<<45)|(1<<46)|(1<<58)|(1<<60)|(1<<61)|(1<<62)
    srl t6, a7, t1
    andi t6, t6, 1
    beqz t6, .Ltok_done
.Ltok_pair:
    bgeu t2, t3, .Ltok_pair_end
    add t0, t4, t2
    lbu t6, 0(t0)
    li a3, 46
    beq t1, a3, .Ltok_dot
    li a3, 61
    beq t1, a3, .Ltok_eq
    li a3, 45
    beq t1, a3, .Ltok_minus
    li a3, 33
    beq t1, a3, .Ltok_bang
    li a3, 60
    beq t1, a3, .Ltok_angle
    li a3, 62
    beq t1, a3, .Ltok_angle
    /* ':', '&', '|', '*' pair with themselves */
    bne t1, t6, .Ltok_done
    addi t2, t2, 1
    j .Ltok_done
.Ltok_dot:
    li a3, 46
    beq t6, a3, .Lslow_dh_source_scan_token
    j .Ltok_done
.Ltok_eq:
    li a3, 61
    beq t6, a3, .Ltok_pair_inc
    li a3, 62
    beq t6, a3, .Ltok_pair_inc
    j .Ltok_done
.Ltok_minus:
    li a3, 62
    beq t6, a3, .Ltok_pair_inc
    j .Ltok_done
.Ltok_bang:
    li a3, 61
    beq t6, a3, .Ltok_pair_inc
    j .Ltok_done
.Ltok_angle:
    beq t1, t6, .Ltok_pair_inc
    li a3, 61
    beq t6, a3, .Ltok_pair_inc
    j .Ltok_done
.Ltok_pair_inc:
    addi t2, t2, 1
    j .Ltok_done
.Ltok_pair_end:
    bne t2, t5, .Lslow_dh_source_scan_token
    j .Ltok_done
.Ltok_ident_check:
    li a3, 98               /* 'b' */
    beq t1, a3, .Ltok_b
    li a3, 119              /* 'w' */
    beq t1, a3, .Ltok_bw
    li a3, 102              /* 'f' */
    bne t1, a3, .Ltok_ident
.Ltok_bw:
    bgeu t2, t3, .Ltok_bw_end
    add t0, t4, t2
    lbu t6, 0(t0)
    li a3, 34               /* '"' */
    beq t6, a3, .Lslow_dh_source_scan_token
    j .Ltok_ident
.Ltok_b:
    bgeu t2, t3, .Ltok_bw_end
    add t0, t4, t2
    lbu t6, 0(t0)
    li a3, 34               /* '"' */
    beq t6, a3, .Lslow_dh_source_scan_token
    li a3, 39               /* '\'' */
    beq t6, a3, .Lslow_dh_source_scan_token
    j .Ltok_ident
.Ltok_bw_end:
    bne t2, t5, .Lslow_dh_source_scan_token
    j .Ltok_done
.Ltok_ident:
    li a3, 9
    li a4, 95
    li a5, 25
.Ltok_id_loop:
    bgeu t2, t3, .Ltok_id_end
    add t0, t4, t2
    lbu t1, 0(t0)
    addi t6, t1, -48
    slli t6, t6, 32
    srli t6, t6, 32
    bleu t6, a3, .Ltok_id_next
    beq t1, a4, .Ltok_id_next
    ori t6, t1, 32
    addi t6, t6, -97
    slli t6, t6, 32
    srli t6, t6, 32
    bleu t6, a5, .Ltok_id_next
    j .Ltok_done
.Ltok_id_next:
    addi t2, t2, 1
    j .Ltok_id_loop
.Ltok_id_end:
    bne t2, t5, .Lslow_dh_source_scan_token
    j .Ltok_done
.Ltok_num:
    li a3, 9
    li a4, 117              /* 'u' */
    li a5, 105              /* 'i' */
    li a6, 46               /* '.' */
    li a7, 95               /* '_' */
.Ltok_num_loop:
    bgeu t2, t3, .Ltok_num_end
    add t0, t4, t2
    lbu t1, 0(t0)
    addi t6, t1, -48
    slli t6, t6, 32
    srli t6, t6, 32
    bleu t6, a3, .Ltok_num_next
    beq t1, a4, .Ltok_num_to_id
    beq t1, a5, .Ltok_num_to_id
    beq t1, a6, .Lslow_dh_source_scan_token
    beq t1, a7, .Lslow_dh_source_scan_token
    ori t6, t1, 32
    addi t6, t6, -97
    slli t6, t6, 32
    srli t6, t6, 32
    li t0, 25
    bleu t6, t0, .Lslow_dh_source_scan_token
    j .Ltok_done
.Ltok_num_to_id:
    addi t2, t2, 1
    j .Ltok_ident
.Ltok_num_next:
    addi t2, t2, 1
    j .Ltok_num_loop
.Ltok_num_end:
    bne t2, t5, .Lslow_dh_source_scan_token
.Ltok_done:
    slli a0, t2, 32
    or a0, a0, a2
    ret
.Lslow_dh_source_scan_token:
    li a0, 1
    slli a0, a0, 32
    addi a0, a0, -1
    ret
    .size __wrap_dh_source_scan_token, .-__wrap_dh_source_scan_token

passthrough ds_compiler_clean_tape
passthrough ds_compiler_clean_tape_items
passthrough ds_compiler_load_tape
passthrough ds_compiler_load_tape_items
passthrough ds_compiler_save_tape
passthrough ds_compiler_save_tape_items
passthrough ds_compiler_append_tape_item
passthrough ds_compiler_item_mask
passthrough ds_compiler_unalias_item
passthrough dd_ref_probe
passthrough dd_array
passthrough ds_compiler_append_zeros
passthrough ds_compiler_copy_words
passthrough dd_recur_enter
passthrough dd_recur_leave
