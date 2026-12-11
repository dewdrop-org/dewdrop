#!/usr/bin/env python3
"""Verify Step 2 packed Array<U8> invariants: 1B/byte, 64B-aligned base, 64B zeroed slack."""

from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

PROBE_FREESTANDING = """freestanding;

extern "dew.platform" {
    fn dd_view_probe(r: U64) -> U64 = "dd_view_probe";
}

extern "dew.raw" {
    fn load8(at: U64) -> U32 = "load8";
    fn load32(at: U64) -> U32 = "load32";
    fn load64(at: U64) -> U64 = "load64";
}

// Returns 0 on success, or a non-zero error code:
//  1 = null/invalid probe slot
//  2 = SLOT_BYTES flag missing
//  3 = base not 64-byte aligned
//  4 = capacity + 64 exceeds physical storage
//  5 = length exceeds capacity
//  6 = non-zero byte in [len .. len + 64) slack
//  7 = expected_cap mismatch (when expected_cap != 0)
export fn ds_probe_verify_u8_slot(r: U64, expected_cap: U32) -> U32 {
    let slot = dd_view_probe(r);
    if slot == 0 { return 1; }
    let len = load32(slot);
    let flags = load32(slot + 4);
    let cap = load32(slot + 12);
    let base = load64(slot + 16);
    let extent = load64(slot + 24);
    if (flags & 536870912u32) == 0 { return 2; }
    if (base & 63u64) != 0 { return 3; }
    if len > cap { return 5; }
    if expected_cap != 0 && cap != expected_cap { return 7; }
    if extent != 0 {
        if u32_pair(cap, 0) + 64u64 > extent { return 4; }
    }
    var i = 0u32;
    while i < 64u32 {
        let b = load8(base + u32_pair(len, 0) + u32_pair(i, 0));
        if b != 0u32 { return 6; }
        i = i + 1u32;
    }
    0u32
}
"""

TEST_DEW = """extern "rt" {
    fn probe_verify_u8_slot(r: Ref<Array<U8>>, expected_cap: U32) -> U32 = "ds_probe_verify_u8_slot"
    fn ds_bytes_truncate(r: Ref<Array<U8>>, new_len: U32) -> U32 = "ds_bytes_truncate"
    fn ds_base64_decode(input: Ref<Array<U8>>, output: Ref<Array<U8>>) -> Bool = "ds_base64_decode"
}

fn check(r: Ref<Array<U8>>, expected_cap: U32, code_base: U32) -> U32 {
    let rc = probe_verify_u8_slot(r, expected_cap);
    if rc != 0u32 { return code_base + rc; }
    0u32
}

fn dirty_inline_u8() -> U32 {
    let a: Array<U8> = [];
    var i = 0u32;
    while i < 200u32 {
        a.push(170u8);
        i = i + 1u32;
    }
    check(&a, 960u32, 10u32)
}

fn dirty_inline_u32() -> U32 {
    let a: Array<U32> = [];
    var i = 0u32;
    while i < 120u32 {
        a.push(3735928559u32);
        i = i + 1u32;
    }
    0u32
}

fn dirty_mapped_u32() -> U32 {
    // Forces a 64 KiB mapped U32 slab filled with 0xDEADBEEF, then releases it
    // into the warm slab cache on return.
    let a: Array<U32> = [];
    var i = 0u32;
    while i < 16384u32 {
        a.push(3735928559u32);
        i = i + 1u32;
    }
    0u32
}

fn dirty_mapped_u8() -> U32 {
    let a: Array<U8> = [];
    var i = 0u32;
    while i < 20000u32 {
        a.push(187u8);
        i = i + 1u32;
    }
    check(&a, 65472u32, 20u32)
}

fn check_reused_inline_after_dirty() -> U32 {
    let a: Array<U8> = [];
    let r0 = check(&a, 960u32, 30u32);
    if r0 != 0u32 { return r0; }
    var i = 0u32;
    while i < 50u32 {
        a.push(65u8);
        i = i + 1u32;
    }
    check(&a, 960u32, 40u32)
}

recursive fn check_high_handles_rec(depth: U32) -> U32 {
    let u: Array<U32> = [];
    u.push(3735928559u32);
    u.push(3735928559u32);
    let b: Array<U8> = [];
    b.push(90u8);
    b.push(91u8);
    let exp = if depth >= 32u32 { 64u32 } else { 0u32 };
    let r0 = check(&b, exp, 50u32);
    if r0 != 0u32 { return r0; }
    if depth >= 42u32 {
        // Test high handle expansion at 64 -> 65 bytes
        var k = 2u32;
        while k < 64u32 {
            b.push(77u8);
            k = k + 1u32;
        }
        let r1 = check(&b, 64u32, 60u32);
        if r1 != 0u32 { return r1; }
        b.push(78u8);
        let r2 = check(&b, 65472u32, 70u32);
        if r2 != 0u32 { return r2; }
        return 0u32;
    }
    check_high_handles_rec(depth + 1u32)
}

fn check_warm_u8_after_dirty_u32() -> U32 {
    let a: Array<U8> = [];
    var i = 0u32;
    while i < 1000u32 {
        a.push(66u8);
        i = i + 1u32;
    }
    check(&a, 65472u32, 80u32)
}

fn return_copy_u8(n: U32) -> Array<U8> {
    let out: Array<U8> = [];
    var i = 0u32;
    while i < n {
        out.push(55u8);
        i = i + 1u32;
    }
    out
}

fn check_truncate_and_replace() -> U32 {
    let a: Array<U8> = [];
    var i = 0u32;
    while i < 500u32 {
        a.push(88u8);
        i = i + 1u32;
    }
    let _ = ds_bytes_truncate(&a, 10u32);
    let r0 = check(&a, 960u32, 90u32);
    if r0 != 0u32 { return r0; }

    // Expand to mapped (> 65472 -> 131008 cap) and truncate back down
    while a.length < 70000u32 {
        a.push(89u8);
    }
    let r1 = check(&a, 131008u32, 100u32);
    if r1 != 0u32 { return r1; }
    let _ = ds_bytes_truncate(&a, 100u32);
    let r2 = check(&a, 131008u32, 110u32);
    if r2 != 0u32 { return r2; }

    // dd_replace shrinking
    let small: Array<U8> = [];
    small.push(1u8);
    small.push(2u8);
    small.push(3u8);
    var b: Array<U8> = [];
    var j = 0u32;
    while j < 400u32 {
        b.push(99u8);
        j = j + 1u32;
    }
    b = small;
    let r3 = check(&b, 960u32, 120u32);
    if r3 != 0u32 { return r3; }

    // dd_copy across function return (both inline 100 B and mapped 1200 B)
    let c1 = return_copy_u8(100u32);
    let r4 = check(&c1, 960u32, 130u32);
    if r4 != 0u32 { return r4; }
    let c2 = return_copy_u8(1200u32);
    let r4b = check(&c2, 65472u32, 135u32);
    if r4b != 0u32 { return r4b; }

    // Failed base64 decode rollback preserves zeroed slack
    let bad: Array<U8> = [];
    // "QUJDQUJDQUJDQUJDQUJDQUJDQUJDQUJD" (32 valid chars) + "!!!!" (invalid)
    var k = 0u32;
    while k < 8u32 {
        bad.push(81u8);
        bad.push(85u8);
        bad.push(74u8);
        bad.push(68u8);
        k = k + 1u32;
    }
    bad.push(33u8);
    bad.push(33u8);
    bad.push(33u8);
    bad.push(33u8);
    let out: Array<U8> = [];
    out.push(42u8);
    let ok = ds_base64_decode(&bad, &out);
    if ok { return 140u32; }
    if out.length != 1u32 { return 141u32; }
    let r5 = check(&out, 960u32, 150u32);
    if r5 != 0u32 { return r5; }
    0u32
}

pub fn main() -> U32 {
    let r1 = dirty_inline_u8();
    if r1 != 0u32 { return r1; }
    let r2 = check_reused_inline_after_dirty();
    if r2 != 0u32 { return r2; }
    let r3 = dirty_inline_u32();
    if r3 != 0u32 { return r3; }
    let r4 = check_reused_inline_after_dirty();
    if r4 != 0u32 { return r4; }
    let r5 = check_high_handles_rec(0u32);
    if r5 != 0u32 { return r5; }
    let r6 = dirty_mapped_u32();
    if r6 != 0u32 { return r6; }
    let r7 = check_warm_u8_after_dirty_u32();
    if r7 != 0u32 { return r7; }
    let r8 = dirty_mapped_u8();
    if r8 != 0u32 { return r8; }
    let r9 = check_warm_u8_after_dirty_u32();
    if r9 != 0u32 { return r9; }
    let r10 = check_truncate_and_replace();
    if r10 != 0u32 { return r10; }
    0u32
}
"""


def main() -> int:
    compiler = ROOT / "build" / "dewdrop-dew"
    with tempfile.TemporaryDirectory(prefix="dewdrop-packed-bytes-") as tmpdir:
        tmp = Path(tmpdir)
        probe_src = tmp / "probe.dew"
        probe_obj = tmp / "probe.o"
        test_src = tmp / "test.dew"
        test_obj = tmp / "test.o"
        exe = tmp / "test_packed_bytes"

        probe_src.write_text(PROBE_FREESTANDING, encoding="utf-8")
        test_src.write_text(TEST_DEW, encoding="utf-8")

        probe_res = subprocess.run(
            [str(compiler), "--target", "x86_64", str(probe_src)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if probe_res.returncode != 0:
            print("probe compile failed:", probe_res.stderr.decode("utf-8", "replace"), file=sys.stderr)
            return 1
        probe_obj.write_bytes(probe_res.stdout)

        test_res = subprocess.run(
            [str(compiler), "--target", "x86_64", str(test_src)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if test_res.returncode != 0:
            print("test compile failed:", test_res.stderr.decode("utf-8", "replace"), file=sys.stderr)
            return 1
        test_obj.write_bytes(test_res.stdout)

        subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "link_native.py"),
                "--runtime-dew",
                str(compiler),
                "--link-object",
                str(probe_obj),
                "linux-x86_64",
                str(test_obj),
                str(exe),
            ],
            check=True,
        )

        run_res = subprocess.run([str(exe)], timeout=30)
        if run_res.returncode != 0:
            print(f"FAIL: packed bytes verification failed with code {run_res.returncode}", file=sys.stderr)
            return 1
        print("PASS: packed Array<U8> invariants verified (1B/byte, 64B alignment across handles 0..100+ & slabs, 64B zeroed slack)")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
