import std;
import os;
import bench_common;

checkfree inline fn splitmix64_mix(z_in: u64) -> u64 {
    var z = (z_in ^ (z_in >> 30)) * 13787848793156543929;
    z = (z ^ (z >> 27)) * 10723151780598845931;
    return z ^ (z >> 31);
}

// ============================================================================
// 1. 2D Convex Hull — Andrew's Monotone Chain (65,536 points)
// ============================================================================
let CH_N = 65536;

fn ch_init(pts: u64[>..]&) {
    pts.resize(CH_N, 0);
    var st: u64 = 0x1122334455667788;
    for i in CH_N {
        let r = splitmix64_next(st);
        let x = r % 1000000;
        let y = (r >> 20) % 1000000;
        pts[i] = (x << 32) | y;
    }
}

checkfree inline fn ch_cross(a: u64, b: u64, c: u64) -> i64 {
    let ax = (a >> 32) as! i64;
    let ay = (a & 4294967295) as! i64;
    let bx = (b >> 32) as! i64;
    let by = (b & 4294967295) as! i64;
    let cx = (c >> 32) as! i64;
    let cy = (c & 4294967295) as! i64;
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
}

fn ch_monotone_chain(sorted: const u64[:], m: i64, hull: u64[:]) -> u64 {
    var k: i64 = 0;
    for i in m {
        let p = sorted[i];
        if k > 0 && hull[k - 1] == p { continue; }
        while k >= 2 && ch_cross(hull[k - 2], hull[k - 1], p) <= 0 {
            k -= 1;
        }
        hull[k] = p;
        k += 1;
    }
    let t = k + 1;
    var idx = m;
    while idx > 0 {
        idx -= 1;
        let p = sorted[idx];
        if k > 0 && hull[k - 1] == p { continue; }
        while k >= t && ch_cross(hull[k - 2], hull[k - 1], p) <= 0 {
            k -= 1;
        }
        hull[k] = p;
        k += 1;
    }
    if k > 1 { k -= 1; }
    var h: u64 = 14695981039346656037;
    for i in k {
        h = (h ^ hull[i]) * 1099511628211;
    }
    return ((k as! u64) << 40) ^ h;
}

fn ch_radix_pass(src: const u64[:], dst: u64[:], n: i64, cnt: u32[256]&, shift: u64) -> bool {
    var sum: u32 = 0;
    let nu = n as! u32;
    for b in 256 {
        let c = cnt[b];
        if c == nu { return false; }
        cnt[b] = sum;
        sum += c;
    }
    for i in n {
        let v = src[i];
        let b = ((v >> shift) & 255) as i64;
        let pos = cnt[b] as i64;
        cnt[b] = (pos + 1) as! u32;
        dst[pos] = v;
    }
    return true;
}

fn radix_sort_pts(work: u64[:], tmp: u64[:], n: i64) {
    if n <= 32 {
        for i in 1..n {
            let key = work[i];
            var j = i;
            while j > 0 && work[j - 1] > key {
                work[j] = work[j - 1];
                j -= 1;
            }
            work[j] = key;
        }
        return;
    }
    var h0: u32[256] = [0; 256];
    var h1: u32[256] = [0; 256];
    var h2: u32[256] = [0; 256];
    var h3: u32[256] = [0; 256];
    var h4: u32[256] = [0; 256];
    var h5: u32[256] = [0; 256];
    for i in n {
        let v = work[i];
        h0[(v & 255) as i64] += 1;
        h1[((v >> 8) & 255) as i64] += 1;
        h2[((v >> 16) & 255) as i64] += 1;
        h3[((v >> 32) & 255) as i64] += 1;
        h4[((v >> 40) & 255) as i64] += 1;
        h5[((v >> 48) & 255) as i64] += 1;
    }
    var in_work = true;
    if in_work { if ch_radix_pass(work, tmp, n, h0, 0) { in_work = false; } }
    else { if ch_radix_pass(tmp, work, n, h0, 0) { in_work = true; } }

    if in_work { if ch_radix_pass(work, tmp, n, h1, 8) { in_work = false; } }
    else { if ch_radix_pass(tmp, work, n, h1, 8) { in_work = true; } }

    if in_work { if ch_radix_pass(work, tmp, n, h2, 16) { in_work = false; } }
    else { if ch_radix_pass(tmp, work, n, h2, 16) { in_work = true; } }

    if in_work { if ch_radix_pass(work, tmp, n, h3, 32) { in_work = false; } }
    else { if ch_radix_pass(tmp, work, n, h3, 32) { in_work = true; } }

    if in_work { if ch_radix_pass(work, tmp, n, h4, 40) { in_work = false; } }
    else { if ch_radix_pass(tmp, work, n, h4, 40) { in_work = true; } }

    if in_work { if ch_radix_pass(work, tmp, n, h5, 48) { in_work = false; } }
    else { if ch_radix_pass(tmp, work, n, h5, 48) { in_work = true; } }

    if !in_work {
        for i in n { work[i] = tmp[i]; }
    }
}

fn bench_convex_hull_idiomatic(pts: const u64[:], work: u64[:], hull: u64[:]) -> u64 {
    for i in CH_N { work[i] = pts[i]; }
    sort(work);
    return ch_monotone_chain(work, CH_N, hull);
}

checkfree fn ch_akl_filter(pts: const u64[:], work: u64[:]) -> i64 {
    if pts.len < CH_N || work.len < CH_N { return 0; }
    var p0 = pts[0];
    var p1 = p0;
    var p2 = p0;
    var p3 = p0;
    let x_init = (p0 >> 32) as! i64;
    let y_init = (p0 & 4294967295) as! i64;
    var min_sum = x_init + y_init;
    var max_sum = min_sum;
    var min_diff = x_init - y_init;
    var max_diff = min_diff;

    for i in 1..CH_N {
        let p = pts[i];
        let x = (p >> 32) as! i64;
        let y = (p & 4294967295) as! i64;
        let s = x + y;
        let d = x - y;
        if s < min_sum { min_sum = s; p0 = p; }
        if d > max_diff { max_diff = d; p1 = p; }
        if s > max_sum { max_sum = s; p2 = p; }
        if d < min_diff { min_diff = d; p3 = p; }
    }

    let x0 = (p0 >> 32) as! i64; let y0 = (p0 & 4294967295) as! i64;
    let x1 = (p1 >> 32) as! i64; let y1 = (p1 & 4294967295) as! i64;
    let x2 = (p2 >> 32) as! i64; let y2 = (p2 & 4294967295) as! i64;
    let x3 = (p3 >> 32) as! i64; let y3 = (p3 & 4294967295) as! i64;

    let dx0 = x1 - x0; let dy0 = y1 - y0; let k0 = dy0 * x0 - dx0 * y0 - 1;
    let dx1 = x2 - x1; let dy1 = y2 - y1; let k1 = dy1 * x1 - dx1 * y1 - 1;
    let dx2 = x3 - x2; let dy2 = y3 - y2; let k2 = dy2 * x2 - dx2 * y2 - 1;
    let dx3 = x0 - x3; let dy3 = y0 - y3; let k3 = dy3 * x3 - dx3 * y3 - 1;

    var surv: i64 = 0;
    for i in CH_N {
        let p = pts[i];
        let x = (p >> 32) as! i64;
        let y = (p & 4294967295) as! i64;
        let e0 = dx0 * y - dy0 * x + k0;
        let e1 = dx1 * y - dy1 * x + k1;
        let e2 = dx2 * y - dy2 * x + k2;
        let e3 = dx3 * y - dy3 * x + k3;
        if (e0 | e1 | e2 | e3) < 0 {
            if surv < CH_N {
                work[surv] = p;
                surv += 1;
            }
        }
    }
    return surv;
}

fn bench_convex_hull_optimized(pts: const u64[:], work: u64[:], tmp: u64[:], hull: u64[:]) -> u64 {
    let surv = ch_akl_filter(pts, work);
    radix_sort_pts(work, tmp, surv);
    return ch_monotone_chain(work, surv, hull);
}

// ============================================================================
// 2. 2D AABB Collision Broadphase (2,048 boxes)
// ============================================================================
let AABB_N = 2048;

fn aabb_init(bx_min: i32[>..]&, bx_max: i32[>..]&, by_min: i32[>..]&, by_max: i32[>..]&) {
    bx_min.resize(AABB_N, 0);
    bx_max.resize(AABB_N, 0);
    by_min.resize(AABB_N, 0);
    by_max.resize(AABB_N, 0);
    var st: u64 = 0x2233445566778899;
    for i in AABB_N {
        let r1 = splitmix64_next(st);
        let r2 = splitmix64_next(st);
        let x0 = (r1 % 100000) as! i32;
        let y0 = ((r1 >> 20) % 100000) as! i32;
        let w = (10 + (r2 % 591)) as! i32;
        let h = (10 + ((r2 >> 16) % 591)) as! i32;
        bx_min[i] = x0;
        bx_max[i] = x0 + w;
        by_min[i] = y0;
        by_max[i] = y0 + h;
    }
}

fn bench_aabb_idiomatic(
    bx_min: const i32[:], bx_max: const i32[:],
    by_min: const i32[:], by_max: const i32[:]
) -> u64 {
    var count: u64 = 0;
    var xor_sum: u64 = 0;
    for i in AABB_N {
        let ax0 = bx_min[i];
        let ax1 = bx_max[i];
        let ay0 = by_min[i];
        let ay1 = by_max[i];
        for j in (i + 1)..AABB_N {
            if ax0 <= bx_max[j] && bx_min[j] <= ax1 &&
               ay0 <= by_max[j] && by_min[j] <= ay1 {
                count += 1;
                let key = ((i as! u64) << 16) | (j as! u64);
                xor_sum ^= splitmix64_mix(key);
            }
        }
    }
    return (count << 32) ^ xor_sum;
}

checkfree fn aabb_sweep(
    sxmin: const i32[:], sxmax: const i32[:],
    symin: const i32[:], symax: const i32[:], sid: const u32[:]
) -> u64 {
    if sxmin.len < AABB_N || sxmax.len < AABB_N || symin.len < AABB_N || symax.len < AABB_N || sid.len < AABB_N {
        return 0;
    }
    var count: u64 = 0;
    var xor_sum: u64 = 0;
    for a in AABB_N {
        let ax1 = sxmax[a];
        let ay0 = symin[a];
        let ay1 = symax[a];
        let id_a = sid[a];
        for b in (a + 1)..AABB_N {
            if sxmin[b] > ax1 { break; }
            if ay0 <= symax[b] && symin[b] <= ay1 {
                let id_b = sid[b];
                let lo = if id_a < id_b { id_a } else { id_b };
                let hi = if id_a < id_b { id_b } else { id_a };
                count += 1;
                xor_sum ^= splitmix64_mix(((lo as u64) << 16) | hi);
            }
        }
    }
    return (count << 32) ^ xor_sum;
}

fn bench_aabb_optimized(
    bx_min: const i32[:], bx_max: const i32[:],
    by_min: const i32[:], by_max: const i32[:],
    keys: u32[:], tmp: u32[:],
    sxmin: i32[:], sxmax: i32[:], symin: i32[:], symax: i32[:], sid: u32[:]
) -> u64 {
    var h0: u32[512] = [0; 512];
    var h1: u32[512] = [0; 512];
    for i in AABB_N {
        let x = bx_min[i] as! u32;
        let k = (x << 12) | (i as! u32);
        keys[i] = k;
        h0[(x & 511) as i64] += 1;
        h1[((x >> 9) & 511) as i64] += 1;
    }
    var s0: u32 = 0;
    var s1: u32 = 0;
    for b in 512 {
        let c0 = h0[b]; h0[b] = s0; s0 += c0;
        let c1 = h1[b]; h1[b] = s1; s1 += c1;
    }
    for i in AABB_N {
        let k = keys[i];
        let b = ((k >> 12) & 511) as i64;
        let pos = h0[b] as i64;
        h0[b] = (pos + 1) as! u32;
        tmp[pos] = k;
    }
    for i in AABB_N {
        let k = tmp[i];
        let b = ((k >> 21) & 511) as i64;
        let pos = h1[b] as i64;
        h1[b] = (pos + 1) as! u32;
        keys[pos] = k;
    }
    for i in AABB_N {
        let id = (keys[i] & 4095) as i64;
        sxmin[i] = bx_min[id];
        sxmax[i] = bx_max[id];
        symin[i] = by_min[id];
        symax[i] = by_max[id];
        sid[i] = id as! u32;
    }
    return aabb_sweep(sxmin, sxmax, symin, symax, sid);
}

// ============================================================================
// 3. 2D K-D Tree Exact Nearest-Neighbor Search (16,383 points, 16,384 queries)
// ============================================================================
let KD_N = 16383;
let KD_Q = 16384;
let KD_NONE: u32 = 4294967295;

recursive fn kd_build_rec(
    buf: u64[:], lo: i64, hi: i64, depth: i64, heap_idx: i64, next_id: u32&,
    kd_x: i32[:], kd_y: i32[:], kd_left: u32[:], kd_right: u32[:], kd_axis: u8[:],
    heap_xy: u64[:]
) -> u32 {
    let len = hi - lo;
    if len == 0 { return KD_NONE; }
    let axis = depth & 1;
    if axis == 1 {
        for i in lo..hi {
            let p = buf[i];
            buf[i] = (p >> 32) | (p << 32);
        }
    }
    sort(buf[lo..hi]);
    if axis == 1 {
        for i in lo..hi {
            let p = buf[i];
            buf[i] = (p >> 32) | (p << 32);
        }
    }
    let mid = lo + (len >> 1);
    let p = buf[mid];
    let id = next_id;
    next_id += 1;
    let uid = id as i64;
    kd_x[uid] = (p >> 32) as! i32;
    kd_y[uid] = (p & 4294967295) as! i32;
    kd_axis[uid] = axis as! u8;
    heap_xy[heap_idx] = p;
    if len == 1 {
        kd_left[uid] = KD_NONE;
        kd_right[uid] = KD_NONE;
    } else {
        kd_left[uid] = kd_build_rec(buf, lo, mid, depth + 1, heap_idx * 2 + 1, next_id,
                                    kd_x, kd_y, kd_left, kd_right, kd_axis, heap_xy);
        kd_right[uid] = kd_build_rec(buf, mid + 1, hi, depth + 1, heap_idx * 2 + 2, next_id,
                                     kd_x, kd_y, kd_left, kd_right, kd_axis, heap_xy);
    }
    return id;
}

fn kd_init(
    kd_x: i32[>..]&, kd_y: i32[>..]&, kd_left: u32[>..]&, kd_right: u32[>..]&,
    kd_axis: u8[>..]&, heap_xy: u64[>..]&, qx: i32[>..]&, qy: i32[>..]&
) {
    var buf: u64[>..] = [];
    buf.resize(KD_N, 0);
    kd_x.resize(KD_N, 0);
    kd_y.resize(KD_N, 0);
    kd_left.resize(KD_N, KD_NONE);
    kd_right.resize(KD_N, KD_NONE);
    kd_axis.resize(KD_N, 0);
    heap_xy.resize(KD_N + 1, 0);
    qx.resize(KD_Q, 0);
    qy.resize(KD_Q, 0);

    var st: u64 = 0x33445566778899AA;
    for i in KD_N {
        let r = splitmix64_next(st);
        let x = r % 1000000;
        let y = (r >> 20) % 1000000;
        buf[i] = (x << 32) | y;
    }
    for q in KD_Q {
        let r = splitmix64_next(st);
        qx[q] = (r % 1000000) as! i32;
        qy[q] = ((r >> 20) % 1000000) as! i32;
    }
    var next_id: u32 = 0;
    kd_build_rec(buf, 0, KD_N, 0, 0, next_id, kd_x, kd_y, kd_left, kd_right, kd_axis, heap_xy);
}

fn bench_kdtree_idiomatic(
    kd_x: const i32[:], kd_y: const i32[:],
    kd_left: const u32[:], kd_right: const u32[:], kd_axis: const u8[:],
    qx_arr: const i32[:], qy_arr: const i32[:]
) -> u64 {
    var total: u64 = 0;
    var stack: u32[64] = [0; 64];
    for q in KD_Q {
        let qx = qx_arr[q] as i64;
        let qy = qy_arr[q] as i64;
        var best: u64 = 9223372036854775807;
        var sp: i64 = 0;
        stack[sp] = 0;
        sp += 1;
        while sp > 0 {
            sp -= 1;
            let idx = stack[sp] as i64;
            let dx = qx - kd_x[idx];
            let dy = qy - kd_y[idx];
            let d2 = (dx * dx + dy * dy) as! u64;
            if d2 < best { best = d2; }
            let left = kd_left[idx];
            let right = kd_right[idx];
            if left != KD_NONE {
                let diff = if kd_axis[idx] == 0 { dx } else { dy };
                let diff2 = (diff * diff) as! u64;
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
        total += best;
    }
    return total;
}

checkfree fn bench_kdtree_optimized(
    heap: const u64[:], qx_arr: const i32[:], qy_arr: const i32[:]
) -> u64 {
    if heap.len < 16384 || qx_arr.len < KD_Q || qy_arr.len < KD_Q { return 0; }
    var total: u64 = 0;
    var far_node: u32[32] = [0; 32];
    var far_d2: u64[32] = [0; 32];
    for q in KD_Q {
        let qx = qx_arr[q] as i64;
        let qy = qy_arr[q] as i64;
        var best: u64 = 9223372036854775807;
        var sp: i64 = 0;
        var idx: u32 = 0;
        var axis: u32 = 0;
        while true {
            while true {
                let p = heap[(idx & 16383) as i64];
                let dx = qx - ((p >> 32) as! i64);
                let dy = qy - ((p & 4294967295) as! i64);
                let d2 = (dx * dx + dy * dy) as! u64;
                if d2 < best { best = d2; }
                let left = (idx << 1) + 1;
                if left >= 16383 { break; }
                let diff = if axis == 0 { dx } else { dy };
                let diff2 = (diff * diff) as! u64;
                let go_right: u32 = if diff > 0 { 1 } else { 0 };
                let near = left + go_right;
                let far = left + (1 - go_right);
                axis ^= 1;
                if diff2 < best {
                    far_node[sp & 31] = (far << 1) | axis;
                    far_d2[sp & 31] = diff2;
                    sp += 1;
                }
                idx = near;
            }
            var found = false;
            while sp > 0 {
                sp -= 1;
                if far_d2[sp & 31] < best {
                    let packed = far_node[sp & 31];
                    idx = packed >> 1;
                    axis = packed & 1;
                    found = true;
                    break;
                }
            }
            if !found { break; }
        }
        total += best;
    }
    return total;
}

// ============================================================================
// 4. 2D Integer Edge-Function Triangle Rasterizer (256x256 u32, 1,024 triangles)
// ============================================================================
let FB_W = 256;
let FB_H = 256;
let FB_N = 65536;
let TRI_N = 1024;

fn tri_init(
    tx0: i32[>..]&, ty0: i32[>..]&,
    tx1: i32[>..]&, ty1: i32[>..]&,
    tx2: i32[>..]&, ty2: i32[>..]&,
    tcol: u32[>..]&
) {
    tx0.resize(TRI_N, 0); ty0.resize(TRI_N, 0);
    tx1.resize(TRI_N, 0); ty1.resize(TRI_N, 0);
    tx2.resize(TRI_N, 0); ty2.resize(TRI_N, 0);
    tcol.resize(TRI_N, 0);
    var st: u64 = 0x445566778899AABB;
    for t in TRI_N {
        let r1 = splitmix64_next(st);
        let r2 = splitmix64_next(st);
        let r3 = splitmix64_next(st);
        let cx = ((r1 % 224) as! i32) - 16;
        let cy = (((r1 >> 16) % 224) as! i32) - 16;
        let x0 = cx + (((r1 >> 32) % 96) as! i32);
        let y0 = cy + (((r1 >> 48) % 96) as! i32);
        var x1 = cx + ((r2 % 96) as! i32);
        var y1 = cy + (((r2 >> 16) % 96) as! i32);
        var x2 = cx + (((r2 >> 32) % 96) as! i32);
        var y2 = cy + (((r2 >> 48) % 96) as! i32);
        let area2 = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0);
        if area2 < 0 {
            let tx = x1; x1 = x2; x2 = tx;
            let ty = y1; y1 = y2; y2 = ty;
        } else if area2 == 0 {
            x1 = x0 + 17; y1 = y0 + 3;
            x2 = x0 + 5;  y2 = y0 + 19;
        }
        tx0[t] = x0; ty0[t] = y0;
        tx1[t] = x1; ty1[t] = y1;
        tx2[t] = x2; ty2[t] = y2;
        tcol[t] = (r3 as! u32) | 1;
    }
}

checkfree fn fb_checksum(fb: const u32[:]) -> u64 {
    if fb.len < FB_N { return 0; }
    var sum: u64 = 0;
    var xh: u64 = 0;
    for i in FB_N {
        let v = fb[i] as u64;
        let idx = i as! u64;
        sum += v * (idx + 1);
        xh ^= v * (11400714819323198485 ^ idx);
    }
    return sum ^ (xh << 1) ^ (xh >> 1);
}

fn bench_triangle_raster_idiomatic(
    tx0: const i32[:], ty0: const i32[:],
    tx1: const i32[:], ty1: const i32[:],
    tx2: const i32[:], ty2: const i32[:],
    tcol: const u32[:], fb: u32[:]
) -> u64 {
    for i in FB_N { fb[i] = 0; }
    for t in TRI_N {
        let x0 = tx0[t]; let y0 = ty0[t];
        let x1 = tx1[t]; let y1 = ty1[t];
        let x2 = tx2[t]; let y2 = ty2[t];
        let col = tcol[t];

        var min_x = if x0 < x1 { x0 } else { x1 };
        if x2 < min_x { min_x = x2; }
        var max_x = if x0 > x1 { x0 } else { x1 };
        if x2 > max_x { max_x = x2; }
        var min_y = if y0 < y1 { y0 } else { y1 };
        if y2 < min_y { min_y = y2; }
        var max_y = if y0 > y1 { y0 } else { y1 };
        if y2 > max_y { max_y = y2; }

        if min_x < 0 { min_x = 0; }
        if min_y < 0 { min_y = 0; }
        if max_x >= 256 { max_x = 255; }
        if max_y >= 256 { max_y = 255; }
        if min_x > max_x || min_y > max_y { continue; }

        var py = min_y;
        while py <= max_y {
            let row = (py as i64) * 256;
            var px = min_x;
            while px <= max_x {
                let e0 = (x1 - x0) * (py - y0) - (y1 - y0) * (px - x0);
                let e1 = (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1);
                let e2 = (x0 - x2) * (py - y2) - (y0 - y2) * (px - x2);
                if (e0 | e1 | e2) >= 0 {
                    fb[row + px] ^= col;
                }
                px += 1;
            }
            py += 1;
        }
    }
    return fb_checksum(fb);
}

checkfree simd fn raster_span_opt(
    dst: u32[:], e0_in: i32, e1_in: i32, e2_in: i32,
    dx0: i32, dx1: i32, dx2: i32, col: u32
) {
    let n = dst.len;
    var e0 = e0_in;
    var e1 = e1_in;
    var e2 = e2_in;
    let dx0_2 = dx0 + dx0;
    let dx0_3 = dx0_2 + dx0;
    let dx0_4 = dx0_2 + dx0_2;
    let dx1_2 = dx1 + dx1;
    let dx1_3 = dx1_2 + dx1;
    let dx1_4 = dx1_2 + dx1_2;
    let dx2_2 = dx2 + dx2;
    let dx2_3 = dx2_2 + dx2;
    let dx2_4 = dx2_2 + dx2_2;
    var k: i64 = 0;
    while k + 3 < n {
        let m0: u32 = if (e0 | e1 | e2) >= 0 { col } else { 0 };
        let m1: u32 = if ((e0 + dx0) | (e1 + dx1) | (e2 + dx2)) >= 0 { col } else { 0 };
        let m2: u32 = if ((e0 + dx0_2) | (e1 + dx1_2) | (e2 + dx2_2)) >= 0 { col } else { 0 };
        let m3: u32 = if ((e0 + dx0_3) | (e1 + dx1_3) | (e2 + dx2_3)) >= 0 { col } else { 0 };
        dst[k] ^= m0;
        dst[k + 1] ^= m1;
        dst[k + 2] ^= m2;
        dst[k + 3] ^= m3;
        e0 += dx0_4;
        e1 += dx1_4;
        e2 += dx2_4;
        k += 4;
    }
    while k < n {
        let m: u32 = if (e0 | e1 | e2) >= 0 { col } else { 0 };
        dst[k] ^= m;
        e0 += dx0;
        e1 += dx1;
        e2 += dx2;
        k += 1;
    }
}

fn bench_triangle_raster_optimized(
    tx0: const i32[:], ty0: const i32[:],
    tx1: const i32[:], ty1: const i32[:],
    tx2: const i32[:], ty2: const i32[:],
    tcol: const u32[:], fb: u32[:]
) -> u64 {
    if tx0.len < TRI_N || ty0.len < TRI_N || tx1.len < TRI_N || ty1.len < TRI_N ||
       tx2.len < TRI_N || ty2.len < TRI_N || tcol.len < TRI_N || fb.len < FB_N {
        return 0;
    }
    for i in FB_N { fb[i] = 0; }
    for t in TRI_N {
        let x0 = tx0[t]; let y0 = ty0[t];
        let x1 = tx1[t]; let y1 = ty1[t];
        let x2 = tx2[t]; let y2 = ty2[t];
        let col = tcol[t];

        var min_x = if x0 < x1 { x0 } else { x1 };
        if x2 < min_x { min_x = x2; }
        var max_x = if x0 > x1 { x0 } else { x1 };
        if x2 > max_x { max_x = x2; }
        var min_y = if y0 < y1 { y0 } else { y1 };
        if y2 < min_y { min_y = y2; }
        var max_y = if y0 > y1 { y0 } else { y1 };
        if y2 > max_y { max_y = y2; }

        if min_x < 0 { min_x = 0; }
        if min_y < 0 { min_y = 0; }
        if max_x >= 256 { max_x = 255; }
        if max_y >= 256 { max_y = 255; }
        if min_x > max_x || min_y > max_y { continue; }

        let dx0 = y0 - y1; let dy0 = x1 - x0;
        let dx1 = y1 - y2; let dy1 = x2 - x1;
        let dx2 = y2 - y0; let dy2 = x0 - x2;

        var row_e0 = dy0 * (min_y - y0) + dx0 * (min_x - x0);
        var row_e1 = dy1 * (min_y - y1) + dx1 * (min_x - x1);
        var row_e2 = dy2 * (min_y - y2) + dx2 * (min_x - x2);

        let span = (max_x - min_x + 1) as i64;
        var py = min_y;
        while py <= max_y {
            let base = ((py as i64) << 8) + min_x;
            raster_span_opt(fb[base..base + span], row_e0, row_e1, row_e2, dx0, dx1, dx2, col);
            row_e0 += dy0;
            row_e1 += dy1;
            row_e2 += dy2;
            py += 1;
        }
    }
    return fb_checksum(fb);
}

// ============================================================================
// Timing Harness (1 calibration + 2 extra warmups, 15 samples, 15_000_000 ns)
// ============================================================================
fn run_ch(variant: const u8[:], opt: bool, pts: const u64[:], work: u64[:], tmp: u64[:], hull: u64[:]) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk = if opt { bench_convex_hull_optimized(pts, work, tmp, hull) }
              else { bench_convex_hull_idiomatic(pts, work, hull) };
    chk = bench_black_box(chk);
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }
    for w in 2 {
        chk = if opt { bench_convex_hull_optimized(pts, work, tmp, hull) }
              else { bench_convex_hull_idiomatic(pts, work, hull) };
        chk = bench_black_box(chk);
    }
    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = if opt { bench_convex_hull_optimized(pts, work, tmp, hull) }
                  else { bench_convex_hull_idiomatic(pts, work, hull) };
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report("convex_hull", variant, chk, batch, samples);
}

fn run_aabb(
    variant: const u8[:], opt: bool,
    bx_min: const i32[:], bx_max: const i32[:], by_min: const i32[:], by_max: const i32[:],
    keys: u32[:], tmp: u32[:],
    sxmin: i32[:], sxmax: i32[:], symin: i32[:], symax: i32[:], sid: u32[:]
) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk = if opt { bench_aabb_optimized(bx_min, bx_max, by_min, by_max, keys, tmp, sxmin, sxmax, symin, symax, sid) }
              else { bench_aabb_idiomatic(bx_min, bx_max, by_min, by_max) };
    chk = bench_black_box(chk);
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }
    for w in 2 {
        chk = if opt { bench_aabb_optimized(bx_min, bx_max, by_min, by_max, keys, tmp, sxmin, sxmax, symin, symax, sid) }
              else { bench_aabb_idiomatic(bx_min, bx_max, by_min, by_max) };
        chk = bench_black_box(chk);
    }
    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = if opt { bench_aabb_optimized(bx_min, bx_max, by_min, by_max, keys, tmp, sxmin, sxmax, symin, symax, sid) }
                  else { bench_aabb_idiomatic(bx_min, bx_max, by_min, by_max) };
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report("aabb_broadphase", variant, chk, batch, samples);
}

fn run_kd(
    variant: const u8[:], opt: bool,
    kd_x: const i32[:], kd_y: const i32[:],
    kd_left: const u32[:], kd_right: const u32[:], kd_axis: const u8[:],
    heap_xy: const u64[:], qx: const i32[:], qy: const i32[:]
) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk = if opt { bench_kdtree_optimized(heap_xy, qx, qy) }
              else { bench_kdtree_idiomatic(kd_x, kd_y, kd_left, kd_right, kd_axis, qx, qy) };
    chk = bench_black_box(chk);
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }
    for w in 2 {
        chk = if opt { bench_kdtree_optimized(heap_xy, qx, qy) }
              else { bench_kdtree_idiomatic(kd_x, kd_y, kd_left, kd_right, kd_axis, qx, qy) };
        chk = bench_black_box(chk);
    }
    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = if opt { bench_kdtree_optimized(heap_xy, qx, qy) }
                  else { bench_kdtree_idiomatic(kd_x, kd_y, kd_left, kd_right, kd_axis, qx, qy) };
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report("kdtree_nn", variant, chk, batch, samples);
}

fn run_tri(
    variant: const u8[:], opt: bool,
    tx0: const i32[:], ty0: const i32[:],
    tx1: const i32[:], ty1: const i32[:],
    tx2: const i32[:], ty2: const i32[:],
    tcol: const u32[:], fb: u32[:]
) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk = if opt { bench_triangle_raster_optimized(tx0, ty0, tx1, ty1, tx2, ty2, tcol, fb) }
              else { bench_triangle_raster_idiomatic(tx0, ty0, tx1, ty1, tx2, ty2, tcol, fb) };
    chk = bench_black_box(chk);
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }
    for w in 2 {
        chk = if opt { bench_triangle_raster_optimized(tx0, ty0, tx1, ty1, tx2, ty2, tcol, fb) }
              else { bench_triangle_raster_idiomatic(tx0, ty0, tx1, ty1, tx2, ty2, tcol, fb) };
        chk = bench_black_box(chk);
    }
    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = if opt { bench_triangle_raster_optimized(tx0, ty0, tx1, ty1, tx2, ty2, tcol, fb) }
                  else { bench_triangle_raster_idiomatic(tx0, ty0, tx1, ty1, tx2, ty2, tcol, fb) };
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report("triangle_raster", variant, chk, batch, samples);
}

fn main() {
    var ch_pts: u64[>..] = [];
    var ch_work: u64[>..] = []; ch_work.resize(CH_N, 0);
    var ch_tmp: u64[>..] = []; ch_tmp.resize(CH_N, 0);
    var ch_hull: u64[>..] = []; ch_hull.resize(CH_N * 2, 0);
    ch_init(ch_pts);

    var bx_min: i32[>..] = []; var bx_max: i32[>..] = [];
    var by_min: i32[>..] = []; var by_max: i32[>..] = [];
    aabb_init(bx_min, bx_max, by_min, by_max);
    var sap_keys: u32[>..] = []; sap_keys.resize(AABB_N, 0);
    var sap_tmp: u32[>..] = []; sap_tmp.resize(AABB_N, 0);
    var sxmin: i32[>..] = []; sxmin.resize(AABB_N, 0);
    var sxmax: i32[>..] = []; sxmax.resize(AABB_N, 0);
    var symin: i32[>..] = []; symin.resize(AABB_N, 0);
    var symax: i32[>..] = []; symax.resize(AABB_N, 0);
    var sid: u32[>..] = []; sid.resize(AABB_N, 0);

    var kd_x: i32[>..] = []; var kd_y: i32[>..] = [];
    var kd_left: u32[>..] = []; var kd_right: u32[>..] = [];
    var kd_axis: u8[>..] = []; var heap_xy: u64[>..] = [];
    var qx: i32[>..] = []; var qy: i32[>..] = [];
    kd_init(kd_x, kd_y, kd_left, kd_right, kd_axis, heap_xy, qx, qy);

    var tx0: i32[>..] = []; var ty0: i32[>..] = [];
    var tx1: i32[>..] = []; var ty1: i32[>..] = [];
    var tx2: i32[>..] = []; var ty2: i32[>..] = [];
    var tcol: u32[>..] = [];
    tri_init(tx0, ty0, tx1, ty1, tx2, ty2, tcol);
    var fb: u32[>..] = []; fb.resize(FB_N, 0);

    run_ch("idiomatic", false, ch_pts, ch_work, ch_tmp, ch_hull);
    run_ch("optimized", true, ch_pts, ch_work, ch_tmp, ch_hull);
    run_aabb("idiomatic", false, bx_min, bx_max, by_min, by_max, sap_keys, sap_tmp, sxmin, sxmax, symin, symax, sid);
    run_aabb("optimized", true, bx_min, bx_max, by_min, by_max, sap_keys, sap_tmp, sxmin, sxmax, symin, symax, sid);
    run_kd("idiomatic", false, kd_x, kd_y, kd_left, kd_right, kd_axis, heap_xy, qx, qy);
    run_kd("optimized", true, kd_x, kd_y, kd_left, kd_right, kd_axis, heap_xy, qx, qy);
    run_tri("idiomatic", false, tx0, ty0, tx1, ty1, tx2, ty2, tcol, fb);
    run_tri("optimized", true, tx0, ty0, tx1, ty1, tx2, ty2, tcol, fb);
}
