mod internal;

pub use internal::hidden_add as reexported_add;
pub use internal::*;

include!(concat!(env!("OUT_DIR"), "/generated_math.rs"));

#[cfg(dew_bs_active)]
pub fn cfg_flag_val() -> i64 {
    100
}
#[cfg(not(dew_bs_active))]
pub fn cfg_flag_val() -> i64 {
    -1
}

#[cfg(bs_tier = "turbo")]
pub fn cfg_kv_val() -> i64 {
    200
}
#[cfg(not(bs_tier = "turbo"))]
pub fn cfg_kv_val() -> i64 {
    -2
}

#[cfg(all(feature = "base_feat", feature = "boost", feature = "extra"))]
pub fn unified_feat_val() -> i64 {
    300
}
#[cfg(not(all(feature = "base_feat", feature = "boost", feature = "extra")))]
pub fn unified_feat_val() -> i64 {
    -3
}

pub fn check_env_macros() -> i64 {
    let tag = env!("BS_MAGIC_TAG");
    let ver = env!("BS_VER_ECHO");
    let joined = concat!("v", env!("CARGO_PKG_VERSION"));
    let opt_ok = match option_env!("BS_MAGIC_TAG") {
        Some(s) => s.len() as i64,
        None => 0,
    };
    (tag.len() as i64) * 100 + (ver.len() as i64) * 10 + (joined.len() as i64) + opt_ok
}
