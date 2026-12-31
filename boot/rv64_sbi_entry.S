/* Canonical RV64 S-mode OpenSBI boot shim and direct-mode trap vector.
 *
 * `_start` lives in `.text.boot` so `dewlink --os none --text-base 0x80200000`
 * places it at exact address `0x80200000` (the OpenSBI S-mode payload entry on
 * both QEMU `virt` and StarFive VisionFive 2).
 *
 * OpenSBI S-mode entry contract:
 *   a0 = boot hart ID, a1 = FDT (DTB) physical address, satp = 0, sstatus.SIE = 0
 */

.option norelax

.section .text.boot,"ax",@progbits
.balign 4
.globl _start
_start:
    /* Mask S-mode interrupts during early boot and clear the per-hart tp anchor. */
    csrci   sstatus, 2
    csrw    sie, zero
    mv      tp, zero

    /* Clear BSS [__bss_start, __bss_end) while preserving OpenSBI a0/a1. */
    lla     t0, __bss_start
    lla     t1, __bss_end
    or      t2, t0, t1
    andi    t2, t2, 7
    bnez    t2, .Lbss_byte_loop
.Lbss_word_loop:
    bgeu    t0, t1, .Lbss_done
    sd      zero, 0(t0)
    addi    t0, t0, 8
    j       .Lbss_word_loop
.Lbss_byte_loop:
    bgeu    t0, t1, .Lbss_done
    sb      zero, 0(t0)
    addi    t0, t0, 1
    j       .Lbss_byte_loop
.Lbss_done:

    /* Set 16-byte aligned kernel stack from dewlink's synthesized __stack_top. */
    lla     sp, __stack_top
    andi    sp, sp, -16

    /* Install direct-mode (MODE=0, 4-byte aligned) S-mode trap vector. */
    lla     t0, _rv64_trap_entry
    csrw    stvec, t0

    /* Enter freestanding Dew kernel: kmain(hartid: U64, dtb_addr: U64). */
    call    kmain

.globl _rv64_halt
_rv64_halt:
    csrci   sstatus, 2
    wfi
    j       _rv64_halt

.section .text,"ax",@progbits

/* Direct-mode S-mode trap vector (S-mode-only kernel invariant: traps are taken
 * directly on the current kernel `sp` without a U-mode `sscratch` stack switch).
 * Saves all 16 caller-saved GPRs + sstatus + s0 into a 144-byte (16-byte aligned)
 * frame, and when sstatus.FS != 0 (bits 14:13) also saves caller-saved LP64D FP
 * regs (ft0..ft11, fa0..fa7) + fcsr into an additional 176-byte (16-byte aligned)
 * frame. Calls k_trap_handler(scause, sepc, stval), restores state, and executes sret.
 */
.balign 4
.globl _rv64_trap_entry
_rv64_trap_entry:
    addi    sp, sp, -144
    sd      ra,    0(sp)
    sd      t0,    8(sp)
    sd      t1,   16(sp)
    sd      t2,   24(sp)
    sd      a0,   32(sp)
    sd      a1,   40(sp)
    sd      a2,   48(sp)
    sd      a3,   56(sp)
    sd      a4,   64(sp)
    sd      a5,   72(sp)
    sd      a6,   80(sp)
    sd      a7,   88(sp)
    sd      t3,   96(sp)
    sd      t4,  104(sp)
    sd      t5,  112(sp)
    sd      t6,  120(sp)
    csrr    t0, sstatus
    sd      t0,  128(sp)
    sd      s0,  136(sp)

    /* If sstatus.FS (bits 14:13, mask 0x6000) != 0, save LP64D caller-saved FP regs + fcsr. */
    li      t1, 0x6000
    and     s0, t0, t1
    beqz    s0, .Ltrap_no_fp_save
    addi    sp, sp, -176
    fsd     ft0,    0(sp)
    fsd     ft1,    8(sp)
    fsd     ft2,   16(sp)
    fsd     ft3,   24(sp)
    fsd     ft4,   32(sp)
    fsd     ft5,   40(sp)
    fsd     ft6,   48(sp)
    fsd     ft7,   56(sp)
    fsd     fa0,   64(sp)
    fsd     fa1,   72(sp)
    fsd     fa2,   80(sp)
    fsd     fa3,   88(sp)
    fsd     fa4,   96(sp)
    fsd     fa5,  104(sp)
    fsd     fa6,  112(sp)
    fsd     fa7,  120(sp)
    fsd     ft8,  128(sp)
    fsd     ft9,  136(sp)
    fsd     ft10, 144(sp)
    fsd     ft11, 152(sp)
    frcsr   t1
    sd      t1,   160(sp)
.Ltrap_no_fp_save:

    csrr    a0, scause
    csrr    a1, sepc
    csrr    a2, stval
    call    k_trap_handler

    /* Restore caller-saved FP state if it was saved on entry. */
    beqz    s0, .Ltrap_no_fp_restore
    ld      t1,   160(sp)
    fscsr   t1
    fld     ft0,    0(sp)
    fld     ft1,    8(sp)
    fld     ft2,   16(sp)
    fld     ft3,   24(sp)
    fld     ft4,   32(sp)
    fld     ft5,   40(sp)
    fld     ft6,   48(sp)
    fld     ft7,   56(sp)
    fld     fa0,   64(sp)
    fld     fa1,   72(sp)
    fld     fa2,   80(sp)
    fld     fa3,   88(sp)
    fld     fa4,   96(sp)
    fld     fa5,  104(sp)
    fld     fa6,  112(sp)
    fld     fa7,  120(sp)
    fld     ft8,  128(sp)
    fld     ft9,  136(sp)
    fld     ft10, 144(sp)
    fld     ft11, 152(sp)
    addi    sp, sp, 176
.Ltrap_no_fp_restore:

    /* Restore s0 and sstatus with SIE=0 so interrupts stay masked until sret. */
    ld      s0,  136(sp)
    ld      t0,  128(sp)
    andi    t0,  t0, -3
    csrw    sstatus, t0
    csrw    sepc, a0
    ld      ra,    0(sp)
    ld      t0,    8(sp)
    ld      t1,   16(sp)
    ld      t2,   24(sp)
    ld      a0,   32(sp)
    ld      a1,   40(sp)
    ld      a2,   48(sp)
    ld      a3,   56(sp)
    ld      a4,   64(sp)
    ld      a5,   72(sp)
    ld      a6,   80(sp)
    ld      a7,   88(sp)
    ld      t3,   96(sp)
    ld      t4,  104(sp)
    ld      t5,  112(sp)
    ld      t6,  120(sp)
    addi    sp, sp, 144
    sret

/* Weak default trap handler: issue SBI SRST shutdown (SYSTEM_FAILURE),
 * fall back to legacy SBI shutdown (EID=0x08), then halt. */
.balign 4
.weak k_trap_handler
k_trap_handler:
    li      a0, 0               /* SRST reset_type = SHUTDOWN (0) */
    li      a1, 1               /* SRST reset_reason = SYSTEM_FAILURE (1) */
    li      a6, 0               /* FID = 0 */
    li      a7, 0x53525354      /* EID = SRST ("SRST") */
    ecall
    li      a6, 0
    li      a7, 0x08            /* Legacy SBI_SHUTDOWN fallback */
    ecall
    tail    _rv64_halt

/* Generic SBI ecall helper callable from freestanding Dew:
 *   sbi_ecall(arg0: U64, arg1: U64, arg2: U64, fid: U64, eid: U64) -> I64
 * Returns sbiret.error in a0 (0 == SBI_SUCCESS).
 */
.balign 4
.globl sbi_ecall
sbi_ecall:
    mv      a7, a4
    mv      a6, a3
    ecall
    ret
