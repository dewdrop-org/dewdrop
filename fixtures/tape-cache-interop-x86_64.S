.text

.macro bridge name, target
.globl \name
.type \name,@function
\name:
    jmp \target
.size \name, .-\name
.endm

bridge ds_tape_probe_hot_save, __wrap_ds_compiler_save_tape
bridge ds_tape_probe_hot_load, __wrap_ds_compiler_load_tape
bridge ds_tape_probe_portable_save, __real_ds_compiler_save_tape
bridge ds_tape_probe_portable_load, __real_ds_compiler_load_tape

/* The gate redirects the hot object's two cold jumps here. A wrapper must
 * complete each valid case and may still call the genuine grow helper. */
.globl ds_tape_probe_save_fell_back
.type ds_tape_probe_save_fell_back,@function
ds_tape_probe_save_fell_back:
    mov $97, %edi
    jmp dd_os_exit
.size ds_tape_probe_save_fell_back, .-ds_tape_probe_save_fell_back

.globl ds_tape_probe_load_fell_back
.type ds_tape_probe_load_fell_back,@function
ds_tape_probe_load_fell_back:
    mov $98, %edi
    jmp dd_os_exit
.size ds_tape_probe_load_fell_back, .-ds_tape_probe_load_fell_back

.section .note.GNU-stack,"",%progbits
