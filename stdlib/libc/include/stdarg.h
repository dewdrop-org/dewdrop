#ifndef _DEWDROP_STDARG_H
#define _DEWDROP_STDARG_H

#if defined(__x86_64__) && !defined(_WIN32)
typedef struct __va_list_tag {
    unsigned int gp_offset;
    unsigned int fp_offset;
    void *overflow_arg_area;
    void *reg_save_area;
} __builtin_va_list[1];
typedef __builtin_va_list va_list;
#elif defined(__aarch64__) && !defined(_WIN32) && !defined(__APPLE__)
typedef struct __va_list_tag {
    void *__stack;
    void *__gr_top;
    void *__vr_top;
    int __gr_offs;
    int __vr_offs;
} __builtin_va_list;
typedef __builtin_va_list va_list;
#else
typedef char *__builtin_va_list;
typedef __builtin_va_list va_list;
#endif

#define va_start(ap, last) __builtin_va_start(ap, last)
#define va_arg(ap, type) __builtin_va_arg(ap, type)
#define va_end(ap) __builtin_va_end(ap)
#define va_copy(dest, src) __builtin_va_copy(dest, src)

#endif /* _DEWDROP_STDARG_H */
