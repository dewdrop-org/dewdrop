#include <assert.h>
#include <errno.h>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static uint64_t f64_bits(double v) { uint64_t u; memcpy(&u, &v, 8); return u; }
static uint32_t f32_bits(float v) { uint32_t u; memcpy(&u, &v, 4); return u; }

int main(void) {
    char *end = NULL;
    assert(fabs(atof("  -3.25e2") + 325.0) < 1e-9);
    assert(fabs(strtod("1.5e-3x", &end) - 0.0015) < 1e-12 && *end == 'x');
    assert(fabsf(strtof("6.25f", &end) - 6.25f) < 1e-6f && *end == 'f');

    // 0-ULP exact F64 Eisel-Lemire + Clinger + BigInt cases
    assert(f64_bits(strtod("0.12345678901234567", &end)) == 0x3fbf9add3746f65eULL && *end == '\0');
    assert(f64_bits(strtod("1e22", &end)) == 0x4480f0cf064dd592ULL && *end == '\0');
    assert(f64_bits(strtod("1e-22", &end)) == 0x3b5e392010175ee6ULL && *end == '\0');
    assert(f64_bits(strtod("1.23456789e30", &end)) == 0x462f2a353f39e270ULL && *end == '\0');
    assert(f64_bits(strtod("1.7976931348623157e308", &end)) == 0x7fefffffffffffffULL);
    assert(f64_bits(strtod("4.9406564584124654e-324", &end)) == 0x0000000000000001ULL);
    assert(f64_bits(strtod("-0.0", &end)) == 0x8000000000000000ULL);
    assert(f64_bits(strtod("1.5e+x", &end)) == 0x3ff8000000000000ULL && *end == 'e');
    assert(f64_bits(strtod("0x1.8p2", &end)) == 0x4018000000000000ULL && *end == '\0');

    // Direct 0-ULP F32 rounding (including double-rounding traps where F64 intermediate rounds wrong)
    assert(f32_bits(strtof("7.038531e-26", &end)) == 0x15ae43fdU && *end == '\0');
    assert(f32_bits(strtof("1.0000001788139342", &end)) == 0x3f800001U && *end == '\0');
    assert(f32_bits(strtof("1.401298464324817e-45", &end)) == 0x00000001U);

    // ERANGE on overflow and underflow
    errno = 0;
    double ov = strtod("1e500", &end);
    assert(f64_bits(ov) == 0x7ff0000000000000ULL && errno == ERANGE);
    errno = 0;
    double uv = strtod("1e-500", &end);
    assert(f64_bits(uv) == 0x0000000000000000ULL && errno == ERANGE);
    errno = 0;
    float fov = strtof("1e50", &end);
    assert(f32_bits(fov) == 0x7f800000U && errno == ERANGE);
    errno = 0;
    float fuv = strtof("1e-60", &end);
    assert(f32_bits(fuv) == 0x00000000U && errno == ERANGE);
    return 0;
}
