// 6-Language `#repr(rust)` Compile-Time Interop — Rust Side
// Reordered layout: val@0 (i64, align 8), small@8 (u16, align 2), tag@10 (u8), flags@11 (u8)
// Total size: 16 bytes, align: 8 bytes (vs 24 bytes in C layout).

#[repr(Rust)]
pub struct SharedPacket {
    pub tag: u8,
    pub val: i64,
    pub small: u16,
    pub flags: u8,
}

#[no_mangle]
pub extern "C" fn rs_init_packet(p: &mut SharedPacket, tag: u8, val: i64, small: u16, flags: u8) {
    p.tag = tag;
    p.val = val;
    p.small = small;
    p.flags = flags;
}

#[no_mangle]
pub extern "C" fn rs_sum_packet(p: &SharedPacket) -> i64 {
    p.val + (p.small as i64) + (p.tag as i64) + (p.flags as i64)
}

#[no_mangle]
pub extern "C" fn rs_bump_packet(p: &mut SharedPacket, delta: i64) {
    p.val += delta;
}

#[no_mangle]
pub extern "C" fn rs_sat_add_u32(a: u32, b: u32) -> u32 {
    a.saturating_add(b)
}
