use std::hint::black_box;
use std::time::Instant;

#[inline(always)]
pub fn splitmix64_next(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = *state;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

pub fn bench_run<F: FnMut() -> u64>(
    name: &str,
    variant: &str,
    mut f: F,
    min_sample_ns: u64,
    num_samples: usize,
) {
    let t0 = Instant::now();
    let mut chk = black_box(f());
    let dt = t0.elapsed().as_nanos() as u64;
    let mut batch: u64 = 1;
    if dt < min_sample_ns {
        let d = if dt == 0 { 1 } else { dt };
        batch = (min_sample_ns / d).clamp(1, 1_000_000);
    }
    for _ in 0..2 {
        chk = black_box(f());
    }

    let n = num_samples.clamp(3, 64);
    let mut samples = vec![0u64; n];
    for s in 0..n {
        let start = Instant::now();
        let mut acc = 0u64;
        for _ in 0..batch {
            acc = black_box(f());
        }
        let elapsed = start.elapsed().as_nanos() as u64;
        chk = acc;
        samples[s] = elapsed / batch;
    }

    samples.sort_unstable();
    let med = samples[n / 2];
    let min_v = samples[0];
    let p95 = samples[(n - 1) * 95 / 100];

    println!("RESULT {} {} {} {} {} {} {}", name, variant, chk, batch, med, min_v, p95);
}
