#ifndef _DEWDROP_STDLIB_H
#define _DEWDROP_STDLIB_H

#include <stddef.h>

#define EXIT_SUCCESS 0
#define EXIT_FAILURE 1
#define RAND_MAX 2147483647

typedef struct { int quot; int rem; } div_t;
typedef struct { long quot; long rem; } ldiv_t;
typedef struct { long long quot; long long rem; } lldiv_t;

void *malloc(size_t size);
void *calloc(size_t nmemb, size_t size);
void *realloc(void *ptr, size_t size);
void free(void *ptr);
void *aligned_alloc(size_t alignment, size_t size);
int posix_memalign(void **memptr, size_t alignment, size_t size);

int atoi(const char *nptr);
long atol(const char *nptr);
long long atoll(const char *nptr);
double atof(const char *nptr);
long strtol(const char *nptr, char **endptr, int base);
unsigned long strtoul(const char *nptr, char **endptr, int base);
long long strtoll(const char *nptr, char **endptr, int base);
unsigned long long strtoull(const char *nptr, char **endptr, int base);
double strtod(const char *nptr, char **endptr);
float strtof(const char *nptr, char **endptr);

void qsort(void *base, size_t nmemb, size_t size, int (*compar)(const void *, const void *));
void *bsearch(const void *key, const void *base, size_t nmemb, size_t size, int (*compar)(const void *, const void *));

int abs(int j);
long labs(long j);
long long llabs(long long j);

static inline div_t div(int numer, int denom)
#ifdef __DEWDROP_PROVE__
__CPROVER_requires(denom != 0)
__CPROVER_requires(numer != (-2147483647 - 1) || denom != -1)
#endif
{
    div_t r;
    r.quot = numer / denom;
    r.rem = numer % denom;
    return r;
}
static inline ldiv_t ldiv(long numer, long denom)
#ifdef __DEWDROP_PROVE__
__CPROVER_requires(denom != 0L)
#if defined(__LP64__)
__CPROVER_requires(numer != (-9223372036854775807L - 1L) || denom != -1L)
#else
__CPROVER_requires(numer != (-2147483647L - 1L) || denom != -1L)
#endif
#endif
{
    ldiv_t r;
    r.quot = numer / denom;
    r.rem = numer % denom;
    return r;
}
static inline lldiv_t lldiv(long long numer, long long denom)
#ifdef __DEWDROP_PROVE__
__CPROVER_requires(denom != 0LL)
__CPROVER_requires(numer != (-9223372036854775807LL - 1LL) || denom != -1LL)
#endif
{
    lldiv_t r;
    r.quot = numer / denom;
    r.rem = numer % denom;
    return r;
}

int rand(void);
void srand(unsigned int seed);

char *getenv(const char *name);
int atexit(void (*func)(void));
void exit(int status);
void _Exit(int status);
void abort(void);

#endif /* _DEWDROP_STDLIB_H */
