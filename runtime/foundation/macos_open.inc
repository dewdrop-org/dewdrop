// Fixed-arity call for open without O_CREAT. The x86-64 variadic ABI
// requires the number of vector argument registers in AL.
.text
.globl _ddf_macos_open
_ddf_macos_open:
#if defined(__x86_64__)
    xor %eax, %eax
    jmp _open
#elif defined(__aarch64__)
    b _open
#endif
