fn add_feature(definition: const u8[:]) {
    var separator = 0;
    while separator < definition.len && definition[separator] != '=' { separator++; }
    if separator == 0 || separator == definition.len || !letter(definition[0]) {
        print("expected -Dname=value with an identifier name");
        exit(2);
    }
    for index in 1..separator {
        let byte = definition[index];
        if !letter(byte) && !digit(byte) {
            print("expected -Dname=value with an identifier name");
            exit(2);
        }
    }
    let key = definition[..separator];
    let duplicate, _ = find_feature(key);
    if duplicate >= 0 {
        print("duplicate feature: ", key);
        exit(2);
    }
    insert_feature(definition, separator);
}

fn feature_comparison() -> bool {
    let key = lexer.current;
    if key.kind != Identifier { fail(token_offset(), "expected a feature name"); }
    advance_token();
    let unequal = accept("!=");
    if !unequal { expect("=="); }
    if lexer.current.kind != StringLiteral { fail(token_offset(), "expected a quoted feature value"); }
    var value: u8[>..] = [];
    decode_quoted_text(lexer.current, value);
    advance_token();

    var name: u8[>..] = [];
    for offset in key.start..key.end { name.push(source_byte(offset)); }
    let node, slot = find_feature(name);
    var equal = false;
    if node >= 0 {
        equal = feature_value(feature_nodes[node].keys[slot]) == value;
    } else if name == "target" {
        equal = default_compile_target() == value;
    } else if name == "os" {
        equal = default_output_os == value;
    }
    return equal != unequal;
}

recursive fn feature_expression(min_precedence: i64, nesting: i64) -> bool {
    if nesting == 32 { fail(token_offset(), "feature expression is nested too deeply"); }
    var matched = false;
    if accept("(") {
        matched = feature_expression(1, nesting + 1);
        expect(")");
    } else { matched = feature_comparison(); }
    while true {
        let precedence = if at("&&") { 2 } else if at("||") { 1 } else { 0 };
        if precedence < min_precedence { return matched; }
        advance_token();
        let right = feature_expression(precedence + 1, nesting + 1);
        matched = if precedence == 2 { matched && right } else { matched || right };
    }
    return matched;
}

fn feature_condition() -> bool {
    advance_token();
    expect("(");
    let matched = feature_expression(1, 0);
    expect(")");
    return matched;
}

fn locality_group_byte(ch: u8, first: bool) -> bool {
    return letter(ch) || digit(ch) || (!first && (ch == '.' || ch == '-'));
}

fn read_locality_directive() {
    advance_token();
    expect("(");
    if lexer.current.kind != StringLiteral { fail(token_offset(), "expected a quoted locality group"); }
    var group: u8[>..] = [];
    let offset = token_offset();
    decode_quoted_text(lexer.current, group);
    if group.len == 0 || group.len > 64 { fail(offset, "locality group must be 1 to 64 bytes"); }
    for ch, i in group {
        if !locality_group_byte(ch, i == 0) { fail(offset, "invalid character in locality group"); }
    }
    advance_token();
    expect(")");
}

fn declaration_head() -> bool {
    return lexer.current.kind == Feature || lexer.current.kind == Locality || at("fn") || at("pub") || at("export") ||
        at("recursive") || at("callback") || at("extern") || at("opaque") || at("struct") || at("enum") ||
        at("type") || at("const") || at("impl") || at("record") || at("root") ||
        (at("test") && lexer.next.kind == StringLiteral);
}

// Only the outer extent matters for an inactive declaration. In particular,
// its signature and body never reach the parser or the declaration index.
fn skip_feature_declaration() {
    var braced = true;
    var const_decl = false;
    var had_locality = false;
    if lexer.current.kind == Locality {
        read_locality_directive();
        had_locality = true;
    }
    accept("pub");
    if accept("extern") {
        if had_locality { fail(token_offset(), "#locality cannot apply to extern declarations"); }
        braced = lexer.current.kind == StringLiteral;
        if !braced {
            accept("callback");
            expect("fn");
        } else { advance_token(); }
    } else {
        if at("type") || at("root") || at("const") {
            if had_locality { fail(token_offset(), "#locality requires a function declaration"); }
            braced = false;
            const_decl = at("const");
        } else if at("opaque") {
            if had_locality { fail(token_offset(), "#locality requires a function declaration"); }
            advance_token();
            if !at("struct") && !at("enum") {
                fail(token_offset(), "opaque modifier applies only to struct and enum declarations");
            }
        } else if at("export") || at("callback") || at("recursive") {
            let is_export = at("export");
            if had_locality && at("callback") { fail(token_offset(), "#locality requires a function declaration"); }
            advance_token();
            if is_export { accept("recursive"); }
            expect("fn");
            skip_feature_extent(true, false);
            return;
        } else if (!declaration_head() && !at("test")) || lexer.current.kind == Feature ||
                  lexer.current.kind == Locality || (had_locality && !at("fn")) {
            fail(token_offset(), "expected a declaration after #feature");
        }
        advance_token();
    }
    skip_feature_extent(braced, false, const_decl);
}

fn skip_feature_extent(braced: bool, field: bool, const_decl: bool = false) {
    if field && (lexer.current.kind == End || lexer.current.kind == Feature || at(";") || at("}")) {
        fail(token_offset(), "expected a field type after ':'");
    }
    var parens = 0;
    var brackets = 0;
    var angles = 0;
    var continued = true;
    var in_initializer = false;
    while lexer.current.kind != End {
        let outer = parens == 0 && brackets == 0 && angles == 0;
        if field && (at("{") || at("}")) {
            if outer && at("}") { return; }
            fail(token_offset(), "unbalanced inactive field");
        }
        if outer {
            if braced && at("{") {
                if !skip_braced() { fail(token_offset(), "unterminated inactive declaration"); }
                return;
            }
            if !braced && accept(";") { return; }
            if braced {
                if lexer.current.kind == Feature || lexer.current.kind == Locality || (new_line() && declaration_head()) {
                    fail(token_offset(), "expected a declaration body after #feature");
                }
            } else if lexer.current.kind == Feature || lexer.current.kind == Locality ||
                      (new_line() && !continued &&
                       !(at("(") || at("[") || at("<") || at("=") || at("->") || at(":") || at(".") ||
                         (field && at("@")))) {
                if field && !new_line() { fail(token_offset(), "expected a line break"); }
                return;
            }
            if field && lexer.current.kind == Identifier && following(":") {
                fail(token_offset(), "expected a field type or separator");
            }
        }
        if field && (lexer.current.kind == StringLiteral || lexer.current.kind == BytesLiteral || lexer.current.kind == WideStringLiteral) {
            let opening = token_offset() + (if lexer.current.kind == BytesLiteral || lexer.current.kind == WideStringLiteral { 1 } else { 0 });
            let _, closed = source_quote_end(opening, lexer.current.end);
            if !closed { fail(opening, "unterminated string literal"); }
        }
        if at("(") { parens++; }
        else if at(")") { parens--; }
        else if at("[") { brackets++; }
        else if at("]") { brackets--; }
        else if !braced && !in_initializer && at("<") { angles++; }
        else if !braced && !in_initializer && at(">") { angles--; }
        else if !braced && !in_initializer && at(">>") { angles -= 2; }
        if parens < 0 || brackets < 0 || angles < 0 { fail(token_offset(), "unbalanced inactive declaration"); }
        if const_decl && outer && at("=") { in_initializer = true; }
        if !braced { continued = at("=") || at("->") || at(":") || at(".") || (field && at("@")); }
        advance_token();
    }
    if braced || parens != 0 || brackets != 0 || angles != 0 {
        fail(token_offset(), "unterminated inactive declaration");
    }
}

fn feature_conditions_match() -> bool {
    var matched = true;
    while lexer.current.kind == Feature {
        let current = feature_condition();
        matched = matched && current;
    }
    return matched;
}

fn select_feature_declaration() -> bool {
    let matched = feature_conditions_match();
    if lexer.current.kind == End { fail(token_offset(), "expected a declaration after #feature"); }
    if !matched { skip_feature_declaration(); }
    return matched;
}
