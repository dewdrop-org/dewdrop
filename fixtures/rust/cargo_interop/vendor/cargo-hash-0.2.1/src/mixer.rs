use crate::HashState;
use std::ops::AddAssign;

impl HashState {
    pub(crate) fn mix_bytes(&mut self, bytes: &[u8]) {
        const MULT: u64 = 131u64;
        let mut acc = self.acc;
        let mut total = u32::from(self.count);
        let (head, tail) = bytes.split_at(bytes.len() - bytes.len() % 4);
        let mut lanes = U64X2([0u64; 2]);
        for chunk in head.chunks_exact(4) {
            let lo = u64::from(chunk[0]) + (u64::from(chunk[1]) << 8u64);
            let hi = u64::from(chunk[2]) + (u64::from(chunk[3]) << 8u64);
            lanes += U64X2([lo, hi]);
            total += 4u32;
        }
        for &lv in lanes.0.iter() {
            acc = acc * MULT + lv;
        }
        for &b in tail.iter() {
            acc = acc * MULT + u64::from(b);
            total += 1u32;
        }
        self.acc = acc;
        self.count = total as u16;
    }
}

#[derive(Copy, Clone)]
struct U64X2([u64; 2]);

impl AddAssign<Self> for U64X2 {
    fn add_assign(&mut self, rhs: Self) {
        for i in 0..2 {
            self.0[i] += rhs.0[i];
        }
    }
}
