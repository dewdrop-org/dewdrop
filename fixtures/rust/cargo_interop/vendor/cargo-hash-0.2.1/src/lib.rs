#![no_std]
#![warn(missing_docs)]

#[cfg(feature = "std")]
extern crate std;

#[cfg(not(feature = "std"))]
extern crate core as std;

// Out-of-line module BEFORE `HashState` (exercises bundler + forward `impl` resolution!)
mod mixer;

#[derive(Copy, Clone, Debug, PartialEq, Eq)]
#[repr(Rust)]
pub struct HashState {
    pub tag: u8,
    pub acc: u64,
    pub count: u16,
    pub flags: u8,
}

impl HashState {
    pub const fn new(seed: u64) -> Self {
        Self {
            tag: 3,
            acc: seed,
            count: 0,
            flags: 1,
        }
    }

    pub fn feed_slice(&mut self, data: &[u8]) {
        self.mix_bytes(data);
    }

    pub const fn finish(&self) -> u64 {
        self.acc ^ u64::from(self.count)
    }
}

pub fn hash_bytes(data: &[u8]) -> u64 {
    let mut st = HashState::new(0x1000u64);
    st.feed_slice(data);
    st.finish()
}

pub const fn mix_scalar(x: u64) -> u64 {
    (x * 33u64) ^ 0x55AAu64
}

#[cfg(feature = "fast_mix")]
pub const fn feature_bonus() -> u32 {
    77u32
}

#[cfg(feature = "std")]
pub fn feature_bonus() -> u32 {
    999u32
}

#[cfg(test)]
mod tests;
