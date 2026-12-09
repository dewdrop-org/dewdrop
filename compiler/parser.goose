var signed_literals = false;
var expression_nesting = 0;
var bound_names = dictionary<const u8[:], i64> {};

let LayoutDeclaration = 1;
let RootDeclaration = 2;
let FunctionDeclaration = 3;
let GenericDeclaration = 4;
let AggregateDeclaration = 5;
let ConstDeclaration = 6;

struct NamedDeclaration { kind: i64, index: i64 }

// Keys are interned source text. Declaration arrays keep
// their original order for resolution and emission.
var top_names = dictionary<const u8[:], NamedDeclaration> {};

fn declaration_index(token: i64, kind: i64) -> i64 {
    let item = top_names.get(spelling(token));
    if item && item.kind == kind { return item.index; }
    return -1;
}

fn declare_name(token: i64, kind: i64, index: i64) {
    invariant(top_names.insert(spelling(token), NamedDeclaration { kind: kind, index: index }));
}

fn accept(word: const u8[:]) -> bool {
    if !at(word) { return false; }
    advance_token();
    true
}

fn require_token(word: const u8[:]) {
    if !at(word) { fail(token_offset(), "unexpected token", word); }
}

fn expect(word: const u8[:]) {
    require_token(word);
    advance_token();
}

fn item_end() {
    if accept(";") || lexer.current.kind == End || at("}") || new_line() { return; }
    fail(token_offset(), "expected a line break");
}

fn name() -> i64 {
    if lexer.current.kind != Identifier { fail(token_offset(), "expected a name"); }
    let token = token_offset();
    if at("import") || at("guard") || at("opaque") { fail(token, "reserved keyword"); }
    advance_token();
    token
}

fn valid_host_utf8(bytes: const u8[:]) -> bool {
    var index = 0;
    while index < bytes.len {
        let first = bytes[index];
        index++;
        if first < 0x80 { continue; }
        var remaining = 0;
        var lower = 0x80;
        var upper = 0xbf;
        if first >= 0xc2 && first <= 0xdf { remaining = 1; }
        else if first == 0xe0 { remaining = 2; lower = 0xa0; }
        else if (first >= 0xe1 && first <= 0xec) || (first >= 0xee && first <= 0xef) { remaining = 2; }
        else if first == 0xed { remaining = 2; upper = 0x9f; }
        else if first == 0xf0 { remaining = 3; lower = 0x90; }
        else if first >= 0xf1 && first <= 0xf3 { remaining = 3; }
        else if first == 0xf4 { remaining = 3; upper = 0x8f; }
        else { return false; }
        while remaining > 0 {
            if index == bytes.len { return false; }
            let continuation = bytes[index];
            if continuation < lower || continuation > upper { return false; }
            index++;
            remaining--;
            lower = 0x80;
            upper = 0xbf;
        }
    }
    true
}

fn decode_quoted_text(token: Token, decoded: u8[>..]&) {
    let end, closed = source_quote_end(token.start, token.end);
    if !closed || end != token.end { fail(token.start, "unterminated string literal"); }
    var position = token.start + 1;
    while position < end - 1 {
        let c = source_byte(position);
        position++;
        if c != '\\' { decoded.push(c); continue; }
        let escape = source_byte(position);
        position++;
        if escape == 'x' {
            if position + 2 > end - 1 { fail(token.start, "hex escape requires two digits"); }
            decoded.push(((hex_digit(source_byte(position), token.start) << 4) |
                          hex_digit(source_byte(position + 1), token.start)) as u8);
            position += 2;
        } else if escape == 'n' { decoded.push('\n'); }
        else if escape == 'r' { decoded.push('\r'); }
        else if escape == 't' { decoded.push('\t'); }
        else if escape == '0' { decoded.push(0); }
        else if escape == '\\' || escape == '"' { decoded.push(escape); }
        else { fail(token.start, "unsupported string escape"); }
    }
}

fn host_binding_name() -> const u8[:] {
    let token = token_offset();
    if lexer.current.kind == Identifier { return spelling(name()); }
    if lexer.current.kind != StringLiteral { fail(token, "expected a host binding name"); }
    var decoded: u8[>..] = [];
    decode_quoted_text(lexer.current, decoded);
    if decoded.len == 0 { fail(token, "host binding names cannot be empty"); }
    for byte_value in decoded {
        if byte_value == 0 { fail(token, "host binding names cannot contain NUL"); }
    }
    if !valid_host_utf8(decoded) { fail(token, "host binding name must be valid UTF-8"); }
    advance_token();
    return intern_source_text(decoded);
}

struct IntegerLiteral { magnitude: u64, ty: i64 }

fn integer_literal() -> IntegerLiteral {
    let token = token_offset();
    if lexer.current.kind != Number { fail(token, "expected integer literal"); }
    let word = spelling(token);
    var base: u64 = 10;
    var end = 0;
    if word.len >= 2 && word[0] == '0' {
        let p = word[1] | 32;
        if p == 'x' { base = 16; end = 2; }
        else if p == 'b' { base = 2; end = 2; }
    }
    var magnitude: u64 = 0;
    var last_separator = false;
    var digits = 0;
    while end < word.len {
        let c = word[end];
        if c == '_' {
            if digits == 0 || last_separator { fail(token, "invalid numeric separator"); }
            last_separator = true;
        } else {
            var digit_value: u64 = 255;
            if digit(c) { digit_value = c as u64 - 48; }
            else if base == 16 {
                let low = c | 32;
                if low >= 'a' && low <= 'f' { digit_value = (low as u64) - 87; }
            }
            if digit_value >= base { break; }
            if magnitude > (18446744073709551615 - digit_value) / base { fail(token, "integer exceeds u64"); }
            magnitude = magnitude * base + digit_value;
            digits++;
            last_separator = false;
        }
        end++;
    }
    if digits == 0 { fail(token, "expected digits in integer literal"); }
    if last_separator { fail(token, "numeric separator must precede a digit"); }
    let suffix = word[end..];
    let ty = if suffix == "i32" { Signed }
             else if suffix == "u32" || suffix == "U" { Int }
             else if suffix == "u8" { ByteType }
             else if suffix == "i64" { Int64 }
             else if suffix == "u64" { UInt64 }
             else { 0 };
    if suffix.len != 0 && ty == 0 { fail(token, "unsupported integer suffix"); }
    IntegerLiteral { magnitude: magnitude, ty: ty }
}

fn number() -> i64 {
    let token = token_offset();
    let literal = integer_literal();
    if literal.magnitude > 4294967295 { fail(token, "integer exceeds u32"); }
    advance_token();
    return literal.magnitude as i64;
}

fn parse_number_bits(hint: i64, negative: bool) -> i64, u64 {
    let token = token_offset();
    let word = spelling(token);
    let prefixed = word.len >= 2 && word[0] == '0' && ((word[1] | 32) == 'x' || (word[1] | 32) == 'b');
    let suffix = if word.len >= 3 { word[(word.len - 3)..] } else { word[0..0] };
    let explicit_float = !prefixed && (suffix == "f32" || suffix == "f64");
    let explicit_integer = suffix == "i32" || suffix == "u32" || suffix == "i64" || suffix == "u64" ||
                           word[word.len - 1] == 'U' || (word.len >= 2 && word[(word.len - 2)..] == "u8");
    if explicit_float || (!prefixed && (lexer.current.kind == FloatLiteral || (float_type(hint) && !explicit_integer))) {
        let ty = if suffix == "f32" { Float32 } else if suffix == "f64" { Float64 }
                 else if float_type(hint) { hint } else { Float64 };
        let end = word.len - (if explicit_float { 3 } else { 0 });
        var normalized: u8[>..] = [];
        if negative { normalized.push('-'); }
        for i in end {
            if word[i] == '_' {
                if i == 0 || i + 1 == end || !digit(word[i - 1]) || !digit(word[i + 1]) {
                    fail(token, "numeric separator must be between digits");
                }
            } else { normalized.push(word[i]); }
        }
        // Short literals cannot offset a saturated exponent, and take the
        // standard parser's fast path without another copy.
        var bounded: u8[>..] = [];
        if normalized.len > 64 && !normalize_decimal(normalized, bounded) { fail(token, "invalid float literal"); }
        let decimal = if bounded.len > 0 { bounded[..] } else { normalized[..] };
        let value, ok = parse_flt(decimal);
        if !ok { fail(token, "invalid float literal"); }
        advance_token();
        let bits = if ty == Float32 { round_f32_literal(decimal, value) as u64 } else { binary::bits_of_f64(value) };
        return ty, bits;
    }
    let literal = integer_literal();
    let ty = if literal.ty != 0 { literal.ty } else if integer_type(hint) { hint }
             else if signed_literals || negative { Signed } else { Int };
    var max: u64 = 4294967295;
    if ty == Int64 { max = 9223372036854775807 + (if negative { 1 as u64 } else { 0 as u64 }); }
    else if ty == UInt64 { max = 18446744073709551615; }
    else if ty == Signed { max = if negative { 2147483648 } else { 2147483647 }; }
    else if ty == ByteType { max = 255; }
    if literal.magnitude > max {
        fail(token, if ty == Signed { "integer exceeds I32" } else if ty == Int64 { "integer exceeds I64" }
                    else if ty == ByteType { "integer exceeds U8" } else { "integer exceeds u32" });
    }
    // Two's complement without an overflowing negation of the minimum value.
    let bits = if negative && literal.magnitude != 0 { ~literal.magnitude + 1 } else { literal.magnitude };
    let mask: u64 = if wide_scalar(ty) { 18446744073709551615 } else if ty == ByteType { 255 } else { 4294967295 };
    advance_token();
    return ty, bits & mask;
}

fn number_value(hint: i64, negative: bool) -> i64 {
    let token = token_offset();
    let ty, bits = parse_number_bits(hint, negative);
    return scalar_constant(ty, bits, token);
}

fn const_named(token: i64) -> i64 {
    return declaration_index(token, ConstDeclaration);
}

fn layout_named(token: i64) -> i64 {
    return declaration_index(token, LayoutDeclaration);
}

fn root_named(token: i64) -> i64 {
    return declaration_index(token, RootDeclaration);
}

fn function_named(token: i64) -> i64 {
    return declaration_index(token, FunctionDeclaration);
}

fn field_named(layout_id: i64, token: i64) -> i64 {
    let layout = layouts[layout_id];
    for id in layout.first..(layout.first + layout.count) {
        if spelling(fields[id].name) == spelling(token) { return id; }
    }
    fail(token, "unknown field");
    -1
}

fn builtin(word: const u8[:]) -> bool {
    return word == "append" || word == "load" || word == "borrow" || word == "read" ||
           word == "length" || word == "emit" || word == "size" || word == "align" ||
           word == "offset" || word == "array" || word == "array_get" || word == "array_set" ||
           word == "array_push" || word == "array_length" ||
           word == "array_ref" || word == "ref_get" || word == "ref_set" ||
           word == "u32_pair" || word == "u32_low" || word == "u32_high" || word == "u32_from_u8" || word == "assert" || word == "depth" ||
           code_intrinsic(word) || vector_intrinsic(word) != 0 || word == "share" || word == "signed_less";
}

fn reserved(token: i64) -> bool {
    let word = spelling(token);
    return builtin(word) || scalar_type(word) != 0 || word == "Ref" || word == "reinterpret" ||
           word == "pub" || word == "mut" || word == "impl" || word == "recursive" || word == "enum" || word == "match" || word == "type" || word == "is" ||
           word == "true" || word == "false" || word == "let" || word == "var" ||
           word == "return" || word == "if" || word == "else" || word == "while" ||
           word == "break" || word == "continue" || word == "for" || word == "in" || word == "const" || word == "native" ||
           word == "record" || word == "struct" || word == "root" || word == "fn" ||
           word == "extern" || word == "import" || word == "export" || word == "callback" || word == "ref" || word == "null" ||
           word == "guard";
}

fn check_top_name(token: i64) {
    if reserved(token) || top_names.contains(spelling(token)) {
        fail(token, "duplicate or reserved declaration");
    }
}

fn read_layout() {
    let token = name();
    check_top_name(token);
    expect("(");
    let size = number();
    expect(",");
    let alignment = number();
    expect(")");
    if size == 0 || size > 65536 || alignment == 0 || alignment > size ||
       (alignment & (alignment - 1)) != 0 || size % alignment != 0 {
        fail(token, "invalid exact size, stride, or alignment");
    }
    expect("{");
    let first = fields.len;
    while !accept("}") {
        let selected = lexer.current.kind != Feature || feature_conditions_match();
        let field = name();
        expect(":");
        if !selected { skip_feature_extent(false, true); continue; }
        let type_token = name();
        let ty = spelling(type_token);
        let width = if ty == "u8" { 1 } else if ty == "u16" { 2 } else if ty == "u32" { 4 }
                    else if ty == "u64" { 8 } else { 0 };
        if width == 0 { fail(type_token, "expected stored field type u8, u16, u32, or u64"); }
        expect("@");
        let offset = number();
        if offset + width > size { fail(field, "field extends beyond its record"); }
        for id in first..fields.len {
            let previous = fields[id];
            if spelling(previous.name) == spelling(field) { fail(field, "duplicate field"); }
            if offset < previous.offset + previous.width && previous.offset < offset + width {
                fail(field, "overlapping exact-layout fields");
            }
        }
        if fields.len - first == 5 { fail(field, "at most five fixture fields per record"); }
        fields.push(Field { name: field, width: width, offset: offset });
        item_end();
    }
    if first == fields.len { fail(token, "record requires at least one field"); }
    declare_name(token, LayoutDeclaration, layouts.len);
    layouts.push(Layout { name: token, size: size, alignment: alignment, first: first,
                          count: fields.len - first });
}

fn read_root() {
    let token = name();
    check_top_name(token);
    expect(":");
    let type_token = name();
    let layout = layout_named(type_token);
    if layout < 0 { fail(type_token, "expected an exact record type"); }
    expect("[");
    let capacity = number();
    expect("]");
    expect(";");
    if capacity == 0 || capacity * layouts[layout].size > 32 * 65536 {
        fail(token, "root exceeds profile capacity (32 pages)");
    }
    if roots.len == 8 { fail(token, "profile supports at most eight roots"); }
    declare_name(token, RootDeclaration, roots.len);
    roots.push(Root { name: token, layout: layout, capacity: capacity });
}

fn skip_block() {
    require_token("{");
    if !skip_braced() { fail(token_offset(), "unterminated block"); }
}

fn read_signature(kind: i64, recursive_entry: bool = false, owner: i64 = -1, foreign_namespace: const u8[:] = "") {
    expect("fn");
    let token = name();
    if owner < 0 { check_top_name(token); }
    else if reserved(token) { fail(token, "reserved method name"); }
    let type_parameters = type_parameter_list();
    if freestanding && type_parameters.count != 0 { fail(token, "freestanding routines cannot be generic"); }
    if owner >= 0 && type_parameters.count != 0 { fail(token, "method-local generics are outside this profile"); }
    if type_parameters.count != 0 && kind != Private && kind != Public {
        fail(token, "foreign signatures cannot have type parameters");
    }
    expect("(");
    var formal_names = [0, 0, 0, 0, 0, 0];
    var types = [0, 0, 0, 0, 0, 0];
    var count = 0;
    var receiver = false;
    if !at(")") {
        while true {
            if count == 6 { fail(token_offset(), "at most six ABI parameters"); }
            let parameter = name();
            if reserved(parameter) { fail(parameter, "reserved parameter name"); }
            for index in count {
                if spelling(formal_names[index]) == spelling(parameter) {
                    fail(parameter, "duplicate parameter");
                }
            }
            formal_names[count] = parameter;
            if owner >= 0 && spelling(parameter) == "self" {
                if count != 0 { fail(parameter, "self must be the first method parameter"); }
                receiver = true;
                types[count] = if accept(":") { read_type() } else { owner };
            } else {
                expect(":");
                types[count] = read_type();
            }
            count++;
            if !accept(",") || at(")") { break; }
        }
    }
    expect(")");
    expect("->");
    let result = read_type();
    if kind == Public && spelling(token) == "main" && count != 0 {
        fail(token, "public main requires zero parameters");
    }
    var first = -1;
    var end = -1;
    var import_module: const u8[:] = "";
    var import_field: const u8[:] = "";
    if kind == Host || kind == HostCallback {
        if foreign_namespace.len != 0 {
            expect("=");
            if lexer.current.kind != StringLiteral { fail(token_offset(), "expected a quoted foreign symbol"); }
            import_module = foreign_namespace;
            import_field = host_binding_name();
        } else if accept("=") {
            import_module = host_binding_name();
            expect(".");
            import_field = host_binding_name();
        }
        item_end();
    } else {
        first = token_offset();
        skip_block();
        end = lexer.previous.end;
    }
    let signature = Signature {
        name: token, parameter_count: count, parameter_types: types, parameter_names: formal_names,
        result: result, kind: if type_parameters.count > 0 { Private } else { kind },
        body: first, body_end: end, runtime_name: "", recursive_entry: recursive_entry, owner: owner, receiver: receiver,
        import_module: import_module, import_field: import_field
    };
    if type_parameters.count == 0 {
        if owner < 0 { declare_name(token, FunctionDeclaration, functions.len); }
        functions.push(signature);
    } else {
        declare_name(token, GenericDeclaration, generic_routines.len);
        generic_routines.push(GenericRoutine { declaration: signature, names: type_parameters.names,
                                              count: type_parameters.count });
    }
}

fn valid_const_name(word: const u8[:]) -> bool {
    return word.len > 0 && word[0] >= 'A' && word[0] <= 'Z';
}

fn read_const_declaration() {
    let token = name();
    check_top_name(token);
    if !valid_const_name(spelling(token)) {
        fail(token, "constant names must start with an uppercase letter (A-Z)");
    }
    var type_syntax = -1;
    if accept(":") { type_syntax = read_type(); }
    expect("=");
    let rhs_start = token_offset();
    if at("[") {
        var depth = 0;
        while lexer.current.kind != End {
            if at("[") { depth++; }
            else if at("]") {
                depth--;
                advance_token();
                if depth == 0 { break; }
                continue;
            }
            advance_token();
        }
        if depth != 0 { fail(rhs_start, "unterminated constant array literal"); }
    } else {
        if accept("-") {
            if !at_number() { fail(token_offset(), "expected numeric literal after '-'"); }
        }
        if lexer.current.kind == End { fail(rhs_start, "expected constant literal"); }
        advance_token();
    }
    let rhs_end = lexer.previous.end;
    item_end();
    declare_name(token, ConstDeclaration, const_decls.len);
    const_decls.push(ConstDecl {
        name: token, type_syntax: type_syntax, rhs_start: rhs_start, rhs_end: rhs_end
    });
}

fn parse_const_scalar(hint: i64) -> i64, u64 {
    let token = token_offset();
    if accept("-") {
        if !at_number() { fail(token_offset(), "expected numeric literal after '-'"); }
        return parse_number_bits(hint, true);
    }
    if at_number() { return parse_number_bits(hint, false); }
    if lexer.current.kind == CharLiteral {
        let cp = decode_char_literal(spelling(token), token);
        advance_token();
        return Int, cp;
    }
    if accept("true") { return Bool, 1; }
    if accept("false") { return Bool, 0; }
    fail(token, "expected constant literal");
    return 0, 0;
}

fn resolve_const_declarations() {
    let context = no_type_bindings();
    for index in const_decls.len {
        let decl = const_decls[index];
        var expected = 0;
        if decl.type_syntax >= 0 {
            expected = resolve_type(decl.type_syntax, context);
            if !(integer_type(expected) || float_type(expected) || expected == Bool || rodata_sequence(expected)) {
                fail(decl.name, "unsupported const type");
            }
        }
        start_lexer(decl.rhs_start, decl.rhs_end);
        let token = token_offset();
        if lexer.current.kind == StringLiteral || lexer.current.kind == BytesLiteral || lexer.current.kind == WideStringLiteral {
            let kind = lexer.current.kind;
            let fixed = kind == BytesLiteral || kind == WideStringLiteral;
            var decoded: u8[>..] = [];
            decode_quoted_literal(spelling(token), kind, token, decoded);
            advance_token();
            if lexer.current.kind != End { fail(token_offset(), "unexpected tokens in const initializer"); }
            let ty = if !fixed { StringType } else { ByteArrayBase + decoded.len };
            if expected != 0 && ty != expected { fail(decl.name, "const type mismatch"); }
            let start = const_blobs.len;
            little(const_blobs, decoded.len, 4);
            const_blobs.append(decoded);
            const_decls[index].ty = ty;
            const_decls[index].blob_start = start;
            const_decls[index].blob_len = const_blobs.len - start;
            const_decls[index].align8 = false;
        } else if accept("[") {
            var elem_hint = if byte_array(expected) || fixed_array(expected) { fixed_array_element(expected) } else { 0 };
            var elem_ty = elem_hint;
            var scalar_vals: u64[>..] = [];
            var string_blobs: u8[>..] = [];
            var string_starts: i64[>..] = [];
            var string_lens: i64[>..] = [];
            while !at("]") {
                let item_tok = token_offset();
                if lexer.current.kind == StringLiteral {
                    if elem_ty == 0 { elem_ty = StringType; }
                    if elem_ty != StringType { fail(item_tok, "mismatched element type in const array"); }
                    var decoded: u8[>..] = [];
                    decode_quoted_literal(spelling(item_tok), StringLiteral, item_tok, decoded);
                    advance_token();
                    string_starts.push(string_blobs.len);
                    string_lens.push(decoded.len);
                    string_blobs.append(decoded);
                } else {
                    let actual_ty, bits = parse_const_scalar(elem_ty);
                    if elem_ty == 0 { elem_ty = actual_ty; }
                    if actual_ty != elem_ty { fail(item_tok, "mismatched element type in const array"); }
                    scalar_vals.push(bits);
                }
                if !accept(",") { break; }
            }
            expect("]");
            if lexer.current.kind != End { fail(token_offset(), "unexpected tokens in const initializer"); }
            let count = if elem_ty == StringType { string_lens.len } else { scalar_vals.len };
            if elem_ty == 0 { fail(token, "empty const array requires an explicit type annotation"); }
            if count > 16777215 { fail(token, "const array exceeds length limit"); }
            let ty = fixed_array_type(elem_ty, count);
            if expected != 0 && ty != expected { fail(decl.name, "const type mismatch"); }
            let start = const_blobs.len;
            little(const_blobs, count, 4);
            var align8 = false;
            if elem_ty == ByteType || elem_ty == Bool {
                for v in scalar_vals { const_blobs.push((v & 0xff) as u8); }
            } else if elem_ty == Int || elem_ty == Signed || elem_ty == Float32 {
                for v in scalar_vals { little(const_blobs, v as i64, 4); }
            } else if elem_ty == UInt64 || elem_ty == Int64 || elem_ty == Float64 {
                align8 = true;
                little(const_blobs, 0, 4);
                for v in scalar_vals {
                    little(const_blobs, (v & 0xffffffff) as i64, 4);
                    little(const_blobs, ((v >> 32) & 0xffffffff) as i64, 4);
                }
            } else if elem_ty == StringType {
                var offset = 4 + count * 4;
                for k in count {
                    little(const_blobs, offset, 4);
                    offset += ((4 + string_lens[k]) + 3) & ~3;
                }
                for k in count {
                    let s_start = string_starts[k];
                    let s_len = string_lens[k];
                    little(const_blobs, s_len, 4);
                    const_blobs.append(string_blobs[s_start..(s_start + s_len)]);
                    let padding = (4 - ((4 + s_len) & 3)) & 3;
                    for _ in padding { const_blobs.push(0); }
                }
            }
            const_decls[index].ty = ty;
            const_decls[index].blob_start = start;
            const_decls[index].blob_len = const_blobs.len - start;
            const_decls[index].align8 = align8;
        } else {
            let ty, bits = parse_const_scalar(expected);
            if lexer.current.kind != End { fail(token_offset(), "unexpected tokens in const initializer"); }
            if expected != 0 && ty != expected { fail(decl.name, "const type mismatch"); }
            const_decls[index].ty = ty;
            const_decls[index].bits = bits;
        }
    }
}

fn emit_const_value(id: i64, token: i64) -> i64 {
    let decl = const_decls[id];
    if decl.blob_start < 0 { return scalar_constant(decl.ty, decl.bits, token); }
    var offset = decl.data_offset;
    if offset < 0 {
        zero_align(literal_data, if decl.align8 { 8 } else { 4 });
        offset = literal_data.len;
        if !fits_unsigned(offset + decl.blob_len + 8, 32) { fail(token, "static data exceeds memory32"); }
        literal_data.append(const_blobs[decl.blob_start..(decl.blob_start + decl.blob_len)]);
        const_decls[id].data_offset = offset;
    }
    return append_instruction(DataAddress, decl.ty, [], offset, 0, token);
}

fn declarations() {
    freestanding = accept("freestanding");
    if freestanding { expect(";"); }
    while lexer.current.kind != End {
        if lexer.current.kind == Feature && !select_feature_declaration() { continue; }
        var has_locality = false;
        if lexer.current.kind == Locality {
            read_locality_directive();
            has_locality = true;
        }
        let public = accept("pub");
        let is_opaque = accept("opaque");
        if is_opaque && !at("struct") && !at("enum") {
            fail(token_offset(), "opaque modifier applies only to struct and enum declarations");
        }
        if public && !is_opaque && !at("record") && !at("root") && !at("struct") && !at("enum") &&
           !at("fn") && !at("recursive") && !at("const") {
            fail(token_offset(), "visibility is not allowed on this declaration");
        }
        if freestanding && (at("record") || at("root") || at("struct") || at("impl")) {
            fail(token_offset(), "freestanding declarations must use scalar storage");
        }
        if has_locality && !at("fn") && !at("recursive") && !at("export") {
            fail(token_offset(), "#locality requires a function declaration");
        }
        if accept("test") {
            if public || freestanding { fail(lexer.previous.start, "test declarations require checked code and no visibility"); }
            if lexer.current.kind != StringLiteral { fail(token_offset(), "expected a test description"); }
            var description: u8[>..] = [];
            decode_quoted_text(lexer.current, description);
            advance_token();
            skip_block();
        } else if accept("record") { read_layout(); }
        else if accept("struct") { read_aggregate(Structure); }
        else if accept("enum") { read_aggregate(Enumeration); }
        else if accept("type") { read_aggregate(Alias); }
        else if accept("const") { read_const_declaration(); }
        else if accept("impl") {
            if public { fail(lexer.previous.start, "implementations cannot be public"); }
            read_implementation();
        }
        else if accept("root") { read_root(); }
        else if accept("extern") {
            if lexer.current.kind == StringLiteral {
                let foreign_namespace = host_binding_name();
                expect("{");
                while !accept("}") { read_signature(Host, false, -1, foreign_namespace); }
            } else {
                let kind = if accept("callback") { HostCallback } else { Host };
                read_signature(kind);
            }
        } else if accept("export") { read_signature(Export); }
        else if accept("callback") { read_signature(Callback); }
        else if accept("recursive") { read_signature(if public { Public } else { Private }, true); }
        else if at("fn") { read_signature(if public { Public } else { Private }); }
        else { fail(token_offset(), "expected a declaration"); }
    }
    if signed_literals && !freestanding {
        install_enum("Option", "enum Option<t> {\n  None\n  Some(t)\n}\n");
        install_enum("Result", "enum Result<t, e> {\n  Ok(t)\n  Err(e)\n}\n");
    }
    for declaration, index in aggregate_decls {
        if declaration.parameter_count == 0 {
            resolve_aggregate(index, [0, 0, 0, 0, 0, 0], declaration.name);
        }
    }
    resolve_const_declarations();
    for index in functions.len {
        let item = functions[index];
        if item.kind == Runtime { continue; }
        var context = no_type_bindings();
        if item.owner >= 0 {
            let owner = resolve_type(item.owner, context);
            context.owner = owner;
            functions[index].owner = owner;
            let method_name = intern_source_text(spelling(item.name));
            if !method_names.insert(MethodKey { owner: owner, name: method_name }, index) {
                fail(item.name, "duplicate method");
            }
        }
        let local = item.kind == Private || item.kind == Public;
        for parameter in item.parameter_count {
            let ty = resolve_type(item.parameter_types[parameter], context);
            let checked_array = array_reference(ty) && item.kind == Host && item.import_module == "rt" &&
                item.import_field.len >= 3 && item.import_field[0..3] == "ds_";
            let eff = repr_type(ty);
            if !local && !checked_array && (is_dynamic(eff) || rodata_sequence(eff) || vector_type(eff) || array_reference(eff)) {
                fail(item.parameter_names[parameter], "foreign and exported parameters must be scalar");
            }
            if item.receiver && parameter == 0 && ty != context.owner {
                fail(item.parameter_names[parameter], "self type must match its implementation");
            }
            functions[index].parameter_types[parameter] = ty;
        }
        let result = resolve_type(item.result, context);
        let eff = repr_type(result);
        if !local && (rodata_sequence(eff) || vector_type(eff) || array_reference(eff)) { fail(item.name, "foreign and exported results must be scalar"); }
        if item.kind == Callback && result != Int { fail(item.name, "callback result must be u32"); }
        if is_dynamic(eff) && (!local || item.parameter_count == 6) {
            fail(item.name, "dynamic result requires a local signature and a destination parameter");
        }
        functions[index].result = result;
    }
    for index in functions.len {
        if functions[index].kind != Runtime { check_raw_signature(index); }
    }
}

fn install_enum(name: const u8[:], declaration: const u8[:]) {
    if top_names.contains(name) { return; }
    source_suffix.push(0x0a);
    let start = source_length();
    source_suffix.append(declaration);
    if (debug_profile & 3) != 0 {
        add_debug_source(if name == "Option" { "<prelude:Option>" } else { "<prelude:Result>" },
                         start, source_length(), true);
    }
    start_lexer(start, source_length());
    expect("enum");
    read_aggregate(Enumeration);
}

fn bound_name(token: i64) -> i64 {
    let binding = bound_names.get(spelling(token));
    return if binding { binding } else { -1 };
}

fn push_binding(item: Binding, parameter: bool = false) {
    var binding = item;
    let index = bindings.len;
    if binding.name >= 0 {
        let word = spelling(binding.name);
        let previous = bound_names.get(word);
        binding.previous = if previous { previous } else { -1 };
        bound_names.insert(word, index);
    }
    if debug_recording { debug_bind(binding, parameter); }
    bindings.push(binding);
}

fn resize_bindings(limit: i64) {
    while bindings.len > limit {
        let binding = bindings[bindings.len - 1];
        if binding.name >= 0 {
            let word = spelling(binding.name);
            if binding.previous >= 0 { bound_names.insert(word, binding.previous); }
            else { bound_names.remove(word); }
        }
        if debug_recording {
            debug_binding_event(DebugLifetimeEnd, bindings.len - 1, lexer.previous.end);
            debug_active_bindings.pop();
        }
        bindings.pop();
    }
}

fn lookup(token: i64) -> i64 {
    let binding = bound_name(token);
    if binding < 0 { fail(token, "unknown local"); }
    binding
}

fn require_type(value: i64, ty: i64, token: i64) {
    if value < 0 || values[value].ty != ty { fail(token, "type mismatch"); }
}

fn root_argument() -> i64 {
    let token = name();
    let root = root_named(token);
    if root < 0 { fail(token, "unknown tape root"); }
    root
}

recursive fn expression(minimum: i64) -> i64 {
    return typed_expression(minimum, 0, false);
}

struct PendingOperator { precedence: i64, token: i64, left: i64 }

fn operator_precedence(word: const u8[:]) -> i64 {
    if word == "||" { return 1; }
    if word == "&&" { return 2; }
    if word == "|" { return 3; }
    if word == "^" { return 4; }
    if word == "&" { return 5; }
    if word == "==" || word == "!=" { return 6; }
    if word == "<" || word == "<=" || word == ">" || word == ">=" || word == "is" { return 7; }
    if word == "<<" || word == ">>" { return 8; }
    if word == "+" || word == "-" { return 9; }
    if word == "*" || word == "/" || word == "%" { return 10; }
    if word == "**" { return 11; }
    0
}

fn reduce_operator(pending: PendingOperator, right: i64, start: i64) -> i64 {
    let left = pending.left;
    let token = pending.token;
    let word = spelling(token);
    let left_type = values[left].ty;
    let equality = word == "==" || word == "!=";
    if equality && byte_sequence(left_type) && byte_sequence(values[right].ty) {
        let left_bits, left_known = known_bits(left);
        let right_bits, right_known = known_bits(right);
        if !(left_known && left_bits == 0) && !(right_known && right_bits == 0) {
            fail(token, "byte sequence comparisons require a null operand");
        }
        let value = if left_known && left_bits == 0 { right } else { left };
        let is_null = append_instruction(IsNull, Bool, [value], 0, 0, token);
        if word == "==" { return is_null; }
        let zero = scalar_constant(Bool, 0, token);
        return append_instruction(Equal, Bool, [is_null, zero], 0, 0, token);
    }
    if !integer_type(left_type) && !float_type(left_type) && !(equality && (left_type == Bool || array_reference(left_type))) {
        fail(token, "operator requires scalar operands");
    }
    require_type(right, left_type, token);
    let sign = if signed_type(left_type) { 1 } else { 0 };
    if word == "**" {
        if !integer_type(left_type) || left_type == ByteType { fail(token, "power requires 32- or 64-bit integers"); }
        let mode = constant(sign, token);
        let runtime = if wide_scalar(left_type) { rt_power64 } else { rt_power };
        return call(runtime, left_type, [left, right, mode], token);
    }
    if word == "/" || word == "%" {
        if float_type(left_type) {
            if word == "%" { fail(token, "integer remainder requires integer operands"); }
        } else {
            if sign != 0 {
                let reduced = signed_power_division(left, right, word == "%", token);
                if reduced >= 0 { return reduced; }
            }
            append_instruction(CheckNonZero, 0, [right], 0, 0, token);
            if word == "/" && sign != 0 { append_instruction(CheckDivisionOverflow, 0, [left, right], 0, 0, token); }
        }
        return append_instruction(if word == "/" { Divide } else { Remainder }, left_type, [left, right], sign, 0, token);
    }
    let op = if word == "+" { Add } else if word == "-" { Subtract }
             else if word == "*" { Multiply } else if word == "==" { Equal }
             else if word == "!=" { NotEqual } else if word == "<" { Less }
             else if word == "<=" { LessEqual } else if word == ">" { Greater }
             else if word == ">=" { GreaterEqual } else if word == "&" { BitAnd }
             else if word == "|" { BitOr } else if word == "^" { BitXor }
             else if word == "<<" { ShiftLeft } else { ShiftRight };
    if float_type(left_type) && (op == BitAnd || op == BitOr || op == BitXor || op == ShiftLeft || op == ShiftRight) {
        fail(token, "bitwise operators require integer operands");
    }
    if integer_type(left_type) {
        let reassociated = reassociate_wrapping(op, left, right, token, start);
        if reassociated >= 0 { return reassociated; }
    }
    let ty = if op >= Equal && op <= GreaterEqual { Bool } else { left_type };
    append_instruction(op, ty, [left, right], sign, 0, token)
}

// Alternate between reading a value and reading an operator. Pending
// precedences increase unless a right-associative power is pending.
recursive fn typed_expression(minimum: i64, hint: i64, soft: bool, write_field: bool = false,
                              stop_at_is: bool = false) -> i64 {
    // Aggregate projections can be exposed later by object-slot forwarding.
    // This eager rewrite considers producers in the current expression.
    let start = tape.len;
    var value = unary(hint, soft, write_field);
    if value < 0 { return -1; }
    var stack = [PendingOperator { precedence: 0, token: 0, left: 0 }; 64];
    var top = 0;
    while soft || !new_line() {
        let token = token_offset();
        let word = spelling(token);
        let precedence = operator_precedence(word);
        if precedence < minimum || (stop_at_is && word == "is") { break; }
        while top > 0 && (stack[top - 1].precedence > precedence ||
                         (stack[top - 1].precedence == precedence && word != "**")) {
            top--;
            let operator = stack[top];
            if operator.precedence == precedence && (precedence == 6 || precedence == 7) {
                fail(token, "comparison operators cannot be chained");
            }
            value = reduce_operator(operator, value, start);
        }
        advance_token();
        if word == "&&" || word == "||" {
            value = logical_rhs(value, word == "&&", precedence + 1, soft, token);
        } else if word == "is" {
            value = pattern_test(value, token);
        } else {
            if top == stack.len { fail(token, "operator nesting exceeds 64"); }
            stack[top] = PendingOperator { precedence: precedence, token: token, left: value };
            top++;
            value = unary(values[value].ty, soft);
            if value < 0 { fail(token, "operand has no value"); }
        }
    }
    while top > 0 {
        top--;
        value = reduce_operator(stack[top], value, start);
    }
    value
}

recursive fn unary(hint: i64, soft: bool, write_field: bool = false) -> i64 {
    let token = token_offset();
    if expression_nesting == 256 { fail(token, "expression is nested too deeply"); }
    expression_nesting++;
    defer expression_nesting--;
    if accept("-") {
        if at_number() { return number_value(hint, true); }
        let value = unary(hint, soft);
        if value < 0 || (!integer_type(values[value].ty) && !float_type(values[value].ty)) {
            fail(token, "negation requires a number");
        }
        return append_instruction(Negate, values[value].ty, [value], 0, 0, token);
    }
    if accept("+") {
        let value = unary(hint, soft);
        if value < 0 || (!integer_type(values[value].ty) && !float_type(values[value].ty)) {
            fail(token, "unary plus requires a number");
        }
        return value;
    }
    if accept("&") { return primary(0, soft, false, token); }
    if accept("!") {
        let value = unary(Bool, soft);
        require_type(value, Bool, token);
        let zero = append_instruction(Constant, Bool, [], 0, 0, token);
        return append_instruction(Equal, Bool, [value, zero], 0, 0, token);
    }
    primary(hint, soft, write_field)
}

fn unit_value(token: i64) -> i64 {
    return append_instruction(Constant, Unit, [], 0, 0, token);
}

fn int_argument() -> i64 {
    let token = token_offset();
    let value = typed_expression(1, Int, true);
    require_type(value, Int, token);
    value
}

fn layout_argument() -> i64 {
    let token = name();
    let layout = layout_named(token);
    if layout < 0 { fail(token, "expected an exact record layout"); }
    layout
}

fn read_field(root: i64, id: i64, field_token: i64, token: i64) -> i64 {
    let layout_id = roots[root].layout;
    let field = field_named(layout_id, field_token);
    let reference = if values[id].ty == Int { append_instruction(RootCheck, ReferenceBase + root, [id], root, 0, token) } else { id };
    let address = append_instruction(RecordAddress, RecordAddressType, [reference], root, field, token);
    let stored = fields[field];
    let op = match stored.width { 1 => Load8, 2 => Load16, 4 => Load32, _ => Load64 };
    return append_instruction(op, if stored.width == 8 { UInt64 } else { Int }, [address], stored.offset, root, token);
}

fn tape_builtin(token: i64) -> i64 {
    let word = spelling(token);
    if word == "read" {
        let reference = expression(1);
        if reference < 0 || !owner_reference(values[reference].ty) { fail(token, "expected a tape reference"); }
        let root = values[reference].ty - ReferenceBase;
        expect(",");
        return read_field(root, reference, name(), token);
    }
    let root = root_argument();
    let root_value = constant(root, token);
    if word == "length" { return call(rt_length, Int, [root_value], token); }
    let layout = layouts[roots[root].layout];
    let stride = constant(layout.size, token);
    expect(",");
    if word == "append" {
        var contents = [0, 0, 0, 0, 0];
        for index in layout.count {
            if index > 0 { expect(","); }
            let ty = if fields[layout.first + index].width == 8 { UInt64 } else { Int };
            contents[index] = typed_expression(1, ty, true);
            require_type(contents[index], ty, token);
        }
        // Validate every field before growing or modifying the destination.
        for index in layout.count {
            let width = fields[layout.first + index].width;
            if width < 4 {
                let maximum = constant(if width == 1 { 255 } else { 65535 }, token);
                let fits = append_instruction(LessEqual, Bool, [contents[index], maximum], 0, 0, token);
                append_instruction(CheckTrue, 0, [fits], 0, 0, token);
            }
        }
        let capacity = constant(roots[root].capacity, token);
        let id = call(rt_reserve, Int, [root_value, stride, capacity], token);
        for index in layout.count {
            let field = layout.first + index;
            let stored = fields[field];
            let address = append_instruction(RecordAddress, RecordAddressType, [id], root, field, token);
            let op = match stored.width { 1 => Store8, 2 => Store16, 4 => Store32, _ => Store64 };
            append_instruction(op, 0, [address, contents[index]], stored.offset, root, token);
        }
        return id;
    }
    let id = int_argument();
    if word == "borrow" { return append_instruction(RootCheck, ReferenceBase + root, [id], root, 0, token); }
    if word == "emit" { return call(rt_emit, Int, [root_value, id, stride], token); }
    expect(",");
    return read_field(root, id, name(), token);
}

fn code_intrinsic(word: const u8[:]) -> bool {
    return word == "code_alloc" || word == "code_write_stub" || word == "code_publish" ||
           word == "code_call" || word == "code_unlease" || word == "code_release";
}

fn native_capability(token: i64) -> i64 {
    if !native_target { fail(token, "native code publication is unavailable in wasm32"); }
    let word = spelling(token);
    if word == "code_alloc" { return call(rt_code_alloc, CodePage, [], token); }
    let handle = expression(1);
    let execute = word == "code_call" || word == "code_unlease";
    require_type(handle, if execute { CodeLease } else { CodePage }, token);
    if word == "code_publish" { return call(rt_code_publish, CodeLease, [handle], token); }
    if word == "code_unlease" { return call(rt_code_unlease, Int, [handle], token); }
    if word == "code_release" { return call(rt_code_release, Int, [handle], token); }
    expect(",");
    if word == "code_call" { return call(rt_code_call, Int, [handle, int_argument()], token); }
    let entry_token = name();
    let entry = function_named(entry_token);
    if spelling(entry_token) != "bridge_entry" || entry < 0 ||
       functions[entry].kind != Export || functions[entry].parameter_count != 1 ||
       functions[entry].parameter_types[0] != Int || functions[entry].result != Int {
        fail(entry_token, "stub requires export fn bridge_entry(value: u32) -> u32");
    }
    expect(",");
    return call(rt_code_write_stub, Int, [handle, int_argument()], token);
}

fn intrinsic(token: i64, hint: i64) -> i64 {
    let word = spelling(token);
    let vector_op = vector_intrinsic(word);
    if vector_op != 0 { return parse_vector_intrinsic(vector_op, token, hint); }
    if word == "append" || word == "load" || word == "borrow" || word == "read" ||
       word == "length" || word == "emit" { return tape_builtin(token); }
    if word == "size" || word == "align" || word == "offset" {
        let layout = layout_argument();
        if word == "size" { return constant(layouts[layout].size, token); }
        if word == "align" { return constant(layouts[layout].alignment, token); }
        expect(",");
        return constant(fields[field_named(layout, name())].offset, token);
    }
    if word == "array" { return call(rt_array, Array, [], token); }
    if word == "depth" { return call(rt_depth, Int, [], token); }
    if word == "signed_less" {
        let left = int_argument();
        expect(",");
        return append_instruction(Less, Bool, [left, int_argument()], 1, 0, token);
    }
    if word == "assert" {
        let value = expression(1);
        require_type(value, Bool, token);
        append_instruction(CheckTrue, 0, [value], 0, 0, token);
        return constant(1, token);
    }
    if code_intrinsic(word) { return native_capability(token); }
    if word == "u32_from_u8" {
        let value = typed_expression(1, ByteType, true);
        require_type(value, ByteType, token);
        return append_instruction(ExtractLow32, Int, [value], 0, 0, token);
    }
    if word == "u32_pair" {
        let low = int_argument();
        expect(",");
        let high = int_argument();
        return append_instruction(Join64, UInt64, [low, high], 0, 0, token);
    }
    if word == "u32_low" || word == "u32_high" {
        let value = typed_expression(1, UInt64, true);
        require_type(value, UInt64, token);
        return append_instruction(if word == "u32_low" { ExtractLow32 } else { ExtractHigh32 },
                                  Int, [value], 0, 0, token);
    }
    let value = expression(1);
    if word == "share" {
        if owner_reference(values[value].ty) || array_reference(values[value].ty) {
            fail(token, "ordinary owner reference cannot cross agents");
        }
        fail(token, "shared storage is unavailable in this profile");
    }
    if word == "ref_get" || word == "ref_set" {
        if value < 0 || !element_reference(values[value].ty) { fail(token, "expected an array element reference"); }
        let ty = values[value].ty - ArrayRefBase;
        if word == "ref_get" { return call(if wide_scalar(ty) { rt_ref_get64 } else { rt_ref_get }, ty, [value], token); }
        expect(",");
        let replacement = typed_expression(1, ty, true);
        require_type(replacement, ty, token);
        return call(if wide_scalar(ty) { rt_ref_set64 } else { rt_ref_set }, ty, [value, replacement], token);
    }
    let ty = if value >= 0 { values[value].ty } else { 0 };
    let element = receiver_element(ty);
    let view = borrowed_array(ty);
    if element == 0 { fail(token, "expected an array"); }
    if word == "array_length" { return call(array_length(element, view), Int, [value], token); }
    expect(",");
    if word == "array_push" {
        let item = typed_expression(1, element, true);
        require_type(item, element, token);
        return call(array_push(element, view), Int, [value, item], token);
    }
    let item = array_index();
    if word == "array_ref" { return borrow_array_element(value, item, element, token); }
    if word == "array_get" { return call(array_get(element, view), element, [value, item], token); }
    expect(",");
    let replacement = typed_expression(1, element, true);
    require_type(replacement, element, token);
    return call(array_set(element, view), element, [value, item, replacement], token);
}

fn source_call(token: i64, hint: i64) -> i64 {
    if builtin(spelling(token)) { return intrinsic(token, hint); }
    let declaration = aggregate_named(token);
    if declaration >= 0 && aggregate_decls[declaration].kind == Structure {
        let ty = aggregate_for_constructor(declaration, hint, token);
        if !shapes[ty - CompositeBase].array_wrapper { fail(token, "use Type::{ ... } to construct a struct"); }
        let form = shape_forms[shapes[ty - CompositeBase].first];
        let wrapped = shape_fields[form.first].ty;
        let array = typed_expression(1, wrapped, true);
        require_type(array, wrapped, token);
        return append_instruction(Rebrand, ty, [array], 0, 0, token);
    }
    let id = function_named(token);
    if id < 0 { fail(token, "unknown function"); }
    resolved_call(id, token)
}

fn resolved_call(id: i64, token: i64, receiver: i64 = -1) -> i64 {
    let signature = functions[id];
    if signature.kind == Callback { fail(token, "callback entry may only be called by its host"); }
    var args = [0; 6];
    let first = if receiver >= 0 { 1 } else { 0 };
    if receiver >= 0 {
        if signature.parameter_count == 0 { fail(token, "wrong number of arguments"); }
        require_type(receiver, signature.parameter_types[0], token);
        args[0] = receiver;
    }
    for index in first..signature.parameter_count {
        if index > first { expect(","); }
        if at(")") { fail(token_offset(), "wrong number of arguments"); }
        let arg = typed_expression(1, signature.parameter_types[index], true);
        require_type(arg, signature.parameter_types[index], token);
        args[index] = arg;
    }
    if signature.parameter_count > first { accept(","); }
    if !at(")") { fail(token_offset(), "wrong number of arguments"); }
    emit_source_call(id, args, token)
}

fn emit_source_call(source_id: i64, input: i64[6], token: i64) -> i64 {
    let id = specialize_call_value(source_id, input);
    if !debug_optimization() && freestanding && emit_argument_regions && raw_inline_candidate(id) {
        return emit_raw_inline_body(id, input, token, 2 * RawInlineRows);
    }
    if !debug_optimization() && emit_argument_regions && id < inline_bodies.len && inline_bodies[id].cost > 0 {
        return emit_inline_body(id, input, token);
    }
    let signature = functions[id];
    var args = input;
    var count = signature.parameter_count;
    let result = if is_dynamic(signature.result) { alloc_value(signature.result, token) }
                 else { -1 };
    if result >= 0 { args[count] = result; count++; }

    // Take copies only after arguments have been evaluated. The call-scoped
    // mark is above the result destination and below every argument copy.
    var mark = -1;
    for index in signature.parameter_count {
        if (index != 0 || !signature.receiver) && is_dynamic(signature.parameter_types[index]) {
            if mark < 0 { mark = call(rt_mark, Int, [], token); }
            let region = if emit_argument_regions { signature.parameter_regions[index] } else { 0 };
            args[index] = if region != 0 { copy_parameter_region(args[index], region, token) }
                          else { call(rt_copy, signature.parameter_types[index], [args[index]], token) };
        }
    }
    let foreign = !freestanding && (signature.kind == Host || signature.kind == HostCallback);
    if foreign {
        let permitted = constant(if signature.kind == HostCallback { 1 } else { 0 }, token);
        call(rt_enter, 0, [permitted], token);
    }
    let void_foreign = foreign_void(signature);
    if debug_recording { debug_call(token, id); }
    let returned = call(id, if void_foreign { 0 } else { signature.result }, args[0..count], token);
    if foreign { call(rt_leave, 0, [], token); }
    if mark >= 0 { call(rt_restore, 0, [mark], token); }
    if void_foreign {
        let unit = unit_value(token);
        return if signature.result != Unit { append_instruction(Rebrand, signature.result, [unit], 0, 0, token) }
               else { unit };
    }
    return if result >= 0 { result } else { returned };
}

fn primary(hint: i64, soft: bool, write_field: bool, borrow: i64 = -1) -> i64 {
    let token = token_offset();
    var value = -1;
    if lexer.current.kind == StringLiteral || lexer.current.kind == BytesLiteral || lexer.current.kind == WideStringLiteral {
        value = quoted_value(hint);
    } else if lexer.current.kind == CharLiteral {
        value = char_value();
    } else if at_number() {
        value = number_value(hint, false);
    } else if accept("null") {
        value = scalar_constant(if byte_sequence(hint) { hint } else { StringType }, 0, token);
    } else if accept("true") || accept("false") {
        let bit = if spelling(token) == "true" { 1 } else { 0 };
        value = append_instruction(Constant, Bool, [], bit, 0, token);
    } else if accept("if") { value = if_value(hint, token); }
    else if accept("match") { value = match_value(hint, token); }
    else if accept("(") { value = product_expression(hint, token); }
    else if accept("[") { value = if byte_array(hint) { byte_array_value(hint, token) } else { array_expression(hint, token) }; }
    else if at("{") && shape_type(hint) {
        let shape = shapes[hint - CompositeBase];
        if shape.declaration < 0 || aggregate_decls[shape.declaration].kind != Structure {
            fail(token, "an object literal requires a struct type");
        }
        value = alloc_value(hint, token);
        named_constructor(value, shape_forms[shape.first], token);
    } else {
        let id = name();
        let continues = soft || !new_line();
        let qualified = continues && at("::");
        let invocation = continues && at("(");
        let generic = if qualified || invocation { generic_named(id) } else { -1 };
        if continues && (qualified || at("<")) && (spelling(id) == "reinterpret" || spelling(id) == "simd_splat") {
            value = parse_typed_vector_intrinsic(id);
        } else if generic >= 0 {
            if invocation { advance_token(); }
            value = parse_generic_call(generic, hint, qualified, id);
        } else if qualified { value = qualified_value(id, hint); }
        else if shape_type(hint) && bound_name(id) < 0 && function_named(id) < 0 &&
                (aggregate_named(id) < 0 || aggregate_decls[aggregate_named(id)].kind == Enumeration) &&
                !builtin(spelling(id)) && enum_type(hint) {
            value = construct(hint, shape_named_form(hint, id), id);
        } else if invocation {
            advance_token();
            value = source_call(id, hint);
            expect(")");
        } else {
            let local_id = bound_name(id);
            if local_id >= 0 { value = bindings[local_id].value; }
            else {
                let cid = const_named(id);
                if cid >= 0 { value = emit_const_value(cid, id); }
                else { value = bindings[lookup(id)].value; }
            }
        }
    }
    while value >= 0 && (at(".") || soft || !new_line()) {
        if at(".") {
            let receiver = values[value].ty;
            let view = borrowed_array(receiver);
            let element = receiver_element(receiver);
            if element > 0 {
                expect(".");
                let member = name();
                let word = spelling(member);
                let call_next = (soft || !new_line()) && (at("(") || at("::"));
                if !call_next && (word == "len" || word == "length") {
                    value = call(array_length(element, view), Int, [value], member);
                } else if (soft || !new_line()) && at("(") && word == "push" {
                    expect("(");
                    let item = typed_expression(1, element, true);
                    require_type(item, element, member);
                    expect(")");
                    let index = call(array_push(element, view), Int, [value, item], member);
                    value = append_instruction(Add, Int, [index, constant(1, member)], 0, 0, member);
                } else if call_next {
                    value = receiver_call(value, member, hint);
                } else { fail(member, "unknown array member"); }
            } else if byte_sequence(values[value].ty) {
                expect(".");
                let member = name();
                let call_next = (soft || !new_line()) && (at("(") || at("::"));
                if !call_next && (spelling(member) == "len" || (byte_array(values[value].ty) && spelling(member) == "length")) {
                    value = byte_length(value, token);
                } else if call_next {
                    value = receiver_call(value, member, hint);
                } else { fail(member, "unknown byte-sequence member"); }
            } else if fixed_array(values[value].ty) {
                expect(".");
                let member = name();
                let call_next = (soft || !new_line()) && (at("(") || at("::"));
                if !call_next && (spelling(member) == "len" || spelling(member) == "length") {
                    value = constant(fixed_array_length(values[value].ty), member);
                } else if call_next {
                    value = receiver_call(value, member, hint);
                } else { fail(member, "unknown fixed-array member"); }
            } else { value = field_access(value, soft, write_field, hint); }
        }
        else if accept("[") {
            if byte_sequence(values[value].ty) {
                if borrow >= 0 { fail(borrow, "cannot borrow an immutable byte sequence"); }
                let index = array_index();
                expect("]");
                if !new_line() && at("=") { fail(token_offset(), "byte sequences are immutable"); }
                let length = byte_length(value, token);
                append_instruction(CheckBounds, 0, [index, length], 0, 0, token);
                let address = append_instruction(ByteAddress, ByteAddressType, [value, index], 0, 0, token);
                value = append_instruction(Load8, ByteType, [address], 4, roots.len + 1, token);
                continue;
            }
            if fixed_array(values[value].ty) {
                if borrow >= 0 { fail(borrow, "cannot borrow an immutable fixed array"); }
                let arr_ty = values[value].ty;
                let elem = fixed_array_element(arr_ty);
                let count = fixed_array_length(arr_ty);
                let index = array_index();
                expect("]");
                if !new_line() && at("=") { fail(token_offset(), "fixed arrays are immutable"); }
                append_instruction(CheckBounds, 0, [index, constant(count, token)], 0, 0, token);
                let idx_ty = values[index].ty;
                if elem == Bool {
                    let address = append_instruction(ByteAddress, ByteAddressType, [value, index], 0, 0, token);
                    value = append_instruction(Load8, Bool, [address], 4, roots.len + 1, token);
                } else if elem == Int || elem == Signed || elem == Float32 {
                    let off = append_instruction(ShiftLeft, idx_ty, [index, scalar_constant(idx_ty, 2, token)], 0, 0, token);
                    let address = append_instruction(ByteAddress, ByteAddressType, [value, off], 0, 0, token);
                    value = append_instruction(Load32, elem, [address], 4, roots.len + 1, token);
                } else if elem == UInt64 || elem == Int64 || elem == Float64 {
                    let off = append_instruction(ShiftLeft, idx_ty, [index, scalar_constant(idx_ty, 3, token)], 0, 0, token);
                    let address = append_instruction(ByteAddress, ByteAddressType, [value, off], 0, 0, token);
                    value = append_instruction(Load64, elem, [address], 8, roots.len + 1, token);
                } else {
                    let off = append_instruction(ShiftLeft, idx_ty, [index, scalar_constant(idx_ty, 2, token)], 0, 0, token);
                    let slot = append_instruction(ByteAddress, ByteAddressType, [value, off], 0, 0, token);
                    let delta = append_instruction(Load32, Int, [slot], 4, roots.len + 1, token);
                    value = append_instruction(ByteAddress, StringType, [value, delta], 0, 0, token);
                }
                continue;
            }
            let receiver = values[value].ty;
            let view = borrowed_array(receiver);
            let element = receiver_element(receiver);
            if element == 0 { fail(token_offset(), "indexing requires an array"); }
            let index = array_index();
            expect("]");
            if borrow >= 0 { return borrow_array_element(value, index, element, borrow); }
            if !new_line() && accept("=") {
                if !write_field { fail(token, "an index assignment must be a block item"); }
                let replacement = typed_expression(1, element, false);
                require_type(replacement, element, token);
                call(array_set(element, view), 0, [value, index, replacement], token);
                return unit_value(token);
            }
            value = call(array_get(element, view), element, [value, index], token);
        } else { break; }
    }
    if borrow >= 0 {
        if value >= 0 && array_element(values[value].ty) > 0 {
            return call(rt_borrow_array, ArrayBorrowBase + values[value].ty, [value], borrow);
        }
        fail(borrow, "expected an array or indexed array element after &");
    }
    value
}

fn snapshot(count: i64) -> Snapshot {
    let first = saved_values.len;
    for index in count { saved_values.push(bindings[index].value); }
    return Snapshot { first: first, count: count };
}

fn recover(snapshot: Snapshot) {
    for index in snapshot.count { bindings[index].value = saved_values[snapshot.first + index]; }
}

fn snapshot_phis(id: i64, snap: Snapshot) {
    let first = phi_values.len;
    blocks[id].phi_first = first;
    for index in snap.count {
        if !bindings[index].mutable { continue; }
        let value = saved_values[snap.first + index];
        phi_values.push(add_value(values[value].ty, id, -1));
        phi_bindings.push(index);
    }
    blocks[id].phi_count = phi_values.len - first;
}

fn use_phis(id: i64) {
    let offset = blocks[id].phi_first;
    for index in offset..(offset + blocks[id].phi_count) {
        let binding = phi_bindings[index];
        if binding >= 0 {
            bindings[binding].value = phi_values[index];
            if debug_recording { debug_binding_event(DebugMerge, binding, lexer.previous.end, phi_values[index]); }
        }
    }
}

fn connect(id: i64, snap: Snapshot, token: i64) {
    connect_with_result(id, snap, -1, token);
}

fn connect_with_result(id: i64, snap: Snapshot, result: i64, token: i64) {
    let start = edge_values.len;
    let first = blocks[id].phi_first;
    let count = blocks[id].phi_count;
    for index in first..(first + count) {
        let binding = phi_bindings[index];
        edge_values.push(if binding >= 0 { saved_values[snap.first + binding] } else { result });
    }
    append_instruction(Jump, 0, [], id, start, token, count);
}

fn forward_result_destination(value: i64) -> bool {
    if values[value].block_id != current { return false; }
    let definition = values[value].definition;
    if definition < 0 { return false; }
    let allocation = tape[definition];
    if allocation.op != ObjectAlloc || allocation.b != 0 { return false; }
    var site = tape.len - 1;
    let last = tape[site];
    if last.op == Call && last.a == rt_restore { site--; }
    if site <= definition { return false; }
    let call = tape[site];
    if call.op != Call || call.count == 0 || operand(call, call.count - 1) != value {
        return false;
    }
    let callee = functions[call.a];
    if callee.kind != Private || call.count != callee.parameter_count + 1 ||
       callee.result != values[value].ty || callee.recursive_entry {
        return false;
    }
    // Keep the original allocation at its original size and position.
    tape[definition].c = 1;
    inputs[call.c + call.count - 1] = result_destination as u32;
    true
}

fn finish_return(value: i64, token: i64) {
    let result = functions[function_id].result;
    if owner_reference(values[value].ty) { fail(token, "owner reference cannot escape in a return"); }
    if values[value].ty == CodePage || values[value].ty == CodeLease {
        fail(token, "native code capability cannot escape in a return");
    }
    require_type(value, result, token);
    var out = value;
    if is_dynamic(result) {
        if !forward_result_destination(value) { call(rt_replace, 0, [result_destination, value], token); }
        out = result_destination;
    }
    if debug_recording { debug_event(DebugReturn, token, -1, out); }
    if !freestanding { call(rt_restore, 0, [scratch_mark], token); }
    if functions[function_id].recursive_entry { call(rt_recur_leave, 0, [], token); }
    append_instruction(Return, 0, [out], 0, 0, token);
}

recursive fn while_statement(token: i64, allow_version: bool = true) {
    let opening = lexer;
    let prefix = loop_prefix();
    let state = snapshot(bindings.len);
    let head = new_block();
    let body = new_block();
    let no = new_block();
    let done = new_block();
    snapshot_phis(head, state);
    snapshot_phis(done, state);
    connect(head, state, token);
    let saved_end = state.first + state.count;
    begin_block(head);
    use_phis(head);
    let condition = expression(1);
    require_type(condition, Bool, token);
    branch(condition, body, no, token);
    begin_block(no);
    connect(done, snapshot(state.count), token);
    saved_values.resize(saved_end);
    begin_block(body);
    loops.push(Loop { header: head, leave: done, bindings: state.count });
    block_value(0);
    loops.resize(loops.len - 1);
    if current >= 0 { connect(head, snapshot(state.count), token); }
    saved_values.resize(saved_end);
    if allow_version && !debug_optimization() {
        let bytes, limit = loop_version_inputs(prefix, head, body, done);
        if bytes >= 0 {
            replace_loop(prefix);
            recover(state);
            let nonnull = new_block();
            let fast = new_block();
            let slow = new_block();
            let join = new_block();
            snapshot_phis(join, state);
            let absent = append_instruction(IsNull, Bool, [bytes], 0, 0, token);
            branch(absent, slow, nonnull, token);
            begin_block(nonnull);
            let length = byte_length(bytes, token);
            branch(append_instruction(Less, Bool, [limit, length], 0, 0, token), fast, slow, token);
            begin_block(fast);
            lexer = opening;
            while_statement(token, false);
            connect(join, snapshot(state.count), token);
            saved_values.resize(saved_end);
            recover(state);
            begin_block(slow);
            lexer = opening;
            while_statement(token, false);
            connect(join, snapshot(state.count), token);
            saved_values.resize(state.first);
            begin_block(join);
            use_phis(join);
            return;
        }
    }
    saved_values.resize(state.first);
    if !debug_optimization() {
        if allow_version && optimize_while(prefix, head, body, done, token) { return; }
        hoist_byte_bound(prefix, head);
        hoist_loop_arithmetic(prefix, body);
    }
    begin_block(done);
    use_phis(done);
}

struct GuardCallCheck { token: i64, callee: i64 }
struct GuardFnEdge { caller: i64, callee: i64 }
var guard_call_checks: GuardCallCheck[>..<] = [];

fn guard_runtime_pure(callee: i64) -> bool {
    return callee == rt_array_length || callee == rt_array_length64 ||
           callee == rt_get || callee == rt_get64 ||
           callee == rt_view_len || callee == rt_view_len64 ||
           callee == rt_view_get || callee == rt_view_get64 ||
           callee == rt_ref_get || callee == rt_ref_get64;
}

fn verify_guard_condition_purity(start_len: i64, token: i64) {
    var index = start_len;
    while index < tape.len {
        let node = tape[index];
        if node.op == ObjectAlloc || node.op == SlotStore || memory_store(node.op) ||
           node.op == CheckTrue || node.op == Return {
            fail(token, "guard condition must be pure");
        }
        if (node.op == Jump || node.op == Branch) &&
           blocks[node.a as i64].first >= 0 && blocks[node.a as i64].first <= index {
            fail(token, "guard condition must be pure");
        }
        if node.op == Branch &&
           blocks[node.b as i64].first >= 0 && blocks[node.b as i64].first <= index {
            fail(token, "guard condition must be pure");
        }
        if node.op == Call {
            let callee = node.a as i64;
            if callee < functions.len {
                let fn_kind = functions[callee].kind;
                if fn_kind == Runtime && !guard_runtime_pure(callee) {
                    fail(token, "guard condition must be pure");
                }
                if fn_kind == Host || fn_kind == HostCallback {
                    fail(token, "guard condition must be pure");
                }
                if functions[callee].recursive_entry {
                    fail(token, "guard condition must be pure");
                }
                if fn_kind >= Private {
                    guard_call_checks.push(GuardCallCheck { token: token, callee: callee });
                }
            }
        }
        index++;
    }
}

fn guard_statement() {
    let token = token_offset();
    expect("guard");
    let event = if debug_recording { debug_event(DebugStatement, token) } else { -1 };
    defer if event >= 0 { debug_events[event].end = lexer.previous.end; }
    let start_len = tape.len;
    let cond = typed_expression(1, Bool, false);
    require_type(cond, Bool, token);
    verify_guard_condition_purity(start_len, token);
    let action_tok = token_offset();
    if accept("panic") {
        item_end();
        if freestanding { fail(action_tok, "guard panic is not allowed in freestanding units"); }
        let zero = append_instruction(Constant, Bool, [], 0, 0, token);
        let ok = append_instruction(Equal, Bool, [cond, zero], 0, 0, token);
        append_instruction(CheckTrue, 0, [ok], 0, 0, token);
        return;
    }
    if accept("return") {
        let yes_blk = new_block();
        let no_blk = new_block();
        branch(cond, yes_blk, no_blk, token);
        begin_block(yes_blk);
        let result = functions[function_id].result;
        let value = if at(";") || at("}") || new_line() { unit_value(action_tok) }
                    else { typed_expression(1, result, false) };
        item_end();
        if current >= 0 { finish_return(value, action_tok); }
        begin_block(no_blk);
        return;
    }
    fail(action_tok, "expected 'panic' or 'return' after guard condition");
}

recursive fn statement(hint: i64) -> i64 {
    let token = token_offset();
    if at("guard") { fail(token, "guard statements must appear at the top of a function body"); }
    let event = if debug_recording && !at("const") { debug_event(DebugStatement, token) } else { -1 };
    defer if event >= 0 { debug_events[event].end = lexer.previous.end; }
    if accept("while") { while_statement(token); return -1; }
    if accept("for") { for_statement(token); return -1; }
    if accept("const") {
        expect("if");
        expect("native");
        if native_target { block_value(0); } else { skip_block(); }
        if accept("else") {
            if native_target { skip_block(); } else { block_value(0); }
        }
        return -1;
    }
    if accept("return") {
        let result = functions[function_id].result;
        let value = if at(";") || at("}") || new_line() { unit_value(token) }
                    else { typed_expression(1, result, false) };
        item_end();
        if current >= 0 { finish_return(value, token); }
        return -1;
    }
    if accept("break") || accept("continue") {
        if loops.len == 0 { fail(token, "loop control outside a loop"); }
        let loop_scope = loops[loops.len - 1];
        let state = snapshot(loop_scope.bindings);
        let target = if spelling(token) == "break" { loop_scope.leave } else { loop_scope.header };
        item_end();
        connect(target, state, token);
        saved_values.resize(state.first);
        return -1;
    }
    if accept("let") || accept("var") {
        let mutable = spelling(token) == "var" || accept("mut");
        if at("(") {
            if mutable { fail(token, "product bindings are immutable"); }
            let start = let_patterns.len;
            let destructure = read_let_tuple();
            let ty = if accept(":") { parse_type() } else { 0 };
            expect("=");
            let value = typed_expression(1, ty, false);
            if value < 0 { fail(token, "binding initializer does not return a value"); }
            if ty != 0 { require_type(value, ty, token); }
            bind_let_tuple(destructure, value, bindings.len);
            let_patterns.resize(start);
            item_end();
            return -1;
        }
        let binding = name();
        if reserved(binding) { fail(binding, "reserved local name"); }
        var ty = 0;
        if accept(":") { ty = parse_type(); }
        expect("=");
        let value = typed_expression(1, ty, false);
        if value < 0 { fail(binding, "binding initializer does not return a value"); }
        if ty > 0 { require_type(value, ty, binding); }
        item_end();
        push_binding(Binding { name: binding, value: value, mutable: mutable });
        return -1;
    }
    if lexer.current.kind == Identifier && following("=") && !lexer.next.line_break {
        let id = lookup(name());
        if !bindings[id].mutable { fail(token, "cannot assign to let binding"); }
        expect("=");
        let ty = values[bindings[id].value].ty;
        let value = typed_expression(1, ty, false);
        require_type(value, ty, token);
        item_end();
        bindings[id].value = value;
        if debug_recording { debug_binding_event(DebugAssign, id, lexer.previous.end, value); }
        return -1;
    }
    let value = typed_expression(1, hint, false, true);
    if accept(";") { return -1; }
    // Stage 1 allowed adjacent statements after a complete if block.
    if spelling(token) != "if" { item_end(); }
    return value;
}

let CheckBodies = 0;
let AnalyzeBodies = 1;
let PlanBodies = 2;
var emit_argument_regions = false;

fn bodies(mode: i64) {
    emit_argument_regions = mode == PlanBodies;
    debug_recording = (debug_profile & 3) != 0 && mode != AnalyzeBodies;
    guard_call_checks.resize(0);
    var fn_impure: bool[>..<] = [];
    var fn_edges: GuardFnEdge[>..<] = [];
    let declaration_types = type_spellings.len;
    let known_signatures = functions.len;
    var next = 0;
    while next < (if mode == PlanBodies { routines_to_plan.len } else { functions.len }) {
        let id = if mode == PlanBodies { routines_to_plan[next] } else { next };
        next++;
        if functions[id].kind < Private { continue; }
        let signature = functions[id];
        if signature.specialization < 0 {
            active_types = no_type_bindings();
            if signature.owner >= 0 { active_types.owner = signature.owner; }
        } else { active_types = specializations[signature.specialization].context; }
        start_lexer(signature.body, signature.body_end);
        function_id = id;
        begin_block(new_block());
        if debug_recording { debug_begin_function(id, signature); }
        for index in signature.parameter_count {
            let ty = signature.parameter_types[index];
            let value = if index == 0 && signature.value_variant >= 0 {
                scalar_constant(ty, value_variants[signature.value_variant].bits, signature.name)
            } else { append_instruction(Parameter, ty, [], index, 0, signature.name) };
            push_binding(Binding { name: signature.parameter_names[index], value: value, mutable: false }, true);
        }
        if is_dynamic(signature.result) {
            result_destination = append_instruction(Parameter, signature.result, [],
                                                    signature.parameter_count, 0, signature.name);
        }
        if signature.kind == Callback {
            let allowed = call(rt_callback, Bool, [], signature.name);
            let enter = new_block();
            let reject = new_block();
            branch(allowed, enter, reject, signature.name);
            begin_block(reject);
            let error = constant(4294967295, signature.name);
            append_instruction(Return, 0, [error], 0, 0, signature.name);
            begin_block(enter);
        }
        if signature.recursive_entry { call(rt_recur_enter, 0, [], signature.name); }
        if !freestanding { scratch_mark = call(rt_mark, Int, [], signature.name); }
        let tail = block_value(signature.result, true);
        if current >= 0 {
            if signature.result == Unit { finish_return(unit_value(lexer.previous.start), lexer.previous.start); }
            else if tail < 0 || values[tail].ty == Unit {
                fail(lexer.previous.start, "function can reach its end without returning");
            } else { finish_return(tail, lexer.previous.start); }
        }
        invariant(lexer.current.kind == End && lexer.previous.end == signature.body_end);
        resize_bindings(0);
        if debug_recording {
            debug_end_scope(signature.body_end);
            verify_debug_function();
        }
        invariant(mode < PlanBodies || functions.len == known_signatures);
        if freestanding { verify_freestanding(); }
        for index in values.len {
            if is_newtype(values[index].ty) { values[index].ty = repr_type(values[index].ty); }
        }
        verify_function(id, mode <= AnalyzeBodies);
        let promoted = promote_scratch_joins();
        let trimmed = trim_region_copies();
        if promoted || trimmed { verify_function(id, false, false); }
        if mode == AnalyzeBodies {
            if freestanding { collect_raw_inline_body(id); }
            collect_parameter_regions(id);
            collect_total_leaf(id);
            collect_scratch_dependencies(id);
            if can_trim_parameters(signature) {
                fold_function(id, false, true);
                collect_argument_flow(id);
            } else { analyze_function_flow(id, false); }
            collect_module_flow(id);
        }
        if mode == PlanBodies {
            fold_function(id, true);
            follow_routine_references();
            if native_target {
                if native_arch == NativeX64 { native_function(id); }
                else { risc_function(id); }
            }
            else { wasm_function(id); }
        }
        if mode <= AnalyzeBodies {
            while fn_impure.len <= id { fn_impure.push(false); }
            if functions[id].recursive_entry { fn_impure[id] = true; }
            for node, idx in tape {
                if node.op == ObjectAlloc || node.op == SlotStore || memory_store(node.op) ||
                   node.op == CheckTrue {
                    fn_impure[id] = true;
                } else if (node.op == Jump || node.op == Branch) &&
                          blocks[node.a as i64].first >= 0 && blocks[node.a as i64].first <= idx {
                    fn_impure[id] = true;
                } else if node.op == Branch &&
                          blocks[node.b as i64].first >= 0 && blocks[node.b as i64].first <= idx {
                    fn_impure[id] = true;
                } else if node.op == Call {
                    let callee = node.a as i64;
                    if callee < functions.len {
                        let ck = functions[callee].kind;
                        if ck == Host || ck == HostCallback || functions[callee].recursive_entry ||
                           (ck == Runtime && callee != rt_mark && callee != rt_restore && !guard_runtime_pure(callee)) {
                            fn_impure[id] = true;
                        } else if ck >= Private {
                            fn_edges.push(GuardFnEdge { caller: id, callee: callee });
                        }
                    }
                }
            }
        }
        release_function_ir(mode <= AnalyzeBodies);
        invariant(type_spellings.len == declaration_types);
    }
    if mode <= AnalyzeBodies && guard_call_checks.len > 0 {
        while fn_impure.len < functions.len { fn_impure.push(false); }
        for f, fid in functions {
            if f.kind == Host || f.kind == HostCallback || f.recursive_entry { fn_impure[fid] = true; }
        }
        var changed = true;
        while changed {
            changed = false;
            for edge in fn_edges {
                if edge.callee < fn_impure.len && edge.caller < fn_impure.len &&
                   fn_impure[edge.callee] && !fn_impure[edge.caller] {
                    fn_impure[edge.caller] = true;
                    changed = true;
                }
            }
        }
        for chk in guard_call_checks {
            if chk.callee < fn_impure.len && fn_impure[chk.callee] {
                fail(chk.token, "guard condition must be pure");
            }
        }
    }
    debug_recording = false;
}
