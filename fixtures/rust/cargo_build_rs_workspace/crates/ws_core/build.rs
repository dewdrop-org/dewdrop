use std::env;
use std::fs;
use std::path::Path;

fn main() {
    let pkg = env::var("CARGO_PKG_NAME").unwrap();
    let ver = env::var("CARGO_PKG_VERSION").expect("version");
    let out_dir = env::var("OUT_DIR").unwrap();
    println!("cargo:rustc-cfg=dew_bs_active");
    println!("cargo:rustc-cfg=bs_tier=\"turbo\"");
    println!("cargo:rustc-env=BS_MAGIC_TAG=dew-bs-ok");
    println!("cargo:rustc-env=BS_VER_ECHO={}", ver);
    let has_boost = env::var("CARGO_FEATURE_BOOST").is_ok();
    let mul: i64 = if has_boost { 11 } else { 3 };
    let gen_code = format!(
        "pub const BS_GEN_MUL: i64 = {};\npub fn bs_generated_scale(x: i64) -> i64 {{ x * BS_GEN_MUL }}\n",
        mul
    );
    let dest = Path::new(&out_dir).join("generated_math.rs");
    fs::write(&dest, &gen_code).unwrap();
    let _ = pkg;
}
