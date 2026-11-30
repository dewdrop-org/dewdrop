var features = dictionary<const u8[:], const u8[:]> {};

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
    let key = intern_source_text(definition[..separator]);
    if features.contains(key) {
        print("duplicate feature: ", key);
        exit(2);
    }
    features.insert(key, intern_source_text(definition[(separator + 1)..]));
}

fn feature_condition() -> bool {
    advance_token();
    expect("(");
    if lexer.current.kind != Identifier { fail(token_offset(), "expected a feature name"); }
    let key = token_text(lexer.current);
    advance_token();
    expect("==");
    if lexer.current.kind != StringLiteral { fail(token_offset(), "expected a quoted feature value"); }
    let value = decode_quoted_text(token_offset());
    advance_token();
    expect(")");
    let supplied = features.get(key);
    return supplied && supplied == value;
}

fn declaration_head() -> bool {
    return lexer.current.kind == Feature || at("fn") || at("pub") || at("export") ||
        at("recursive") || at("callback") || at("extern") || at("struct") || at("enum") ||
        at("type") || at("impl") || at("record") || at("root");
}

// Only the outer extent matters for an inactive declaration. In particular,
// its signature and body never reach the parser or the declaration index.
fn skip_feature_declaration() {
    var braced = true;
    if accept("extern") {
        braced = lexer.current.kind == StringLiteral;
        if !braced {
            accept("callback");
            expect("fn");
        } else { advance_token(); }
    } else {
        accept("pub");
        if at("type") || at("root") { braced = false; }
        else if at("export") || at("callback") || at("recursive") {
            advance_token();
            expect("fn");
            skip_feature_extent(true);
            return;
        } else if !declaration_head() || lexer.current.kind == Feature { fail(token_offset(), "expected a declaration after #feature"); }
        advance_token();
    }
    skip_feature_extent(braced);
}

fn skip_feature_extent(braced: bool) {
    var parens = 0;
    var brackets = 0;
    var angles = 0;
    var continued = true;
    while lexer.current.kind != End {
        if parens == 0 && brackets == 0 && angles == 0 {
            if braced && at("{") {
                if !skip_braced() { fail(token_offset(), "unterminated inactive declaration"); }
                return;
            }
            if !braced && accept(";") { return; }
            if braced {
                if lexer.current.kind == Feature || (new_line() && declaration_head()) {
                    fail(token_offset(), "expected a declaration body after #feature");
                }
            } else if lexer.current.kind == Feature ||
                      (new_line() && !continued &&
                       !(at("(") || at("[") || at("<") || at("=") || at("->") || at(":") || at("."))) {
                return;
            }
        }
        if at("(") { parens++; }
        else if at(")") { parens--; }
        else if at("[") { brackets++; }
        else if at("]") { brackets--; }
        else if !braced && at("<") { angles++; }
        else if !braced && at(">") { angles--; }
        else if !braced && at(">>") { angles -= 2; }
        if parens < 0 || brackets < 0 || angles < 0 { fail(token_offset(), "unbalanced inactive declaration"); }
        if !braced { continued = at("=") || at("->") || at(":") || at("."); }
        advance_token();
    }
    if braced || parens != 0 || brackets != 0 || angles != 0 {
        fail(token_offset(), "unterminated inactive declaration");
    }
}

fn select_feature_declaration() -> bool {
    var matched = true;
    while lexer.current.kind == Feature {
        let current = feature_condition();
        matched = matched && current;
    }
    if lexer.current.kind == End { fail(token_offset(), "expected a declaration after #feature"); }
    if !matched { skip_feature_declaration(); }
    return matched;
}
