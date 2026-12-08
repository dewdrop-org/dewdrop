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
    let method = method_names.get(MethodKey { owner: owner, name: intern_source_text(spelling(token)) });
    return if method { method } else { -1 };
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

fn receiver_call(receiver: i64, token: i64, hint: i64 = 0) -> i64 {
    if at("::") {
        let generic = generic_named(token);
        if generic < 0 { fail(token, "unknown instance method"); }
        return parse_generic_call(generic, hint, true, token, receiver);
    }
    let id = method_named(values[receiver].ty, token);
    if id >= 0 && functions[id].receiver {
        expect("(");
        let result = resolved_call(id, token, receiver);
        expect(")");
        return result;
    }
    let free = function_named(token);
    if free >= 0 {
        expect("(");
        let result = resolved_call(free, token, receiver);
        expect(")");
        return result;
    }
    let generic = generic_named(token);
    if generic >= 0 {
        expect("(");
        return parse_generic_call(generic, hint, false, token, receiver);
    }
    fail(token, "unknown instance method");
    -1
}
struct MethodKey { owner: i64, name: const u8[:] }
fn hash(key: MethodKey) -> u64 { hash_combine(hash(key.owner), hash(key.name)) }
var method_names = dictionary<MethodKey, i64> {};
