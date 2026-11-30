.section .rodata
.balign 8

.macro optional_entry slot, symbol
    .weak \symbol
    .globl \slot
    .hidden \slot
\slot:
    .quad \symbol
.endm

optional_entry dd_run_entry, dw_run
optional_entry dd_main_entry, dw_main
optional_entry dd_event_entry, dw_on_event
optional_entry dd_bridge_entry, dw_bridge_entry
optional_entry dd_before_run, dh_before_run
optional_entry dd_compiler_target, dh_requested_target

.section .note.GNU-stack,"",%progbits
