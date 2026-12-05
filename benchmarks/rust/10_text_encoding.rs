#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};
use std::hint::black_box;

// ============================================================================
// Suite 10: Compression, Hex Codecs, Wildcards & IP Routing
// 1. huffman_codec (128 KiB skewed 64-symbol canonical Huffman encode + decode)
// 2. hex_codec     (512 KiB hex encode + decode)
// 3. glob_match    (4,096 paths x 16 glob patterns)
// 4. ip_cidr_match (2,048 IPv4 /8../24 routes x 100,000 lookups)
// ============================================================================

const FNV_OFFSET: u64 = 14_695_981_039_346_656_037;
const FNV_PRIME: u64 = 1_099_511_628_211;

// ============================================================================
// 1. Canonical Huffman Codec (128 KiB, 64 symbols, code lengths 1..10 bits)
// ============================================================================
const HUFF_N: usize = 131_072;
const HUFF_SYMS: usize = 64;
const HUFF_MAX_BITS: u32 = 10;
const HUFF_LUT_SIZE: usize = 1024;
const HUFF_ENC_WORDS: usize = 20_512;
const HUFF_ENC_BYTES: usize = HUFF_ENC_WORDS * 8;

struct HuffmanData {
    input: Vec<u8>,
    len: [u32; HUFF_SYMS],
    rev_code: [u32; HUFF_SYMS],
    lut: [u32; HUFF_LUT_SIZE],
    left: [i32; 256],
    right: [i32; 256],
    sym: [i32; 256],
}

fn reverse_bits(mut v: u32, nbits: u32) -> u32 {
    let mut r = 0u32;
    for _ in 0..nbits {
        r = (r << 1) | (v & 1);
        v >>= 1;
    }
    r
}

fn make_huffman_data() -> HuffmanData {
    let mut len = [0u32; HUFF_SYMS];
    for s in 0..HUFF_SYMS {
        len[s] = if s == 0 {
            1
        } else if s == 1 {
            3
        } else if s <= 3 {
            4
        } else if s <= 5 {
            5
        } else if s <= 9 {
            6
        } else if s <= 15 {
            7
        } else if s <= 21 {
            8
        } else if s <= 35 {
            9
        } else {
            10
        };
    }

    let mut rev_code = [0u32; HUFF_SYMS];
    let mut code = 0u32;
    let mut prev_len = 0u32;
    for s in 0..HUFF_SYMS {
        let l = len[s];
        code <<= l - prev_len;
        rev_code[s] = reverse_bits(code, l);
        code += 1;
        prev_len = l;
    }

    let mut lut = [0u32; HUFF_LUT_SIZE];
    for s in 0..HUFF_SYMS {
        let l = len[s];
        let rc = rev_code[s] as usize;
        let entry = (s as u32) | (l << 8);
        let reps = 1usize << (HUFF_MAX_BITS - l);
        for hi in 0..reps {
            lut[rc | (hi << l)] = entry;
        }
    }

    let mut left = [-1i32; 256];
    let mut right = [-1i32; 256];
    let mut sym = [-1i32; 256];
    let mut node_count = 1i32;
    for s in 0..HUFF_SYMS {
        let l = len[s];
        let rc = rev_code[s];
        let mut cur = 0usize;
        for k in 0..l {
            let bit = (rc >> k) & 1;
            let nxt = if bit == 0 { left[cur] } else { right[cur] };
            let next_idx = if nxt < 0 {
                let ni = node_count;
                node_count += 1;
                if bit == 0 {
                    left[cur] = ni;
                } else {
                    right[cur] = ni;
                }
                ni as usize
            } else {
                nxt as usize
            };
            cur = next_idx;
        }
        sym[cur] = s as i32;
    }

    let mut input = Vec::with_capacity(HUFF_N);
    let mut state = 0x517C_C1B7_2722_0A95u64;
    for _ in 0..HUFF_N {
        let r = splitmix64_next(&mut state);
        let u = (r & 1023) as u32;
        let p = (r >> 10) as u32;
        let s = if u < 512 {
            0
        } else if u < 640 {
            1
        } else if u < 768 {
            2 + (p & 1)
        } else if u < 832 {
            4 + (p & 1)
        } else if u < 896 {
            6 + (p & 3)
        } else if u < 944 {
            10 + (p % 6)
        } else if u < 968 {
            16 + (p % 6)
        } else if u < 996 {
            22 + (p % 14)
        } else {
            36 + (p % 28)
        };
        input.push(s as u8);
    }

    HuffmanData {
        input,
        len,
        rev_code,
        lut,
        left,
        right,
        sym,
    }
}

fn bench_huffman_idiomatic(d: &HuffmanData, enc: &mut [u8], dec: &mut [u8]) -> u64 {
    let input = black_box(&d.input[..]);
    let n = input.len();

    let mut bit_pos = 0usize;
    for &b in input {
        let s = b as usize;
        let rc = d.rev_code[s];
        let l = d.len[s];
        for k in 0..l {
            let byte_i = bit_pos >> 3;
            let bit_o = bit_pos & 7;
            if bit_o == 0 {
                enc[byte_i] = 0;
            }
            enc[byte_i] |= (((rc >> k) & 1) as u8) << bit_o;
            bit_pos += 1;
        }
    }
    let total_bits = bit_pos as u64;

    let mut rpos = 0usize;
    for i in 0..n {
        let mut node = 0usize;
        while d.sym[node] < 0 {
            let bit = (enc[rpos >> 3] >> (rpos & 7)) & 1;
            rpos += 1;
            node = if bit == 0 {
                d.left[node] as usize
            } else {
                d.right[node] as usize
            };
        }
        dec[i] = d.sym[node] as u8;
    }

    let mut h = FNV_OFFSET;
    let mut i = 0usize;
    while i < n {
        let w = (dec[i] as u32)
            | ((dec[i + 1] as u32) << 8)
            | ((dec[i + 2] as u32) << 16)
            | ((dec[i + 3] as u32) << 24);
        h = (h ^ w as u64).wrapping_mul(FNV_PRIME);
        i += 4;
    }
    total_bits.wrapping_mul(1_000_003) ^ h
}

fn bench_huffman_optimized(d: &HuffmanData, enc: &mut [u64], dec: &mut [u8]) -> u64 {
    let input = black_box(&d.input[..]);
    let n = input.len();

    let mut bitbuf = 0u64;
    let mut bits = 0u32;
    let mut wi = 0usize;
    for &b in input {
        let s = b as usize;
        let rc = d.rev_code[s] as u64;
        let l = d.len[s];
        bitbuf |= rc << bits;
        let nb = bits + l;
        if nb >= 64 {
            enc[wi] = bitbuf;
            wi += 1;
            bitbuf = rc >> (64 - bits);
            bits = nb - 64;
        } else {
            bits = nb;
        }
    }
    let total_bits = (wi as u64) * 64 + (bits as u64);
    enc[wi] = bitbuf;
    enc[wi + 1] = 0;
    enc[wi + 2] = 0;

    let lut = &d.lut;
    let mut bit_pos = 0usize;
    let mut i = 0usize;
    while i + 4 <= n {
        let widx = bit_pos >> 6;
        let bo = (bit_pos & 63) as u32;
        let lo = enc[widx];
        let hi = enc[widx + 1];
        let mut w = (lo >> bo) | ((hi << (63 - bo)) << 1);

        let e0 = lut[(w & 1023) as usize];
        let l0 = e0 >> 8;
        w >>= l0;

        let e1 = lut[(w & 1023) as usize];
        let l1 = e1 >> 8;
        w >>= l1;

        let e2 = lut[(w & 1023) as usize];
        let l2 = e2 >> 8;
        w >>= l2;

        let e3 = lut[(w & 1023) as usize];
        let l3 = e3 >> 8;

        bit_pos += (l0 + l1 + l2 + l3) as usize;
        let packed = (e0 & 255)
            | ((e1 & 255) << 8)
            | ((e2 & 255) << 16)
            | ((e3 & 255) << 24);
        dec[i..i + 4].copy_from_slice(&packed.to_le_bytes());
        i += 4;
    }
    while i < n {
        let widx = bit_pos >> 6;
        let bo = (bit_pos & 63) as u32;
        let w = (enc[widx] >> bo) | ((enc[widx + 1] << (63 - bo)) << 1);
        let e = lut[(w & 1023) as usize];
        dec[i] = (e & 255) as u8;
        bit_pos += (e >> 8) as usize;
        i += 1;
    }

    let mut h = FNV_OFFSET;
    for chunk in dec[..n].chunks_exact(4) {
        let w = u32::from_le_bytes([chunk[0], chunk[1], chunk[2], chunk[3]]);
        h = (h ^ w as u64).wrapping_mul(FNV_PRIME);
    }
    total_bits.wrapping_mul(1_000_003) ^ h
}

// ============================================================================
// 2. Hexadecimal Codec (512 KiB encode + decode)
// ============================================================================
const HEX_N: usize = 524_288;
const HEX_ENC_N: usize = HEX_N * 2;
const HEX_ALPHA: [u8; 16] = *b"0123456789abcdef";

struct HexData {
    input: Vec<u8>,
    enc_lut: [u16; 256],
    dec_hi: [u8; 256],
    dec_lo: [u8; 256],
}

fn make_hex_data() -> HexData {
    let mut input = vec![0u8; HEX_N];
    let mut state = 0xA076_1D64_78BD_642Fu64;
    for wi in 0..(HEX_N / 8) {
        let r = splitmix64_next(&mut state);
        input[wi * 8..wi * 8 + 8].copy_from_slice(&r.to_le_bytes());
    }
    let mut enc_lut = [0u16; 256];
    for b in 0..256 {
        enc_lut[b] = (HEX_ALPHA[b >> 4] as u16) | ((HEX_ALPHA[b & 15] as u16) << 8);
    }
    let mut dec_hi = [0u8; 256];
    let mut dec_lo = [0u8; 256];
    for c in 0..10u8 {
        dec_lo[(b'0' + c) as usize] = c;
        dec_hi[(b'0' + c) as usize] = c << 4;
    }
    for c in 0..6u8 {
        dec_lo[(b'a' + c) as usize] = 10 + c;
        dec_hi[(b'a' + c) as usize] = (10 + c) << 4;
        dec_lo[(b'A' + c) as usize] = 10 + c;
        dec_hi[(b'A' + c) as usize] = (10 + c) << 4;
    }
    HexData {
        input,
        enc_lut,
        dec_hi,
        dec_lo,
    }
}

#[inline(never)]
fn hex_val(c: u8) -> u8 {
    if (b'0'..=b'9').contains(&c) {
        c - b'0'
    } else if (b'a'..=b'f').contains(&c) {
        c - b'a' + 10
    } else if (b'A'..=b'F').contains(&c) {
        c - b'A' + 10
    } else {
        0
    }
}

fn bench_hex_idiomatic(d: &HexData, enc: &mut [u8], dec: &mut [u8]) -> u64 {
    let input = black_box(&d.input[..]);
    let n = input.len();
    for i in 0..n {
        let b = input[i] as usize;
        enc[i * 2] = HEX_ALPHA[b >> 4];
        enc[i * 2 + 1] = HEX_ALPHA[b & 15];
    }
    for i in 0..n {
        let hi = hex_val(enc[i * 2]);
        let lo = hex_val(enc[i * 2 + 1]);
        dec[i] = (hi << 4) | lo;
    }
    let mut esum = 0u64;
    let mut exor = 0u64;
    for (k, chunk) in enc[..n * 2].chunks_exact(8).enumerate() {
        let w = u64::from_le_bytes(chunk.try_into().unwrap());
        let idx = (k as u64) + 1;
        esum = esum.wrapping_add(w.wrapping_mul(idx));
        exor ^= w ^ idx;
    }
    let mut dsum = 0u64;
    let mut dxor = 0u64;
    for (k, chunk) in dec[..n].chunks_exact(8).enumerate() {
        let w = u64::from_le_bytes(chunk.try_into().unwrap());
        let idx = (k as u64) + 1;
        dsum = dsum.wrapping_add(w.wrapping_mul(idx));
        dxor ^= w ^ idx;
    }
    (esum ^ exor) ^ (dsum ^ dxor).wrapping_mul(1_000_003)
}

fn bench_hex_optimized(d: &HexData, enc: &mut [u8], dec: &mut [u8]) -> u64 {
    let input = black_box(&d.input[..]);
    let n = input.len();
    let enc_lut = &d.enc_lut;
    let dec_hi = &d.dec_hi;
    let dec_lo = &d.dec_lo;

    let mut i = 0usize;
    while i < n {
        let w = u64::from_le_bytes(input[i..i + 8].try_into().unwrap());
        let o0 = (enc_lut[(w & 255) as usize] as u64)
            | ((enc_lut[((w >> 8) & 255) as usize] as u64) << 16)
            | ((enc_lut[((w >> 16) & 255) as usize] as u64) << 32)
            | ((enc_lut[((w >> 24) & 255) as usize] as u64) << 48);
        let o1 = (enc_lut[((w >> 32) & 255) as usize] as u64)
            | ((enc_lut[((w >> 40) & 255) as usize] as u64) << 16)
            | ((enc_lut[((w >> 48) & 255) as usize] as u64) << 32)
            | ((enc_lut[((w >> 56) & 255) as usize] as u64) << 48);
        enc[i * 2..i * 2 + 8].copy_from_slice(&o0.to_le_bytes());
        enc[i * 2 + 8..i * 2 + 16].copy_from_slice(&o1.to_le_bytes());
        i += 8;
    }

    let mut j = 0usize;
    while j < n {
        let e0 = u64::from_le_bytes(enc[j * 2..j * 2 + 8].try_into().unwrap());
        let e1 = u64::from_le_bytes(enc[j * 2 + 8..j * 2 + 16].try_into().unwrap());
        let b0 = (dec_hi[(e0 & 255) as usize] | dec_lo[((e0 >> 8) & 255) as usize]) as u64;
        let b1 = (dec_hi[((e0 >> 16) & 255) as usize] | dec_lo[((e0 >> 24) & 255) as usize]) as u64;
        let b2 = (dec_hi[((e0 >> 32) & 255) as usize] | dec_lo[((e0 >> 40) & 255) as usize]) as u64;
        let b3 = (dec_hi[((e0 >> 48) & 255) as usize] | dec_lo[((e0 >> 56) & 255) as usize]) as u64;
        let b4 = (dec_hi[(e1 & 255) as usize] | dec_lo[((e1 >> 8) & 255) as usize]) as u64;
        let b5 = (dec_hi[((e1 >> 16) & 255) as usize] | dec_lo[((e1 >> 24) & 255) as usize]) as u64;
        let b6 = (dec_hi[((e1 >> 32) & 255) as usize] | dec_lo[((e1 >> 40) & 255) as usize]) as u64;
        let b7 = (dec_hi[((e1 >> 48) & 255) as usize] | dec_lo[((e1 >> 56) & 255) as usize]) as u64;
        let out_w = b0
            | (b1 << 8)
            | (b2 << 16)
            | (b3 << 24)
            | (b4 << 32)
            | (b5 << 40)
            | (b6 << 48)
            | (b7 << 56);
        dec[j..j + 8].copy_from_slice(&out_w.to_le_bytes());
        j += 8;
    }

    let mut esum = 0u64;
    let mut exor = 0u64;
    for (k, chunk) in enc[..n * 2].chunks_exact(8).enumerate() {
        let w = u64::from_le_bytes(chunk.try_into().unwrap());
        let idx = (k as u64) + 1;
        esum = esum.wrapping_add(w.wrapping_mul(idx));
        exor ^= w ^ idx;
    }
    let mut dsum = 0u64;
    let mut dxor = 0u64;
    for (k, chunk) in dec[..n].chunks_exact(8).enumerate() {
        let w = u64::from_le_bytes(chunk.try_into().unwrap());
        let idx = (k as u64) + 1;
        dsum = dsum.wrapping_add(w.wrapping_mul(idx));
        dxor ^= w ^ idx;
    }
    (esum ^ exor) ^ (dsum ^ dxor).wrapping_mul(1_000_003)
}

// ============================================================================
// 3. Glob Wildcard Matching (4,096 file paths x 16 patterns)
// ============================================================================
const GLOB_N_PATHS: usize = 4096;
const GLOB_N_PATS: usize = 16;

struct GlobData {
    paths_buf: Vec<u8>,
    path_off: Vec<u32>,
    path_len: Vec<u32>,
    pats_buf: Vec<u8>,
    pat_off: [u32; GLOB_N_PATS],
    pat_len: [u32; GLOB_N_PATS],
    pat_pfx: [u32; GLOB_N_PATS],
}

fn make_glob_data() -> GlobData {
    const ROOTS: [&[u8]; 8] = [b"src", b"lib", b"pkg", b"app", b"bin", b"opt", b"var", b"usr"];
    const PKGS: [&[u8]; 8] = [
        b"compiler", b"runtime", b"network", b"storage", b"metrics", b"planner", b"encoder", b"service",
    ];
    const SUBS: [&[u8]; 8] = [
        b"internal", b"frontend", b"handlers", b"adapters", b"pipeline", b"backends", b"fixtures", b"protocol",
    ];
    const TIERS: [&[u8]; 8] = [b"v1", b"v2", b"test", b"impl", b"core", b"fast", b"safe", b"util"];
    const MODS: [&[u8]; 16] = [
        b"parser", b"lexer", b"router", b"socket", b"buffer", b"stream", b"cipher", b"huffman",
        b"matcher", b"decoder", b"planner", b"scanner", b"checker", b"emitter", b"builder", b"session",
    ];
    const EXTS: [&[u8]; 8] = [b"dew", b"zig", b"rs", b"c", b"h", b"json", b"toml", b"wasm"];

    let mut paths_buf = Vec::with_capacity(GLOB_N_PATHS * 64);
    let mut path_off = Vec::with_capacity(GLOB_N_PATHS);
    let mut path_len = Vec::with_capacity(GLOB_N_PATHS);
    let mut state = 0x2545_F491_4F6C_DD1Du64;

    for _ in 0..GLOB_N_PATHS {
        let r1 = splitmix64_next(&mut state);
        let r2 = splitmix64_next(&mut state);
        let off = paths_buf.len() as u32;
        path_off.push(off);
        paths_buf.extend_from_slice(ROOTS[(r1 & 7) as usize]);
        paths_buf.push(b'/');
        paths_buf.extend_from_slice(PKGS[((r1 >> 3) & 7) as usize]);
        paths_buf.push(b'/');
        paths_buf.extend_from_slice(SUBS[((r1 >> 6) & 7) as usize]);
        paths_buf.push(b'/');
        paths_buf.extend_from_slice(TIERS[((r1 >> 9) & 7) as usize]);
        paths_buf.push(b'/');
        paths_buf.extend_from_slice(MODS[((r1 >> 12) & 15) as usize]);
        paths_buf.push(b'_');
        let id = (r2 % 10_000) as u32;
        paths_buf.push(b'0' + ((id / 1000) % 10) as u8);
        paths_buf.push(b'0' + ((id / 100) % 10) as u8);
        paths_buf.push(b'0' + ((id / 10) % 10) as u8);
        paths_buf.push(b'0' + (id % 10) as u8);
        paths_buf.push(b'_');
        paths_buf.extend_from_slice(MODS[((r1 >> 16) & 15) as usize]);
        paths_buf.push(b'.');
        paths_buf.extend_from_slice(EXTS[((r1 >> 20) & 7) as usize]);
        path_len.push(paths_buf.len() as u32 - off);
    }

    const PATS: [&[u8]; GLOB_N_PATS] = [
        b"src/compiler/*/parser_*.dew",
        b"lib/runtime/internal/v?/buffer_*_stream.rs",
        b"*/network/*/*_0???_*.c",
        b"pkg/*/handlers/core/*encoder*.json",
        b"app/service/frontend/fast/router_????_*.zig",
        b"*.wasm",
        b"src/*/*/*/lexer_*_*.dew",
        b"???/storage/adapters/*/socket_*_buffer.?",
        b"opt/metrics/pipeline/safe/*_12*_*.toml",
        b"*/*/*/*/*huffman*.*",
        b"usr/planner/backends/util/matcher_????_checker.h",
        b"var/encoder/fixtures/test/*decoder*_*.*",
        b"*/compiler/frontend/*/*_??0?_*.dew",
        b"lib/*/pipeline/*/*scanner*.rs",
        b"bin/network/*/impl/*_*_*.c",
        b"*/*/*/*/*_00*_*.*",
    ];

    let mut pats_buf = Vec::new();
    let mut pat_off = [0u32; GLOB_N_PATS];
    let mut pat_len = [0u32; GLOB_N_PATS];
    let mut pat_pfx = [0u32; GLOB_N_PATS];
    for p in 0..GLOB_N_PATS {
        let off = pats_buf.len() as u32;
        pat_off[p] = off;
        pats_buf.extend_from_slice(PATS[p]);
        let plen = PATS[p].len() as u32;
        pat_len[p] = plen;
        let mut pfx = 0u32;
        while (pfx as usize) < PATS[p].len()
            && PATS[p][pfx as usize] != b'*'
            && PATS[p][pfx as usize] != b'?'
        {
            pfx += 1;
        }
        pat_pfx[p] = pfx;
    }

    GlobData {
        paths_buf,
        path_off,
        path_len,
        pats_buf,
        pat_off,
        pat_len,
        pat_pfx,
    }
}

fn glob_dp_match(s: &[u8], p: &[u8]) -> bool {
    let plen = p.len();
    let mut prev = [0u8; 64];
    let mut curr = [0u8; 64];
    prev[0] = 1;
    for j in 1..=plen {
        prev[j] = if p[j - 1] == b'*' { prev[j - 1] } else { 0 };
    }
    for &sc in s {
        curr[0] = 0;
        for j in 1..=plen {
            let pc = p[j - 1];
            if pc == b'*' {
                curr[j] = prev[j] | curr[j - 1];
            } else if pc == b'?' || pc == sc {
                curr[j] = prev[j - 1];
            } else {
                curr[j] = 0;
            }
        }
        prev[..=plen].copy_from_slice(&curr[..=plen]);
    }
    prev[plen] != 0
}

#[inline(always)]
fn glob_two_ptr_match(s: &[u8], p: &[u8], pfx_len: usize) -> bool {
    let slen = s.len();
    let plen = p.len();
    if pfx_len > 0 {
        if slen < pfx_len || s[0] != p[0] {
            return false;
        }
        for k in 1..pfx_len {
            if s[k] != p[k] {
                return false;
            }
        }
    }
    let mut si = pfx_len;
    let mut pi = pfx_len;
    let mut star_p = usize::MAX;
    let mut star_s = 0usize;
    while si < slen {
        if pi < plen && (p[pi] == b'?' || p[pi] == s[si]) {
            si += 1;
            pi += 1;
        } else if pi < plen && p[pi] == b'*' {
            star_p = pi;
            star_s = si;
            pi += 1;
        } else if star_p != usize::MAX {
            pi = star_p + 1;
            star_s += 1;
            si = star_s;
        } else {
            return false;
        }
    }
    while pi < plen && p[pi] == b'*' {
        pi += 1;
    }
    pi == plen
}

fn bench_glob_idiomatic(d: &GlobData) -> u64 {
    let n_paths = black_box(GLOB_N_PATHS);
    let mut matched = 0u64;
    let mut whash = 0u64;
    for i in 0..n_paths {
        let soff = d.path_off[i] as usize;
        let slen = d.path_len[i] as usize;
        let s = &d.paths_buf[soff..soff + slen];
        for p in 0..GLOB_N_PATS {
            let poff = d.pat_off[p] as usize;
            let plen = d.pat_len[p] as usize;
            if glob_dp_match(s, &d.pats_buf[poff..poff + plen]) {
                matched += 1;
                let id = (i as u64) * 16 + (p as u64) + 1;
                whash = whash.wrapping_mul(1_315_423_911) ^ id.wrapping_mul(2_654_435_761);
            }
        }
    }
    (matched << 32) ^ whash
}

fn bench_glob_optimized(d: &GlobData) -> u64 {
    let n_paths = black_box(GLOB_N_PATHS);
    let mut matched = 0u64;
    let mut whash = 0u64;
    for i in 0..n_paths {
        let soff = d.path_off[i] as usize;
        let slen = d.path_len[i] as usize;
        let s = &d.paths_buf[soff..soff + slen];
        for p in 0..GLOB_N_PATS {
            let poff = d.pat_off[p] as usize;
            let plen = d.pat_len[p] as usize;
            if glob_two_ptr_match(s, &d.pats_buf[poff..poff + plen], d.pat_pfx[p] as usize) {
                matched += 1;
                let id = (i as u64) * 16 + (p as u64) + 1;
                whash = whash.wrapping_mul(1_315_423_911) ^ id.wrapping_mul(2_654_435_761);
            }
        }
    }
    (matched << 32) ^ whash
}

// ============================================================================
// 4. IPv4 CIDR Longest-Prefix Match (2,048 routes /8../24, 100,000 lookups)
// ============================================================================
const CIDR_N_ROUTES: usize = 2048;
const CIDR_N_LOOKUPS: usize = 100_000;
const TRIE_MAX_NODES: usize = 50_000;
const DIR24_MAX_BLKS: usize = 2048;

struct IpCidrData {
    lookups: Vec<u32>,
    trie_left: Vec<u32>,
    trie_right: Vec<u32>,
    trie_nh: Vec<u32>,
    tbl16: Vec<u32>,
    tbl24: Vec<u32>,
}

fn make_ip_cidr_data() -> IpCidrData {
    let mut state = 0x9E37_79B9_7F4A_7C15u64;
    let mut route_ip = vec![0u32; CIDR_N_ROUTES];
    let mut route_len = vec![0u32; CIDR_N_ROUTES];
    let mut route_nh = vec![0u32; CIDR_N_ROUTES];

    for i in 0..CIDR_N_ROUTES {
        let r = splitmix64_next(&mut state);
        let (ip, plen) = if i < 32 {
            ((((i as u32) * 7 + 10) & 255) << 24, 8u32)
        } else if i < 288 {
            let oct0 = if (r & 3) < 3 {
                route_ip[((r >> 2) & 31) as usize] >> 24
            } else {
                ((r >> 16) & 255) as u32
            };
            let oct1 = ((r >> 24) & 255) as u32;
            ((oct0 << 24) | (oct1 << 16), 12 + ((r >> 8) % 5) as u32)
        } else {
            let top16 = if (r & 3) < 3 {
                route_ip[32 + (((r >> 2) & 255) as usize)] >> 16
            } else {
                ((r >> 16) & 0xFFFF) as u32
            };
            let oct2 = ((r >> 32) & 255) as u32;
            ((top16 << 16) | (oct2 << 8), 17 + ((r >> 40) & 7) as u32)
        };
        let mask = 0xFFFF_FFFFu32 << (32 - plen);
        route_ip[i] = ip & mask;
        route_len[i] = plen;
        route_nh[i] = (((i as u32) * 37 + 1) & 0x7FFF) + 1;
    }

    let mut lookups = Vec::with_capacity(CIDR_N_LOOKUPS);
    for _ in 0..CIDR_N_LOOKUPS {
        let r = splitmix64_next(&mut state);
        let bucket = (r & 15) as u32;
        let ip = if bucket < 12 {
            let idx = ((r >> 4) & 2047) as usize;
            let host_mask = (1u32 << (32 - route_len[idx])) - 1;
            route_ip[idx] | (((r >> 16) as u32) & host_mask)
        } else if bucket < 14 {
            let base = route_ip[((r >> 4) & 31) as usize];
            base | (((r >> 16) as u32) & 0x00FF_FFFF)
        } else {
            (r >> 32) as u32
        };
        lookups.push(ip);
    }

    let mut trie_left = vec![0u32; TRIE_MAX_NODES];
    let mut trie_right = vec![0u32; TRIE_MAX_NODES];
    let mut trie_nh = vec![0u32; TRIE_MAX_NODES];
    let mut trie_count = 1u32;
    for i in 0..CIDR_N_ROUTES {
        let ip = route_ip[i];
        let plen = route_len[i];
        let mut cur = 0usize;
        for b in 0..plen {
            let bit = (ip >> (31 - b)) & 1;
            let nxt = if bit == 0 { trie_left[cur] } else { trie_right[cur] };
            let next_idx = if nxt == 0 {
                let ni = trie_count;
                trie_count += 1;
                if bit == 0 {
                    trie_left[cur] = ni;
                } else {
                    trie_right[cur] = ni;
                }
                ni as usize
            } else {
                nxt as usize
            };
            cur = next_idx;
        }
        trie_nh[cur] = route_nh[i];
    }

    let mut tbl16 = vec![0u32; 65_536];
    let mut tbl24 = vec![0u32; DIR24_MAX_BLKS * 256];
    let mut blk_count = 0u32;
    for plen in 8..=16u32 {
        let span = 1usize << (16 - plen);
        for i in 0..CIDR_N_ROUTES {
            if route_len[i] != plen {
                continue;
            }
            let start = (route_ip[i] >> 16) as usize;
            let nh = route_nh[i];
            for k in 0..span {
                tbl16[start + k] = nh;
            }
        }
    }
    for plen in 17..=24u32 {
        let span = 1usize << (24 - plen);
        for i in 0..CIDR_N_ROUTES {
            if route_len[i] != plen {
                continue;
            }
            let top16 = (route_ip[i] >> 16) as usize;
            let entry = tbl16[top16];
            let blk_idx = if (entry & 0x8000_0000) == 0 {
                let bi = blk_count;
                blk_count += 1;
                let base = (bi as usize) << 8;
                for c in 0..256 {
                    tbl24[base + c] = entry;
                }
                tbl16[top16] = 0x8000_0000 | bi;
                bi as usize
            } else {
                (entry & 0x7FFF_FFFF) as usize
            };
            let base = blk_idx << 8;
            let start = ((route_ip[i] >> 8) & 255) as usize;
            let nh = route_nh[i];
            for k in 0..span {
                tbl24[base + start + k] = nh;
            }
        }
    }

    IpCidrData {
        lookups,
        trie_left,
        trie_right,
        trie_nh,
        tbl16,
        tbl24,
    }
}

fn bench_ip_cidr_idiomatic(d: &IpCidrData) -> u64 {
    let lookups = black_box(&d.lookups[..]);
    let mut sum = 0u64;
    let mut wsum = 0u64;
    for (i, &ip) in lookups.iter().enumerate() {
        let mut cur = 0usize;
        let mut best = 0u32;
        for step in 0..32u32 {
            let bit = (ip >> (31 - step)) & 1;
            let nxt = if bit == 0 {
                d.trie_left[cur]
            } else {
                d.trie_right[cur]
            };
            if nxt == 0 {
                break;
            }
            cur = nxt as usize;
            let nh = d.trie_nh[cur];
            if nh != 0 {
                best = nh;
            }
        }
        sum = sum.wrapping_add(best as u64);
        wsum = wsum.wrapping_add((best as u64).wrapping_mul((i as u64) + 1));
    }
    wsum ^ sum.wrapping_mul(1_000_003)
}

fn bench_ip_cidr_optimized(d: &IpCidrData) -> u64 {
    let lookups = black_box(&d.lookups[..]);
    let tbl16: &[u32; 65_536] = d.tbl16[..65_536].try_into().unwrap();
    let tbl24: &[u32; 524_288] = d.tbl24[..524_288].try_into().unwrap();
    let n = lookups.len();
    let mut sum = 0u64;
    let mut wsum = 0u64;
    let mut i = 0usize;
    while i + 4 <= n {
        let ip0 = lookups[i];
        let ip1 = lookups[i + 1];
        let ip2 = lookups[i + 2];
        let ip3 = lookups[i + 3];

        let e0 = tbl16[(ip0 >> 16) as usize];
        let nh0 = if (e0 & 0x8000_0000) != 0 {
            tbl24[(((e0 & 2047) as usize) << 8) | (((ip0 >> 8) & 255) as usize)]
        } else {
            e0
        };

        let e1 = tbl16[(ip1 >> 16) as usize];
        let nh1 = if (e1 & 0x8000_0000) != 0 {
            tbl24[(((e1 & 2047) as usize) << 8) | (((ip1 >> 8) & 255) as usize)]
        } else {
            e1
        };

        let e2 = tbl16[(ip2 >> 16) as usize];
        let nh2 = if (e2 & 0x8000_0000) != 0 {
            tbl24[(((e2 & 2047) as usize) << 8) | (((ip2 >> 8) & 255) as usize)]
        } else {
            e2
        };

        let e3 = tbl16[(ip3 >> 16) as usize];
        let nh3 = if (e3 & 0x8000_0000) != 0 {
            tbl24[(((e3 & 2047) as usize) << 8) | (((ip3 >> 8) & 255) as usize)]
        } else {
            e3
        };

        let base = i as u64;
        sum = sum
            .wrapping_add(nh0 as u64)
            .wrapping_add(nh1 as u64)
            .wrapping_add(nh2 as u64)
            .wrapping_add(nh3 as u64);
        wsum = wsum
            .wrapping_add((nh0 as u64).wrapping_mul(base + 1))
            .wrapping_add((nh1 as u64).wrapping_mul(base + 2))
            .wrapping_add((nh2 as u64).wrapping_mul(base + 3))
            .wrapping_add((nh3 as u64).wrapping_mul(base + 4));
        i += 4;
    }
    while i < n {
        let ip = lookups[i];
        let e = tbl16[(ip >> 16) as usize];
        let nh = if (e & 0x8000_0000) != 0 {
            tbl24[(((e & 2047) as usize) << 8) | (((ip >> 8) & 255) as usize)]
        } else {
            e
        };
        sum = sum.wrapping_add(nh as u64);
        wsum = wsum.wrapping_add((nh as u64).wrapping_mul((i as u64) + 1));
        i += 1;
    }
    wsum ^ sum.wrapping_mul(1_000_003)
}

fn main() {
    let huff_data = make_huffman_data();
    let mut huff_enc_bytes = vec![0u8; HUFF_ENC_BYTES];
    let mut huff_enc_words = vec![0u64; HUFF_ENC_WORDS];
    let mut huff_dec = vec![0u8; HUFF_N];

    let hex_data = make_hex_data();
    let mut hex_enc = vec![0u8; HEX_ENC_N];
    let mut hex_dec = vec![0u8; HEX_N];

    let glob_data = make_glob_data();
    let cidr_data = make_ip_cidr_data();

    bench_run(
        "huffman_codec",
        "idiomatic",
        || bench_huffman_idiomatic(&huff_data, &mut huff_enc_bytes, &mut huff_dec),
        15_000_000,
        15,
    );
    bench_run(
        "huffman_codec",
        "optimized",
        || bench_huffman_optimized(&huff_data, &mut huff_enc_words, &mut huff_dec),
        15_000_000,
        15,
    );
    bench_run(
        "hex_codec",
        "idiomatic",
        || bench_hex_idiomatic(&hex_data, &mut hex_enc, &mut hex_dec),
        15_000_000,
        15,
    );
    bench_run(
        "hex_codec",
        "optimized",
        || bench_hex_optimized(&hex_data, &mut hex_enc, &mut hex_dec),
        15_000_000,
        15,
    );
    bench_run(
        "glob_match",
        "idiomatic",
        || bench_glob_idiomatic(&glob_data),
        15_000_000,
        15,
    );
    bench_run(
        "glob_match",
        "optimized",
        || bench_glob_optimized(&glob_data),
        15_000_000,
        15,
    );
    bench_run(
        "ip_cidr_match",
        "idiomatic",
        || bench_ip_cidr_idiomatic(&cidr_data),
        15_000_000,
        15,
    );
    bench_run(
        "ip_cidr_match",
        "optimized",
        || bench_ip_cidr_optimized(&cidr_data),
        15_000_000,
        15,
    );
}
