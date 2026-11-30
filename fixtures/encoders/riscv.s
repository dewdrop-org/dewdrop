.text
.option norvc
.option norelax
addi x5, x6, -2048
addiw x31, x0, 2047
xori x23, x3, -1
sub x14, x15, x16
sltu x5, x6, x7
sraw x24, x25, x26
mulhsu x29, x30, x31
divuw x18, x19, x20
remu x6, x7, x8
srai x9, x10, 63
slliw x11, x12, 31
lwu x13, -2048(x14)
ld x15, 2047(x16)
sh x18, -2048(x19)
sd x20, 2047(x21)
beq x5, x6, 4094
bltu x8, x9, -4096
jal x1, 1048574
jal x0, -1048576
jalr x2, 127(x3)
lui x4, 0xfffff
auipc x7, 0x12345
fence rw, r
ecall
ebreak
