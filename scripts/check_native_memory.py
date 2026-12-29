#!/usr/bin/env python3
"""End-to-end verification suite for Dewdrop's native memory primitives and kernel foundation."""

import argparse
import os
from pathlib import Path
import shutil
import struct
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
        r = run([str(compiler), f"--target={tgt}", "--os=linux",
                 "--module", "ptr", str(ROOT / "stdlib/ptr.dew"),
                 "--module", "test", str(p)],
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        assert r.returncode == 0, f"layouts failed on {tgt}:\n{r.stderr.decode()}"
    # 32-bit Wasm target
    wasm_out = td / "layouts.wasm"
    with wasm_out.open("wb") as f:
        r = run([str(compiler), "--target=wasm32-unknown", "--os=unknown",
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

#repr(C)
struct VmaKey {
    asid: U32
    pad: U32
    base: U64
}

#impl(ord)
pub fn VmaKey::cmp(a: VmaKey, b: VmaKey) -> I32 {
    if a.asid < b.asid { return -1; }
    if a.asid > b.asid { return 1; }
    if a.base < b.base { -1 } else if a.base > b.base { 1 } else { 0 }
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
    var tree: IntrusiveAvlTree<U64> = zeroed
    let tp = mut_ptr_from_addr::<IntrusiveAvlTree<U64>>(addr_of_mut(tree))
    avl_tree_init(tp)
    var nodes: [AvlNode<U64>; 96] = zeroed
    let nb = addr_of_mut(nodes)
    var rng = 0x9E3779B97F4A7C15u64
    i = 0usize
    while i < 96usize {
        rng = rng * 6364136223846793005u64 + 1442695040888963407u64
        let k = ((rng >> 20u64) & 0xFFFFu64) * 128u64 + u64_from_usize(i)
        let np = mut_ptr_from_addr::<AvlNode<U64>>(nb + i * sizeof::<AvlNode<U64>>())
        avl_node_init(np, k)
        if !unsafe { avl_insert(tp, non_null_new_unchecked(np)) } { return 28; }
        if !unsafe { avl_verify_invariants(mut_ptr_as_const(tp)) } { return 29; }
        i = i + 1usize
    }
    i = 0usize
    while i < 96usize {
        let np = mut_ptr_from_addr::<AvlNode<U64>>(nb + i * sizeof::<AvlNode<U64>>())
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

    // 12. Struct-keyed IntrusiveAvlTree<VmaKey> + MutSlice::fill<VmaKey>
    var vma_tree: IntrusiveAvlTree<VmaKey> = zeroed
    let vtp = mut_ptr_from_addr::<IntrusiveAvlTree<VmaKey>>(addr_of_mut(vma_tree))
    avl_tree_init(vtp)
    var vma_nodes: [AvlNode<VmaKey>; 16] = zeroed
    let vnb = addr_of_mut(vma_nodes)
    i = 0usize
    while i < 16usize {
        let vk = VmaKey::{ asid: u32_from_usize(i & 3usize); pad: 0u32; base: u64_from_usize((15usize - i) * 4096usize) }
        let np = mut_ptr_from_addr::<AvlNode<VmaKey>>(vnb + i * sizeof::<AvlNode<VmaKey>>())
        avl_node_init(np, vk)
        if !unsafe { avl_insert(vtp, non_null_new_unchecked(np)) } { return 40; }
        if !unsafe { avl_verify_invariants(mut_ptr_as_const(vtp)) } { return 41; }
        i = i + 1usize
    }
    let needle = VmaKey::{ asid: 1u32; pad: 0u32; base: 14u64 * 4096u64 }
    match unsafe { avl_find(mut_ptr_as_const(vtp), needle) } {
        Option::Some(_) => {}
        Option::None => return 42
    }
    var vma_buf: [VmaKey; 4] = zeroed
    let vms = unsafe { mut_slice_from_raw_parts::<VmaKey>(mut_ptr_from_addr::<VmaKey>(addr_of_mut(vma_buf)), 4usize) }
    MutSlice::fill(vms, needle)
    let vcs = mut_slice_as_const::<VmaKey>(vms)
    let f3 = slice_at::<VmaKey>(vcs, 3usize)
    if f3.asid != 1u32 || f3.base != 14u64 * 4096u64 { return 43; }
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
    build = [str(dew), "build", "--compiler", str(compiler), "--target=x86_64",
             "--os=none", "--profile=kernel", str(ksrc)]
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
    # Link bare-metal ELF via native `dew build --os=none`.
    r2 = run([*build, f"--link-arg=-T{ld}", "-o", str(kelf)], capture_output=True, text=True)
    assert r2.returncode == 0, r2.stderr
    print("PASS: bare-metal --os=none --profile=kernel higher-half ELF (0 dd_*, 0 UND, 0 XMM/YMM)")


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
    r = run([str(compiler), "--target=riscv64", "--os=none", "--profile=kernel", str(ksrc)],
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
            elif len(rest) >= 4 and all(len(b) == 2 for b in rest[:4]):
                try:
                    words.append(int.from_bytes(bytes(int(b, 16) for b in rest[:4]), "little"))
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

    print("PASS: RV64 bare-metal --os=none --profile=kernel S-mode privileged encodings (25 exact word checks, 0 dd_*, 0 UND, 0 FP/SIMD)")


def _lld_gnu_cmd():
    ld_lld = shutil.which("ld.lld")
    if ld_lld:
        return [ld_lld]
    lld = shutil.which("lld")
    if lld:
        return [lld, "-flavor", "gnu"]
    raise RuntimeError("neither ld.lld nor lld found on PATH")


def check_per_hart_freestanding_scratch(compiler, td):
    per_hart_mod = ROOT / "runtime/foundation/per_hart_scratch.dew"
    clang = shutil.which("clang")
    assert clang, "clang is required for per-hart runtime isolation checks"
    lld_cmd = _lld_gnu_cmd()

    # 1. Compilation, symbol-purity, FP/SIMD-freedom, and exact encoding verification
    #    across RV64 (tp, sscratch), x86-64 (gs, fs), AArch64 (tpidr_el0, tpidr_el1), and hook mode.
    def fn_body(dis, name):
        marker = f"<{name}>:"
        idx = dis.find(marker)
        assert idx != -1, f"missing <{name}> in objdump"
        end = dis.find("\n\n", idx)
        return dis[idx:] if end == -1 else dis[idx:end]

    def fn_words32(dis, name):
        body = fn_body(dis, name)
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
            elif len(rest) >= 4 and all(len(b) == 2 for b in rest[:4]):
                try:
                    words.append(int.from_bytes(bytes(int(b, 16) for b in rest[:4]), "little"))
                except ValueError:
                    pass
        return words, body

    for tgt, mode, get_word, set_word in (
        ("riscv64", "tp", 0x00020513, 0x00050213),
        ("riscv64", "sscratch", 0x14002573, 0x14051073),
        ("aarch64", "tpidr_el0", 0xd53bd040, 0xd51bd040),
        ("aarch64", "tpidr_el1", 0xd538d080, 0xd518d080),
    ):
        obj = td / f"per_hart_{tgt}_{mode}.o"
        r = run([str(compiler), f"--target={tgt}", "--os=none", "--profile=kernel",
                 f"--per-hart={mode}", str(per_hart_mod)], capture_output=True)
        assert r.returncode == 0, f"per_hart {tgt}/{mode} failed:\n{r.stderr.decode()}"
        obj.write_bytes(r.stdout)
        syms = run(["readelf", "-Ws", str(obj)], capture_output=True, text=True).stdout
        assert "dd_" not in syms, f"unexpected dd_* symbol in {tgt}/{mode}:\n{syms}"
        for line in syms.splitlines():
            assert not ("GLOBAL" in line and "UND" in line), f"unexpected UND in {tgt}/{mode}: {line}"
        mattr = ["--mattr=+a,+m,+zba,+zbb,+zicsr,+zifencei"] if tgt == "riscv64" else []
        dis = run(["llvm-objdump", "-d", *mattr, str(obj)], capture_output=True, text=True).stdout
        assert "<unknown>" not in dis, f"<unknown> in {tgt}/{mode} disassembly"
        if tgt == "riscv64":
            for fp_tok in ("\tfld\t", "\tfsd\t", "\tfadd.", "\tvset"):
                assert fp_tok not in dis, f"unexpected FP/SIMD `{fp_tok.strip()}` in RV64 per-hart kernel object"
        elif tgt == "aarch64":
            for fp_tok in ("\tfadd\t", "\tfmul\t", "\tldr\td", "\tstr\td", "\tldr\tq", "\tstr\tq"):
                assert fp_tok not in dis, f"unexpected FP/SIMD `{fp_tok.strip()}` in AArch64 per-hart kernel object"
        cur_words, cur_body = fn_words32(dis, "ddf_hart_context_current")
        bind_words, bind_body = fn_words32(dis, "ddf_hart_context_bind")
        assert get_word in cur_words, f"{tgt}/{mode} missing get word 0x{get_word:08x}:\n{cur_body}"
        assert set_word in bind_words, f"{tgt}/{mode} missing set word 0x{set_word:08x}:\n{bind_body}"

    for mode, get_hex, set_hex, seg_tok in (
        ("gs", "65 48 8b 04 25 00 00 00 00", "65 48 89 3c 25 00 00 00 00", "%gs:0x0"),
        ("fs", "64 48 8b 04 25 00 00 00 00", "64 48 89 3c 25 00 00 00 00", "%fs:0x0"),
    ):
        obj = td / f"per_hart_x86_{mode}.o"
        r = run([str(compiler), "--target=x86_64", "--os=none", "--profile=kernel",
                 "--verify-clobber", f"--per-hart={mode}", str(per_hart_mod)], capture_output=True)
        assert r.returncode == 0, f"per_hart x86_64/{mode} failed:\n{r.stderr.decode()}"
        obj.write_bytes(r.stdout)
        syms = run(["readelf", "-Ws", str(obj)], capture_output=True, text=True).stdout
        assert "dd_" not in syms, f"unexpected dd_* symbol in x86_64/{mode}:\n{syms}"
        for line in syms.splitlines():
            assert not ("GLOBAL" in line and "UND" in line), f"unexpected UND in x86_64/{mode}: {line}"
        dis = run(["llvm-objdump", "-d", str(obj)], capture_output=True, text=True).stdout
        assert "xmm" not in dis and "ymm" not in dis, f"unexpected SIMD in x86_64/{mode}"
        cur_body = fn_body(dis, "ddf_hart_context_current")
        bind_body = fn_body(dis, "ddf_hart_context_bind")
        assert get_hex in cur_body and seg_tok in cur_body, f"missing {seg_tok} load in {mode}:\n{cur_body}"
        assert set_hex in bind_body and seg_tok in bind_body, f"missing {seg_tok} store in {mode}:\n{bind_body}"

    # Verify --per-hart=hook leaves ONLY ddf_per_hart_context_{get,set} undefined (0 dd_*, 0 FP/SIMD).
    for tgt in ("riscv64", "x86_64", "aarch64"):
        obj = td / f"per_hart_{tgt}_hook.o"
        r = run([str(compiler), f"--target={tgt}", "--os=none", "--profile=kernel",
                 "--per-hart=hook", str(per_hart_mod)], capture_output=True)
        assert r.returncode == 0, f"per_hart {tgt}/hook failed:\n{r.stderr.decode()}"
        obj.write_bytes(r.stdout)
        syms = run(["readelf", "-Ws", str(obj)], capture_output=True, text=True).stdout
        assert "dd_" not in syms, f"unexpected dd_* symbol in {tgt}/hook:\n{syms}"
        und = set()
        for line in syms.splitlines():
            parts = line.split()
            if len(parts) >= 8 and parts[4] == "GLOBAL" and parts[6] == "UND":
                und.add(parts[7])
        assert und == {"ddf_per_hart_context_get", "ddf_per_hart_context_set"}, f"{tgt}/hook UND mismatch: {und}"

    # 2. Live multi-hart runtime isolation test (freestanding kernel profile, compact + full tiers + nested ISR).
    iso_src = td / "per_hart_iso.dew"
    iso_src.write_text(r'''
#align(64)
static mut HART0_BUF: [U8; 4096] = zeroed

#align(64)
static mut HART1_BUF: [U8; 107008] = zeroed

#align(64)
static mut ISR_BUF: [U8; 4096] = zeroed

export fn run_per_hart_isolation() -> U32 {
    let h0 = u64_from_usize(addr_of_mut(HART0_BUF))
    let h1 = u64_from_usize(addr_of_mut(HART1_BUF))
    let isr = u64_from_usize(addr_of_mut(ISR_BUF))

    // Reject invalid initializations (null, misaligned, undersized, address wraparound).
    if ddf_hart_context_init(0u64, 4096u64, 0u64) { return 1u32; }
    if ddf_hart_context_init(h0 + 8u64, 4096u64, 0u64) { return 2u32; }
    if ddf_hart_context_init(h0, 2048u64, 0u64) { return 3u32; }
    if ddf_hart_context_init(0xFFFF_FFFF_FFFF_F800u64, 4096u64, 0u64) { return 52u32; }

    // Boot hart initializes all 3 per-hart contexts before binding.
    if !ddf_hart_context_init(h0, 4096u64, 10u64) { return 4u32; }
    if !ddf_hart_context_init(h1, 107008u64, 20u64) { return 5u32; }
    if !ddf_hart_context_init(isr, 4096u64, 99u64) { return 6u32; }

    // Bind Hart 0 (compact 4 KiB tier: 36 slots x 16 U32 words / 64B).
    let _ = ddf_hart_context_bind(h0)
    if ddf_hart_context_current() != h0 { return 7u32; }
    if ddf_hart_id() != 10u64 { return 8u32; }
    if ddf_hart_slot_limit() != 36u32 { return 9u32; }
    if !ddf_hart_check_balanced() { return 10u32; }

    if ddf_hart_recur_enter() != 1u32 { return 11u32; }
    if ddf_hart_recur_enter() != 2u32 { return 12u32; }
    if ddf_hart_recur_enter() != 3u32 { return 13u32; }
    if ddf_hart_recur_depth() != 3u32 { return 14u32; }

    let m0 = ddf_hart_mark()
    if m0 != 0u32 { return 15u32; }
    let s0 = ddf_hart_scratch_alloc()
    let s1 = ddf_hart_scratch_alloc()
    let b0 = ddf_hart_scratch_alloc_bytes()
    if s0 != 0u32 || s1 != 1u32 || b0 != 2u32 { return 16u32; }
    if ddf_hart_scratch_cap(s0) != 16u32 || ddf_hart_scratch_cap(b0) != 64u32 { return 17u32; }
    let _ = ddf_hart_scratch_push32(s0, 0x11110001u32)
    let _ = ddf_hart_scratch_push32(s0, 0x11110002u32)
    let _ = ddf_hart_scratch_set32(s0, 1u32, 0x11119999u32)
    let _ = ddf_hart_scratch_push32(s1, 0x11120001u32)
    let _ = ddf_hart_scratch_push8(b0, 0xA1u32)
    let _ = ddf_hart_scratch_push8(b0, 0xA2u32)
    let s0_data = ddf_hart_scratch_data(s0)

    // Switch to Hart 1 (full 107008B checked-layout tier: 256 slots).
    let prev1 = ddf_hart_context_bind(h1)
    if prev1 != h0 { return 18u32; }
    if ddf_hart_context_current() != h1 { return 19u32; }
    if ddf_hart_id() != 20u64 || ddf_hart_slot_limit() != 256u32 { return 20u32; }
    if ddf_hart_recur_depth() != 0u32 || ddf_hart_mark() != 0u32 || !ddf_hart_check_balanced() { return 21u32; }

    var d = 1u32
    while d <= 5u32 {
        if ddf_hart_recur_enter() != d { return 22u32; }
        d = d + 1u32
    }
    let m1 = ddf_hart_mark()
    var hi = 0u32
    while hi < 66u32 {
        let h = ddf_hart_scratch_alloc()
        if h != hi { return 23u32; }
        let _ = ddf_hart_scratch_push32(h, 0x22220000u32 + hi)
        hi = hi + 1u32
    }
    if ddf_hart_scratch_cap(0u32) != 256u32 || ddf_hart_scratch_cap(65u32) != 32u32 { return 24u32; }
    let b1 = ddf_hart_scratch_alloc_bytes()
    if b1 != 66u32 || ddf_hart_scratch_cap(b1) != 64u32 { return 25u32; }
    let _ = ddf_hart_scratch_push8(b1, 0x55u32)
    let _ = ddf_hart_scratch_push8(b1, 0xAAu32)

    // Nested ISR context save & restore while Hart 1 is mid-activation.
    let saved = ddf_hart_context_bind(isr)
    if saved != h1 { return 26u32; }
    if ddf_hart_id() != 99u64 || ddf_hart_recur_depth() != 0u32 || ddf_hart_mark() != 0u32 { return 27u32; }
    if ddf_hart_recur_enter() != 1u32 || ddf_hart_recur_enter() != 2u32 { return 28u32; }
    let isr_slot = ddf_hart_scratch_alloc()
    let _ = ddf_hart_scratch_push32(isr_slot, 0xDEAD0001u32)
    if ddf_hart_scratch_get32(isr_slot, 0u32) != 0xDEAD0001u32 { return 29u32; }
    let _ = ddf_hart_restore(0u32)
    if ddf_hart_recur_leave() != 1u32 || ddf_hart_recur_leave() != 0u32 { return 30u32; }
    if !ddf_hart_check_balanced() { return 31u32; }
    if ddf_hart_context_bind(saved) != isr { return 32u32; }

    // Hart 1 must remain completely untouched after nested ISR.
    if ddf_hart_recur_depth() != 5u32 || ddf_hart_mark() != 67u32 { return 33u32; }
    if ddf_hart_scratch_get32(0u32, 0u32) != 0x22220000u32 || ddf_hart_scratch_get32(65u32, 0u32) != 0x22220041u32 { return 34u32; }
    if ddf_hart_scratch_get8(b1, 0u32) != 0x55u32 || ddf_hart_scratch_get8(b1, 1u32) != 0xAAu32 { return 35u32; }

    // Switch back to Hart 0: verify Hart 1 & ISR did not perturb Hart 0.
    if ddf_hart_context_bind(h0) != h1 { return 36u32; }
    if ddf_hart_id() != 10u64 || ddf_hart_recur_depth() != 3u32 || ddf_hart_mark() != 3u32 { return 37u32; }
    if ddf_hart_scratch_get32(s0, 0u32) != 0x11110001u32 || ddf_hart_scratch_get32(s0, 1u32) != 0x11119999u32 { return 38u32; }
    if ddf_hart_scratch_get32(s1, 0u32) != 0x11120001u32 { return 39u32; }
    if ddf_hart_scratch_get8(b0, 0u32) != 0xA1u32 || ddf_hart_scratch_get8(b0, 1u32) != 0xA2u32 { return 40u32; }

    // Restore Hart 0 scratch & leave recursion; verify restored slot storage is zeroed.
    let _ = ddf_hart_restore(m0)
    if ddf_hart_mark() != 0u32 { return 41u32; }
    if unsafe { raw_read::<U32>(usize_from_u64_trunc(s0_data)) } != 0u32 { return 42u32; }
    if ddf_hart_recur_leave() != 2u32 || ddf_hart_recur_leave() != 1u32 || ddf_hart_recur_leave() != 0u32 { return 43u32; }
    if !ddf_hart_check_balanced() { return 44u32; }

    // Switch back to Hart 1: verify Hart 0 teardown did not perturb Hart 1.
    if ddf_hart_context_bind(h1) != h0 { return 45u32; }
    if ddf_hart_recur_depth() != 5u32 || ddf_hart_mark() != 67u32 { return 46u32; }
    if ddf_hart_scratch_get32(65u32, 0u32) != 0x22220041u32 { return 47u32; }
    let _ = ddf_hart_restore(m1)
    d = 5u32
    while d > 0u32 {
        d = d - 1u32
        if ddf_hart_recur_leave() != d { return 48u32; }
    }
    if !ddf_hart_check_balanced() { return 49u32; }
    if ddf_hart_context_bind(0u64) != h1 { return 50u32; }
    if ddf_hart_context_current() != 0u64 { return 51u32; }
    0u32
}
''')

    def run_isolation_case(tgt, mode, stub_asm, emulator=None):
        obj = td / f"iso_{tgt}_{mode}.o"
        extra = ["--verify-clobber"] if tgt == "x86_64" else []
        r = run([str(compiler), f"--target={tgt}", "--os=none", "--profile=kernel",
                 *extra, f"--per-hart={mode}", str(per_hart_mod), str(iso_src)], capture_output=True)
        assert r.returncode == 0, f"iso {tgt}/{mode} compile failed:\n{r.stderr.decode()}"
        obj.write_bytes(r.stdout)
        stub_s = td / f"stub_{tgt}_{mode}.S"
        stub_s.write_text(stub_asm)
        stub_o = td / f"stub_{tgt}_{mode}.o"
        arch_flags = ("-march=rv64imafd", "-mabi=lp64d") if tgt == "riscv64" else ()
        r_asm = run([clang, f"--target={tgt}-linux-gnu", *arch_flags, "-c", str(stub_s), "-o", str(stub_o)],
                    capture_output=True, text=True)
        assert r_asm.returncode == 0, f"stub asm failed for {tgt}/{mode}:\n{r_asm.stderr}"
        exe = td / f"iso_{tgt}_{mode}"
        r_ld = run([*lld_cmd, "-static", "-o", str(exe), str(stub_o), str(obj)],
                   capture_output=True, text=True)
        assert r_ld.returncode == 0, f"link failed for {tgt}/{mode}:\n{r_ld.stderr}"
        cmd = [emulator, str(exe)] if emulator else [str(exe)]
        ex = run(cmd, capture_output=True, timeout=30)
        assert ex.returncode == 0, f"per-hart isolation failed on {tgt}/{mode}: rc={ex.returncode}"

    # x86-64 native: GS (arch_prctl ARCH_SET_GS=0x1001), FS (ARCH_SET_FS=0x1002), and hook.
    for mode, prctl_code in (("gs", "0x1001"), ("fs", "0x1002")):
        run_isolation_case("x86_64", mode, f'''
.text
.globl _start
_start:
    and $-16, %rsp
    lea .Lseg_slot(%rip), %rsi
    mov ${prctl_code}, %edi
    mov $158, %eax
    syscall
    test %rax, %rax
    jne .Lfail
    call run_per_hart_isolation
    mov %eax, %edi
    mov $231, %eax
    syscall
.Lfail:
    mov $99, %edi
    mov $231, %eax
    syscall
.bss
.balign 64
.Lseg_slot:
    .zero 64
''')
    run_isolation_case("x86_64", "hook", '''
.text
.globl _start, ddf_per_hart_context_get, ddf_per_hart_context_set
_start:
    and $-16, %rsp
    call run_per_hart_isolation
    mov %eax, %edi
    mov $231, %eax
    syscall
ddf_per_hart_context_get:
    mov .Lhook_slot(%rip), %rax
    ret
ddf_per_hart_context_set:
    mov %rdi, .Lhook_slot(%rip)
    ret
.bss
.balign 8
.Lhook_slot:
    .zero 8
''')

    executed_modes = ["x86_64:gs", "x86_64:fs", "x86_64:hook"]
    qemu_rv = shutil.which("qemu-riscv64-static") or shutil.which("qemu-riscv64")
    if qemu_rv:
        run_isolation_case("riscv64", "tp", '''
.text
.globl _start
_start:
    mv tp, zero
    call run_per_hart_isolation
    li a7, 94
    ecall
''', emulator=qemu_rv)
        executed_modes.append("riscv64:tp(QEMU)")

    qemu_arm = shutil.which("qemu-aarch64-static") or shutil.which("qemu-aarch64")
    if qemu_arm:
        run_isolation_case("aarch64", "tpidr_el0", '''
.text
.globl _start
_start:
    msr tpidr_el0, xzr
    bl run_per_hart_isolation
    mov x8, #94
    svc #0
''', emulator=qemu_arm)
        executed_modes.append("aarch64:tpidr_el0(QEMU)")

    # 2b. Runtime trap-path probes on x86-64 (--per-hart=gs): verify every violation deterministically
    #     executes hardware_trap (ud2 -> SIGILL, returncode == -4 / non-zero).
    trap_cases = (
        ("unbound_mark", "let _ = ddf_hart_mark(); 0u32"),
        ("bind_uninit", "let h = u64_from_usize(addr_of_mut(TRAP_BUF)); let _ = ddf_hart_context_bind(h); 0u32"),
        ("bind_near_u64_max", "let _ = ddf_hart_context_bind(0xFFFF_FFFF_FFFF_FFC0u64); 0u32"),
        ("recur_underflow", "let h = u64_from_usize(addr_of_mut(TRAP_BUF)); let _ = ddf_hart_context_init(h, 4096u64, 1u64); let _ = ddf_hart_context_bind(h); let _ = ddf_hart_recur_leave(); 0u32"),
        ("recur_overflow", "let h = u64_from_usize(addr_of_mut(TRAP_BUF)); let _ = ddf_hart_context_init(h, 4096u64, 1u64); let _ = ddf_hart_context_bind(h); var i = 0u32; while i <= 256u32 { let _ = ddf_hart_recur_enter(); i = i + 1u32; }; 0u32"),
        ("restore_bad_mark", "let h = u64_from_usize(addr_of_mut(TRAP_BUF)); let _ = ddf_hart_context_init(h, 4096u64, 1u64); let _ = ddf_hart_context_bind(h); let _ = ddf_hart_restore(1u32); 0u32"),
        ("slot_cap_overflow", "let h = u64_from_usize(addr_of_mut(TRAP_BUF)); let _ = ddf_hart_context_init(h, 4096u64, 1u64); let _ = ddf_hart_context_bind(h); let s = ddf_hart_scratch_alloc(); var i = 0u32; while i <= 16u32 { let _ = ddf_hart_scratch_push32(s, i); i = i + 1u32; }; 0u32"),
        ("type_mismatch", "let h = u64_from_usize(addr_of_mut(TRAP_BUF)); let _ = ddf_hart_context_init(h, 4096u64, 1u64); let _ = ddf_hart_context_bind(h); let b = ddf_hart_scratch_alloc_bytes(); let _ = ddf_hart_scratch_push32(b, 1u32); 0u32"),
        ("oob_get32", "let h = u64_from_usize(addr_of_mut(TRAP_BUF)); let _ = ddf_hart_context_init(h, 4096u64, 1u64); let _ = ddf_hart_context_bind(h); let s = ddf_hart_scratch_alloc(); let _ = ddf_hart_scratch_push32(s, 7u32); let _ = ddf_hart_scratch_get32(s, 1u32); 0u32"),
        ("corrupt_len", "let h = u64_from_usize(addr_of_mut(TRAP_BUF)); let _ = ddf_hart_context_init(h, 4096u64, 1u64); let _ = ddf_hart_context_bind(h); let s = ddf_hart_scratch_alloc(); unsafe { raw_write::<U32>(usize_from_u64_trunc(h + 512u64), 999u32) }; let _ = ddf_hart_scratch_len(s); 0u32"),
    )
    trap_stub_o = td / "stub_x86_64_gs.o"
    for case_name, body in trap_cases:
        tsrc = td / f"trap_{case_name}.dew"
        tsrc.write_text(
            "#align(64)\nstatic mut TRAP_BUF: [U8; 4096] = zeroed\n"
            f"export fn run_per_hart_isolation() -> U32 {{ {body} }}\n"
        )
        tobj = td / f"trap_{case_name}.o"
        r = run([str(compiler), "--target=x86_64", "--os=none", "--profile=kernel",
                 "--per-hart=gs", str(per_hart_mod), str(tsrc)], capture_output=True)
        assert r.returncode == 0, f"trap case {case_name} compile failed:\n{r.stderr.decode()}"
        tobj.write_bytes(r.stdout)
        texe = td / f"trap_{case_name}"
        r_ld = run([*lld_cmd, "-static", "-o", str(texe), str(trap_stub_o), str(tobj)],
                   capture_output=True, text=True)
        assert r_ld.returncode == 0, r_ld.stderr
        ex = run([str(texe)], capture_output=True, timeout=30)
        assert ex.returncode == -4, f"trap case {case_name} expected SIGILL (-4), got {ex.returncode}"

    # 3. Opt-in checked runtime (`runtime/checked/`) with --per-hart=gs (x86-64) & --per-hart=tp (RV64):
    #    Verify dd_recur_enter / dd_mark_impl read the per-hart anchor directly (no dd_checked_state)
    #    and run a live 2-hart isolation probe on x86-64 using real dd_array / dd_push / dd_recur_enter!
    checked_core = [
        ROOT / "runtime/foundation/unit.dew",
        ROOT / "runtime/foundation/native_memory.dew",
        ROOT / "runtime/checked/lifecycle.dew",
        ROOT / "runtime/checked/roots.dew",
        ROOT / "runtime/checked/aggregates.dew",
        ROOT / "runtime/checked/references.dew",
        ROOT / "runtime/checked/native.dew",
        ROOT / "runtime/checked/linux.dew",
    ]
    for tgt, mode, tok in (("riscv64", "tp", ", tp"), ("x86_64", "gs", "%gs:0x0")):
        cobj = td / f"checked_per_hart_{tgt}.o"
        extra = ["--verify-clobber"] if tgt == "x86_64" else []
        r = run([str(compiler), f"--target={tgt}", "--os=linux", *extra, f"--per-hart={mode}",
                 *[str(p) for p in checked_core]], capture_output=True)
        assert r.returncode == 0, f"checked runtime per_hart {tgt}/{mode} failed:\n{r.stderr.decode()}"
        cobj.write_bytes(r.stdout)
        mattr = ["--mattr=+a,+m,+zba,+zbb,+zicsr,+zifencei"] if tgt == "riscv64" else []
        dis = run(["llvm-objdump", "-d", *mattr, str(cobj)], capture_output=True, text=True).stdout
        for fn in ("dd_mark_impl", "dd_recur_enter", "dd_recur_leave"):
            body = fn_body(dis, fn)
            assert tok in body, f"checked {tgt}/{mode} {fn} missing {tok}:\n{body}"
            assert "dd_checked_state" not in body, f"checked {tgt}/{mode} {fn} unexpectedly referenced dd_checked_state:\n{body}"

    # Verify -Ftasks_enabled=on takes precedence over --per-hart=gs (including owner-only dd_callback).
    tasks_checked_core = [
        *checked_core,
        ROOT / "runtime/checked/numeric.dew",
        ROOT / "runtime/checked/tasks.dew",
        ROOT / "runtime/checked/tasks_linux.dew",
    ]
    tobj_tasks = td / "checked_tasks_and_per_hart.o"
    r_tk = run([str(compiler), "--target=x86_64", "--os=linux", "-Ftasks_enabled=on",
                "--per-hart=gs", *[str(p) for p in tasks_checked_core]], capture_output=True)
    assert r_tk.returncode == 0, f"tasks_enabled+per_hart compile failed:\n{r_tk.stderr.decode()}"
    tobj_tasks.write_bytes(r_tk.stdout)
    dis_tk = run(["llvm-objdump", "-d", "-r", str(tobj_tasks)], capture_output=True, text=True).stdout
    cb_body = fn_body(dis_tk, "dd_callback")
    assert "dd_checked_state" in cb_body, f"dd_callback lost owner check under tasks_enabled+per_hart:\n{cb_body}"
    assert "%gs:0x0" not in cb_body, f"dd_callback unexpectedly used %gs:0x0 under tasks_enabled=true:\n{cb_body}"

    # Execute 2-hart checked-runtime isolation on native x86-64 via %gs:0
    chk_probe_s = td / "checked_per_hart_probe.S"
    chk_probe_s.write_text('''
.text
.globl _start
_start:
    and $-16, %rsp
    lea .Lgs_slot(%rip), %rsi
    mov $0x1001, %edi          # ARCH_SET_GS
    mov $158, %eax             # arch_prctl
    syscall
    test %rax, %rax
    jne .Lfail

    // Bind Hart 0 checked context (369152 bytes)
    lea .Lctx0(%rip), %rdi
    call dd_per_hart_bind
    call dd_recur_enter
    cmp $1, %eax
    jne .Lfail
    call dd_recur_enter
    cmp $2, %eax
    jne .Lfail
    call dd_array
    mov %eax, %r12d            # h0 handle
    mov %r12d, %edi
    mov $0x10101010, %esi
    call dd_push

    // Switch to Hart 1 checked context
    lea .Lctx1(%rip), %rdi
    call dd_per_hart_bind
    call dd_mark_impl
    test %eax, %eax
    jne .Lfail
    call dd_recur_enter
    cmp $1, %eax
    jne .Lfail
    call dd_array
    mov %eax, %r13d            # h1 handle (must also start at 0!)
    test %r13d, %r13d
    jne .Lfail
    mov %r13d, %edi
    mov $0x20202020, %esi
    call dd_push

    // Switch back to Hart 0 and verify scratch value & depth are untouched
    lea .Lctx0(%rip), %rdi
    call dd_per_hart_bind
    mov %r12d, %edi
    xor %esi, %esi
    call dd_get
    cmp $0x10101010, %eax
    jne .Lfail
    xor %edi, %edi
    call dd_restore
    call dd_recur_leave
    cmp $1, %eax
    jne .Lfail
    call dd_recur_leave
    test %eax, %eax
    jne .Lfail

    // Switch back to Hart 1 and verify Hart 0 teardown did not disturb Hart 1
    lea .Lctx1(%rip), %rdi
    call dd_per_hart_bind
    mov %r13d, %edi
    xor %esi, %esi
    call dd_get
    cmp $0x20202020, %eax
    jne .Lfail
    xor %edi, %edi
    call dd_restore
    call dd_recur_leave
    test %eax, %eax
    jne .Lfail

    xor %edi, %edi
    mov $231, %eax
    syscall
.Lfail:
    mov $1, %edi
    mov $231, %eax
    syscall

.bss
.balign 64
.Lgs_slot:
    .zero 64
.balign 64
.Lctx0:
    .zero 369152
.balign 64
.Lctx1:
    .zero 369152
.globl dd_checked_state, dd_checked_messages, dd_checked_command_data, dd_checked_stats_buffer
.globl dd_proc_args, dd_run_entry, dd_main_entry, dd_event_entry, dd_before_run
.globl dd_compiler_options, dd_bridge_entry, dd_stub_start, dd_stub_end, dd_stub_target, dd_stub_bias
dd_checked_state: .zero 512
dd_checked_messages: .zero 4096
dd_checked_command_data: .zero 256
dd_checked_stats_buffer: .zero 256
dd_proc_args: .zero 16
dd_run_entry: .zero 8
dd_main_entry: .zero 8
dd_event_entry: .zero 8
dd_before_run: .zero 8
dd_compiler_options: .zero 8
dd_bridge_entry: .zero 8
dd_stub_start: .zero 8
dd_stub_end: .zero 8
dd_stub_target: .zero 8
dd_stub_bias: .zero 8
.text
.globl dd_bridge, dd_call_main, dd_call_before_run
.globl dd_os_reserve, dd_os_commit, dd_os_publish, dd_os_release, dd_os_write, dd_os_exit
.globl ddf_mmap, ddf_mremap, ddf_madvise
dd_bridge:
dd_call_main:
dd_call_before_run:
dd_os_reserve:
dd_os_commit:
dd_os_publish:
dd_os_release:
dd_os_write:
ddf_mmap:
ddf_mremap:
ddf_madvise:
    xor %eax, %eax
    ret
dd_os_exit:
    mov $231, %eax
    syscall
    ud2
''')
    chk_probe_o = td / "checked_per_hart_probe.o"
    r_pa = run([clang, "--target=x86_64-linux-gnu", "-c", str(chk_probe_s), "-o", str(chk_probe_o)],
               capture_output=True, text=True)
    assert r_pa.returncode == 0, r_pa.stderr
    chk_exe = td / "checked_per_hart_probe"
    r_pld = run([*lld_cmd, "-static", "-o", str(chk_exe), str(chk_probe_o), str(td / "checked_per_hart_x86_64.o")],
                capture_output=True, text=True)
    assert r_pld.returncode == 0, r_pld.stderr
    chk_ex = run([str(chk_exe)], capture_output=True, timeout=30)
    assert chk_ex.returncode == 0, f"checked runtime 2-hart isolation failed: rc={chk_ex.returncode}"

    print(f"PASS: per-hart freestanding scratch context (RV64 tp/sscratch, x86-64 gs/fs, AArch64 tpidr_el0/1, hook; {len(trap_cases)} trap probes; live isolation: {', '.join(executed_modes)} + checked runtime %gs:0)")


def check_rv64_opensbi_hello_kernel(compiler, td):
    boot_s = ROOT / "boot/rv64_sbi_entry.S"
    hello_dew = ROOT / "fixtures/kernel/rv64_sbi_hello.dew"
    per_hart_mod = ROOT / "runtime/foundation/per_hart_scratch.dew"
    dewlink = ROOT / "build/dewlink"
    clang = shutil.which("clang")
    objcopy = shutil.which("llvm-objcopy")
    assert boot_s.is_file(), f"missing {boot_s}"
    assert hello_dew.is_file(), f"missing {hello_dew}"
    assert dewlink.is_file(), f"missing {dewlink} (run `just dewlink`)"
    assert clang, "clang is required to assemble boot/rv64_sbi_entry.S"
    assert objcopy, "llvm-objcopy is required to emit flat TFTP .bin"

    # 1. Compile freestanding RV64 S-mode kernel + per-hart scratch context (--per-hart=tp).
    kobj = td / "rv64_sbi_hello.o"
    r_cc = run([
        str(compiler), "--target=riscv64", "--os=none", "--profile=kernel",
        "--per-hart=tp", str(hello_dew), str(per_hart_mod),
    ], capture_output=True)
    assert r_cc.returncode == 0, f"rv64_sbi_hello compile failed:\n{r_cc.stderr.decode()}"
    kobj.write_bytes(r_cc.stdout)

    # 2. Assemble canonical RV64 OpenSBI boot + trap-entry shim.
    bobj = td / "rv64_sbi_entry.o"
    r_as = run([
        clang, "--target=riscv64-linux-gnu", "-march=rv64imafd_zicsr_zifencei",
        "-mabi=lp64d", "-c", str(boot_s), "-o", str(bobj),
    ], capture_output=True, text=True)
    assert r_as.returncode == 0, f"boot/rv64_sbi_entry.S assemble failed:\n{r_as.stderr}"

    # 3. Link bare-metal ELF64 at OpenSBI payload address 0x80200000 with dewlink
    #    (test both object orders to prove .text.boot is strictly first at 0x80200000).
    kelf = td / "rv64_sbi_hello.elf"
    kelf_rev = td / "rv64_sbi_hello_rev.elf"
    for objs, out_elf in (([bobj, kobj], kelf), ([kobj, bobj], kelf_rev)):
        r_ld = run([
            str(dewlink), *[str(o) for o in objs], "-o", str(out_elf),
            "--target", "riscv64", "--os", "none", "--text-base", "0x80200000",
        ], capture_output=True, text=True)
        assert r_ld.returncode == 0, f"dewlink bare-metal RV64 failed:\n{r_ld.stderr}"

    # 4. Audit ELF64 header, 4 KiB PT_LOAD segments, symbols, and disassembly.
    for elf_path in (kelf, kelf_rev):
        raw = elf_path.read_bytes()
        assert raw[:4] == b"\x7fELF" and raw[4] == 2 and raw[5] == 1, "not ELF64-LE"
        e_type, e_machine = struct.unpack_from("<HH", raw, 16)
        e_entry, e_phoff = struct.unpack_from("<QQ", raw, 24)
        e_phentsize, e_phnum = struct.unpack_from("<HH", raw, 54)
        assert e_type == 2, f"expected ET_EXEC (2), got {e_type}"
        assert e_machine == 243, f"expected EM_RISCV (243), got {e_machine}"
        assert e_entry == 0x80200000, f"expected e_entry == 0x80200000, got 0x{e_entry:x}"
        load_segs = []
        for i in range(e_phnum):
            p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = struct.unpack_from(
                "<IIQQQQQQ", raw, e_phoff + i * e_phentsize
            )
            if p_type == 1:  # PT_LOAD
                assert p_align == 0x1000, f"PT_LOAD {i} align 0x{p_align:x} != 4 KiB"
                load_segs.append((p_flags, p_offset, p_vaddr, p_filesz, p_memsz))
        assert len(load_segs) >= 2, f"expected >=2 PT_LOAD segments, got {len(load_segs)}"
        rx_flags, rx_off, rx_vaddr, rx_filesz, _ = load_segs[0]
        assert rx_vaddr == 0x80200000 and rx_flags == 5, (
            f"first PT_LOAD must be RX at 0x80200000, got vaddr=0x{rx_vaddr:x} flags={rx_flags}"
        )
        assert rx_filesz >= 16

    def read_syms(elf_path):
        r_sym = run(["readelf", "-Ws", str(elf_path)], capture_output=True, text=True)
        assert r_sym.returncode == 0, f"readelf -Ws failed on {elf_path}:\n{r_sym.stderr}"
        assert "dd_" not in r_sym.stdout, f"unexpected dd_* symbol in RV64 OpenSBI kernel:\n{r_sym.stdout}"
        s_map = {}
        s_bind = {}
        for line in r_sym.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 8 and parts[0].endswith(":") and parts[0][:-1].isdigit():
                val = int(parts[1], 16)
                bind, ndx, name = parts[4], parts[6], parts[7]
                assert not (bind == "GLOBAL" and ndx == "UND"), f"unexpected UND symbol: {line}"
                s_map[name] = val
                s_bind[name] = bind
        return s_map, s_bind

    sym_map, sym_bind = read_syms(kelf)
    sym_map_rev, sym_bind_rev = read_syms(kelf_rev)
    for sm, sb, label in ((sym_map, sym_bind, "boot-first"), (sym_map_rev, sym_bind_rev, "kernel-first")):
        assert sm.get("_start") == 0x80200000, f"{label}: _start != 0x80200000: {sm.get('_start')}"
        assert sb.get("k_trap_handler") == "GLOBAL", (
            f"{label}: strong Dew k_trap_handler did not override weak default (bind={sb.get('k_trap_handler')})"
        )
    assert sym_map.get("_rv64_trap_entry", 1) % 4 == 0, "stvec trap vector must be 4-byte aligned"
    assert sym_map.get("SV39_ROOT_PT", 1) % 4096 == 0, "SV39_ROOT_PT must be 4 KiB aligned"
    assert sym_map.get("__bss_start", 1) % 8 == 0 and sym_map.get("__bss_end", 1) % 8 == 0
    assert sym_map.get("__bss_end", 0) > sym_map.get("__bss_start", 0)
    assert sym_map["__bss_start"] <= sym_map["SV39_ROOT_PT"] < sym_map["__bss_end"], (
        "SV39_ROOT_PT must lie within zeroed [__bss_start, __bss_end)"
    )
    assert sym_map.get("__stack_top", 1) % 16 == 0 and sym_map["__stack_top"] > sym_map["__bss_end"]
    assert sym_map.get("kmain", 0) > 0x80200000

    r_dis = run([
        "llvm-objdump", "-d", "--mattr=+a,+m,+f,+d,+zba,+zbb,+zicsr,+zifencei", str(kelf),
    ], capture_output=True, text=True)
    assert r_dis.returncode == 0, f"llvm-objdump failed:\n{r_dis.stderr}"
    dis = r_dis.stdout
    assert "<unknown>" not in dis, "RV64 OpenSBI kernel disassembly contained <unknown>"
    r_kobj_dis = run([
        "llvm-objdump", "-d", "--mattr=+a,+m,+f,+d,+zba,+zbb,+zicsr,+zifencei", str(kobj),
    ], capture_output=True, text=True)
    assert r_kobj_dis.returncode == 0, f"llvm-objdump on kobj failed:\n{r_kobj_dis.stderr}"
    kobj_dis = r_kobj_dis.stdout
    assert "<unknown>" not in kobj_dis, "RV64 OpenSBI Dew kernel object contained <unknown>"
    for fp_tok in ("\tfld\t", "\tfsd\t", "\tfadd.", "\tvset"):
        assert fp_tok not in kobj_dis, f"unexpected FP/SIMD `{fp_tok.strip()}` in RV64 OpenSBI Dew kernel object"
    for ins in (
        "csrci\tsstatus, 0x2", "csrw\tsie, zero", "csrw\tstvec, t0",
        "csrr\ta0, sstatus", "csrr\ta0, satp", "csrw\tsatp, a0",
        "sfence.vma", "fence.i", "sret", "ecall", "ebreak", "wfi",
        "mv\ta0, tp", "mv\ttp, a0",
    ):
        assert ins in dis, f"missing expected RV64 S-mode instruction `{ins}` in kernel ELF"

    # 5. Emit flat TFTP-bootable .bin and verify first word matches _start at 0x80200000
    #    and .rodata.boot RV64_KERNEL_MAGIC sits at its exact linked LMA offset.
    kbin = td / "rv64_sbi_hello.bin"
    r_oc = run([objcopy, "-O", "binary", str(kelf), str(kbin)], capture_output=True, text=True)
    assert r_oc.returncode == 0, f"llvm-objcopy -O binary failed:\n{r_oc.stderr}"
    bin_bytes = kbin.read_bytes()
    elf_bytes = kelf.read_bytes()
    first_word = struct.unpack_from("<I", bin_bytes, 0)[0]
    assert first_word == 0x10017073, f"flat .bin first word 0x{first_word:08x} != 0x10017073 (csrci sstatus, 2)"
    assert bin_bytes[:64] == elf_bytes[0x1000:0x1040], "flat .bin prefix mismatch with ELF .text.boot at 0x80200000"
    magic_off = sym_map["RV64_KERNEL_MAGIC"] - 0x80200000
    magic_word = struct.unpack_from("<I", bin_bytes, magic_off)[0]
    assert magic_word == 0x4445574B, f"flat .bin RV64_KERNEL_MAGIC at +0x{magic_off:x} = 0x{magic_word:08x} != 0x4445574B"

    notes = ["ELF64+flat .bin verified"]

    # 6. Execute non-privileged kernel helpers (banner, DBCN->legacy fallback, per-hart tp,
    #    Sv39 PTE/SATP computation, and k_trap_handler ISR context switch) under qemu-riscv64-static.
    qemu_user = shutil.which("qemu-riscv64-static") or shutil.which("qemu-riscv64")
    if qemu_user:
        lld_cmd = _lld_gnu_cmd()
        harness_s = td / "rv64_hello_user_harness.S"
        harness_s.write_text(r'''
.option norelax
.text
.globl _start, sbi_ecall
_start:
    mv      tp, zero
    call    k_print_banner

    li      a0, 7
    call    k_verify_per_hart
    beqz    a0, .Lfail

    /* Verify Sv39 1 GiB gigapage PTEs: MMIO (0xC7) and kernel RAM at 0x80204000 (0x200000CF). */
    li      a0, 0
    li      a1, 0xC7
    call    k_sv39_gigapage_pte
    li      t0, 0xC7
    bne     a0, t0, .Lfail

    li      a0, 0x80204000
    li      a1, 0xCF
    call    k_sv39_gigapage_pte
    li      t0, 0x200000CF
    bne     a0, t0, .Lfail

    /* Verify satp value: MODE=8 (bits 63:60) | PPN=(0x80204000 >> 12). */
    li      a0, 0x80204000
    call    k_sv39_satp_value
    li      t0, 8
    slli    t0, t0, 60
    li      t1, 0x80204
    or      t0, t0, t1
    bne     a0, t0, .Lfail

    /* Verify Dew k_trap_handler handles scause=3 (ebreak), switches ISR context, and returns sepc+4. */
    li      a0, 3
    li      a1, 0x80201000
    li      a2, 0
    call    k_trap_handler
    li      t0, 0x80201004
    bne     a0, t0, .Lfail

    li      a0, 0
    li      a7, 94
    ecall
.Lfail:
    li      a0, 1
    li      a7, 94
    ecall

/* Mock sbi_ecall(arg0, arg1, arg2, fid, eid): reject DBCN with -2 on first call to exercise
 * legacy putchar fallback, and write legacy EID=1 bytes to Linux stdout (fd=1). */
sbi_ecall:
    li      t0, 1
    beq     a4, t0, .Lwrite_byte
    li      a0, -2
    ret
.Lwrite_byte:
    addi    sp, sp, -16
    sb      a0, 0(sp)
    li      a0, 1
    mv      a1, sp
    li      a2, 1
    li      a7, 64
    ecall
    addi    sp, sp, 16
    li      a0, 0
    ret
''')
        harness_o = td / "rv64_hello_user_harness.o"
        r_ha = run([
            clang, "--target=riscv64-linux-gnu", "-march=rv64imafd_zicsr_zifencei",
            "-mabi=lp64d", "-c", str(harness_s), "-o", str(harness_o),
        ], capture_output=True, text=True)
        assert r_ha.returncode == 0, f"user harness asm failed:\n{r_ha.stderr}"
        harness_exe = td / "rv64_hello_user_harness"
        r_hld = run([*lld_cmd, "-static", "-o", str(harness_exe), str(harness_o), str(kobj)],
                    capture_output=True, text=True)
        assert r_hld.returncode == 0, f"user harness link failed:\n{r_hld.stderr}"
        r_hq = run([qemu_user, str(harness_exe)], capture_output=True, text=True, timeout=20)
        assert r_hq.returncode == 0, f"RV64 kernel helper probe failed (rc={r_hq.returncode}): {r_hq.stderr}"
        assert r_hq.stdout == "Hello from Dewdrop RV64 S-mode kernel\n", (
            f"unexpected banner stdout: {r_hq.stdout!r}"
        )
        notes.append("qemu-riscv64 helpers+banner+Sv39+ISR verified")

    # 7. If qemu-system-riscv64 is installed, boot the full kernel live under OpenSBI + Sv39.
    qemu_sys = shutil.which("qemu-system-riscv64")
    if qemu_sys:
        r_sys = run([
            qemu_sys, "-machine", "virt", "-nographic", "-bios", "default",
            "-kernel", str(kelf),
        ], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
        assert r_sys.returncode == 0, (
            f"qemu-system-riscv64 exited {r_sys.returncode}\nstdout:\n{r_sys.stdout}\nstderr:\n{r_sys.stderr}"
        )
        for token in (
            "Hello from Dewdrop RV64 S-mode kernel",
            "per_hart=ok",
            "sv39=ok",
            "pte=0x00000000200000cf",
            "trap=ok cnt=1",
            "srst=ok",
        ):
            assert token in r_sys.stdout, (
                f"missing `{token}` in QEMU OpenSBI serial output:\n{r_sys.stdout}"
            )
        notes.append("qemu-system-riscv64 OpenSBI+Sv39+SRST live boot verified")
    else:
        notes.append("qemu-system-riscv64 not installed (live OpenSBI boot skipped)")

    print(f"PASS: RV64 OpenSBI/Sv39 Hello Kernel at 0x80200000 ({'; '.join(notes)})")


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
    x64_linux = ("--target=x86_64", "--os=linux")
    x64_kernel = ("--target=x86_64", "--os=none", "--profile=kernel")
    rv64_linux = ("--target=riscv64", "--os=linux")
    rv64_kernel = ("--target=riscv64", "--os=none", "--profile=kernel")
    cases = [
        ("construct_ptr", "pub fn f() -> Ptr<U64> { Ptr::<U64>::Ptr(0usize) }\n", True, x64_linux, "`opaque` type is private"),
        ("extract_ptr", "pub fn f(p: Ptr<U64>) -> USize { match p { Ptr(a) => a } }\n", True, x64_linux, "unsupported or invalid source"),
        ("construct_phys", "pub fn f() -> PhysAddr { PhysAddr::PhysAddr(0u64) }\n", True, x64_linux, "`opaque` type is private"),
        ("extract_phys", "pub fn f(p: PhysAddr) -> U64 { match p { PhysAddr(v) => v } }\n", True, x64_linux, "unsupported or invalid source"),
        ("mix_phys_virt", "pub fn f(p: PhysAddr) -> VirtAddr { p }\n", True, x64_linux, "return type mismatch"),
        ("mix_user_ptr", "pub fn f(u: UserPtr<U8>) -> Ptr<U8> { u }\n", True, x64_linux, "return type mismatch"),
        ("raw_read_no_unsafe", "pub fn f(p: USize) -> U64 { raw_read::<U64>(p) }\n", False, x64_linux, "requires an `unsafe` block"),
        ("unsafe_fn_no_unsafe", "unsafe fn u() -> U32 { 1 }\npub fn f() -> U32 { u() }\n", False, x64_linux, "requires an `unsafe` block"),
        ("unsafe_no_leak_to_callee", "unsafe fn dangerous() -> U32 { 42u32 }\npub fn main() -> U32 { unsafe { safe_helper() } }\nfn safe_helper() -> U32 { dangerous() }\n", False, x64_linux, "requires an `unsafe` block"),
        ("unsafe_fn_ptr_no_unsafe", "unsafe fn u() -> U32 { 1 }\npub fn f() -> U32 { let p: unsafe fn() -> U32 = fn_ptr(u); p() }\n", False, x64_linux, "requires an `unsafe` block"),
        ("unsafe_fn_ptr_as_safe", "unsafe fn u() -> U32 { 1 }\npub fn f() -> U32 { unsafe { let p: fn() -> U32 = fn_ptr(u); p() } }\n", False, x64_linux, "type mismatch in binding"),
        ("safe_fn_ptr_as_unsafe", "fn u() -> U32 { 1 }\npub fn f() -> U32 { unsafe { let p: unsafe fn() -> U32 = fn_ptr(u); p() } }\n", False, x64_linux, "type mismatch in binding"),
        ("addr_of_mut_on_let", "pub fn f() -> USize { let x: U64 = 1; addr_of_mut(x) }\n", False, x64_linux, "cannot take mutable address of immutable"),
        ("zeroed_on_non_zero", "#non_zero\npub opaque enum NZ { NZ(USize) }\npub fn f() -> USize { var x: NZ = zeroed; addr_of(x) }\n", False, x64_linux, "`uninit`/`zeroed` needs explicit layout type"),
        ("non_zero_literal_zero", "#non_zero\npub opaque enum NZ { NZ(USize) }\npub fn f() -> NZ { unsafe { NZ::NZ(0usize) } }\n", False, x64_linux, "invalid `#non_zero` type/value"),
        ("read_uninit_direct", "pub fn f() -> U64 { var x: U64 = uninit; x }\n", False, x64_linux, "unsupported or invalid source"),
        ("direct_inline_cycle", "#repr(C)\nstruct Bad { next: Bad }\npub fn f() -> USize { sizeof::<Bad>() }\n", False, x64_linux, "recursive value type"),
        ("packed_and_align", "#repr(packed)\n#align(8)\nstruct Bad { a: U8 }\npub fn f() -> USize { sizeof::<Bad>() }\n", False, x64_linux, "invalid declaration modifier"),
        ("fn_ptr_from_addr_no_unsafe", "pub fn f(a: USize) -> fn(U32) -> U32 { fn_ptr_from_addr::<fn(U32) -> U32>(a) }\n", False, x64_linux, "requires an `unsafe` block"),
        ("unsafe_fn_ptr_from_addr_no_unsafe", "pub fn f(a: USize) -> unsafe fn(U32) -> U32 { fn_ptr_from_addr::<unsafe fn(U32) -> U32>(a) }\n", False, x64_linux, "requires an `unsafe` block"),
        ("atomic_load_release", "pub fn f(p: USize) -> U32 { unsafe { atomic_load::<U32>(p, 2u32) } }\n", False, x64_linux, "invalid atomic type or ordering"),
        ("atomic_store_acquire", "pub fn f(p: USize) -> Unit { unsafe { atomic_store::<U32>(p, 1u32, 1u32) } }\n", False, x64_linux, "invalid atomic type or ordering"),
        ("atomic_cas_fail_release", "pub fn f(p: USize) -> U32 { unsafe { atomic_cas::<U32>(p, 0u32, 1u32, 4u32, 2u32) } }\n", False, x64_linux, "invalid atomic type or ordering"),
        ("memory_fence_relaxed", "pub fn f() -> Unit { unsafe { memory_fence(0u32) } }\n", False, x64_linux, "invalid atomic type or ordering"),
        ("static_mut_read_no_unsafe", "static mut X: U32 = 1u32\npub fn f() -> U32 { X }\n", False, x64_linux, "requires an `unsafe` block"),
        ("static_addr_mut_const", "static X: U32 = 1u32\npub fn f() -> USize { addr_of_mut(X) }\n", False, x64_linux, "cannot take mutable address of immutable"),
        ("priv_no_unsafe", "freestanding;\npub fn f() -> Unit { irq_disable() }\n", False, x64_kernel, "requires an `unsafe` block"),
        ("priv_host_profile", "pub fn f() -> Unit { unsafe { irq_disable() } }\n", False, x64_linux, "requires freestanding compilation"),
        ("rv_sret_no_unsafe", "freestanding;\npub fn f() -> Unit { sret() }\n", False, rv64_kernel, "requires an `unsafe` block"),
        ("rv_sret_host_profile", "pub fn f() -> Unit { unsafe { sret() } }\n", False, rv64_linux, "requires freestanding compilation"),
        ("rv_csr_oob", "freestanding;\npub fn f(v: U64) -> U64 { unsafe { csrrw(0x1000u32, v) } }\n", False, rv64_kernel, "invalid `const` value or type"),
        ("rv_csr_non_const", "freestanding;\npub fn f(c: U32, v: U64) -> U64 { unsafe { csrrw(c, v) } }\n", False, rv64_kernel, "invalid `const` value or type"),
        ("rv_uimm_oob", "freestanding;\npub fn f() -> U64 { unsafe { csrrwi(0x100u32, 32u32) } }\n", False, rv64_kernel, "invalid `const` value or type"),
        ("rv_uimm_non_const", "freestanding;\npub fn f(u: U32) -> U64 { unsafe { csrrwi(0x100u32, u) } }\n", False, rv64_kernel, "invalid `const` value or type"),
        ("rv_csr_neg_i8", "freestanding;\npub fn f(v: U64) -> U64 { unsafe { csrrw(-1i8, v) } }\n", False, rv64_kernel, "invalid `const` value or type"),
        ("rv_csr_neg_i32", "freestanding;\npub fn f(v: U64) -> U64 { unsafe { csrrw(-1i32, v) } }\n", False, rv64_kernel, "invalid `const` value or type"),
        ("rv_uimm_neg_i32", "freestanding;\npub fn f() -> U64 { unsafe { csrrwi(0x100u32, -1i32) } }\n", False, rv64_kernel, "invalid `const` value or type"),
        ("rv_csrrw_bad_val_ty", "freestanding;\npub fn f(v: U32) -> U64 { unsafe { csrrw(0x100u32, v) } }\n", False, rv64_kernel, "argument type mismatch"),
        ("rv_sfence_bad_arg_ty", "freestanding;\npub fn f() -> Unit { unsafe { sfence_vma(0u32, 0usize) } }\n", False, rv64_kernel, "argument type mismatch"),
    ]
    for name, src, with_stdlib, extra_flags, expected_diag in cases:
        p = td / f"neg_{name}.dew"
        p.write_text(src)
        cmd = [str(compiler), *extra_flags]
        if with_stdlib:
            cmd.extend(["--module", "ptr", str(ROOT / "stdlib/ptr.dew"),
                        "--module", "addr", str(ROOT / "stdlib/addr.dew"),
                        "--module", "consumer", str(p)])
        else:
            cmd.append(str(p))
        r = run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        stderr_text = r.stderr.decode("utf-8", "replace")
        assert r.returncode != 0, f"NEGATIVE TEST UNEXPECTEDLY ACCEPTED: {name}"
        assert not (r.returncode < 0 or r.returncode == 70 or r.returncode >= 128), (
            f"NEGATIVE TEST CRASHED/TRAPPED ({name}, rc={r.returncode}):\n{stderr_text}"
        )
        assert expected_diag and expected_diag in stderr_text, (
            f"NEGATIVE TEST DIAGNOSTIC MISMATCH ({name}, rc={r.returncode}): "
            f"expected {expected_diag!r} in:\n{stderr_text}"
        )
    print(f"PASS: all {len(cases)} negative safety/opacity/ordering/layout tests rejected")


def check_dewos_wishlist_features(dew: Path, compiler: Path, td: Path) -> None:
    import json
    import re

    dewlink = ROOT / "build" / "dewlink"
    ptr_dew = str(ROOT / "stdlib/ptr.dew")
    slice_dew = str(ROOT / "stdlib/slice.dew")

    # ------------------------------------------------------------------
    # Item 1: Freestanding native aggregates (#repr(C), #repr(packed),
    #         Slice<T>, Option<T>, Result<T, E>), raw_read/raw_write,
    #         ptr_field/mut_ptr_field/raw_read_field/raw_write_field,
    #         and freestanding static .rodata b"..." -> Slice<U8>.
    # ------------------------------------------------------------------
    item1_src = td / "wishlist1_fs_agg.dew"
    item1_src.write_text(
        """
freestanding;

#repr(C)
pub struct Pkt {
    magic: U32
    flags: U16
    val: U64
}

#repr(packed)
pub struct PackedHdr {
    tag: U8
    seq: U64
}

#repr(C)
pub struct MutBox {
    mut x: U64
    mut magic: [U8; 4]
}

#repr(C)
pub struct InnerImm {
    v: U64
}

#repr(C)
pub struct OuterMut {
    mut inner: InnerImm
}

pub enum ByteMsg {
    Bytes([U8; 4])
    Empty
}

pub fn make_pkt(m: U32, f: U16, v: U64) -> Pkt {
    Pkt::{ magic: m; flags: f; val: v }
}

pub fn pkt_sum(p: Pkt) -> U64 {
    u64_from_u32(p.magic) + u64_from_u32(u32_from_u16(p.flags)) + p.val
}

pub fn clobber_by_val(b: MutBox) -> U64 {
    b.x = 999u64;
    b.magic = b"NOPE";
    b.x
}

pub fn guarded_by_val(b: MutBox, ok: Bool) -> U64 {
    guard !ok return 0u64
    b.x = 777u64;
    b.x
}

pub fn match_packed_seq(pk: PackedHdr) -> U64 {
    match pk {
        PackedHdr { tag; seq } => u64_from_u32(u32_from_u8(tag)) + seq
    }
}

pub fn match_byte_msg(m: ByteMsg) -> U64 {
    match m {
        ByteMsg::Bytes(arr) => u64_from_u32(u32_from_u8(arr[0u32])) + u64_from_u32(u32_from_u8(arr[3u32]))
        ByteMsg::Empty => 0u64
    }
}

pub fn opt_inc(x: Option<U64>) -> Option<U64> {
    match x {
        Option::Some(v) => Option::Some(v + 1u64)
        Option::None => Option::None
    }
}

pub fn res_check(ok: Bool, v: U64) -> Result<U64, U32> {
    if ok { Result::Ok(v) } else { Result::Err(7u32) }
}

pub fn slice_byte_sum(s: Slice<U8>) -> U64 {
    var i = 0usize;
    var acc = 0u64;
    while i < s.len {
        let b = unsafe { raw_read::<U8>(ptr_addr(s.ptr) + i) };
        acc = acc + u64_from_u32(u32_from_u8(b));
        i = i + 1usize;
    }
    acc
}

export fn test_item1_e2e() -> U64 {
    var slot: Pkt = zeroed;
    let mp = mut_ptr_from_addr::<Pkt>(addr_of_mut(slot));
    let p_val = mut_ptr_field::<Pkt>(mp, "val");
    unsafe {
        raw_write::<Pkt>(mut_ptr_addr(mp), make_pkt(10u32, 5u16, 100u64));
        mut_ptr_write(p_val, 200u64);
    }
    let cp = ptr_from_addr::<Pkt>(mut_ptr_addr(mp));
    let f_magic = ptr_field::<Pkt>(cp, "magic");
    let got_m = unsafe { ptr_read(f_magic) };
    let got_pkt = unsafe { raw_read::<Pkt>(mut_ptr_addr(mp)) };
    let s1 = pkt_sum(got_pkt); // 10 + 5 + 200 = 215

    var pk: PackedHdr = zeroed;
    let pka = addr_of_mut(pk);
    unsafe {
        raw_write_field::<PackedHdr>(pka, "tag", 3u8);
        raw_write_field::<PackedHdr>(pka, "seq", 1000u64);
    }
    let pk_tag = unsafe { raw_read_field::<PackedHdr>(pka, "tag") };
    let pk_seq = unsafe { raw_read_field::<PackedHdr>(pka, "seq") };

    let o = opt_inc(Option::Some(41u64));
    let ov = match o {
        Option::Some(v) => v
        Option::None => 0u64
    };
    let r = res_check(true, 9u64);
    let rv = match r {
        Result::Ok(v) => v
        Result::Err(e) => u64_from_u32(e)
    };
    let r2 = res_check(false, 9u64);
    let rv2 = match r2 {
        Result::Ok(v) => v
        Result::Err(e) => u64_from_u32(e)
    };

    let msg: Slice<U8> = b"AB";
    let bsum = slice_byte_sum(msg) + slice_byte_sum(b"C"); // 65 + 66 + 67 = 198
    let raw_p = bytes_ptr(b"Z");
    let zb = unsafe { raw_read::<U8>(raw_p) }; // 90

    // Audit Round 1 regressions:
    // - P0-1: inline [U8; 4] struct field indexing, Slice<U8> coercion, bytes_ptr, PHI normalization (no +4 OOB!)
    // - P0-3: writing inline [U8; 4] field + matching enum ByteMsg::Bytes([U8; 4])
    // - P0-4 & P1-8: freestanding by-value aggregate copy semantics on params, guarded calls, and `let` aliases
    // - P1-5: matching #repr(packed) struct emits unaligned loads
    let mb = MutBox::{ x: 42u64; magic: b"DEW0" };
    let mb_alias = mb;
    mb_alias.x = 55u64;
    mb_alias.magic = b"XYZW";
    let c1 = clobber_by_val(mb);
    let c2 = guarded_by_val(mb, true);
    let hdr_slice: Slice<U8> = mb.magic;
    let hdr_sum = slice_byte_sum(hdr_slice); // 'D'(68)+'E'(69)+'W'(87)+'0'(48) = 272
    let hdr_b0 = mb.magic[0u32]; // 'D'(68)
    let hdr_p0 = unsafe { raw_read::<U8>(bytes_ptr(mb.magic)) }; // 'D'(68)
    let phi_b = if mb.x == 42u64 { mb.magic } else { b"ZZZZ" };
    let phi_b0 = phi_b[0u32]; // 'D'(68)
    let alias_b0 = mb_alias.magic[0u32]; // 'X'(88)
    let em_sum = match_byte_msg(ByteMsg::Bytes(mb.magic)); // 'D'(68)+'0'(48) = 116
    let got_pk = unsafe { raw_read::<PackedHdr>(pka) };
    let pk_match = match_packed_seq(got_pk); // 3 + 1000 = 1003

    // Audit Round 2 regressions:
    // - P1-1: parse_assignment normalizes OP_BYTES_LITERAL in var [U8; 4] across if/PHI
    var dyn_b: [U8; 4] = b"abcd";
    if got_m == 10u32 { dyn_b = b"efgh"; }
    let dyn_b0 = dyn_b[0u32]; // 'e'(101), not length header 4
    // - P1-3: immutable field inside mutable parent & whole-subject mutable match copy isolation
    let om = OuterMut::{ inner: InnerImm::{ v: 10u64 } };
    let snap_in = om.inner;
    om.inner = InnerImm::{ v: 99u64 };
    let om_match_in = match om {
        OuterMut { inner } => {
            om.inner = InnerImm::{ v: 123u64 };
            inner.v
        }
    };
    let mb_whole = match mb {
        copy => {
            mb.x = 888u64;
            copy.x
        }
    };

    if got_m == 10u32 && s1 == 215u64 && pk_tag == 3u8 && pk_seq == 1000u64 &&
        ov == 42u64 && rv == 9u64 && rv2 == 7u64 && bsum == 198u64 && zb == 90u8 &&
        mb.x == 888u64 && mb_whole == 42u64 && mb_alias.x == 55u64 && c1 == 999u64 && c2 == 777u64 &&
        hdr_sum == 272u64 && hdr_b0 == 68u8 && hdr_p0 == 68u8 && phi_b0 == 68u8 &&
        alias_b0 == 88u8 && em_sum == 116u64 && pk_match == 1003u64 &&
        dyn_b0 == 101u8 && snap_in.v == 10u64 && om_match_in == 99u64 {
        1u64
    } else {
        0u64
    }
}
"""
    )
    for arch in ("x86_64", "aarch64", "riscv64"):
        obj = td / f"wishlist1_{arch}.o"
        r = run(
            [str(compiler), f"--target={arch}", "--os=none", "--profile=kernel", "--verify-ir",
             "--module", "ptr", ptr_dew, "--module", "slice", slice_dew, str(item1_src)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        assert r.returncode == 0, f"Item 1 compile failed on {arch}:\n{r.stderr.decode('utf-8', 'replace')}"
        obj.write_bytes(r.stdout)
        r_sym = run(["readelf", "-Ws", str(obj)], capture_output=True, text=True)
        assert r_sym.returncode == 0
        assert "dd_" not in r_sym.stdout, f"unexpected dd_* in Item 1 {arch} object:\n{r_sym.stdout}"
        for line in r_sym.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 8 and parts[0].endswith(":") and parts[0][:-1].isdigit():
                assert parts[6] != "UND", f"unexpected UND symbol in Item 1 {arch}: {line}"

    # Execute Item 1 x86_64 freestanding object via a tiny C caller harness (zero Dew runtime)!
    caller_c = td / "wishlist1_caller.c"
    caller_c.write_text(
        """
#include <stdint.h>
extern uint64_t test_item1_e2e(void);
int main(void) { return test_item1_e2e() == 1ULL ? 0 : 1; }
"""
    )
    item1_exe = td / "wishlist1_exe"
    r_l = run(
        ["cc", str(caller_c), str(td / "wishlist1_x86_64.o"), "-o", str(item1_exe)],
        capture_output=True, text=True,
    )
    assert r_l.returncode == 0, f"Item 1 C harness link failed:\n{r_l.stderr}"
    r_run = run([str(item1_exe)], capture_output=True, text=True)
    assert r_run.returncode == 0, f"Item 1 live execution failed (rc={r_run.returncode}):\n{r_run.stderr}"

    # Audit Round 2 P1-2: non-freestanding 64-bit bytes_ptr on non-literal [U8; 4] param/PHI returns byte 0 (not header)
    nonfs_bp = td / "wishlist1_nonfs_bytes_ptr.dew"
    nonfs_bp.write_text(
        """
fn read_first(b: [U8; 4]) -> U8 {
    unsafe { raw_read::<U8>(bytes_ptr(b)) }
}
export fn main() -> U32 {
    let b = if 1u32 == 1u32 { b"WXYZ" } else { b"1234" };
    let a = read_first(b);
    let c = unsafe { raw_read::<U8>(bytes_ptr(b)) };
    if a == 87u8 && c == 87u8 { 0u32 } else { 1u32 }
}
"""
    )
    nonfs_exe = td / "wishlist1_nonfs_bp_exe"
    r_nbp = run([str(dew), "build", "-o", str(nonfs_exe), str(nonfs_bp)], capture_output=True, text=True)
    assert r_nbp.returncode == 0, f"non-freestanding bytes_ptr build failed:\n{r_nbp.stderr}"
    assert run([str(nonfs_exe)], capture_output=True).returncode == 0, "non-freestanding bytes_ptr returned wrong byte (header offset bug)"

    # Item 1 negatives
    item1_negs = [
        ("ptr_field_missing", "freestanding;\n#repr(C)\nstruct S { a: U64 }\npub fn f(p: Ptr<S>) -> Ptr<U64> { ptr_field::<S>(p, \"nope\") }\n"),
        ("ptr_field_wrong_ptr", "freestanding;\n#repr(C)\nstruct A { a: U64 }\n#repr(C)\nstruct B { a: U64 }\npub fn f(p: Ptr<B>) -> Ptr<U64> { ptr_field::<A>(p, \"a\") }\n"),
        ("raw_read_field_no_unsafe", "freestanding;\n#repr(C)\nstruct S { a: U64 }\npub fn f(addr: USize) -> U64 { raw_read_field::<S>(addr, \"a\") }\n"),
        ("fs_managed_field", "freestanding;\nstruct Bad { s: String }\npub fn f(b: Bad) -> U64 { 0u64 }\n"),
        ("fs_extern_agg", "freestanding;\n#repr(C)\nstruct S { a: U64 }\nextern \"dew.platform\" { fn c_fn(s: S) -> U64 = \"c_fn\"; }\nexport fn f() -> U64 { 0u64 }\n"),
    ]
    for nname, nsrc in item1_negs:
        np = td / f"neg_w1_{nname}.dew"
        np.write_text(nsrc)
        rn = run(
            [str(compiler), "--target=x86_64", "--os=none", "--profile=kernel",
             "--module", "ptr", ptr_dew, str(np)],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        assert rn.returncode != 0 and rn.returncode != 70, f"Item 1 negative {nname} unexpectedly passed/trapped (rc={rn.returncode})"

    # ------------------------------------------------------------------
    # Item 2 CLI: `dew prove --prove-report=PATH --proof-fuel=N`
    # ------------------------------------------------------------------
    rep_src = td / "wishlist2_cli_rep.dew"
    rep_src.write_text(
        """
fn safe_shift64(x: U64) -> U64 {
    requires x <= 1024u64
    returns(r => r <= 4096u64)
    x << 2u64
}
export fn main() -> U32 {
    prove safe_shift64(10u64) <= 4096u64
    0u32
}
"""
    )
    rep_path = td / "prove_report.json"
    r_pr = run(
        [str(dew), "prove", f"--prove-report={rep_path}", "--proof-fuel=32768", str(rep_src)],
        capture_output=True, text=True,
    )
    assert r_pr.returncode == 0, f"dew prove --prove-report=PATH failed:\n{r_pr.stderr}"
    assert rep_path.exists(), "prove_report.json was not written"
    rep_data = json.loads(rep_path.read_text())
    assert rep_data.get("schema") == "dewdrop.prove-report.v1"
    fnames = {f["name"]: f for f in rep_data.get("functions", [])}
    assert "safe_shift64" in fnames and fnames["safe_shift64"]["verdict"] == "proven"
    assert fnames["safe_shift64"]["k_core_facts"] >= 1

    # ------------------------------------------------------------------
    # Item 3: Privileged CPU Intrinsics on x86-64 & AArch64 + clobber/IR
    # ------------------------------------------------------------------
    x86_priv = td / "wishlist3_x86_priv.dew"
    x86_priv.write_text(
        """
freestanding;
export fn exercise_x86_priv(desc: USize, sel: U16, out: MutPtr<U32>) -> U64 {
    unsafe {
        let rf = read_rflags();
        write_rflags(rf);
        let t0 = rdtsc();
        let t1 = rdtscp();
        stac();
        clac();
        let c0 = read_cr0();
        write_cr0(c0);
        let c4 = read_cr4();
        write_cr4(c4);
        swapgs();
        lgdt(desc);
        lidt(desc);
        ltr(sel);
        cpuid(1u32, 0u32, out);
        rf ^ t0 ^ t1 ^ c0 ^ c4
    }
}
"""
    )
    x86_priv_o = td / "wishlist3_x86_priv.o"
    r_x3 = run(
        [str(compiler), "--target=x86_64", "--os=none", "--profile=kernel",
         "--verify-ir", "--verify-clobber", "--module", "ptr", ptr_dew, str(x86_priv)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    assert r_x3.returncode == 0, f"Item 3 x86_64 priv compile failed:\n{r_x3.stderr.decode('utf-8', 'replace')}"
    x86_priv_o.write_bytes(r_x3.stdout)
    r_xd = run(["llvm-objdump", "-d", str(x86_priv_o)], capture_output=True, text=True)
    assert r_xd.returncode == 0
    xdis = r_xd.stdout
    for tok in ("pushfq", "popfq", "rdtsc", "rdtscp", "stac", "clac", "%cr0", "%cr4", "swapgs", "lgdt", "lidt", "ltr", "cpuid"):
        assert tok in xdis, f"missing x86_64 priv insn `{tok}` in disassembly:\n{xdis}"

    arm_priv = td / "wishlist3_arm64_priv.dew"
    arm_priv.write_text(
        """
freestanding;
export fn exercise_arm64_priv(va: USize) -> U64 {
    unsafe {
        let t0 = mrs("tpidr_el1");
        let s0 = mrs(0xC080u32); // sctlr_el1
        msr("tpidr_el1", t0);
        msr(0xC080u32, s0);
        wfi();
        wfe();
        sev();
        isb();
        dsb_sy();
        dmb_sy();
        tlbi_vmalle1();
        tlbi_vae1(va);
        svc(0x80u32);
        eret();
        t0 ^ s0
    }
}
"""
    )
    arm_priv_o = td / "wishlist3_arm64_priv.o"
    r_a3 = run(
        [str(compiler), "--target=aarch64", "--os=none", "--profile=kernel",
         "--verify-ir", "--verify-clobber", str(arm_priv)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    assert r_a3.returncode == 0, f"Item 3 aarch64 priv compile failed:\n{r_a3.stderr.decode('utf-8', 'replace')}"
    arm_priv_o.write_bytes(r_a3.stdout)
    r_ad = run(["llvm-objdump", "-d", str(arm_priv_o)], capture_output=True, text=True)
    assert r_ad.returncode == 0
    adis = r_ad.stdout
    for tok in ("mrs", "msr", "wfi", "wfe", "sev", "isb", "dsb\tsy", "dmb\tsy", "tlbi\tvmalle1", "tlbi\tvae1", "svc\t#0x80", "eret"):
        assert tok in adis, f"missing AArch64 priv insn `{tok}` in disassembly:\n{adis}"

    # Item 3 negatives
    for nname, nsrc, nflags in (
        ("x86_cr0_no_unsafe", "freestanding;\nexport fn f() -> U64 { read_cr0() }\n", ["--target=x86_64", "--os=none", "--profile=kernel"]),
        ("x86_cr0_non_fs", "export fn main() -> U32 { let _ = unsafe { read_cr0() }; 0u32 }\n", ["--target=x86_64", "--os=linux"]),
        ("arm_bad_sysreg", "freestanding;\nexport fn f() -> U64 { unsafe { mrs(\"nonexistent_reg\") } }\n", ["--target=aarch64", "--os=none", "--profile=kernel"]),
    ):
        np = td / f"neg_w3_{nname}.dew"
        np.write_text(nsrc)
        rn = run([str(compiler), *nflags, str(np)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        assert rn.returncode != 0 and rn.returncode != 70, f"Item 3 negative {nname} unexpectedly passed/trapped"

    # ------------------------------------------------------------------
    # Item 4: #section / #align / #noreturn, zero red-zone under
    #         --profile=kernel, zero R_X86_64_32, dewlink --os none
    #         --lma-base + __start_dew_extable / __stop_dew_extable.
    # ------------------------------------------------------------------
    k4_a = td / "wishlist4_a.dew"
    k4_a.write_text(
        """
freestanding;

#section(".dew_extable")
pub static EXT_A: U64 = 0x1122334455667788u64;

extern "dew.platform" {
    fn ext_b_val() -> U64 = "ext_b_val";
}

#noreturn
export fn kpanic() -> Unit {
    while true {
        unsafe { cpu_halt(); }
    }
}

export fn check_diverge(x: U64, y: U64, z: U64) -> U64 {
    if x == 0u64 {
        kpanic();
    } else {
        let a = x + y;
        let b = a * z;
        b ^ ext_b_val()
    }
}

#section(".text.boot")
#align(4096)
export fn _start() -> Unit {
    let v = check_diverge(3u64, 4u64, 5u64);
    if v == 0u64 { kpanic(); }
    while true { unsafe { cpu_halt(); } }
}
"""
    )
    k4_b = td / "wishlist4_b.dew"
    k4_b.write_text(
        """
freestanding;

#section(".dew_extable")
pub static EXT_B: U64 = 0x8877665544332211u64;

extern "dew.address" {
    fn start_dew_extable() -> U64 = "__start_dew_extable";
    fn stop_dew_extable() -> U64 = "__stop_dew_extable";
}

export fn ext_b_val() -> U64 {
    stop_dew_extable() - start_dew_extable()
}
"""
    )
    k4_ao = td / "wishlist4_a.o"
    k4_ao_dbg = td / "wishlist4_a_dbg.o"
    k4_bo = td / "wishlist4_b.o"
    for src_p, out_p, extra in (
        (k4_a, k4_ao, ["--os=none", "--profile=kernel"]),
        (k4_a, k4_ao_dbg, ["--os=linux", "--debug-info=full"]),
        (k4_b, k4_bo, ["--os=none", "--profile=kernel"]),
    ):
        r4 = run(
            [str(compiler), "--target=x86_64", "--verify-ir", *extra, str(src_p)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        assert r4.returncode == 0, f"Item 4 compile failed for {src_p.name} {extra}:\n{r4.stderr.decode('utf-8', 'replace')}"
        out_p.write_bytes(r4.stdout)

    # Check .text.boot alignment >= 4096 in BOTH normal and --debug-info=full objects!
    # Also verify .dew.debug is preserved when custom #section functions are present (Audit C P1-2)!
    for check_obj in (k4_ao, k4_ao_dbg):
        r_sh = run(["readelf", "-WS", str(check_obj)], capture_output=True, text=True)
        assert r_sh.returncode == 0
        boot_lines = [ln for ln in r_sh.stdout.splitlines() if ".text.boot" in ln and ".rela." not in ln]
        assert len(boot_lines) == 1, f"missing .text.boot section in {check_obj.name}:\n{r_sh.stdout}"
        align_val = int(boot_lines[0].split()[-1])
        assert align_val >= 4096, f".text.boot sh_addralign {align_val} < 4096 in {check_obj.name}"
        if check_obj == k4_ao_dbg:
            assert ".dew.debug" in r_sh.stdout, f"missing .dew.debug alongside #section in {check_obj.name}:\n{r_sh.stdout}"

    # Audit C P1-1: Verify AArch64 and RV64 emit valid ISA NOPs (never 0x00 UDF/C.ILLEGAL) between #align functions!
    vec_src = td / "wishlist4_align_pad.dew"
    vec_src.write_text(
        """
freestanding;
#section(".text.vectors")
#align(128)
export fn vec_a() -> U64 { 1u64 }
#section(".text.vectors")
#align(128)
export fn vec_b() -> U64 { 2u64 }
"""
    )
    for pad_arch, bad_tok, good_toks in (
        ("aarch64", "udf", ("d503201f", "1f 20 03 d5")),
        ("riscv64", "unimp", ("00000013", "13 00 00 00")),
    ):
        vo = td / f"wishlist4_pad_{pad_arch}.o"
        rvp = run(
            [str(compiler), f"--target={pad_arch}", "--os=none", "--profile=kernel", "--verify-ir", str(vec_src)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        assert rvp.returncode == 0, f"align pad compile failed on {pad_arch}:\n{rvp.stderr.decode('utf-8', 'replace')}"
        vo.write_bytes(rvp.stdout)
        rdp = run(["llvm-objdump", "-d", str(vo)], capture_output=True, text=True)
        assert rdp.returncode == 0
        assert bad_tok not in rdp.stdout, f"illegal zero padding ({bad_tok}) in {pad_arch} aligned section:\n{rdp.stdout}"
        assert any(tok in rdp.stdout for tok in good_toks), (
            f"missing ISA NOP ({good_toks}) in {pad_arch} aligned section:\n{rdp.stdout}"
        )

    # Verify ZERO R_X86_64_32 relocations (higher-half safe)!
    for check_obj in (k4_ao, k4_bo):
        r_rel = run(["readelf", "-Wr", str(check_obj)], capture_output=True, text=True)
        assert r_rel.returncode == 0
        assert not re.search(r"\bR_X86_64_32\b", r_rel.stdout), (
            f"forbidden unsigned R_X86_64_32 relocation in {check_obj.name}:\n{r_rel.stdout}"
        )

    # Verify ZERO x86-64 red-zone accesses (-N(%rsp)) under --profile=kernel!
    for check_obj in (k4_ao, k4_bo, x86_priv_o, td / "wishlist1_x86_64.o"):
        r_rz = run(["llvm-objdump", "-d", str(check_obj)], capture_output=True, text=True)
        assert r_rz.returncode == 0
        assert not re.search(r"-0x[0-9a-fA-F]+\(%rsp\)|-[0-9]+\(%rsp\)", r_rz.stdout), (
            f"forbidden x86-64 red-zone access in {check_obj.name}:\n{r_rz.stdout}"
        )

    # Link higher-half kernel with dewlink --os none --text-base 0xFFFFFFFF80000000 --lma-base 0x00100000!
    k4_elf = td / "wishlist4_hh.elf"
    r_lk = run(
        [str(dewlink), "--os", "none", "--target", "x86_64",
         "--text-base", "0xFFFFFFFF80000000", "--lma-base", "0x00100000",
         str(k4_ao), str(k4_bo), "-o", str(k4_elf)],
        capture_output=True, text=True,
    )
    assert r_lk.returncode == 0, f"Item 4 higher-half dewlink failed:\n{r_lk.stderr}"
    raw_elf = k4_elf.read_bytes()
    e_entry, e_phoff = struct.unpack_from("<QQ", raw_elf, 24)
    e_phentsize, e_phnum = struct.unpack_from("<HH", raw_elf, 54)
    assert e_entry == 0xFFFFFFFF80000000, f"expected higher-half e_entry, got 0x{e_entry:x}"
    hh_loads = 0
    for i in range(e_phnum):
        p_type, _p_flags, _p_off, p_vaddr, p_paddr, _p_fsz, _p_msz, _p_al = struct.unpack_from(
            "<IIQQQQQQ", raw_elf, e_phoff + i * e_phentsize
        )
        if p_type == 1:
            hh_loads += 1
            expected_paddr = 0x00100000 + (p_vaddr - 0xFFFFFFFF80000000)
            assert p_vaddr >= 0xFFFFFFFF80000000 and p_paddr == expected_paddr, (
                f"PT_LOAD {i}: vaddr=0x{p_vaddr:x}, paddr=0x{p_paddr:x}, expected paddr=0x{expected_paddr:x}"
            )
    assert hh_loads >= 2
    r_syms4 = run(["readelf", "-Ws", str(k4_elf)], capture_output=True, text=True)
    assert r_syms4.returncode == 0
    s4 = {}
    for ln in r_syms4.stdout.splitlines():
        parts = ln.split()
        if len(parts) >= 8 and parts[0].endswith(":") and parts[0][:-1].isdigit():
            s4[parts[7]] = int(parts[1], 16)
    assert "__start_dew_extable" in s4 and "__stop_dew_extable" in s4, f"missing __start/__stop_dew_extable:\n{r_syms4.stdout}"
    assert s4["__stop_dew_extable"] - s4["__start_dew_extable"] == 16, (
        f"expected 16-byte contiguous .dew_extable across 2 objects, got {s4['__stop_dew_extable'] - s4['__start_dew_extable']}"
    )

    # Item 4 negatives (#noreturn violations, incl. Audit A P0-2 guard return & P1-7 deferred extern type)
    for nname, nsrc in (
        ("noreturn_non_unit", "freestanding;\n#noreturn\nexport fn f() -> U64 { while true {} }\n"),
        ("noreturn_explicit_ret", "freestanding;\n#noreturn\nexport fn f() -> Unit { return; }\n"),
        ("noreturn_fallthrough", "freestanding;\n#noreturn\nexport fn f() -> Unit { let x = 1u64; }\n"),
        ("noreturn_guard_ret", "freestanding;\n#noreturn\nexport fn f(c: Bool) -> Unit { guard c return\nwhile true {} }\n"),
        ("noreturn_extern_deferred", "freestanding;\ntype Code = U64\nextern \"dew.platform\" { #noreturn fn die() -> Code = \"die\"; }\nexport fn f() -> U64 { 0u64 }\n"),
    ):
        np = td / f"neg_w4_{nname}.dew"
        np.write_text(nsrc)
        rn = run([str(compiler), "--target=x86_64", "--os=none", "--profile=kernel", str(np)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        assert rn.returncode != 0 and rn.returncode != 70, f"Item 4 negative {nname} unexpectedly passed/trapped"

    # ------------------------------------------------------------------
    # Item 5: dew.json "modules" for pub opaque subsystem isolation
    # ------------------------------------------------------------------
    mod_proj = td / "wishlist5_proj"
    (mod_proj / "src" / "mm").mkdir(parents=True)
    (mod_proj / "src" / "sched").mkdir(parents=True)
    (mod_proj / "dew.json").write_text(
        json.dumps({
            "name": "dewos_mod_test",
            "modules": {
                "mm": ["src/mm/*.dew"],
                "sched": "src/sched",
            },
        })
    )
    (mod_proj / "src" / "mm" / "frame.dew").write_text(
        """
pub opaque enum FrameId {
    FrameId(U64)
}
pub fn frame_new(n: U64) -> FrameId {
    prove n == n
    FrameId::FrameId(n)
}
pub fn frame_raw(f: FrameId) -> U64 {
    match f { FrameId(n) => { prove n == n; n } }
}
"""
    )
    (mod_proj / "src" / "sched" / "task.dew").write_text(
        """
export fn main() -> U32 {
    let f = frame_new(42u64);
    prove frame_raw(f) == frame_raw(f)
    if frame_raw(f) == 42u64 { 0u32 } else { 1u32 }
}
test "dew.json module isolation works in dew test" {
    assert(frame_raw(frame_new(7u64)) == 7u64)
}
"""
    )
    for subcmd in (["check"], ["prove"], ["test"]):
        r5 = subprocess.run([str(dew), *subcmd], cwd=mod_proj, capture_output=True, text=True)
        assert r5.returncode == 0, f"Item 5 `dew {' '.join(subcmd)}` failed:\n{r5.stdout}\n{r5.stderr}"
    r5b = subprocess.run([str(dew), "build", "-o", str(td / "w5_app")], cwd=mod_proj, capture_output=True, text=True)
    assert r5b.returncode == 0, f"Item 5 `dew build` failed:\n{r5b.stderr}"
    assert run([str(td / "w5_app")], capture_output=True).returncode == 0

    # Negative: sched must NOT be able to construct mm's pub opaque FrameId directly!
    (mod_proj / "src" / "sched" / "bad.dew").write_text(
        "fn leak() -> FrameId { FrameId::FrameId(1u64) }\n"
    )
    r5_neg = subprocess.run([str(dew), "check"], cwd=mod_proj, capture_output=True, text=True)
    assert r5_neg.returncode != 0, "Item 5 negative: sched unexpectedly constructed mm's pub opaque FrameId"

    # ------------------------------------------------------------------
    # Item 6 + DewOS Steering #1 & #2:
    #   - #feature(os == "none") freestanding; dual-mode kernel + host `dew test`
    #   - Proof-only MathInt lemma inside --os=none --profile=kernel --prove-strict
    #   - K_CORE-proven nonzero division in freestanding (elided OP_GUARD_ZERO)
    #   - Fail-closed negative: unproven freestanding division still rejects numeric_trap
    # ------------------------------------------------------------------
    dual_src = td / "wishlist6_dual.dew"
    dual_src.write_text(
        """
#feature(os == "none")
freestanding;

#feature(os == "none")
pub unsafe fn arch_halt() -> Unit {
    prove 1u32 == 1u32
    unsafe { cpu_halt(); }
}

lemma kernel_math_bound(x: MathInt) {
    requires x >= 0
    prove x + 1 > 0
}

export fn kernel_div_proven(a: U64, b: U64) -> U64 {
    requires b >= 1u64
    returns(r => r <= a)
    a / b
}

#feature(os != "none")
test "host test runs alongside conditional freestanding and OP_CPU_PRIV" {
    assert(kernel_div_proven(100u64, 4u64) == 25u64)
}
"""
    )
    # 1. Bare-metal kernel compile + --prove-strict passes with 0 dd_* and elided OP_GUARD_ZERO (both release & --opt=debug)!
    for extra_opt in ([], ["--opt=debug"]):
        r6_k = run(
            [str(compiler), "--target=x86_64", "--os=none", "--profile=kernel", "--prove-strict", *extra_opt, str(dual_src)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        assert r6_k.returncode == 0, f"Item 6 kernel --prove-strict {extra_opt} failed:\n{r6_k.stderr.decode('utf-8', 'replace')}"
        dual_o = td / f"wishlist6_dual_{len(extra_opt)}.o"
        dual_o.write_bytes(r6_k.stdout)
        r6_sym = run(["readelf", "-Ws", str(dual_o)], capture_output=True, text=True)
        assert r6_sym.returncode == 0 and "dd_" not in r6_sym.stdout

    # 2. Same file runs under host `dew test` without triggering DIAG_FREESTANDING_REQUIRED!
    r6_t = run([str(dew), "test", str(dual_src)], capture_output=True, text=True)
    assert r6_t.returncode == 0, f"Item 6 host `dew test` failed:\n{r6_t.stdout}\n{r6_t.stderr}"

    # 3. Negative for Steering #2: unproven freestanding division MUST still fail closed with numeric_trap!
    unproven_div = td / "wishlist6_unproven_div.dew"
    unproven_div.write_text(
        """
freestanding;
export fn bad_div(a: U64, b: U64) -> U64 {
    prove a == a
    a / b
}
"""
    )
    r6_neg = run(
        [str(compiler), "--target=x86_64", "--os=none", "--profile=kernel", "--prove", str(unproven_div)],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    assert r6_neg.returncode != 0 and b"numeric_trap" in r6_neg.stderr, (
        f"Steering #2 negative failed to reject unproven division with numeric_trap (rc={r6_neg.returncode}):\n"
        f"{r6_neg.stderr.decode('utf-8', 'replace')}"
    )

    print("PASS: all 6 DewOS wishlist items + both freestanding prover ergonomics features verified end-to-end")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    dew = ROOT / "build" / "dew"
    with tempfile.TemporaryDirectory(prefix="dew-native-mem-") as td:
        td_path = Path(td)
        check_target_widths_and_layouts(compiler, td_path)
        check_stdlib_and_allocators(dew, compiler, td_path)
        check_bare_metal_kernel(dew, compiler, td_path)
        check_rv64_bare_metal_kernel(dew, compiler, td_path)
        check_per_hart_freestanding_scratch(compiler, td_path)
        check_rv64_opensbi_hello_kernel(compiler, td_path)
        check_unsafe_fn_pointer(dew, compiler, td_path)
        check_negatives(compiler, td_path)
        check_dewos_wishlist_features(dew, compiler, td_path)
    print("ALL NATIVE MEMORY & KERNEL FOUNDATION CHECKS PASSED!")


if __name__ == "__main__":
    main()
