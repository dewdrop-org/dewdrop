// Probe-only DWARF for the release bootstrap fixture's audited instruction offsets.
.section .debug_abbrev,"",@progbits
// code, tag, children; attribute/form pairs.
.byte 1, 0x11, 1, 0x25, 8, 3, 8, 0x10, 0x17, 0, 0
.byte 2, 0x24, 0, 3, 8, 0x3e, 0x0b, 0x0b, 0x0b, 0, 0
.byte 3, 0x2e, 1, 3, 8, 0x6e, 8, 0x11, 1, 0x12, 6, 0x40, 0x18, 0, 0
.byte 4, 0x05, 0, 3, 8, 0x49, 0x13, 2, 0x17, 0, 0
.byte 5, 0x34, 0, 3, 8, 0x49, 0x13, 2, 0x17, 0, 0
.byte 0

.macro function name, linkage, size
.byte 3
.asciz "\name"
.asciz "\linkage"
.quad \linkage
.long \size
.byte 1, 0x56  // DW_OP_reg6: rbp
.endm

.macro binding tag, name, loc
.byte \tag
.asciz "\name"
.long .Lu32-.Lunit
.long \loc
.endm

.section .debug_info,"",@progbits
.Lunit:
.long .Lunit_end-.Lunit_start
.Lunit_start:
.short 5
.byte 1, 8
.long 0
.byte 1
.asciz "Dewdrop (P0 compatibility probe)"
.asciz "fixtures/debug/p0/scalar.dew"
.long 0
.Lu32:
.byte 2
.asciz "U32"
.byte 7, 4
function bump, dw_bump, 0x55
binding 4, input, .Lbump_arg
binding 5, doubled, .Lbump_loc
.byte 0
function caller, dw_caller, 0x57
binding 4, input, .Lcall_arg
binding 5, original, .Lcall_loc
binding 5, result, .Lcall_result
.byte 0, 0
.Lunit_end:

.macro location start, end, regop, displacement=0
.byte 7                 // DW_LLE_start_end
.quad \start, \end
.if \regop == 0x91
.byte 2, 0x91         // DW_OP_fbreg
.sleb128 \displacement
.else
.byte 1, \regop
.endif
.byte 0
.endm

.section .debug_loclists,"",@progbits
.long .Lloc_end-.Lloc_header
.Lloc_header:
.short 5
.byte 8, 0
.long 0
.Lbump_arg: location dw_bump+0x12, dw_bump+0x32, 0x53
.Lbump_loc: location dw_bump+0x2d, dw_bump+0x3e, 0x91, -32
.Lcall_arg: location dw_caller+0x12, dw_caller+0x36, 0x53
.Lcall_loc: location dw_caller+0x2c, dw_caller+0x40, 0x91, -32
.Lcall_result: location dw_caller+0x36, dw_caller+0x40, 0x53
.Lloc_end:

.macro source_row address, delta, column, prologue=0
.byte 0, 9, 2             // extended DW_LNE_set_address
.quad \address
.byte 3                  // DW_LNS_advance_line
.sleb128 \delta
.byte 5, \column         // DW_LNS_set_column
.if \prologue
.byte 10                 // DW_LNS_set_prologue_end
.endif
.byte 1                  // DW_LNS_copy
.endm

.macro end_sequence address
.byte 0, 9, 2
.quad \address
.byte 0, 1, 1            // DW_LNE_end_sequence
.endm

.section .debug_line,"",@progbits
.long .Lline_end-.Lline_start
.Lline_start:
.short 5
.byte 8, 0
.long .Lline_program-.Lline_header
.Lline_header:
.byte 1, 1, 1, -5, 14, 13
.byte 0, 1, 1, 1, 1, 0, 0, 0, 1, 0, 0, 1
.byte 1, 1, 8, 1           // directory formats/count
.asciz "fixtures/debug/p0"
.byte 2, 1, 8, 2, 0x0f, 1  // file formats/count
.asciz "scalar.dew"
.byte 0
.Lline_program:
.byte 4, 0               // DW_LNS_set_file (DWARF 5 file index)
source_row dw_bump, 0, 1
source_row dw_bump+0x1a, 1, 5, 1
source_row dw_bump+0x2d, 1, 5
end_sequence dw_bump+0x55
.byte 4, 0
source_row dw_caller, 5, 1
source_row dw_caller+0x1a, 1, 5, 1
source_row dw_caller+0x2c, 1, 5
source_row dw_caller+0x36, 1, 5
end_sequence dw_caller+0x57
.Lline_end:

.macro dwarf_fde start, size, epilogue
.long 2f-1f
1:
.long .Lcie
.quad \start
.quad \size
.byte 0x41, 0x0e, 16, 0x86, 2  // after push rbp: CFA rsp+16, rbp CFA-16
.byte 0x43, 0x0d, 6             // after mov: CFA rbp+16
.byte 0x41, 0x83, 3             // rbx saved at CFA-24
.byte 0x42, 0x8c, 4             // r12 saved at CFA-32
.byte 2, \epilogue-7, 0xcc    // after pop r12
.byte 0x41, 0xc3                // after pop rbx
.byte 0x41, 0xc6, 0x0c, 7, 8   // after pop rbp: CFA rsp+8
.balign 8, 0
2:
.endm

.section .debug_frame,"",@progbits
.Lcie:
.long .Lcie_end-.Lcie_start
.Lcie_start:
.long -1
.byte 4, 0, 8, 0, 1, 0x78, 16
.byte 0x0c, 7, 8, 0x90, 1       // CFA rsp+8, rip CFA-8
.balign 8, 0
.Lcie_end:
dwarf_fde dw_bump, 0x55, 0x52
dwarf_fde dw_caller, 0x57, 0x54
dwarf_fde dw_main, 0x3e, 0x3b
.section .note.GNU-stack,"",@progbits
