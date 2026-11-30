fn read_implementation() {
    let owner = read_type();
    if at("for") { fail(token_offset(), "trait implementations are outside this profile"); }
    expect("{");
    while !accept("}") {
        accept("pub");
        let recursion = accept("recursive");
        read_signature(Private, recursion, owner);
    }
}

fn method_named(owner: i64, token: i64) -> i64 {
    for routine, index in functions {
        if routine.owner == owner && routine.name >= 0 && spelling(routine.name) == spelling(token) {
            return index;
        }
    }
    -1
}

fn qualified_owner(token: i64, hint: i64) -> i64 {
    let word = spelling(token);
    let scalar = scalar_type(word);
    if scalar != 0 { return scalar; }
    let declaration = aggregate_named(token);
    if declaration < 0 { return 0; }
    if aggregate_decls[declaration].parameter_count == 0 {
        return resolve_aggregate(declaration, [0; 6], token);
    }
    if shape_type(hint) && shapes[hint - CompositeBase].declaration == declaration { return hint; }
    0
}

fn qualified_method(owner: i64, token: i64) -> i64 {
    let id = if owner == 0 { -1 } else { method_named(owner, token) };
    if id < 0 { fail(token, "unknown type method"); }
    expect("(");
    let result = resolved_call(id, token);
    expect(")");
    result
}

fn receiver_call(receiver: i64, token: i64) -> i64 {
    let id = method_named(values[receiver].ty, token);
    if id < 0 || !functions[id].receiver { fail(token, "unknown instance method"); }
    expect("(");
    let result = resolved_call(id, token, receiver);
    expect(")");
    result
}
