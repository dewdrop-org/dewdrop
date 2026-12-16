"""Verify Dew's CheckedArrays Lean proofs against live checked-runtime probes."""

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]

FIXTURE_SOURCE = r"""
#feature(probe == "ok")
pub fn main() -> I32 {
    // 1. Checked Array<U32> push + growth across inline capacity (256 -> mapped doubling)
    let arr: Array<U32> = [];
    var i = 0u32;
    while i < 600u32 {
        assert(arr.push(i * 3u32 + 7u32) == i + 1u32);
        assert(arr[i] == i * 3u32 + 7u32);
        if i > 0u32 {
            assert(arr[0] == 7u32);
            assert(arr[i - 1u32] == (i - 1u32) * 3u32 + 7u32);
        }
        i = i + 1u32;
    }
    assert(arr.length == 600u32);

    // 2. Checked get / set semantics: get (set a i v) j == (if i == j then v else get a j)
    let prev_left = arr[99];
    let prev_right = arr[101];
    arr[100] = 99999u32;
    assert(arr[100] == 99999u32);
    assert(arr[99] == prev_left);
    assert(arr[101] == prev_right);

    // 3. Checked Array<U64> (8-byte stride) and Array<U8> (1-byte stride) growth
    let wide: Array<U64> = [];
    var w = 0u32;
    while w < 200u32 {
        wide.push(u32_pair(w, 1u32));
        assert(wide[w] == u32_pair(w, 1u32));
        w = w + 1u32;
    }
    assert(wide.length == 200u32);
    let bytes: Array<U8> = [];
    var b = 0u32;
    while b < 1100u32 {
        bytes.push(u8_from_u32_trunc(b & 255u32));
        b = b + 1u32;
    }
    assert(bytes.length == 1100u32 && bytes[0] == 0u8 && bytes[1099] == u8_from_u32_trunc(1099u32 & 255u32));

    // 4. Checked slice & nested subslice composition: sub(sub(s, 2, 12), 3, 7) -> start 5, len 4
    var raw: [U64; 16] = zeroed;
    let ms = unsafe { mut_slice_from_raw_parts::<U64>(mut_ptr_from_addr::<U64>(addr_of_mut(raw)), 16usize) };
    var k = 0usize;
    while k < 16usize {
        mut_slice_set(ms, k, u64_from_usize(k * 10usize + 5usize));
        k = k + 1usize;
    }
    let s1 = slice_subrange(mut_slice_as_const(ms), 2usize, 12usize);
    assert(slice_len(s1) == 10usize);
    assert(slice_at(s1, 0usize) == 25u64 && slice_at(s1, 9usize) == 115u64);
    let s2 = slice_subrange(s1, 3usize, 7usize);
    assert(slice_len(s2) == 4usize);
    var m = 0usize;
    while m < slice_len(s2) {
        assert(slice_at(s2, m) == slice_at(mut_slice_as_const(ms), 2usize + 3usize + m));
        m = m + 1usize;
    }
    42
}

#feature(probe == "array-get-oob")
pub fn main() -> I32 {
    let arr: Array<U32> = [10u32, 20u32, 30u32];
    let _ = arr[3];
    0
}

#feature(probe == "array-set-oob")
pub fn main() -> I32 {
    let arr: Array<U32> = [10u32, 20u32];
    arr[5] = 99u32;
    0
}

#feature(probe == "slice-get-oob")
pub fn main() -> I32 {
    var raw: [U64; 8] = zeroed;
    let s = unsafe { slice_from_raw_parts::<U64>(ptr_from_addr::<U64>(addr_of(raw)), 8usize) };
    let sub = slice_subrange(s, 2usize, 5usize);
    let _ = slice_at(sub, 3usize);
    0
}

#feature(probe == "slice-range-oob")
pub fn main() -> I32 {
    var raw: [U64; 8] = zeroed;
    let s = unsafe { slice_from_raw_parts::<U64>(ptr_from_addr::<U64>(addr_of(raw)), 8usize) };
    let _ = slice_subrange(s, 2usize, 9usize);
    0
}

#feature(probe == "slice-inverted-oob")
pub fn main() -> I32 {
    var raw: [U64; 8] = zeroed;
    let s = unsafe { slice_from_raw_parts::<U64>(ptr_from_addr::<U64>(addr_of(raw)), 8usize) };
    let _ = slice_subrange(s, 5usize, 3usize);
    0
}
"""

CASES = {
    "ok": (42, b""),
    "array-get-oob": (70, b"trap: array index out of bounds\n"),
    "array-set-oob": (70, b"trap: array index out of bounds\n"),
    "slice-get-oob": (70, b"trap: assertion failed\n"),
    "slice-range-oob": (70, b"trap: assertion failed\n"),
    "slice-inverted-oob": (70, b"trap: assertion failed\n"),
}


def check_lean(lean_file: Path) -> str:
    text = lean_file.read_text(encoding="utf-8")
    for forbidden in ("sorry", "admit"):
        assert forbidden not in text, f"forbidden token {forbidden!r} found in {lean_file}"
    lean_bin = ROOT / "build/lean-toolchains/lean-4.36.0-linux/bin"
    env = dict(os.environ)
    if lean_bin.is_dir():
        env["PATH"] = f"{env.get('PATH', '')}:{lean_bin}"
    result = subprocess.run(
        ["lake", "env", "lean", "-DwarningAsError=true", str(lean_file.resolve())],
        cwd=ROOT / "proofs",
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, f"Lean check failed:\n{result.stdout}\n{result.stderr}"
    assert "Checked axiom dependencies of" in result.stdout and "Dewdrop.CheckedArrays" in result.stdout, (
        f"missing axiom audit output:\n{result.stdout}"
    )
    return result.stdout.strip()


def check_runtime_probes(compiler: Path, runner: tuple[str, ...]) -> None:
    mod_args = [
        "--module", "ptr", str(ROOT / "stdlib/ptr.dew"),
        "--module", "slice", str(ROOT / "stdlib/slice.dew"),
    ]
    build = [str(ROOT / "build" / "dew"), "build", "--compiler", str(compiler), "--target", "x86_64", "--os", "linux"]
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="checked-arrays-probe-") as directory:
        work = Path(directory)
        source = work / "checked_arrays_probe.dew"
        source.write_text(FIXTURE_SOURCE, encoding="utf-8")
        for case, (expected_code, expected_stderr) in CASES.items():
            exe = work / case
            compiled = subprocess.run(
                [*build, f"-Fprobe={case}", *mod_args, "-o", str(exe), str(source)],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=120,
            )
            assert compiled.returncode == 0, f"build failed for probe={case}:\n{compiled.stderr}"
            run_res = subprocess.run([*runner, str(exe)], capture_output=True, timeout=30)
            assert (run_res.returncode, run_res.stdout, run_res.stderr) == (expected_code, b"", expected_stderr), (
                f"probe={case}: got {(run_res.returncode, run_res.stdout, run_res.stderr)}, "
                f"expected {(expected_code, b'', expected_stderr)}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--lean-file", type=Path, default=ROOT / "proofs/Dewdrop/CheckedArrays.lean")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    lean_file = args.lean_file.resolve()

    runner: tuple[str, ...] = ()
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        qemu = shutil.which("qemu-x86_64") or shutil.which("qemu-x86_64-static")
        if not qemu:
            parser.error("qemu-x86_64 or qemu-x86_64-static is required to run Linux x86-64 probes")
        runner = (qemu, "-cpu", "max")

    audit_line = check_lean(lean_file)
    check_runtime_probes(compiler, runner)
    print(f"PASS Lean: {audit_line}")
    print(f"PASS Runtime: {len(CASES)} checked array/slice probes ({', '.join(CASES)}) verified via {compiler.name}")


if __name__ == "__main__":
    main()
