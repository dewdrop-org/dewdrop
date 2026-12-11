#!/usr/bin/env python3
"""ULP accuracy gate for stdlib/math.dew against C libm (glibc/system libm)."""

from __future__ import annotations

import argparse
import ctypes
import decimal
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "build" / "dewdrop-dew"
LINK_NATIVE = ROOT / "scripts" / "link_native.py"

# Load C libm for IEEE-754 double reference values.
_libm = ctypes.CDLL("libm.so.6")
for _name, _nargs in [
    ("exp", 1), ("expm1", 1), ("log", 1), ("log1p", 1), ("log2", 1), ("log10", 1),
    ("sin", 1), ("cos", 1), ("tan", 1), ("atan", 1), ("asin", 1), ("acos", 1),
    ("sinh", 1), ("cosh", 1), ("tanh", 1), ("cbrt", 1), ("sqrt", 1),
    ("pow", 2), ("atan2", 2), ("hypot", 2),
]:
    fn = getattr(_libm, _name)
    fn.argtypes = [ctypes.c_double] * _nargs
    fn.restype = ctypes.c_double


def _exact_cbrt(x: float) -> float:
    """60-digit exact IEEE-754 cbrt oracle (glibc libm cbrt has up to 3-ULP error on x86-64)."""
    if math.isnan(x) or math.isinf(x) or x == 0.0:
        return x
    with decimal.localcontext() as ctx:
        ctx.prec = 60
        d = decimal.Decimal.from_float(abs(x))
        y = d ** (decimal.Decimal(1) / decimal.Decimal(3))
        for _ in range(3):
            y = (2 * y + d / (y * y)) / 3
        return math.copysign(float(y), x)

# Unary functions: (dew_name, libm_name, max_ulp_allowed, test_inputs)
def _build_unary_inputs(fn_name: str) -> list[float]:
    pts: list[float] = []
    # Universal edge cases
    pts.extend([0.0, -0.0, float("inf"), float("-inf"), float("nan")])
    if fn_name in ("f64_exp", "f64_expm1"):
        pts.extend([-1000.0, -745.1332191019412, -744.0, -709.0, -708.0, -38.0, -37.5, -37.2, -37.0, -20.0, -1.0,
                    -0.5, -0.34657359, -0.1, -1e-3, -1e-4, -1.0001e-4, -1e-6, -1e-12, -1e-17, -1e-300,
                    1e-300, 1e-17, 1e-12, 1e-6, 0.9999e-4, 1e-4, 1.0001e-4, 1e-3, 0.1, 0.34657359,
                    0.5, 0.6931471805599453, 1.0, 2.0, 10.0, 50.0, 500.0, 709.0, 709.782712893384, 710.0, 1000.0])
        for i in range(-700, 701, 7):
            pts.append(i * 1.0 + 0.123456789)
        for i in range(-200, 201):
            pts.append(i * 0.005)
        for i in range(-100, 101):
            pts.append(i * 1.3e-5)
    elif fn_name in ("f64_ln", "f64_log2", "f64_log10"):
        pts.extend([-1.0, 1e-323, 5e-324, 1e-308, 2.2250738585072014e-308, 1e-200, 1e-50, 1e-10,
                    0.25, 0.5, 0.7071067811865475, 0.937499, 0.9375, 0.993, 0.9956, 0.999, 0.999999,
                    1.0, 1.0 + 2.220446049250313e-16, 1.000001, 1.001, 1.0078025, 1.0078125, 1.0078135, 1.0625, 1.062501,
                    1.4142135623730951, 1.5, 2.0, 2.718281828459045, 4.0, 8.0, 10.0,
                    100.0, 1000.0, 1e10, 1e50, 1e200, 1e308, 1.7976931348623157e308])
        for i in range(0, 129):
            pts.append(0.9375 + i * (0.125 / 128.0))
        for e in range(-300, 301, 5):
            for m in (1.0, 1.13, 1.414, 1.73, 1.99):
                pts.append(math.ldexp(m, e))
        for i in range(1, 400):
            pts.append(0.5 + i * 0.004)
    elif fn_name == "f64_log1p":
        pts.extend([-2.0, -1.0, -0.999999999, -0.999, -0.5, -0.25, -0.07, -0.062501, -0.0625,
                    -0.02, -0.016, -0.0155, -0.015, -1e-3, -1.0001e-4,
                    -1e-4, -0.9999e-4, -1e-6, -1e-12, -1e-17, 1e-17, 1e-12, 1e-6, 0.9999e-4, 1e-4,
                    1.0001e-4, 1e-3, 0.015, 0.0155, 0.02, 0.0625, 0.062501, 0.07,
                    0.25, 0.5, 1.0, 10.0, 1e6, 1e20, 1e100, 1e308])
        for i in range(-70, 71):
            pts.append(i * 0.001)
        for i in range(-190, 201):
            pts.append(i * 0.005)
        for i in range(-100, 101):
            pts.append(i * 1.3e-5)
    elif fn_name in ("f64_sin", "f64_cos", "f64_tan"):
        kahan = float(6381956970095103) * (2.0 ** 797)
        pts.extend([-1.7976931348623157e308, -1e300, -kahan, -1e100, -1.3210228847736698e36, -1e25,
                    -1e18, -1e12, -1e8, -1e6, -1048576.0, -1000.0, -100.0, -10.0, -math.pi, -math.pi/2,
                    -1.0, -0.5, -1e-6, -1e-15, 1e-15, 1e-6, 0.5, 1.0, math.pi/6, math.pi/4, math.pi/3,
                    math.pi/2, math.pi, 3*math.pi/2, 2*math.pi, 10.0, 100.0, 1000.0, 1048576.0, 1e6,
                    1e8, 1e12, 1e18, 1e25, 1.3210228847736698e36, 1e100, kahan, 1e300, 1.7976931348623157e308])
        for i in range(-400, 401):
            pts.append(i * 0.01731)
        for k in range(1, 30):
            pts.append(k * math.pi + 1e-7)
            pts.append(k * math.pi - 1e-7)
            pts.append(k * math.pi / 2.0 + 1e-7)
    elif fn_name == "f64_atan":
        pts.extend([-1e300, -1e10, -100.0, -5.0, -2.5, -1.5, -1.0, -0.6875, -0.5, -0.4375, -0.26795,
                    -0.25, -0.1, -1e-6, -1e-15, 1e-15, 1e-6, 0.1, 0.25, 0.26795, 0.4375, 0.5, 0.6875,
                    1.0, 1.5, 2.5, 5.0, 100.0, 1e10, 1e300])
        for i in range(-300, 301):
            pts.append(i * 0.0137)
        for e in range(-20, 21):
            pts.append(math.ldexp(1.2345, e))
            pts.append(-math.ldexp(1.2345, e))
    elif fn_name in ("f64_asin", "f64_acos"):
        pts.extend([-2.0, -1.0, -0.9999999, -0.999, -0.9, -0.75, -0.7071067811865476, -0.7071067811865475,
                    -0.5336180860944006, -0.5324060960656121, -0.5001, -0.5, -0.4999, -0.25,
                    -1e-6, -1e-15, 1e-15, 1e-6, 0.25, 0.4999, 0.5, 0.5001, 0.5271529933239395,
                    0.7071067811865475, 0.7071067811865476, 0.75, 0.9, 0.999, 0.9999999, 1.0, 2.0])
        for i in range(-200, 201):
            pts.append(i * 0.00499)
    elif fn_name in ("f64_sinh", "f64_cosh", "f64_tanh"):
        pts.extend([-1000.0, -710.47586, -710.4758, -710.0, -709.8, -709.5, -709.0, -50.0, -20.0, -10.0, -1.0, -0.5, -0.1, -1e-3,
                    -1.0001e-4, -1e-4, -1e-6, -1e-12, 1e-12, 1e-6, 1e-4, 1.0001e-4, 1e-3, 0.1, 0.5,
                    1.0, 10.0, 20.0, 50.0, 709.0, 709.5, 709.8, 710.0, 710.4758, 710.47586, 1000.0])
        for i in range(-200, 201):
            pts.append(i * 0.051)
        for i in range(-100, 101):
            pts.append(i * 1.3e-5)
    elif fn_name == "f64_cbrt":
        pts.extend([-1.7976931348623157e308, -1e308, -1e100, -3.1775916615891364e96, -1000.0, -27.0, -8.0, -1.0,
                    -0.125, -1e-100, -2.2250738585072014e-308, -1e-308, -1e-320, -5e-324,
                    5e-324, 1e-320, 1e-308, 2.2250738585072014e-308, 1e-100, 0.125, 1.0, 8.0, 27.0, 1000.0,
                    1e100, 2.3558053227335318e172, 3.2329203384950595e180, 7.125331764577837e298,
                    1e308, 1.7976931348623157e308])
        for e in range(-1020, 1021, 19):
            for i, m in enumerate((1.0003, 1.19, 1.37, 1.618, 1.87, 1.9997)):
                v = math.ldexp(m, e)
                pts.append(v if ((e + i) & 1) == 0 else -v)
    elif fn_name == "f64_sqrt":
        pts.extend([-1.0, 1e-323, 1e-308, 1e-100, 0.25, 1.0, 2.0, 3.0, 9.0, 1e100, 1e308])
        for e in range(-300, 301, 5):
            pts.append(math.ldexp(1.618, e))
    return pts


def _build_binary_inputs(fn_name: str) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    if fn_name == "f64_atan2":
        vals = [0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 2.5, -2.5, 1e-200, -1e-200, 1e200, -1e200,
                float("inf"), float("-inf"), float("nan")]
        for y in vals:
            for x in vals:
                pts.append((y, x))
        pts.extend([(-1e-300, 1e300), (1e-300, 1e300), (-1e-300, -1e300)])
        for i in range(-30, 31):
            pts.append((i * 0.17, (31 - abs(i)) * 0.23 - 3.5))
    elif fn_name == "f64_pow":
        bases = [0.0, -0.0, 0.5, 1.0, -1.0, 2.0, -2.0, 1.0001, 0.9999, 10.0, 1e-50, 1e50,
                 float("inf"), float("-inf"), float("nan")]
        exps = [0.0, -0.0, 1.0, -1.0, 2.0, -2.0, 3.0, -3.0, 0.5, -0.5, 2.35, -2.35, 10.0, 50.0,
                float("inf"), float("-inf"), float("nan")]
        for b in bases:
            for e in exps:
                pts.append((b, e))
        pts.extend([
            (1.0078, 90000.0),
            (1.0078, -90000.0),
            (1.0078125, 90000.0),
            (-2.0, -1075.0),
            (2.0, -1050.0),
            (-2.0, 4503599627370497.0),
        ])
        for i in range(1, 80):
            pts.append((1.0 + i * 0.037, -15.0 + i * 0.41))
            pts.append((0.1 + i * 0.011, 2.5 + i * 0.25))
    elif fn_name == "f64_hypot":
        vals = [0.0, -0.0, 1.0, -3.0, 4.0, 1e-200, 1e200, float("inf"), float("-inf"), float("nan")]
        for x in vals:
            for y in vals:
                pts.append((x, y))
    return pts


def f64_to_u64(x: float) -> int:
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def u64_to_f64(u: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", u))[0]


def ulp_distance(got_bits: int, exp_bits: int) -> tuple[bool, int]:
    """Return (exact_special_ok, ulp_diff). Handles NaN, +/-Inf, +/-0."""
    got = u64_to_f64(got_bits)
    exp = u64_to_f64(exp_bits)
    if math.isnan(exp):
        return (math.isnan(got), 0 if math.isnan(got) else 10**18)
    if math.isnan(got):
        return (False, 10**18)
    if math.isinf(exp) or math.isinf(got):
        return (got_bits == exp_bits, 0 if got_bits == exp_bits else 10**18)
    if got == 0.0 and exp == 0.0:
        return (got_bits == exp_bits, 0 if got_bits == exp_bits else 1000000)
    # Ordered signed-magnitude mapping so +0 and -0 are adjacent (0 ULP apart).
    def ordered(b: int) -> int:
        if b & (1 << 63):
            return -(b & ((1 << 63) - 1))
        return b
    return (True, abs(ordered(got_bits) - ordered(exp_bits)))


UNARY_SPECS = [
    ("f64_sqrt", "sqrt", 0),
    ("f64_exp", "exp", 1),
    ("f64_expm1", "expm1", 2),
    ("f64_ln", "log", 1),
    ("f64_log1p", "log1p", 2),
    ("f64_log2", "log2", 2),
    ("f64_log10", "log10", 2),
    ("f64_sin", "sin", 2),
    ("f64_cos", "cos", 2),
    ("f64_tan", "tan", 3),
    ("f64_atan", "atan", 2),
    ("f64_asin", "asin", 2),
    ("f64_acos", "acos", 2),
    ("f64_sinh", "sinh", 2),
    ("f64_cosh", "cosh", 2),
    ("f64_tanh", "tanh", 2),
    ("f64_cbrt", "cbrt", 2),
]

BINARY_SPECS = [
    ("f64_atan2", "atan2", 2),
    ("f64_pow", "pow", 3),
    ("f64_hypot", "hypot", 2),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report-only", action="store_true", help="Report ULP stats without failing on threshold violations")
    args = ap.parse_args()

    unary_cases = [(dew_fn, libm_fn, lim, _build_unary_inputs(dew_fn)) for dew_fn, libm_fn, lim in UNARY_SPECS]
    binary_cases = [(dew_fn, libm_fn, lim, _build_binary_inputs(dew_fn)) for dew_fn, libm_fn, lim in BINARY_SPECS]

    # Generate Dew harness that reads binary U64 inputs from a file and writes binary U64 outputs.
    lines = [
        "fn emit_u64_hex(out: Ref<Array<U8>>, v: U64) -> Unit {",
        "    let _ = append_u64_hex_padded(out, v, false);",
        "    out.push(10u8);",
        "}",
        "pub fn main() -> U32 {",
        "    let w = writer_stdout();",
        "    let line: Array<U8> = [];",
    ]
    for idx, (dew_fn, _, _, pts) in enumerate(unary_cases):
        arr = ", ".join(f"0x{f64_to_u64(x):016x}u64" for x in pts)
        lines.append(f"    let u{idx}: Array<U64> = [{arr}];")
        lines.append(f"    var i{idx} = 0u32;")
        lines.append(f"    while i{idx} < u{idx}.length {{")
        lines.append(f"        let r = {dew_fn}(reinterpret::<F64>(u{idx}[i{idx}]));")
        lines.append(f"        let _ = bytes_buf_truncate(&line, 0u32);")
        lines.append(f"        emit_u64_hex(&line, reinterpret::<U64>(r));")
        lines.append(f"        let _ = writer_write_all(&w, &line);")
        lines.append(f"        i{idx} = i{idx} + 1u32;")
        lines.append("    }")
    for idx, (dew_fn, _, _, pts) in enumerate(binary_cases):
        arr_a = ", ".join(f"0x{f64_to_u64(a):016x}u64" for a, _ in pts)
        arr_b = ", ".join(f"0x{f64_to_u64(b):016x}u64" for _, b in pts)
        lines.append(f"    let ba{idx}: Array<U64> = [{arr_a}];")
        lines.append(f"    let bb{idx}: Array<U64> = [{arr_b}];")
        lines.append(f"    var j{idx} = 0u32;")
        lines.append(f"    while j{idx} < ba{idx}.length {{")
        lines.append(f"        let r = {dew_fn}(reinterpret::<F64>(ba{idx}[j{idx}]), reinterpret::<F64>(bb{idx}[j{idx}]));")
        lines.append(f"        let _ = bytes_buf_truncate(&line, 0u32);")
        lines.append(f"        emit_u64_hex(&line, reinterpret::<U64>(r));")
        lines.append(f"        let _ = writer_write_all(&w, &line);")
        lines.append(f"        j{idx} = j{idx} + 1u32;")
        lines.append("    }")
    lines.append("    let _ = writer_flush(&w);")
    lines.append("    0u32")
    lines.append("}")

    with tempfile.TemporaryDirectory(dir=ROOT / "build") as td:
        td_p = Path(td)
        src = td_p / "math_ulp_harness.dew"
        obj = td_p / "math_ulp_harness.o"
        exe = td_p / "math_ulp_harness"
        src.write_text("\n".join(lines) + "\n", encoding="utf-8")
        std = [
            ROOT / "stdlib/types.dew",
            ROOT / "stdlib/bytes.dew",
            ROOT / "stdlib/numbers.dew",
            ROOT / "stdlib/math.dew",
            ROOT / "stdlib/io.dew",
        ]
        with obj.open("wb") as f:
            r = subprocess.run([str(COMPILER), "-Dtarget=x86_64", "-Dos=linux", *map(str, std), str(src)],
                               cwd=ROOT, stdout=f, stderr=subprocess.PIPE)
        if r.returncode != 0:
            sys.stderr.write(r.stderr.decode())
            return 1
        subprocess.run([sys.executable, str(LINK_NATIVE), "linux-x86_64", str(obj), str(exe),
                        "--runtime-dew", str(COMPILER)], cwd=ROOT, check=True)
        out = subprocess.check_output([str(exe)], cwd=ROOT, text=True).splitlines()

    cursor = 0
    failures = 0
    print(f"{'Function':14s} {'Cases':>6s} {'Max ULP':>12s} {'Limit':>6s} {'Worst Input':>32s}  Status")
    print("-" * 86)

    for dew_fn, libm_fn, lim, pts in unary_cases:
        ref_fn = _exact_cbrt if libm_fn == "cbrt" else getattr(_libm, libm_fn)
        max_ulp = 0
        worst = ""
        special_fail = False
        for x in pts:
            got_bits = int(out[cursor], 16)
            cursor += 1
            exp_bits = f64_to_u64(ref_fn(x))
            ok, d = ulp_distance(got_bits, exp_bits)
            if not ok or d > max_ulp:
                if not ok:
                    special_fail = True
                if d > max_ulp or not ok:
                    max_ulp = max(max_ulp, d)
                    worst = f"x={x!r} got={u64_to_f64(got_bits)!r} exp={u64_to_f64(exp_bits)!r}"
        passed = (not special_fail) and (max_ulp <= lim)
        if not passed:
            failures += 1
        ulp_str = "INF/NAN!" if max_ulp >= 10**18 else str(max_ulp)
        print(f"{dew_fn:14s} {len(pts):6d} {ulp_str:>12s} {lim:6d} {worst[:32]:>32s}  {'PASS' if passed else 'FAIL'}")
        if not passed and worst:
            print(f"    worst: {worst}")

    for dew_fn, libm_fn, lim, pts in binary_cases:
        ref_fn = getattr(_libm, libm_fn)
        max_ulp = 0
        worst = ""
        special_fail = False
        for a, b in pts:
            got_bits = int(out[cursor], 16)
            cursor += 1
            exp_bits = f64_to_u64(ref_fn(a, b))
            ok, d = ulp_distance(got_bits, exp_bits)
            if not ok or d > max_ulp:
                if not ok:
                    special_fail = True
                if d > max_ulp or not ok:
                    max_ulp = max(max_ulp, d)
                    worst = f"({a!r}, {b!r}) got={u64_to_f64(got_bits)!r} exp={u64_to_f64(exp_bits)!r}"
        passed = (not special_fail) and (max_ulp <= lim)
        if not passed:
            failures += 1
        ulp_str = "INF/NAN!" if max_ulp >= 10**18 else str(max_ulp)
        print(f"{dew_fn:14s} {len(pts):6d} {ulp_str:>12s} {lim:6d} {worst[:32]:>32s}  {'PASS' if passed else 'FAIL'}")
        if not passed and worst:
            print(f"    worst: {worst}")

    assert cursor == len(out), f"Output count mismatch: {cursor} != {len(out)}"
    if failures and not args.report_only:
        print(f"\nFAILED: {failures} math function(s) exceeded ULP accuracy gate.")
        return 1
    print(f"\n{'PASSED all' if failures == 0 else f'REPORTED ({failures} failing)'} {len(unary_cases) + len(binary_cases)} math ULP gates ({cursor} total test vectors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
