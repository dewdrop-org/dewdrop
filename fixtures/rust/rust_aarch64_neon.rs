// Regression test for AArch64 NEON intrinsics, 128-bit vector OP_MEM_LOAD/STORE,
// OP_VEC_SMIN/SMAX/UMIN/UMAX, OP_VEC_ROTL, integer OP_VEC_CMPEQ/LT/LE, and
// turbofish const-generic NEON calls (`std::arch::aarch64`).

use std::arch::aarch64::*;

#[inline(never)]
unsafe fn check_f64_ops(a: &[f64; 2], b: &[f64; 2], c: &[f64; 2], out: &mut [f64; 2]) -> f64 {
    let va = vld1q_f64(a.as_ptr());
    let vb = vld1q_f64(b.as_ptr());
    let vc = vld1q_f64(c.as_ptr());
    // FMA + FMS + min/max + select + round + u64 conversion
    let mac = vfmaq_f64(vc, va, vb);             // c + a*b
    let sub = vfmsq_f64(mac, va, vdupq_n_f64(0.5)); // mac - 0.5*a
    let lo = vminq_f64(sub, vb);
    let hi = vmaxq_f64(sub, vc);
    let mask = vcgtq_f64(va, vb);
    let sel = vbslq_f64(mask, hi, lo);
    let rnd = vrndaq_f64(sel);
    vst1q_f64(out.as_mut_ptr(), rnd);
    let u = vcvtq_u64_f64(rnd);
    let mut ubuf = [0u64; 2];
    vst1q_u64(ubuf.as_mut_ptr(), u);
    // Test turbofish vcvtq_n_f64_u64::<2>
    let scaled = vcvtq_n_f64_u64::<2>(vdupq_n_u64(12));
    let mut sbuf = [0.0f64; 2];
    vst1q_f64(sbuf.as_mut_ptr(), scaled);
    (ubuf[0] + ubuf[1]) as f64 + sbuf[0] + sbuf[1]
}

#[inline(never)]
unsafe fn check_u32_rotl_and_minmax(src: &[u32; 4]) -> u64 {
    let v = vld1q_u32(src.as_ptr());
    // Pattern fused by release optimizer into OP_VEC_ROTL (left by 7 / right by 25):
    let r7 = vsriq_n_u32::<{ 32 - 7 }>(vshlq_n_u32::<7>(v), v);
    let r12 = vsriq_n_u32::<{ 32 - 12 }>(vshlq_n_u32::<12>(r7), r7);
    let r16 = vrev32q_u16(vreinterpretq_u16_u32(r12));
    let r16_u32 = vreinterpretq_u32_u16(r16);
    let bound = vdupq_n_u32(0x1000_0000);
    let mx = vmaxq_u32(r16_u32, bound);
    let mn = vminq_u32(r16_u32, bound);
    let s1 = vaddvq_u32(mx) as u64;
    let s2 = vmaxvq_u32(mn) as u64;
    let mut buf = [0u32; 4];
    vst1q_u32(buf.as_mut_ptr(), r16_u32);
    // Compare against scalar reference
    for i in 0..4 {
        let exp = src[i].rotate_left(7).rotate_left(12).rotate_left(16);
        if buf[i] != exp {
            return 0xDEAD_BEEF;
        }
    }
    s1 ^ (s2 << 16)
}

#[inline(never)]
unsafe fn check_int_cmp_and_bytes(a: &[u8; 16], b: &[u8; 16]) -> u64 {
    let va = vld1q_u8(a.as_ptr());
    let vb = vld1q_u8(b.as_ptr());
    let eq = vceqq_u8(va, vb);
    let lt = vcltq_u8(va, vb);
    let ge = vcgeq_u8(va, vb);
    let mut eq_b = [0u8; 16];
    let mut lt_b = [0u8; 16];
    let mut ge_b = [0u8; 16];
    vst1q_u8(eq_b.as_mut_ptr(), eq);
    vst1q_u8(lt_b.as_mut_ptr(), lt);
    vst1q_u8(ge_b.as_mut_ptr(), ge);
    for i in 0..16 {
        let exp_eq = if a[i] == b[i] { 0xFF } else { 0 };
        let exp_lt = if a[i] < b[i] { 0xFF } else { 0 };
        let exp_ge = if a[i] >= b[i] { 0xFF } else { 0 };
        if eq_b[i] != exp_eq || lt_b[i] != exp_lt || ge_b[i] != exp_ge {
            return 0xBAD1;
        }
    }

    // Signed i8 compare (`vcltq_s8`) and signed i32 compare (`vcgezq_s32`)
    let sa: [i8; 16] = [-10, -1, 0, 1, 10, 127, -128, 5, -5, 42, -42, 0, 1, -1, 7, -7];
    let sb: [i8; 16] = [0, -2, 0, 2, -10, 126, 127, 5, -4, 41, -43, -1, 0, 1, 7, -6];
    let slt = vcltq_s8(vld1q_s8(sa.as_ptr()), vld1q_s8(sb.as_ptr()));
    let mut slt_b = [0u8; 16];
    vst1q_u8(slt_b.as_mut_ptr(), slt);
    for i in 0..16 {
        let exp = if sa[i] < sb[i] { 0xFF } else { 0 };
        if slt_b[i] != exp {
            return 0xBAD2;
        }
    }

    let s32: [i32; 4] = [-5, 0, 1, -1];
    let gez = vcgezq_s32(vld1q_s32(s32.as_ptr()));
    let mut gez_b = [0u32; 4];
    vst1q_u32(gez_b.as_mut_ptr(), gez);
    if gez_b[0] != 0 || gez_b[1] != 0xFFFF_FFFF || gez_b[2] != 0xFFFF_FFFF || gez_b[3] != 0 {
        return 0xBAD3;
    }

    // Turbofish `vextq_u8::<15>`, `vqtbl1q_u8`, `vpaddq_u8`, `vtrn1q_u32`/`vtrn2q_u32`, `vbicq_u64`
    let ext = vextq_u8::<15>(va, vb);
    let mut ext_b = [0u8; 16];
    vst1q_u8(ext_b.as_mut_ptr(), ext);
    if ext_b[0] != a[15] || ext_b[1] != b[0] || ext_b[15] != b[14] {
        return 0xBAD4;
    }

    let idx: [u8; 16] = [15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0];
    let rev = vqtbl1q_u8(va, vld1q_u8(idx.as_ptr()));
    let mut rev_b = [0u8; 16];
    vst1q_u8(rev_b.as_mut_ptr(), rev);
    for i in 0..16 {
        if rev_b[i] != a[15 - i] {
            return 0xBAD5;
        }
    }

    let pa = vpaddq_u8(vdupq_n_u8(1), vdupq_n_u8(2));
    let mut pa_b = [0u8; 16];
    vst1q_u8(pa_b.as_mut_ptr(), pa);
    if pa_b[0] != 2 || pa_b[8] != 4 {
        return 0xBAD6;
    }

    let bic = vbicq_u64(vdupq_n_u64(0xFF0F), vdupq_n_u64(0x0F00));
    let mut bic_b = [0u64; 2];
    vst1q_u64(bic_b.as_mut_ptr(), bic);
    if bic_b[0] != 0xF00F || bic_b[1] != 0xF00F {
        return 0xBAD7;
    }

    0
}

fn main() {
    unsafe {
        let a = [4.0f64, 2.0f64];
        let b = [3.0f64, 5.0f64];
        let c = [1.0f64, 1.0f64];
        let mut out = [0.0f64; 2];
        let fsum = check_f64_ops(&a, &b, &c, &mut out);
        // lane 0: mac=13, sub=11, a>b => hi=max(11,1)=11
        // lane 1: mac=11, sub=10, a<=b => lo=min(10,5)=5
        // scaled = 12 / 4 = 3.0 each => fsum = (11+5) + 3 + 3 = 22.0
        assert!(out[0] == 11.0 && out[1] == 5.0);
        assert!(fsum == 22.0);

        let src: [u32; 4] = [0x1234_5678, 0x9ABC_DEF0, 0xCAFE_BABE, 0x0102_0304];
        let r = check_u32_rotl_and_minmax(&src);
        assert!(r != 0xDEAD_BEEF);

        let ba: [u8; 16] = [0, 1, 2, 3, 10, 20, 128, 255, 7, 8, 9, 10, 11, 12, 13, 99];
        let bb: [u8; 16] = [0, 2, 1, 3, 10, 19, 127, 255, 8, 8, 8, 10, 12, 11, 13, 100];
        let rc = check_int_cmp_and_bytes(&ba, &bb);
        assert!(rc == 0);
    }
}
