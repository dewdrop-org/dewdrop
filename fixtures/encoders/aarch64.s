.text
add sp, sp, #4095, lsl #12
subs wzr, w2, #4095
add x27, x28, x29, lsr #63
sub w13, w14, w15, asr #31
eor x17, x18, x19, ror #63
mul w28, w29, w30
movz x5, #0xbeef, lsl #48
movk w6, #0xfedc, lsl #16
movn x7, #0xabcd, lsl #32
strb w8, [sp, #4095]
ldr x9, [x10, #32760]
sturh w11, [x12, #-256]
ldur w13, [x14, #255]
stp x29, x30, [sp, #-16]!
ldp x29, x30, [sp], #16
ldp w3, w4, [x5, #252]
b #-134217728
bl #134217724
b.ne #-1048576
cbz x30, #1048572
cbnz w4, #-1048576
br x20
blr x21
ret x30
brk #65535
nop
