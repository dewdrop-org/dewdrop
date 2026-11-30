// Binary64 rounding boundaries have fewer than 800 significant decimal
// digits. Keep that prefix and a sticky digit to distinguish exact ties.
fn normalize_decimal(text: u8[:], out: u8[>..]&) -> bool {
    var index = 0;
    if text[0] == '-' { out.push('-'); index++; }
    let sign_bytes = out.len;
    var fraction = false;
    var has_digit = false;
    var fraction_digits = 0;
    var dropped = 0;
    var sticky = false;
    while index < text.len {
        let ch = text[index];
        if ch == 'e' || ch == 'E' { break; }
        index++;
        if ch == '.' && !fraction { fraction = true; continue; }
        if !digit(ch) { return false; }
        has_digit = true;
        if fraction { fraction_digits++; }
        if ch == '0' && out.len == sign_bytes { continue; }
        if out.len - sign_bytes < 800 { out.push(ch); }
        else { dropped++; sticky = sticky || ch != '0'; }
    }
    if !has_digit { return false; }
    var exponent = 0;
    if index < text.len {
        index++;
        let negative = index < text.len && text[index] == '-';
        if index < text.len && (negative || text[index] == '+') { index++; }
        if index == text.len { return false; }
        // Beyond this bound, the decimal point and discarded digits cannot
        // bring the result back into the range of either floating type.
        let cap = text.len + 1024;
        while index < text.len {
            let ch = text[index];
            if !digit(ch) { return false; }
            let next = ch - '0';
            exponent = if exponent > (cap - next) / 10 { cap } else { exponent * 10 + next };
            index++;
        }
        if negative { exponent = -exponent; }
    }
    if out.len == sign_bytes { out.push('0'); return true; }
    var power = exponent - fraction_digits + dropped;
    if sticky { out.push('1'); power--; }
    out.push('e');
    format_int(out, max(-4096, min(4096, power)), 10, 0, ' ');
    return true;
}

// A correctly rounded binary64 estimate can disagree with binary32 only
// when it lands exactly on a binary32 rounding boundary. Resolve those
// cases by comparing the original decimal with the exact dyadic midpoint.
fn decimal_midpoint_order(text: u8[:], midpoint: u64, power: i64) -> i64 {
    var digits: u32[>..] = [];
    var index = if text[0] == '-' { 1 } else { 0 };
    var fraction = false;
    var decimal_power = 0;
    while index < text.len && text[index] != 'e' && text[index] != 'E' {
        let digit = text[index];
        index++;
        if digit == '.' { fraction = true; continue; }
        float_text::big_mul_add(digits, 10, digit - '0');
        if fraction { decimal_power--; }
    }
    if index < text.len {
        index++;
        let negative = text[index] == '-';
        if negative || text[index] == '+' { index++; }
        var exponent = 0;
        while index < text.len && exponent < 100000 {
            exponent = exponent * 10 + text[index] - '0';
            index++;
        }
        decimal_power += if negative { -exponent } else { exponent };
    }
    return float_text::compare_exact(digits, decimal_power, midpoint, power);
}

fn round_f32_literal(text: u8[:], estimate: f64) -> u32 {
    let rounded = binary::bits_of_f32(estimate as f32);
    let sign = rounded & 0x80000000;
    let abs = if sign == 0 { estimate } else { -estimate };
    let magnitude = rounded & 0x7fffffff;
    let max_finite: u32 = 0x7f7fffff;
    var lower = magnitude;
    if magnitude > max_finite { lower = max_finite; }
    else if abs < binary::f32_of_bits(magnitude) { lower--; }
    let exponent = (lower >> 23) as i64;
    let mantissa = (lower & 0x7fffff) | (if exponent == 0 { 0 } else { 0x800000 });
    let midpoint = 2 * (mantissa as u64) + 1;
    let power = if exponent == 0 { -150 } else { exponent - 151 };
    if abs != float_text::ldexp(midpoint, power as i32) { return rounded; }
    let order = decimal_midpoint_order(text, midpoint, power);
    if order > 0 || (order == 0 && lower & 1 != 0) { lower++; }
    return sign | lower;
}
