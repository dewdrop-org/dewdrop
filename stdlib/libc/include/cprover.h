#ifndef _DEWDROP_CPROVER_H
#define _DEWDROP_CPROVER_H

#if defined(__DEWDROP_PROVE__) || defined(CBMC) || defined(CPROVER)

#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>

/*
 * Nondeterministic value generators for CBMC / Dewdrop `--prove` harnesses.
 *
 * Contract clauses (__CPROVER_requires, __CPROVER_ensures, __CPROVER_assigns,
 * __CPROVER_frees, __CPROVER_loop_invariant, __CPROVER_decreases) and built-in
 * proof primitives (__CPROVER_assert, __CPROVER_assume, __CPROVER_old,
 * __CPROVER_return_value, __CPROVER_forall, __CPROVER_exists) are parsed
 * natively by the prover and must not be overridden with macros here.
 */
bool nondet_bool(void);
char nondet_char(void);
signed char nondet_schar(void);
unsigned char nondet_uchar(void);
short nondet_short(void);
unsigned short nondet_ushort(void);
int nondet_int(void);
unsigned int nondet_uint(void);
long nondet_long(void);
unsigned long nondet_ulong(void);
long long nondet_llong(void);
unsigned long long nondet_ullong(void);
size_t nondet_size_t(void);
int8_t nondet_int8_t(void);
uint8_t nondet_uint8_t(void);
int16_t nondet_int16_t(void);
uint16_t nondet_uint16_t(void);
int32_t nondet_int32_t(void);
uint32_t nondet_uint32_t(void);
int64_t nondet_int64_t(void);
uint64_t nondet_uint64_t(void);
float nondet_float(void);
double nondet_double(void);

/*
 * Built-in memory/object predicates.
 * Upstream CBMC treats these as parser built-ins, so only declare C prototypes
 * under Dewdrop `--prove`.
 */
#if defined(__DEWDROP_PROVE__)
bool __CPROVER_r_ok(const void *ptr, size_t size);
bool __CPROVER_w_ok(const void *ptr, size_t size);
bool __CPROVER_is_fresh(const void *ptr, size_t size);
size_t __CPROVER_OBJECT_SIZE(const void *ptr);
#endif

#else

/* Zero-overhead no-ops for non-proving builds (dew cc, gcc, clang). */
#define __CPROVER_requires(...)
#define __CPROVER_ensures(...)
#define __CPROVER_assigns(...)
#define __CPROVER_frees(...)
#define __CPROVER_loop_invariant(...)
#define __CPROVER_decreases(...)
#define __CPROVER_assert(c, msg) ((void)0)
#define __CPROVER_assume(c) ((void)0)

#endif

#endif /* _DEWDROP_CPROVER_H */
