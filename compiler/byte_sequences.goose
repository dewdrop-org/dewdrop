fn hex_digit(c: u8, token: i64) -> i64 {
    if digit(c) { return c - '0'; }
    let lower = c | 32;
    if lower >= 'a' && lower <= 'f' { return (lower as i64) - 'a' + 10; }
    fail(token, "invalid hex escape");
    return 0;
}

fn static_bytes(ty: i64, bytes: u8[:], token: i64) -> i64 {
    if byte_array(ty) && bytes.len != ty - ByteArrayBase { fail(token, "wrong fixed byte array length"); }
    zero_align(literal_data, 4);
    let offset = literal_data.len;
    if !fits_unsigned(offset + bytes.len + 8, 32) { fail(token, "static byte data exceeds memory32"); }
    little(literal_data, bytes.len, 4);
    literal_data.append(bytes);
    return append_instruction(DataAddress, ty, [], offset, 0, token);
}

fn quoted_value(hint: i64) -> i64 {
    let token = token_offset();
    let word = spelling(token);
    let binary_literal = lexer.current.kind == BytesLiteral;
    let opening = if binary_literal { 1 } else { 0 };
    let end, closed = quoted_end(word, opening);
    if !closed { fail(token, "unterminated string literal"); }
    var decoded: u8[>..] = [];
    var position = opening + 1;
    while position < end - 1 {
        let c = word[position];
        position++;
        if c != '\\' { decoded.push(c); continue; }
        let escape = word[position];
        position++;
        if escape == 'x' {
            if position + 2 > end - 1 { fail(token, "hex escape requires two digits"); }
            decoded.push(((hex_digit(word[position], token) << 4) | hex_digit(word[position + 1], token)) as u8);
            position += 2;
        } else if escape == 'n' { decoded.push('\n'); }
        else if escape == 'r' { decoded.push('\r'); }
        else if escape == 't' { decoded.push('\t'); }
        else if escape == '0' { decoded.push(0); }
        else if escape == '\\' || escape == '"' { decoded.push(escape); }
        else { fail(token, "unsupported string escape"); }
    }
    advance_token();
    let ty = if !binary_literal { StringType } else if byte_array(hint) { hint } else { ByteArrayBase + decoded.len };
    return static_bytes(ty, decoded, token);
}

fn byte_array_value(ty: i64, token: i64) -> i64 {
    var decoded: u8[>..] = [];
    while !at("]") {
        let index = token_offset();
        let literal = integer_literal();
        if literal.magnitude > 255 || (literal.ty != 0 && literal.ty != ByteType) {
            fail(index, "fixed byte array elements must be U8 literals");
        }
        decoded.push(literal.magnitude as u8);
        advance_token();
        if !accept(",") { break; }
    }
    expect("]");
    return static_bytes(ty, decoded, token);
}

fn byte_length(value: i64, token: i64) -> i64 {
    append_instruction(CheckNull, 0, [value], 0, 0, token);
    return append_instruction(Load32, Int, [value], 0, roots.len + 1, token);
}
