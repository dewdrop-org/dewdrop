.text
.globl _main
_main:
#if defined(__x86_64__)
    jmp _ddf_macos_main
#elif defined(__aarch64__)
    b _ddf_macos_main
#endif

#include "macos_open.inc"
