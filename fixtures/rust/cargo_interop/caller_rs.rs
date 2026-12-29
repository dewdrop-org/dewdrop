// 6-Language Cargo Crate Interop — Rust Side
// Calls the vendored `cargo-hash` crate with native Rust `::` paths.

#[no_mangle]
pub extern "C" fn rs_cargo_hash_check() -> u64 {
    let h1 = cargo_hash::hash_bytes(b"Dewdrop!");
    let mut st = cargo_hash::HashState::new(0x1000u64);
    st.feed_slice(b"Dewdrop!");
    let h2 = st.finish();
    if h1 == h2 && cargo_hash::feature_bonus() == 77u32 { h1 } else { 0u64 }
}
