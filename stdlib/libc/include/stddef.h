#ifndef _DEWDROP_STDDEF_H
#define _DEWDROP_STDDEF_H

typedef __SIZE_TYPE__ size_t;
typedef __PTRDIFF_TYPE__ ptrdiff_t;

#if defined(_WIN32)
typedef unsigned short wchar_t;
#else
typedef int wchar_t;
#endif

typedef struct {
    long long __max_align_ll;
    double __max_align_d;
} max_align_t;

#ifndef NULL
#define NULL ((void *)0)
#endif

#define offsetof(type, member) __builtin_offsetof(type, member)

#endif /* _DEWDROP_STDDEF_H */
