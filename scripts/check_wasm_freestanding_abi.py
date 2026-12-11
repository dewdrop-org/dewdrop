"""End-to-end verification for Dewdrop's Freestanding WebAssembly ABI v2.

Verifies:
  1. Memory 0 ("memory") stays untouched while Memory 1 ("$application") hosts
     Ptr<T>/MutPtr<T>, raw_read/raw_write/raw_mem_*, OP_ALLOCA, strings, and sret structs.
  2. Wasm mutable global 0 ($__host_sp), host_sp_get/host_sp_set, and scalar
     static / static mut globals (global_get / global_set) without stale CSE.
  3. Compiler-emitted __dew_stack_{save,alloc,restore,reset}, guest host_stack_*
     intrinsics, automatic memory.grow 1, and traps on invalid restore/alignment.
  4. Passive data segments (memory.init 0 1) for String / const String / b"..."
     literals using Option-A format [u32 len][utf8...][u8 0] (ptr -> byte 0).
  5. Caller-allocated leading sret ((param $out i32 ...) -> ()) for nested
     #repr(C) structs, struct parameters, raw_read/raw_write::<Struct>, and
     true void () exports for -> Unit functions.
  6. --verify-ir passes cleanly and unsupported addr_of(static) on Wasm is rejected.
"""

import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

DEW_SOURCE = r'''freestanding;

#repr(C)
struct Header {
    version: U16
    flags: U8
    id: U32
}

#repr(C)
struct Report {
    header: Header
    total: U64
    score: F64
    label: String
    tag: [U8; 4]
}

#repr(C)
struct Pair {
    a: U32
    b: U64
}

const PREFIX: String = "Hello, "
static mut BUILT_COUNT: U32 = 10u32

extern "dew.raw" {
    fn mem0_store32(at: U32, val: U32) -> Unit = "store32"
    fn mem0_load32(at: U32) -> U32 = "load32"
}

export fn report_size() -> USize { sizeof::<Report>() }
export fn report_align() -> USize { alignof::<Report>() }
export fn report_off_header() -> USize { offsetof::<Report>("header") }
export fn report_off_total() -> USize { offsetof::<Report>("total") }
export fn report_off_score() -> USize { offsetof::<Report>("score") }
export fn report_off_label() -> USize { offsetof::<Report>("label") }
export fn report_off_tag() -> USize { offsetof::<Report>("tag") }
export fn header_off_id() -> USize { offsetof::<Header>("id") }

export fn bump_counter() -> Unit {
    let cur = unsafe { BUILT_COUNT }
    unsafe { global_set(BUILT_COUNT, cur + 1u32) }
}

export fn bump_and_read() -> U32 {
    let cur = unsafe { BUILT_COUNT }
    unsafe { global_set(BUILT_COUNT, cur + 1u32) }
    unsafe { global_get(BUILT_COUNT) }
}

export fn touch_mem0(val: U32) -> U32 {
    mem0_store32(0u32, val)
    mem0_load32(0u32)
}

export fn get_greeting() -> String {
    "Hello, Dewdrop 💧!"
}

export fn concat_greeting(name: String) -> String {
    let p_len = usize_from_u32(PREFIX.len)
    let n_len = usize_from_u32(name.len)
    let total = p_len + n_len + 1usize
    let base = host_stack_alloc(4usize + total + 1usize, 4usize)
    let out = base + 4usize
    unsafe {
        raw_write::<U32>(base, u32_from_usize_trunc(total))
        raw_mem_copy(out, str_ptr(PREFIX), p_len)
        raw_mem_copy(out + p_len, str_ptr(name), n_len)
        raw_write::<U8>(out + p_len + n_len, u8_from_u32_trunc('!'))
        raw_write::<U8>(out + total, 0u8)
        str_from_ptr(out)
    }
}

export fn str_first_and_len(s: String) -> U32 {
    if s == null || s.len == 0u32 { return 0u32 }
    (s.len << 8u32) | u32_from_u8(s[0])
}

fn make_header(id: U32) -> Header {
    Header::{ version: 2u16; flags: 5u8; id: id }
}

export fn build_report(id: U32, total: U64, score: F64) -> Report {
    bump_counter()
    Report::{
        header: make_header(id)
        total: total
        score: score
        label: "Hello, Dewdrop 💧!"
        tag: b"DEW\0"
    }
}

export fn sum_report_fields(r: Report) -> U64 {
    r.total + u64_from_u32(r.header.id) + u64_from_u32(r.label.len) + u64_from_u32(u32_from_u8(r.tag[0]))
}

export fn copy_pair_raw(dst: MutPtr<Pair>, src: Ptr<Pair>) -> Unit {
    unsafe {
        let p = raw_read::<Pair>(ptr_addr(src))
        raw_write::<Pair>(mut_ptr_addr(dst), p)
    }
}

export fn use_local_alloca(a: U32, b: U64) -> U64 {
    let mut tmp: Pair = zeroed
    let p = unsafe { addr_of_mut(tmp) }
    unsafe {
        raw_write::<U32>(p + offsetof::<Pair>("a"), a)
        raw_write::<U64>(p + offsetof::<Pair>("b"), b)
        u64_from_u32(raw_read::<U32>(p + offsetof::<Pair>("a"))) + raw_read::<U64>(p + offsetof::<Pair>("b"))
    }
}

export fn guest_large_alloc(n: USize) -> USize {
    let p = host_stack_alloc(n, 16usize)
    unsafe { raw_write::<U64>(p, 0xCAFE_BABE_1234_5678u64) }
    p
}
'''

HOST_JS = r'''
import fs from "node:fs";

const bytes = fs.readFileSync(process.argv[2]);
const { instance } = await WebAssembly.instantiate(bytes);
const e = instance.exports;
const dec = new TextDecoder("utf-8");
const enc = new TextEncoder();

// 1. Both memories must be completely zeroed at startup (passive data segment!)
if (new Uint8Array(e.memory.buffer).some(b => b !== 0)) {
  throw new Error("memory 0 not zeroed at startup");
}
if (new Uint8Array(e["$application"].buffer).some(b => b !== 0)) {
  throw new Error("memory 1 not zeroed at startup");
}

function readStr(ptr) {
  const p = ptr >>> 0;
  if (p === 0) return null;
  const dv = new DataView(e["$application"].buffer);
  const u8 = new Uint8Array(e["$application"].buffer);
  const len = dv.getUint32(p - 4, true);
  if (u8[p + len] !== 0) throw new Error("missing NUL terminator");
  return dec.decode(u8.subarray(p, p + len));
}

function pushStr(str) {
  const raw = enc.encode(str);
  const base = e.__dew_stack_alloc(4 + raw.length + 1, 4) >>> 0;
  const dv = new DataView(e["$application"].buffer);
  const u8 = new Uint8Array(e["$application"].buffer);
  dv.setUint32(base, raw.length, true);
  u8.set(raw, base + 4);
  u8[base + 4 + raw.length] = 0;
  return base + 4;
}

// 2. Wasm mutable global & void Unit export
if (e.bump_counter() !== undefined) throw new Error("expected void return from bump_counter");
if (e.bump_and_read() !== 12) throw new Error("expected BUILT_COUNT=12");
if (e.bump_and_read() !== 13) throw new Error("expected BUILT_COUNT=13");

// 3. Option-A passive string literals & string input/concat
const mark0 = e.__dew_stack_save() >>> 0;
if (mark0 !== 64) throw new Error("expected initial $__host_sp=64, got " + mark0);
const g = readStr(e.get_greeting());
if (g !== "Hello, Dewdrop 💧!") throw new Error("greeting mismatch: " + g);
const namePtr = pushStr("Wasm");
if ((e.str_first_and_len(namePtr) >>> 0) !== ((4 << 8) | 87)) throw new Error("str_first_and_len mismatch");
if (readStr(e.concat_greeting(namePtr)) !== "Hello, Wasm!") throw new Error("concat_greeting mismatch");
e.__dew_stack_restore(mark0);
if ((e.__dew_stack_save() >>> 0) !== 64) throw new Error("sp leak after strings");

// 4. Caller-allocated sret for nested #repr(C) struct Report
const mark1 = e.__dew_stack_save() >>> 0;
const rSize = e.report_size() >>> 0;
const rAlign = e.report_align() >>> 0;
const out = e.__dew_stack_alloc(rSize, rAlign) >>> 0;
if (e.build_report(out, 77, 12345678901234567n, 98.5) !== undefined) {
  throw new Error("expected void sret return from build_report");
}
const dv1 = new DataView(e["$application"].buffer);
const u8_1 = new Uint8Array(e["$application"].buffer);
const hdr = out + (e.report_off_header() >>> 0);
const labelPtr = dv1.getUint32(out + (e.report_off_label() >>> 0), true);
if (dv1.getUint16(hdr, true) !== 2 || dv1.getUint8(hdr + 2) !== 5 || dv1.getUint32(hdr + (e.header_off_id() >>> 0), true) !== 77) {
  throw new Error("Report.header mismatch");
}
if (dv1.getBigUint64(out + (e.report_off_total() >>> 0), true) !== 12345678901234567n) throw new Error("Report.total mismatch");
if (dv1.getFloat64(out + (e.report_off_score() >>> 0), true) !== 98.5) throw new Error("Report.score mismatch");
if (readStr(labelPtr) !== "Hello, Dewdrop 💧!") throw new Error("Report.label mismatch");
const tag = Array.from(u8_1.subarray(out + (e.report_off_tag() >>> 0), out + (e.report_off_tag() >>> 0) + 4));
if (tag.join(",") !== "68,69,87,0") throw new Error("Report.tag mismatch: " + tag);

// Pass struct back by pointer
const expectedSum = 12345678901234567n + 77n + 20n + 68n;
if (e.sum_report_fields(out) !== expectedSum) throw new Error("sum_report_fields mismatch");
e.__dew_stack_restore(mark1);

// 5. stdlib/ptr.dew Ptr<Pair>/MutPtr<Pair> + raw_read/raw_write::<Pair> on memory 1
const mark2 = e.__dew_stack_save() >>> 0;
const pSrc = e.__dew_stack_alloc(16, 8) >>> 0;
const pDst = e.__dew_stack_alloc(16, 8) >>> 0;
const dvPair = new DataView(e["$application"].buffer);
dvPair.setUint32(pSrc, 99, true);
dvPair.setBigUint64(pSrc + 8, 4242424242n, true);
if (e.copy_pair_raw(pDst, pSrc) !== undefined) throw new Error("expected void return from copy_pair_raw");
const dvPairAfter = new DataView(e["$application"].buffer);
if (dvPairAfter.getUint32(pDst, true) !== 99 || dvPairAfter.getBigUint64(pDst + 8, true) !== 4242424242n) {
  throw new Error("copy_pair_raw mismatch");
}
e.__dew_stack_restore(mark2);
if ((e.__dew_stack_save() >>> 0) !== 64) throw new Error("sp leak after copy_pair_raw");

// 6. OP_ALLOCA auto-reclaim
if (e.use_local_alloca(10, 32n) !== 42n) throw new Error("use_local_alloca mismatch");
if ((e.__dew_stack_save() >>> 0) !== 64) throw new Error("alloca leaked sp");

// 7. Memory 0 remained 100% untouched through ALL memory-1 operations!
if (new Uint8Array(e.memory.buffer).some(b => b !== 0)) {
  throw new Error("memory 0 was modified by memory 1 operations!");
}
if (e.touch_mem0(0x11223344) !== 0x11223344) throw new Error("mem0 store/load failed");
if (new DataView(e.memory.buffer).getUint32(0, true) !== 0x11223344) throw new Error("mem0 readback failed");

// 8. Large guest allocation (> 64 KiB) triggers memory.grow 1, plus __dew_stack_reset
const pBig = e.guest_large_alloc(70000) >>> 0;
if (pBig % 16 !== 0) throw new Error("16-byte alignment failed");
if (new DataView(e["$application"].buffer).getBigUint64(pBig, true) !== 0xCAFE_BABE_1234_5678n) {
  throw new Error("large alloc write failed");
}
e.__dew_stack_reset();
if ((e.__dew_stack_save() >>> 0) !== 64) throw new Error("stack_reset failed");

// 9. Defensive traps on bad restore & non-power-of-two align
for (const bad of [
  () => e.__dew_stack_restore(128),
  () => e.__dew_stack_restore(16),
  () => e.__dew_stack_alloc(8, 3),
]) {
  let trapped = false;
  try { bad(); } catch { trapped = true; }
  if (!trapped) throw new Error("expected Wasm trap");
}

console.log("PASS: Freestanding Wasm ABI v2 end-to-end checks succeeded");
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve()

    with tempfile.TemporaryDirectory(prefix="dew-wasm-fs-abi-") as td:
        work = Path(td)
        src = work / "abi_v2.dew"
        wasm = work / "abi_v2.wasm"
        host = work / "host.mjs"
        src.write_text(DEW_SOURCE, encoding="utf-8")
        host.write_text(HOST_JS, encoding="utf-8")

        # Compile with --verify-ir + stdlib/ptr.dew
        with wasm.open("wb") as out:
            r = subprocess.run(
                [str(compiler), "--verify-ir", "-Dtarget=wasm32-unknown", str(src), str(ROOT / "stdlib" / "ptr.dew")],
                stdout=out, stderr=subprocess.PIPE, timeout=60,
            )
        if r.returncode != 0:
            raise AssertionError(f"compilation failed:\n{r.stderr.decode(errors='replace')}")

        # Validate Wasm binary with wasm2wat --enable-all and check void signatures
        wat = subprocess.run(["wasm2wat", "--enable-all", str(wasm)], capture_output=True, text=True, check=True).stdout
        assert '(global (;0;) (mut i32) (i32.const 64))' in wat, "missing $__host_sp mutable global 0"
        assert '(data (;0;)' in wat and 'memory.init 0 1' in wat, "missing passive data segment / memory.init 0 1"
        assert '(export "__dew_stack_save"' in wat, "missing __dew_stack_save export"
        assert '(export "__dew_stack_alloc"' in wat, "missing __dew_stack_alloc export"
        assert '(export "__dew_stack_restore"' in wat, "missing __dew_stack_restore export"
        assert '(export "__dew_stack_reset"' in wat, "missing __dew_stack_reset export"
        assert '(import ' not in wat, f"unexpected imports in freestanding Wasm module:\n{wat[:400]}"

        # Execute end-to-end in Node.js
        run_node = subprocess.run(["node", str(host), str(wasm)], capture_output=True, text=True, timeout=30)
        if run_node.returncode != 0:
            raise AssertionError(f"Node.js host failed:\n{run_node.stdout}\n{run_node.stderr}")
        print(run_node.stdout.strip())

        # Negative check: addr_of_mut on a static array on Wasm must fail (never silently emit 0)
        bad_src = work / "bad_static_addr.dew"
        bad_src.write_text("freestanding;\nstatic mut BUF: [U8; 16] = zeroed\nexport fn f() -> USize { unsafe { addr_of_mut(BUF) } }\n", encoding="utf-8")
        bad_r = subprocess.run(
            [str(compiler), "-Dtarget=wasm32-unknown", str(bad_src)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
        )
        assert bad_r.returncode != 0, "addr_of_mut(static) on Wasm should be rejected"
        print("PASS: addr_of_mut(static) cleanly rejected on Wasm")


if __name__ == "__main__":
    main()
