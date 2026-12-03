import std;
import os;

var g_bench_sink: u64 = 0;

inline fn bench_black_box(x: u64) -> u64 {
    g_bench_sink ^= x;
    return x;
}

checkfree fn splitmix64_next(state: u64&) -> u64 {
    state += 11400714819323198485;
    var z = state;
    z = (z ^ (z >> 30)) * 13787848793156543929;
    z = (z ^ (z >> 27)) * 10723151780598845931;
    return z ^ (z >> 31);
}

fn bench_sort_samples(a: u64[>..]&) {
    let n = a.len;
    for i in 1..n {
        let key = a[i];
        var j = i;
        while j > 0 && a[j - 1] > key {
            a[j] = a[j - 1];
            j -= 1;
        }
        a[j] = key;
    }
}

fn bench_report(name: const u8[:], variant: const u8[:], chk: u64, batch: i64, samples: u64[>..]&) {
    bench_sort_samples(samples);
    let n = samples.len;
    let med = samples[n / 2];
    let min_v = samples[0];
    let p95 = samples[(n - 1) * 95 / 100];
    var out: u8[>..] = [];
    format(out, "RESULT ", name, " ", variant, " ", chk, " ", batch, " ", med, " ", min_v, " ", p95, "\n");
    write_stdout(out);
    flush_stdout();
}
