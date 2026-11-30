"""Check observable x86-64 floating-point effects with inert scratch hooks."""

import argparse
from pathlib import Path
import subprocess
import tempfile


SOURCE = """\
export fn fp_discard(x:F64,y:F64)->U32 { x / y; 1u32 }
export fn fp_compare(x:F32)->U32 { x < 1.0; 1u32 }
export fn fp_simd(x:F32,y:F32)->U32 {
    let a:F32x4 = simd_splat(x);
    let b:F32x4 = simd_splat(y);
    simd_div(a,b);
    1u32
}
fn fp_private(x:F64,y:F64)->U32 { x / y; 1u32 }
export fn fp_loop(x:F64,y:F64,n:U32)->U32 {
    var i = 0u32;
    while i < n { fp_private(x,y); i = i + 1; }
    1u32
}
"""

HOST = r"""
#include <stdint.h>
#include <stdio.h>
#include <xmmintrin.h>

extern uint32_t dw_fp_discard(double, double);
extern uint32_t dw_fp_compare(float);
extern uint32_t dw_fp_simd(float, float);
extern uint32_t dw_fp_loop(double, double, uint32_t);

uint32_t dd_mark(void) { return 0; }
uint32_t dd_restore(uint32_t mark) { return mark; }

static int check(const char *name, uint32_t result, unsigned expected) {
    unsigned flags = _mm_getcsr() & 63u;
    printf("%s returned %u, MXCSR flags %#x (expected %#x)\n",
           name, result, flags, expected);
    return result != 1 || flags != expected;
}

int main(void) {
    unsigned original = _mm_getcsr();
    unsigned clean = (original | 0x1f80u) & ~63u;
    union { uint32_t bits; float value; } snan = { .bits = 0x7f800001u };
    _mm_setcsr(clean);
    int failed = check("discard", dw_fp_discard(1.0, 0.0), 4);
    _mm_setcsr(clean);
    failed |= check("compare", dw_fp_compare(snan.value), 1);
    _mm_setcsr(clean);
    failed |= check("simd", dw_fp_simd(1.0f, 0.0f), 4);
    _mm_setcsr(clean);
    failed |= check("loop zero trips", dw_fp_loop(1.0, 0.0, 0), 0);
    _mm_setcsr(clean);
    failed |= check("loop one trip", dw_fp_loop(1.0, 0.0, 1), 4);
    _mm_setcsr(original);
    return failed;
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oracle", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--cc", default="cc")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-native-fp-") as directory:
        root = Path(directory)
        source = root / "effects.dew"
        host = root / "effects.c"
        source.write_text(SOURCE)
        host.write_text(HOST)
        status = 0
        for name in ("Goose", "Dew"):
            artifact = root / f"{name}.o"
            executable = root / name
            if name == "Goose":
                subprocess.run((args.oracle.resolve(), "-Dtarget=x86_64", source, artifact), check=True)
            else:
                with artifact.open("wb") as output:
                    subprocess.run((args.compiler.resolve(), "-Dtarget=x86_64", source),
                                   stdout=output, check=True)
            subprocess.run((args.cc, "-O2", host, artifact, "-o", executable), check=True)
            print(name, flush=True)
            status |= subprocess.run((executable,)).returncode
        return status


if __name__ == "__main__":
    raise SystemExit(main())
