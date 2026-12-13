#!/usr/bin/env python3
"""End-to-end verification suite for Dewdrop's native memory primitives and kernel foundation."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent


def run(cmd, **kwargs):
    return subprocess.run(cmd, cwd=ROOT, **kwargs)


def check_target_widths_and_layouts(compiler, td):
    src = r'''
#repr(C)
struct PageFrame {
    phys: U64
    flags: U32
    refcnt: U16
    order: U8
    zone: U8
}

#repr(C)
#align(4096)
struct PageTable {
    entries: [U64; 512]
}

#repr(C)
struct Mixed {
    a: U8
    b: U64
    c: U16
    d: U32
}

#repr(packed)
struct PackedMixed {
    a: U8
    b: U64
    c: U16
    d: U32
}

#repr(transparent)
struct WrappedU64 {
    inner: U64
}

pub opaque enum Outer {
    Outer(Inner)
}
pub opaque enum Inner {
    Inner(U64)
}

#repr(C)
struct RecNode<T> {
    val: T
    next: MutPtr<RecNode<T>>
}

pub fn check_layouts() -> U32 {
    if sizeof::<PageFrame>() != 16usize || alignof::<PageFrame>() != 8usize { return 1; }
    if offsetof::<PageFrame>("flags") != 8usize || offsetof::<PageFrame>("refcnt") != 12usize { return 2; }
    if sizeof::<PageTable>() != 4096usize || alignof::<PageTable>() != 4096usize { return 3; }
    if sizeof::<Mixed>() != 24usize || paddingof::<Mixed>() != 9usize { return 4; }
    if sizeof::<PackedMixed>() != 15usize || alignof::<PackedMixed>() != 1usize || paddingof::<PackedMixed>() != 0usize { return 5; }
    if sizeof::<WrappedU64>() != 8usize || alignof::<WrappedU64>() != 8usize { return 6; }
    if sizeof::<Outer>() != 8usize || alignof::<Outer>() != 8usize { return 7; }
    if sizeof::<RecNode<U32>>() != sizeof::<USize>() * 2usize { return 8; }
    if target_pointer_width() != sizeof::<USize>() { return 9; }
    if !target_is_little_endian() { return 10; }
    0u32
}
'''
    p = td / "layouts.dew"
    p.write_text(src)
    # 64-bit targets
    for tgt in ("x86_64", "aarch64", "riscv64"):
        r = run([str(compiler), f"-Dtarget={tgt}", "-Dos=linux",
                 "--module", "ptr", str(ROOT / "stdlib/ptr.dew"),
                 "--module", "test", str(p)],
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        assert r.returncode == 0, f"layouts failed on {tgt}:\n{r.stderr.decode()}"
    # 32-bit Wasm target
    wasm_out = td / "layouts.wasm"
    with wasm_out.open("wb") as f:
        r = run([str(compiler), "-Dtarget=wasm32-unknown", "-Dos=unknown",
                 "--module", "ptr", str(ROOT / "stdlib/ptr.dew"),
                 "--module", "test", str(p)], stdout=f, stderr=subprocess.PIPE)
    assert r.returncode == 0, f"layouts failed on wasm32:\n{r.stderr.decode()}"
    v = run(["wasm-validate", str(wasm_out)], capture_output=True, text=True)
    assert v.returncode == 0, f"wasm-validate failed:\n{v.stderr}"
    print("PASS: target widths, narrow ints, native layouts, nested transparent ADTs (x86_64/aarch64/riscv64/wasm32)")


def check_stdlib_and_allocators(dew, compiler, td):
    src = r'''
#repr(C)
struct Item {
    id: U64
    tag: U32
    pad: U32
}

fn fn_mul(a: U32, b: U32) -> U32 { a * b }

export fn test_typed_ptr_load(p: Ptr<U64>) -> U64 {
    unsafe { ptr_read(p) }
}

export fn test_typed_ptr_store(p: MutPtr<U64>, v: U64) -> Unit {
    unsafe { mut_ptr_write(p, v) }
}

export fn test_niche_unwrap(opt: Option<NonNull<U64>>) -> USize {
    match opt {
        Option::None => 0usize
        Option::Some(nn) => non_null_addr(nn)
    }
}

fn run_all() -> U32 {
    // 1. Ptr, MutPtr, NonNull, Option<NonNull<T>>, fn ptr
    if sizeof::<Ptr<U64>>() != sizeof::<USize>() { return 1; }
    if sizeof::<Option<NonNull<U64>>>() != sizeof::<USize>() { return 2; }
    if sizeof::<Option<fn(U32, U32) -> U32>>() != sizeof::<USize>() { return 3; }
    if sizeof::<Slice<U64>>() != sizeof::<USize>() * 2usize { return 4; }
    if sizeof::<ListNode>() != sizeof::<USize>() * 2usize { return 5; }

    let fp: fn(U32, U32) -> U32 = fn_ptr(fn_mul)
    let opt_fp: Option<fn(U32, U32) -> U32> = Option::Some(fp)
    let fres = match opt_fp { Option::Some(f) => f(6u32, 7u32); Option::None => 0u32 }
    if fres != 42u32 { return 6; }

    // 2. Native slices + checked subrange
    var raw_arr: [U64; 16] = zeroed
    let ms = unsafe { mut_slice_from_raw_parts::<U64>(mut_ptr_from_addr::<U64>(addr_of_mut(raw_arr)), 16usize) }
    var i = 0usize
    while i < 16usize {
        mut_slice_set(ms, i, u64_from_usize(i * 3usize + 1usize))
        i = i + 1usize
    }
    let sub = slice_subrange(mut_slice_as_const(ms), 4usize, 10usize)
    if slice_len(sub) != 6usize || slice_at(sub, 0usize) != 13u64 || slice_at(sub, 5usize) != 28u64 { return 7; }

    // 3. Address domains
    let pa = phys_addr_new(0x201234u64)
    let aligned = phys_addr_align_down(pa)
    if frame_id_raw(page_addr_to_frame(aligned)) != 0x201u64 { return 8; }
    let h = handle_new::<Item>(99u32)
    if handle_raw(h) != 99u32 { return 9; }

    // 4. Atomics
    var at32: AtomicU32 = zeroed
    let ap32 = mut_ptr_from_addr::<AtomicU32>(addr_of_mut(at32))
    unsafe {
        atomic_u32_store_release(ap32, 10u32)
        if atomic_u32_fetch_add(ap32, 5u32) != 10u32 { return 10; }
        if atomic_u32_fetch_sub(ap32, 2u32) != 15u32 { return 11; }
        if atomic_u32_cas(ap32, 13u32, 42u32) != 13u32 { return 12; }
        if atomic_u32_load_acquire(mut_ptr_as_const(ap32)) != 42u32 { return 13; }
    }

    // 5. BumpAllocator
    var bmem: [U8; 256] = zeroed
    var bump: BumpAllocator = zeroed
    let bp = mut_ptr_from_addr::<BumpAllocator>(addr_of_mut(bump))
    bump_init(bp, mut_ptr_from_addr::<U8>(addr_of_mut(bmem)), 256usize)
    let ba = bump_alloc(bp, 17usize, 32usize)
    let ba_addr = match ba { Option::Some(nn) => non_null_addr(nn); Option::None => 0usize }
    if ba_addr == 0usize || (ba_addr & 31usize) != 0usize { return 14; }
    match bump_alloc(bp, 500usize, 8usize) { Option::None => { let _ = 0u32; }; Option::Some(_) => return 15 }

    // 6. ObjectPool<Item>
    var pmem: [U8; 256] = zeroed
    var pool: ObjectPool<Item> = zeroed
    let pp = mut_ptr_from_addr::<ObjectPool<Item>>(addr_of_mut(pool))
    let pcap = unsafe { pool_init::<Item>(pp, mut_ptr_from_addr::<U8>(addr_of_mut(pmem)), 256usize) }
    if pcap < 8usize { return 16; }
    let p0 = match pool_alloc::<Item>(pp) { Option::Some(n) => n; Option::None => return 17 }
    if !unsafe { pool_free::<Item>(pp, p0) } { return 18; }
    if pool_available::<Item>(mut_ptr_as_const(pp)) != pcap { return 19; }

    // 7. FrameBitmapAllocator
    var bm: [U64; 4] = zeroed
    var fa: FrameBitmapAllocator = zeroed
    let fap = mut_ptr_from_addr::<FrameBitmapAllocator>(addr_of_mut(fa))
    if !unsafe { frame_alloc_init(fap, mut_ptr_from_addr::<U64>(addr_of_mut(bm)), 4usize, 16u64, 128usize) } { return 20; }
    let f0 = match frame_alloc(fap) { Option::Some(f) => f; Option::None => return 21 }
    let fc = match frame_alloc_contiguous(fap, 8usize) { Option::Some(f) => f; Option::None => return 22 }
    if frame_id_raw(f0) != 16u64 || frame_id_raw(fc) != 17u64 { return 23; }
    if !frame_free(fap, f0) || frame_free(fap, f0) { return 24; } // double free rejected

    // 8. IntrusiveList
    var list: IntrusiveList = zeroed
    let lp = mut_ptr_from_addr::<IntrusiveList>(addr_of_mut(list))
    list_init(lp)
    var lns: [ListNode; 8] = zeroed
    let lb = addr_of_mut(lns)
    i = 0usize
    while i < 8usize {
        let np = mut_ptr_from_addr::<ListNode>(lb + i * sizeof::<ListNode>())
        list_node_init(np)
        unsafe { list_push_back(lp, non_null_new_unchecked(np)) }
        i = i + 1usize
    }
    if list_len(mut_ptr_as_const(lp)) != 8usize { return 25; }
    var popped = 0usize
    while !list_is_empty(mut_ptr_as_const(lp)) {
        match unsafe { list_pop_front(lp) } { Option::Some(_) => { popped = popped + 1usize }; Option::None => return 26 }
    }
    if popped != 8usize { return 27; }

    // 9. IntrusiveAvlTree (randomized 96-node stress + full invariant verification)
    var tree: IntrusiveAvlTree = zeroed
    let tp = mut_ptr_from_addr::<IntrusiveAvlTree>(addr_of_mut(tree))
    avl_tree_init(tp)
    var nodes: [AvlNode; 96] = zeroed
    let nb = addr_of_mut(nodes)
    var rng = 0x9E3779B97F4A7C15u64
    i = 0usize
    while i < 96usize {
        rng = rng * 6364136223846793005u64 + 1442695040888963407u64
        let k = ((rng >> 20u64) & 0xFFFFu64) * 128u64 + u64_from_usize(i)
        let np = mut_ptr_from_addr::<AvlNode>(nb + i * sizeof::<AvlNode>())
        avl_node_init(np, k)
        if !unsafe { avl_insert(tp, non_null_new_unchecked(np)) } { return 28; }
        if !unsafe { avl_verify_invariants(mut_ptr_as_const(tp)) } { return 29; }
        i = i + 1usize
    }
    i = 0usize
    while i < 96usize {
        let np = mut_ptr_from_addr::<AvlNode>(nb + i * sizeof::<AvlNode>())
        unsafe { avl_remove(tp, non_null_new_unchecked(np)) }
        if !unsafe { avl_verify_invariants(mut_ptr_as_const(tp)) } { return 30; }
        i = i + 2usize
    }
    if avl_len(mut_ptr_as_const(tp)) != 48usize { return 31; }

    // 10. RingBuffer<U64>
    var rb_buf: [U64; 8] = zeroed
    var rb: RingBuffer<U64> = zeroed
    let rbp = mut_ptr_from_addr::<RingBuffer<U64>>(addr_of_mut(rb))
    unsafe { ring_init::<U64>(rbp, mut_ptr_from_addr::<U64>(addr_of_mut(rb_buf)), 8usize) }
    var r = 0u64
    while r < 30u64 {
        if !ring_push::<U64>(rbp, r) { return 32; }
        let got = match ring_pop::<U64>(rbp) { Option::Some(v) => v; Option::None => 999u64 }
        if got != r { return 33; }
        r = r + 1u64
    }

    // 11. SlabAllocator<Item> (2 pages, alloc, free, reclaim)
    var sp0: SlabPage = zeroed
    var sp1: SlabPage = zeroed
    var slab: SlabAllocator<Item> = zeroed
    let slp = mut_ptr_from_addr::<SlabAllocator<Item>>(addr_of_mut(slab))
    slab_init::<Item>(slp)
    let c0 = unsafe { slab_add_page::<Item>(slp, mut_ptr_from_addr::<SlabPage>(addr_of_mut(sp0))) }
    let _ = unsafe { slab_add_page::<Item>(slp, mut_ptr_from_addr::<SlabPage>(addr_of_mut(sp1))) }
    if c0 < 200u32 { return 34; }
    let s0 = match slab_alloc::<Item>(slp) { Option::Some(n) => n; Option::None => return 35 }
    match unsafe { slab_reclaim_empty_page::<Item>(slp) } { Option::Some(_) => { let _ = 0u32; }; Option::None => return 36 }
    if !unsafe { slab_free::<Item>(slp, s0) } { return 37; }
    match unsafe { slab_reclaim_empty_page::<Item>(slp) } { Option::Some(_) => { let _ = 0u32; }; Option::None => return 38 }
    if slab_page_count::<Item>(mut_ptr_as_const(slp)) != 0usize { return 39; }
    0u32
}

pub fn main() -> U32 {
    let rc = run_all()
    if rc == 0u32 { 42u32 } else { rc }
}
'''
    p = td / "alloc_suite.dew"
    p.write_text(src)
    exe = td / "alloc_suite"
    mod_args = [
        "--module", "ptr", str(ROOT / "stdlib/ptr.dew"),
        "--module", "slice", str(ROOT / "stdlib/slice.dew"),
        "--module", "addr", str(ROOT / "stdlib/addr.dew"),
        "--module", "atomic", str(ROOT / "stdlib/atomic.dew"),
        "--module", "alloc", str(ROOT / "stdlib/alloc_foundation.dew"),
    ]
    build = [str(dew), "build", "--compiler", str(compiler)]
    r = run([*build, *mod_args, str(p), "-o", str(exe)], capture_output=True, text=True)
    assert r.returncode == 0, f"alloc_suite build failed:\n{r.stderr}"
    ex = run([str(exe)], capture_output=True)
    assert ex.returncode == 42, f"alloc_suite returned {ex.returncode}, expected 42"

    # Verify slice OOB deterministically traps (exit code 70)
    oob_src = td / "slice_oob.dew"
    oob_src.write_text(r'''
pub fn main() -> U32 {
    var a: [U64; 4] = zeroed
    let s = unsafe { slice_from_raw_parts::<U64>(ptr_from_addr::<U64>(addr_of(a)), 4usize) }
    let v = slice_at(s, 4usize)
    u32_from_u64_trunc(v)
}
''')
    oob_exe = td / "slice_oob"
    r = run([*build, "--module", "ptr", str(ROOT / "stdlib/ptr.dew"),
             "--module", "slice", str(ROOT / "stdlib/slice.dew"), str(oob_src), "-o", str(oob_exe)],
            capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    oob_run = run([str(oob_exe)], capture_output=True)
    assert oob_run.returncode == 70, f"slice OOB expected trap 70, got {oob_run.returncode}"

    # Machine-code inspection on hot typed pointer load/store and niche unwrap
    obj = td / "alloc_suite.o"
    r = run([*build, "--emit-obj", *mod_args, str(p), "-o", str(obj)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    dis = run(["llvm-objdump", "-d", str(obj)], capture_output=True, text=True).stdout
    for fn_name in ("dw_test_typed_ptr_load", "dw_test_typed_ptr_store", "dw_test_niche_unwrap"):
        idx = dis.find(f"<{fn_name}>:")
        assert idx != -1, f"missing {fn_name} in objdump"
        end = dis.find("\n\n", idx)
        body = dis[idx:end]
        assert "dd_" not in body, f"{fn_name} unexpectedly calls checked runtime:\n{body}"
    print("PASS: all 5 stdlib modules, 7 allocators/data structures, slice OOB trap (70), and objdump zero-overhead audit")


def check_bare_metal_kernel(dew, compiler, td):
    ksrc = td / "kernel.dew"
    ksrc.write_text(r'''
#repr(C)
#align(4096)
struct PageTable {
    entries: [U64; 512]
}

#section(".rodata.boot")
pub static KERNEL_MAGIC: U32 = 0xE85250D6u32

#align(4096)
#section(".bss.page_tables")
pub static mut KERNEL_PML4: PageTable = zeroed

pub static mut TICK_COUNT: U64 = zeroed

pub fn kmain(dtb: USize) -> U64 {
    unsafe {
        irq_disable()
        raw_write::<U64>(addr_of_mut(KERNEL_PML4), 0x3u64)
        let cr2 = read_cr2()
        let cr3 = read_cr3()
        write_cr3(cr3)
        invlpg(dtb)
        port_out8(0x3F8u16, 0x41u8)
        let st = port_in8(0x3FDu16)
        let msr = rdmsr(0xC0000080u32)
        wrmsr(0xC0000080u32, msr)
        let ticks = atomic_fetch_add::<U64>(addr_of_mut(TICK_COUNT), 1u64, 4u32)
        memory_fence(4u32)
        cpu_pause()
        irq_enable()
        cpu_halt()
        cr2 + ticks + u64_from_u8(st) + u64_from_u32(KERNEL_MAGIC)
    }
}
''')
    kobj = td / "kernel.o"
    build = [str(dew), "build", "--compiler", str(compiler), "-Dtarget=x86_64",
             "-Dos=none", "-Dprofile=kernel", str(ksrc)]
    r = run([*build, "-o", str(kobj)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    syms = run(["readelf", "-Ws", str(kobj)], capture_output=True, text=True).stdout
    assert "kmain" in syms and "KERNEL_PML4" in syms and "KERNEL_MAGIC" in syms
    assert "dd_" not in syms
    for line in syms.splitlines():
        assert not ("GLOBAL" in line and "UND" in line), f"unexpected unresolved symbol: {line}"
    dis = run(["llvm-objdump", "-d", str(kobj)], capture_output=True, text=True).stdout
    for ins in ("cli", "sti", "hlt", "pause", "invlpg", "rdmsr", "wrmsr", "outb", "inb", "cr2", "cr3", "mfence"):
        assert ins in dis, f"missing kernel instruction {ins}"
    assert "xmm" not in dis and "ymm" not in dis, "unexpected SIMD in kernel profile"

    ld = td / "kernel.ld"
    ld.write_text("ENTRY(kmain)\nSECTIONS { . = 0xFFFFFFFF80000000; .rodata.boot : { *(.rodata.boot) } .text : { *(.text*) } .bss.page_tables ALIGN(4096) : { *(.bss.page_tables) } .bss : { *(.bss*) } }\n")
    kelf = td / "kernel.elf"
    # Only the Python CLI has a bare ELF link path for --os=none.
    r2 = run([*build, f"--link-arg=-T{ld}", "-o", str(kelf)], capture_output=True, text=True,
             env={**os.environ, "DEW_USE_PYTHON_CLI": "1"})
    assert r2.returncode == 0, r2.stderr
    print("PASS: bare-metal -Dos=none -Dprofile=kernel higher-half ELF (0 dd_*, 0 UND, 0 XMM/YMM)")


def check_rv64_bare_metal_kernel(dew, compiler, td):
    ksrc = td / "rv64_kernel.dew"
    ksrc.write_text(r'''
#repr(C)
#align(4096)
struct Sv39PageTable {
    entries: [U64; 512]
}

#section(".rodata.boot")
pub static RV_KERNEL_MAGIC: U32 = 0x52563634u32

#align(4096)
#section(".bss.page_tables")
pub static mut RV_ROOT_PT: Sv39PageTable = zeroed

pub static mut RV_TICK_COUNT: U64 = zeroed

export fn rv_op_pause() -> Unit { unsafe { cpu_pause() } }
export fn rv_op_halt() -> Unit { unsafe { cpu_halt() } }
export fn rv_op_irq_disable() -> Unit { unsafe { irq_disable() } }
export fn rv_op_irq_enable() -> Unit { unsafe { irq_enable() } }
export fn rv_op_invlpg(va: USize) -> Unit { unsafe { invlpg(va) } }
export fn rv_op_csrrw(val: U64) -> U64 { unsafe { csrrw(0x140u32, val) } }
export fn rv_op_csrrw_discard(val: U64) -> Unit { unsafe { let _ = csrrw(0x140u32, val); } }
export fn rv_op_csrrw_zero() -> U64 { unsafe { csrrw(0x140u32, 0u64) } }
export fn rv_op_csrrs_read() -> U64 { unsafe { csrrs(0x180u32, 0u64) } }
export fn rv_op_csrrs(mask: U64) -> U64 { unsafe { csrrs(0x104u32, mask) } }
export fn rv_op_csrrc(mask: U64) -> U64 { unsafe { csrrc(0x100u32, mask) } }
export fn rv_op_csrrwi() -> U64 { unsafe { csrrwi(0x140u32, 17u32) } }
export fn rv_op_csrrsi() -> U64 { unsafe { csrrsi(0x100u32, 2u32) } }
export fn rv_op_csrrci() -> U64 { unsafe { csrrci(0x100u32, 2u32) } }
export fn rv_op_sfence_all() -> Unit { unsafe { sfence_vma(0usize, 0usize) } }
export fn rv_op_sfence_va(va: USize) -> Unit { unsafe { sfence_vma(va, 0usize) } }
export fn rv_op_sfence_asid(asid: USize) -> Unit { unsafe { sfence_vma(0usize, asid) } }
export fn rv_op_sfence_both(va: USize, asid: USize) -> Unit { unsafe { sfence_vma(va, asid) } }
export fn rv_op_sfence_swapped(va: USize, asid: USize) -> Unit { unsafe { sfence_vma(asid, va) } }
export fn rv_op_sfence_expr_clobber(va: USize, asid: USize) -> Unit {
    unsafe { sfence_vma(va, asid + 1usize) }
}
export fn rv_op_fence_i() -> Unit { unsafe { fence_i() } }
export fn rv_op_wfi() -> Unit { unsafe { wfi() } }
export fn rv_op_sret() -> Unit { unsafe { sret() } }
export fn rv_op_ecall() -> Unit { unsafe { ecall() } }
export fn rv_op_ebreak() -> Unit { unsafe { ebreak() } }

export fn kmain(dtb: USize, asid: USize) -> U64 {
    unsafe {
        irq_disable()
        raw_write::<U64>(addr_of_mut(RV_ROOT_PT), 0xCFu64)
        let satp = csrrs(0x180u32, 0u64)
        let prev = csrrw(0x140u32, satp)
        let _ = csrrs(0x104u32, 0x222u64)
        let _ = csrrc(0x100u32, 0x2u64)
        let _ = csrrwi(0x140u32, 17u32)
        let _ = csrrsi(0x100u32, 2u32)
        let _ = csrrci(0x100u32, 2u32)
        invlpg(dtb)
        sfence_vma(0usize, 0usize)
        sfence_vma(dtb, asid)
        fence_i()
        let ticks = atomic_fetch_add::<U64>(addr_of_mut(RV_TICK_COUNT), 1u64, 4u32)
        memory_fence(4u32)
        cpu_pause()
        irq_enable()
        wfi()
        cpu_halt()
        ecall()
        ebreak()
        sret()
        prev + ticks + u64_from_u32(RV_KERNEL_MAGIC)
    }
}
''')
    kobj = td / "rv64_kernel.o"
    r = run([str(compiler), "-Dtarget=riscv64", "-Dos=none", "-Dprofile=kernel", str(ksrc)],
            capture_output=True)
    assert r.returncode == 0, f"RV64 kernel compile failed:\n{r.stderr.decode()}"
    kobj.write_bytes(r.stdout)

    syms = run(["readelf", "-Ws", str(kobj)], capture_output=True, text=True).stdout
    assert "kmain" in syms and "RV_ROOT_PT" in syms and "RV_KERNEL_MAGIC" in syms
    assert "dd_" not in syms
    for line in syms.splitlines():
        assert not ("GLOBAL" in line and "UND" in line), f"unexpected RV64 unresolved symbol: {line}"

    dis = run(["llvm-objdump", "-d", "--mattr=+a,+m,+zba,+zbb,+zicsr,+zifencei", str(kobj)],
              capture_output=True, text=True).stdout
    assert "<unknown>" not in dis, f"RV64 kernel objdump contained <unknown>:\n{dis}"
    for fp_tok in ("\tfld\t", "\tfsd\t", "\tfadd.", "\tvset"):
        assert fp_tok not in dis, f"unexpected FP/SIMD instruction `{fp_tok.strip()}` in RV64 kernel profile"

    def fn_words(name):
        marker = f"<{name}>:"
        idx = dis.find(marker)
        assert idx != -1, f"missing <{name}> in RV64 kernel objdump"
        end = dis.find("\n\n", idx)
        body = dis[idx:] if end == -1 else dis[idx:end]
        words = []
        for line in body.splitlines()[1:]:
            if ":" not in line:
                continue
            rest = line.split(":", 1)[1].strip().split()
            if rest and len(rest[0]) == 8:
                try:
                    words.append(int(rest[0], 16))
                except ValueError:
                    pass
        return words, body

    # Verify exact expected 32-bit machine words for every single wired RV64 cpu.priv op
    expected_words = [
        ("rv_op_pause", 0x00000013, "nop"),
        ("rv_op_halt", 0x10500073, "wfi"),
        ("rv_op_irq_disable", 0x10017073, "csrci sstatus, 2"),
        ("rv_op_irq_enable", 0x10016073, "csrsi sstatus, 2"),
        ("rv_op_invlpg", 0x12050073, "sfence.vma a0, zero"),
        ("rv_op_csrrw", 0x14051573, "csrrw a0, sscratch, a0"),
        ("rv_op_csrrw_discard", 0x14051073, "csrw sscratch, a0"),
        ("rv_op_csrrw_zero", 0x14001573, "csrrw a0, sscratch, zero"),
        ("rv_op_csrrs_read", 0x18002573, "csrrs a0, satp, zero"),
        ("rv_op_csrrs", 0x10452573, "csrrs a0, sie, a0"),
        ("rv_op_csrrc", 0x10053573, "csrrc a0, sstatus, a0"),
        ("rv_op_csrrwi", 0x1408d573, "csrrwi a0, sscratch, 17"),
        ("rv_op_csrrsi", 0x10016573, "csrrsi a0, sstatus, 2"),
        ("rv_op_csrrci", 0x10017573, "csrrci a0, sstatus, 2"),
        ("rv_op_sfence_all", 0x12000073, "sfence.vma zero, zero"),
        ("rv_op_sfence_va", 0x12050073, "sfence.vma a0, zero"),
        ("rv_op_sfence_asid", 0x12b00073, "sfence.vma zero, a1"),
        ("rv_op_sfence_both", 0x12b50073, "sfence.vma a0, a1"),
        ("rv_op_sfence_swapped", 0x12b50073, "sfence.vma a0, a1"),
        ("rv_op_sfence_expr_clobber", 0x12b50073, "sfence.vma a0, a1"),
        ("rv_op_fence_i", 0x0000100f, "fence.i"),
        ("rv_op_wfi", 0x10500073, "wfi"),
        ("rv_op_sret", 0x10200073, "sret"),
        ("rv_op_ecall", 0x00000073, "ecall"),
        ("rv_op_ebreak", 0x00100073, "ebreak"),
    ]
    for fn_name, word, desc in expected_words:
        words, body = fn_words(fn_name)
        assert word in words, (
            f"{fn_name} missing expected RV64 machine word 0x{word:08x} ({desc});\n"
            f"emitted words={[f'0x{w:08x}' for w in words]}\n{body}"
        )

    # Verify rv_op_sfence_expr_clobber writes a1 (from asid+1) BEFORE the final write to a0 (va)
    clobber_words, clobber_body = fn_words("rv_op_sfence_expr_clobber")
    sfence_idx = clobber_words.index(0x12b50073)
    assert sfence_idx >= 2, f"unexpected rv_op_sfence_expr_clobber body:\n{clobber_body}"
    def rd_writes(words, reg):
        return [
            i for i, w in enumerate(words)
            if (w & 0x7F) in (0x03, 0x13, 0x17, 0x1B, 0x33, 0x37, 0x3B) and ((w >> 7) & 31) == reg
        ]
    a1_writes = rd_writes(clobber_words[:sfence_idx], 11)
    a0_writes = rd_writes(clobber_words[:sfence_idx], 10)
    assert a1_writes and a0_writes and a1_writes[-1] < a0_writes[-1], (
        f"rv_op_sfence_expr_clobber wrote a1 after clobbering a0:\n{clobber_body}"
    )

    print("PASS: RV64 bare-metal -Dos=none -Dprofile=kernel S-mode privileged encodings (25 exact word checks, 0 dd_*, 0 UND, 0 FP/SIMD)")


def check_unsafe_fn_pointer(dew, compiler, td):
    source = td / "unsafe_fn_pointer.dew"
    source.write_text(r'''
fn add_one(n: U32) -> U32 { n + 1u32 }
unsafe fn unsafe_add_one(n: U32) -> U32 { n + 1u32 }

fn keep(f: unsafe fn(U32) -> U32) -> unsafe fn(U32) -> U32 { f }

pub fn main() -> U32 {
    let safe: fn(U32) -> U32 = fn_ptr(add_one)
    let callback: unsafe fn(U32) -> U32 = unsafe_add_one
    let identity: fn(unsafe fn(U32) -> U32) -> unsafe fn(U32) -> U32 = fn_ptr(keep)
    let typed = identity(callback)
    let input = safe(40u32)
    unsafe { typed(input) }
}
''')
    executable = td / "unsafe_fn_pointer"
    result = run([str(dew), "build", "--compiler", str(compiler), str(source),
                  "-o", str(executable)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    result = run([str(executable)], capture_output=True)
    assert result.returncode == 42, f"unsafe_fn_pointer returned {result.returncode}, expected 42"
    print("PASS: explicit unsafe function pointers and nested signatures")


def check_negatives(compiler, td):
    cases = [
        ("construct_ptr", "pub fn f() -> Ptr<U64> { Ptr::<U64>::Ptr(0usize) }\n", True),
        ("extract_ptr", "pub fn f(p: Ptr<U64>) -> USize { match p { Ptr(a) => a } }\n", True),
        ("construct_phys", "pub fn f() -> PhysAddr { PhysAddr::PhysAddr(0u64) }\n", True),
        ("extract_phys", "pub fn f(p: PhysAddr) -> U64 { match p { PhysAddr(v) => v } }\n", True),
        ("mix_phys_virt", "pub fn f(p: PhysAddr) -> VirtAddr { p }\n", True),
        ("mix_user_ptr", "pub fn f(u: UserPtr<U8>) -> Ptr<U8> { u }\n", True),
        ("raw_read_no_unsafe", "pub fn f(p: USize) -> U64 { raw_read::<U64>(p) }\n", False),
        ("unsafe_fn_no_unsafe", "unsafe fn u() -> U32 { 1 }\npub fn f() -> U32 { u() }\n", False),
        ("unsafe_fn_ptr_no_unsafe", "unsafe fn u() -> U32 { 1 }\npub fn f() -> U32 { let p: unsafe fn() -> U32 = fn_ptr(u); p() }\n", False),
        ("unsafe_fn_ptr_as_safe", "unsafe fn u() -> U32 { 1 }\npub fn f() -> U32 { unsafe { let p: fn() -> U32 = fn_ptr(u); p() } }\n", False),
        ("safe_fn_ptr_as_unsafe", "fn u() -> U32 { 1 }\npub fn f() -> U32 { unsafe { let p: unsafe fn() -> U32 = fn_ptr(u); p() } }\n", False),
        ("addr_of_mut_on_let", "pub fn f() -> USize { let x: U64 = 1; addr_of_mut(x) }\n", False),
        ("zeroed_on_non_zero", "#non_zero\npub opaque enum NZ { NZ(USize) }\npub fn f() -> USize { var x: NZ = zeroed; addr_of(x) }\n", False),
        ("non_zero_literal_zero", "#non_zero\npub opaque enum NZ { NZ(USize) }\npub fn f() -> NZ { unsafe { NZ::NZ(0usize) } }\n", False),
        ("read_uninit_direct", "pub fn f() -> U64 { var x: U64 = uninit; x }\n", False),
        ("direct_inline_cycle", "#repr(C)\nstruct Bad { next: Bad }\npub fn f() -> USize { sizeof::<Bad>() }\n", False),
        ("packed_and_align", "#repr(packed)\n#align(8)\nstruct Bad { a: U8 }\npub fn f() -> USize { sizeof::<Bad>() }\n", False),
        ("fn_ptr_from_addr_no_unsafe", "pub fn f(a: USize) -> fn(U32) -> U32 { fn_ptr_from_addr::<fn(U32) -> U32>(a) }\n", False),
        ("unsafe_fn_ptr_from_addr_no_unsafe", "pub fn f(a: USize) -> unsafe fn(U32) -> U32 { fn_ptr_from_addr::<unsafe fn(U32) -> U32>(a) }\n", False),
        ("atomic_load_release", "pub fn f(p: USize) -> U32 { unsafe { atomic_load::<U32>(p, 2u32) } }\n", False),
        ("atomic_store_acquire", "pub fn f(p: USize) -> Unit { unsafe { atomic_store::<U32>(p, 1u32, 1u32) } }\n", False),
        ("atomic_cas_fail_release", "pub fn f(p: USize) -> U32 { unsafe { atomic_cas::<U32>(p, 0u32, 1u32, 4u32, 2u32) } }\n", False),
        ("memory_fence_relaxed", "pub fn f() -> Unit { unsafe { memory_fence(0u32) } }\n", False),
        ("static_mut_read_no_unsafe", "static mut X: U32 = 1u32\npub fn f() -> U32 { X }\n", False),
        ("static_addr_mut_const", "static X: U32 = 1u32\npub fn f() -> USize { addr_of_mut(X) }\n", False),
        ("priv_no_unsafe", "freestanding;\npub fn f() -> Unit { irq_disable() }\n", False),
        ("priv_host_profile", "pub fn f() -> Unit { unsafe { irq_disable() } }\n", False),
        ("rv_sret_no_unsafe", "freestanding;\npub fn f() -> Unit { sret() }\n", False),
        ("rv_sret_host_profile", "pub fn f() -> Unit { unsafe { sret() } }\n", False),
        ("rv_csr_oob", "freestanding;\npub fn f(v: U64) -> U64 { unsafe { csrrw(0x1000u32, v) } }\n", False),
        ("rv_csr_non_const", "freestanding;\npub fn f(c: U32, v: U64) -> U64 { unsafe { csrrw(c, v) } }\n", False),
        ("rv_uimm_oob", "freestanding;\npub fn f() -> U64 { unsafe { csrrwi(0x100u32, 32u32) } }\n", False),
        ("rv_uimm_non_const", "freestanding;\npub fn f(u: U32) -> U64 { unsafe { csrrwi(0x100u32, u) } }\n", False),
        ("rv_csr_neg_i8", "freestanding;\npub fn f(v: U64) -> U64 { unsafe { csrrw(-1i8, v) } }\n", False),
        ("rv_csr_neg_i32", "freestanding;\npub fn f(v: U64) -> U64 { unsafe { csrrw(-1i32, v) } }\n", False),
        ("rv_uimm_neg_i32", "freestanding;\npub fn f() -> U64 { unsafe { csrrwi(0x100u32, -1i32) } }\n", False),
        ("rv_csrrw_bad_val_ty", "freestanding;\npub fn f(v: U32) -> U64 { unsafe { csrrw(0x100u32, v) } }\n", False),
        ("rv_sfence_bad_arg_ty", "freestanding;\npub fn f() -> Unit { unsafe { sfence_vma(0u32, 0usize) } }\n", False),
    ]
    for name, src, with_stdlib in cases:
        p = td / f"neg_{name}.dew"
        p.write_text(src)
        cmd = [str(compiler), "-Dtarget=x86_64", "-Dos=linux"]
        if with_stdlib:
            cmd.extend(["--module", "ptr", str(ROOT / "stdlib/ptr.dew"),
                        "--module", "addr", str(ROOT / "stdlib/addr.dew"),
                        "--module", "consumer", str(p)])
        else:
            cmd.append(str(p))
        r = run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        assert r.returncode != 0, f"NEGATIVE TEST UNEXPECTEDLY ACCEPTED: {name}"
    print(f"PASS: all {len(cases)} negative safety/opacity/ordering/layout tests rejected")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    dew = ROOT / "dew"
    with tempfile.TemporaryDirectory(prefix="dew-native-mem-") as td:
        td_path = Path(td)
        check_target_widths_and_layouts(compiler, td_path)
        check_stdlib_and_allocators(dew, compiler, td_path)
        check_bare_metal_kernel(dew, compiler, td_path)
        check_rv64_bare_metal_kernel(dew, compiler, td_path)
        check_unsafe_fn_pointer(dew, compiler, td_path)
        check_negatives(compiler, td_path)
    print("ALL NATIVE MEMORY & KERNEL FOUNDATION CHECKS PASSED!")


if __name__ == "__main__":
    main()
