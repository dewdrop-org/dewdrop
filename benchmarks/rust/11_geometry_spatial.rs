#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};

#[inline(always)]
fn splitmix64_mix(mut z: u64) -> u64 {
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

// ============================================================================
// 1. 2D Convex Hull — Andrew's Monotone Chain (65,536 points)
// ============================================================================
const CH_N: usize = 65536;

fn ch_init() -> Vec<u64> {
    let mut pts = vec![0u64; CH_N];
    let mut st: u64 = 0x1122334455667788;
    for p in pts.iter_mut() {
        let r = splitmix64_next(&mut st);
        let x = r % 1_000_000;
        let y = (r >> 20) % 1_000_000;
        *p = (x << 32) | y;
    }
    pts
}

#[inline(always)]
fn ch_cross(a: u64, b: u64, c: u64) -> i64 {
    let ax = (a >> 32) as i64;
    let ay = (a & 0xFFFF_FFFF) as i64;
    let bx = (b >> 32) as i64;
    let by = (b & 0xFFFF_FFFF) as i64;
    let cx = (c >> 32) as i64;
    let cy = (c & 0xFFFF_FFFF) as i64;
    (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
}

fn ch_monotone_chain(sorted: &[u64], hull: &mut [u64]) -> u64 {
    let m = sorted.len();
    let mut k: usize = 0;
    for &p in sorted {
        if k > 0 && hull[k - 1] == p {
            continue;
        }
        while k >= 2 && ch_cross(hull[k - 2], hull[k - 1], p) <= 0 {
            k -= 1;
        }
        hull[k] = p;
        k += 1;
    }
    let t = k + 1;
    for idx in (0..m).rev() {
        let p = sorted[idx];
        if k > 0 && hull[k - 1] == p {
            continue;
        }
        while k >= t && ch_cross(hull[k - 2], hull[k - 1], p) <= 0 {
            k -= 1;
        }
        hull[k] = p;
        k += 1;
    }
    if k > 1 {
        k -= 1;
    }
    let mut h: u64 = 0xcbf29ce484222325;
    for &v in &hull[..k] {
        h = (h ^ v).wrapping_mul(0x100000001b3);
    }
    ((k as u64) << 40) ^ h
}

fn radix_sort_pts(work: &mut [u64], tmp: &mut [u64]) {
    let n = work.len();
    if n <= 32 {
        work.sort_unstable();
        return;
    }
    const SHIFTS: [u32; 6] = [0, 8, 16, 32, 40, 48];
    let mut hist = [[0u32; 256]; 6];
    for &v in work.iter() {
        hist[0][(v & 255) as usize] += 1;
        hist[1][((v >> 8) & 255) as usize] += 1;
        hist[2][((v >> 16) & 255) as usize] += 1;
        hist[3][((v >> 32) & 255) as usize] += 1;
        hist[4][((v >> 40) & 255) as usize] += 1;
        hist[5][((v >> 48) & 255) as usize] += 1;
    }
    let mut in_work = true;
    for p in 0..6 {
        let c = &mut hist[p];
        let mut skip = false;
        let mut sum = 0u32;
        for b in 0..256 {
            let cnt = c[b];
            if cnt == n as u32 {
                skip = true;
                break;
            }
            c[b] = sum;
            sum += cnt;
        }
        if skip {
            continue;
        }
        let sh = SHIFTS[p];
        if in_work {
            for &v in work.iter() {
                let b = ((v >> sh) & 255) as usize;
                let pos = c[b] as usize;
                c[b] += 1;
                tmp[pos] = v;
            }
        } else {
            for &v in tmp.iter() {
                let b = ((v >> sh) & 255) as usize;
                let pos = c[b] as usize;
                c[b] += 1;
                work[pos] = v;
            }
        }
        in_work = !in_work;
    }
    if !in_work {
        work.copy_from_slice(tmp);
    }
}

fn bench_convex_hull_idiomatic(pts: &[u64], work: &mut [u64], hull: &mut [u64]) -> u64 {
    work.copy_from_slice(pts);
    work.sort_unstable();
    ch_monotone_chain(work, hull)
}

fn bench_convex_hull_optimized(
    pts: &[u64],
    work: &mut [u64],
    tmp: &mut [u64],
    hull: &mut [u64],
) -> u64 {
    let mut p0 = pts[0];
    let mut p1 = p0;
    let mut p2 = p0;
    let mut p3 = p0;
    let x_init = (p0 >> 32) as i64;
    let y_init = (p0 & 0xFFFF_FFFF) as i64;
    let mut min_sum = x_init + y_init;
    let mut max_sum = min_sum;
    let mut min_diff = x_init - y_init;
    let mut max_diff = min_diff;

    for &p in &pts[1..] {
        let x = (p >> 32) as i64;
        let y = (p & 0xFFFF_FFFF) as i64;
        let s = x + y;
        let d = x - y;
        if s < min_sum { min_sum = s; p0 = p; }
        if d > max_diff { max_diff = d; p1 = p; }
        if s > max_sum { max_sum = s; p2 = p; }
        if d < min_diff { min_diff = d; p3 = p; }
    }

    let (x0, y0) = ((p0 >> 32) as i64, (p0 & 0xFFFF_FFFF) as i64);
    let (x1, y1) = ((p1 >> 32) as i64, (p1 & 0xFFFF_FFFF) as i64);
    let (x2, y2) = ((p2 >> 32) as i64, (p2 & 0xFFFF_FFFF) as i64);
    let (x3, y3) = ((p3 >> 32) as i64, (p3 & 0xFFFF_FFFF) as i64);

    let (dx0, dy0) = (x1 - x0, y1 - y0);
    let k0 = dy0 * x0 - dx0 * y0 - 1;
    let (dx1, dy1) = (x2 - x1, y2 - y1);
    let k1 = dy1 * x1 - dx1 * y1 - 1;
    let (dx2, dy2) = (x3 - x2, y3 - y2);
    let k2 = dy2 * x2 - dx2 * y2 - 1;
    let (dx3, dy3) = (x0 - x3, y0 - y3);
    let k3 = dy3 * x3 - dx3 * y3 - 1;

    let mut surv = 0usize;
    unsafe {
        let wp = work.as_mut_ptr();
        for &p in pts {
            let x = (p >> 32) as i64;
            let y = (p & 0xFFFF_FFFF) as i64;
            let e0 = dx0 * y - dy0 * x + k0;
            let e1 = dx1 * y - dy1 * x + k1;
            let e2 = dx2 * y - dy2 * x + k2;
            let e3 = dx3 * y - dy3 * x + k3;
            if (e0 | e1 | e2 | e3) < 0 {
                *wp.add(surv) = p;
                surv += 1;
            }
        }
    }

    radix_sort_pts(&mut work[..surv], &mut tmp[..surv]);
    ch_monotone_chain(&work[..surv], hull)
}

// ============================================================================
// 2. 2D AABB Collision Broadphase (2,048 boxes)
// ============================================================================
const AABB_N: usize = 2048;

struct AabbData {
    bx_min: Vec<i32>,
    bx_max: Vec<i32>,
    by_min: Vec<i32>,
    by_max: Vec<i32>,
    sap_keys: Vec<u32>,
    sap_tmp: Vec<u32>,
    s_xmin: Vec<i32>,
    s_xmax: Vec<i32>,
    s_ymin: Vec<i32>,
    s_ymax: Vec<i32>,
    s_id: Vec<u32>,
}

fn aabb_init() -> AabbData {
    let mut bx_min = vec![0i32; AABB_N];
    let mut bx_max = vec![0i32; AABB_N];
    let mut by_min = vec![0i32; AABB_N];
    let mut by_max = vec![0i32; AABB_N];
    let mut st: u64 = 0x2233445566778899;
    for i in 0..AABB_N {
        let r1 = splitmix64_next(&mut st);
        let r2 = splitmix64_next(&mut st);
        let x0 = (r1 % 100_000) as i32;
        let y0 = ((r1 >> 20) % 100_000) as i32;
        let w = (10 + (r2 % 591)) as i32;
        let h = (10 + ((r2 >> 16) % 591)) as i32;
        bx_min[i] = x0;
        bx_max[i] = x0 + w;
        by_min[i] = y0;
        by_max[i] = y0 + h;
    }
    AabbData {
        bx_min,
        bx_max,
        by_min,
        by_max,
        sap_keys: vec![0u32; AABB_N],
        sap_tmp: vec![0u32; AABB_N],
        s_xmin: vec![0i32; AABB_N],
        s_xmax: vec![0i32; AABB_N],
        s_ymin: vec![0i32; AABB_N],
        s_ymax: vec![0i32; AABB_N],
        s_id: vec![0u32; AABB_N],
    }
}

fn bench_aabb_idiomatic(d: &AabbData) -> u64 {
    let mut count: u64 = 0;
    let mut xor_sum: u64 = 0;
    for i in 0..AABB_N {
        let ax0 = d.bx_min[i];
        let ax1 = d.bx_max[i];
        let ay0 = d.by_min[i];
        let ay1 = d.by_max[i];
        for j in (i + 1)..AABB_N {
            if ax0 <= d.bx_max[j]
                && d.bx_min[j] <= ax1
                && ay0 <= d.by_max[j]
                && d.by_min[j] <= ay1
            {
                count += 1;
                let key = ((i as u64) << 16) | (j as u64);
                xor_sum ^= splitmix64_mix(key);
            }
        }
    }
    (count << 32) ^ xor_sum
}

fn bench_aabb_optimized(d: &mut AabbData) -> u64 {
    let mut h0 = [0u32; 512];
    let mut h1 = [0u32; 512];
    for i in 0..AABB_N {
        let x = d.bx_min[i] as u32;
        let k = (x << 12) | (i as u32);
        d.sap_keys[i] = k;
        h0[(x & 511) as usize] += 1;
        h1[((x >> 9) & 511) as usize] += 1;
    }
    let mut s0 = 0u32;
    let mut s1 = 0u32;
    for b in 0..512 {
        let c0 = h0[b]; h0[b] = s0; s0 += c0;
        let c1 = h1[b]; h1[b] = s1; s1 += c1;
    }
    for i in 0..AABB_N {
        let k = d.sap_keys[i];
        let b = ((k >> 12) & 511) as usize;
        let pos = h0[b] as usize;
        h0[b] += 1;
        d.sap_tmp[pos] = k;
    }
    for i in 0..AABB_N {
        let k = d.sap_tmp[i];
        let b = ((k >> 21) & 511) as usize;
        let pos = h1[b] as usize;
        h1[b] += 1;
        d.sap_keys[pos] = k;
    }
    for i in 0..AABB_N {
        let id = (d.sap_keys[i] & 4095) as usize;
        d.s_xmin[i] = d.bx_min[id];
        d.s_xmax[i] = d.bx_max[id];
        d.s_ymin[i] = d.by_min[id];
        d.s_ymax[i] = d.by_max[id];
        d.s_id[i] = id as u32;
    }

    let mut count: u64 = 0;
    let mut xor_sum: u64 = 0;
    let sxmin = &d.s_xmin;
    let sxmax = &d.s_xmax;
    let symin = &d.s_ymin;
    let symax = &d.s_ymax;
    let sid = &d.s_id;
    for a in 0..AABB_N {
        let ax1 = sxmax[a];
        let ay0 = symin[a];
        let ay1 = symax[a];
        let id_a = sid[a];
        for b in (a + 1)..AABB_N {
            if sxmin[b] > ax1 {
                break;
            }
            if ay0 <= symax[b] && symin[b] <= ay1 {
                let id_b = sid[b];
                let (lo, hi) = if id_a < id_b { (id_a, id_b) } else { (id_b, id_a) };
                count += 1;
                xor_sum ^= splitmix64_mix(((lo as u64) << 16) | (hi as u64));
            }
        }
    }
    (count << 32) ^ xor_sum
}

// ============================================================================
// 3. 2D K-D Tree Exact Nearest-Neighbor Search (16,383 points, 16,384 queries)
// ============================================================================
const KD_N: usize = 16383;
const KD_Q: usize = 16384;
const KD_NONE: u32 = u32::MAX;

struct KdData {
    kd_x: Vec<i32>,
    kd_y: Vec<i32>,
    kd_left: Vec<u32>,
    kd_right: Vec<u32>,
    kd_axis: Vec<u8>,
    heap_xy: Vec<u64>,
    qx: Vec<i32>,
    qy: Vec<i32>,
}

fn kd_build_rec(
    buf: &mut [u64],
    lo: usize,
    hi: usize,
    depth: usize,
    heap_idx: usize,
    next_id: &mut u32,
    d: &mut KdData,
) -> u32 {
    let len = hi - lo;
    if len == 0 {
        return KD_NONE;
    }
    let axis = depth & 1;
    if axis == 1 {
        for p in &mut buf[lo..hi] {
            *p = p.rotate_left(32);
        }
    }
    buf[lo..hi].sort_unstable();
    if axis == 1 {
        for p in &mut buf[lo..hi] {
            *p = p.rotate_left(32);
        }
    }
    let mid = lo + (len >> 1);
    let p = buf[mid];
    let id = *next_id;
    *next_id += 1;
    let uid = id as usize;
    d.kd_x[uid] = (p >> 32) as i32;
    d.kd_y[uid] = (p & 0xFFFF_FFFF) as i32;
    d.kd_axis[uid] = axis as u8;
    d.heap_xy[heap_idx] = p;
    if len == 1 {
        d.kd_left[uid] = KD_NONE;
        d.kd_right[uid] = KD_NONE;
    } else {
        d.kd_left[uid] = kd_build_rec(buf, lo, mid, depth + 1, heap_idx * 2 + 1, next_id, d);
        d.kd_right[uid] = kd_build_rec(buf, mid + 1, hi, depth + 1, heap_idx * 2 + 2, next_id, d);
    }
    id
}

fn kd_init() -> KdData {
    let mut buf = vec![0u64; KD_N];
    let mut qx = vec![0i32; KD_Q];
    let mut qy = vec![0i32; KD_Q];
    let mut st: u64 = 0x33445566778899AA;
    for p in buf.iter_mut() {
        let r = splitmix64_next(&mut st);
        let x = r % 1_000_000;
        let y = (r >> 20) % 1_000_000;
        *p = (x << 32) | y;
    }
    for q in 0..KD_Q {
        let r = splitmix64_next(&mut st);
        qx[q] = (r % 1_000_000) as i32;
        qy[q] = ((r >> 20) % 1_000_000) as i32;
    }
    let mut d = KdData {
        kd_x: vec![0i32; KD_N],
        kd_y: vec![0i32; KD_N],
        kd_left: vec![KD_NONE; KD_N],
        kd_right: vec![KD_NONE; KD_N],
        kd_axis: vec![0u8; KD_N],
        heap_xy: vec![0u64; KD_N],
        qx,
        qy,
    };
    let mut next_id = 0u32;
    kd_build_rec(&mut buf, 0, KD_N, 0, 0, &mut next_id, &mut d);
    d
}

fn bench_kdtree_idiomatic(d: &KdData) -> u64 {
    let mut total: u64 = 0;
    let mut stack = [0u32; 64];
    for q in 0..KD_Q {
        let qx = d.qx[q] as i64;
        let qy = d.qy[q] as i64;
        let mut best: u64 = 0x7FFF_FFFF_FFFF_FFFF;
        let mut sp = 0usize;
        stack[sp] = 0;
        sp += 1;
        while sp > 0 {
            sp -= 1;
            let idx = stack[sp] as usize;
            let dx = qx - d.kd_x[idx] as i64;
            let dy = qy - d.kd_y[idx] as i64;
            let d2 = (dx * dx + dy * dy) as u64;
            if d2 < best {
                best = d2;
            }
            let left = d.kd_left[idx];
            let right = d.kd_right[idx];
            if left != KD_NONE {
                let diff = if d.kd_axis[idx] == 0 { dx } else { dy };
                let diff2 = (diff * diff) as u64;
                if diff >= 0 || diff2 < best {
                    stack[sp] = right;
                    sp += 1;
                }
                if diff <= 0 || diff2 < best {
                    stack[sp] = left;
                    sp += 1;
                }
            }
        }
        total = total.wrapping_add(best);
    }
    total
}

fn bench_kdtree_optimized(d: &KdData) -> u64 {
    let heap = d.heap_xy.as_ptr();
    let qx_arr = &d.qx;
    let qy_arr = &d.qy;
    let mut total: u64 = 0;
    let mut far_node = [0u32; 32];
    let mut far_d2 = [0u64; 32];

    unsafe {
        for q in 0..KD_Q {
            let qx = *qx_arr.get_unchecked(q) as i64;
            let qy = *qy_arr.get_unchecked(q) as i64;
            let mut best: u64 = 0x7FFF_FFFF_FFFF_FFFF;
            let mut sp = 0usize;
            let mut idx: u32 = 0;
            let mut axis: u32 = 0;
            loop {
                loop {
                    let p = *heap.add(idx as usize);
                    let dx = qx - (p >> 32) as i64;
                    let dy = qy - (p & 0xFFFF_FFFF) as i64;
                    let d2 = (dx * dx + dy * dy) as u64;
                    if d2 < best {
                        best = d2;
                    }
                    let left = (idx << 1) + 1;
                    if left >= KD_N as u32 {
                        break;
                    }
                    let diff = if axis == 0 { dx } else { dy };
                    let diff2 = (diff * diff) as u64;
                    let go_right = (diff > 0) as u32;
                    let near = left + go_right;
                    let far = left + (1 - go_right);
                    axis ^= 1;
                    if diff2 < best {
                        *far_node.get_unchecked_mut(sp) = (far << 1) | axis;
                        *far_d2.get_unchecked_mut(sp) = diff2;
                        sp += 1;
                    }
                    idx = near;
                }
                let mut found = false;
                while sp > 0 {
                    sp -= 1;
                    if *far_d2.get_unchecked(sp) < best {
                        let packed = *far_node.get_unchecked(sp);
                        idx = packed >> 1;
                        axis = packed & 1;
                        found = true;
                        break;
                    }
                }
                if !found {
                    break;
                }
            }
            total = total.wrapping_add(best);
        }
    }
    total
}

// ============================================================================
// 4. 2D Integer Edge-Function Triangle Rasterizer (256x256 u32, 1,024 triangles)
// ============================================================================
const FB_W: usize = 256;
const FB_H: usize = 256;
const FB_N: usize = FB_W * FB_H;
const TRI_N: usize = 1024;

struct TriData {
    x0: Vec<i32>,
    y0: Vec<i32>,
    x1: Vec<i32>,
    y1: Vec<i32>,
    x2: Vec<i32>,
    y2: Vec<i32>,
    col: Vec<u32>,
}

fn tri_init() -> TriData {
    let mut x0s = vec![0i32; TRI_N];
    let mut y0s = vec![0i32; TRI_N];
    let mut x1s = vec![0i32; TRI_N];
    let mut y1s = vec![0i32; TRI_N];
    let mut x2s = vec![0i32; TRI_N];
    let mut y2s = vec![0i32; TRI_N];
    let mut cols = vec![0u32; TRI_N];
    let mut st: u64 = 0x445566778899AABB;
    for t in 0..TRI_N {
        let r1 = splitmix64_next(&mut st);
        let r2 = splitmix64_next(&mut st);
        let r3 = splitmix64_next(&mut st);
        let cx = (r1 % 224) as i32 - 16;
        let cy = ((r1 >> 16) % 224) as i32 - 16;
        let x0 = cx + ((r1 >> 32) % 96) as i32;
        let y0 = cy + ((r1 >> 48) % 96) as i32;
        let mut x1 = cx + (r2 % 96) as i32;
        let mut y1 = cy + ((r2 >> 16) % 96) as i32;
        let mut x2 = cx + ((r2 >> 32) % 96) as i32;
        let mut y2 = cy + ((r2 >> 48) % 96) as i32;
        let area2 = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0);
        if area2 < 0 {
            std::mem::swap(&mut x1, &mut x2);
            std::mem::swap(&mut y1, &mut y2);
        } else if area2 == 0 {
            x1 = x0 + 17;
            y1 = y0 + 3;
            x2 = x0 + 5;
            y2 = y0 + 19;
        }
        x0s[t] = x0;
        y0s[t] = y0;
        x1s[t] = x1;
        y1s[t] = y1;
        x2s[t] = x2;
        y2s[t] = y2;
        cols[t] = (r3 as u32) | 1;
    }
    TriData {
        x0: x0s,
        y0: y0s,
        x1: x1s,
        y1: y1s,
        x2: x2s,
        y2: y2s,
        col: cols,
    }
}

#[inline(always)]
fn fb_checksum(fb: &[u32]) -> u64 {
    let mut sum: u64 = 0;
    let mut xh: u64 = 0;
    for (i, &pix) in fb.iter().enumerate() {
        let v = pix as u64;
        let idx = i as u64;
        sum = sum.wrapping_add(v.wrapping_mul(idx + 1));
        xh ^= v.wrapping_mul(0x9e3779b97f4a7c15 ^ idx);
    }
    sum ^ (xh << 1) ^ (xh >> 1)
}

fn bench_triangle_raster_idiomatic(tris: &TriData, fb: &mut [u32]) -> u64 {
    fb.fill(0);
    for t in 0..TRI_N {
        let (x0, y0) = (tris.x0[t], tris.y0[t]);
        let (x1, y1) = (tris.x1[t], tris.y1[t]);
        let (x2, y2) = (tris.x2[t], tris.y2[t]);
        let col = tris.col[t];

        let min_x = x0.min(x1).min(x2).max(0);
        let max_x = x0.max(x1).max(x2).min(FB_W as i32 - 1);
        let min_y = y0.min(y1).min(y2).max(0);
        let max_y = y0.max(y1).max(y2).min(FB_H as i32 - 1);
        if min_x > max_x || min_y > max_y {
            continue;
        }
        for py in min_y..=max_y {
            let row = (py as usize) * FB_W;
            for px in min_x..=max_x {
                let e0 = (x1 - x0) * (py - y0) - (y1 - y0) * (px - x0);
                let e1 = (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1);
                let e2 = (x0 - x2) * (py - y2) - (y0 - y2) * (px - x2);
                if (e0 | e1 | e2) >= 0 {
                    fb[row + px as usize] ^= col;
                }
            }
        }
    }
    fb_checksum(fb)
}

#[cfg(target_arch = "x86_64")]
fn bench_triangle_raster_optimized(tris: &TriData, fb: &mut [u32]) -> u64 {
    use std::arch::x86_64::*;

    fb.fill(0);
    unsafe {
        let fb_ptr = fb.as_mut_ptr();
        let v_lanes = _mm256_setr_epi32(0, 1, 2, 3, 4, 5, 6, 7);
        let v_neg1 = _mm256_set1_epi32(-1);

        for t in 0..TRI_N {
            let (x0, y0) = (*tris.x0.get_unchecked(t), *tris.y0.get_unchecked(t));
            let (x1, y1) = (*tris.x1.get_unchecked(t), *tris.y1.get_unchecked(t));
            let (x2, y2) = (*tris.x2.get_unchecked(t), *tris.y2.get_unchecked(t));
            let col = *tris.col.get_unchecked(t);

            let min_x = x0.min(x1).min(x2).max(0);
            let max_x = x0.max(x1).max(x2).min(FB_W as i32 - 1);
            let min_y = y0.min(y1).min(y2).max(0);
            let max_y = y0.max(y1).max(y2).min(FB_H as i32 - 1);
            if min_x > max_x || min_y > max_y {
                continue;
            }

            let (dx0, dy0) = (y0 - y1, x1 - x0);
            let (dx1, dy1) = (y1 - y2, x2 - x1);
            let (dx2, dy2) = (y2 - y0, x0 - x2);

            let mut row_e0 = dy0 * (min_y - y0) + dx0 * (min_x - x0);
            let mut row_e1 = dy1 * (min_y - y1) + dx1 * (min_x - x1);
            let mut row_e2 = dy2 * (min_y - y2) + dx2 * (min_x - x2);

            let v_init0 = _mm256_mullo_epi32(_mm256_set1_epi32(dx0), v_lanes);
            let v_init1 = _mm256_mullo_epi32(_mm256_set1_epi32(dx1), v_lanes);
            let v_init2 = _mm256_mullo_epi32(_mm256_set1_epi32(dx2), v_lanes);
            let v_step0 = _mm256_set1_epi32(dx0 * 8);
            let v_step1 = _mm256_set1_epi32(dx1 * 8);
            let v_step2 = _mm256_set1_epi32(dx2 * 8);
            let v_col = _mm256_set1_epi32(col as i32);

            for py in min_y..=max_y {
                let row_ptr = fb_ptr.add((py as usize) << 8);
                let mut ve0 = _mm256_add_epi32(_mm256_set1_epi32(row_e0), v_init0);
                let mut ve1 = _mm256_add_epi32(_mm256_set1_epi32(row_e1), v_init1);
                let mut ve2 = _mm256_add_epi32(_mm256_set1_epi32(row_e2), v_init2);
                let mut px = min_x;
                while px + 7 <= max_x {
                    let vor = _mm256_or_si256(_mm256_or_si256(ve0, ve1), ve2);
                    let mask = _mm256_cmpgt_epi32(vor, v_neg1);
                    let p = row_ptr.add(px as usize) as *mut __m256i;
                    let cur = _mm256_loadu_si256(p);
                    let upd = _mm256_xor_si256(cur, _mm256_and_si256(mask, v_col));
                    _mm256_storeu_si256(p, upd);
                    ve0 = _mm256_add_epi32(ve0, v_step0);
                    ve1 = _mm256_add_epi32(ve1, v_step1);
                    ve2 = _mm256_add_epi32(ve2, v_step2);
                    px += 8;
                }
                if px <= max_x {
                    let mut e0 = _mm256_cvtsi256_si32(ve0);
                    let mut e1 = _mm256_cvtsi256_si32(ve1);
                    let mut e2 = _mm256_cvtsi256_si32(ve2);
                    while px <= max_x {
                        if (e0 | e1 | e2) >= 0 {
                            *row_ptr.add(px as usize) ^= col;
                        }
                        e0 += dx0;
                        e1 += dx1;
                        e2 += dx2;
                        px += 1;
                    }
                }
                row_e0 += dy0;
                row_e1 += dy1;
                row_e2 += dy2;
            }
        }
    }
    fb_checksum(fb)
}

#[cfg(target_arch = "aarch64")]
fn bench_triangle_raster_optimized(tris: &TriData, fb: &mut [u32]) -> u64 {
    use std::arch::aarch64::*;

    fb.fill(0);
    unsafe {
        let fb_ptr = fb.as_mut_ptr();
        let lanes_arr: [i32; 4] = [0, 1, 2, 3];
        let v_lanes = vld1q_s32(lanes_arr.as_ptr());

        for t in 0..TRI_N {
            let (x0, y0) = (*tris.x0.get_unchecked(t), *tris.y0.get_unchecked(t));
            let (x1, y1) = (*tris.x1.get_unchecked(t), *tris.y1.get_unchecked(t));
            let (x2, y2) = (*tris.x2.get_unchecked(t), *tris.y2.get_unchecked(t));
            let col = *tris.col.get_unchecked(t);

            let min_x = x0.min(x1).min(x2).max(0);
            let max_x = x0.max(x1).max(x2).min(FB_W as i32 - 1);
            let min_y = y0.min(y1).min(y2).max(0);
            let max_y = y0.max(y1).max(y2).min(FB_H as i32 - 1);
            if min_x > max_x || min_y > max_y {
                continue;
            }

            let (dx0, dy0) = (y0 - y1, x1 - x0);
            let (dx1, dy1) = (y1 - y2, x2 - x1);
            let (dx2, dy2) = (y2 - y0, x0 - x2);

            let mut row_e0 = dy0 * (min_y - y0) + dx0 * (min_x - x0);
            let mut row_e1 = dy1 * (min_y - y1) + dx1 * (min_x - x1);
            let mut row_e2 = dy2 * (min_y - y2) + dx2 * (min_x - x2);

            let v_init0 = vmulq_s32(vdupq_n_s32(dx0), v_lanes);
            let v_init1 = vmulq_s32(vdupq_n_s32(dx1), v_lanes);
            let v_init2 = vmulq_s32(vdupq_n_s32(dx2), v_lanes);
            let v_step0_4 = vdupq_n_s32(dx0 * 4);
            let v_step1_4 = vdupq_n_s32(dx1 * 4);
            let v_step2_4 = vdupq_n_s32(dx2 * 4);
            let v_step0_8 = vdupq_n_s32(dx0 * 8);
            let v_step1_8 = vdupq_n_s32(dx1 * 8);
            let v_step2_8 = vdupq_n_s32(dx2 * 8);
            let v_col = vdupq_n_u32(col);

            for py in min_y..=max_y {
                let row_ptr = fb_ptr.add((py as usize) << 8);
                let mut ve0a = vaddq_s32(vdupq_n_s32(row_e0), v_init0);
                let mut ve1a = vaddq_s32(vdupq_n_s32(row_e1), v_init1);
                let mut ve2a = vaddq_s32(vdupq_n_s32(row_e2), v_init2);
                let mut ve0b = vaddq_s32(ve0a, v_step0_4);
                let mut ve1b = vaddq_s32(ve1a, v_step1_4);
                let mut ve2b = vaddq_s32(ve2a, v_step2_4);
                let mut px = min_x;
                while px + 7 <= max_x {
                    let vora = vorrq_s32(vorrq_s32(ve0a, ve1a), ve2a);
                    let vorb = vorrq_s32(vorrq_s32(ve0b, ve1b), ve2b);
                    let maska = vcgezq_s32(vora);
                    let maskb = vcgezq_s32(vorb);
                    let pa = row_ptr.add(px as usize);
                    let pb = pa.add(4);
                    let cura = vld1q_u32(pa);
                    let curb = vld1q_u32(pb);
                    vst1q_u32(pa, veorq_u32(cura, vandq_u32(maska, v_col)));
                    vst1q_u32(pb, veorq_u32(curb, vandq_u32(maskb, v_col)));
                    ve0a = vaddq_s32(ve0a, v_step0_8);
                    ve1a = vaddq_s32(ve1a, v_step1_8);
                    ve2a = vaddq_s32(ve2a, v_step2_8);
                    ve0b = vaddq_s32(ve0b, v_step0_8);
                    ve1b = vaddq_s32(ve1b, v_step1_8);
                    ve2b = vaddq_s32(ve2b, v_step2_8);
                    px += 8;
                }
                if px + 3 <= max_x {
                    let vora = vorrq_s32(vorrq_s32(ve0a, ve1a), ve2a);
                    let maska = vcgezq_s32(vora);
                    let pa = row_ptr.add(px as usize);
                    let cura = vld1q_u32(pa);
                    vst1q_u32(pa, veorq_u32(cura, vandq_u32(maska, v_col)));
                    ve0a = ve0b;
                    ve1a = ve1b;
                    ve2a = ve2b;
                    px += 4;
                }
                if px <= max_x {
                    let mut e0 = vgetq_lane_s32(ve0a, 0);
                    let mut e1 = vgetq_lane_s32(ve1a, 0);
                    let mut e2 = vgetq_lane_s32(ve2a, 0);
                    while px <= max_x {
                        if (e0 | e1 | e2) >= 0 {
                            *row_ptr.add(px as usize) ^= col;
                        }
                        e0 += dx0;
                        e1 += dx1;
                        e2 += dx2;
                        px += 1;
                    }
                }
                row_e0 += dy0;
                row_e1 += dy1;
                row_e2 += dy2;
            }
        }
    }
    fb_checksum(fb)
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_triangle_raster_optimized(tris: &TriData, fb: &mut [u32]) -> u64 {
    bench_triangle_raster_idiomatic(tris, fb)
}

fn main() {
    let ch_pts = ch_init();
    let mut ch_work = vec![0u64; CH_N];
    let mut ch_tmp = vec![0u64; CH_N];
    let mut ch_hull = vec![0u64; CH_N * 2];

    let mut aabb = aabb_init();
    let kd = kd_init();
    let tris = tri_init();
    let mut fb = vec![0u32; FB_N];

    bench_run(
        "convex_hull",
        "idiomatic",
        || bench_convex_hull_idiomatic(&ch_pts, &mut ch_work, &mut ch_hull),
        15_000_000,
        15,
    );
    bench_run(
        "convex_hull",
        "optimized",
        || bench_convex_hull_optimized(&ch_pts, &mut ch_work, &mut ch_tmp, &mut ch_hull),
        15_000_000,
        15,
    );
    bench_run(
        "aabb_broadphase",
        "idiomatic",
        || bench_aabb_idiomatic(&aabb),
        15_000_000,
        15,
    );
    bench_run(
        "aabb_broadphase",
        "optimized",
        || bench_aabb_optimized(&mut aabb),
        15_000_000,
        15,
    );
    bench_run(
        "kdtree_nn",
        "idiomatic",
        || bench_kdtree_idiomatic(&kd),
        15_000_000,
        15,
    );
    bench_run(
        "kdtree_nn",
        "optimized",
        || bench_kdtree_optimized(&kd),
        15_000_000,
        15,
    );
    bench_run(
        "triangle_raster",
        "idiomatic",
        || bench_triangle_raster_idiomatic(&tris, &mut fb),
        15_000_000,
        15,
    );
    bench_run(
        "triangle_raster",
        "optimized",
        || bench_triangle_raster_optimized(&tris, &mut fb),
        15_000_000,
        15,
    );
}
