#if defined(__APPLE__)
.section __TEXT,__const
#define TASK_OPTIONS _dd_task_option_names
#elif defined(_WIN32)
.section .rdata,"dr"
#define TASK_OPTIONS dd_task_option_names
#else
.section .rodata
#define TASK_OPTIONS dd_task_option_names
#endif

.balign 32
.globl TASK_OPTIONS
TASK_OPTIONS:
    .asciz "DEW_TASK_WORKERS"
.balign 32
    .asciz "DEW_TASK_QUEUE"

#if defined(__ELF__)
.section .note.GNU-stack,"",%progbits
#endif
