fn hex_digit(c: u8, token: i64) -> i64 {
    if digit(c) { return c - '0'; }
    let lower = c | 32;
    if lower >= 'a' && lower <= 'f' { return (lower as i64) - 'a' + 10; }
    fail(token, "invalid hex escape");
    return 0;
}

fn decode_utf8_scalar(word: const u8[:], pos: i64, end: i64, token: i64) -> u32, i64 {
    let b0 = word[pos] as u32;
    if b0 < 0x80 { return b0, pos + 1; }
    if b0 >= 0xc2 && b0 <= 0xdf {
        if pos + 2 > end { fail(token, "invalid UTF-8 sequence"); }
        let b1 = word[pos + 1] as u32;
        if (b1 & 0xc0) != 0x80 { fail(token, "invalid UTF-8 sequence"); }
        return ((b0 & 0x1f) << 6) | (b1 & 0x3f), pos + 2;
    }
    if b0 >= 0xe0 && b0 <= 0xef {
        if pos + 3 > end { fail(token, "invalid UTF-8 sequence"); }
        let b1 = word[pos + 1] as u32;
        let b2 = word[pos + 2] as u32;
        if (b1 & 0xc0) != 0x80 || (b2 & 0xc0) != 0x80 { fail(token, "invalid UTF-8 sequence"); }
        let cp = ((b0 & 0x0f) << 12) | ((b1 & 0x3f) << 6) | (b2 & 0x3f);
        if cp < 0x800 || (cp >= 0xd800 && cp <= 0xdfff) { fail(token, "invalid UTF-8 scalar value"); }
        return cp, pos + 3;
    }
    if b0 >= 0xf0 && b0 <= 0xf4 {
        if pos + 4 > end { fail(token, "invalid UTF-8 sequence"); }
        let b1 = word[pos + 1] as u32;
        let b2 = word[pos + 2] as u32;
        let b3 = word[pos + 3] as u32;
        if (b1 & 0xc0) != 0x80 || (b2 & 0xc0) != 0x80 || (b3 & 0xc0) != 0x80 {
            fail(token, "invalid UTF-8 sequence");
        }
        let cp = ((b0 & 0x07) << 18) | ((b1 & 0x3f) << 12) | ((b2 & 0x3f) << 6) | (b3 & 0x3f);
        if cp < 0x10000 || cp > 0x10ffff { fail(token, "invalid UTF-8 scalar value"); }
        return cp, pos + 4;
    }
    fail(token, "invalid UTF-8 sequence");
    return 0, pos + 1;
}

fn decode_unicode_escape(word: const u8[:], pos: i64, end: i64, token: i64) -> u32, i64 {
    if pos >= end || word[pos] != '{' { fail(token, "expected '{' in unicode escape"); }
    var p = pos + 1;
    var cp: u32 = 0;
    var digits = 0;
    while p < end && word[p] != '}' {
        if digits >= 6 { fail(token, "unicode escape exceeds 6 hex digits"); }
        cp = (cp << 4) | (hex_digit(word[p], token) as u32);
        digits++;
        p++;
    }
    if digits == 0 || p >= end || word[p] != '}' { fail(token, "malformed unicode escape"); }
    if cp > 0x10ffff || (cp >= 0xd800 && cp <= 0xdfff) { fail(token, "invalid unicode scalar value"); }
    return cp, p + 1;
}

fn encode_utf8(out: u8[>..]&, cp: u32) {
    if cp < 0x80 {
        out.push(cp as u8);
    } else if cp < 0x800 {
        out.push((0xc0 | (cp >> 6)) as u8);
        out.push((0x80 | (cp & 0x3f)) as u8);
    } else if cp < 0x10000 {
        out.push((0xe0 | (cp >> 12)) as u8);
        out.push((0x80 | ((cp >> 6) & 0x3f)) as u8);
        out.push((0x80 | (cp & 0x3f)) as u8);
    } else {
        out.push((0xf0 | (cp >> 18)) as u8);
        out.push((0x80 | ((cp >> 12) & 0x3f)) as u8);
        out.push((0x80 | ((cp >> 6) & 0x3f)) as u8);
        out.push((0x80 | (cp & 0x3f)) as u8);
    }
}

fn encode_utf16le(out: u8[>..]&, cp: u32) {
    if cp <= 0xffff {
        out.push((cp & 0xff) as u8);
        out.push(((cp >> 8) & 0xff) as u8);
    } else {
        let u = cp - 0x10000;
        let hi = 0xd800 + (u >> 10);
        let lo = 0xdc00 + (u & 0x3ff);
        out.push((hi & 0xff) as u8);
        out.push(((hi >> 8) & 0xff) as u8);
        out.push((lo & 0xff) as u8);
        out.push(((lo >> 8) & 0xff) as u8);
    }
}

fn decode_char_literal(word: const u8[:], token: i64) -> u32 {
    if word.len < 3 || word[0] != '\'' || word[word.len - 1] != '\'' {
        fail(token, "invalid character literal");
    }
    let end = word.len - 1;
    var pos = 1;
    var cp: u32 = 0;
    if word[pos] == '\\' {
        pos++;
        if pos >= end { fail(token, "unterminated character escape"); }
        let esc = word[pos];
        pos++;
        if esc == 'x' {
            if pos + 2 > end { fail(token, "hex escape requires two digits"); }
            cp = ((hex_digit(word[pos], token) << 4) | hex_digit(word[pos + 1], token)) as u32;
            pos += 2;
        } else if esc == 'u' {
            let decoded, next_pos = decode_unicode_escape(word, pos, end, token);
            cp = decoded;
            pos = next_pos;
        } else if esc == 'n' { cp = '\n'; }
        else if esc == 'r' { cp = '\r'; }
        else if esc == 't' { cp = '\t'; }
        else if esc == '0' { cp = 0; }
        else if esc == '\\' || esc == '\'' || esc == '"' { cp = esc; }
        else { fail(token, "unsupported character escape"); }
    } else {
        if word[pos] == '\r' || word[pos] == '\n' || word[pos] == '\'' {
            fail(token, "invalid character literal");
        }
        let decoded, next_pos = decode_utf8_scalar(word, pos, end, token);
        cp = decoded;
        pos = next_pos;
    }
    if pos != end { fail(token, "character literal must contain exactly one code point"); }
    return cp;
}

fn char_value() -> i64 {
    let token = token_offset();
    let cp = decode_char_literal(spelling(token), token);
    advance_token();
    return scalar_constant(Int, cp, token);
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

fn static_blob(ty: i64, raw: u8[:], align8: bool, token: i64) -> i64 {
    zero_align(literal_data, if align8 { 8 } else { 4 });
    let offset = literal_data.len;
    if !fits_unsigned(offset + raw.len + 8, 32) { fail(token, "static data exceeds memory32"); }
    literal_data.append(raw);
    return append_instruction(DataAddress, ty, [], offset, 0, token);
}

fn decode_quoted_literal(word: const u8[:], kind: i64, token: i64, decoded: u8[>..]&) {
    let binary_literal = kind == BytesLiteral;
    let wide_literal = kind == WideStringLiteral;
    let opening = if binary_literal || wide_literal { 1 } else { 0 };
    let end, closed = quoted_end(word, opening);
    if !closed { fail(token, "unterminated string literal"); }
    var position = opening + 1;
    while position < end - 1 {
        let c = word[position];
        if c != '\\' {
            if wide_literal {
                let cp, next_pos = decode_utf8_scalar(word, position, end - 1, token);
                encode_utf16le(decoded, cp);
                position = next_pos;
            } else {
                decoded.push(c);
                position++;
            }
            continue;
        }
        position++;
        let escape = word[position];
        position++;
        if escape == 'x' {
            if position + 2 > end - 1 { fail(token, "hex escape requires two digits"); }
            let val = ((hex_digit(word[position], token) << 4) | hex_digit(word[position + 1], token)) as u32;
            position += 2;
            if wide_literal { encode_utf16le(decoded, val); } else { decoded.push(val as u8); }
        } else if escape == 'u' {
            if binary_literal { fail(token, "unicode escape is not valid in byte strings"); }
            let cp, next_pos = decode_unicode_escape(word, position, end - 1, token);
            position = next_pos;
            if wide_literal { encode_utf16le(decoded, cp); } else { encode_utf8(decoded, cp); }
        } else if escape == 'n' {
            if wide_literal { encode_utf16le(decoded, '\n'); } else { decoded.push('\n'); }
        } else if escape == 'r' {
            if wide_literal { encode_utf16le(decoded, '\r'); } else { decoded.push('\r'); }
        } else if escape == 't' {
            if wide_literal { encode_utf16le(decoded, '\t'); } else { decoded.push('\t'); }
        } else if escape == '0' {
            if wide_literal { encode_utf16le(decoded, 0); } else { decoded.push(0); }
        } else if escape == '\\' || escape == '"' || escape == '\'' {
            if wide_literal { encode_utf16le(decoded, escape); } else { decoded.push(escape); }
        } else { fail(token, "unsupported string escape"); }
    }
}

fn quoted_value(hint: i64) -> i64 {
    let token = token_offset();
    let word = spelling(token);
    let kind = lexer.current.kind;
    let fixed = kind == BytesLiteral || kind == WideStringLiteral;
    var decoded: u8[>..] = [];
    decode_quoted_literal(word, kind, token, decoded);
    advance_token();
    let ty = if !fixed { StringType } else if byte_array(hint) { hint } else { ByteArrayBase + decoded.len };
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
