/* Dewdrop pure-Dew C99 standard library: <immintrin.h> (SSE2 / AVX / AVX2 / FMA) */
#ifndef _DEWDROP_IMMINTRIN_H
#define _DEWDROP_IMMINTRIN_H

#include <stdint.h>

/* _mm256_cmp_pd / _mm_cmp_pd comparison predicate constants */
#define _CMP_EQ_OQ     0x00
#define _CMP_LT_OS     0x01
#define _CMP_LE_OS     0x02
#define _CMP_UNORD_Q   0x03
#define _CMP_NEQ_UQ    0x04
#define _CMP_NLT_US    0x05
#define _CMP_NLE_US    0x06
#define _CMP_ORD_Q     0x07
#define _CMP_EQ_UQ     0x08
#define _CMP_NGE_US    0x09
#define _CMP_NGT_US    0x0A
#define _CMP_FALSE_OQ  0x0B
#define _CMP_NEQ_OQ    0x0C
#define _CMP_GE_OS     0x0D
#define _CMP_GT_OS     0x0E
#define _CMP_TRUE_UQ   0x0F
#define _CMP_EQ_OS     0x10
#define _CMP_LT_OQ     0x11
#define _CMP_LE_OQ     0x12
#define _CMP_UNORD_S   0x13
#define _CMP_NEQ_US    0x14
#define _CMP_NLT_UQ    0x15
#define _CMP_NLE_UQ    0x16
#define _CMP_ORD_S     0x17
#define _CMP_EQ_US     0x18
#define _CMP_NGE_UQ    0x19
#define _CMP_NGT_UQ    0x1A
#define _CMP_FALSE_OS  0x1B
#define _CMP_NEQ_OS    0x1C
#define _CMP_GE_OQ     0x1D
#define _CMP_GT_OQ     0x1E
#define _CMP_TRUE_US   0x1F

#define _MM_SHUFFLE(z, y, x, w) (((z) << 6) | ((y) << 4) | ((x) << 2) | (w))

/* 128-bit SSE2 intrinsics */
extern __m128d _mm_setzero_pd(void);
extern __m128d _mm_set1_pd(double a);
extern __m128d _mm_loadu_pd(const double *p);
extern __m128d _mm_load_pd(const double *p);
extern void _mm_storeu_pd(double *p, __m128d a);
extern void _mm_store_pd(double *p, __m128d a);
extern __m128d _mm_add_pd(__m128d a, __m128d b);
extern __m128d _mm_sub_pd(__m128d a, __m128d b);
extern __m128d _mm_mul_pd(__m128d a, __m128d b);
extern __m128d _mm_div_pd(__m128d a, __m128d b);
extern __m128d _mm_sqrt_pd(__m128d a);
extern __m128d _mm_add_sd(__m128d a, __m128d b);
extern __m128d _mm_unpackhi_pd(__m128d a, __m128d b);
extern __m128d _mm_unpacklo_pd(__m128d a, __m128d b);
extern double _mm_cvtsd_f64(__m128d a);

extern __m128i _mm_setzero_si128(void);
extern __m128i _mm_set1_epi8(char a);
extern __m128i _mm_set1_epi32(int a);
extern __m128i _mm_set1_epi64x(long long a);
extern __m128i _mm_loadu_si128(const __m128i *p);
extern __m128i _mm_load_si128(const __m128i *p);
extern void _mm_storeu_si128(__m128i *p, __m128i a);
extern void _mm_store_si128(__m128i *p, __m128i a);
extern __m128i _mm_cmpeq_epi8(__m128i a, __m128i b);
extern int _mm_movemask_epi8(__m128i a);

/* 256-bit AVX / AVX2 / FMA double-precision intrinsics */
extern __m256d _mm256_setzero_pd(void);
extern __m256d _mm256_set1_pd(double a);
extern __m256d _mm256_set_pd(double e3, double e2, double e1, double e0);
extern __m256d _mm256_setr_pd(double e0, double e1, double e2, double e3);
extern __m256d _mm256_loadu_pd(const double *p);
extern __m256d _mm256_load_pd(const double *p);
extern __m256d _mm256_broadcast_sd(const double *p);
extern void _mm256_storeu_pd(double *p, __m256d a);
extern void _mm256_store_pd(double *p, __m256d a);

extern __m256d _mm256_add_pd(__m256d a, __m256d b);
extern __m256d _mm256_sub_pd(__m256d a, __m256d b);
extern __m256d _mm256_mul_pd(__m256d a, __m256d b);
extern __m256d _mm256_div_pd(__m256d a, __m256d b);
extern __m256d _mm256_sqrt_pd(__m256d a);
extern __m256d _mm256_min_pd(__m256d a, __m256d b);
extern __m256d _mm256_max_pd(__m256d a, __m256d b);
extern __m256d _mm256_fmadd_pd(__m256d a, __m256d b, __m256d c);
extern __m256d _mm256_fnmadd_pd(__m256d a, __m256d b, __m256d c);
extern __m256d _mm256_fmsub_pd(__m256d a, __m256d b, __m256d c);

extern __m256d _mm256_and_pd(__m256d a, __m256d b);
extern __m256d _mm256_or_pd(__m256d a, __m256d b);
extern __m256d _mm256_xor_pd(__m256d a, __m256d b);
extern __m256d _mm256_andnot_pd(__m256d a, __m256d b);
extern __m256d _mm256_cmp_pd(__m256d a, __m256d b, const int imm8);
extern int _mm256_movemask_pd(__m256d a);
extern __m256d _mm256_blendv_pd(__m256d a, __m256d b, __m256d mask);
extern __m256d _mm256_permute4x64_pd(__m256d a, const int imm8);
extern __m128d _mm256_castpd256_pd128(__m256d a);
extern __m128d _mm256_extractf128_pd(__m256d a, const int imm8);
extern __m256d _mm256_castsi256_pd(__m256i a);
extern __m256i _mm256_castpd_si256(__m256d a);

/* 256-bit AVX2 integer intrinsics */
extern __m256i _mm256_setzero_si256(void);
extern __m256i _mm256_set1_epi8(char a);
extern __m256i _mm256_set1_epi32(int a);
extern __m256i _mm256_set1_epi64x(long long a);
extern __m256i _mm256_set_epi32(int e7, int e6, int e5, int e4, int e3, int e2, int e1, int e0);
extern __m256i _mm256_setr_epi32(int e0, int e1, int e2, int e3, int e4, int e5, int e6, int e7);
extern __m256i _mm256_set_epi64x(long long e3, long long e2, long long e1, long long e0);
extern __m256i _mm256_setr_epi64x(long long e0, long long e1, long long e2, long long e3);
extern __m256i _mm256_loadu_si256(const __m256i *p);
extern __m256i _mm256_load_si256(const __m256i *p);
extern void _mm256_storeu_si256(__m256i *p, __m256i a);
extern void _mm256_store_si256(__m256i *p, __m256i a);

extern __m256i _mm256_and_si256(__m256i a, __m256i b);
extern __m256i _mm256_or_si256(__m256i a, __m256i b);
extern __m256i _mm256_xor_si256(__m256i a, __m256i b);
extern __m256i _mm256_andnot_si256(__m256i a, __m256i b);

extern __m256i _mm256_add_epi8(__m256i a, __m256i b);
extern __m256i _mm256_sub_epi8(__m256i a, __m256i b);
extern __m256i _mm256_add_epi32(__m256i a, __m256i b);
extern __m256i _mm256_sub_epi32(__m256i a, __m256i b);
extern __m256i _mm256_mullo_epi32(__m256i a, __m256i b);
extern __m256i _mm256_add_epi64(__m256i a, __m256i b);
extern __m256i _mm256_sub_epi64(__m256i a, __m256i b);

extern __m256i _mm256_min_epu8(__m256i a, __m256i b);
extern __m256i _mm256_max_epu8(__m256i a, __m256i b);
extern __m256i _mm256_min_epi32(__m256i a, __m256i b);
extern __m256i _mm256_max_epi32(__m256i a, __m256i b);
extern __m256i _mm256_min_epu32(__m256i a, __m256i b);
extern __m256i _mm256_max_epu32(__m256i a, __m256i b);

extern __m256i _mm256_cmpeq_epi8(__m256i a, __m256i b);
extern __m256i _mm256_cmpgt_epi8(__m256i a, __m256i b);
extern __m256i _mm256_cmpeq_epi32(__m256i a, __m256i b);
extern __m256i _mm256_cmpgt_epi32(__m256i a, __m256i b);
extern __m256i _mm256_cmpeq_epi64(__m256i a, __m256i b);
extern int _mm256_movemask_epi8(__m256i a);

extern __m256i _mm256_slli_epi32(__m256i a, int imm8);
extern __m256i _mm256_srli_epi32(__m256i a, int imm8);
extern __m256i _mm256_slli_epi64(__m256i a, int imm8);
extern __m256i _mm256_srli_epi64(__m256i a, int imm8);
extern __m256i _mm256_slli_si256(__m256i a, const int imm8);

extern __m256i _mm256_permute4x64_epi64(__m256i a, const int imm8);
extern __m256i _mm256_blend_epi32(__m256i a, __m256i b, const int imm8);
extern __m256i _mm256_cvtepu32_epi64(__m128i a);
extern int _mm256_cvtsi256_si32(__m256i a);

#endif
