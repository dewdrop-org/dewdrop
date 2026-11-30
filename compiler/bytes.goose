fn byte<A>(out: A&, value: i64) { out.push((value & 255) as u8); }

fn little<A>(out: A&, value: i64, size: i64) {
    for shift in size { byte(out, value >> (shift * 8)); }
}

fn uleb64<A>(out: A&, value: u64) {
    var remaining = value;
    while remaining > 127 {
        byte(out, ((remaining & 127) as i64) | 128);
        remaining >>= 7;
    }
    byte(out, remaining as i64);
}

fn uleb<A>(out: A&, value: i64) -> bool {
    if value < 0 { return false; }
    uleb64(out, value as u64);
    true
}

fn sleb<A>(out: A&, value: i64) {
    var remaining = value;
    while true {
        let payload = remaining & 127;
        remaining >>= 7;
        if (remaining == 0 && payload < 64) || (remaining == -1 && payload >= 64) {
            byte(out, payload);
            return;
        }
        byte(out, payload | 128);
    }
}

fn zero_align<A>(out: A&, multiple: i64) {
    while out.len % multiple != 0 { byte(out, 0); }
}

fn patch32(out: u8[:], offset: i64, value: i64) {
    for index in 4 { out[offset + index] = ((value >> (index * 8)) & 255) as u8; }
}

fn fits_signed(value: i64, bits: i64) -> bool {
    let bound = 1 << (bits - 1);
    return value >= -bound && value < bound;
}

fn fits_unsigned(value: i64, bits: i64) -> bool {
    return value >= 0 && value < (1 << bits);
}
